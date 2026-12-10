"""benchmark.py - PERCIVAL scorecard on FROZEN folds (IDEAS_FROM_UNIVERSAL_BRAIN.md idea 1). Research / evaluation only.

Nothing here trains a production model, promotes anything or changes another module's behaviour. Every model version gets ONE row,
computed on the same patients and the same stored folds, appended to a scorecard (jsonl, never rewritten).

Row contract (one dict per candidate, ALL candidates of each exam, read or not):
  patient, study, y (1 cSS / 0 not / None unread), score_albus (score_v4), optional: protocol (subgroup key), any model inputs.
Model contract: fit_predict(train_rows, test_rows, seed) -> list of scores for test_rows (higher = more likely cSS).
"""
import hashlib
import json
import os

import numpy as np

from . import validation as V

BENCH_VERSION = "percival-bench/1.0"
DEFAULT_SEEDS = (0, 1, 2, 3, 4)


# ------------------------------------------------------------------ processor contract
def processor_constants():
    """every constant that decides what a model sees, from exam to patch / measurement (read, never changed)"""
    from ..imaging import patches as P
    from . import lumos_depth as LD, cnn as C, eligibility as E, meta as M
    return dict(patch_schema=P.PATCH_SCHEMA, native=P.NATIVE, lumos_depth=LD.LUMOS_INPUT_DEPTH, depth_shape=list(LD.DEPTH_SHAPE),
                depth_channels=list(LD.DEPTH_CHANNELS), z_clip=list(LD.Z_CLIP), spacing=LD.SPACING, lumos_swi=C.LUMOS_INPUT_NEW,
                cnn_shape=list(C.IN_SHAPE), eligibility=E.RULES_VERSION, nox_features=list(M.CHAR_NEW), acq_features=list(M.ACQ_FEATURES))


def processor_hash(consts=None, detector_version=None):
    d = dict(consts if consts is not None else processor_constants()); d["detector_version"] = detector_version
    return hashlib.sha256(json.dumps(d, sort_keys=True, default=str).encode()).hexdigest()[:16]


# ------------------------------------------------------------------ frozen folds
def _patient_y(rows):
    pts = sorted({str(r["patient"]) for r in rows})
    pos = {str(r["patient"]) for r in rows if r.get("y") == 1}
    return pts, pos


def make_folds(rows, k=5, seeds=DEFAULT_SEEDS, lockbox_base=None, check_lockbox=True):
    """patient -> fold for each seed (stratified by cSS candidates, validation.folds). Refuses lockbox patients."""
    if check_lockbox:
        from . import lockbox
        lockbox.assert_no_lockbox(rows, "benchmark folds", base=lockbox_base)
    lab = [r for r in rows if r.get("y") in (0, 1)]
    g = np.array([str(r["patient"]) for r in lab]); y = np.array([float(r["y"]) for r in lab])
    pts = sorted({str(r["patient"]) for r in rows}); assign = {}
    for s in seeds:
        F = V.folds(g, k=k, seed=s, y=y); m = {}
        for i, (_, te) in enumerate(F):
            for p in set(g[te]): m[p] = i
        r_ = np.random.default_rng(1000 + s)                       # patients with no read candidate: spread deterministically
        for p in pts:
            if p not in m: m[p] = int(r_.integers(0, k))
        assign[str(s)] = {p: int(m[p]) for p in pts}
    F = dict(version=BENCH_VERSION, k=k, seeds=list(seeds), patients=pts, assignment=assign)
    F["sha256"] = folds_sha(F); return F


def folds_sha(F):
    return hashlib.sha256(json.dumps(dict(k=F["k"], assignment=F["assignment"]), sort_keys=True).encode()).hexdigest()[:16]


def save_folds(F, path):
    if os.path.exists(path):
        raise FileExistsError(f"{path} exists: frozen folds are never overwritten (write a new version file)")
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w") as f: json.dump(F, f, indent=1, sort_keys=True)


def load_folds(path):
    with open(path) as f: F = json.load(f)
    if folds_sha(F) != F.get("sha256"):
        raise ValueError(f"{path}: fold file altered (sha mismatch)")
    return F


# ------------------------------------------------------------------ out-of-fold scores on the frozen folds
def oof_scores(rows, F, fit_predict, seed):
    a = F["assignment"][str(seed)]; fold = np.array([a[str(r["patient"])] for r in rows]); out = np.full(len(rows), np.nan)
    for i in range(F["k"]):
        te = np.where(fold == i)[0]; tr = [rows[j] for j in np.where(fold != i)[0] if rows[j].get("y") in (0, 1)]
        if len(te) == 0 or len({r["y"] for r in tr}) < 2: continue
        out[te] = np.asarray(fit_predict(tr, [rows[j] for j in te], seed), float)
    return out, fold


def _exams(rows, score):
    E = {}
    for r, s in zip(rows, score):
        e = E.setdefault(str(r["study"]), dict(patient=r["patient"], scores=dict(model={}, albus={}), labels={}, missed=0))
        c = r.get("cand_id", len(e["scores"]["model"]))
        e["scores"]["model"][c] = float(s); e["scores"]["albus"][c] = float(r.get("score_albus", np.nan))
        if r.get("y") in (0, 1): e["labels"][c] = int(r["y"])
    return list(E.values())


def _top30(rows, score, missed=None):
    """missed: {study: n cSS lesions the reader drew that no candidate covers} (count in the lesion denominator)"""
    ex = _exams(rows, score); studies = list(dict.fromkeys(str(r["study"]) for r in rows))
    for st, e in zip(studies, ex): e["missed"] = int((missed or {}).get(st, 0))
    from .meta import top30_all
    return top30_all(ex, ("model", "albus"))


def _fp_per_exam_top(rows, score, k=V.TOP_K):
    st = np.array([str(r["study"]) for r in rows]); y = np.array([r.get("y") for r in rows], object); s = np.asarray(score, float); fp = []
    for e in np.unique(st):
        i = np.where(st == e)[0]; top = i[np.argsort(-np.nan_to_num(s[i], nan=-np.inf), kind="mergesort")[:k]]
        fp.append(sum(1 for j in top if y[j] == 0))
    return float(np.mean(fp)) if fp else None


# ------------------------------------------------------------------ grades (per hemisphere, patient level)
def weighted_kappa(a, b, n_cat=3):
    """quadratic weighted kappa between two integer gradings (0..n_cat-1)"""
    a = np.asarray(a, int); b = np.asarray(b, int)
    if len(a) == 0: return None
    O = np.zeros((n_cat, n_cat))
    for i, j in zip(a, b): O[i, j] += 1
    W = np.array([[(i - j) ** 2 for j in range(n_cat)] for i in range(n_cat)], float) / (n_cat - 1) ** 2
    Ex = np.outer(O.sum(1), O.sum(0)) / O.sum(); d = (W * Ex).sum()
    return None if d == 0 else float(1 - (W * O).sum() / d)


def grade_agreement(model_grades, reader_grades):
    """{patient: (L, R)} each 0-2 -> per-hemisphere weighted kappa + exact agreement, on patients present in both"""
    P = sorted(set(model_grades) & set(reader_grades))
    if not P: return dict(n_patients=0)
    m = np.array([model_grades[p] for p in P], int).ravel(); r = np.array([reader_grades[p] for p in P], int).ravel()
    return dict(n_patients=len(P), kappa_hemisphere=weighted_kappa(m, r), exact_hemisphere=float((m == r).mean()))


# ------------------------------------------------------------------ one scorecard row
def score_row(name, rows, F, fit_predict, consts=None, detector_version=None, albus_not_shown=None, grades=None, commit=None, missed=None):
    """-> dict row. albus_not_shown: lesions the detector never shows (part M), carried as context per detector version.
    grades: optional (model_grades, reader_grades) for the per-hemisphere row."""
    y_all = np.array([r.get("y") if r.get("y") in (0, 1) else -1 for r in rows], float); lab = y_all >= 0
    per_seed = []; tops = []; fps = []
    for s in F["seeds"]:
        sc, fold = oof_scores(rows, F, fit_predict, s)
        auc = V.fold_auc(y_all[lab], sc[lab], fold[lab]); per_seed.append(auc)
        tops.append(_top30(rows, sc, missed)); fps.append(_fp_per_exam_top(rows, sc))
    aucs = [a for a in per_seed if a is not None]
    t0 = tops[0]; groups = {}
    prot = sorted({str(r.get("protocol")) for r in rows if r.get("protocol") is not None})
    if prot:
        sc0, fold0 = oof_scores(rows, F, fit_predict, F["seeds"][0])
        for p in prot:
            m = np.array([str(r.get("protocol")) == p for r in rows]); ml = m & lab
            groups[p] = dict(n_candidates=int(ml.sum()), auc=V.fold_auc(y_all[ml], sc0[ml], fold0[ml]) if ml.any() else None,
                             top30=_top30([r for r, k in zip(rows, m) if k], sc0[m])["model"])
    row = dict(bench=BENCH_VERSION, name=name, folds_sha=F["sha256"], processor_hash=processor_hash(consts, detector_version),
               commit=commit, n_patients=len(F["patients"]), n_labelled=int(lab.sum()), n_css=int((y_all == 1).sum()),
               auc_mean=float(np.mean(aucs)) if aucs else None, auc_min=float(min(aucs)) if aucs else None,
               auc_max=float(max(aucs)) if aucs else None, auc_per_seed=per_seed,
               top30_model=t0["model"], top30_albus=t0["albus"], patients_lost_vs_albus=t0.get("model_loses_vs_albus"),
               top30_found_per_seed=[t["model"]["css_patients_found"] for t in tops],
               fp_per_exam_in_top30=float(np.mean([f for f in fps if f is not None])) if any(f is not None for f in fps) else None,
               albus_not_shown=albus_not_shown, subgroups=groups)
    if grades is not None: row["grades"] = grade_agreement(*grades)
    return row


def append_row(path, row):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "a") as f: f.write(json.dumps(row, sort_keys=True, default=float) + "\n")


def read_rows(path):
    if not os.path.exists(path): return []
    with open(path) as f: return [json.loads(l) for l in f if l.strip()]


# ------------------------------------------------------------------ IDEAS 10.3: leave-one-protocol-out
def protocol_holdout(rows, fit_predict, key="protocol", seed=0, lockbox_base=None, check_lockbox=True):
    """train on every protocol but one, test on the left-out protocol (whole patients; a patient never spans both sides).
    Compared with the same model under the frozen within-cohort folds, a large drop flags a scanner dependence. Evaluation only.
    -> {protocol: dict(n_train_patients, n_test_patients, n_test_labelled, n_test_css, auc, top30)}"""
    if check_lockbox:
        from . import lockbox
        lockbox.assert_no_lockbox(rows, "benchmark protocol hold-out", base=lockbox_base)
    pp = {}
    for r in rows: pp.setdefault(str(r["patient"]), set()).add(str(r.get(key)))
    mixed = sorted(p for p, s in pp.items() if len(s) > 1)
    if mixed: raise ValueError(f"{len(mixed)} patient(s) have exams on more than one {key}: hold-out by {key} would split a patient")
    out = {}
    for P in sorted({str(r.get(key)) for r in rows}):
        te = [r for r in rows if str(r.get(key)) == P]; tr = [r for r in rows if str(r.get(key)) != P and r.get("y") in (0, 1)]
        y = np.array([r.get("y") if r.get("y") in (0, 1) else -1 for r in te], float); lab = y >= 0
        res = dict(n_train_patients=len({r["patient"] for r in tr}), n_test_patients=len({r["patient"] for r in te}),
                   n_test_labelled=int(lab.sum()), n_test_css=int((y == 1).sum()), auc=None, top30=None)
        if len({r["y"] for r in tr}) == 2 and len(set(y[lab])) == 2:
            sc = np.asarray(fit_predict(tr, te, seed), float)
            res["auc"] = V._auc(y[lab], sc[lab]); res["top30"] = _top30(te, sc)["model"]
        out[P] = res
    return out


# ------------------------------------------------------------------ IDEAS 10.7: fixed ablation list on the frozen folds
#: feature GROUPS removed one at a time from NOX (columns matched by name). The component ablations live in nested.ABLATIONS.
FEATURE_ABLATIONS = {
    "without acquisition": lambda c: c.startswith("acq_"),
    "without pial depth": lambda c: "pial" in c,
    "without score_v4": lambda c: c in ("score_v4", "score_albus"),
}


def ablation_rows(rows, F, make_fit, columns, ablations=None, **kw):
    """make_fit(columns) -> fit_predict using only those columns. One scorecard row for the full set and one per removed group,
    all on the same frozen folds; each row records which columns were removed. -> list of rows"""
    ablations = FEATURE_ABLATIONS if ablations is None else ablations
    out = [dict(score_row("full", rows, F, make_fit(list(columns)), **kw), removed=[])]
    for name, drop in ablations.items():
        gone = [c for c in columns if drop(c)]; keep = [c for c in columns if not drop(c)]
        r = score_row(name, rows, F, make_fit(keep), **kw) if gone and keep else dict(name=name, skipped="no column matched" if not gone else "nothing left")
        r["removed"] = gone; out.append(r)
    return out
