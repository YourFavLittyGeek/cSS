"""NOX 37-measurement incremental value validation (user's framework, 2026-12-01).

Question: do the seven full-extent measurements (uengine/imaging/refine.py) add reproducible, independent and generalisable information to
NOX's 30 ridge-core measurements? Nothing here assumes that they help or that they harm, and nothing here changes NOX: a run only measures and
records. Adoption is a separate, named step (adopt()) that is refused unless the configuration passed every acceptance rule on enough real,
expert-labelled development patients.

Models, all on the SAME patient-grouped outer folds (stratified by patient cSS status), with the same inner patient-grouped CV:
  A      logistic on the 30 core measurements                      (baseline)
  B      logistic on the 30 + 7 extent measurements                (expanded)
  A_nl   gradient-boosted trees on the 30                          (nonlinear baseline)
  C      gradient-boosted trees on the 37; the inner CV chooses depth 1 (additive, no interactions) or depth 2 (pairwise interactions), so an
         interaction is used only when it is validated on inner folds
  D_*    ablations: 30 + each extent measurement alone, 30 + each scientific group (size / shape / contrast / leak), B minus each measurement
The logistic models choose their penalty on inner patient-grouped folds (fit_nested): the evaluation is nested.

Per model (out-of-fold): AUC, PR-AUC, log loss, Brier, calibration slope / intercept and ECE, lesion-level sensitivity at the prespecified
FP rate per study (FP_TARGET, plus FP_POINTS), precision / recall / FP per study at that operating point, patient-level AUC, subgroup AUCs.
Paired against its reference (B, D_* vs A; C vs A_nl; C vs B): patient bootstrap of every difference (percentile CI; p from the bootstrap SE,
normal approximation), Holm correction over the family of comparisons, per-fold differences (fold stability).
Feature analysis: Spearman correlation with the core measurements (redundancy), VIF on the 37 (multicollinearity), coefficient sign / size
stability across outer folds, stability selection on patients (descriptive only - importance is never evidence of benefit).
Measurement validation (images, read only): invariants (mathematical correctness), exact repeat (reproducibility), whole-image translation
(spatial stability), dark map shifted 1 voxel against the cores (registration sensitivity), every second slice (resolution sensitivity), the
share of extents stopped by the 5 mm limit and the correlation with vessel measurements (susceptibility to adjacent structures).

Acceptance (per configuration; a 'pass' is the only state adopt() accepts):
  - enough data (MIN_DATA) and no synthetic rows, else 'insufficient_data' / 'implementation_check_only';
  - reproducible improvement: log loss better with Holm-adjusted p < ALPHA and better in >= FOLD_SHARE of the outer folds, OR complementary
    value: sensitivity at FP_TARGET better with Holm-adjusted p < ALPHA and log loss not worse (upper CI of the difference <= 0.01);
  - no unacceptable FP increase: at the reference's own sensitivity at FP_TARGET, FP per study may rise by at most FP_TOL (upper CI);
  - no subgroup deterioration: no subgroup with an AUC difference whose upper CI < 0;
  - calibration not damaged: calibration slope within CAL_RANGE or no further from 1 than the reference's.
Locked-test rows are refused (the final independent test is reserved until every decision is made). Every run is written to
<store>/experiments/nox37_runNNN.json (immutable) and indexed in Pensieve (pensieve_index experiments table)."""
import glob
import hashlib
import json
import math
import os
import time

import numpy as np

from . import learners as LR
from . import meta as MT
from . import validation as V

SCHEMA = "nox37-validation/1.1"   # 1.1: experimental specification versions (spec 2.0 default) + segmentation-QC stratum
CORE = list(MT.CHAR)
EXTENT_V1 = ["extent_extent_mm3", "extent_growth_ratio", "extent_thickness_mm", "extent_contrast_in_out", "extent_extent_slices", "extent_extent_mm",
             "extent_cap_frac"]
# 2026-12-01 revised experimental specification (user decision after the segmentation geometry audit, docs/percival_app/SEGMENTATION_GEOMETRY_AUDIT.md):
# keep volume + thickness; contrast + length provisionally; extent_slices -> craniocaudal length in mm (slices x slice thickness: protocol
# independent); growth_ratio removed (ratio to the core volume, core-erosion ICC 0.01); cap_frac = segmentation-quality indicator (stratum,
# never a predictor). Version 1.0 = the frozen baseline (tag nox37-experimental-baseline), still runnable.
SPECS = {
    "1.0": dict(predictors=EXTENT_V1, provisional=[], qc=None, removed=[], replaced={},
                groups=dict(size=["extent_extent_mm3", "extent_extent_slices", "extent_extent_mm"], shape=["extent_growth_ratio", "extent_thickness_mm"],
                            contrast=["extent_contrast_in_out"], leak=["extent_cap_frac"])),
    "2.0": dict(predictors=["extent_extent_mm3", "extent_thickness_mm", "extent_contrast_in_out", "extent_extent_mm", "extent_cc_mm"],
                provisional=["extent_contrast_in_out", "extent_extent_mm"], qc="extent_cap_frac", qc_threshold=0.2,
                removed=["extent_growth_ratio"], replaced={"extent_extent_slices": "extent_cc_mm"},
                groups=dict(size=["extent_extent_mm3", "extent_extent_mm", "extent_cc_mm"], shape=["extent_thickness_mm"], contrast=["extent_contrast_in_out"])),
}
SPEC_DEFAULT = "2.0"
EXTENT = SPECS[SPEC_DEFAULT]["predictors"]          # the current experimental set (v2); the frozen v1 set is EXTENT_V1
GROUPS = SPECS[SPEC_DEFAULT]["groups"]
FP_TARGET = 1.0
FP_POINTS = (0.5, 1.0, 2.0)
MIN_DATA = dict(patients=20, css_patients=10, css=50, non_css=50)
ALPHA = 0.05
FOLD_SHARE = 0.8
FP_TOL = 0.25
CAL_RANGE = (0.8, 1.25)
VESSEL = ("x1_vessel_continuity_mm", "vessel_wm_mm", "local_cont_max_mm")


class ValidationError(ValueError):
    pass


# ------------------------------------------------------------------ data
def matrix(rows, cols):
    """rows: dict(char {30 core}, extent {7}) -> X (NaN = missing)"""
    def one(r, c):
        for src in ("char", "extent", "more"):                            # more = other recorded measurements (Shadow Lab hypotheses)
            v = (r.get(src) or {}).get(c)
            if v is not None: return float(v)
        return np.nan
    def val(r, c):
        if "*" in c:                                                       # a Shadow Lab interaction = product of two measurements
            a, b = c.split("*", 1); return one(r, a) * one(r, b)
        return one(r, c)
    return np.array([[val(r, c) for c in cols] for r in rows], float).reshape(len(rows), len(cols))


def check_rows(rows):
    from . import lockbox as LB                                       # P0.5: Shadow / NOX-37 experiments never see lockbox patients
    LB.assert_no_lockbox(rows, "nox37_experiment")
    if any(r.get("test") or r.get("partition") == "test" for r in rows):
        raise ValidationError("refused: locked-test rows given - the final independent test is reserved until every decision is made")
    if any(r.get("y") not in (0, 1) for r in rows): raise ValidationError("every row needs an expert label y in {0, 1}")
    if any(not r.get("patient") for r in rows): raise ValidationError("every row needs its patient (patient-grouped folds)")


def sufficiency(rows):
    y = np.array([r["y"] for r in rows]); g = np.array([str(r["patient"]) for r in rows])
    have = dict(patients=len(set(g)), css_patients=len(set(g[y == 1])), css=int(y.sum()), non_css=int((1 - y).sum()))
    short = {k: f"{have[k]} < {v}" for k, v in MIN_DATA.items() if have[k] < v}
    return dict(have, required=dict(MIN_DATA), sufficient=not short, short=short)


# ------------------------------------------------------------------ models
def _fit_predict(kind, Xtr, ytr, gtr, Xte, cols, seed):
    if kind == "logistic":
        m = LR.fit_tabular("logistic", Xtr, ytr, gtr, None, cols, seed)
        return (None, None) if m is None else (MT.sigmoid(m.logit(Xte)), m)
    # gbt: the inner patient-grouped CV chooses depth 1 (additive) or 2 (pairwise interactions)
    best, F = None, MT.folds(gtr, 3, seed + 11, ytr)
    for depth in (1, 2):
        p = np.full(len(ytr), np.nan)
        for tr, te in F:
            if len(np.unique(ytr[tr])) < 2: continue
            try: p[te] = MT.sigmoid(LR.GBTrees(cols, depth=depth, seed=seed).fit(Xtr[tr], ytr[tr]).logit(Xtr[te]))
            except ValueError: pass
        ok = np.isfinite(p)
        if ok.sum() < 5: continue
        pc = np.clip(p[ok], 1e-6, 1 - 1e-6); ll = float(-np.mean(ytr[ok] * np.log(pc) + (1 - ytr[ok]) * np.log(1 - pc)))
        if best is None or ll < best[1] - 1e-9: best = (depth, ll)
    depth = best[0] if best else 1
    try: m = LR.GBTrees(cols, depth=depth, seed=seed).fit(Xtr, ytr); m.chosen_depth = depth; return MT.sigmoid(m.logit(Xte)), m
    except ValueError: return None, None


def configurations(spec=SPEC_DEFAULT):
    """-> {name: (kind, columns, reference)}; the reference is the model each one is compared with"""
    EX, GR = SPECS[spec]["predictors"], SPECS[spec]["groups"]
    C = dict(A=("logistic", CORE, None), B=("logistic", CORE + EX, "A"), A_nl=("gbt", CORE, None), C=("gbt", CORE + EX, "A_nl"))
    for e in EX: C[f"D_add_{e}"] = ("logistic", CORE + [e], "A")
    for k, cols in GR.items():
        if len(cols) > 1: C[f"D_group_{k}"] = ("logistic", CORE + cols, "A")
    for e in EX: C[f"D_drop_{e}"] = ("logistic", CORE + [x for x in EX if x != e], "B")
    return C


def oof(rows, k=5, seed=0, configs=None, progress=None):
    """out-of-fold probabilities of every configuration on the SAME outer folds -> (P {name: p}, folds, extras)"""
    y = np.array([r["y"] for r in rows], float); g = np.array([str(r["patient"]) for r in rows])
    F = MT.folds(g, k, seed, y); C = configs or configurations(); P, coef, depth = {}, {}, {}
    for i, (name, (kind, cols, _)) in enumerate(C.items()):
        X = matrix(rows, cols); p = np.full(len(y), np.nan); cf = []; dp = []
        for tr, te in F:
            if len(np.unique(y[tr])) < 2: continue
            pr, m = _fit_predict(kind, X[tr], y[tr], g[tr], X[te], cols, seed)
            if pr is None: continue
            p[te] = pr
            if kind == "logistic": cf.append(np.asarray(m.beta[1:], float))     # standardised coefficients (Preprocessor z-scores)
            else: dp.append(int(getattr(m, "chosen_depth", 1)))
        P[name] = p
        if cf: coef[name] = np.array(cf)
        if dp: depth[name] = dp
        if progress: progress(f"model {name}", (i + 1) / len(C))
    return P, F, dict(coef=coef, depth=depth)


# ------------------------------------------------------------------ metrics
def sens_at_fp(y, p, studies, f):
    """lesion sensitivity with at most f false positives per study (threshold = just above the (f x studies + 1)-th highest negative)"""
    m = np.isfinite(p); y, p, s = y[m], p[m], np.asarray(studies)[m]
    n_st, n1 = len(set(s)), int((y == 1).sum())
    if not n_st or not n1: return None, None
    neg = np.sort(p[y == 0])[::-1]; kk = int(np.floor(f * n_st))
    t = -np.inf if kk >= len(neg) else neg[kk]
    return float((p[y == 1] > t).sum() / n1), float(t)


def fp_at_sens(y, p, studies, sens):
    """false positives per study at the lowest threshold that still gives the target sensitivity"""
    m = np.isfinite(p); y, p, s = y[m], p[m], np.asarray(studies)[m]
    pos = np.sort(p[y == 1])[::-1]
    if not len(pos) or sens is None: return None
    t = pos[min(len(pos) - 1, max(0, int(np.ceil(sens * len(pos))) - 1))]
    return float(((p >= t) & (y == 0)).sum() / max(len(set(s)), 1))


def ece(y, p, bins=10):
    m = np.isfinite(p); y, p = y[m], p[m]
    if not len(y): return None
    e = np.minimum((p * bins).astype(int), bins - 1)
    return float(sum(abs(y[e == b].mean() - p[e == b].mean()) * (e == b).mean() for b in range(bins) if (e == b).any()))


def _ll(y, p): pc = np.clip(p, 1e-6, 1 - 1e-6); return float(-np.mean(y * np.log(pc) + (1 - y) * np.log(1 - pc)))


def model_metrics(y, p, g, studies, subgroups):
    M = MT.metrics(y, p, g, boot=200)
    s1, t1 = sens_at_fp(y, p, studies, FP_TARGET)
    M["sens_at_fp"] = {str(f): sens_at_fp(y, p, studies, f)[0] for f in FP_POINTS}
    if t1 is not None:
        sel = np.isfinite(p) & (p > t1); tp = int((sel & (y == 1)).sum()); fp = int((sel & (y == 0)).sum())
        M["operating_point"] = dict(fp_target=FP_TARGET, threshold=t1, precision=tp / max(tp + fp, 1), recall=s1, fp_per_study=fp / max(len(set(studies)), 1))
    M["ece"] = ece(y, p)
    M["patient"] = V.patient_level(y, p, g, n=200)
    M["subgroups"] = {k: {v: dict(n=int(m_.sum()), auc=MT.auc(y[m_], p[m_])) for v, m_ in masks.items()} for k, masks in subgroups.items()}
    return M


def _subgroup_masks(rows, min_patients=3):
    out = {}
    keys = sorted({k for r in rows for k, v in (r.get("subgroups") or {}).items() if v})
    y = np.array([r["y"] for r in rows]); g = np.array([str(r["patient"]) for r in rows])
    for k in keys:
        vals = np.array([str((r.get("subgroups") or {}).get(k) or "") for r in rows]); d = {}
        for v in sorted(set(vals) - {""}):
            m = vals == v
            if len(set(g[m])) >= min_patients and len(set(y[m])) == 2: d[v] = m
        if len(d) >= 2: out[k] = d
    return out


def paired(y, a, b, g, studies, subgroups, F, n=1000, seed=0):
    """b (candidate) minus a (reference) on the candidates both scored: patient bootstrap of every difference + per-fold log loss"""
    ok = np.isfinite(a) & np.isfinite(b); y, a, b, g, st = y[ok], a[ok], b[ok], g[ok], np.asarray(studies)[ok]
    sa = sens_at_fp(y, a, st, FP_TARGET)[0]
    stats = dict(logloss=lambda i: _ll(y[i], b[i]) - _ll(y[i], a[i]),
                 auc=lambda i: (MT.auc(y[i], b[i]) or np.nan) - (MT.auc(y[i], a[i]) or np.nan),
                 pr_auc=lambda i: (MT.pr_auc(y[i], b[i]) or np.nan) - (MT.pr_auc(y[i], a[i]) or np.nan),
                 brier=lambda i: float(np.mean((b[i] - y[i]) ** 2) - np.mean((a[i] - y[i]) ** 2)),
                 sens_at_fp=lambda i: (sens_at_fp(y[i], b[i], st[i], FP_TARGET)[0] or 0.0) - (sens_at_fp(y[i], a[i], st[i], FP_TARGET)[0] or 0.0),
                 fp_at_ref_sens=lambda i: (fp_at_sens(y[i], b[i], st[i], sa) or 0.0) - (fp_at_sens(y[i], a[i], st[i], sa) or 0.0))
    better_low = dict(logloss=True, brier=True, fp_at_ref_sens=True, auc=False, pr_auc=False, sens_at_fp=False)
    allidx = np.arange(len(y)); u = np.unique(g); idx = {q: np.where(g == q)[0] for q in u}; rng = np.random.default_rng(seed)
    B = {k: [] for k in stats}
    for _ in range(n):
        i = np.concatenate([idx[q] for q in rng.choice(u, len(u))])
        if len(np.unique(y[i])) < 2: continue
        for k, f in stats.items():
            v = f(i)
            if np.isfinite(v): B[k].append(v)
    out = {}
    for k, f in stats.items():
        v = np.array(B[k]); est = f(allidx)
        if len(v) < 50: out[k] = dict(delta=est, ci95=None, p=None); continue
        imp = (est < 0) if better_low[k] else (est > 0); sd = float(np.std(v))
        pz = 1.0 if sd == 0 else math.erfc(abs(est) / sd / math.sqrt(2))       # two-sided, normal approximation with the bootstrap SE
        out[k] = dict(delta=float(est), ci95=[float(np.percentile(v, 2.5)), float(np.percentile(v, 97.5))], se=sd, p=float(pz), improves=bool(imp))
    # per-fold log loss difference (fold stability)
    pos = np.where(ok)[0]; inv = {j: t for t, j in enumerate(pos)}; fd = []
    for _, te in F:
        t = [inv[j] for j in te if j in inv]
        if len(t) >= 5 and len(np.unique(y[t])) == 2: fd.append(_ll(y[t], b[t]) - _ll(y[t], a[t]))
    out["folds"] = dict(logloss_delta=fd, better_share=float(np.mean(np.array(fd) < 0)) if fd else None)
    sg = {}
    for key, masks in subgroups.items():
        for val, m in masks.items():
            mm = m[ok]; gi = g[mm]; ui = np.unique(gi); ii = {q: np.where(mm)[0][gi == q] for q in ui}; D = []
            for _ in range(300):
                j = np.concatenate([ii[q] for q in rng.choice(ui, len(ui))])
                da, db = MT.auc(y[j], a[j]), MT.auc(y[j], b[j])
                if da is not None and db is not None: D.append(db - da)
            e_a, e_b = MT.auc(y[mm], a[mm]), MT.auc(y[mm], b[mm])
            sg[f"{key}={val}"] = dict(n=int(mm.sum()), patients=len(ui), delta_auc=None if e_a is None or e_b is None else e_b - e_a,
                                      ci95=[float(np.percentile(D, 2.5)), float(np.percentile(D, 97.5))] if len(D) >= 50 else None)
    out["subgroups"] = sg
    return out


def holm(pvals):
    """{name: p} -> {name: Holm-adjusted p}"""
    items = sorted(((p, k) for k, p in pvals.items() if p is not None)); m = len(items); adj, run = {}, 0.0
    for i, (p, k) in enumerate(items): run = max(run, min(1.0, (m - i) * p)); adj[k] = run
    return adj


# ------------------------------------------------------------------ feature analysis
def _rank(x):
    o = np.argsort(x, kind="mergesort"); r = np.empty(len(x)); r[o] = np.arange(len(x)); return r


def spearman(a, b):
    m = np.isfinite(a) & np.isfinite(b)
    if m.sum() < 5 or np.std(a[m]) == 0 or np.std(b[m]) == 0: return None
    return float(np.corrcoef(_rank(a[m]), _rank(b[m]))[0, 1])


def feature_analysis(rows, extras, seed=0, extent=None):
    EXTENT = list(extent or SPECS[SPEC_DEFAULT]["predictors"])
    X = matrix(rows, CORE + EXTENT); nC = len(CORE)
    red = {}
    for j, e in enumerate(EXTENT):
        r = [(spearman(X[:, nC + j], X[:, i]), c) for i, c in enumerate(CORE)]; r = [(abs(v), v, c) for v, c in r if v is not None]
        top = sorted(r, reverse=True)[:3]
        red[e] = dict(max_abs_rho_core=top[0][0] if top else None, most_similar=[dict(measure=c, rho=round(v, 3)) for _, v, c in top],
                      coverage=float(np.isfinite(X[:, nC + j]).mean()))
    within = {f"{a}|{b}": spearman(X[:, nC + i], X[:, nC + j]) for i, a in enumerate(EXTENT) for j, b in enumerate(EXTENT) if i < j}
    med = np.nanmedian(np.where(np.isfinite(X), X, np.nan), axis=0); med = np.where(np.isfinite(med), med, 0.0); Z = np.where(np.isfinite(X), X, med)
    sd = Z.std(0); keep = sd > 0; Z = (Z[:, keep] - Z[:, keep].mean(0)) / sd[keep]; names = [c for c, k in zip(CORE + EXTENT, keep) if k]; vif = {}
    for j, c in enumerate(names):
        o = np.delete(Z, j, 1); beta, *_ = np.linalg.lstsq(np.c_[np.ones(len(Z)), o], Z[:, j], rcond=None)
        r2 = 1 - np.mean((Z[:, j] - np.c_[np.ones(len(Z)), o] @ beta) ** 2) / max(np.var(Z[:, j]), 1e-12)
        vif[c] = float(1 / max(1 - r2, 1e-9))
    stab = {}
    cf = extras["coef"].get("B")
    if cf is not None and len(cf):
        for j, e in enumerate(EXTENT):
            v = cf[:, nC + j]; stab[e] = dict(mean=float(v.mean()), sd=float(v.std()), sign_consistency=float(max((v > 0).mean(), (v < 0).mean())), folds=len(v))
    from uengine import shadow_governed as SG
    sel = SG.stability_selection([dict(y=r["y"], patient=r["patient"], features={c: (None if not np.isfinite(x) else float(x)) for c, x in zip(CORE + EXTENT, xx)})
                                  for r, xx in zip(rows, X)], CORE + EXTENT, seed=seed)
    return dict(redundancy=red, extent_intercorrelation=within, vif={c: round(v, 2) for c, v in vif.items() if c in EXTENT or v > 10},
                coefficient_stability=stab, stability_selection=[s for s in sel if s["measurement"] in EXTENT],
                interaction_depth_chosen=extras["depth"], note="feature importance, coefficients and selection are descriptive only - never evidence of benefit")


# ------------------------------------------------------------------ acceptance
def verdict(name, comp, M, ref, suff, synthetic, adj):
    reasons = []
    if synthetic: return dict(status="implementation_check_only", reasons=["synthetic data verify the implementation; they cannot establish real-world benefit"])
    if not suff["sufficient"]: return dict(status="insufficient_data", reasons=[f"not enough expert-labelled development data: {', '.join(f'{k} {v}' for k, v in suff['short'].items())}"])
    ll, se, fp = comp["logloss"], comp["sens_at_fp"], comp["fp_at_ref_sens"]
    p_ll, p_se = adj.get(f"{name}:logloss"), adj.get(f"{name}:sens_at_fp")
    fs = comp["folds"]["better_share"]
    improved = ll.get("improves") and p_ll is not None and p_ll < ALPHA and fs is not None and fs >= FOLD_SHARE
    complementary = (se.get("improves") and p_se is not None and p_se < ALPHA and ll.get("ci95") is not None and ll["ci95"][1] <= 0.01)
    if not (improved or complementary):
        reasons.append(f"no reproducible improvement (log loss delta {ll.get('delta'):+.4f}, Holm p {p_ll}, better in {fs} of folds; "
                       f"sensitivity at {FP_TARGET} FP/study delta {se.get('delta'):+.3f}, Holm p {p_se})")
    if fp.get("ci95") is not None and fp["ci95"][1] > FP_TOL: reasons.append(f"false positives may rise: +{fp['ci95'][1]:.2f} FP/study (upper CI) at the reference's sensitivity")
    bad = [k for k, v in comp["subgroups"].items() if v.get("ci95") and v["ci95"][1] < 0]
    if bad: reasons.append(f"subgroup deterioration: {', '.join(bad)}")
    cs, cr = M.get("calib_slope"), ref.get("calib_slope")
    if cs is not None and not (CAL_RANGE[0] <= cs <= CAL_RANGE[1]) and (cr is None or abs(np.log(max(cs, 1e-6))) > abs(np.log(max(cr, 1e-6)))):
        reasons.append(f"calibration slope {cs:.2f} outside {CAL_RANGE} and further from 1 than the reference ({cr})")
    if reasons: return dict(status="rejected" if (improved or complementary) else "no_improvement", reasons=reasons)
    return dict(status="pass", basis="reproducible improvement" if improved else "complementary value", reasons=[])


# ------------------------------------------------------------------ run + record
def _dir(store): return os.path.join(store, "experiments")


def qc_stratum(r, spec):
    """segmentation-quality stratum from the QC indicator (cap_frac): 'image-bounded' growth ended inside the image, 'cap-bounded' growth was
    stopped by the expansion limit (the extent is then a lower bound); 'unknown' without a current extent"""
    S = SPECS[spec]
    if not S.get("qc"): return None
    v = (r.get("extent") or {}).get(S["qc"])
    return "unknown" if v is None else ("cap-bounded" if float(v) > S["qc_threshold"] else "image-bounded")


def run(store, rows, k=5, seed=0, n_boot=1000, synthetic=False, robustness=None, progress=None, actor="PERCIVAL", extra=None, purpose="extent", spec=SPEC_DEFAULT):
    """evaluate every configuration of the experimental specification `spec` (+ extra {name: (kind, columns, reference)}, e.g. a Shadow Lab
    hypothesis), record the run (immutable) and return it. rows: development patients only. Never changes NOX."""
    if spec not in SPECS: raise ValidationError(f"unknown experimental specification {spec}")
    check_rows(rows)
    rows = [dict(r, subgroups=dict(r.get("subgroups") or {}, **({"segmentation_qc": qc_stratum(r, spec)} if SPECS[spec].get("qc") else {}))) for r in rows]
    suff = sufficiency(rows); y = np.array([r["y"] for r in rows], float); g = np.array([str(r["patient"]) for r in rows])
    st = np.array([str(r["study"]) for r in rows]); SGm = _subgroup_masks(rows); C = dict(configurations(spec), **(extra or {}))
    P, F, extras = oof(rows, k, seed, C, progress)
    M = {n: model_metrics(y, P[n], g, st, SGm) for n in C}
    comps = {}
    for n, (_, _, ref) in C.items():
        if ref: comps[n] = dict(reference=ref, **paired(y, P[ref], P[n], g, st, SGm, F, n_boot, seed))
    comps["C_vs_B"] = dict(reference="B", **paired(y, P["B"], P["C"], g, st, SGm, F, n_boot, seed))
    raw = {f"{n}:{m}": c[m]["p"] for n, c in comps.items() for m in ("logloss", "sens_at_fp")}
    adj = holm(raw)
    V_ = {n: verdict(n, c, M[n if n != "C_vs_B" else "C"], M[c["reference"]], suff, synthetic, adj) for n, c in comps.items()}
    FA = feature_analysis(rows, extras, seed, SPECS[spec]["predictors"])
    QC = None
    if SPECS[spec].get("qc"):
        qs = np.array([r["subgroups"]["segmentation_qc"] for r in rows])
        QC = dict(indicator=SPECS[spec]["qc"], threshold=SPECS[spec]["qc_threshold"], share={v: float((qs == v).mean()) for v in sorted(set(qs))},
                  auc_by_stratum={n: {v: MT.auc(y[qs == v], P[n][qs == v]) for v in sorted(set(qs)) if len(set(y[qs == v])) == 2} for n in ("A", "B")},
                  role="segmentation-quality indicator: a stratum for robustness (no subgroup deterioration) - never a predictor")
    data_hash = hashlib.sha256(json.dumps(sorted((r["study"], str(r["cand_id"]), int(r["y"])) for r in rows)).encode()).hexdigest()[:16]
    os.makedirs(_dir(store), exist_ok=True)
    rid = f"nox37_run{len(glob.glob(os.path.join(_dir(store), 'nox37_run*.json'))) + 1:03d}"
    R = dict(schema=SCHEMA, id=rid, created=time.strftime("%Y-%m-%d %H:%M:%S"), actor=actor, purpose=purpose, synthetic=bool(synthetic), data_hash=data_hash,
             spec=dict(version=spec, **{k: v for k, v in SPECS[spec].items()}), segmentation_qc=QC,
             data=dict(suff, rows=len(rows), studies=len(set(st)), partition="development only (locked test untouched)"),
             settings=dict(k_outer=k, k_inner="fit_nested (logistic) / 3 (trees)", seed=seed, n_boot=n_boot, fp_target=FP_TARGET, fp_points=list(FP_POINTS),
                           alpha=ALPHA, fold_share=FOLD_SHARE, fp_tol=FP_TOL, cal_range=list(CAL_RANGE), min_data=MIN_DATA),
             folds=[sorted(set(g[te].tolist())) for _, te in F],
             configurations={n: dict(kind=kd, columns=cols, reference=ref) for n, (kd, cols, ref) in C.items()},
             metrics=M, comparisons=comps, holm_adjusted=adj, verdicts=V_, feature_analysis=FA, measurement_validation=robustness,
             accepted=[n for n, v in V_.items() if v["status"] == "pass"],
             rejected=[dict(configuration=n, status=v["status"], reasons=v["reasons"]) for n, v in V_.items() if v["status"] != "pass"],
             rules="the 30 core measurements are always kept; nothing is adopted automatically; adoption needs a 'pass', real data and a named approval")
    _write(os.path.join(_dir(store), f"{rid}.json"), R)
    return R


def _write(p, obj):
    if os.path.exists(p): raise ValidationError(f"{p} exists - experiment records are immutable")
    with open(p + ".tmp", "w") as f: json.dump(obj, f, indent=1, default=_js_default)
    os.replace(p + ".tmp", p)


def _js_default(o):
    if isinstance(o, (np.integer,)): return int(o)
    if isinstance(o, (np.floating,)): return None if not np.isfinite(o) else float(o)
    if isinstance(o, np.ndarray): return o.tolist()
    if isinstance(o, (np.bool_,)): return bool(o)
    raise TypeError(type(o).__name__)


def listing(store):
    return [json.load(open(p)) for p in sorted(glob.glob(os.path.join(_dir(store), "nox37_run*.json")))]


def load(store, rid):
    p = os.path.join(_dir(store), f"{rid}.json")
    if not os.path.exists(p): raise ValidationError(f"unknown validation run {rid}")
    return json.load(open(p))


def adopt(store, rid, configuration, by, reason, confirm):
    """the ONLY way a validated extent configuration reaches NOX: a new NOX registry version (the previous one stays for rollback).
    Refused unless the configuration passed in that run (real data, enough patients)."""
    from . import component_registry as CR
    R = load(store, rid); v = (R.get("verdicts") or {}).get(configuration)
    if not v: raise ValidationError(f"{rid}: no configuration {configuration}")
    if R.get("synthetic"): raise ValidationError("refused: a synthetic run cannot establish benefit")
    if v["status"] != "pass": raise ValidationError(f"refused: {configuration} did not pass ({v['status']}: {'; '.join(v['reasons'])[:300]})")
    if configuration == "C_vs_B": raise ValidationError("choose configuration C (compared with A_nl); C_vs_B is a comparison, not a configuration")
    kind, cols, _ = R["configurations"][configuration]["kind"], R["configurations"][configuration]["columns"], None
    cfg = dict(feature_set=list(cols), **({"char_kind": "gbt"} if kind == "gbt" else {}), validation_run=rid, validated_configuration=configuration)
    return CR.approve(store, "NOX", cfg, by, reason, confirm, evidence=dict(validation_run=rid, configuration=configuration, verdict=v,
                                                                       data_hash=R["data_hash"], comparison=R["comparisons"].get(configuration)))


# ------------------------------------------------------------------ measurement validation (images, read only)
def with_cc(M, vox):
    """+ cc_mm = craniocaudal length in mm (slices x slice thickness), the protocol-independent replacement of extent_slices"""
    return {i: dict(m, cc_mm=round(float(m["extent_slices"]) * float(vox[2]), 2)) for i, m in M.items()}


def _measures(lab, dark, swi, vox):
    from uengine.imaging import refine as RF
    return with_cc(RF.refine(lab, dark, swi, vox)[1], vox)


def _shift(a, axis, d):
    out = np.zeros_like(a); src = [slice(None)] * a.ndim; dst = [slice(None)] * a.ndim
    if d > 0: src[axis], dst[axis] = slice(0, -d), slice(d, None)
    else: src[axis], dst[axis] = slice(-d, None), slice(0, d)
    out[tuple(dst)] = a[tuple(src)]; return out


def robustness(base, sids, char_of=None):
    """per extent measure: invariants, exact repeat, translation, dark map shifted 1 voxel (6 directions), every second slice;
    leak share and correlation with vessel measurements. Read only (nothing is written)."""
    import nibabel as nib
    from nibabel.filebasedimages import ImageFileError
    KEYS = [e[len("extent_"):] for e in dict.fromkeys(EXTENT_V1 + SPECS[SPEC_DEFAULT]["predictors"])]; per = {k: dict(translation=[], registration=[], resolution=[]) for k in KEYS}
    inv_fail, repeat_ok, n_cand, leak, vess = [], True, 0, [], {v: ([], []) for v in VESSEL}; done = []
    rel = lambda a, b: None if a is None or b is None else abs(float(b) - float(a)) / max(abs(float(a)), 1e-6)
    for sid in sids:
        try:
            S = nib.load(os.path.join(base, "data", f"{sid}_swi.nii")); swi = np.asarray(S.dataobj, np.float32); vox = S.header.get_zooms()[:3]
            lab = np.asarray(nib.load(os.path.join(base, "review", f"{sid}_candidates.nii.gz")).dataobj).astype(np.int32)
            dark = np.asarray(nib.load(os.path.join(base, "work", f"{sid}_dark.nii.gz")).dataobj) > 0
        except (OSError, ValueError, ImageFileError): continue   # a study without its SWI / candidate / dark images is left out
        M0 = _measures(lab, dark, swi, vox)
        if not M0: continue
        done.append(sid); n_cand += len(M0)
        repeat_ok &= _measures(lab, dark, swi, vox) == M0
        v3 = float(np.prod(vox))
        for i, m in M0.items():
            if not (m["extent_vox"] >= m["core_vox"] and abs(m["extent_mm3"] - round(m["extent_vox"] * v3, 1)) <= 0.11
                    and abs(m["growth_ratio"] - round(m["extent_vox"] / max(m["core_vox"], 1), 2)) <= 0.011 and m["extent_slices"] >= m["core_slices"]
                    and 0 <= m["cap_frac"] <= 1):
                inv_fail.append(f"{sid}#{i}")
            leak.append(bool(m.get("leak_warning")))
            ch = (char_of(sid, i) if char_of else None) or {}
            for v in VESSEL:
                if ch.get(v) is not None: vess[v][0].append(m["growth_ratio"]); vess[v][1].append(float(ch[v]))
        Mt = _measures(_shift(lab, 0, 1), _shift(dark, 0, 1), _shift(swi, 0, 1), vox)
        for i, m in M0.items():
            for k in KEYS:
                if i in Mt: per[k]["translation"].append(rel(m.get(k), Mt[i].get(k)))
        for ax in range(3):
            for d in (1, -1):
                Mr = _measures(lab, _shift(dark, ax, d), swi, vox)
                for i, m in M0.items():
                    for k in KEYS:
                        if i in Mr: per[k]["registration"].append(rel(m.get(k), Mr[i].get(k)))
        Ms = _measures(lab[:, :, ::2], dark[:, :, ::2], swi[:, :, ::2], (vox[0], vox[1], vox[2] * 2))
        for i, m in M0.items():
            for k in KEYS:
                if i in Ms: per[k]["resolution"].append(rel(m.get(k), Ms[i].get(k)))
    summ = {f"extent_{k}": {t: (None if not [x for x in v if x is not None] else round(float(np.median([x for x in v if x is not None])), 3)) for t, v in d.items()}
            for k, d in per.items()}
    return dict(studies=done, candidates=n_cand, invariants=dict(failed=inv_fail[:50], n_failed=len(inv_fail), ok=not inv_fail),
                reproducible_exactly=bool(repeat_ok), median_relative_change=summ, leak_warning_share=float(np.mean(leak)) if leak else None,
                vessel_correlation={v: spearman(np.array(a), np.array(b)) for v, (a, b) in vess.items()},
                note="translation should change nothing; registration = dark map shifted 1 voxel against the cores; resolution = every second "
                     "slice (thicker slices); leak = share of extents stopped by the 5 mm limit")
