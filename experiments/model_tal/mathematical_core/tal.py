"""Model TAL mathematical core.

    eta(x) = b0 + sum_i b_i f_i(x_i) + sum_{(i,j) in I} g_ij f_i(x_i) f_j(x_j)
    P(Y=1|x) = 1 / (1 + exp(-eta))            (then optionally recalibrated: Platt / isotonic)

f_i: robust standardisation (training median / IQR) followed by winsorisation at +-5 -> bounded, unit-free.
Missing / unreliable values: training-median imputation in the f-space (= 0) PLUS an explicit missing indicator, so the
model can learn that "missing" is informative; never a silent zero in the raw space.  failed_qc in a CRITICAL group
-> the candidate is WITHHELD (no eta, no probability).  All fitted state comes from training data only.
"""
from __future__ import annotations
import hashlib, json
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.decomposition import PCA
from sklearn.isotonic import IsotonicRegression
from ..feature_engineering.features import GROUPS, CRITICAL, RADII

CLIP = 5.0
PROF = [f"prof_{i}" for i in range(len(RADII))]
EMB = ["p_emb_0", "p_emb_1", "p_emb_2"]
# Pre-specified, anatomically motivated interactions (the five pairs named in the TAL brief)
PRESPEC = [("s_contrast", "m_log_planarity"),     # signal x morphology
           ("m_log_planarity", "a_conform"),      # morphology x anatomy (a sheet lying in the surface)
           ("s_contrast", "c_bg_hetero"),         # signal x context
           ("p_hess_sheet", "m_log_elong"),       # appearance x morphology
           ("a_csurf", "p_texture")]              # anatomy x appearance


def sigmoid(z):
    z = np.asarray(z, float)
    out = np.empty_like(z)
    pos = z >= 0
    out[pos] = 1.0 / (1.0 + np.exp(-z[pos]))
    ez = np.exp(z[~pos]); out[~pos] = ez / (1.0 + ez)
    return out


def withheld_mask(df, groups):
    """True where a critical evidence group used by the model failed QC."""
    w = np.zeros(len(df), bool)
    for g in groups:
        if g in CRITICAL:
            for f in GROUPS[g]:
                st = df.get(f"st_{f}")
                if st is not None:
                    w |= (st == "failed_qc").to_numpy()
    return w


class TALModel:
    def __init__(self, groups=tuple(GROUPS), interactions=(), C=1.0, penalty="l2", name="tal", seed=0):
        self.groups, self.interactions, self.C, self.penalty, self.name, self.seed = \
            list(groups), list(interactions), C, penalty, name, seed
        self.features = [f for g in self.groups for f in GROUPS[g]]
        self.calibrator, self.calibration_kind = None, "none"

    # ---- f_i
    def _raw(self, df):
        X = df.reindex(columns=self.features).astype(float).copy()
        if any(f in self.features for f in EMB):
            P = df[PROF].astype(float).fillna(1.0).to_numpy()
            E = self.pca_.transform(P) if hasattr(self, "pca_") else np.full((len(df), 3), np.nan)
            for k, f in enumerate(EMB):
                X[f] = E[:, k]
        return X

    def _design(self, df, fit=False):
        X = self._raw(df)
        if fit:
            self.med_ = X.median()
            iqr = X.quantile(.75) - X.quantile(.25)
            self.iqr_ = iqr.where(iqr > 1e-9, X.std().fillna(1.0) + 1e-9)
            self.miss_ = [f for f in self.features if X[f].isna().any()]
        Z = ((X - self.med_) / self.iqr_).clip(-CLIP, CLIP)
        M = Z[self.miss_].isna().astype(float).add_prefix("miss_")
        Z = Z.fillna(0.0)
        cols = [Z]
        if self.interactions:
            cols.append(pd.DataFrame({f"{a}*{b}": Z[a] * Z[b] for a, b in self.interactions}, index=Z.index))
        cols.append(M)
        D = pd.concat(cols, axis=1)
        if fit:
            self.columns_ = list(D.columns)
        return D.reindex(columns=self.columns_, fill_value=0.0)

    def fit(self, df, y):
        if any(f in self.features for f in EMB):   # learned-representation surrogate: train-only PCA
            self.pca_ = PCA(3, random_state=self.seed).fit(df[PROF].astype(float).fillna(1.0).to_numpy())
        D = self._design(df, fit=True)
        kw = dict(C=self.C, max_iter=5000)
        if self.penalty == "l1":
            kw.update(penalty="l1", solver="liblinear")
        self.lr_ = LogisticRegression(**kw).fit(D.to_numpy(), y)
        return self

    def eta(self, df):
        """Raw unified evidence; NaN for withheld candidates."""
        e = self.lr_.decision_function(self._design(df).to_numpy())
        e = e.astype(float); e[withheld_mask(df, self.groups)] = np.nan
        return e

    def contributions(self, df):
        D = self._design(df)
        return D * self.lr_.coef_[0], float(self.lr_.intercept_[0])

    def proba_uncalibrated(self, df):
        return sigmoid(self.eta(df))

    # ---- calibration (fit on training / out-of-fold data only)
    def calibrate(self, eta_oof, y, kind):
        ok = ~np.isnan(eta_oof)
        e, yy = eta_oof[ok], np.asarray(y)[ok]
        if kind == "platt":
            self.calibrator = LogisticRegression(C=1e6, max_iter=1000).fit(e[:, None], yy)
        elif kind == "isotonic":
            self.calibrator = IsotonicRegression(out_of_bounds="clip", y_min=0, y_max=1).fit(e, yy)
        elif kind == "none":
            self.calibrator = None
        else:
            raise ValueError(kind)
        self.calibration_kind = kind
        return self

    def proba(self, df):
        e = self.eta(df)
        out = np.full(len(e), np.nan)
        ok = ~np.isnan(e)
        if self.calibration_kind == "platt":
            out[ok] = self.calibrator.predict_proba(e[ok][:, None])[:, 1]
        elif self.calibration_kind == "isotonic":
            out[ok] = self.calibrator.predict(e[ok])
        else:
            out[ok] = sigmoid(e[ok])
        return out

    def fingerprint(self):
        state = dict(name=self.name, cols=self.columns_, coef=np.round(self.lr_.coef_, 10).tolist(),
                     b0=round(float(self.lr_.intercept_[0]), 10), C=self.C, cal=self.calibration_kind)
        return hashlib.sha256(json.dumps(state, sort_keys=True).encode()).hexdigest()[:16]
