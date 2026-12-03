"""mark_attribution.py - P0 follow-up 2: attribute the expert missed-cSS marks (shown_core cross-table, two denominators,
rule-group attribution with exact Shapley values, minimal rule sets, gate arithmetic, E1 / E5 / E6 detail).

READ-ONLY for the live project. Uses clone_reconcile.py (MATCH_RULE, production sets, arm-B clone runs). Arm B
(CSS_KEEP_ALL=1 + CSS_SOFT_GATES=1, pinned detector) is run once per study into a local cache OUTSIDE the project
(--cache); later runs reuse it. review/ and work/ are fingerprinted (sha256) before and after.

E12 input (_band) is not recorded: for an arm-B object E12 is taken from the recorded production first-match rule of the
production excluded object it overlaps most (E12 fires iff that rule is E12); otherwise E12 is treated as not firing.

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
def arm_b_table(grid, d, sid, ctx, P):
    """arm-B objects with every firing rule; E12 from the overlapping production excluded object's recorded rule"""
    lab = grid.load(os.path.join(d, "review", f"{sid}_candidates.nii.gz"))
    act = AR.active_rules(ctx)
    prod_excl = P["excl"]
    objs = {}
    for r in CR.rows(os.path.join(d, "review", f"{sid}_candidates.csv")):
        cid = str(r.get("cand_id"))
        P_ = AR.predicates(r, ctx)
        fired = {x for x in act if P_.get(x)}
        e12 = "not_recorded"
        if "E12" in act and P_.get("E12") is None:
            m = lab == int(cid) if lab is not None else None
            if m is not None and prod_excl is not None and m.any():
                ov = prod_excl[m]
                ov = ov[ov > 0]
                if len(ov):
                    pid = str(int(np.bincount(ov).argmax()))
                    rid = CR.rule_id(P["excl_rows"].get(pid, {}))
                    e12 = "from_production_first_match"
                    if rid == "E12":
                        fired.add("E12")
        soft = str(r.get("soft_gate_fail") or "")
        prod = "SOFT:" + soft if soft else (AR.first_match(dict(r, _band="True" if "E12" in fired else "False"), ctx) or "")
        objs[cid] = dict(id=cid, soft=soft, fired=fired, prod=prod, e12=e12, row=r)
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
    T3["e12_note"] = ("E12's input (_band) is unrecorded: an arm-B object fires E12 iff the production excluded object it overlaps most has the "
                      "recorded first-match rule E12; elsewhere E12 counts as not firing")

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
              gates_softened_arm=dict(marks_recovered=len(soft_alone_marks), from_class=cnt(soft_alone_marks, lambda r: r["cls"]),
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
    out = dict(tool="mark_attribution/1.0", run_at=time.strftime("%Y-%m-%d %H:%M:%S"), match_rule=CR.MATCH_RULE, bootstrap=dict(n=CR.N_BOOT, seed=CR.SEED, unit="study"),
               reference="expert missed-cSS marks: incidental, candidate-anchored floor drawn during candidate review by one reader - NOT a reference standard",
               studies_included=included, studies_blocked=blocked, arm_b_runs=runs, n_marks=len(M),
               T2_two_denominators=T2, T3_rule_groups=T3, T4_gates=T4, T5_e1_e5_e6=T5,
               live_fingerprint=dict(files=len(fp0), changed=len(changed), changed_files=changed[:20]))
    with open(os.path.join(paths["out"], "clone_mark_level_v3.json"), "w") as f:
        json.dump(out, f, indent=1, default=lambda o: sorted(o) if isinstance(o, set) else str(o))
    with open(os.path.join(paths["out"], "shown_core_crosstab.json"), "w") as f:
        json.dump(dict(tool="mark_attribution/1.0", T1=T1, studies_included=included, live_fingerprint=dict(files=len(fp0), changed=len(changed))), f, indent=1, default=str)
    print(json.dumps(dict(T1=T1["classification"], T2=T2["b_marks_not_reaching_a_shown_object"]["classes"], gates=T4["gate_only_split"],
                          live_files_changed=len(changed)), indent=1, default=str))
    return 4 if changed else 0


if __name__ == "__main__":
    sys.exit(main())
