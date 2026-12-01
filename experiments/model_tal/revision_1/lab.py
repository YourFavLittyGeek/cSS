"""Revision-1 mathematical discovery laboratory: model families, experiment records, evaluation protocol.

Every experiment is stored as results/experiments/<ID>.json with: id, hypothesis, mathematical specification,
features, dataset versions (sha256), partition, configuration, seed, environment, metrics, limitations, conclusion.
"""
from __future__ import annotations
import hashlib, json, os, platform, time, warnings
import numpy as np, pandas as pd
import sklearn, scipy
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import SplineTransformer
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.model_selection import GroupKFold
from sklearn.metrics import roc_auc_score, average_precision_score, brier_score_loss, log_loss
from ..validation import stats as st

warnings.filterwarnings("ignore")
HERE = os.path.dirname(__file__)
DATA = os.path.join(HERE, "results", "data")
EXP = os.path.join(HERE, "results", "experiments")
SEED = 20261201
CRITICAL_PREFIX = ("a_", "r_depth", "r_csf", "r_thick", "r_normal", "r_align", "r_An")   # need the surface


def load(name):
    d = pd.read_csv(os.path.join(DATA, f"{name}.csv"), low_memory=False)
    d = d[d.detected & ~d.seg_fail].reset_index(drop=True)
    return d


def dataset_hash(name):
    return json.load(open(os.path.join(DATA, f"{name}.provenance.json")))["sha256"]


def env():
    return dict(python=platform.python_version(), numpy=np.__version__, scipy=scipy.__version__,
                sklearn=sklearn.__version__, pandas=pd.__version__, platform=platform.platform())


def record(eid, **kw):
    os.makedirs(EXP, exist_ok=True)
    rec = dict(id=eid, time=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), environment=env(), seed=SEED, **kw)
    json.dump(rec, open(os.path.join(EXP, f"{eid}.json"), "w"), indent=1, default=float)
    return rec


# ---------------------------------------------------------------- design matrix with explicit missingness
class Design:
    """Robust standardisation (train median / IQR), clip +-5, missing -> 0 + indicator.  Statuses
    'unreliable', 'failed_qc', 'missing', 'r1_none' are all treated as not measured."""
    def __init__(self, feats):
        self.feats = list(feats)

    def raw(self, df):
        X = df.reindex(columns=self.feats).astype(float).copy()
        for f in self.feats:
            stc = f"st_{f}"
            if stc in df:
                X.loc[~df[stc].isin(["measured"]).to_numpy(), f] = np.nan
        return X

    def fit(self, df):
        X = self.raw(df)
        self.med, iqr = X.median(), X.quantile(.75) - X.quantile(.25)
        self.iqr = iqr.where(iqr > 1e-9, X.std().fillna(1) + 1e-9)
        self.miss = [f for f in self.feats if X[f].isna().any()]
        return self

    def __call__(self, df):
        X = self.raw(df)
        Z = ((X - self.med) / self.iqr).clip(-5, 5)
        M = Z[self.miss].isna().astype(float).add_prefix("miss_")
        return Z.fillna(0.0), M


def withheld(df, feats):
    """Critical QC: surface-dependent features with failed_qc -> withhold."""
    w = np.zeros(len(df), bool)
    for f in feats:
        if f.startswith(CRITICAL_PREFIX) and f"st_{f}" in df:
            w |= (df[f"st_{f}"] == "failed_qc").to_numpy()
    return w


# ---------------------------------------------------------------- model families
class Model:
    kind = "base"

    def __init__(self, feats, C=1.0, name=None, **kw):
        self.feats, self.C, self.kw, self.name = list(feats), C, kw, name or self.kind

    def fit(self, df, y):
        self.D = Design(self.feats).fit(df)
        self._fit(*self.D(df), y, df)
        return self

    def eta(self, df):
        e = np.asarray(self._eta(*self.D(df), df), float).copy()
        e[withheld(df, self.feats)] = np.nan
        return e


class Linear(Model):
    """eta = b0 + sum_i b_i z_i + sum_i m_i 1[x_i missing]"""
    kind = "linear"

    def _X(self, Z, M):
        return np.c_[Z.to_numpy(), M.to_numpy()]

    def _fit(self, Z, M, y, df):
        self.lr = LogisticRegression(C=self.C, max_iter=5000).fit(self._X(Z, M), y)

    def _eta(self, Z, M, df):
        return self.lr.decision_function(self._X(Z, M))


class GAM(Linear):
    """eta = b0 + sum_i s_i(z_i) + missing indicators;  s_i = cubic B-spline (5 interior knots, quantile placed),
    coefficients L2-penalised (ridge-penalised regression spline: a penalised GAM)."""
    kind = "gam"

    def _X(self, Z, M):
        if not hasattr(self, "spl"):
            self.spl = SplineTransformer(n_knots=5, degree=3, knots="quantile", extrapolation="linear").fit(Z.to_numpy())
        return np.c_[self.spl.transform(Z.to_numpy()), M.to_numpy()]

    def _fit(self, Z, M, y, df):
        if hasattr(self, "spl"): del self.spl
        self.lr = LogisticRegression(C=self.C, max_iter=8000).fit(self._X(Z, M), y)


class GAMPairs(GAM):
    """GAM + selected pairwise products z_i z_j (pairs chosen by stability selection INSIDE the training data)."""
    kind = "gam_pairs"

    def _X(self, Z, M):
        base = super()._X(Z, M)
        P = np.c_[[Z[a].to_numpy() * Z[b].to_numpy() for a, b in self.kw.get("pairs", [])]].T if self.kw.get("pairs") else np.zeros((len(Z), 0))
        return np.c_[base, P]


class Boost(Model):
    """Gradient-boosted trees.  depth=1 -> purely ADDITIVE nonlinear model (sum of step functions);
    depth>=2 -> interactions allowed.  The depth contrast isolates the value of interactions."""
    kind = "boost"

    def _fit(self, Z, M, y, df):
        self.m = HistGradientBoostingClassifier(max_depth=self.kw.get("depth", 3), learning_rate=0.05, max_iter=300,
                                                l2_regularization=1.0 / self.C, random_state=SEED).fit(np.c_[Z, M], y)

    def _eta(self, Z, M, df):
        p = np.clip(self.m.predict_proba(np.c_[Z, M])[:, 1], 1e-6, 1 - 1e-6); return np.log(p / (1 - p))


class Forest(Boost):
    kind = "forest"

    def _fit(self, Z, M, y, df):
        self.m = RandomForestClassifier(n_estimators=300, min_samples_leaf=max(2, int(5 / self.C)), n_jobs=1,
                                        random_state=SEED).fit(np.c_[Z, M], y)


class MimicSoftmax(GAM):
    """Mixture-of-negatives formulation (own proposal).  Negatives are not one population: they are K physically
    distinct mimic classes.  Fit a multinomial GAM over all classes k = 0..K:
         P(class=k | x) = exp(eta_k) / sum_j exp(eta_j),   eta_k = a_k + sum_i s_ik(z_i)
    and report  P(cSS | x) = P(class = cSS | x);  eta = logit of that.  Uses the mimic labels the binary model
    throws away; hypothesis: better calibrated and more transportable when the mimic mix changes."""
    kind = "mimic_softmax"

    def fit(self, df, y):
        self.D = Design(self.feats).fit(df)
        Z, M = self.D(df)
        if hasattr(self, "spl"): del self.spl
        X = self._X(Z, M)
        cls = df["cls"].to_numpy()
        self.lr = LogisticRegression(C=self.C, max_iter=8000).fit(X, cls)
        self.pos = list(self.lr.classes_).index("css")
        return self

    def _eta(self, Z, M, df):
        p = np.clip(self.lr.predict_proba(self._X(Z, M))[:, self.pos], 1e-6, 1 - 1e-6); return np.log(p / (1 - p))


# ---------------------------------------------------------------- protocol
C_GRID = [0.03, 0.1, 0.3, 1.0, 3.0, 10.0]


def tune_C(make, df, y, pid, grid=C_GRID, k=3):
    best, bc = np.inf, grid[0]
    for C in grid:
        ll = []
        for tr, va in GroupKFold(k).split(df, y, pid):
            m = make(C).fit(df.iloc[tr], y[tr]); e = m.eta(df.iloc[va]); p = 1 / (1 + np.exp(-e))
            ll.append(log_loss(y[va], np.clip(p, 1e-6, 1 - 1e-6), labels=[0, 1]))
        if np.mean(ll) < best:
            best, bc = np.mean(ll), C
    return bc


def nested_oof(make, df, y, pid, k=5, grid=C_GRID):
    eta = np.full(len(y), np.nan); Cs = []
    for tr, te in GroupKFold(k).split(df, y, pid):
        C = tune_C(make, df.iloc[tr], y[tr], pid[tr], grid) if len(grid) > 1 else grid[0]
        eta[te] = make(C).fit(df.iloc[tr], y[tr]).eta(df.iloc[te]); Cs.append(C)
    return eta, Cs


def sig(e):
    return 1 / (1 + np.exp(-np.clip(e, -35, 35)))


def evaluate(y, e, pid, thr_eta=None, B=500):
    """Candidate-level metrics; ambiguous (y=-1) and withheld rows must be removed by the caller."""
    p = sig(e)
    r = dict(n=int(len(y)), prevalence=float(y.mean()), auc=float(roc_auc_score(y, e)),
             pr_auc=float(average_precision_score(y, e)), brier=float(brier_score_loss(y, p)))
    r["cal_slope"], r["citl"] = st.cal_slope_intercept(y, p)
    r["ece"] = st.ece(y, p)
    r["auc_ci"] = st.cluster_boot(y, e, pid, roc_auc_score, B=B, seed=SEED)
    if thr_eta is not None:
        pred = e >= thr_eta
        r["sens"] = float(pred[y == 1].mean()); r["spec"] = float(1 - pred[y == 0].mean())
        r["fp_per_exam"] = float((pred & (y == 0)).sum() / len(np.unique(pid)))
    return r


def exam_level(df, e):
    """Examination-level (separate problem): truth = exam has >= 1 cSS candidate.  Aggregators compared:
    max p, noisy-OR 1 - prod(1-p) (assumes independence), and a cross-fitted logistic on (max, sum p, n)."""
    d = pd.DataFrame(dict(pid=df.pid, y=(df.y == 1).astype(int), p=sig(e)))
    g = d.groupby("pid").agg(y=("y", "max"), pmax=("p", "max"), psum=("p", "sum"), n=("p", "size"),
                             nor=("p", lambda p: 1 - np.prod(1 - p)))
    out = dict(n_exams=int(len(g)), prevalence=float(g.y.mean()))
    if g.y.nunique() == 2:
        for k in ("pmax", "nor", "psum"):
            out[f"auc_{k}"] = float(roc_auc_score(g.y, g[k]))
        for k in ("pmax", "nor"):
            out[f"brier_{k}"] = float(brier_score_loss(g.y, g[k]))
            out[f"cal_slope_{k}"], out[f"citl_{k}"] = st.cal_slope_intercept(g.y.to_numpy(), np.clip(g[k].to_numpy(), 1e-6, 1 - 1e-6))
    return out
