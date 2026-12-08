"""p1_free_read_analysis.py - analyse the Phase A free reads (owner prompt "Analyse the Phase A free reads", read-only).

READ-ONLY for the live project: records.jsonl, review/ and work/ are only read. Detector runs happen on FRESH APFS clones in
--workdir (outside the project, local disk, not synced); review/ and work/ are fingerprinted (size + mtime) before and after
EVERY detector run and the tool stops on any change. No record is changed, added or relabelled. No training.

  runs      per free-read exam, on one fresh clone, with the branch detector (= deployed d631e66):
              NEW   the app's new defaults (pipe_env({}): CSS_CONF=0, CSS_E12_INPUTS=1, CSS_SOFT_RULES=1, CSS_SOFT_RULES_ORDER=1)
              ARMB  arm B: CSS_KEEP_ALL=1 CSS_SOFT_GATES=1 + production flags + CSS_E12_INPUTS=1 + CSS_SOFT_RULES=1 (P1 WP3 definition:
                    every exclusion rule off, generation gates G1-G3 softened; firing rules recorded per object in rule_flags)
            lists, label volumes, dropped list, generation record and the albus-extent/1.2 extent (refine as refine.run() calls it)
            are copied to --cache/<study>/<arm>/ (MRI-derived: local disk only; deleted after the results are committed).
  analyse   lesion fates for (a) production list as reviewed (live review/ + work/, read only), (b) NEW, (c) ARMB; sensitivity
            (IPW by tier, study-clustered bootstrap); top-K; agreement with R1 (candidate-based reads) and RAD (original grades).
            Writes --out/*.json (study codes and counts only) and prints counts.

Matching: clone_reconcile.MATCH_RULE (P0) exactly: footprint as stored (rect box / pen polygon filled on its slice / points),
dilated once (6-connected), overlap >= 1 voxel OR world-centroid distance <= 5 mm. Matches that rest on the centroid clause
only are counted separately. Lesions, not marks: marks are grouped with p1_analysis.group_lesions (same arm-B object, or
touching footprints in the same sulcal territory).

Usage:
  python reference_audit/tools/p1_free_read_analysis.py runs --workdir W --cache C [--studies A,B] [--python PY]
  python reference_audit/tools/p1_free_read_analysis.py analyse --cache C --plan ~/PERCIVAL_P0_RUNS/phaseA_plan/phaseA_plan.csv \
      --manifest ~/PERCIVAL_P0_RUNS/recovery/manifest_full.json --out O
Development data, not a validation result."""
import argparse
import csv
import json
import os
import shutil
import sys
import time
from collections import Counter, defaultdict

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
for p in (os.path.join(ROOT, "scripts"), HERE, os.path.join(ROOT, "unified_engine"), os.path.join(ROOT, "reference_audit", "reference_standard")):
    if p not in sys.path:
        sys.path.insert(0, p)
import clone_reconcile as CR  # noqa: E402
import p1_clone_runs as PCR  # noqa: E402
import p1_merge_verify as PMV  # noqa: E402
import p1_extent_verify as PEV  # noqa: E402
import p1_analysis as PA  # noqa: E402
import schema as S  # noqa: E402
import workflow as W  # noqa: E402

TOOL = "p1_free_read_analysis/1.0"
LABEL = "development data, not a validation result"
ARMB_FLAGS = dict(PCR.PROD_FLAGS, CSS_KEEP_ALL="1", CSS_SOFT_GATES="1", CSS_E12_INPUTS="1", CSS_SOFT_RULES="1")
EXTRA = ("work/{s}_dropped.nii.gz", "work/{s}_gen.nii.gz")
SYNCED = ("Mobile Documents", "iCloud", "Dropbox", "OneDrive", "Google Drive", "CloudStorage")
SEED = 20261206
N_BOOT = 2000
KS = (10, 20, 30, 50)


def _outside(B, d):
    return not (d == B or d.startswith(B + os.sep)) and not any(t in d for t in SYNCED)


# ----------------------------------------------------------------------------------------------------------------- runs
def cmd_runs(a):
    B = os.path.abspath(os.path.expanduser(a.base)); rv = os.path.join(B, "review")
    Wd, C = (os.path.abspath(os.path.expanduser(x)) for x in (a.workdir, a.cache))
    for d in (Wd, C):
        if not _outside(B, d):
            sys.exit("refusing: work and cache folders must be outside the project and not synced")
    ids = a.studies.split(",") if a.studies else sorted({r["study"] for r in W.load(B) if r.get("phase") == "A"})
    det = os.path.join(ROOT, "scripts", "detect_css.py"); NEW = PMV.new_defaults()
    os.makedirs(Wd, exist_ok=True); os.makedirs(C, exist_ok=True)
    fp0 = PCR.dir_fingerprint(B); log = []
    for s in ids:
        if all(os.path.exists(os.path.join(C, s, arm, "done.json")) for arm in ("NEW", "ARMB")):
            log.append(dict(study=s, status="cached")); continue
        man = CR.jread(os.path.join(rv, f"{s}_manifest.json")) or {}
        args = ((man.get("detect") or {}).get("args") or [s, "-2.5", "85", "3"])
        clone = os.path.join(Wd, f"{s}_{int(time.time())}")
        try:
            _, src = CR.clone_inputs(B, s, clone, None)
        except Exception as e:
            log.append(dict(study=s, status=f"blocked: inputs not available ({str(e)[:120]})")); shutil.rmtree(clone, ignore_errors=True); continue
        swi = next((p for p in (os.path.join(clone, "data", f"{s}_swi.nii"), os.path.join(clone, "data", f"{s}_swi.nii.gz")) if os.path.exists(p)), None)
        rec = dict(study=s, input_source=src, runs={}); stop = False
        for arm, flags in (("NEW", NEW), ("ARMB", ARMB_FLAGS)):
            before = PCR.dir_fingerprint(B)
            rc, dt, err = PCR.run(det, s, args, clone, flags, a.python, a.timeout)
            after = PCR.dir_fingerprint(B)
            rr = dict(returncode=rc, seconds=dt, live_unchanged=before == after)
            if before != after:
                rr["status"] = "LIVE FILES CHANGED - STOP"; rec["runs"][arm] = rr; stop = True; break
            if rc:
                rr["status"] = "detector failed"; rr["tail"] = err[-200:]; rec["runs"][arm] = rr; break
            dest = os.path.join(C, s, arm)
            PCR.snap(clone, s, dest)
            for pat in EXTRA:
                p = os.path.join(clone, pat.format(s=s))
                if os.path.exists(p):
                    shutil.copy2(p, os.path.join(dest, os.path.basename(p)))
            _, _, rr["barrier_voxels"], fl, _ = PEV.extent_of(clone, s, swi, dest)
            rr["flagged_ids"] = len(fl)
            with open(os.path.join(dest, "done.json"), "w") as f:
                json.dump(dict(rr, flags=flags, detector_sha256=PCR.sha(det)[:16]), f)
            rec["runs"][arm] = rr
        shutil.rmtree(clone, ignore_errors=True)
        log.append(rec)
        print(s, {k: (v.get("status") or f"ok {v['seconds']}s") for k, v in rec["runs"].items()}, flush=True)
        if stop:
            break
    out = dict(tool=TOOL, run_at=time.strftime("%Y-%m-%d %H:%M:%S"), detector_sha256=PCR.sha(det)[:16], new_defaults=NEW, armb_flags=ARMB_FLAGS,
               studies=len(ids), log=log, live_fingerprint_unchanged_overall=PCR.dir_fingerprint(B) == fp0)
    with open(os.path.join(C, "runs_log.json"), "w") as f:
        json.dump(out, f, indent=1)
    print("live unchanged overall:", out["live_fingerprint_unchanged_overall"])
    return 0 if out["live_fingerprint_unchanged_overall"] else 6


# ----------------------------------------------------------------------------------------------------------------- analyse
CLASS_ORDER = ("shown", "outline_incomplete", "removed_by_rule", "removed_by_gate", "never_generated")
STAGE_ORDER = ("outside the search zone", "not dark enough", "no ridge", "weak component without a strong seed",
               "seeded component, not kept (hemisphere split)", "seed kept at generation, object dropped by a hard gate")
STAGE_SHORT = {"outside the search zone": "zone", "not dark enough": "darkness", "no ridge": "ridge",
               "weak component without a strong seed": "seed", "seeded component, not kept (hemisphere split)": "seed (hemisphere split)",
               "seed kept at generation, object dropped by a hard gate": "seed kept, hard gate"}


def to_mark(l):
    """free-read lesion entry -> the mark representation of review/<ID>_missed_by_<name>.csv (points = JSON strokes of [i, j, k])"""
    pts = l.get("points") or []
    if pts and isinstance(pts[0], (list, tuple)) and len(pts[0]) == 3 and all(isinstance(v, (int, float)) for v in pts[0]):
        pts = [pts]                                         # a single stroke stored flat
    return dict(shape=l.get("shape") or "point", plane=l.get("plane") or "", slice=l.get("slice"), points=json.dumps(pts),
                can_i=l.get("can_i"), can_j=l.get("can_j"), can_k=l.get("can_k"), hemisphere=l.get("hemisphere"), id=l.get("id"))


class Gen:
    """generation record of one arm (work/<ID>_gen.nii.gz bits, p1_analysis.STEP_BITS) + the per-mark stage (p1_analysis.stages logic)"""

    def __init__(self, G):
        from scipy import ndimage as ndi
        self.G = None if G is None else G.astype(np.uint8)
        if self.G is None:
            return
        zone = (self.G & 1) > 0
        weak = zone & ((self.G & 8) > 0) & ((self.G & 32) > 0)
        strong = zone & ((self.G & 16) > 0) & ((self.G & 64) > 0)
        self.wl, _ = ndi.label(weak, structure=np.ones((3, 3, 3), bool))
        self.seeded = set(np.unique(self.wl[strong]).tolist()) - {0}

    def stage(self, fp):
        from scipy import ndimage as ndi
        if self.G is None or not len(fp):
            return "blocked: no generation record"
        M = np.zeros(self.G.shape, bool); M[tuple(fp.T)] = True; D = ndi.binary_dilation(M)
        b = self.G[D]
        if ((b & 128) > 0).any():
            return STAGE_ORDER[5]
        if not ((b & 1) > 0).any():
            return STAGE_ORDER[0]
        if not (((b & 1) > 0) & ((b & 8) > 0)).any():
            return STAGE_ORDER[1]
        if not (((b & 1) > 0) & ((b & 8) > 0) & ((b & 32) > 0)).any():
            return STAGE_ORDER[2]
        comps = set(np.unique(self.wl[D]).tolist()) - {0}
        return STAGE_ORDER[3] if not (comps & self.seeded) else STAGE_ORDER[4]


def ranks_of(S, ids):
    out = []
    for i in ids:
        r = S["shown_rows"].get(str(i)) or {}
        try:
            out.append(int(float(r.get("cand_id", i))))
        except (TypeError, ValueError):
            out.append(int(i))
    return out


def mark_fate(fp, S, gen, grid, arm):
    """one mark under one arm -> dict(cls, rules, gates, stage, rank, flagged, centroid_only)"""
    f = CR.fate(fp, S, grid)
    ov = {k: CR.match(fp, S[k], grid, centroid_mm=0) for k in ("shown", "excl", "drop", "extent") if S.get(k) is not None}
    d = dict(rules=[], gates=[], stage=None, rank=None, flagged=False, soft_gate=False, armb_rules=[])
    if f["shown"]:
        d["cls"] = "shown"; d["rank"] = min(ranks_of(S, f["shown"]))
        rows = [S["shown_rows"].get(str(i)) or {} for i in f["shown"]]
        if arm == "ARMB":
            # arm B keeps every generated object: record what production would do to the best of them (no rule / soft gate / rules)
            clean = [r for r in rows if not str(r.get("rule_flags") or "").strip() and not str(r.get("soft_gate_fail") or "").strip()]
            d["armb_clean"] = bool(clean)
            if not clean:
                d["soft_gate"] = all(str(r.get("soft_gate_fail") or "").strip() for r in rows)
                d["armb_rules"] = sorted({x.split("@")[0] for r in rows for x in str(r.get("rule_flags") or "").replace(";", "|").replace(",", "|").split("|") if x.strip()})
                d["armb_soft_gates"] = sorted({str(r.get("soft_gate_fail")).strip() for r in rows if str(r.get("soft_gate_fail") or "").strip()})
        else:
            unfl = [r for r in rows if not str(r.get("soft_rule_first") or "").strip()]
            d["flagged"] = not unfl
            if d["flagged"]:
                d["rules"] = sorted({str(r.get("soft_rule_first")).split("@")[0] for r in rows})
        d["centroid_only"] = not ov.get("shown")
    elif f["extent"]:
        d["cls"] = "outline_incomplete"; d["centroid_only"] = not ov.get("extent")
    elif f["excl"]:
        d["cls"] = "removed_by_rule"; d["rules"] = f["excl_rules"]; d["centroid_only"] = not ov.get("excl")
    elif f["drop"]:
        d["cls"] = "removed_by_gate"; d["gates"] = f["gates"]; d["centroid_only"] = not ov.get("drop")
    else:
        d["cls"] = "never_generated"; d["stage"] = gen.stage(fp); d["centroid_only"] = False
    return d


def lesion_fate(fates):
    """the best class any mark of the lesion reaches (P0 lesion rule: shown when any of its marks is shown)"""
    best = min(fates, key=lambda x: CLASS_ORDER.index(x["cls"]))
    same = [x for x in fates if x["cls"] == best["cls"]]
    out = dict(cls=best["cls"], rules=sorted({r for x in same for r in x.get("rules") or []}), gates=sorted({g for x in same for g in x.get("gates") or []}),
               centroid_only=all(x.get("centroid_only") for x in same))
    if best["cls"] == "shown":
        out["rank"] = min(x["rank"] for x in same)
        out["flagged"] = all(x.get("flagged") for x in same)
        if "armb_clean" in best:
            out["armb_clean"] = any(x.get("armb_clean") for x in same)
            if not out["armb_clean"]:
                out["armb_rules"] = sorted({r for x in same for r in x.get("armb_rules") or []})
                out["armb_soft_gates"] = sorted({r for x in same for r in x.get("armb_soft_gates") or []})
                out["armb_soft_gate_only"] = all(x.get("soft_gate") and not x.get("armb_rules") for x in same)
    if best["cls"] == "never_generated":
        st = [x["stage"] for x in same if x["stage"] in STAGE_ORDER]
        out["stage"] = max(st, key=STAGE_ORDER.index) if st else (same[0]["stage"] or "blocked")
    return out


def wkappa(pairs, k=3, weights="linear"):
    if not pairs:
        return None
    O = np.zeros((k, k))
    for a, b in pairs:
        O[a, b] += 1
    n = O.sum(); E = np.outer(O.sum(1), O.sum(0)) / n
    i, j = np.indices((k, k))
    Wt = np.abs(i - j) / (k - 1) if weights == "linear" else ((i - j) / (k - 1)) ** 2
    if weights == "none":
        Wt = (i != j).astype(float)
    den = (Wt * E).sum()
    return None if den == 0 else round(float(1 - (Wt * O).sum() / den), 4)


def boot_strat(units_by_study, design, stat, n=N_BOOT, seed=SEED):
    """study-clustered bootstrap, resampling studies within each design stratum (A1, A3-pos, A3-neg) -> [lo, hi] 95 %"""
    rng = np.random.default_rng(seed); strata = defaultdict(list)
    for s in units_by_study:
        strata[design[s]].append(s)
    vals = []
    for _ in range(n):
        pick = [st[i] for st in strata.values() for i in rng.integers(0, len(st), len(st))]
        v = stat(pick)
        if v is not None and np.isfinite(v):
            vals.append(v)
    return [round(float(np.percentile(vals, 2.5)), 4), round(float(np.percentile(vals, 97.5)), 4)] if vals else None


def ratio(pick, U, w, key):
    num = den = 0.0
    for s in pick:
        for u in U[s]:
            den += w[s]; num += w[s] * bool(u[key])
    return num / den if den else None


def sens_block(U, w1, w, design, key):
    """U: {study: [unit dict]} -> weighted + unweighted ratio with stratified clustered bootstrap CIs"""
    studies = [s for s in U if U[s]]
    if not studies:
        return dict(n_units=0)
    n = sum(len(U[s]) for s in studies); k = sum(bool(u[key]) for s in studies for u in U[s])
    return dict(n_units=n, n_detected=k, n_studies=len(studies),
                weighted=round(ratio(studies, U, w, key), 4), weighted_ci95=boot_strat({s: 1 for s in studies}, design, lambda p: ratio(p, U, w, key)),
                unweighted=round(k / n, 4), unweighted_ci95=boot_strat({s: 1 for s in studies}, design, lambda p: ratio(p, U, w1, key)))


def cmd_analyse(a):
    from scipy import ndimage as ndi  # noqa: F401
    B = os.path.abspath(os.path.expanduser(a.base)); rv, wk = os.path.join(B, "review"), os.path.join(B, "work")
    C, O = (os.path.abspath(os.path.expanduser(x)) for x in (a.cache, a.out))
    if not _outside(B, O):
        sys.exit("refusing: output must be outside the project")
    os.makedirs(O, exist_ok=True)
    fp0 = PCR.dir_fingerprint(B)
    P_ = os.path.join(B, "percival", "reference_standard", "records.jsonl"); st0 = os.stat(P_)
    recs = [r for r in W.load(B) if r.get("phase") == "A"]
    chain = W.verify_chain(B)
    # ---- design: tiers from the Mac-local plan, A3 strata + pool sizes re-derived in memory with workflow.plan (same inputs)
    plan_rows = {r["study"]: r for r in csv.DictReader(open(a.plan))}
    gp = os.path.join(rv, "radiologist_grades.csv")
    grades = {r.get("study_id"): r for r in csv.DictReader(open(gp))}
    re_rows = W.plan(json.load(open(a.manifest)), grades)
    re_tier = {r["study"]: r["tier"] for r in re_rows}
    plan_reproduced = all(re_tier.get(s) == r["tier"] for s, r in plan_rows.items())
    pool = Counter(r["stratum"] for r in re_rows if r["tier"] in ("A3", "-"))
    strat = {r["study"]: r["stratum"] for r in re_rows}
    nsamp = {"pos": W.SAMPLE_POS, "neg": W.SAMPLE_NEG}
    design, w, w1 = {}, {}, {}
    for r in recs:
        s = r["study"]; t = plan_rows[s]["tier"]
        if t == "A1":
            design[s] = "A1"; w[s] = 1.0
        elif t == "A3":
            design[s] = f"A3-{strat[s]}"; w[s] = pool[strat[s]] / nsamp[strat[s]]
        else:
            design[s] = t; w[s] = 1.0
        w1[s] = 1.0
    design_out = dict(plan_reproduced_in_memory=plan_reproduced, n_by_design=dict(Counter(design.values())),
                      weights={d: round(next(w[s] for s in design if design[s] == d), 4) for d in set(design.values())},
                      a3_pool_sizes=dict(pool), a3_sample_sizes=nsamp,
                      population_represented="tiers A1 + A3-sampled concordant exams (91 of 117); the 26 A2 exams were not free-read and are not represented")
    # ---- R1 (candidate-based reads) and RAD
    leg = W.legacy_finals(B)
    per_lesion, per_hemi, per_study, r1_units_all, kappa_r1, kappa_rad = [], [], [], [], [], []
    blocked = []
    only = set(a.studies.split(",")) if a.studies else None
    excl = set(x for x in getattr(a, "exclude", "").split(",") if x)
    for r in sorted(recs, key=lambda x: x["study"]):
        s = r["study"]
        if (only and s not in only) or s in excl:
            continue
        swi = os.path.join(B, "data", f"{s}_swi.nii")
        if not os.path.exists(swi):
            blocked.append(dict(study=s, reason="no SWI on the Mac")); continue
        grid = CR.Grid(swi); grid.sid = s
        arms = {"a": (rv, wk), "b": (os.path.join(C, s, "NEW"),) * 2, "c": (os.path.join(C, s, "ARMB"),) * 2}
        SS, GG, missing = {}, {}, []
        for k, (r_, w_) in arms.items():
            if k != "a" and not os.path.exists(os.path.join(r_, "done.json")):
                missing.append(k); continue
            SS[k] = CR.study_sets(grid, r_, w_)
            GG[k] = Gen(grid.load(os.path.join(w_, f"{s}_gen.nii.gz")))
        if missing:
            blocked.append(dict(study=s, reason=f"clone arm(s) {missing} not available"))
        SEG = grid.load(os.path.join(wk, f"{s}_seg_swispace.nii.gz"))
        marks = []
        for l in r.get("lesions") or []:
            m = to_mark(l); fp = CR.footprint(m, grid.shape)
            objs = sorted(CR.match(fp, SS["c"]["shown"], grid, centroids=SS["c"]["centroids"].get("shown"))) if "c" in SS else []
            marks.append(dict(m=m, fp=fp, objects=objs, territory=PA.territory(fp, SEG, grid), hemi=m.get("hemisphere")))
        groups = PA.group_lesions(marks, np.array(grid.shape)) if marks else []
        groups_fp = PA.group_lesions([dict(mm, objects=[]) for mm in marks], np.array(grid.shape)) if marks else []   # sensitivity: footprint + territory only
        # R1 units: called production objects + active marks
        r1 = [(c, p) for c, p in leg.get(s, []) if c == "R1"]
        r1_name = os.path.basename(r1[0][1])[len(s) + len("_final_"):-5] if r1 else None
        called = []
        if r1_name:
            called = [str(x.get("cand_id")) for x in CR.rows(os.path.join(rv, f"{s}_calls_{r1_name}.csv")) if CR.norm_call(x.get("call")) == "cSS"] \
                if hasattr(CR, "norm_call") else [str(x.get("cand_id")) for x in CR.rows(os.path.join(rv, f"{s}_calls_{r1_name}.csv")) if str(x.get("call")).strip() == "cSS"]
        r1_marks = [m for m in CR.rows(os.path.join(rv, f"{s}_missed_by_{r1_name}.csv")) if (m.get("status") or "active") == "active"] if r1_name else []
        labP = SS["a"]["shown"]
        Lcalled = np.where(np.isin(labP, [int(float(c)) for c in called]), labP, 0) if called and labP is not None else None
        Mr1 = np.zeros(grid.shape, np.int32); r1fp = []
        for i, m in enumerate(r1_marks, 1):
            f_ = CR.footprint(m, grid.shape); r1fp.append(f_)
            if len(f_):
                Mr1[tuple(f_.T)] = i
        cMr1 = CR.label_centroids(Mr1, grid) if r1_marks else {}
        cLc = CR.label_centroids(Lcalled, grid) if Lcalled is not None else {}
        # R2 lesions
        r2_hit_r1 = set()           # R1 unit keys touched by R2 marks
        for gi, g in enumerate(groups, 1):
            F = {k: [mark_fate(marks[i]["fp"], SS[k], GG[k], grid, "ARMB" if k == "c" else k) for i in g] for k in SS}
            hemi = Counter(marks[i]["hemi"] for i in g).most_common(1)[0][0]
            r1c, r1m = set(), set()
            for i in g:
                if Lcalled is not None:
                    r1c |= set(CR.match(marks[i]["fp"], Lcalled, grid, centroids=cLc))
                if r1_marks:
                    r1m |= set(CR.match(marks[i]["fp"], Mr1, grid, centroids=cMr1))
            r2_hit_r1 |= {("o", x) for x in r1c} | {("m", x) for x in r1m}
            rec = dict(study=s, lesion=gi, n_marks=len(g), hemisphere=hemi, design=design[s],
                       fate={k: lesion_fate(F[k]) for k in F}, r1_called_or_marked=bool(r1c or r1m), r1_called=bool(r1c), r1_marked=bool(r1m))
            per_lesion.append(rec)
        # R1 lesion units (union-find: an R1 mark joins a called object it matches, or another R1 mark it matches)
        units = [("o", int(float(c))) for c in called] + [("m", i) for i in range(1, len(r1_marks) + 1)]
        par = {u: u for u in units}

        def fnd(u):
            while par[u] != u:
                par[u] = par[par[u]]; u = par[u]
            return u
        for i, f_ in enumerate(r1fp, 1):
            if Lcalled is not None:
                for o in CR.match(f_, Lcalled, grid, centroids=cLc):
                    if ("o", o) in par:
                        par[fnd(("m", i))] = fnd(("o", o))
            for j in CR.match(f_, Mr1, grid, centroids=cMr1):
                if j != i and ("m", j) in par:
                    par[fnd(("m", i))] = fnd(("m", j))
        ug = defaultdict(list)
        for u in units:
            ug[fnd(u)].append(u)
        for members in ug.values():
            r1_units_all.append(dict(study=s, kinds=sorted({m[0] for m in members}), marked_by_r2=any(m in r2_hit_r1 for m in members)))
        # hemispheres
        lf = None
        if r1:
            lf = S.legacy_from_final(s, "R1", json.load(open(r1[0][1])))
        for h in S.HEMIS:
            b = (r.get("hemispheres") or {}).get(h) or {}
            g2 = b.get("grade") if b.get("state") == "graded" else None
            les_h = [x for x in per_lesion if x["study"] == s and x["hemisphere"] == h]
            per_hemi.append(dict(study=s, hemisphere=h, design=design[s], r2_grade=g2, n_lesions=len(les_h),
                                 detected={k: any(x["fate"][k]["cls"] == "shown" for x in les_h) for k in ("a", "b") if k in SS},
                                 topk={k: {K: any(x["fate"][k]["cls"] == "shown" and x["fate"][k]["rank"] <= K for x in les_h) for K in KS} for k in ("a", "b") if k in SS}))
            if g2 is not None and lf is not None:
                gl = ((lf.get("hemispheres") or {}).get(h) or {})
                v = gl.get("grade") if gl.get("state", "graded") == "graded" else None
                if v is not None and int(v) in (0, 1, 2):
                    kappa_r1.append((s, int(g2), int(v)))
            gr = (grades.get(s) or {}).get(h)
            if g2 is not None and str(gr).strip() not in ("", "None"):
                try:
                    if int(float(gr)) in (0, 1, 2):
                        kappa_rad.append((s, int(g2), int(float(gr))))
                except ValueError:
                    pass
        per_study.append(dict(study=s, n_marks=len(marks), n_lesions=len(groups), n_lesions_footprint_only_grouping=len(groups_fp), arms=sorted(SS), r1_present=bool(r1_name),
                              r1_called=len(called), r1_marks=len(r1_marks)))
        print(s, "marks", len(marks), "lesions", len(groups), {k: Counter(x["fate"][k]["cls"] for x in per_lesion if x["study"] == s).most_common() for k in SS}, flush=True)
    # ------------------------------------------------------------------ fates
    def fate_table(k):
        L = [x for x in per_lesion if k in x["fate"]]
        cls = Counter(x["fate"][k]["cls"] for x in L)
        rules = Counter(r for x in L if x["fate"][k]["cls"] == "removed_by_rule" for r in x["fate"][k]["rules"])
        rule_first = Counter("|".join(x["fate"][k]["rules"]) for x in L if x["fate"][k]["cls"] == "removed_by_rule")
        gates = Counter("|".join(x["fate"][k]["gates"]) for x in L if x["fate"][k]["cls"] == "removed_by_gate")
        stages = Counter(STAGE_SHORT.get(x["fate"][k].get("stage"), x["fate"][k].get("stage")) for x in L if x["fate"][k]["cls"] == "never_generated")
        out = dict(n_lesions=len(L), by_class={c: cls.get(c, 0) for c in CLASS_ORDER}, removed_by_rule_rules=dict(rules),
                   removed_by_rule_rule_sets=dict(rule_first), removed_by_gate_gates=dict(gates), never_generated_stage=dict(stages),
                   centroid_only_matches=sum(1 for x in L if x["fate"][k]["cls"] != "never_generated" and x["fate"][k]["centroid_only"]))
        if k == "b":
            sh = [x for x in L if x["fate"][k]["cls"] == "shown"]
            out["shown_unflagged"] = sum(1 for x in sh if not x["fate"][k]["flagged"])
            out["shown_flagged_only"] = sum(1 for x in sh if x["fate"][k]["flagged"])
            out["shown_flagged_rules"] = dict(Counter(r for x in sh if x["fate"][k]["flagged"] for r in x["fate"][k]["rules"]))
            out["shown_within_budget_50"] = sum(1 for x in sh if x["fate"][k]["rank"] <= 50)
        if k == "c":
            sh = [x for x in L if x["fate"][k]["cls"] == "shown"]
            out["armb_shown_no_rule_no_soft_gate"] = sum(1 for x in sh if x["fate"][k].get("armb_clean"))
            out["armb_shown_soft_gate_only"] = sum(1 for x in sh if not x["fate"][k].get("armb_clean") and x["fate"][k].get("armb_soft_gate_only"))
            out["armb_shown_rules_fire"] = dict(Counter(r for x in sh if not x["fate"][k].get("armb_clean") for r in x["fate"][k].get("armb_rules") or []))
            out["armb_shown_soft_gates"] = dict(Counter(g for x in sh if not x["fate"][k].get("armb_clean") for g in x["fate"][k].get("armb_soft_gates") or []))
        return out
    fates = {k: fate_table(k) for k in ("a", "b", "c")}
    trans = Counter((x["fate"]["a"]["cls"], x["fate"]["b"]["cls"]) for x in per_lesion if "b" in x["fate"])
    trans_ac = Counter((x["fate"]["a"]["cls"], x["fate"]["c"]["cls"]) for x in per_lesion if "c" in x["fate"])
    # ------------------------------------------------------------------ sensitivity
    sens = {}
    for k in ("a", "b"):
        UL = defaultdict(list)
        for x in per_lesion:
            if k in x["fate"]:
                UL[x["study"]].append(dict(det=x["fate"][k]["cls"] == "shown", **{f"top{K}": x["fate"][k]["cls"] == "shown" and x["fate"][k]["rank"] <= K for K in KS}))
        UH = defaultdict(list); UP = defaultdict(list); hemi_pos_nomark = 0; pat_pos_nomark = 0
        for h in per_hemi:
            if k in h["detected"] and (h["r2_grade"] or 0) >= 1:
                if h["n_lesions"] == 0:
                    hemi_pos_nomark += 1; continue
                UH[h["study"]].append(dict(det=h["detected"][k], **{f"top{K}": h["topk"][k][K] for K in KS}))
        for s in {h["study"] for h in per_hemi}:
            hs = [h for h in per_hemi if h["study"] == s and k in h["detected"]]
            if any((h["r2_grade"] or 0) >= 1 for h in hs):
                if not any(h["n_lesions"] for h in hs):
                    pat_pos_nomark += 1; continue
                UP[s].append(dict(det=any(h["detected"][k] for h in hs), **{f"top{K}": any(h["topk"][k][K] for h in hs) for K in KS}))
        for U in (UL, UH, UP):
            for s in design:
                U.setdefault(s, [])
        sens[k] = dict(lesion=sens_block(UL, w1, w, design, "det"), hemisphere=sens_block(UH, w1, w, design, "det"), patient=sens_block(UP, w1, w, design, "det"),
                       positive_hemispheres_without_marks_excluded=hemi_pos_nomark, positive_patients_without_marks_excluded=pat_pos_nomark,
                       top_k={f"K={K}": dict(lesion=sens_block(UL, w1, w, design, f"top{K}"), hemisphere=sens_block(UH, w1, w, design, f"top{K}"),
                                             patient=sens_block(UP, w1, w, design, f"top{K}")) for K in KS})
    # ------------------------------------------------------------------ agreement
    def kap(pairs, wt):
        v = wkappa([(a_, b_) for _, a_, b_ in pairs], weights=wt)
        studies = sorted({s for s, _, _ in pairs}); by = defaultdict(list)
        for s, a_, b_ in pairs:
            by[s].append((a_, b_))
        rng = np.random.default_rng(SEED); bs = []
        for _ in range(N_BOOT):
            pk = [studies[i] for i in rng.integers(0, len(studies), len(studies))]
            kk = wkappa([p for s in pk for p in by[s]], weights=wt)
            if kk is not None:
                bs.append(kk)
        return dict(kappa=v, ci95=[round(float(np.percentile(bs, 2.5)), 4), round(float(np.percentile(bs, 97.5)), 4)] if bs else None)

    def agree(pairs, other):
        M = np.zeros((3, 3), int)
        for _, a_, b_ in pairs:
            M[a_, b_] += 1
        return dict(n_hemispheres=len(pairs), n_studies=len({s for s, _, _ in pairs}), linear_weighted=kap(pairs, "linear"), quadratic_weighted=kap(pairs, "quadratic"),
                    unweighted=kap(pairs, "none"), exact_agreement=round(float(np.trace(M) / M.sum()), 4) if M.sum() else None,
                    presence_agreement=round(float(sum((a_ > 0) == (b_ > 0) for _, a_, b_ in pairs) / len(pairs)), 4) if pairs else None,
                    table_rows_R2_cols_other=M.tolist(), other=other)
    agreement = dict(
        r2_lesions_not_called_or_marked_by_r1=sum(1 for x in per_lesion if not x["r1_called_or_marked"]),
        r2_lesions_called_by_r1=sum(1 for x in per_lesion if x["r1_called"]), r2_lesions_marked_by_r1=sum(1 for x in per_lesion if x["r1_marked"]),
        r2_lesions_total=len(per_lesion),
        r2_lesions_not_called_or_marked_by_r1_by_fate_a=dict(Counter(x["fate"]["a"]["cls"] for x in per_lesion if not x["r1_called_or_marked"])),
        r1_lesion_units_total=len(r1_units_all), r1_lesion_units_not_marked_by_r2=sum(1 for u in r1_units_all if not u["marked_by_r2"]),
        r1_units_by_kind={"+".join(k): v for k, v in Counter(tuple(u["kinds"]) for u in r1_units_all).items()},
        r1_units_not_marked_by_r2_by_kind={"+".join(k): v for k, v in Counter(tuple(u["kinds"]) for u in r1_units_all if not u["marked_by_r2"]).items()},
        hemisphere_r2_vs_r1=agree(kappa_r1, "R1 hemisphere grades = score_css from R1's accepted candidates (legacy final records), not graded directly"),
        hemisphere_r2_vs_rad=agree(kappa_rad, "RAD original grades (review/radiologist_grades.csv): same person as R2, different time and method"),
        definitions=dict(r1_unit="an R1 cSS call on a production object, or an R1 missed-lesion mark; marks that match a called object or each other form one unit",
                         r2_matches_r1="any R2 mark of the lesion matches (MATCH_RULE) an R1-called production object or an R1 mark footprint"))
    # ------------------------------------------------------------------ fixes: what (b) misses, by cause
    miss_b = [x for x in per_lesion if "b" in x["fate"] and x["fate"]["b"]["cls"] != "shown"]
    cause = Counter()
    for x in miss_b:
        f = x["fate"]["b"]
        if f["cls"] == "removed_by_rule":
            cause["rule " + "|".join(f["rules"])] += 1
        elif f["cls"] == "removed_by_gate":
            cause["gate " + "|".join(f["gates"])] += 1
        elif f["cls"] == "never_generated":
            cause["never generated: " + STAGE_SHORT.get(f.get("stage"), str(f.get("stage")))] += 1
        else:
            cause[f["cls"]] += 1
    gen_ceiling = Counter(x["fate"]["c"]["cls"] for x in miss_b if "c" in x["fate"])
    fixes = dict(lesions_not_shown_by_b=len(miss_b), by_cause=dict(cause.most_common()), their_class_in_armB=dict(gen_ceiling),
                 b_missed_but_armB_shown_by_armB_attribution=dict(
                     clean=sum(1 for x in miss_b if x["fate"].get("c", {}).get("cls") == "shown" and x["fate"]["c"].get("armb_clean")),
                     soft_gate_only=sum(1 for x in miss_b if x["fate"].get("c", {}).get("cls") == "shown" and not x["fate"]["c"].get("armb_clean") and x["fate"]["c"].get("armb_soft_gate_only")),
                     soft_gates=dict(Counter(g for x in miss_b if x["fate"].get("c", {}).get("cls") == "shown" and not x["fate"]["c"].get("armb_clean") for g in x["fate"]["c"].get("armb_soft_gates") or [])),
                     rules=dict(Counter(r for x in miss_b if x["fate"].get("c", {}).get("cls") == "shown" and not x["fate"]["c"].get("armb_clean") for r in x["fate"]["c"].get("armb_rules") or []))),
                 b_shown_but_below_K50=sum(1 for x in per_lesion if "b" in x["fate"] and x["fate"]["b"]["cls"] == "shown" and x["fate"]["b"]["rank"] > 50))
    head = dict(tool=TOOL, label=LABEL, run_at=time.strftime("%Y-%m-%d %H:%M:%S"), matching_rule=CR.MATCH_RULE,
                lesion_grouping="p1_analysis.group_lesions: same arm-B object, or touching footprints (one dilation) in the same sulcal territory (DK labels)",
                arms=dict(a="production list as reviewed (live review/ + work/, read only)", b="P1 new defaults on fresh clones (branch detector = d631e66)",
                          c="arm B on fresh clones: every exclusion rule off, generation gates G1-G3 softened (CSS_KEEP_ALL + CSS_SOFT_GATES + CSS_SOFT_RULES)"),
                note="development data, not a validation result; one free reader (R2); lesions are R2's marks grouped into lesions",
                excluded_studies=sorted(excl))
    reads = dict(records=len(recs), chain_errors=len(chain), studies=len({r["study"] for r in recs}), readers=dict(Counter(r["reader"] for r in recs)),
                 marks=sum(len(r.get("lesions") or []) for r in recs), lesions=len(per_lesion),
                 lesions_if_grouped_by_footprint_and_territory_only=sum(x["n_lesions_footprint_only_grouping"] for x in per_study),
                 studies_with_marks=sum(1 for x in per_study if x["n_marks"]), blocked=blocked,
                 hemisphere_grades=dict(Counter(str(h["r2_grade"]) for h in per_hemi)))
    res = {
        "free_read_checks.json": dict(head, **reads, design=design_out),
        "free_read_lesion_fates.json": dict(head, fates=fates, transitions_a_to_b={f"{p}->{q}": v for (p, q), v in trans.items()},
                                            transitions_a_to_c={f"{p}->{q}": v for (p, q), v in trans_ac.items()}),
        "free_read_sensitivity.json": dict(head, design=design_out, sensitivity=sens,
                                           definitions=dict(lesion="R2 lesion shown by the list (any of its marks matches a shown object)",
                                                            hemisphere="R2-positive hemisphere (grade >= 1) with >= 1 shown R2 lesion in it; positive hemispheres with no mark are excluded and counted",
                                                            patient="R2-positive patient with >= 1 shown R2 lesion", top_k="shown by an object with rank (cand_id) <= K",
                                                            weights="A1 = 1 (census); A3 = pool / sample per stratum; ratio estimator", ci="study-clustered bootstrap within design strata, 2000 resamples")),
        "free_read_agreement.json": dict(head, **agreement),
        "free_read_fixes.json": dict(head, **fixes),
        "free_read_per_study_counts.json": dict(head, per_study=per_study),
    }
    for name, d in res.items():
        with open(os.path.join(O, name), "w") as f:
            json.dump(d, f, indent=1, default=str)
    # Mac-local per-lesion detail (study codes, classes, ranks; no image data)
    with open(os.path.join(O, "_local_per_lesion.json"), "w") as f:
        json.dump(per_lesion, f, indent=1, default=str)
    live_ok = PCR.dir_fingerprint(B) == fp0 and os.stat(P_).st_mtime_ns == st0.st_mtime_ns
    print(json.dumps(dict(reads=reads, fates=fates, live_unchanged=live_ok), indent=1, default=str)[:6000])
    return 0 if live_ok else 6


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=("runs", "analyse"))
    ap.add_argument("--base", default=os.path.expanduser("~/Percival_project"))
    ap.add_argument("--workdir", default=""); ap.add_argument("--cache", required=True)
    ap.add_argument("--studies", default=""); ap.add_argument("--exclude", default="", help="study codes left out of the analysis (follow-up: Study-027)"); ap.add_argument("--python", default=sys.executable); ap.add_argument("--timeout", type=int, default=3600)
    ap.add_argument("--plan", default=""); ap.add_argument("--manifest", default=""); ap.add_argument("--out", default="")
    a = ap.parse_args(argv)
    if a.cmd == "runs":
        return cmd_runs(a)
    return cmd_analyse(a)


if __name__ == "__main__":
    sys.exit(main())
