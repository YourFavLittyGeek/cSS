#!/usr/bin/env python3
"""bench_run.py - PERCIVAL benchmark (percival-bench/1.0) on a CLONE of the project. Research / evaluation only (HANDOVER_UNIVERSAL_BRAIN_WORK
step A). Nothing is trained for use, saved as a model, registered or promoted; the live project is never written (fingerprinted before / after).

usage: bench_run.py prepare --base LIVE --work W [--pensieve P]     APFS clone of LIVE into W/project (p22_v1.cmd_prepare: review, data, work,
                                                                    synthseg, percival, uscore + registry, settings, learning authorisation)
       bench_run.py gather  --work W [--live LIVE]                  the FINAL_JOB L6 rows on the clone (final_l.cmd_gather: percival_gui.gather
                                                                    labelled + unread candidates, drawn missed marks, lumos-depth1 maps)
       bench_run.py run     --work W [--live LIVE] [--epochs 20] [--reps 5] [--skip-lumos]
                                                                    folds, scorecard rows, learning curves, protocol hold-out, ablations
Outputs (all in W/project/percival/benchmark/): folds_v1.json (frozen: written once, then only read), scorecard.jsonl (append-only),
learning_curve_nox.json, learning_curve_lumos_depth1.json, protocol_holdout_nox.json, ablations_nox.json, run_summary.json.
Study codes, counts and numbers only. Development data, single expert reader; not a validation result.

Row contract (benchmark.py): one dict per candidate of every exam, read or not: patient, study, cand_id, y (1 / 0 / None unread),
score_albus (= score_v4, the ALBUS order), protocol (from review/<ID>_qc.json: field strength + '3mm' when slices >= 2.5 mm), char (NOX inputs),
depth (lumos-depth1 maps or None). Missed = drawn expert missed-cSS marks per study (counted in the top-30 lesion and patient denominators).
Models: albus (score_v4 order, no fit), nox (learners.fit_tabular('logistic') on meta.CHAR_NEW, training_weights), frozen-v1
(meta.RECIPES['frozen-v1']: ALBUS recalibration + NOX logistic, component out-of-fold logits averaged over 5 inner fold seeds, stack_reg combiner).
"""
import argparse
import hashlib
import json
import os
import subprocess
import sys
import time
from collections import Counter

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
TOOLS = os.path.join(ROOT, "reference_audit", "tools")
for p in (os.path.join(ROOT, "unified_engine"), os.path.join(ROOT, "app"), HERE, TOOLS):
    if p not in sys.path: sys.path.insert(0, p)

TOOL = "bench_run/1.0"
CLAIM = "development data, single expert reader, patient-grouped cross-validation on frozen folds, on a clone; evaluation only, no model registered"
APP_PROJECT_FILE = os.path.expanduser("~/Library/Application Support/Percival Dev/project_path")
FINAL_JOB_L6 = os.path.join(ROOT, "audit", "final_results", "final_l6_pair.json")


# ------------------------------------------------------------------ safety: clone only, live project untouched
def live_paths(extra=()):
    out = [os.path.expanduser("~/Percival_project")] + [e for e in extra if e]
    try:
        with open(APP_PROJECT_FILE) as f: out.append(f.read().strip())
    except OSError: pass
    return sorted({os.path.realpath(p) for p in out if p})


def _inside(a, b):
    a, b = os.path.realpath(a), os.path.realpath(b)
    return a == b or a.startswith(b.rstrip(os.sep) + os.sep)


def check_clone(work, live=()):
    """-> clone project path; SystemExit unless W/project is a clone made by `prepare` and is not (inside / around) a live project"""
    T = os.path.join(os.path.abspath(work), "project")
    for L in live_paths(live):
        if _inside(T, L) or _inside(L, T) or _inside(work, L):
            raise SystemExit(f"refusing: {T} is the live project or overlaps it ({L}); give a clone made by `bench_run.py prepare`")
    if not os.path.exists(os.path.join(work, "state", "prepare.json")):
        raise SystemExit(f"refusing: {work}/state/prepare.json missing - not a clone made by `bench_run.py prepare`")
    if not os.path.isdir(os.path.join(T, "review")):
        raise SystemExit(f"refusing: {T}/review missing")
    return T


def fingerprint(paths):
    from p1_clone_runs import dir_fingerprint
    return {p: dir_fingerprint(p) for p in paths if os.path.isdir(p)}


# ------------------------------------------------------------------ rows
def protocol_of(qc):
    """review/<ID>_qc.json -> '1.5T3mm' / '3T' / '1.5T' / '3T3mm' / 'unknown' (meta.acquisition_features: same reading as NOX's inputs)"""
    from uengine.percival.meta import acquisition_features
    a = acquisition_features(qc)
    f, s = a.get("acq_field_t"), a.get("acq_slice_mm")
    if f is None: return "unknown"
    ft = "1.5T" if abs(f - 1.5) < 0.3 else "3T" if abs(f - 3.0) < 0.5 else f"{f:g}T"
    return ft + ("3mm" if s is not None and s >= 2.5 else "")


def build_rows(D, T):
    """final_l gather state -> benchmark rows (labelled + unread) and the drawn missed marks per study"""
    from uengine.percival.meta import _num
    prot = {}
    def P(s):
        if s not in prot:
            try:
                with open(os.path.join(T, "review", f"{s}_qc.json")) as f: prot[s] = protocol_of(json.load(f))
            except (OSError, ValueError): prot[s] = "unknown"
        return prot[s]
    rows = []
    for r in list(D["labelled"]) + list(D["unread"]):
        y = r.get("y"); y = None if y is None else int(y)
        rows.append(dict(patient=str(r["patient"]), study=str(r["study"]), cand_id=str(r["cand_id"]), y=y, score_albus=_num(r.get("math")),
                         math=_num(r.get("math")), protocol=P(str(r["study"])), char=r.get("char") or {}, depth=r.get("depth"), incl_p=r.get("incl_p")))
    missed = dict(Counter(str(m["study"]) for m in D["marks"] if m.get("y") == 1))
    return rows, missed


# ------------------------------------------------------------------ models (benchmark contract: fit_predict(train, test, seed) -> scores)
def fit_albus(tr, te, seed):
    return [q["score_albus"] for q in te]


def make_nox(cols):
    from uengine.percival import meta as MT, learners as LR
    cols = list(cols)
    def fit(tr, te, seed):
        X = MT.X_of(tr, cols, "char"); y = np.array([q["y"] for q in tr], float); g = np.array([q["patient"] for q in tr])
        m = LR.fit_tabular("logistic", X, y, g, MT.training_weights(tr), cols, seed)
        if m is None: return [np.nan] * len(te)
        return m.logit(MT.X_of(te, cols, "char"))
    return fit


def make_frozen_v1(inner_seeds=5):
    """meta.RECIPES['frozen-v1'] outside the app: NOX = penalised logistic on CHAR_NEW, LUMOS out (image_kinds = []), combiner stack_reg on the
    component out-of-fold logits (ALBUS recalibration + NOX), averaged over `inner_seeds` inner fold seeds; components refitted on all training
    rows for the test rows. The training rows only are used (outer test patients never seen)."""
    from uengine.percival import meta as MT, learners as LR
    from uengine.ml_component import MathRecalibration
    RC = MT.RECIPES["frozen-v1"]; assert RC["char_kind"] == "logistic" and RC["image_kinds"] == [] and RC["meta"] == "stack_reg"
    cols = list(MT.CHAR_NEW)
    def comps(trr, ter, y, w):
        mr = MathRecalibration().fit(np.array([q["math"] for q in trr]), y, w)
        nm = LR.fit_tabular("logistic", MT.X_of(trr, cols, "char"), y, np.array([q["patient"] for q in trr]), w, cols, 0)
        zm = mr.logit(np.array([q["math"] for q in ter]))
        zc = nm.logit(MT.X_of(ter, cols, "char")) if nm is not None else np.full(len(ter), np.nan)
        return zm, zc
    def fit(tr, te, seed):
        y = np.array([q["y"] for q in tr], float); g = np.array([q["patient"] for q in tr]); w = MT.training_weights(tr)
        Zm = np.zeros(len(tr)); Zc = np.zeros(len(tr)); n = np.zeros(len(tr))
        for s in range(inner_seeds):
            for a, b in MT.folds(g, 5, 1000 * seed + s, y):
                if len(np.unique(y[a])) < 2: continue
                zm, zc = comps([tr[i] for i in a], [tr[i] for i in b], y[a], w[a])
                Zm[b] += zm; Zc[b] += zc; n[b] += 1
        ok = n > 0; Zm = np.where(ok, Zm / np.maximum(n, 1), np.nan); Zc = np.where(ok, Zc / np.maximum(n, 1), np.nan)
        nan = np.full(len(tr), np.nan)
        M = MT.Meta(RC["meta"]).fit(dict(math=Zm[ok], char=Zc[ok], image=nan[ok]), y[ok], g[ok], w[ok])
        zm, zc = comps(tr, te, y, w)
        return M.logit(dict(math=zm, char=zc, image=np.full(len(te), np.nan)))
    return fit


def make_lumos_depth(epochs=20):
    from uengine.percival import cnn as CNN
    def fit(tr, te, seed):
        trd = [q for q in tr if q.get("depth") is not None]; out = np.full(len(te), np.nan)
        if len(trd) < 20 or len({q["y"] for q in trd}) < 2: return out
        net = CNN.DepthEnsemble(seed).fit(np.stack([np.asarray(q["depth"], np.float32) for q in trd]), np.array([q["y"] for q in trd], float),
                                          np.array([q["patient"] for q in trd]), epochs=epochs)
        ix = [i for i, q in enumerate(te) if q.get("depth") is not None]
        if ix: out[ix] = net.logit(np.stack([np.asarray(te[i]["depth"], np.float32) for i in ix]))
        return out
    return fit


# ------------------------------------------------------------------ commands
def _ver():
    try: commit = subprocess.run(["git", "-C", ROOT, "rev-parse", "--short", "HEAD"], capture_output=True, text=True).stdout.strip() or None
    except OSError: commit = None
    try:
        with open(os.path.join(HERE, "detect_css.py"), "rb") as f: det = "detect_css.py sha256 " + hashlib.sha256(f.read()).hexdigest()[:16]
    except OSError: det = None
    return commit, det


def cmd_prepare(a):
    import p22_v1 as V1
    if not a.base: raise SystemExit("prepare needs --base (the live project, read only)")
    for L in live_paths([a.base]):
        if _inside(a.work, L) or _inside(L, a.work): raise SystemExit(f"refusing: --work {a.work} overlaps the live project {L}")
    before = fingerprint(live_paths([a.base]))
    V1.cmd_prepare(argparse.Namespace(base=a.base, work=a.work, pensieve=a.pensieve))
    if fingerprint(live_paths([a.base])) != before: raise SystemExit("LIVE FILES CHANGED during prepare - STOP")
    print("live project fingerprint unchanged")
    return 0


class _clone_base:
    """CSS_BASE -> the clone for the duration of one command (every default base: lockbox, app helpers), restored afterwards"""
    def __init__(self, T): self.T = T
    def __enter__(self): self.old = os.environ.get("CSS_BASE"); os.environ["CSS_BASE"] = self.T
    def __exit__(self, *a):
        if self.old is None: os.environ.pop("CSS_BASE", None)
        else: os.environ["CSS_BASE"] = self.old


def cmd_gather(a):
    T = check_clone(a.work, [a.live])
    with _clone_base(T): return _gather(a, T)


def _gather(a, T):
    import final_l as FL
    before = fingerprint(live_paths([a.live]))
    FL.cmd_gather(argparse.Namespace(work=a.work))
    if fingerprint(live_paths([a.live])) != before: raise SystemExit("LIVE FILES CHANGED during gather - STOP")
    print("live project fingerprint unchanged")
    return 0


def load_state(work):
    import pickle
    p = os.path.join(work, "state", "l_rows.pkl")
    if not os.path.exists(p): raise SystemExit(f"{p} missing: run `bench_run.py gather --work {work}` first")
    with open(p, "rb") as f: return pickle.load(f)


def final_job_reference():
    """FINAL_JOB L6 (audit/final_results/final_l6_pair.json, seed 0): the top-30 figures this run must be compared with"""
    try:
        with open(FINAL_JOB_L6) as f: d = json.load(f)
        s = d["seeds"][0]["NOX"]
        return dict(labelled=d["labelled"], unread=d["unread"], patients=d["patients"], css_patients=s["css_patients"],
                    albus_top30_css_patients=s["albus_top30_css_patients"], nox_top30_css_patients=s["top30_css_patients"],
                    css_lesions=s["css_lesions"], source=os.path.relpath(FINAL_JOB_L6, ROOT))
    except (OSError, KeyError, ValueError, IndexError): return None


def cmd_run(a):
    T = check_clone(a.work, [a.live])
    with _clone_base(T): return _run(a, T)


def _run(a, T):
    before = fingerprint(live_paths([a.live]))
    from uengine.percival import benchmark as BM, analysis as AN, meta as MT
    D = load_state(a.work); rows, missed = build_rows(D, T)
    out = os.path.join(T, "percival", "benchmark"); os.makedirs(out, exist_ok=True)
    commit, det = _ver(); t0 = time.time()
    lab = [r for r in rows if r["y"] in (0, 1)]
    print(f"rows: {len(rows)} candidates ({len(lab)} read, {sum(r['y'] == 1 for r in lab)} cSS, {len(rows) - len(lab)} unread), "
          f"{len({r['patient'] for r in rows})} patients, {sum(missed.values())} drawn missed marks; protocols "
          f"{dict(Counter(r['protocol'] for r in rows))}", flush=True)
    fp = os.path.join(out, "folds_v1.json")
    if os.path.exists(fp):
        F = BM.load_folds(fp); print(f"folds: frozen file read ({F['sha256']})")
        if sorted(F["patients"]) != sorted({r["patient"] for r in rows}): raise SystemExit("the frozen folds cover other patients than these rows - STOP")
    else:
        F = BM.make_folds(rows, lockbox_base=T); BM.save_folds(F, fp); print(f"folds: written once ({F['sha256']})")
    kw = dict(detector_version=det, commit=commit, missed=missed)
    sc = os.path.join(out, "scorecard.jsonl"); summary = dict(tool=TOOL, claim=CLAIM, commit=commit, folds_sha=F["sha256"], rows=len(rows),
                                                              read=len(lab), unread=len(rows) - len(lab), missed_marks=sum(missed.values()),
                                                              final_job_reference=final_job_reference(), rows_written={})
    models = [("albus", fit_albus), ("nox", make_nox(MT.CHAR_NEW)), ("frozen-v1", make_frozen_v1())]
    for name, fit in models:
        r = BM.score_row(name, rows, F, fit, **kw); BM.append_row(sc, r)
        summary["rows_written"][name] = dict(auc_mean=r["auc_mean"], auc_min=r["auc_min"], auc_max=r["auc_max"],
                                             top30_css_patients=f"{r['top30_model']['css_patients_found']} / {r['top30_model']['css_patients']}",
                                             top30_css_lesions=f"{r['top30_model']['css_lesions_in_top']} / {r['top30_model']['css_lesions']}",
                                             albus_top30_css_patients=f"{r['top30_albus']['css_patients_found']} / {r['top30_albus']['css_patients']}",
                                             patients_lost_vs_albus=r["patients_lost_vs_albus"], unread_in_top30=r["top30_model"]["unread_in_top"],
                                             fp_per_exam_in_top30=r["fp_per_exam_in_top30"],
                                             subgroups={k: dict(auc=v["auc"], n_candidates=v["n_candidates"]) for k, v in r["subgroups"].items()})
        print(f"{name}: {json.dumps(summary['rows_written'][name])}  {time.time() - t0:.0f}s", flush=True)
    # learning curves (component re-fitted on 25-100 % of each fold's training patients; same test folds)
    lc = AN.component_learning_curve(rows, F, make_nox(MT.CHAR_NEW), reps=a.reps)
    with open(os.path.join(out, "learning_curve_nox.json"), "w") as f: json.dump(dict(lc, component="NOX", commit=commit), f, indent=1)
    summary["learning_curve_nox"] = dict(verdict=lc["verdict"], last_step_gain=lc["last_step_gain"], points=[(p["fraction"], p["auc_mean"], p["auc_sd"]) for p in lc["points"]])
    print(f"learning curve NOX: {json.dumps(summary['learning_curve_nox'])}  {time.time() - t0:.0f}s", flush=True)
    if not a.skip_lumos:
        lc = AN.component_learning_curve(rows, F, make_lumos_depth(a.epochs), reps=a.reps)
        with open(os.path.join(out, "learning_curve_lumos_depth1.json"), "w") as f: json.dump(dict(lc, component="LUMOS-depth1", epochs=a.epochs, commit=commit), f, indent=1)
        summary["learning_curve_lumos_depth1"] = dict(verdict=lc["verdict"], last_step_gain=lc["last_step_gain"], points=[(p["fraction"], p["auc_mean"], p["auc_sd"]) for p in lc["points"]])
        print(f"learning curve LUMOS-depth1: {json.dumps(summary['learning_curve_lumos_depth1'])}  {time.time() - t0:.0f}s", flush=True)
    # protocol hold-out (patients with exams on two protocols are listed and left out of THIS analysis only)
    pp = {}
    for r in rows: pp.setdefault(r["patient"], set()).add(r["protocol"])
    mixed = sorted(p for p, s in pp.items() if len(s) > 1)
    ph = BM.protocol_holdout([r for r in rows if r["patient"] not in set(mixed)], make_nox(MT.CHAR_NEW), lockbox_base=T)
    with open(os.path.join(out, "protocol_holdout_nox.json"), "w") as f:
        json.dump(dict(component="NOX", holdout=ph, mixed_protocol_patients_left_out=len(mixed), commit=commit,
                       compare_with="the nox scorecard row's subgroups (same protocol, frozen within-cohort folds)"), f, indent=1, default=float)
    summary["protocol_holdout_nox"] = dict(mixed_protocol_patients_left_out=len(mixed),
                                           **{k: dict(auc=v["auc"], test_patients=v["n_test_patients"], test_css=v["n_test_css"]) for k, v in ph.items()})
    print(f"protocol hold-out NOX: {json.dumps(summary['protocol_holdout_nox'], default=float)}  {time.time() - t0:.0f}s", flush=True)
    # fixed ablation list (NOX feature groups)
    ab = BM.ablation_rows(rows, F, make_nox, MT.CHAR_NEW, **kw)
    for r in ab:
        if "skipped" not in r: BM.append_row(sc, dict(r, name=f"nox: {r['name']}"))
    with open(os.path.join(out, "ablations_nox.json"), "w") as f: json.dump(ab, f, indent=1, default=float)
    summary["ablations_nox"] = {r["name"]: (dict(auc_mean=r.get("auc_mean"), top30=r["top30_model"]["css_patients_found"], removed=r["removed"])
                                            if "skipped" not in r else dict(skipped=r["skipped"], removed=r["removed"])) for r in ab}
    print(f"ablations NOX: {json.dumps(summary['ablations_nox'])}  {time.time() - t0:.0f}s", flush=True)
    summary["seconds"] = round(time.time() - t0)
    if fingerprint(live_paths([a.live])) != before: raise SystemExit("LIVE FILES CHANGED during run - STOP")
    summary["live_fingerprint_unchanged"] = True
    with open(os.path.join(out, "run_summary.json"), "w") as f: json.dump(summary, f, indent=1, default=float)
    print(f"done in {summary['seconds']} s -> {out}")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=("prepare", "gather", "run"))
    ap.add_argument("--work", required=True); ap.add_argument("--base", default=""); ap.add_argument("--live", default="")
    ap.add_argument("--pensieve", default=""); ap.add_argument("--epochs", type=int, default=20); ap.add_argument("--reps", type=int, default=5)
    ap.add_argument("--skip-lumos", action="store_true")
    a = ap.parse_args(argv)
    print(f"{TOOL}: {a.cmd} on clone {os.path.join(os.path.abspath(a.work), 'project')} (live project read only: {', '.join(live_paths([a.base, a.live]))})", flush=True)
    return dict(prepare=cmd_prepare, gather=cmd_gather, run=cmd_run)[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
