"""p21_verify.py - P2.1 merge verification on FRESH APFS clones (owner prompt "P2.1", 2026-12-07). READ-ONLY on the live project.

Exams: the Phase A free-read exams except Study-020 (owner decision: processing problem, see audit/PERCIVAL_P21_REPORT.md) and the 26
marked exams (audit/p1_results/lesion_level_v1.json) - 65 exams, 15 in both sets. Per exam, on ONE fresh clone (clone_reconcile.clone_inputs):
  R0    reference detector = scripts of commit d631e66 (--ref-scripts), production flags (PIPE_ENV_PRODUCTION)
  OFF0  P2.1 detector, production flags                    -> must be byte-identical to R0
  R1    reference detector, the P1 new defaults (CSS_CONF=0, CSS_E12_INPUTS=1, CSS_SOFT_RULES=1, CSS_SOFT_RULES_ORDER=1)
  OFF1  P2.1 detector, the P1 new defaults (no P2.1 switch) -> must be byte-identical to R1
  N21   P2.1 detector, the P2.1 new defaults = app pipe_env({}) (P1 defaults + CSS_ZONE_WM_MM=4 + CSS_SOFT_E1_CORE=1)
  ARMB  P2.1 detector, arm B flags (free-read exams only: R2 marks are grouped into lesions on arm-B objects, as in ebe1c1e)
Byte identity: lists, label volumes, dropped list + volume, generation record and dark map (sha256).
Lesions: free-read R2 lesions (p1_free_read_analysis fates, MATCH_RULE) and marked lesions (lesion_level_v1, marks from the live review/
missed_by files) - shown under R0 / R1 / N21, ranks (top 30 / top 50), lost = shown by R1 but not by N21.
Objects: extra = N21 shown objects sharing no voxel with any R1 shown object (all / rank <= 30 / <= 50); shown objects > 3000 mm3.
Outlines (albus-extent/1.2, refine as refine.run() calls it): every R1 shown object whose core voxel set is identical in N21 -> extent
Dice R1 vs N21 (also R0 vs N21 for objects identical to R0); objects whose core changed are counted separately.
Each exam writes --out/per/<study>.json (study codes and counts only); the clone and every MRI-derived file are deleted at once.
`summary` merges them into --out/p21_verify_summary.json. Development data, not a validation result."""
import argparse
import glob
import json
import os
import shutil
import sys
import time
from collections import Counter

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, HERE)
import p1_free_read_analysis as FA  # noqa: E402
from p1_free_read_analysis import CR, PCR, PMV, PA, W, to_mark, Gen, mark_fate, lesion_fate  # noqa: E402
import p1_merge_verify as MV  # noqa: E402
import rule_counterfactual as RC  # noqa: E402

TOOL = "p21_verify/1.0"
EXCLUDED = {"Study-020": "processing problem (owner decision 2026-12-07): SWI 1072 x 1272 x 120 at 0.17 mm in-plane = 164 M voxels "
                         "(about 48 x a typical exam); every detector run takes about 25 min and 7 GB"}
REF_PREFIX = "c2add88672b20978"           # detect_css.py of d631e66 (uengine.provenance P1 pin)
P1_NEW = dict(PCR.PROD_FLAGS, NOVIEW="1", CSS_CONF="0", CSS_E12_INPUTS="1", CSS_SOFT_RULES="1", CSS_SOFT_RULES_ORDER="1")
GIANT_MM3 = 3000.0
EXTRA_CMP = ("work/{s}_gen.nii.gz", "work/{s}_dark.nii.gz", "work/{s}_dropped.nii.gz")


def exam_sets(B):
    L = json.load(open(os.path.join(ROOT, "..", "audit", "p1_results", "lesion_level_v1.json")))
    marked = {}
    for x in L["per_lesion"]:
        marked.setdefault(x["study"], []).append(x)
    recs = {r["study"]: r for r in W.load(B) if r.get("phase") == "A"}
    return recs, marked


def run_score(scripts, s, clone, ids, tag, py):
    """score_css.py SUBJECT --accept-ids ... --tag TAG on the clone (reader files are never written with --tag) -> parsed JSON or error"""
    import subprocess
    env = {k: v for k, v in os.environ.items() if not k.startswith("CSS_")}
    env.update(CSS_BASE=clone, PYTHONWARNINGS="ignore", PYTHONDONTWRITEBYTECODE="1")
    if not ids:
        return dict(skipped="no shown objects")
    r = subprocess.run(["nice", "-n", "10", py, os.path.join(scripts, "score_css.py"), s, "--accept-ids", ",".join(map(str, ids)), "--tag", tag],
                       env=env, capture_output=True, text=True, timeout=3600)
    p = os.path.join(clone, "review", f"{s}_score_{tag}.json")
    if r.returncode or not os.path.exists(p):
        return dict(error=(r.stderr or r.stdout)[-200:])
    d = json.load(open(p)); os.remove(p)
    return d


def strip_tag(d):
    return {k: v for k, v in d.items() if "tag" not in k.lower() and k not in ("run_at", "scored_at")} if isinstance(d, dict) else d


def dice(a, b):
    return 1.0 if not a and not b else 2 * len(a & b) / (len(a) + len(b))


def cmd_run(a):
    B = os.path.abspath(os.path.expanduser(a.base)); rv = os.path.join(B, "review")
    Wd, O = (os.path.abspath(os.path.expanduser(x)) for x in (a.workdir, a.out))
    for d in (Wd, O):
        if not FA._outside(B, d):
            sys.exit("refusing: work and output folders must be outside the project and not synced")
    ref = os.path.join(os.path.abspath(os.path.expanduser(a.ref_scripts)), "detect_css.py")
    if not RC.sha(ref).startswith(REF_PREFIX):
        sys.exit("refusing: --ref-scripts detect_css.py is not the d631e66 detector")
    det = os.path.join(ROOT, "scripts", "detect_css.py")
    N21 = PMV.new_defaults()
    if N21.get("CSS_ZONE_WM_MM") != "4" or N21.get("CSS_SOFT_E1_CORE") != "1":
        sys.exit(f"refusing: the app's new defaults are not the P2.1 decisions: {N21}")
    recs, marked = exam_sets(B)
    ids = a.studies.split(",") if a.studies else sorted((set(recs) | set(marked)) - set(EXCLUDED))
    os.makedirs(os.path.join(O, "per"), exist_ok=True); os.makedirs(Wd, exist_ok=True)
    for s in ids:
        po = os.path.join(O, "per", f"{s}.json")
        if os.path.exists(po) or s in EXCLUDED:
            continue
        t0 = time.time()
        man = RC.jread(os.path.join(rv, f"{s}_manifest.json")) or {}
        args = ((man.get("detect") or {}).get("args") or [s, "-2.5", "85", "3"])
        clone = os.path.join(Wd, f"{s}_{os.getpid()}_{int(time.time())}")
        try:
            _, src = CR.clone_inputs(B, s, clone, a.pensieve or None)   # MRI on Pensieve: sha256-verified read-only copy
        except Exception as e:
            json.dump(dict(study=s, status=f"blocked: inputs not available ({str(e)[:120]})"), open(po, "w")); shutil.rmtree(clone, ignore_errors=True); continue
        swi = next((p for p in (os.path.join(clone, "data", f"{s}_swi.nii"), os.path.join(clone, "data", f"{s}_swi.nii.gz")) if os.path.exists(p)), None)
        arms = [("R0", ref, PCR.PROD_FLAGS), ("OFF0", det, PCR.PROD_FLAGS), ("R1", ref, P1_NEW), ("OFF1", det, P1_NEW), ("N21", det, N21)]
        if s in recs:
            arms.append(("ARMB", det, FA.ARMB_FLAGS))
        rec = dict(study=s, free_read=s in recs, marked=s in marked, runs={}); snaps = {}; stop = False; scores = {}
        for name, d_, flags in arms:
            before = PCR.dir_fingerprint(B)
            rc, dt, err = PCR.run(d_, s, args, clone, flags, a.python, a.timeout)
            if PCR.dir_fingerprint(B) != before:
                rec["runs"][name] = dict(status="LIVE FILES CHANGED - STOP"); stop = True; break
            if rc:
                rec["runs"][name] = dict(status="detector failed", tail=err[-200:]); break
            dest = os.path.join(Wd, f"_snap_{s}_{os.getpid()}", name)
            sh = PCR.snap(clone, s, dest)
            for pat in FA.EXTRA + ("work/{s}_dark.nii.gz",):
                p = os.path.join(clone, pat.format(s=s))
                if os.path.exists(p):
                    shutil.copy2(p, os.path.join(dest, os.path.basename(p)))
            for pat in EXTRA_CMP:
                q = os.path.join(dest, os.path.basename(pat.format(s=s)))
                sh[pat] = PCR.sha(q) if os.path.exists(q) else None
            if name in ("R0", "R1", "N21"):
                FA.PEV.extent_of(clone, s, swi, dest)
            if name in ("R0", "OFF0", "R1", "OFF1", "N21"):     # score_css parity (every shown object accepted) and soft-E1 scoring
                cand = MV.rows(os.path.join(clone, "review", f"{s}_candidates.csv"))
                ids = [int(r["cand_id"]) for r in cand]
                sc_dir = os.path.dirname(ref) if name in ("R0", "R1") else os.path.join(ROOT, "scripts")
                scores[name] = run_score(sc_dir, s, clone, ids, f"p21v{name}", a.python)
                if name == "N21":
                    soft = [r for r in cand if str(r.get("e1_softened")) == "1"]
                    scores["N21_soft_e1"] = dict(objects=len(soft), infratentorial_flag_1=sum(1 for r in soft if str(r.get("infratentorial")) == "1"),
                                                 infra_core_1=sum(1 for r in soft if str(r.get("infra_core")) == "1"))
                    scores["N21_soft_only"] = run_score(sc_dir, s, clone, [int(r["cand_id"]) for r in soft], "p21vsoft", a.python)
            m = (RC.jread(os.path.join(dest, f"{s}_manifest.json")) or {}).get("detect") or {}
            rec["runs"][name] = dict(seconds=dt, sha=sh, detector_version=m.get("detector_version"), p21=m.get("p21"))
            snaps[name] = dest
        if not stop and all(k in snaps for k in ("R0", "OFF0", "R1", "OFF1", "N21")):
            cmp = list(PCR.COMPARED) + list(EXTRA_CMP)
            rec["identical"] = {"OFF0_vs_R0": {k: rec["runs"]["OFF0"]["sha"].get(k) == rec["runs"]["R0"]["sha"].get(k) for k in cmp},
                                "OFF1_vs_R1": {k: rec["runs"]["OFF1"]["sha"].get(k) == rec["runs"]["R1"]["sha"].get(k) for k in cmp}}
            def mdiff(x, y):
                mx, my = ((RC.jread(os.path.join(snaps[k], f"{s}_manifest.json")) or {}).get("detect") or {} for k in (x, y))
                out = []
                for k in sorted(set(mx) | set(my)):
                    if k in ("run_at", "environment", "inputs"):
                        continue
                    if k == "parameters":
                        px, py = dict(mx.get(k) or {}), dict(my.get(k) or {})
                        sx, sy = px.pop("switches", {}), py.pop("switches", {})
                        out += [f"parameters.{q}" for q in sorted(set(px) | set(py)) if px.get(q) != py.get(q)]
                        out += [f"switches.{q}" for q in sorted(set(sx) | set(sy)) if sx.get(q) != sy.get(q)]
                    elif mx.get(k) != my.get(k):
                        out.append(k)
                return out
            rec["manifest_diff"] = dict(OFF0_vs_R0=mdiff("OFF0", "R0"), OFF1_vs_R1=mdiff("OFF1", "R1"))
            rec.update(analyse(B, rv, s, swi, snaps, recs.get(s), marked.get(s)))
            rec["score"] = dict(OFF0_vs_R0=strip_tag(scores.get("OFF0")) == strip_tag(scores.get("R0")) and "error" not in (scores.get("R0") or {}),
                                OFF1_vs_R1=strip_tag(scores.get("OFF1")) == strip_tag(scores.get("R1")) and "error" not in (scores.get("R1") or {}),
                                errors={k: v.get("error") for k, v in scores.items() if isinstance(v, dict) and v.get("error")},
                                N21_soft_e1=scores.get("N21_soft_e1"),
                                N21_soft_only=({k: scores["N21_soft_only"].get(k) for k in ("n_foci_total", "infratentorial_accepted", "multifocality_0_4")}
                                               if isinstance(scores.get("N21_soft_only"), dict) else None))
        rec["seconds_total"] = round(time.time() - t0, 1)
        json.dump(rec, open(po, "w"), indent=1, default=str)
        shutil.rmtree(clone, ignore_errors=True); shutil.rmtree(os.path.join(Wd, f"_snap_{s}_{os.getpid()}"), ignore_errors=True)
        idn = rec.get("identical") or {}
        print(s, "identical", {k: all(v.values()) for k, v in idn.items()}, "lost", rec.get("lesions_lost"), "extra", (rec.get("objects") or {}).get("extra_N21"),
              f"{rec['seconds_total']}s", flush=True)
        if stop:
            return 6
    return 0


def analyse(B, rv, s, swi, snaps, rec, marked):
    grid = CR.Grid(swi); grid.sid = s
    SS = {k: CR.study_sets(grid, d, d) for k, d in snaps.items() if k in ("R0", "R1", "N21", "ARMB")}
    GG = {k: Gen(grid.load(os.path.join(snaps[k], f"{s}_gen.nii.gz"))) for k in SS}
    vv = float(np.prod(np.abs(np.diag(grid.affine)[:3])))
    out = {}
    # objects
    oR1, oN, oR0 = (MV.objects(SS[k]["shown"]) for k in ("R1", "N21", "R0"))
    extra = FA.ranks_of(SS["N21"], sorted(set(oN) - set(np.unique(SS["N21"]["shown"][(SS["N21"]["shown"] > 0) & (SS["R1"]["shown"] > 0)]).tolist())))
    rowsN = SS["N21"].get("shown_rows") or {}
    out["objects"] = dict(R0_shown=len(oR0), R1_shown=len(oR1), N21_shown=len(oN), extra_N21=len(extra),
                          extra_N21_top30=sum(1 for r in extra if r <= 30), extra_N21_top50=sum(1 for r in extra if r <= 50),
                          giant_R1=sum(1 for v in oR1.values() if len(v) * vv > GIANT_MM3), giant_N21=sum(1 for v in oN.values() if len(v) * vv > GIANT_MM3),
                          N21_e1_soft_shown=sum(1 for r in rowsN.values() if str(r.get("soft_rule_first") or "").startswith("E1@")),
                          R1_objects_identical_in_N21=sum(1 for v in oR1.values() if v in set(oN.values())))
    # (b) soft E1 with a hard core: every E1-excluded N21 object has >= 50 % infratentorial voxels; every E1-soft shown object < 50 %
    SEGc = grid.load(os.path.join(os.path.dirname(os.path.dirname(swi)), "work", f"{s}_seg_swispace.nii.gz")); INFRA = (7, 8, 46, 47, 16, 15)   # labels: the clone's copy (Pensieve exams too)
    XN = grid.load(os.path.join(snaps["N21"], f"{s}_excluded.nii.gz")); LN = SS["N21"]["shown"]
    xr = MV.rows(os.path.join(snaps["N21"], f"{s}_excluded.csv")) if os.path.exists(os.path.join(snaps["N21"], f"{s}_excluded.csv")) else []
    hard = [float(np.isin(SEGc[XN == int(r["excl_id"])], INFRA).mean()) for r in xr if str(r.get("rule_version", "")).startswith("E1@") and XN is not None]
    soft = [float(np.isin(SEGc[LN == int(i)], INFRA).mean()) for i, r in rowsN.items() if str(r.get("soft_rule_first") or "").startswith("E1@")]
    out["e1_core"] = dict(hard_deleted=len(hard), hard_min_infra_frac=round(min(hard), 3) if hard else None, hard_below_050=sum(1 for v in hard if v < 0.5),
                          soft_shown=len(soft), soft_max_infra_frac=round(max(soft), 3) if soft else None, soft_at_or_above_050=sum(1 for v in soft if v >= 0.5))
    # outlines
    ext = {k: MV.objects(grid.load(os.path.join(snaps[k], f"{s}_candidates_extent.nii.gz"))) for k in ("R0", "R1", "N21")}
    def outl(ka):
        inv = {v: i for i, v in oN.items()}; ds = []; changed_core = 0
        for i, v in (oR1 if ka == "R1" else oR0).items():
            j = inv.get(v)
            if j is None:
                changed_core += 1; continue
            ds.append(dice(ext[ka].get(i, frozenset()), ext["N21"].get(j, frozenset())))
        return dict(objects=len(oR1 if ka == "R1" else oR0), identical_core=len(ds), core_changed=changed_core,
                    extent_identical=sum(1 for d in ds if d == 1.0), extent_dice_lt_095=sum(1 for d in ds if d < 0.95),
                    extent_dice_min=round(min(ds), 4) if ds else None)
    out["outlines"] = dict(R1_vs_N21=outl("R1"), R0_vs_N21=outl("R0"))
    # lesions
    les = []
    if rec is not None:
        SEG = grid.load(os.path.join(B, "work", f"{s}_seg_swispace.nii.gz"))
        marks = []
        for l in rec.get("lesions") or []:
            mm = to_mark(l); fp = CR.footprint(mm, grid.shape)
            ob = sorted(CR.match(fp, SS["ARMB"]["shown"], grid, centroids=SS["ARMB"]["centroids"].get("shown")))
            marks.append(dict(m=mm, fp=fp, objects=ob, territory=PA.territory(fp, SEG, grid), hemi=mm.get("hemisphere")))
        for gi, g in enumerate(PA.group_lesions(marks, np.array(grid.shape)) if marks else [], 1):
            f = {k: lesion_fate([mark_fate(marks[i]["fp"], SS[k], GG[k], grid, k) for i in g]) for k in ("R0", "R1", "N21")}
            les.append(dict(source="free_read", lesion=gi, **{k: dict(cls=f[k]["cls"], rank=f[k].get("rank"), flagged=f[k].get("flagged"),
                                                                        rules=f[k].get("rules"), stage=f[k].get("stage")) for k in f}))
    if marked:
        mk = {str(m.get("missed_id")): m for m in RC.study_marks(rv, s)}
        for x in marked:
            got = {}
            for k in ("R0", "R1", "N21"):
                ids = set()
                for mid in x["marks"]:
                    m = mk.get(str(mid))
                    if m is not None:
                        ids |= set(CR.match(CR.footprint(m, grid.shape), SS[k]["shown"], grid, centroids=SS[k]["centroids"].get("shown")))
                rk = FA.ranks_of(SS[k], sorted(ids))
                got[k] = dict(cls="shown" if ids else "not_shown", rank=min(rk) if rk else None)
            les.append(dict(source="marked", lesion=x["lesion"], five_class=x.get("five_class"), **got))
    out["lesions"] = les
    out["lesions_lost"] = sum(1 for x in les if x["R1"]["cls"] == "shown" and x["N21"]["cls"] != "shown")
    return out


def summ(v):
    return dict(n=len(v), total=int(sum(v)), mean=round(float(np.mean(v)), 2) if v else None, median=float(np.median(v)) if v else None, max=int(max(v)) if v else None)


def cmd_summary(a):
    O = os.path.abspath(os.path.expanduser(a.out))
    per = [json.load(open(p)) for p in sorted(glob.glob(os.path.join(O, "per", "*.json")))]
    done = [r for r in per if "lesions" in r]
    def lesblock(src, keep=lambda r: True):
        L = [x for r in done if keep(r) for x in r["lesions"] if x["source"] == src]
        sh = lambda k: [x for x in L if x[k]["cls"] == "shown"]  # noqa: E731
        new = [x for x in L if x["R1"]["cls"] != "shown" and x["N21"]["cls"] == "shown"]
        rk = sorted(x["N21"]["rank"] for x in new)
        return dict(lesions=len(L), shown_R0=len(sh("R0")), shown_R1=len(sh("R1")), shown_N21=len(sh("N21")),
                    within_top30={k: sum(1 for x in sh(k) if x[k]["rank"] <= 30) for k in ("R0", "R1", "N21")},
                    within_top50={k: sum(1 for x in sh(k) if x[k]["rank"] <= 50) for k in ("R0", "R1", "N21")},
                    lost_R1_to_N21=sum(1 for x in L if x["R1"]["cls"] == "shown" and x["N21"]["cls"] != "shown"),
                    lost_R0_to_N21=sum(1 for x in L if x["R0"]["cls"] == "shown" and x["N21"]["cls"] != "shown"),
                    newly_shown_vs_R1=len(new), newly_shown_ranks=rk, newly_shown_top30=sum(1 for v in rk if v <= 30), newly_shown_top50=sum(1 for v in rk if v <= 50),
                    newly_shown_from_R1_class=dict(Counter(x["R1"]["cls"] for x in new)),
                    newly_shown_flagged=sum(1 for x in new if x["N21"].get("flagged")))
    keeps = {"all": lambda r: True, "excluding_Study-027": lambda r: r["study"] != "Study-027"}
    ob = lambda k, keep: summ([r["objects"][k] for r in done if keep(r)])  # noqa: E731
    o_sum = lambda blk, k: sum(r["outlines"][blk][k] for r in done)  # noqa: E731
    e1 = [r["e1_core"] for r in done]
    e1_summary = dict(hard_deleted=sum(x["hard_deleted"] for x in e1), hard_below_050=sum(x["hard_below_050"] for x in e1),
                      hard_min_infra_frac=min((x["hard_min_infra_frac"] for x in e1 if x["hard_min_infra_frac"] is not None), default=None),
                      soft_shown=sum(x["soft_shown"] for x in e1), soft_at_or_above_050=sum(x["soft_at_or_above_050"] for x in e1),
                      soft_max_infra_frac=max((x["soft_max_infra_frac"] for x in e1 if x["soft_max_infra_frac"] is not None), default=None))
    fr = [x for r in done for x in r["lesions"] if x["source"] == "free_read"]
    e1_les = [dict(R1=x["R1"]["cls"], N21=x["N21"]["cls"], N21_rank=x["N21"]["rank"], N21_flagged=x["N21"].get("flagged"))
              for x in fr if x["R1"]["cls"] == "removed_by_rule" and "E1" in (x["R1"].get("rules") or [])]
    out = dict(tool=TOOL, run_at=time.strftime("%Y-%m-%d %H:%M:%S"), label="development data, not a validation result; free-read reference = single reader (R2)",
               excluded=EXCLUDED, exams_requested=len(per), exams_completed=len(done),
               blocked_or_failed=[dict(study=r["study"], status=r.get("status") or {k: v.get("status") for k, v in r.get("runs", {}).items() if v.get("status")}) for r in per if r not in done],
               free_read_exams=sum(1 for r in done if r["free_read"]), marked_exams=sum(1 for r in done if r["marked"]),
               switches_off=dict(OFF0_vs_R0_identical_exams=sum(1 for r in done if all(r["identical"]["OFF0_vs_R0"].values())),
                                 OFF1_vs_R1_identical_exams=sum(1 for r in done if all(r["identical"]["OFF1_vs_R1"].values())), of=len(done),
                                 files_compared=sorted(next(iter(done))["identical"]["OFF0_vs_R0"]) if done else []),
               lesions={src: {n: lesblock(src, f) for n, f in keeps.items()} for src in ("free_read", "marked")},
               objects={n: {k: ob(k, f) for k in ("R0_shown", "R1_shown", "N21_shown", "extra_N21", "extra_N21_top30", "extra_N21_top50", "giant_R1", "giant_N21",
                                                  "N21_e1_soft_shown", "R1_objects_identical_in_N21")} for n, f in keeps.items()},
               outlines={blk: {k: o_sum(blk, k) for k in ("objects", "identical_core", "core_changed", "extent_identical", "extent_dice_lt_095")}
                         | dict(extent_dice_min=min((r["outlines"][blk]["extent_dice_min"] for r in done if r["outlines"][blk]["extent_dice_min"] is not None), default=None))
                         for blk in ("R1_vs_N21", "R0_vs_N21")},
               manifest_diff_keys=dict(Counter(k for r in done for v in r.get("manifest_diff", {}).values() for k in v)),
               score_parity=dict(OFF0_vs_R0_identical_exams=sum(1 for r in done if r["score"]["OFF0_vs_R0"]), OFF1_vs_R1_identical_exams=sum(1 for r in done if r["score"]["OFF1_vs_R1"]),
                                 errors=sum(1 for r in done if r["score"]["errors"]), of=len(done),
                                 note="score_css.py --accept-ids (every shown object) --tag, d631e66 script on R lists vs P2.1 script on OFF lists; JSON compared without tag fields"),
               soft_e1_scoring=dict(soft_e1_objects=sum((r["score"]["N21_soft_e1"] or {}).get("objects", 0) for r in done),
                                    with_infratentorial_flag_1=sum((r["score"]["N21_soft_e1"] or {}).get("infratentorial_flag_1", 0) for r in done),
                                    with_infra_core_1=sum((r["score"]["N21_soft_e1"] or {}).get("infra_core_1", 0) for r in done),
                                    exams_with_soft_e1=sum(1 for r in done if (r["score"]["N21_soft_e1"] or {}).get("objects")),
                                    accepted_soft_e1_left_out_of_score=sum((r["score"]["N21_soft_only"] or {}).get("infratentorial_accepted") or 0 for r in done),
                                    exams_where_accepted_soft_e1_scored=sum(1 for r in done if ((r["score"]["N21_soft_only"] or {}).get("n_foci_total") or 0) > 0)),
               soft_e1_core=dict(objects=e1_summary, free_read_lesions_removed_by_E1_under_R1=e1_les),
               zone_wm_on_exams=sum(1 for r in done if ((r["runs"]["N21"].get("p21") or {}).get("zone_wm") or {}).get("zone_wm_mm") == 4.0),
               soft_e1_core_on_exams=sum(1 for r in done if (r["runs"]["N21"].get("p21") or {}).get("soft_e1_core")),
               per_exam_seconds=summ([r.get("seconds_total", 0) for r in per]),
               detector_versions=sorted({str(r["runs"][k].get("detector_version")) for r in done for k in r["runs"]}),
               definitions=dict(R0="d631e66 detector, production flags", R1="d631e66 detector, P1 new defaults", N21="P2.1 detector, P2.1 new defaults (zone +4 mm, soft E1 core)",
                                lost="shown by R1 (current new defaults) and not by N21", extra="N21 shown objects sharing no voxel with any R1 shown object",
                                outlines="albus-extent/1.2 extent of objects whose core voxel set is identical in both arms; Dice of the extents"))
    json.dump(out, open(os.path.join(O, "p21_verify_summary.json"), "w"), indent=1, default=str)
    print(json.dumps({k: v for k, v in out.items() if k != "definitions"}, indent=1, default=str)[:12000])
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run"); r.add_argument("--base", default="~/Percival_project"); r.add_argument("--workdir", required=True)
    r.add_argument("--ref-scripts", required=True); r.add_argument("--out", required=True); r.add_argument("--studies", default="")
    r.add_argument("--python", default=sys.executable); r.add_argument("--pensieve", default=""); r.add_argument("--timeout", type=int, default=7200)
    s = sub.add_parser("summary"); s.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    return cmd_run(a) if a.cmd == "run" else cmd_summary(a)


if __name__ == "__main__":
    sys.exit(main())
