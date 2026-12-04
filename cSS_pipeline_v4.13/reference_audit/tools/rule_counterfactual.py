"""rule_counterfactual.py - P0.4: what do the ALBUS exclusion rules cost and remove? (Phase 2 blueprint section D.3)

Precondition: P0.3 parity (reference_audit/tools/rule_parity.py = 100 %). The tool refuses to run otherwise (--parity FILE).

MODE "recorded" (read-only, no MRI processing): uses the objects the production run already measured - kept
(candidates.csv) and excluded (excluded.csv) - and re-evaluates every rule predicate with scripts/albus_rules.py:
  arm A   production (first match, as recorded)
  arm B'  all exclusion rules off, GENERATION GATES STILL ON (dropped objects are not recorded, so they cannot return)
  C_r     production minus rule r            -> objects that only r removes (marginal effect)
  R_r     rule r alone                        -> objects r would remove by itself
  D_g     production minus rule group g       -> objects that only group g removes
  Reference: the expert's missed-cSS marks whose recorded fate names an excluded object are matched to that object
  (study + excl_id), so each arm reports how many expert-identified cSS it would have SHOWN. Called cSS among shown
  candidates are retained in every arm (no rule fired on them). This is a FLOOR from candidate-assisted marks - never
  a sensitivity: no independent whole-scan reference exists.
  Objects that an arm newly shows were never read by the expert: they are reported as "unlabelled additional objects"
  (review workload), NOT as false positives.

MODE "clone" (Mac; MRI needed): arm B proper = CSS_KEEP_ALL=1 CSS_SOFT_GATES=1 + the production flags, run by the PINNED
detector on an APFS clone of the study's inputs in --workdir. The live project is fingerprinted before/after and must be
unchanged. Then all arms are evaluated in memory on the clone's rows, and expert marks are matched to clone objects by
overlap of the drawn region with the object mask on the marked slice. Soft-gate objects (G1-G3) are reported separately
from rule exclusions (generation gates are NOT exclusion rules).

Usage:
  python reference_audit/tools/rule_counterfactual.py recorded --base ~/Percival_project --parity <rule_parity_summary.json> --out DIR
  python reference_audit/tools/rule_counterfactual.py clone --base ~/Percival_project --parity <...> --workdir ~/PERCIVAL_P0_RUNS/cf_clones \\
         --out DIR [--studies Study-010,...] [--marked-only] [--keep-clones]
"""
import argparse
import csv
import glob
import hashlib
import json
import math
import os
import re
import shutil
import subprocess
import sys
import time
from collections import Counter, defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import albus_rules as AR  # noqa: E402

TOOL = "rule_counterfactual/1.0"
PINNED_DETECT_PREFIX = "c15b29f69af7af29"


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def jread(p):
    try:
        with open(p) as f:
            return json.load(f)
    except Exception:
        return None


def rows(p):
    if not os.path.exists(p):
        return []
    with open(p, newline="") as f:
        return list(csv.DictReader(f))


def wilson(x, n, z=1.96):
    if not n:
        return (None, None)
    p = x / n; d = 1 + z * z / n; c = (p + z * z / (2 * n)) / d; hw = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (round(c - hw, 4), round(c + hw, 4))


def check_parity(path):
    s = jread(path) or {}
    ok = s.get("mismatches") == 0 and s.get("frozen_mismatches") == 0 and s.get("parity_kept") == 1.0 and s.get("parity_excluded") == 1.0
    if not ok:
        sys.exit(f"refusing: P0.3 parity not established ({path}); run reference_audit/tools/rule_parity.py first")
    return s


def reviewer_files(rv, sid, suffix):
    return sorted(glob.glob(os.path.join(rv, f"{sid}_{suffix}_*.csv")))


def study_marks(rv, sid):
    out = []
    for p in reviewer_files(rv, sid, "missed_by"):
        for m in rows(p):
            if (m.get("status") or "active") == "active":
                out.append(m)
    return out


def excl_ids_in_fate(fate):
    return [int(x) for x in re.findall(r"excluded object (\d+)", fate or "")]


def arms_for_objects(objs, ctx_of):
    """objs: list of dict(study, list, id, row, prod_rule). -> per-object predicate table + arm outcomes"""
    out = []
    for o in objs:
        ctx = ctx_of[o["study"]]
        P = AR.predicates(o["row"], ctx)
        act = AR.active_rules(ctx)
        fired = {r for r in act if P.get(r)}
        unknown = {r for r in act if P.get(r) is None}
        out.append(dict(o, fired=fired, unknown=unknown, active=set(act)))
    return out


def summarise(T, mark_objs, groups=AR.GROUPS):
    """T: per-object table (excluded + kept). mark_objs: set of (study, list, id) that an active expert mark points to."""
    S = {}
    excl = [t for t in T if t["prod_rule"]]
    studies = sorted({t["study"] for t in T})
    S["n_studies"] = len(studies)
    S["n_objects"] = len(T)
    S["n_shown_production"] = len(T) - len(excl)
    S["n_excluded_production"] = len(excl)
    S["n_objects_with_unobservable_rule_input"] = sum(1 for t in T if t["unknown"])
    per_rule = {}
    for r in AR.ORDER:
        if not any(r in t["active"] for t in T):
            continue
        fires = [t for t in T if r in t["fired"]]
        only = [t for t in excl if t["fired"] == {r}]                                 # C_r upper bound (unobservable E12 assumed not firing)
        only_lo = [t for t in excl if t["fired"] == {r} and not t["unknown"]]         # lower bound (E12 assumed firing where unknown)
        first = [t for t in excl if t["prod_rule"] == r]
        per_rule[r] = dict(active_in_studies=len({t["study"] for t in T if r in t["active"]}), first_match=len(first), fires_any_order=len(fires),
                           removed_only_by_this_rule=len(only), removed_only_by_this_rule_lower_bound=len(only_lo), expert_marks_removed_only_by_this_rule=sum(1 for t in only if t["key"] in mark_objs),
                           expert_marks_where_rule_fires=sum(1 for t in fires if t["key"] in mark_objs),
                           threshold_origin=AR.THRESHOLD_ORIGIN.get(r, ""))
    S["per_rule"] = per_rule
    per_group = {}
    for g, rules in groups.items():
        rs = set(rules)
        if not any(rs & t["active"] for t in T):
            continue
        back = [t for t in excl if t["fired"] and t["fired"] <= rs]
        per_group[g] = dict(rules=rules, objects_shown_if_group_removed=len(back), expert_marks_recovered=sum(1 for t in back if t["key"] in mark_objs),
                            unlabelled_additional_objects_per_study=round(len([t for t in back if t["key"] not in mark_objs]) / max(1, len(studies)), 2))
    S["per_group"] = per_group
    # Shapley attribution over the active groups (interactions: an object returns only when EVERY rule that fires on it is removed)
    import itertools
    G = [g for g in per_group]
    gr = {g: set(groups[g]) for g in G}
    def shown(sub, pool):
        rs = set().union(*[gr[g] for g in sub]) if sub else set()
        return sum(1 for t in pool if t["fired"] and t["fired"] <= rs)
    pools = dict(expert_marks=[t for t in excl if t["key"] in mark_objs], all_excluded=excl)
    if len(G) <= 12:
        n = len(G); fact = math.factorial
        for name, pool in pools.items():
            cache = {}
            def v(sub):
                k = frozenset(sub)
                if k not in cache:
                    cache[k] = shown(sub, pool)
                return cache[k]
            for g in G:
                others = [x for x in G if x != g]; tot = 0.0
                for m in range(n):
                    for sub in itertools.combinations(others, m):
                        tot += fact(m) * fact(n - m - 1) / fact(n) * (v(sub + (g,)) - v(sub))
                per_group[g]["shapley_" + name] = round(tot, 2)
    S["n_excluded_objects_firing_gate_or_multiple_groups"] = sum(1 for t in excl if len({g for g in G if t["fired"] & gr[g]}) > 1)
    nm = len(mark_objs)
    rec = sum(1 for t in excl if t["key"] in mark_objs)
    S["all_rules_off"] = dict(objects_shown=len(T), additional_objects=len(excl), additional_per_study=round(len(excl) / max(1, len(studies)), 2),
                              expert_marks_on_excluded_objects=rec,
                              note="generation gates stay on in recorded mode; dropped objects cannot return")
    S["n_expert_marks_matched_to_objects"] = nm
    return S


def contexts(base, studies):
    rv = os.path.join(base, "review")
    return {s: AR.context_from_records(jread(os.path.join(rv, f"{s}_manifest.json")) or {}, jread(os.path.join(rv, f"{s}_qc.json"))) for s in studies}


def recorded(a):
    B = os.path.abspath(os.path.expanduser(a.base)); rv = os.path.join(B, "review")
    ids = a.studies.split(",") if a.studies else sorted(os.path.basename(p)[:-len("_manifest.json")] for p in glob.glob(os.path.join(rv, "*_manifest.json")))
    ctx = contexts(B, ids)
    objs = []
    marks = {}
    mark_detail = Counter()
    for s in ids:
        for r in rows(os.path.join(rv, f"{s}_candidates.csv")):
            objs.append(dict(study=s, list="kept", id=r.get("cand_id"), key=(s, "kept", str(r.get("cand_id"))), row=dict(r, _band="False"), prod_rule=""))
        for r in rows(os.path.join(rv, f"{s}_excluded.csv")):
            rid = str(r.get("rule_version") or "").split("@")[0]
            early = AR.ORDER_PRE + ["E15"]
            band = "True" if rid == "E12" else ("" if rid in early else "False")     # before E12 in the order: band unknown
            objs.append(dict(study=s, list="excluded", id=r.get("excl_id"), key=(s, "excluded", str(r.get("excl_id"))), row=dict(r, _band=band), prod_rule=rid))
        for m in study_marks(rv, s):
            ids_ = excl_ids_in_fate(m.get("detector_fate"))
            for e in ids_:
                marks[(s, "excluded", str(e))] = True
            f = m.get("detector_fate") or ""
            mark_detail["on_excluded_object" if ids_ else "not_on_excluded_object"] += 1
            if "not generated" in f:
                mark_detail["fate_mentions_not_generated"] += 1
            if "below a generation gate" in f:
                mark_detail["fate_mentions_generation_gate"] += 1
    T = arms_for_objects(objs, ctx)
    S = summarise(T, set(marks))
    S["marks"] = dict(mark_detail)
    return S, T


def mark_hits_mask(mark, lab_arr):
    """object ids whose voxels fall inside the drawn mark region on its slice (rect: box; pen: polygon of the stroke points)"""
    import numpy as np
    try:
        pts = json.loads(mark.get("points") or "[]")
    except Exception:
        pts = []
    k = int(float(mark.get("slice") or mark.get("vox_k") or -1))
    if (mark.get("plane") or "axial") != "axial" or k < 0 or k >= lab_arr.shape[2]:
        return set()
    sl = lab_arr[:, :, k]
    hits = set()
    for stroke in pts or []:
        P = [(p[0], p[1]) for p in stroke if len(p) >= 2]
        if not P:
            continue
        if (mark.get("shape") or "") == "rect" or len(P) == 2:
            i0, i1 = sorted((P[0][0], P[-1][0])); j0, j1 = sorted((P[0][1], P[-1][1]))
            sub = sl[max(0, int(math.floor(i0))):int(math.ceil(i1)) + 1, max(0, int(math.floor(j0))):int(math.ceil(j1)) + 1]
            hits |= set(int(v) for v in np.unique(sub) if v)
        else:
            from matplotlib.path import Path
            path = Path(P + [P[0]])
            ii, jj = np.nonzero(sl)
            if len(ii):
                inside = path.contains_points(np.c_[ii, jj], radius=0.5)
                hits |= set(int(v) for v in np.unique(sl[ii[inside], jj[inside]]) if v)
    if not hits:
        i, j = int(float(mark.get("vox_i") or -1)), int(float(mark.get("vox_j") or -1))
        if 0 <= i < sl.shape[0] and 0 <= j < sl.shape[1] and sl[i, j]:
            hits.add(int(sl[i, j]))
    return hits


def clone_inputs(base, sid, dest):
    n = 0
    for pat in (f"data/{sid}_*", f"work/{sid}_*", f"synthseg/{sid}_*", f"review/{sid}_qc.json", f"review/{sid}_manifest.json"):
        for p in glob.glob(os.path.join(base, pat)):
            if os.path.isfile(p):
                d = os.path.join(dest, os.path.relpath(p, base)); os.makedirs(os.path.dirname(d), exist_ok=True)
                if not (sys.platform == "darwin" and subprocess.run(["cp", "-c", p, d], capture_output=True).returncode == 0):
                    shutil.copy2(p, d)
                n += 1
    os.makedirs(os.path.join(dest, "review"), exist_ok=True)
    return n


def live_fingerprint(base, sid):
    fp = {}
    for pat in (f"review/{sid}_*", f"work/{sid}_*", f"data/{sid}_*"):
        for p in glob.glob(os.path.join(base, pat)):
            if os.path.isfile(p):
                st = os.stat(p); fp[os.path.relpath(p, base)] = (st.st_size, st.st_mtime)
    return fp


def mark_level(mark_rows):
    """one class per expert mark (best fate across the clone objects it touches): shown > soft_gate > rule > none"""
    c = dict(overlaps_production_shown_object=0, only_gate_dropped_objects=0, only_rule_excluded_objects=0, no_object_generated=0)
    for m in mark_rows:
        f = set(str(m.get("clone_first_rules") or "").split(";"))
        if not m.get("clone_objects"):
            c["no_object_generated"] += 1
        elif "shown" in f:
            c["overlaps_production_shown_object"] += 1
        elif any(x.startswith("SOFT") for x in f):
            c["only_gate_dropped_objects"] += 1
        else:
            c["only_rule_excluded_objects"] += 1
    c["n_marks"] = len(mark_rows)
    return c


def clone(a):
    import nibabel as nib
    B = os.path.abspath(os.path.expanduser(a.base)); rv = os.path.join(B, "review")
    W = os.path.abspath(os.path.expanduser(a.workdir))
    if W == B or W.startswith(B + os.sep):
        sys.exit("refusing: --workdir must be outside the project")
    det = a.detector or os.path.join(ROOT, "scripts", "detect_css.py")
    if not a.detector and not sha(det).startswith(PINNED_DETECT_PREFIX):
        sys.exit("refusing: detect_css.py is not the pinned production detector")
    ids = a.studies.split(",") if a.studies else sorted(os.path.basename(p)[:-len("_manifest.json")] for p in glob.glob(os.path.join(rv, "*_manifest.json")))
    if a.marked_only:
        ids = [s for s in ids if study_marks(rv, s)]
    os.makedirs(W, exist_ok=True)
    per_study, T, mark_keys, mark_rows = [], [], set(), []
    for s in ids:
        man = jread(os.path.join(rv, f"{s}_manifest.json")) or {}
        args = ((man.get("detect") or {}).get("args") or [s, "-2.5", "85", "3"])
        if not os.path.exists(os.path.join(B, "data", f"{s}_swi.nii")) and not os.path.exists(os.path.join(B, "data", f"{s}_swi.nii.gz")):
            per_study.append(dict(study=s, status="skipped: SWI not on this Mac (Pensieve store?)")); continue
        before = live_fingerprint(B, s)
        tmp = os.path.join(W, f"{s}_{int(time.time())}")
        clone_inputs(B, s, tmp)
        env = dict(os.environ, CSS_BASE=tmp, CSS_V53="1", CSS_ZONE2="1", CSS_CONF="1", CSS_KEEP_ALL="1", CSS_SOFT_GATES="1", PYTHONWARNINGS="ignore")
        for k in ("CSS_FORCE_OBJECTS", "CSS_RIDGE3P"):
            env.pop(k, None)
        t0 = time.time()
        r = subprocess.run(["nice", "-n", "10", a.python or sys.executable, det] + list(args), env=env, capture_output=True, text=True, timeout=a.timeout)
        dt = round(time.time() - t0, 1)
        after = live_fingerprint(B, s)
        rec = dict(study=s, returncode=r.returncode, seconds=dt, live_unchanged=before == after, detector_sha256=sha(det)[:16])
        if before != after:
            rec["status"] = "LIVE FILES CHANGED - STOP"; per_study.append(rec); break
        cp = os.path.join(tmp, "review", f"{s}_candidates.csv")
        if r.returncode or not os.path.exists(cp):
            rec["status"] = "detector failed: " + (r.stderr or r.stdout)[-300:]; per_study.append(rec); continue
        ctx = AR.context_from_records(jread(os.path.join(tmp, "review", f"{s}_manifest.json")) or man, jread(os.path.join(tmp, "review", f"{s}_qc.json")))
        ctx_prod = AR.Context(**{**ctx.__dict__, "keep_all": False})
        crow = rows(cp)
        lab = nib.load(os.path.join(tmp, "review", f"{s}_candidates.nii.gz")).get_fdata().astype(int) if os.path.exists(os.path.join(tmp, "review", f"{s}_candidates.nii.gz")) else None
        objs = []
        for x in crow:
            sg = x.get("soft_gate_fail") or ""
            key = (s, "clone", str(x.get("cand_id")))
            objs.append(dict(study=s, list="clone", id=x.get("cand_id"), key=key, row=dict(x), prod_rule="SOFT:" + sg if sg else AR.first_match(x, ctx_prod, unknown="false"), soft=sg))
        tt = arms_for_objects(objs, {s: ctx_prod})
        for t in tt:
            if t.get("soft"):
                t["fired"] = set(t["fired"]) | {"GATE:" + t["soft"]}
        T += tt
        n_hit = 0
        for m in study_marks(rv, s):
            hits = mark_hits_mask(m, lab) if lab is not None else set()
            for hcid in hits:
                mark_keys.add((s, "clone", str(hcid)))
            fates = [next((t for t in tt if t["id"] == str(h)), None) for h in hits]
            mark_rows.append(dict(study=s, missed_id=m.get("missed_id"), recorded_fate=(m.get("detector_fate") or "")[:80], clone_objects=len(hits),
                                  clone_first_rules=";".join(sorted({(f["prod_rule"] or "shown") for f in fates if f})) or "no object (generation stage)"))
            n_hit += bool(hits)
        rec.update(status="ok", n_objects=len(crow), n_soft_gate=sum(1 for o in objs if o.get("soft")),
                   n_shown_production_equiv=sum(1 for o in objs if not o["prod_rule"]), marks=len(study_marks(rv, s)), marks_matched=n_hit)
        per_study.append(rec)
        if not a.keep_clones:
            shutil.rmtree(tmp, ignore_errors=True)
    S = summarise(T, mark_keys)
    S["all_rules_off"]["note"] = ("clone mode (CSS_KEEP_ALL=1 + CSS_SOFT_GATES=1): gate-dropped objects are listed and counted here as "
                                  "excluded; objects never generated cannot return. E12 needs the unrecorded _band input, so E12 objects "
                                  "appear under the next rule that fires (usually E20)")
    S["mark_level"] = mark_level(mark_rows)
    S["soft_gate"] = dict(objects=sum(1 for t in T if t.get("soft")), expert_marks_on_soft_gate_objects=sum(1 for t in T if t.get("soft") and t["key"] in mark_keys))
    return S, per_study, mark_rows


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["recorded", "clone"])
    ap.add_argument("--base", default=os.environ.get("CSS_BASE", os.path.expanduser("~/Percival_project")))
    ap.add_argument("--parity", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--studies", default="")
    ap.add_argument("--workdir", default="")
    ap.add_argument("--marked-only", action="store_true")
    ap.add_argument("--keep-clones", action="store_true")
    ap.add_argument("--python", default="")
    ap.add_argument("--detector", default="", help=argparse.SUPPRESS)      # tests only (stub detector)
    ap.add_argument("--timeout", type=int, default=3600)
    a = ap.parse_args(argv)
    par = check_parity(a.parity)
    out = os.path.abspath(os.path.expanduser(a.out)); B = os.path.abspath(os.path.expanduser(a.base))
    if out == B or out.startswith(B + os.sep):
        sys.exit("refusing: --out must be outside the project")
    os.makedirs(out, exist_ok=True)
    meta = dict(tool=TOOL, mode=a.mode, run_at=time.strftime("%Y-%m-%d %H:%M:%S"), rules_module=AR.MODULE_VERSION,
                parity=dict(studies=par.get("studies"), kept=par.get("n_kept"), excluded=par.get("n_excl")),
                reference="expert missed-cSS marks (candidate-assisted, single reader): FLOOR only - not a sensitivity",
                unlabelled_note="objects an arm newly shows were never read: workload, not false positives")
    if a.mode == "recorded":
        S, T = recorded(a)
        res = dict(meta, **S)
    else:
        if not a.workdir:
            sys.exit("--workdir is required for clone mode")
        S, per, mk = clone(a)
        res = dict(meta, **S, per_study=per)
        with open(os.path.join(out, "clone_mark_fates.csv"), "w", newline="") as f:
            if mk:
                w = csv.DictWriter(f, fieldnames=list(mk[0].keys())); w.writeheader(); w.writerows(mk)
    with open(os.path.join(out, f"counterfactual_{a.mode}.json"), "w") as f:
        json.dump(res, f, indent=1, default=lambda o: sorted(o) if isinstance(o, set) else str(o))
    print(json.dumps({k: res[k] for k in ("mode", "n_studies", "n_objects", "n_excluded_production", "all_rules_off") if k in res}, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
