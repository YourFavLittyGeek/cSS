"""p1_free_read_followup.py - owner prompt "PERCIVAL - FREE-READ FOLLOW-UP" (read-only for the live project; clones only).

Reference standard: R2's free read, labelled "single reader (R2)". No joint consensus session (owner decision 2026-12-07).

The detector in the repository and in production is NOT changed. The experiment settings that have no switch in the detector
(zone tolerance into WM/deep labels, soft G1 only, soft E1 with a hard infratentorial core) are added, each behind an
experiment-only environment variable that defaults to OFF, to a COPY of scripts/ made inside --workdir (outside the project).
A parity run (copy, no experiment variable) must reproduce the unpatched new-defaults lists byte for byte.

  runs     fresh APFS clone per exam (clone_reconcile.clone_inputs), then every arm in ARMS; lists, label volumes, dropped and
           generation records and the albus-extent/1.2 extent go to --cache/<study>/<arm>/ (MRI-derived: local disk only, deleted
           after the results are committed). review/ and work/ of the live project are fingerprinted around every run.
  analyse  R2 lesions (p1_analysis.group_lesions on arm-B objects, as in p1_free_read_analysis) -> fate in each arm; lesions
           newly generated / newly shown vs the new defaults, their ranks (top 30 / top 50), extra objects per exam (all and within
           the top 30 / 50), each with and without Study-027. Writes --out/followup_*.json (study codes and counts only).

Arms (all on top of the P1 new defaults = PMV.new_defaults()):
  NEW   new defaults (unpatched detector)                          ARMB  arm B (as in p1_free_read_analysis, for lesion grouping)
  SG1   + soft G1 only (CSS_SOFT_GATES=1 + CSS_EXP_SOFT_G1_ONLY=1: G2 / G3 stay hard)
  Z2    + zone tolerance: WM / deep-nucleus voxels within 2 mm of the production zone join the zone (CSS_EXP_ZONE_WM_MM=2)
  Z4    + the same within 4 mm                                       D     + darkness seed threshold z_thr -2.5 -> -2.25 (argument)
  Z2D   Z2 + D                                                       Z4D   Z4 + D
  E1C   + soft E1 with a hard core (CSS_EXP_E1_CORE=1): an object stays hard-excluded by E1 when >= 50 % of its voxels carry an
        infratentorial label (detect_css.INFRA); otherwise E1 becomes soft (shown, demoted, flagged). E16 and the gates unchanged.
        PREPARED, NOT APPLIED: the owner decides.
Development data, not a validation result."""
import argparse
import json
import os
import shutil
import sys
import time
from collections import Counter, defaultdict

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import p1_free_read_analysis as FA  # noqa: E402
from p1_free_read_analysis import CR, PCR, PMV, PA, W, to_mark, Gen, mark_fate, lesion_fate, STAGE_ORDER, STAGE_SHORT  # noqa: E402

TOOL = "p1_free_read_followup/1.0"
LABEL = "development data, not a validation result; reference = single reader (R2)"
EXCL = "Study-027"
KS = (30, 50)
NEW = PMV.new_defaults()
ARMS = {
    "NEW": (dict(NEW), None, False),
    "ARMB": (dict(FA.ARMB_FLAGS), None, False),
    "SG1": (dict(NEW, CSS_SOFT_GATES="1", CSS_EXP_SOFT_G1_ONLY="1"), None, True),
    "Z2": (dict(NEW, CSS_EXP_ZONE_WM_MM="2"), None, True),
    "Z4": (dict(NEW, CSS_EXP_ZONE_WM_MM="4"), None, True),
    "D": (dict(NEW), "-2.25", False),
    "Z2D": (dict(NEW, CSS_EXP_ZONE_WM_MM="2"), "-2.25", True),
    "Z4D": (dict(NEW, CSS_EXP_ZONE_WM_MM="4"), "-2.25", True),
    "E1C": (dict(NEW, CSS_EXP_E1_CORE="1"), None, True),
    "XNEW": (dict(NEW), None, True),           # parity: patched copy, no experiment variable -> must equal NEW
}
SETTINGS = ("Z2", "Z4", "D", "Z2D", "Z4D")

# (anchor, replacement, expected count) - applied to the COPY only
PATCHES = [
    ("zone = shell & ~rim\n",
     "zone = shell & ~rim\n"
     "_EXP_ZW = float(os.environ.get(\"CSS_EXP_ZONE_WM_MM\", \"\") or 0)   # EXPERIMENT COPY ONLY (p1_free_read_followup)\n"
     "if _EXP_ZW > 0:\n"
     "    _exp_d = ndi.distance_transform_edt(~zone, sampling=vox)\n"
     "    zone = zone | (brain & ~rim & np.isin(seg, WM + DEEP) & (_exp_d <= _EXP_ZW))\n", 1),
    ("        if SOFT_GATES:\n", "        if SOFT_GATES and os.environ.get(\"CSS_EXP_SOFT_G1_ONLY\") != \"1\":   # EXPERIMENT COPY ONLY\n", 2),
    ("        if rv and not any(x in _AR.SOFT_HARD for x in _fl) and not r.get(\"mixed_object_review\"):\n",
     "        _hard = [x for x in _fl if x in _AR.SOFT_HARD]   # EXPERIMENT COPY ONLY: soft E1 with a hard infratentorial core\n"
     "        if os.environ.get(\"CSS_EXP_E1_CORE\") == \"1\" and \"E1\" in _hard and float(np.isin(seg[lab == r[\"_lab\"]], INFRA).mean()) < 0.5:\n"
     "            _hard.remove(\"E1\"); r[\"exp_e1_core_soft\"] = 1\n"
     "        if rv and not _hard and not r.get(\"mixed_object_review\"):\n", 1),
]


def make_exp_detector(dest):
    src = os.path.join(FA.ROOT, "scripts")
    if os.path.exists(dest):
        shutil.rmtree(dest)
    shutil.copytree(src, dest, ignore=shutil.ignore_patterns("__pycache__"))
    p = os.path.join(dest, "detect_css.py"); t = open(p).read()
    for a, b, n in PATCHES:
        if t.count(a) != n:
            sys.exit(f"patch anchor found {t.count(a)} times (expected {n}): {a[:60]!r}")
        t = t.replace(a, b)
    open(p, "w").write(t)
    return p


def cmd_runs(a):
    B = os.path.abspath(os.path.expanduser(a.base)); rv = os.path.join(B, "review")
    Wd, C = (os.path.abspath(os.path.expanduser(x)) for x in (a.workdir, a.cache))
    for d in (Wd, C):
        if not FA._outside(B, d):
            sys.exit("refusing: work and cache folders must be outside the project and not synced")
    os.makedirs(Wd, exist_ok=True); os.makedirs(C, exist_ok=True)
    det0 = os.path.join(FA.ROOT, "scripts", "detect_css.py")
    detx = make_exp_detector(os.path.join(Wd, f"exp_scripts_{os.getpid()}", "scripts"))
    ids = a.studies.split(",") if a.studies else sorted({r["study"] for r in W.load(B) if r.get("phase") == "A"})
    arms = a.arms.split(",")
    fp0 = PCR.dir_fingerprint(B)
    for s in ids:
        todo = [k for k in arms if not os.path.exists(os.path.join(C, s, k, "done.json"))]
        if not todo:
            continue
        man = CR.jread(os.path.join(rv, f"{s}_manifest.json")) or {}
        args0 = list((man.get("detect") or {}).get("args") or [s, "-2.5", "85", "3"])
        clone = os.path.join(Wd, f"{s}_{os.getpid()}_{int(time.time())}")
        try:
            _, src = CR.clone_inputs(B, s, clone, None)
        except Exception as e:
            print(s, "blocked: inputs not available", str(e)[:120], flush=True); shutil.rmtree(clone, ignore_errors=True); continue
        swi = next((p for p in (os.path.join(clone, "data", f"{s}_swi.nii"), os.path.join(clone, "data", f"{s}_swi.nii.gz")) if os.path.exists(p)), None)
        res = {}
        for k in todo:
            flags, zthr, exp = ARMS[k]
            args = list(args0)
            if zthr is not None:
                args = (args + ["-2.5", "85", "3"])[:max(len(args), 4)]; args[1] = zthr
            before = PCR.dir_fingerprint(B)
            rc, dt, err = PCR.run(detx if exp else det0, s, args, clone, flags, a.python, a.timeout)
            if PCR.dir_fingerprint(B) != before:
                print("LIVE FILES CHANGED - STOP", s, k, flush=True); return 6
            if rc:
                res[k] = f"detector failed: {err[-160:]}"; continue
            dest = os.path.join(C, s, k); PCR.snap(clone, s, dest)
            for pat in FA.EXTRA:
                p = os.path.join(clone, pat.format(s=s))
                if os.path.exists(p):
                    shutil.copy2(p, os.path.join(dest, os.path.basename(p)))
            PEVr = FA.PEV.extent_of(clone, s, swi, dest)
            with open(os.path.join(dest, "done.json"), "w") as f:
                json.dump(dict(seconds=dt, flags=flags, z_thr=args[1], experiment_copy=exp, args=args,
                               detector_sha256=PCR.sha(detx if exp else det0)[:16], extent_flagged=len(PEVr[3])), f)
            res[k] = f"ok {dt}s"
        shutil.rmtree(clone, ignore_errors=True)
        print(s, res, flush=True)
    ok = PCR.dir_fingerprint(B) == fp0
    print("live unchanged overall:", ok, flush=True)
    return 0 if ok else 6


# ----------------------------------------------------------------------------------------------------------------- analyse
def n_shown(S):
    return len(S.get("shown_rows") or {})


def new_objects(Sx, Sn):
    """shown objects of an arm that share no voxel with any shown object of the new defaults -> sorted ranks"""
    L, Ln = Sx.get("shown"), Sn.get("shown")
    if L is None:
        return []
    ids = set(np.unique(L[L > 0]).tolist())
    old = set(np.unique(L[(L > 0) & (Ln > 0)]).tolist()) if Ln is not None else set()
    return sorted(FA.ranks_of(Sx, sorted(ids - old)))


def summ(v):
    return dict(n_exams=len(v), total=int(sum(v)), mean=round(float(np.mean(v)), 2) if v else None,
                median=float(np.median(v)) if v else None, max=int(max(v)) if v else None)


def cmd_analyse(a):
    B = os.path.abspath(os.path.expanduser(a.base)); rv, wk = os.path.join(B, "review"), os.path.join(B, "work")
    C, O = (os.path.abspath(os.path.expanduser(x)) for x in (a.cache, a.out))
    if not FA._outside(B, O):
        sys.exit("refusing: output must be outside the project")
    os.makedirs(O, exist_ok=True)
    fp0 = PCR.dir_fingerprint(B)
    recs = [r for r in W.load(B) if r.get("phase") == "A"]
    arms = [k for k in ARMS if k not in ("ARMB",)]
    sheet = json.load(open(os.path.expanduser(a.sheet))) if a.sheet else None
    L, objs, blocked, parity = [], defaultdict(dict), [], {}
    only = set(a.studies.split(",")) if a.studies else None
    if a.load:   # merge shards written with --dump (same code path for the summary)
        for sp in a.load.split(","):
            d = json.load(open(sp))
            for x in d["L"]:
                x["_ctr"] = tuple(x["_ctr"]) if x.get("_ctr") else None
            L += d["L"]; blocked += d["blocked"]; parity.update(d["parity"])
            for k, v in d["objs"].items():
                objs[k].update(v)
        recs = []
    excl = set(x for x in (a.exclude or "").split(",") if x)
    for r in sorted(recs, key=lambda x: x["study"]):
        s = r["study"]
        if s in excl or (only and s not in only):
            continue
        grid = CR.Grid(os.path.join(B, "data", f"{s}_swi.nii")); grid.sid = s
        SS, GG = {}, {}
        for k in ["ARMB"] + arms:
            d = os.path.join(C, s, k)
            if os.path.exists(os.path.join(d, "done.json")):
                SS[k] = CR.study_sets(grid, d, d); GG[k] = Gen(grid.load(os.path.join(d, f"{s}_gen.nii.gz")))
        miss = [k for k in ["ARMB"] + arms if k not in SS and k != "XNEW"]
        if miss:
            blocked.append(dict(study=s, missing_arms=miss))
            if "ARMB" in miss or "NEW" in miss:
                continue
        if "XNEW" in SS:
            fa, fb = (os.path.join(C, s, k, f"{s}_candidates.csv") for k in ("NEW", "XNEW"))
            parity[s] = os.path.exists(fa) and os.path.exists(fb) and PCR.sha(fa) == PCR.sha(fb)
        SEG = grid.load(os.path.join(wk, f"{s}_seg_swispace.nii.gz"))
        marks = []
        for l in r.get("lesions") or []:
            m = to_mark(l); fp = CR.footprint(m, grid.shape)
            ob = sorted(CR.match(fp, SS["ARMB"]["shown"], grid, centroids=SS["ARMB"]["centroids"].get("shown")))
            marks.append(dict(m=m, fp=fp, objects=ob, territory=PA.territory(fp, SEG, grid), hemi=m.get("hemisphere")))
        groups = PA.group_lesions(marks, np.array(grid.shape)) if marks else []
        for gi, g in enumerate(groups, 1):
            fate = {k: lesion_fate([mark_fate(marks[i]["fp"], SS[k], GG[k], grid, "ARMB" if k == "ARMB" else k) for i in g]) for k in SS}
            # generation stage of the best mark per arm (never_generated: the stage; otherwise "generated")
            ctr = tuple(int(v) for v in np.round(np.concatenate([marks[i]["fp"] for i in g]).mean(0)).astype(int)) if any(len(marks[i]["fp"]) for i in g) else None
            L.append(dict(study=s, lesion=gi, fate=fate, _ctr=ctr))
        for k in SS:
            if k == "ARMB":
                continue
            objs[k][s] = dict(n_shown=n_shown(SS[k]), new=new_objects(SS[k], SS["NEW"]) if k != "NEW" else [])
        print(s, "lesions", len(groups), {k: Counter(x["fate"][k]["cls"] for x in L if x["study"] == s and k in x["fate"]).get("shown", 0) for k in SS}, flush=True)

    if a.dump:
        json.dump(dict(L=L, objs=objs, parity=parity, blocked=blocked), open(a.dump, "w"), default=str)
        return 0 if PCR.dir_fingerprint(B) == fp0 else 6

    def gen(f):
        return f["cls"] != "never_generated"

    def block(k, keep):
        LL = [x for x in L if keep(x["study"]) and k in x["fate"] and "NEW" in x["fate"]]
        ng = [x for x in LL if not gen(x["fate"]["NEW"]) and gen(x["fate"][k])]
        ns = [x for x in LL if x["fate"]["NEW"]["cls"] != "shown" and x["fate"][k]["cls"] == "shown"]
        lost = [x for x in LL if x["fate"]["NEW"]["cls"] == "shown" and x["fate"][k]["cls"] != "shown"]
        rk = sorted(x["fate"][k]["rank"] for x in ns)
        ex = {s: v for s, v in objs[k].items() if keep(s)}
        return dict(lesions=len(LL), newly_generated=len(ng), newly_shown=len(ns), newly_shown_unflagged=sum(1 for x in ns if not x["fate"][k].get("flagged")),
                    newly_shown_ranks=rk, newly_shown_within_top30=sum(1 for v in rk if v <= 30), newly_shown_within_top50=sum(1 for v in rk if v <= 50),
                    previously_shown_now_not_shown=len(lost), shown_total=sum(1 for x in LL if x["fate"][k]["cls"] == "shown"),
                    shown_total_NEW=sum(1 for x in LL if x["fate"]["NEW"]["cls"] == "shown"),
                    newly_generated_by_NEW_stage=dict(Counter(STAGE_SHORT.get(x["fate"]["NEW"].get("stage"), x["fate"]["NEW"].get("stage")) for x in ng)),
                    newly_shown_by_NEW_class=dict(Counter(x["fate"]["NEW"]["cls"] for x in ns)),
                    extra_objects_per_exam=summ([len(v["new"]) for v in ex.values()]),
                    extra_objects_within_top30_per_exam=summ([sum(1 for q in v["new"] if q <= 30) for v in ex.values()]),
                    extra_objects_within_top50_per_exam=summ([sum(1 for q in v["new"] if q <= 50) for v in ex.values()]),
                    shown_objects_per_exam=summ([v["n_shown"] for v in ex.values()]),
                    shown_objects_per_exam_NEW=summ([objs["NEW"][s]["n_shown"] for s in ex if s in objs["NEW"]]))
    keeps = {"all_exams": lambda s: True, "excluding_Study-027": lambda s: s != EXCL}
    out = {k: {n: block(k, f) for n, f in keeps.items()} for k in arms if k not in ("NEW", "XNEW") and any(k in x["fate"] for x in L)}
    # soft G1: the 13 lesions arm B recovers through the G1 gate (shown in ARMB only via a G1_volume soft object, not shown in NEW)
    g1 = [x for x in L if x["fate"]["NEW"]["cls"] != "shown" and x["fate"].get("ARMB", {}).get("cls") == "shown"
          and not x["fate"]["ARMB"].get("armb_clean") and "G1_volume" in (x["fate"]["ARMB"].get("armb_soft_gates") or [])]
    sg1 = []
    for x in g1:
        f = x["fate"].get("SG1") or {}
        sg1.append(dict(study=x["study"], NEW_class=x["fate"]["NEW"]["cls"], SG1_class=f.get("cls"), SG1_rank=f.get("rank"), SG1_flagged=f.get("flagged"),
                        SG1_rules=f.get("rules"), armB_rules=x["fate"]["ARMB"].get("armb_rules")))
    rk = [v["SG1_rank"] for v in sg1 if v["SG1_class"] == "shown"]
    soft_g1 = dict(n_lesions=len(sg1), n_exams=len({v["study"] for v in sg1}), shown_under_SG1=len(rk), ranks=sorted(rk),
                   within_top30=sum(1 for v in rk if v <= 30), within_top50=sum(1 for v in rk if v <= 50),
                   not_shown=dict(Counter(f'{v["SG1_class"]} {"|".join(v["SG1_rules"] or [])}'.strip() for v in sg1 if v["SG1_class"] != "shown")),
                   lesions_in_Study_027=sum(1 for v in sg1 if v["study"] == EXCL), per_lesion=sg1)
    # the 29 outside-zone lesions (NEW stage = zone): which settings recover them; sheet numbers for the 10 on the review sheet
    zone29 = [x for x in L if x["fate"]["NEW"]["cls"] == "never_generated" and x["fate"]["NEW"].get("stage") == STAGE_ORDER[0]]
    sheet_no = {}
    if sheet:
        allz = sheet["all"]
        for n, i in enumerate(sheet["picked"], 1):
            sheet_no[(allz[i]["study"], tuple(allz[i]["voxel_ijk"]))] = n
    zrows = []
    for x in zone29:
        zrows.append(dict(study=x["study"], lesion=x["lesion"], **{k: dict(generated=gen(x["fate"][k]), shown=x["fate"][k]["cls"] == "shown",
                                                                            cls=x["fate"][k]["cls"], rank=x["fate"][k].get("rank")) for k in SETTINGS if k in x["fate"]}))
    zone_summary = {k: dict(generated=sum(1 for z in zrows if z.get(k, {}).get("generated")), shown=sum(1 for z in zrows if z.get(k, {}).get("shown")),
                            shown_within_top50=sum(1 for z in zrows if z.get(k, {}).get("shown") and (z[k]["rank"] or 999) <= 50)) for k in SETTINGS}
    head = dict(tool=TOOL, label=LABEL, run_at=time.strftime("%Y-%m-%d %H:%M:%S"), matching_rule=CR.MATCH_RULE,
                reference="single reader (R2): R2's Phase A free reads; no joint consensus session (owner decision 2026-12-07)",
                arms={k: dict(flags={f: v for f, v in ARMS[k][0].items() if f.startswith("CSS_EXP") or f in ("CSS_SOFT_GATES",)}, z_thr=ARMS[k][1] or "-2.5 (manifest)",
                              experiment_copy=ARMS[k][2]) for k in ARMS},
                baseline="P1 new defaults (NEW) on fresh clones; 'newly' = compared with NEW",
                extra_objects="shown objects of the arm with no voxel in common with any shown object of NEW, per exam (all, and those ranked <= 30 / <= 50)",
                excluded_studies=sorted(excl), parity=dict(checked=len(parity), identical=sum(parity.values()), studies=sorted(parity)), blocked=blocked)
    res = {
        "followup_soft_g1.json": dict(head, soft_g1=dict({k: v for k, v in soft_g1.items() if k != "per_lesion"},
                                                         per_lesion=[{k: v for k, v in q.items() if k != "study"} | dict(in_Study_027=q["study"] == EXCL) for q in sg1]),
                                      arm=out.get("SG1")),
        "followup_zone_darkness.json": dict(head, settings={k: out.get(k) for k in SETTINGS}, outside_zone_lesions=dict(n=len(zrows), by_setting=zone_summary)),
        "followup_soft_e1_core.json": dict(head, status="PREPARED, NOT APPLIED - awaiting the owner's decision", arm=out.get("E1C")),
    }
    # sheet numbers recovered per setting (the sheet itself stays Mac-local; only numbers 1-10 are written)
    rec_sheet = {k: dict(generated=[], shown=[]) for k in SETTINGS}
    rec_sheet["sheet_lesions_matched"] = sum(1 for x in zone29 if sheet_no.get((x["study"], x["_ctr"])))
    if sheet:
        # map the 10 sheet lesions to zone29 rows by study + footprint centroid (recomputed here from marks)
        for z, x in zip(zrows, zone29):
            n = sheet_no.get((x["study"], x["_ctr"]))
            if n:
                for k in SETTINGS:
                    if z.get(k, {}).get("generated"):
                        rec_sheet[k]["generated"].append(n)
                    if z.get(k, {}).get("shown"):
                        rec_sheet[k]["shown"].append(n)
    res["followup_zone_darkness.json"]["outside_zone_lesions"]["review_sheet_numbers_recovered"] = rec_sheet
    for name, d in res.items():
        with open(os.path.join(O, name), "w") as f:
            json.dump(d, f, indent=1, default=str)
    with open(os.path.join(O, "_local_followup_lesions.json"), "w") as f:
        json.dump(dict(lesions=L, zone29=zrows, objects=objs), f, indent=1, default=str)
    ok = PCR.dir_fingerprint(B) == fp0
    print(json.dumps(dict(parity=head["parity"], soft_g1={k: v for k, v in soft_g1.items() if k != "per_lesion"}, zone=zone_summary,
                          settings={k: {n: {q: v[q] for q in ("newly_generated", "newly_shown", "newly_shown_within_top30", "newly_shown_within_top50", "extra_objects_per_exam")}
                                        for n, v in out[k].items()} for k in out}, live_unchanged=ok), indent=1, default=str)[:9000])
    return 0 if ok else 6


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("runs"); r.add_argument("--base", default="~/Percival_project"); r.add_argument("--workdir", required=True)
    r.add_argument("--cache", required=True); r.add_argument("--studies"); r.add_argument("--arms", default=",".join(k for k in ARMS if k != "XNEW"))
    r.add_argument("--python", default=sys.executable); r.add_argument("--timeout", type=int, default=7200)
    n = sub.add_parser("analyse"); n.add_argument("--base", default="~/Percival_project"); n.add_argument("--cache", required=True)
    n.add_argument("--out", required=True); n.add_argument("--sheet")
    n.add_argument("--studies", default=""); n.add_argument("--dump", default=""); n.add_argument("--load", default="")
    n.add_argument("--exclude", default="", help="study codes left out of every figure (owner decision 2026-12-07: Study-020)")
    a = ap.parse_args(argv)
    return cmd_runs(a) if a.cmd == "runs" else cmd_analyse(a)


if __name__ == "__main__":
    sys.exit(main())
