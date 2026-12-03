"""mark_attribution.py - P0 follow-up 2: attribute the expert missed-cSS marks (shown_core cross-table, two denominators,
rule-group attribution with exact Shapley values, minimal rule sets, gate arithmetic, E1 / E5 / E6 detail).

READ-ONLY for the live project. Uses clone_reconcile.py (MATCH_RULE, production sets, arm-B clone runs). Arm B
(CSS_KEEP_ALL=1 + CSS_SOFT_GATES=1, pinned detector) is run once per study into a local cache OUTSIDE the project
(--cache); later runs reuse it. review/ and work/ are fingerprinted (sha256) before and after.

E12 input (_band) is not recorded. For an arm-B object, take the production object (shown or excluded) it overlaps most:
  KNOWN TRUE   its production first-match rule is E12;
  KNOWN FALSE  it was shown, or excluded by a rule evaluated after E12;
  UNKNOWN      its first-match rule is evaluated before E12 (E1-E4, E15), or the arm-B object has no production counterpart
               (soft-gate objects, or no overlap with any production object).
Every rule-dependent result (T3 groups + Shapley + minimal rule sets, T4 gates, T5 single rules) is computed twice:
bound a = UNKNOWN treated as not firing, bound b = UNKNOWN treated as firing.

Marks are an incidental, candidate-anchored floor drawn during candidate review by one reader - not a reference standard.

Usage:
  python reference_audit/tools/mark_attribution.py --base ~/Percival_project --out ~/PERCIVAL_P0_RUNS/attribution \
      --cache ~/PERCIVAL_P0_RUNS/armB_cache --workdir ~/PERCIVAL_P0_RUNS/reconcile_clones --python ~/miniforge3/envs/css/bin/python
"""
import argparse
import csv
import glob
import importlib.util
import itertools
import json
import math
import os
import shutil
import sys
import time
from datetime import datetime

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location("clone_reconcile", os.path.join(HERE, "clone_reconcile.py"))
CR = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(CR)
AR = CR.AR

GROUPS = {"extracerebral": ["E12", "E15", "E17", "E19", "E20", "E21"], "midline": ["E13", "E22", "E25"], "skull_base": ["E3", "E8", "E14", "E24"],
          "vascular": ["E5", "E6", "E7"], "faint": ["E9", "E18"], "sylvian": ["E27"], "size": ["E4"], "definitional": ["E1", "E2", "E16"],
          "learned": ["E30"]}
INFRA_LABELS = [7, 8, 46, 47, 16, 15]          # detect_css.INFRA (cerebellum, brainstem, 4th ventricle)
SESSION_GAP_MIN = 60.0
OUT_KEEP = (("review", "candidates.csv"), ("review", "candidates.nii.gz"), ("work", "dropped.csv"), ("work", "dropped.nii.gz"),
            ("work", "soft_gate.csv"), ("review", "manifest.json"))


def t(s):
    s = str(s or "").strip()
    for f in ("%Y-%m-%d %H:%M:%S.%f", "%Y-%m-%d %H:%M:%S"):
        try:
            return datetime.strptime(s, f)
        except ValueError:
            pass
    return None


# ------------------------------------------------------------------------------------------------ arm-B cache
def ensure_arm_b(B, sid, cache, work, py, det, pensieve, timeout):
    d = os.path.join(cache, sid)
    if os.path.exists(os.path.join(d, "review", f"{sid}_candidates.csv")):
        return d, "cached"
    man = CR.jread(os.path.join(B, "review", f"{sid}_manifest.json")) or {}
    args = (man.get("detect") or {}).get("args") or [sid, "-2.5", "85", "3"]
    r = CR.run_arm(B, sid, work, CR.ARM_B_FLAGS, py, det, args, pensieve, timeout)
    if r["rc"]:
        shutil.rmtree(r["dir"], ignore_errors=True)
        raise RuntimeError("arm B failed: " + r["err"])
    for sub, suf in OUT_KEEP + (("data", "swi.nii"),):
        s = os.path.join(r["dir"], sub, f"{sid}_{suf}")
        if os.path.exists(s) and not (sub == "data" and os.path.exists(os.path.join(B, "data", f"{sid}_swi.nii"))):
            os.makedirs(os.path.join(d, sub), exist_ok=True)
            shutil.copy2(s, os.path.join(d, sub, os.path.basename(s)))
    seg = os.path.join(r["dir"], "work", f"{sid}_seg_swispace.nii.gz")
    if os.path.exists(seg):
        shutil.copy2(seg, os.path.join(d, "work", os.path.basename(seg)))
    shutil.rmtree(r["dir"], ignore_errors=True)
    return d, f"run ({r['seconds']} s, source {r['source']})"


# ------------------------------------------------------------------------------------------------ per study
E12_BEFORE = AR.ORDER[:AR.ORDER.index("E12")]
E12_AFTER = AR.ORDER[AR.ORDER.index("E12") + 1:]
BOUNDS = ("a_unknown_not_firing", "b_unknown_firing")


def e12_status(kind, rid):
    """E12 status implied by ONE production object: kind 'shown' | 'excl', rid = its recorded first-match rule"""
    if kind == "shown":
        return "known_false", "production_shown"
    if rid == "E12":
        return "known_true", "production_first_match_E12"
    if rid in E12_AFTER:
        return "known_false", "production_first_match_after_E12:" + rid
    if rid in E12_BEFORE:
        return "unknown", "production_first_match_before_E12:" + rid
    return "unknown", "production_rule_unrecorded:" + (rid or "?")


def arm_b_table(grid, d, sid, ctx, P):
    """arm-B objects with every firing rule, E12 classified known_true / known_false / unknown from the production object
    (shown or excluded) with the largest overlap; fired / prod given for both bounds"""
    lab = grid.load(os.path.join(d, "review", f"{sid}_candidates.nii.gz"))
    act = AR.active_rules(ctx)
    objs = {}
    for r in CR.rows(os.path.join(d, "review", f"{sid}_candidates.csv")):
        cid = str(r.get("cand_id"))
        P_ = AR.predicates(r, ctx)
        base = {x for x in act if P_.get(x)}
        soft = str(r.get("soft_gate_fail") or "")
        conflict = False
        if "E12" not in act:
            st, why = "inactive", "E12 not active for this study"
        elif P_.get("E12") is not None:
            st, why = ("known_true" if P_["E12"] else "known_false"), "recorded"
        elif soft:
            st, why = "unknown", "soft_gate_object_no_production_counterpart"
        else:
            m = lab == int(cid) if lab is not None else None
            ov = []
            for kind, L, R in (("shown", P["shown"], P["shown_rows"]), ("excl", P["excl"], P["excl_rows"])):
                if m is None or L is None or not m.any():
                    continue
                v = L[m]
                v = v[v > 0]
                for pid, n in zip(*np.unique(v, return_counts=True)):
                    ov.append((int(n), kind, e12_status(kind, CR.rule_id(R.get(str(int(pid)), {})) if kind == "excl" else "")))
            if not ov:
                st, why = "unknown", "no_production_counterpart"
            else:
                ov.sort(key=lambda x: -x[0])
                st, why = ov[0][2]
                conflict = len({x[2][0] for x in ov}) > 1
        lo = base | ({"E12"} if st == "known_true" else set())
        hi = lo | ({"E12"} if st == "unknown" else set())
        o = dict(id=cid, soft=soft, e12=st, e12_reason=why, e12_overlap_conflict=conflict, row=r)
        for b, f in zip(BOUNDS, (lo, hi)):
            o["fired_" + b] = f
            o["prod_" + b] = "SOFT:" + soft if soft else (AR.first_match(dict(r, _band="True" if "E12" in f else "False"), ctx) or "")
        o["fired"], o["prod"] = o["fired_" + BOUNDS[0]], o["prod_" + BOUNDS[0]]
        objs[cid] = o
    hard = grid.load(os.path.join(d, "work", f"{sid}_dropped.nii.gz"))
    hard_rows = {str(r.get("drop_id")): r for r in CR.rows(os.path.join(d, "work", f"{sid}_dropped.csv"))}
    return dict(lab=lab, objs=objs, hard=hard, hard_rows=hard_rows, cent=CR.label_centroids(lab, grid) if lab is not None else {},
                hard_cent=CR.label_centroids(hard, grid) if hard is not None else {})


def calls_and_sessions(rv, sid):
    """last call per production cand_id from the reviewer event log (+ shared calls file) and the event times"""
    ev = []
    for p in sorted(glob.glob(os.path.join(rv, f"{sid}_events_*.jsonl"))):
        with open(p) as f:
            ev += [json.loads(x) for x in f if x.strip()]
    ev.sort(key=lambda e: str(e.get("time")))
    last = {}
    for e in ev:
        if e.get("kind") == "call" and e.get("cand_id") is not None:
            last[str(e["cand_id"])] = dict(call=e.get("call"), time=t(e.get("time")))
    shared = {str(r.get("cand_id")): r.get("call") for r in CR.rows(os.path.join(rv, f"{sid}_calls.csv"))}
    times = [t(e.get("time")) for e in ev if t(e.get("time"))]
    return last, shared, times


def session_of(ts, times):
    """index of the review session (event blocks separated by > SESSION_GAP_MIN) containing time ts"""
    if not ts or not times:
        return None
    pts = sorted(times + [ts])
    s = 0
    for a, b in zip(pts[:-1], pts[1:]):
        if (b - a).total_seconds() / 60.0 > SESSION_GAP_MIN:
            s += 1
        if b == ts:
            return s
    return 0


def norm_call(c):
    c = str(c or "").strip()
    return {"Vein": "Vessel"}.get(c, c)


def infra_inside_frac(grid, d, B, sid, lab, cid):
    seg = None
    for p in (os.path.join(B, "work", f"{sid}_seg_swispace.nii.gz"), os.path.join(d, "work", f"{sid}_seg_swispace.nii.gz")):
        if os.path.exists(p):
            seg = grid.load(p)
            break
    if seg is None or lab is None:
        return None
    m = lab == int(cid)
    return round(float(np.isin(seg[m], INFRA_LABELS).mean()), 3) if m.any() else None


# ------------------------------------------------------------------------------------------------ statistics
def boot(units, stat):
    return CR.boot(units, stat)


def rate(L, key_m="rec", key_o="extra"):
    o = sum(x[key_o] for x in L)
    return 100.0 * sum(x[key_m] for x in L) / o if o else None


def shapley(players, value):
    memo = {}
    def v(S):
        k = frozenset(S)
        if k not in memo:
            memo[k] = value(S)
        return memo[k]
    n = len(players)
    out = {}
    f = math.factorial
    for p in players:
        others = [x for x in players if x != p]
        tot = 0.0
        for k in range(n):
            for S in itertools.combinations(others, k):
                tot += f(k) * f(n - k - 1) / f(n) * (v(set(S) | {p}) - v(set(S)))
        out[p] = round(tot, 3)
    return out


# ------------------------------------------------------------------------------------------------ main
def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default=os.environ.get("CSS_BASE", os.path.expanduser("~/Percival_project")))
    ap.add_argument("--out", required=True)
    ap.add_argument("--cache", required=True)
    ap.add_argument("--workdir", required=True)
    ap.add_argument("--python", default=sys.executable)
    ap.add_argument("--detector", default=os.path.join(CR.PKG, "scripts", "detect_css.py"))
    ap.add_argument("--pensieve", default="/Volumes/Percival/PERCIVAL_VAULT")
    ap.add_argument("--studies", default="")
    ap.add_argument("--timeout", type=int, default=2400)
    a = ap.parse_args(argv)
    B = os.path.realpath(os.path.expanduser(a.base))
    paths = {k: os.path.realpath(os.path.expanduser(getattr(a, k))) for k in ("out", "cache", "workdir")}
    for p in paths.values():
        if p == B or p.startswith(B + os.sep):
            sys.exit("refusing: --out / --cache / --workdir must be outside the project")
        os.makedirs(p, exist_ok=True)
    rv = os.path.join(B, "review")
    marks_by = {}
    for p in sorted(glob.glob(os.path.join(rv, "Study-*_missed_by_*.csv"))):
        sid = os.path.basename(p).split("_missed_by_")[0]
        for m in CR.rows(p):
            if m.get("status") == "active":
                marks_by.setdefault(sid, []).append(m)
    studies = a.studies.split(",") if a.studies else sorted(marks_by)
    print(f"mark_attribution: {len(studies)} studies; fingerprinting review/ + work/ ...", flush=True)
    fp0 = CR.fingerprint(B)
    M, S_objs, runs, blocked = [], {}, {}, {}
    for sid in studies:
        try:
            d, how = ensure_arm_b(B, sid, paths["cache"], paths["workdir"], a.python, a.detector, a.pensieve, a.timeout)
        except Exception as e:  # noqa: BLE001
            blocked[sid] = str(e)[:200]
            print(sid, "BLOCKED", blocked[sid], flush=True)
            continue
        runs[sid] = how
        swi = os.path.join(B, "data", f"{sid}_swi.nii")
        grid = CR.Grid(swi if os.path.exists(swi) else os.path.join(d, "data", f"{sid}_swi.nii"))
        grid.sid = sid
        P = CR.study_sets(grid, rv, CR.prod_work_dir(B, sid, a.pensieve, paths["workdir"]))
        man = CR.jread(os.path.join(rv, f"{sid}_manifest.json")) or {}
        ctx0 = AR.context_from_records(man, CR.jread(os.path.join(rv, f"{sid}_qc.json")))
        ctx = AR.Context(**{**ctx0.__dict__, "keep_all": False})
        T = arm_b_table(grid, d, sid, ctx, P)
        S_objs[sid] = T
        last, shared, times = calls_and_sessions(rv, sid)
        for m in marks_by.get(sid, []):
            fp = CR.footprint(m, grid.shape, "unified")
            fP = CR.fate(fp, P, grid)
            cls = CR.five_class(dict(P=fP))
            hb = CR.match(fp, T["lab"], grid, centroids=T["cent"]) if T["lab"] is not None else {}
            hh = CR.match(fp, T["hard"], grid, centroids=T["hard_cent"]) if T["hard"] is not None else {}
            hits = [T["objs"][str(i)] for i in hb if str(i) in T["objs"]]
            rec = dict(study=sid, missed_id=str(m.get("missed_id")), shape=m.get("shape") or "point", time=t(m.get("time")), cls=cls, P=fP,
                       hits=hits, hard=[(T["hard_rows"].get(str(i), {}) or {}).get("gate_id") or "?" for i in hh])
            if cls == "shown_core":
                cands = []
                for c in fP["shown"]:
                    lc = last.get(str(c))
                    call = norm_call((lc or {}).get("call") or shared.get(str(c)) or "")
                    ct = (lc or {}).get("time")
                    cands.append(dict(cand=c, call=call or "not called", call_time=ct,
                                      same_session=(session_of(ct, times) == session_of(rec["time"], times)) if ct and rec["time"] else None,
                                      mark_minus_call_min=round((rec["time"] - ct).total_seconds() / 60.0, 1) if ct and rec["time"] else None))
                rec["cands"] = cands
            M.append(rec)
        print(f"{sid}: arm B {how}; {len(marks_by.get(sid, []))} marks", flush=True)
    fp1 = CR.fingerprint(B)
    changed = sorted(k for k in set(fp0) | set(fp1) if fp0.get(k) != fp1.get(k))
    included = sorted(S_objs)

    # ---------------------------------------------------------------- T1 shown_core cross-table
    def t1_class(r):
        calls = [c["call"] for c in r["cands"]]
        if "cSS" in calls:
            return "extends_accepted", ""
        if calls and all(c in ("Vessel", "Normal", "Artifact", "Microbleed") for c in calls):
            return "conflicts_with_rejection", ""
        if "Near ICH" in calls:
            return "other", "overlaps a Near-ICH call"
        if all(c == "not called" for c in calls):
            return "other", "overlapping candidate has no call"
        return "other", "mixed calls: " + "|".join(sorted(set(calls)))
    sc = [r for r in M if r["cls"] == "shown_core"]
    for r in sc:
        r["t1"], r["t1_reason"] = t1_class(r)
    call_x = {}
    for r in sc:
        k = "+".join(sorted({c["call"] if c["call"] in ("cSS", "Near ICH", "not called") else "rejected" for c in r["cands"]}))
        call_x[k] = call_x.get(k, 0) + 1
    def cnt(L, f):
        out = {}
        for x in L:
            k = f(x)
            out[k] = out.get(k, 0) + 1
        return dict(sorted(out.items(), key=lambda kv: str(kv[0])))
    acc = [r for r in sc if r["t1"] == "extends_accepted"]
    dmins = [c["mark_minus_call_min"] for r in sc for c in r["cands"] if c["mark_minus_call_min"] is not None]
    T1 = dict(n_shown_core=len(sc),
              classification=cnt(sc, lambda r: r["t1"]),
              other_reasons=cnt([r for r in sc if r["t1"] == "other"], lambda r: r["t1_reason"]),
              call_on_overlapping_candidates=call_x,
              rejected_call_classes=cnt([c for r in sc for c in r["cands"] if c["call"] in ("Vessel", "Normal", "Artifact", "Microbleed")], lambda c: c["call"]),
              mark_type=cnt(sc, lambda r: r["shape"]),
              mark_type_by_class={k: cnt([r for r in sc if r["t1"] == k], lambda r: r["shape"]) for k in ("extends_accepted", "conflicts_with_rejection", "other")},
              accepted_candidate_called_in_same_session=cnt(acc, lambda r: str(any(c["same_session"] for c in r["cands"] if c["call"] == "cSS"))),
              mark_after_call=cnt([c for r in sc for c in r["cands"] if c["mark_minus_call_min"] is not None],
                                  lambda c: "mark after call" if c["mark_minus_call_min"] > 0 else "mark before call"),
              mark_minus_call_minutes=dict(n=len(dmins), median=round(float(np.median(dmins)), 1) if dmins else None,
                                           q1=round(float(np.percentile(dmins, 25)), 1) if dmins else None,
                                           q3=round(float(np.percentile(dmins, 75)), 1) if dmins else None),
              session_rule=f"a review session = events of the study separated by no gap > {SESSION_GAP_MIN:g} min (reviewer event log)",
              call_source="last 'call' event per candidate in review/<ID>_events_<reader>.jsonl, else review/<ID>_calls.csv",
              per_study=[dict(study=s, n=sum(1 for r in sc if r["study"] == s), **{k: sum(1 for r in sc if r["study"] == s and r["t1"] == k)
                         for k in ("extends_accepted", "conflicts_with_rejection", "other")}) for s in sorted({r["study"] for r in sc})])

    # ---------------------------------------------------------------- T2 two denominators
    per = {s: [r for r in M if r["study"] == s] for s in included}
    units = [dict(study=s, cls=[r["cls"] for r in per[s]]) for s in included]
    MISS = ("rule_only", "gate_only", "not_generated")
    def prop(c, den):
        def f(L):
            n = sum(sum(1 for x in u["cls"] if x in den) for u in L)
            return sum(u["cls"].count(c) for u in L) / n if n else None
        return f
    ALL = CR.CLASSES
    T2 = {}
    for name, den in (("a_all_marks", ALL), ("b_marks_not_reaching_a_shown_object", MISS)):
        n = sum(1 for r in M if r["cls"] in den)
        T2[name] = dict(n=n, classes={c: dict(n=sum(1 for r in M if r["cls"] == c), share=round(sum(1 for r in M if r["cls"] == c) / n, 4) if n else None,
                                              ci95=boot(units, prop(c, den))) for c in den})
    T2["b_marks_not_reaching_a_shown_object"]["rules_plus_gates"] = dict(
        n=sum(1 for r in M if r["cls"] in ("rule_only", "gate_only")),
        share=round(sum(1 for r in M if r["cls"] in ("rule_only", "gate_only")) / max(1, T2["b_marks_not_reaching_a_shown_object"]["n"]), 4),
        ci95=boot(units, lambda L: (sum(u["cls"].count("rule_only") + u["cls"].count("gate_only") for u in L) /
                                    max(1, sum(sum(1 for x in u["cls"] if x in MISS) for u in L)))))

    def rule_results(bound):
        for s_ in included:
            for o_ in S_objs[s_]["objs"].values():
                o_["fired"], o_["prod"] = o_["fired_" + bound], o_["prod_" + bound]
        # ---------------------------------------------------------------- T3 groups
        grouped = set().union(*GROUPS.values())
        stray = {}
        for s in included:
            for o in S_objs[s]["objs"].values():
                for r_ in o["fired"] - grouped:
                    stray[r_] = stray.get(r_, 0) + 1
        G = dict(GROUPS)
        if stray:
            G["other_ungrouped"] = sorted(stray)
        miss = [r for r in M if r["cls"] in MISS]

        def returns(o, off_rules, gates_soft=False):
            if not o["prod"]:
                return False
            if o["soft"] and not gates_soft:
                return False
            return o["fired"] <= off_rules
        def study_stats(s, off_rules, gates_soft=False):
            objs = [o for o in S_objs[s]["objs"].values() if o["prod"]]
            return dict(extra=sum(1 for o in objs if returns(o, off_rules, gates_soft)),
                        rec=sum(1 for r in miss if r["study"] == s and any(returns(o, off_rules, gates_soft) for o in r["hits"])))
        allr = set(AR.ORDER)
        def arm(off_rules, gates_soft=False):
            ps = [study_stats(s, off_rules, gates_soft) for s in included]
            n = max(1, len(included))
            return dict(marks_recovered=sum(x["rec"] for x in ps), extra_objects=sum(x["extra"] for x in ps),
                        extra_objects_per_study=round(sum(x["extra"] for x in ps) / n, 2),
                        extra_per_study_ci95=boot(ps, lambda L: sum(x["extra"] for x in L) / len(L)),
                        marks_per_100_extra_objects=None if rate(ps) is None else round(rate(ps), 2), marks_per_100_ci95=boot(ps, rate))
        T3 = dict(groups={g: dict(rules=rs, group_off_others_on=arm(set(rs)), only_group_on_others_off=arm(allr - set(rs))) for g, rs in G.items()},
                  all_rules_off=arm(allr), ungrouped_rules_firing=stray)
        gl = list(G)
        def v_marks(Sset):
            off = set().union(*[set(G[g]) for g in Sset]) if Sset else set()
            return sum(1 for r in miss if any(returns(o, off) for o in r["hits"]))
        def v_objs(Sset):
            off = set().union(*[set(G[g]) for g in Sset]) if Sset else set()
            return sum(1 for s in included for o in S_objs[s]["objs"].values() if returns(o, off))
        T3["shapley_marks_recovered"] = shapley(gl, v_marks)
        T3["shapley_extra_objects"] = shapley(gl, v_objs)
        T3["shapley_note"] = (f"exact enumeration over the 2^{len(gl)} group subsets; value = marks recovered (of the {len(miss)} marks not reaching a "
                              "shown object) / extra objects when the groups in the subset are off and all other rules + all gates stay on")
        mins = []
        for r in [x for x in M if x["cls"] == "rule_only"]:
            cand = [o for o in r["hits"] if o["prod"] and not o["soft"]]
            best = min((len(o["fired"]) for o in cand), default=None)
            sets = sorted({"+".join(sorted(o["fired"], key=AR.ORDER.index)) for o in cand if len(o["fired"]) == best}) if best else []
            mins.append(dict(study=r["study"], missed_id=r["missed_id"], first_match=sorted({o["prod"] for o in cand}), minimal_rule_sets=sets,
                             n_rules=best, e12_source=sorted({o["e12"] for o in cand}),
                             note="" if cand else "no non-soft arm-B object at the mark (production rule object not reproduced in arm B)"))
        T3["minimal_rule_sets"] = mins
        for x in mins:
            cand = [o for o in next(r for r in M if r["study"] == x["study"] and r["missed_id"] == x["missed_id"])["hits"] if not o["soft"]]
            x["e12_status_of_objects"] = sorted({o["e12"] for o in cand})

        # ---------------------------------------------------------------- T4 gate arithmetic
        def gate_split(r):
            soft = [o for o in r["hits"] if o["soft"]]
            if any(not o["fired"] for o in soft):
                return "recovered_by_softening_alone", ""
            if soft:
                return "softened_then_removed_by_rule", "+".join(sorted(set().union(*[o["fired"] for o in soft]), key=AR.ORDER.index))
            if any(g[:2] in ("G0", "G4") for g in r["hard"]):
                return "hard_drop_G0_G4", "|".join(sorted(set(r["hard"])))
            return "other", "no arm-B object; hard gates: " + ("|".join(r["hard"]) or "none")
        gsplit = []
        for r in [x for x in M if x["cls"] == "gate_only"]:
            k, why = gate_split(r)
            gsplit.append(dict(study=r["study"], missed_id=r["missed_id"], split=k, detail=why, production_gates=r["P"]["gates"]))
        soft_alone_marks = [r for r in miss if any(o["soft"] and not o["fired"] for o in r["hits"])]
        any_back = [r for r in miss if any(o["prod"] for o in r["hits"])]
        T4 = dict(gate_only_split=cnt(gsplit, lambda x: x["split"]), per_mark=gsplit,
                  gates_softened_arm=dict(marks_recovered=len(soft_alone_marks), from_class=cnt(soft_alone_marks, lambda r: r["cls"]), cost=arm(set(), True),
                                          rule="a mark is recovered when one of its arm-B objects failed only a soft gate (G1-G3) and no rule fires on it"),
                  both_off_arm=dict(marks_recovered=len(any_back), from_class=cnt(any_back, lambda r: r["cls"]),
                                    not_recovered=cnt([r for r in miss if r not in any_back], lambda r: r["cls"] + (" (hard " + "|".join(sorted(set(r["hard"]))) + ")" if r["hard"] else ""))))

        # ---------------------------------------------------------------- T5 E1 / E5 / E6 detail
        def margins(rule, row, ctx_t1):
            g = lambda k: AR._g(row, k)  # noqa: E731
            if rule == "E1":
                thr = 0.3 if ctx_t1 else 0.5
                return dict(infra_frac=g("infra_frac"), threshold=f">= {thr}", margin=round(g("infra_frac") - thr, 3), infratentorial_flag=row.get("infratentorial"))
            if rule == "E5":
                return dict(pial_dist_mm=g("pial_dist_mm"), pial_margin_mm=round(g("pial_dist_mm") - 0.5, 3), tube_ratio=g("tube_ratio"),
                            tube_margin=round(g("tube_ratio") - 0.45, 3), tram_frac=g("tram_frac"), tram_rule="< 0.2 (no tram-track)")
            if rule == "E6":
                return dict(vessel_wm_mm=g("vessel_wm_mm"), wm_margin_mm=round(g("vessel_wm_mm") - AR.VES_EXCL_WM_MM, 3), axis_normal=g("axis_normal"),
                            axis_margin=round(g("axis_normal") - AR.VES_EXCL_AXIS, 3), tram_frac=g("tram_frac"), tram_rule="< 0.4")
            return {}
        det = []
        for rule in ("E6", "E1", "E5"):
            for r in miss:
                objs = [o for o in r["hits"] if returns(o, {rule})]
                for o in objs:
                    s = r["study"]
                    man = CR.jread(os.path.join(rv, f"{s}_manifest.json")) or {}
                    t1 = ((man.get("detect") or {}).get("anatomy") == "T1")
                    row = dict(rule=rule, study=s, missed_id=r["missed_id"], object=o["id"], **margins(rule, o["row"], t1))
                    if rule == "E1":
                        swi = os.path.join(B, "data", f"{s}_swi.nii")
                        gr = CR.Grid(swi if os.path.exists(swi) else os.path.join(paths["cache"], s, "data", f"{s}_swi.nii")); gr.sid = s
                        row["fraction_of_object_inside_infratentorial_labels"] = infra_inside_frac(gr, os.path.join(paths["cache"], s), B, s, S_objs[s]["lab"], o["id"])
                    det.append(row)
        e1_all = [o for s in included for o in S_objs[s]["objs"].values() if o["prod"] == "E1"]
        e1v = [AR._g(o["row"], "infra_frac") for o in e1_all]
        anat = {s: ((CR.jread(os.path.join(rv, f"{s}_manifest.json")) or {}).get("detect") or {}).get("anatomy") for s in included}
        def e1_band(route, lo, hi):
            L = [AR._g(o["row"], "infra_frac") for s in included if (anat[s] == "T1") == (route == "T1") for o in S_objs[s]["objs"].values() if o["prod"] == "E1"]
            return dict(n=len(L), in_band=sum(1 for v in L if v == v and lo <= v < hi), band=f"[{lo}, {hi})")
        T5 = dict(recovered=det,
                  studies_per_rule={k: sorted({x["study"] for x in det if x["rule"] == k}) for k in ("E6", "E1", "E5")},
                  e1_all_first_match_objects=dict(n=len(e1_all), infra_frac_0_3_to_0_6=sum(1 for v in e1v if v == v and 0.3 <= v < 0.6),
                                                  infra_frac_ge_0_6=sum(1 for v in e1v if v == v and v >= 0.6),
                                                  below_0_3_flag_only=sum(1 for v in e1v if v == v and v < 0.3),
                                                  note="infra_frac = share of the object's voxels within 5 mm of the infratentorial labels (detect_css INFRA_MM)",
                                                  by_route=dict(T1_threshold_0_3=e1_band("T1", 0.3, 0.6), SWI_only_threshold_0_5=e1_band("SWI", 0.5, 0.6),
                                                                n_studies=dict(T1=sum(1 for s in included if anat[s] == "T1"), SWI_only=sum(1 for s in included if anat[s] != "T1")))),
                  cost_single_rule={k: arm({k}) for k in ("E6", "E1", "E5")})
        return T3, T4, T5

    RES = {bd: rule_results(bd) for bd in BOUNDS}

    # ---------------------------------------------------------------- E12 status, bounds comparison
    allo = [(s_, o) for s_ in included for o in S_objs[s_]["objs"].values()]
    unk = [(s_, o) for s_, o in allo if o["e12"] == "unknown"]
    unk_ids = {(s_, o["id"]) for s_, o in unk}
    touch = [r for r in M if any((r["study"], o["id"]) in unk_ids for o in r["hits"])]
    a_, b_ = BOUNDS
    m_a = {(x["study"], x["missed_id"]): x for x in RES[a_][0]["minimal_rule_sets"]}
    m_b = {(x["study"], x["missed_id"]): x for x in RES[b_][0]["minimal_rule_sets"]}
    mins_both = []
    for k in m_a:
        xa, xb = m_a[k], m_b[k]
        same = (xa["minimal_rule_sets"], xa["n_rules"]) == (xb["minimal_rule_sets"], xb["n_rules"])
        mins_both.append(dict(study=k[0], missed_id=k[1], first_match_bound_a=xa["first_match"], first_match_bound_b=xb["first_match"],
                              minimal_rule_sets_bound_a=xa["minimal_rule_sets"], n_rules_bound_a=xa["n_rules"],
                              minimal_rule_sets_bound_b=xb["minimal_rule_sets"], n_rules_bound_b=xb["n_rules"],
                              e12_status_of_objects=xa["e12_status_of_objects"], bounds_differ=not same, note=xa["note"]))
    def xc(T3_):
        g = T3_["groups"]["extracerebral"]
        return dict(group_off_others_on=g["group_off_others_on"], only_group_on_others_off=g["only_group_on_others_off"],
                    shapley_marks=T3_["shapley_marks_recovered"]["extracerebral"], shapley_objects=T3_["shapley_extra_objects"]["extracerebral"])
    E12 = dict(rule=("per arm-B object, the production object (shown or excluded) with the largest overlap decides: first match E12 -> known_true; "
                     "shown, or first match after E12 -> known_false; first match before E12 (" + ", ".join(E12_BEFORE) + ") or no production "
                     "counterpart (soft-gate objects, no overlap) -> unknown"),
               objects=dict(total=len(allo), by_status=cnt(allo, lambda x: x[1]["e12"]),
                            unknown_by_reason=cnt(unk, lambda x: x[1]["e12_reason"].split(":")[0]),
                            unknown_first_match_before_e12=cnt([x for x in unk if x[1]["e12_reason"].startswith("production_first_match_before")],
                                                               lambda x: x[1]["e12_reason"].split(":")[1]),
                            unknown_in_rule_firing_objects=sum(1 for _, o in unk if o["prod_" + b_]),
                            largest_overlap_disagrees_with_other_overlaps=sum(1 for _, o in allo if o["e12_overlap_conflict"])),
               marks_touching_unknown=dict(all_marks=len(touch), by_class=cnt(touch, lambda r: r["cls"]),
                                           of_the_misses=sum(1 for r in touch if r["cls"] in MISS)),
               extracerebral_bounds={bd: xc(RES[bd][0]) for bd in BOUNDS},
               shapley_marks_bounds={bd: RES[bd][0]["shapley_marks_recovered"] for bd in BOUNDS},
               shapley_objects_bounds={bd: RES[bd][0]["shapley_extra_objects"] for bd in BOUNDS},
               minimal_rule_sets_both_bounds=mins_both,
               marks_whose_minimal_rule_sets_differ=[f'{x["study"]} #{x["missed_id"]}' for x in mins_both if x["bounds_differ"]],
               gate_split_bounds={bd: RES[bd][1]["gate_only_split"] for bd in BOUNDS},
               any_result_differs={k: RES[a_][i] != RES[b_][i] for i, k in enumerate(("T3", "T4", "T5"))})

    out = dict(tool="mark_attribution/1.1", run_at=time.strftime("%Y-%m-%d %H:%M:%S"), match_rule=CR.MATCH_RULE, bootstrap=dict(n=CR.N_BOOT, seed=CR.SEED, unit="study"),
               reference="expert missed-cSS marks: incidental, candidate-anchored floor drawn during candidate review by one reader - NOT a reference standard",
               studies_included=included, studies_blocked=blocked, arm_b_runs=runs, n_marks=len(M),
               T2_two_denominators=T2, E12_unknown_bounds=E12,
               T3_rule_groups={bd: RES[bd][0] for bd in BOUNDS}, T4_gates={bd: RES[bd][1] for bd in BOUNDS},
               T5_e1_e5_e6={bd: RES[bd][2] for bd in BOUNDS},
               live_fingerprint=dict(files=len(fp0), changed=len(changed), changed_files=changed[:20]))
    with open(os.path.join(paths["out"], "clone_mark_level_v3.json"), "w") as f:
        json.dump(out, f, indent=1, default=lambda o: sorted(o) if isinstance(o, set) else str(o))
    with open(os.path.join(paths["out"], "shown_core_crosstab.json"), "w") as f:
        json.dump(dict(tool="mark_attribution/1.1", T1=T1, studies_included=included, live_fingerprint=dict(files=len(fp0), changed=len(changed))), f, indent=1, default=str)
    print(json.dumps(dict(T1=T1["classification"], T2=T2["b_marks_not_reaching_a_shown_object"]["classes"], E12_objects=E12["objects"],
                          E12_marks=E12["marks_touching_unknown"], differ=E12["any_result_differs"], mins_differ=E12["marks_whose_minimal_rule_sets_differ"],
                          live_files_changed=len(changed)), indent=1, default=str))
    return 4 if changed else 0


if __name__ == "__main__":
    sys.exit(main())
