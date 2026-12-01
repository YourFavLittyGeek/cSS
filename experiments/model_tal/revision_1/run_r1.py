"""Revision-1 experiment series TAL-R3..R10.   python -m model_tal.revision_1.run_r1 [step ...]
Steps: measure  models  interactions  reverse  calibration  adaptive
"""
from __future__ import annotations
import json, os, sys, time, pickle, hashlib
import numpy as np, pandas as pd
from sklearn.metrics import roc_auc_score, brier_score_loss
from sklearn.model_selection import GroupKFold
from sklearn.linear_model import LogisticRegression
from . import lab
from .lab import (load, record, dataset_hash, Linear, GAM, GAMPairs, Boost, Forest, MimicSoftmax, nested_oof, tune_C,
                  evaluate, exam_level, sig, SEED, Design)
from .features_r1 import R1_ALL, R1_ACQ
from ..feature_engineering.features import ALL as R0_ALL
from ..validation import stats as st

RES = os.path.join(os.path.dirname(__file__), "results")
V1_SHIFTS = ["v1_thick", "v1_lowsnr", "v1_blurred", "v1_artifact", "v1_lowprev", "v1_highsnr"]
V2_SETS = ["v2_test", "v2_thick", "v2_lowsnr"]
COMPLEXITY = ["linear", "gam", "mimic_softmax", "boost_d1", "gam_pairs", "boost_d3", "forest"]
R0_SET = [f for f in R0_ALL if not f.startswith("p_emb")]   # learned-surrogate dropped (needs PCA; see report)


def jdump(name, obj):
    json.dump(obj, open(os.path.join(RES, f"{name}.json"), "w"), indent=1, default=float)


def verdicts():
    return json.load(open(os.path.join(RES, "r3_measurement.json")))["verdict"]


def feature_sets():
    v = verdicts()
    ok = lambda f: v.get(f, "EXCLUDE") != "EXCLUDE"
    return {"R0": R0_SET, "R1": R1_ALL, "R0v": [f for f in R0_SET if ok(f)], "R1v": [f for f in R1_ALL if ok(f)],
            "COMBv": [f for f in R0_SET + R1_ALL if ok(f)]}


def makers(feats):
    return {
        "linear": (lambda C: Linear(feats, C), lab.C_GRID),
        "gam": (lambda C: GAM(feats, C), lab.C_GRID),
        "mimic_softmax": (lambda C: MimicSoftmax(feats, C), [0.1, 1.0, 3.0]),
        "boost_d1": (lambda C: Boost(feats, C, depth=1), [0.3, 3.0]),
        "boost_d3": (lambda C: Boost(feats, C, depth=3), [0.3, 3.0]),
        "forest": (lambda C: Forest(feats, C), [1.0]),
    }


def clean(d):
    return d[d.y >= 0].reset_index(drop=True)          # ambiguous (y=-1) never used for metrics


# ---------------------------------------------------------------- R3
def step_measure():
    from .measure_r1 import run
    out = run()
    record("R3-measurement", hypothesis="Conservation-law (deficit-moment) features are reproducible across voxel size, blur "
           "and SNR where threshold-based rev-0 features are not.",
           specification="ICC(1,1) between paired acquisitions of identical geometry; pre-registered KEEP/RESTRICT/EXCLUDE rule.",
           features=list(out["verdict"]), dataset="phantoms rendered on the fly (generator v1, seeds 900000+)",
           partition="n/a (measurement)", configuration=dict(conditions=list(__import__("model_tal.revision_1.measure_r1", fromlist=["CONDS"]).CONDS)),
           metrics=dict(verdict=out["verdict"]), limitations="Generator-v1 geometry only; ICC with n=36 per class.",
           conclusion="see MEASUREMENT_VALIDATION_REPORT.md")


# ---------------------------------------------------------------- R4/R6/R8: model comparison grid
def fit_eval(name, make, grid, dev, tests, feats_name, oof_only=False):
    y, pid = dev.y.to_numpy(), dev.pid.to_numpy()
    oof, Cs = nested_oof(make, dev, y, pid, grid=grid)
    ok = ~np.isnan(oof)
    thr = float(np.quantile(oof[ok & (y == 1)], 0.10))
    res = dict(dev_oof=evaluate(y[ok], oof[ok], pid[ok], thr), C_folds=Cs)
    C = tune_C(make, dev, y, pid, grid) if len(grid) > 1 else grid[0]
    m = make(C).fit(dev, y); res["C_final"] = C
    preds = {}
    for t in tests:
        d = TEST[t]; e = m.eta(d); k = ~np.isnan(e)
        res[t] = evaluate(d.y.to_numpy()[k], e[k], d.pid.to_numpy()[k], thr)
        res[t]["withheld"] = int((~k).sum())
        res[t]["exam"] = exam_level(d[k], e[k])
        res[t]["per_class_fpr"] = {c: float(np.mean(e[k][(d.cls[k] == c).to_numpy()] >= thr))
                                   for c in d.cls.unique() if c != "css"}
        preds[t] = e
    return res, m, oof, preds


TEST = {}


def step_models():
    global TEST
    dev = load("v1_dev")
    TEST = {t: clean(load(t)) for t in ["v1_test"] + V1_SHIFTS + V2_SETS}
    FS = feature_sets()
    out, allpreds, oofs = {}, {}, {}
    for fs in ["R0", "R1", "R0v", "R1v", "COMBv"]:
        for mname, (make, grid) in makers(FS[fs]).items():
            if fs in ("R0", "R1") and mname not in ("linear", "gam", "boost_d3"):
                continue                     # unvalidated sets: reference only
            key = f"{fs}:{mname}"; t0 = time.time()
            res, m, oof, preds = fit_eval(key, make, grid, dev, list(TEST), fs)
            res["seconds"] = round(time.time() - t0, 1); res["features"] = FS[fs]
            out[key] = res; allpreds[key] = preds; oofs[key] = oof
            record(f"R4-{fs}-{mname}", hypothesis=f"{mname} on feature set {fs} generalises across acquisition shift and to the independent generator v2.",
                   specification=(lab.__dict__[{"linear": "Linear", "gam": "GAM", "mimic_softmax": "MimicSoftmax", "boost_d1": "Boost", "boost_d3": "Boost", "forest": "Forest"}[mname]].__doc__ or "").strip(),
                   features=FS[fs], datasets={k: dataset_hash(k) for k in ["v1_dev"] + list(TEST)},
                   partition="train v1_dev (GroupKFold 5 outer x 3 inner by patient); tests untouched",
                   configuration=dict(C_grid=grid, C_final=res["C_final"]), metrics=res,
                   limitations="synthetic; candidate population defined by the rev-0 detector stand-in",
                   conclusion="see MODEL_COMPARISON_REPORT.md")
            print(key, res["seconds"], "s", "dev", round(res["dev_oof"]["auc"], 4), "v1t", round(res["v1_test"]["auc"], 4),
                  "v2t", round(res["v2_test"]["auc"], 4), "lowsnr", round(res["v1_lowsnr"]["auc"], 4), flush=True)
    jdump("r4_models", out)
    pickle.dump(dict(preds=allpreds, oof=oofs), open(os.path.join(RES, "r4_preds.pkl"), "wb"))
    # paired comparisons against the original TAL additive baseline (R0:linear) and between key models
    base = "R0:linear"; pairs = {}
    for key in out:
        if key == base: continue
        pairs[key] = {}
        for t in ["v1_test", "v2_test", "v1_lowsnr", "v1_thick", "v2_thick", "v1_highsnr"]:
            d = TEST[t]; a, b = allpreds[key][t], allpreds[base][t]; k = ~np.isnan(a) & ~np.isnan(b)
            pairs[key][t] = st.paired_boot_diff(d.y.to_numpy()[k], a[k], b[k], d.pid.to_numpy()[k], roc_auc_score, B=400, seed=SEED)
    jdump("r4_paired_vs_rev0_additive", pairs)
    select(out)


def select(out):
    """Pre-registered selection rule (REVISION_1_RESEARCH_PLAN.md §6)."""
    rows = []
    for key, r in out.items():
        fs, mname = key.split(":")
        rows.append(dict(model=key, feature_set=fs, family=mname, validated=fs.endswith("v"),
                         complexity=COMPLEXITY.index(mname) if mname in COMPLEXITY else 9,
                         dev_auc=r["dev_oof"]["auc"], v1_test_auc=r["v1_test"]["auc"],
                         transport_auc=np.mean([r[t]["auc"] for t in V2_SETS]),
                         shift_auc=np.mean([r[t]["auc"] for t in V1_SHIFTS]),
                         slope=r["v1_test"]["cal_slope"], citl=r["v1_test"]["citl"], brier=r["v1_test"]["brier"],
                         fp_exam=r["v1_test"]["fp_per_exam"], v2_fp_exam=r["v2_test"]["fp_per_exam"],
                         v2_slope=r["v2_test"]["cal_slope"], v2_citl=r["v2_test"]["citl"], secs=r["seconds"]))
    T = pd.DataFrame(rows).sort_values(["validated", "transport_auc"], ascending=False)
    T.to_csv(os.path.join(RES, "r4_selection_table.csv"), index=False)
    V = T[T.validated]
    bt, bs = V.transport_auc.max(), V.shift_auc.max()
    elig = V[(V.transport_auc >= bt - 0.01) & (V.shift_auc >= bs - 0.01) & ((V.slope - 1).abs() < 0.15) & (V.citl.abs() < 0.2)]
    winner = elig.sort_values(["complexity", "transport_auc"], ascending=[True, False]).iloc[0].to_dict() if len(elig) else None
    # DECLARED FALLBACK (added after the pre-registered rule produced no winner): among validated models meeting the
    # calibration criteria, the highest transport AUC (ties -> simpler).  Used only to choose the model studied in
    # R5/R7/R8/R9; it is NOT reported as a pre-registered winner.
    calok = V[((V.slope - 1).abs() < 0.15) & (V.citl.abs() < 0.2)]
    fallback = calok.sort_values(["transport_auc", "complexity"], ascending=[False, True]).iloc[0].to_dict() if len(calok) else None
    if fallback is not None:
        fallback["C_final"] = out[fallback["model"]]["C_final"]
    jdump("r4_selection", dict(best_transport=bt, best_shift=bs, eligible=elig.model.tolist(), winner=winner,
                               fallback_studied=fallback, rule="pre-registered; fallback declared post hoc"))
    print("WINNER", winner, "FALLBACK", fallback and fallback["model"])


# ---------------------------------------------------------------- R5 interactions
def _stable_pairs(df, y, feats, n_boot=12, C=0.3, thr=0.8, seed=SEED):
    """Stability selection: L1 logistic on [splines + all pairwise products]; keep pairs selected in >= thr of
    patient-bootstrap refits.  Runs on TRAINING data only."""
    D = Design(feats).fit(df); Z, M = D(df)
    pairs = [(a, b) for i, a in enumerate(feats) for b in feats[i + 1:]]
    rng = np.random.default_rng(seed); pid = df.pid.to_numpy(); u = np.unique(pid); cnt = {}
    from sklearn.preprocessing import SplineTransformer
    S = SplineTransformer(n_knots=5, degree=3, knots="quantile", extrapolation="linear").fit_transform(Z.to_numpy())
    Pm = np.column_stack([Z[a].to_numpy() * Z[b].to_numpy() for a, b in pairs])
    X = np.c_[S, M.to_numpy(), Pm]; ns = X.shape[1] - Pm.shape[1]
    for _ in range(n_boot):
        idx = np.concatenate([np.flatnonzero(pid == g) for g in rng.choice(u, len(u))])
        lr = LogisticRegression(penalty="l1", C=C, solver="liblinear", max_iter=3000).fit(X[idx], y[idx])
        for j in np.flatnonzero(np.abs(lr.coef_[0][ns:]) > 1e-6):
            cnt[pairs[j]] = cnt.get(pairs[j], 0) + 1
    return [p for p, c in cnt.items() if c / n_boot >= thr], {f"{a}*{b}": c / n_boot for (a, b), c in sorted(cnt.items(), key=lambda t: -t[1])[:20]}


def chosen():
    sel = json.load(open(os.path.join(RES, "r4_selection.json")))
    return sel["winner"] or sel["fallback_studied"]


def step_interactions():
    global TEST
    dev = load("v1_dev"); y, pid = dev.y.to_numpy(), dev.pid.to_numpy()
    TEST = {t: clean(load(t)) for t in ["v1_test", "v2_test", "v1_lowsnr", "v1_thick", "v2_thick"]}
    fs = chosen()["feature_set"]
    feats = feature_sets()[fs]
    # pair selection inside each outer fold (no leakage), then OOF evaluation
    oof_g = np.full(len(y), np.nan); oof_p = np.full(len(y), np.nan); fold_pairs = []
    for tr, te in GroupKFold(5).split(dev, y, pid):
        pairs, _ = _stable_pairs(dev.iloc[tr], y[tr], feats)
        fold_pairs.append([f"{a}*{b}" for a, b in pairs])
        C = 1.0
        oof_g[te] = GAM(feats, C).fit(dev.iloc[tr], y[tr]).eta(dev.iloc[te])
        oof_p[te] = GAMPairs(feats, C, pairs=pairs).fit(dev.iloc[tr], y[tr]).eta(dev.iloc[te])
    pairs_full, freq = _stable_pairs(dev, y, feats)
    g = GAM(feats, 1.0).fit(dev, y); p = GAMPairs(feats, 1.0, pairs=pairs_full).fit(dev, y)
    ok = ~np.isnan(oof_g)
    res = dict(feature_set=fs, n_candidate_pairs=len(feats) * (len(feats) - 1) // 2, pairs_selected_full=[f"{a}*{b}" for a, b in pairs_full],
               pair_freq_top=freq, pairs_by_fold=fold_pairs,
               fold_pair_jaccard=float(np.mean([len(set(a) & set(b)) / max(len(set(a) | set(b)), 1) for i, a in enumerate(fold_pairs) for b in fold_pairs[i + 1:]])),
               dev_oof=st.paired_boot_diff(y[ok], oof_p[ok], oof_g[ok], pid[ok], roc_auc_score, B=400, seed=SEED))
    for t, d in TEST.items():
        a, b = p.eta(d), g.eta(d); k = ~np.isnan(a)
        res[t] = st.paired_boot_diff(d.y.to_numpy()[k], a[k], b[k], d.pid.to_numpy()[k], roc_auc_score, B=400, seed=SEED)
        res[t]["brier_pairs"] = float(brier_score_loss(d.y.to_numpy()[k], sig(a[k])))
        res[t]["brier_gam"] = float(brier_score_loss(d.y.to_numpy()[k], sig(b[k])))
    # depth contrast (boosting): d3 - d1 from the model grid
    M = json.load(open(os.path.join(RES, "r4_models.json")))
    res["boost_depth3_minus_depth1_auc"] = {t: M[f"{fs}:boost_d3"][t]["auc"] - M[f"{fs}:boost_d1"][t]["auc"]
                                            for t in ["v1_test", "v2_test", "v1_lowsnr", "v1_thick", "v2_thick"] if f"{fs}:boost_d3" in M}
    # rev-0 pre-specified pairs re-tested on the new features? not applicable (different features) -> recorded
    jdump("r5_interactions", res)
    record("R5-interactions", hypothesis="Pairwise interactions add reproducible value beyond a smooth additive (GAM) model.",
           specification="GAM + products z_i z_j; pairs by stability selection (L1, 12 patient bootstraps, freq>=0.8) inside training folds; "
           "also boosting depth-3 vs depth-1 (additive) contrast.", features=feats,
           datasets={k: dataset_hash(k) for k in ["v1_dev"] + list(TEST)}, partition="GroupKFold(5) by patient on v1_dev",
           configuration=dict(C=1.0), metrics=res, limitations="products of standardised features only; synthetic",
           conclusion="see MODEL_COMPARISON_REPORT.md")
    print(json.dumps({k: v for k, v in res.items() if k in ("pairs_selected_full", "fold_pair_jaccard", "dev_oof", "v2_test")}, default=float))


# ---------------------------------------------------------------- R8 reverse transport
def step_reverse():
    w = chosen(); FS = feature_sets()
    out = {}
    dev2 = clean(load("v2_dev")); y, pid = dev2.y.to_numpy(), dev2.pid.to_numpy()
    tests = {t: clean(load(t)) for t in ["v2_test", "v1_test", "v1_lowsnr", "v1_thick"]}
    for key in ["R0:linear", "R0v:linear", w["model"], f"{w['feature_set']}:boost_d3", "COMBv:gam"]:
        fs, mname = key.split(":"); make, grid = makers(FS[fs])[mname]
        C = tune_C(make, dev2, y, pid, grid) if len(grid) > 1 else grid[0]
        m = make(C).fit(dev2, y)
        out[key] = {}
        for t, d in tests.items():
            e = m.eta(d); k = ~np.isnan(e)
            out[key][t] = dict(auc=float(roc_auc_score(d.y[k], e[k])), brier=float(brier_score_loss(d.y[k], sig(e[k]))),
                               slope_citl=st.cal_slope_intercept(d.y.to_numpy()[k], sig(e[k])))
        print(key, {t: round(v["auc"], 4) for t, v in out[key].items()}, flush=True)
    jdump("r8_reverse_transport", out)
    record("R8-reverse", hypothesis="Conclusions hold when the roles of the generators are swapped (train v2, test v1).",
           specification="models trained on v2_dev, evaluated on v2_test (in-generator) and v1 sets (cross-generator)",
           features={k: FS[k.split(':')[0]] for k in out}, datasets={k: dataset_hash(k) for k in ["v2_dev"] + list(tests)},
           partition="inner GroupKFold(3) by patient for C", configuration={}, metrics=out,
           limitations="v2 has different mimic classes; v1 negatives partly unseen by v2-trained models", conclusion="see MIMIC_AND_ROBUSTNESS_REPORT.md")


# ---------------------------------------------------------------- R7 calibration, uncertainty, gate
def step_calibration():
    w = chosen()
    fs, mname = w["model"].split(":"); FS = feature_sets(); feats = FS[fs]; make, grid = makers(feats)[mname]
    dev = load("v1_dev"); y, pid = dev.y.to_numpy(), dev.pid.to_numpy()
    C = w.get("C_final") or tune_C(make, dev, y, pid, grid)
    model = make(C).fit(dev, y)
    pk = pickle.load(open(os.path.join(RES, "r4_preds.pkl"), "rb")); oof = pk["oof"][w["model"]]
    ok = ~np.isnan(oof)
    platt = LogisticRegression(C=1e6).fit(oof[ok][:, None], y[ok])
    from sklearn.isotonic import IsotonicRegression
    iso = IsotonicRegression(out_of_bounds="clip").fit(oof[ok], y[ok])
    # bootstrap ensemble for probability uncertainty (patient bootstrap of the training set)
    rng = np.random.default_rng(SEED); u = np.unique(pid); ens = []
    for b in range(15):
        idx = np.concatenate([np.flatnonzero(pid == g) for g in rng.choice(u, len(u))])
        ens.append(make(C).fit(dev.iloc[idx], y[idx]))
    # OOD detector: Mahalanobis distance of the (standardised, imputed) feature vector + acquisition descriptors
    D = Design(feats + R1_ACQ).fit(dev); Zd, _ = D(dev)
    mu = Zd.mean().to_numpy(); cov = np.cov(Zd.to_numpy().T) + 1e-3 * np.eye(Zd.shape[1]); icov = np.linalg.inv(cov)
    md = lambda Z: np.sqrt(np.einsum("ij,jk,ik->i", Z - mu, icov, Z - mu))
    # threshold: 99th percentile of OUT-OF-FOLD-free training distances (1 % false-alarm rate by construction)
    md_thr = float(np.quantile(md(Zd.to_numpy()), 0.99))
    max_slice_validated = float(dev.sp_z.max())
    verdict = verdicts()
    restricted = [f for f in feats if verdict.get(f, "").startswith("RESTRICT")]
    out = {}
    for t in ["v1_test"] + V1_SHIFTS + V2_SETS:
        d = clean(load(t)); yt = d.y.to_numpy(); e = model.eta(d)
        E = np.array([m.eta(d) for m in ens]); e_sd = np.nanstd(E, axis=0)
        Zt, _ = D(d); dist = md(Zt.to_numpy())
        # ---- gate (see CALIBRATION_AND_UNCERTAINTY_REPORT.md)
        qc_fail = np.isnan(e)
        unsupported = (d.sp_z.to_numpy() > max_slice_validated) & (len(restricted) > 0)     # restricted features used out of domain
        no_support = (d.get("r1_found", pd.Series(True, index=d.index)).fillna(False) == False).to_numpy() & any(f.startswith("r_") for f in feats)
        ood = dist > md_thr
        state = np.where(qc_fail | unsupported, 3, np.where(ood | no_support | (e_sd > 1.0), 2, 1))
        k = ~qc_fail
        r = dict(n=int(len(d)), state_frac={s: float(np.mean(state == s)) for s in (1, 2, 3)},
                 ood_frac=float(np.mean(ood)), mean_logit_sd=float(np.nanmean(e_sd)))
        for cal_name, f in [("none", lambda z: sig(z)), ("platt", lambda z: platt.predict_proba(z[:, None])[:, 1]),
                            ("isotonic", lambda z: iso.predict(z))]:
            p = f(e[k]); s, c = st.cal_slope_intercept(yt[k], np.clip(p, 1e-6, 1 - 1e-6))
            r[cal_name] = dict(brier=float(brier_score_loss(yt[k], p)), slope=s, citl=c, ece=st.ece(yt[k], p),
                               auc=float(roc_auc_score(yt[k], e[k])))
        p = sig(e)
        for sname, msk in [("state1", state == 1), ("state2", state == 2)]:
            if msk.sum() > 30 and len(np.unique(yt[msk])) == 2:
                s, c = st.cal_slope_intercept(yt[msk], np.clip(p[msk], 1e-6, 1 - 1e-6))
                r[f"cal_{sname}"] = dict(n=int(msk.sum()), slope=s, citl=c, brier=float(brier_score_loss(yt[msk], p[msk])),
                                         ece=st.ece(yt[msk], p[msk]))
        # prevalence adjustment (Bayes prior shift), only when the deployment prevalence is KNOWN
        pi_tr, pi_t = y.mean(), yt.mean()
        e_adj = e[k] + np.log(pi_t / (1 - pi_t)) - np.log(pi_tr / (1 - pi_tr))
        s, c = st.cal_slope_intercept(yt[k], sig(e_adj))
        r["prior_adjusted"] = dict(brier=float(brier_score_loss(yt[k], sig(e_adj))), slope=s, citl=c)
        # does ensemble uncertainty flag errors?  AUC of |error| vs sd
        err = np.abs(yt[k] - p[k])
        r["sd_vs_error_spearman"] = float(pd.Series(e_sd[k]).corr(pd.Series(err), method="spearman"))
        out[t] = r
        print(t, r["state_frac"], "platt", {a: round(b, 3) for a, b in r["platt"].items()}, flush=True)
    out["gate_config"] = dict(model=w["model"], md_threshold_p99=md_thr, max_slice_validated=max_slice_validated,
                              restricted_features=restricted, ensemble_sd_cut=1.0)
    jdump("r7_calibration", out)
    record("R7-calibration-gate", hypothesis="A three-state gate keeps the displayed probability calibrated wherever it claims to be one.",
           specification="Platt / isotonic on dev OOF; 15-model patient-bootstrap ensemble for logit SD; Mahalanobis OOD (p99 of training); "
           "acquisition-domain rule; Bayes prior adjustment when prevalence is known.", features=feats + R1_ACQ,
           datasets={t: dataset_hash(t) for t in ["v1_dev", "v1_test"] + V1_SHIFTS + V2_SETS}, partition="calibration on v1_dev OOF only",
           configuration=out["gate_config"], metrics=out, limitations="gate thresholds evaluated on synthetic shifts only",
           conclusion="see CALIBRATION_AND_UNCERTAINTY_REPORT.md")


# ---------------------------------------------------------------- R9 adaptive
class Wrap:
    """Registry interface for lab models (module level so it can be pickled)."""
    ref = None; fp = None

    def __init__(self, m, name):
        self.m, self.name = m, name; self.feats, self.C, self.kw = m.feats, m.C, m.kw
        self._fp = Wrap.fp(m)

    def eta(self, d):
        return self.m.eta(d)

    def fingerprint(self):
        return self._fp


def step_adaptive():
    from ..models.registry import Registry, pred_hash
    import shutil
    root = os.path.join(RES, "registry"); os.makedirs(root, exist_ok=True)
    reg = Registry(root)                                   # append-only: never cleared in revision 1
    FS = feature_sets(); w = chosen()
    dev = load("v1_dev"); b2 = load("v1_batch2"); ev = clean(load("v1_approval")); tr2 = clean(load("v2_dev"))
    y = dev.y.to_numpy()
    test_ids = set(load("v1_test").cid) | set(load("v2_test").cid)

    def fp(m):
        return hashlib.sha256(json.dumps(dict(name=m.name, feats=m.feats, C=m.C, kw=str(m.kw),
                                              h=pred_hash(m.eta(ev)))).encode()).hexdigest()[:16]

    def evaluate_on(m, ref):
        out = {}
        for nm, d in [("approval_v1", ev), ("transport_v2dev", tr2)]:
            e, r = m.eta(d), ref.eta(d); k = ~np.isnan(e) & ~np.isnan(r); yy = d.y.to_numpy()[k]
            thr = np.quantile(e[k][yy == 1], 0.10); thr_r = np.quantile(r[k][yy == 1], 0.10)
            out[nm] = dict(auc_diff=st.paired_boot_diff(yy, e[k], r[k], d.pid.to_numpy()[k], roc_auc_score, B=400, seed=SEED),
                           brier=float(brier_score_loss(yy, sig(e[k]))), brier_ref=float(brier_score_loss(yy, sig(r[k]))),
                           mimic_fpr={c: float(np.mean(e[k][(d.cls[k] == c).to_numpy()] >= thr)) for c in d.cls.unique() if c != "css"},
                           mimic_fpr_ref={c: float(np.mean(r[k][(d.cls[k] == c).to_numpy()] >= thr_r)) for c in d.cls.unique() if c != "css"})
        return out

    def gates(ev_, provenance, train_ids, approver, features_validated):
        a, t = ev_["approval_v1"], ev_["transport_v2dev"]
        g = dict(G1_label_provenance=set(provenance) == {"expert_verified"},
                 G2_test_lock=len(set(train_ids) & test_ids) == 0,
                 G3_discrimination=a["auc_diff"]["lo"] > -0.005 and a["auc_diff"]["diff"] > 0,
                 G4_calibration=a["brier"] <= a["brier_ref"] + 0.002,
                 G5_mimic_safety=max(a["mimic_fpr"][c] - a["mimic_fpr_ref"][c] for c in a["mimic_fpr"]) <= 0.03,
                 G7_transport_noninferior=t["auc_diff"]["lo"] > -0.01,                 # new: independent-generator check
                 G8_measurement_validated=features_validated,                           # new: only validated features
                 G6_human_approval=bool(approver))
        g["promote"] = all(g.values()); return g

    Wrap.ref = ev; Wrap.fp = staticmethod(fp)
    log = dict(steps=[])
    champ = Wrap(Linear(FS["R0"], 1.0).fit(dev, y), "rev0_additive_champion")
    e0 = reg.register(champ, "v1_dev(rev0 seeds)", ["expert_verified"], note="rev-0 TAL additive baseline re-fitted")
    reg.set_champion(e0["id"], approver="human:research_lead(simulated)")
    fs, mname = w["model"].split(":"); make, grid = makers(FS[fs])[mname]
    v2 = pd.concat([dev, b2], ignore_index=True); y2 = v2.y.to_numpy()
    C = tune_C(make, v2, y2, v2.pid.to_numpy(), grid) if len(grid) > 1 else grid[0]
    chal = Wrap(make(C).fit(v2, y2), f"r1_{mname}_{fs}")
    ec = reg.register(chal, "v1_dev+v1_batch2", ["expert_verified"], note="revision-1 winner as challenger")
    evc = evaluate_on(chal, champ)
    g_no = gates(evc, ["expert_verified"], v2.cid, None, True)
    g_yes = gates(evc, ["expert_verified"], v2.cid, "human:research_lead(simulated)", True)
    # unvalidated challenger: best R1 (unvalidated) boosting model -> must be blocked by G8
    mk, gr = makers(FS["R1"])["boost_d3"]
    unv = Wrap(mk(3.0).fit(v2, y2), "r1_unvalidated_boost")
    reg.register(unv, "v1_dev+v1_batch2", ["expert_verified"], note="uses EXCLUDED features (negative control)")
    g_unv = gates(evaluate_on(unv, champ), ["expert_verified"], v2.cid, "human:research_lead(simulated)", False)
    h0 = pred_hash(champ.eta(ev)); promoted = False
    if g_yes["promote"]:
        reg.set_champion(ec["id"], approver="human:research_lead(simulated)"); promoted = True
    h1 = pred_hash(reg.load(reg.log["champion"]).eta(ev))
    back = reg.rollback() if promoted else None
    h2 = pred_hash(reg.load(reg.log["champion"]).eta(ev))
    if promoted:  # restore the approved challenger as champion after the rollback drill
        reg.set_champion(ec["id"], approver="human:research_lead(simulated)")
    log = dict(challenger_eval=evc, gates_without_approval=g_no, gates_with_approval=g_yes, gates_unvalidated=g_unv,
               promoted=promoted, rollback_drill=dict(to=back, bit_identical=h0 == h2, hash_before=h0, hash_promoted=h1, hash_after=h2),
               history_entries=len(reg.log["entries"]), registry=reg.log)
    jdump("r9_adaptive", log)
    record("R9-adaptive", hypothesis="The gated champion-challenger process promotes a better validated model, blocks unvalidated "
           "and unapproved ones, and rolls back bit-exactly.", specification="gates G1-G8 (G7 transport, G8 measurement are new)",
           features=FS[fs], datasets={k: dataset_hash(k) for k in ["v1_dev", "v1_batch2", "v1_approval", "v2_dev"]},
           partition="approval sets disjoint from tests", configuration=dict(challenger=w["model"]), metrics=log,
           limitations="simulated approver; approval sets reused", conclusion="see ADAPTIVE_LEARNING_REPORT.md")
    print(json.dumps(dict(no=g_no, yes=g_yes, unv=g_unv, rollback=h0 == h2)))


STEPS = dict(measure=step_measure, models=step_models, interactions=step_interactions, reverse=step_reverse,
             calibration=step_calibration, adaptive=step_adaptive)

if __name__ == "__main__":
    for s in (sys.argv[1:] or list(STEPS)):
        t = time.time(); STEPS[s](); print(f"[{s}] {time.time() - t:.0f}s", flush=True)
