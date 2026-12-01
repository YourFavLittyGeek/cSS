"""Revision-2 model laboratory: reliability-aware and acquisition-aware candidate models.

All models share the rev-1 Design (robust z, clip, missing indicators) and GAM (penalised cubic splines).
Reliability / acquisition handling is expressed as a PRE-PROCESSOR applied to the raw table before the GAM, or as a
prediction-time integration (D).  Pre-processors never see labels.
"""
from __future__ import annotations
import json, os, pickle, warnings
import numpy as np, pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier, HistGradientBoostingRegressor
from sklearn.metrics import roc_auc_score, average_precision_score, brier_score_loss
from ..revision_1.lab import Design, GAM, Linear, Boost, withheld, tune_C, nested_oof, sig, C_GRID
from ..validation import stats as st
from .features_r2 import ACQ

warnings.filterwarnings("ignore")
HERE = os.path.dirname(__file__)
RES = os.path.join(HERE, "results")
SEED = 20261215


# ---------------------------------------------------------------- pre-processors (label-free)
class Identity:
    name = "none"
    def fit(self, df, feats): self.feats = feats; return self
    def __call__(self, df, train=False): return df


class NaiveWeight(Identity):
    """B1: x' = r * x,  r = 1 / (1 + u^2 / sigma_pop^2)   (the naive 'multiply by reliability' approach)."""
    name = "B1_naive_weight"
    def fit(self, df, feats):
        self.feats = feats; self.sd = {f: float(np.nanstd(df[f])) + 1e-9 for f in feats}; return self
    def __call__(self, df, train=False):
        d = df.copy()
        for f in self.feats:
            u = d.get(f"u_{f}")
            if u is not None:
                r = 1 / (1 + (u.fillna(0) / self.sd[f]) ** 2); d[f] = d[f] * r
        return d


class RegressionCalibration(Identity):
    """B2: x' = mu + lambda (x - mu),  lambda = s2_true / (s2_true + u^2),  s2_true = Var_pop(x) - E[u^2] (>= 10% Var)."""
    name = "B2_regression_calibration"
    def fit(self, df, feats):
        self.feats = feats; self.mu, self.s2 = {}, {}
        for f in feats:
            v = np.nanvar(df[f]); eu = np.nanmean(df.get(f"u_{f}", pd.Series([0.0])) ** 2)
            self.mu[f] = float(np.nanmedian(df[f])); self.s2[f] = float(max(v - eu, 0.1 * v)) + 1e-12
        return self
    def __call__(self, df, train=False):
        d = df.copy()
        for f in self.feats:
            u = d.get(f"u_{f}")
            if u is not None:
                lam = self.s2[f] / (self.s2[f] + u.fillna(0) ** 2); d[f] = self.mu[f] + lam * (d[f] - self.mu[f])
        return d


class ReliabilityMask(Identity):
    """B3: feature -> 'unreliable' (treated as missing) when u/sigma_pop > TAU (reliability < 0.8) or when the
    candidate was not re-detected in >= 2 of 3 noise re-samples.  Training: additional random masking p=0.15 so the
    model learns neutral missing pathways (H5).  TAU = 0.5 fixed a priori."""
    name = "B3_reliability_mask"; TAU = 0.5; P_MASK = 0.15
    def fit(self, df, feats):
        self.feats = feats; self.sd = {f: float(np.nanstd(df[f])) + 1e-9 for f in feats}; return self
    def __call__(self, df, train=False):
        d = df.copy(); rng = np.random.default_rng(SEED)
        redet = d.get("u_redetect_frac", pd.Series(1.0, index=d.index)).fillna(0)
        for f in self.feats:
            st_col = f"st_{f}"
            if st_col not in d: d[st_col] = "measured"
            u = d.get(f"u_{f}", pd.Series(0.0, index=d.index))
            bad = (u / self.sd[f] > self.TAU) | (u.isna() & (redet < 0.67))
            if train:
                bad = bad | (rng.random(len(d)) < self.P_MASK)
            d.loc[bad.to_numpy() & (d[st_col] == "measured").to_numpy(), st_col] = "unreliable"
        return d


class Harmonise(Identity):
    """C1: x' = h_i(x, a_hat), h_i learned on UNLABELLED primitive phantoms as E[x_ref | x_obs, acquisition descriptors]
    (gradient-boosted regression).  Features without a fitted map pass through unchanged."""
    name = "C1_harmonise"
    MAPS = None
    def fit(self, df, feats):
        self.feats = feats
        if Harmonise.MAPS is None:
            Harmonise.MAPS = pickle.load(open(os.path.join(RES, "harmonisation_maps.pkl"), "rb"))
        return self
    def __call__(self, df, train=False):
        d = df.copy(); A = d[ACQ].astype(float).fillna(d[ACQ].median())
        for f in self.feats:
            h = Harmonise.MAPS.get(f)
            if h is None: continue
            x = d[f].astype(float); ok = x.notna().to_numpy()
            if ok.any():
                X = np.c_[x[ok], A[ok]]
                d.loc[ok, f] = h.predict(X)
        return d


def fit_harmonisation(prims):
    """Per feature: HGB regression x_ref ~ (x_obs, acquisition descriptors) on paired primitive acquisitions."""
    ref = prims[prims.tag == "ref"].set_index("item"); obs = prims[prims.tag != "ref"]
    maps, report = {}, {}
    for f in [c for c in prims.columns if c in FEATURE_UNIVERSE]:
        o = obs[["item", f] + ACQ].dropna(subset=[f]).copy(); o["y"] = ref[f].reindex(o.item).to_numpy()
        o = o.dropna(subset=["y"])
        if len(o) < 150:
            continue
        items = o.item.unique(); rng = np.random.default_rng(0); te = set(rng.choice(items, len(items) // 4, replace=False))
        tr_m = ~o.item.isin(te)
        X = np.c_[o[f], o[ACQ].fillna(o[ACQ].median())]
        h = HistGradientBoostingRegressor(max_depth=3, max_iter=200, learning_rate=0.05, random_state=0).fit(X[tr_m], o.y[tr_m])
        pred = h.predict(X[~tr_m]); yy = o.y[~tr_m].to_numpy(); raw = o[f][~tr_m].to_numpy()
        r2 = lambda p: float(1 - np.mean((yy - p) ** 2) / (np.var(yy) + 1e-12))
        report[f] = dict(n=int(len(o)), r2_raw_identity=r2(raw), r2_harmonised=r2(pred))
        maps[f] = HistGradientBoostingRegressor(max_depth=3, max_iter=200, learning_rate=0.05, random_state=0).fit(X, o.y)
    pickle.dump(maps, open(os.path.join(RES, "harmonisation_maps.pkl"), "wb"))
    json.dump(report, open(os.path.join(RES, "harmonisation_report.json"), "w"), indent=1)
    return report


FEATURE_UNIVERSE = set()


# ---------------------------------------------------------------- models
class PipeModel:
    """pre-processor + base model (GAM by default)."""
    def __init__(self, feats, pre=Identity, base="gam", C=1.0, name=None, acq_vc=False, mc=False):
        self.feats, self.pre_cls, self.base, self.C, self.acq_vc, self.mc = list(feats), pre, base, C, acq_vc, mc
        self.name = name or f"{pre.name}+{base}"; self.kw = {}

    def _base(self):
        f = self.feats + (ACQ if self.acq_vc else [])
        if self.base == "gam": return GAM(f, self.C)
        if self.base == "linear": return Linear(f, self.C)
        if self.base == "boost2":
            m = Boost(f, self.C, depth=2); return m
        if self.base == "boost3": return Boost(f, self.C, depth=3)
        raise ValueError(self.base)

    def _vc(self, d):
        """C2: varying coefficients -> add z_i * a_k columns (computed with training medians/IQRs)."""
        if not self.acq_vc: return d
        d = d.copy()
        for f in self.vc_feats:
            for a in ACQ:
                d[f"vc_{f}_{a}"] = ((d[f] - self.med[f]) / self.iqr[f]).clip(-5, 5).fillna(0) * \
                                   ((d[a] - self.med[a]) / self.iqr[a]).clip(-5, 5).fillna(0)
        return d

    def fit(self, df, y):
        self.pre = self.pre_cls().fit(df, self.feats)
        d = self.pre(df, train=True)
        if self.acq_vc:
            self.vc_feats = self.feats[:8]
            self.med = d[self.feats + ACQ].median(); q = d[self.feats + ACQ].quantile([.25, .75])
            self.iqr = (q.loc[.75] - q.loc[.25]).replace(0, 1.0)
            d = self._vc(d)
            self.m = self._base(); self.m.feats = self.m.feats + [f"vc_{f}_{a}" for f in self.vc_feats for a in ACQ]
        else:
            self.m = self._base()
        self.m.fit(d, y); return self

    def eta(self, df):
        d = self._vc(self.pre(df))
        if not self.mc:
            return self.m.eta(d)
        # D: integrate the GAM over the measurement distribution x~ ~ N(x, u^2) (32 draws)
        rng = np.random.default_rng(SEED); P = np.zeros(len(d)); base = self.m.eta(d)
        for _ in range(32):
            dd = d.copy()
            for f in self.feats:
                u = dd.get(f"u_{f}")
                if u is not None:
                    dd[f] = dd[f] + rng.normal(0, 1, len(dd)) * u.fillna(0).to_numpy()
            P += sig(self.m.eta(dd))
        P = np.clip(P / 32, 1e-6, 1 - 1e-6); e = np.log(P / (1 - P)); e[np.isnan(base)] = np.nan
        return e


def zoo(V, R0, R0v):
    """V = rev-2 validated feature set; R0 / R0v = rev-0 sets (for A0 baselines)."""
    return {
        "A0_rev0_TAL_additive": lambda C: PipeModel(R0, base="linear", C=C),
        "A0_rev1_GAM_R0v": lambda C: PipeModel(R0v, base="gam", C=C),
        "A0_rev1_boost_R0v": lambda C: PipeModel(R0v, base="boost3", C=C),
        "A_gam_validated": lambda C: PipeModel(V, base="gam", C=C),
        "B1_naive_weight": lambda C: PipeModel(V, pre=NaiveWeight, C=C),
        "B2_regression_calibration": lambda C: PipeModel(V, pre=RegressionCalibration, C=C),
        "B3_reliability_mask": lambda C: PipeModel(V, pre=ReliabilityMask, C=C),
        "C1_harmonise": lambda C: PipeModel(V, pre=Harmonise, C=C),
        "C2_varying_coef": lambda C: PipeModel(V, acq_vc=True, C=C),
        "D_mc_integration": lambda C: PipeModel(V, C=C, mc=True),
        "E_constrained_boost": lambda C: PipeModel(V, base="boost2", C=C),
    }


COMPLEXITY = ["A_gam_validated", "B1_naive_weight", "B2_regression_calibration", "B3_reliability_mask", "C1_harmonise",
              "C2_varying_coef", "D_mc_integration", "E_constrained_boost", "F_hybrid"]
GRIDS = {"E_constrained_boost": [0.03, 0.3], "A0_rev1_boost_R0v": [0.3, 3.0]}
DEFAULT_GRID = [0.1, 0.3, 1.0, 3.0, 10.0]


def metrics(y, e, pid, thr):
    p = sig(e); pred = e >= thr
    tp, fp = int((pred & (y == 1)).sum()), int((pred & (y == 0)).sum())
    fn, tn = int((~pred & (y == 1)).sum()), int((~pred & (y == 0)).sum())
    out = dict(n=int(len(y)), prevalence=float(y.mean()), auc=float(roc_auc_score(y, e)), pr_auc=float(average_precision_score(y, e)),
               brier=float(brier_score_loss(y, p)), sens=tp / max(tp + fn, 1), spec=tn / max(tn + fp, 1),
               ppv=tp / max(tp + fp, 1), npv=tn / max(tn + fn, 1), fp_per_exam=fp / max(len(np.unique(pid)), 1))
    out["cal_slope"], out["citl"] = st.cal_slope_intercept(y, np.clip(p, 1e-6, 1 - 1e-6))
    out["auc_ci"] = st.cluster_boot(y, e, pid, roc_auc_score, B=300, seed=SEED)
    return out


def audit_calibration(y, e, pid, n_audit=200, reps=20, seed=SEED):
    """Simulated site audit: draw patients until >= n_audit candidates, fit a + c*eta on them, evaluate on the rest."""
    from sklearn.linear_model import LogisticRegression
    rng = np.random.default_rng(seed); u = np.unique(pid); res = []
    for _ in range(reps):
        order = rng.permutation(u); take, n = [], 0
        for g in order:
            take.append(g); n += (pid == g).sum()
            if n >= n_audit: break
        a = np.isin(pid, take); b = ~a
        if y[a].min() == y[a].max() or y[b].min() == y[b].max() or b.sum() < 30:
            continue
        lr = LogisticRegression(C=1e4).fit(e[a][:, None], y[a])
        p = lr.predict_proba(e[b][:, None])[:, 1]
        s, c = st.cal_slope_intercept(y[b], np.clip(p, 1e-6, 1 - 1e-6)); res.append((s, c))
    if not res:
        return dict(n=0)
    r = np.array(res)
    return dict(n=len(res), median_abs_citl=float(np.median(np.abs(r[:, 1]))), median_slope=float(np.median(r[:, 0])))
