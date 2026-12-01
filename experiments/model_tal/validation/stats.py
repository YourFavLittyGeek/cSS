"""Metrics, patient-cluster bootstrap, calibration statistics, nested patient-grouped CV."""
from __future__ import annotations
import numpy as np
from sklearn.metrics import roc_auc_score, average_precision_score, brier_score_loss, log_loss
from sklearn.model_selection import GroupKFold
from sklearn.linear_model import LogisticRegression

C_GRID = [0.01, 0.03, 0.1, 0.3, 1.0, 3.0, 10.0, 30.0, 100.0]


def ece(y, p, bins=10):
    """Expected calibration error, equal-frequency bins (biased upward at small n; reported with caveats)."""
    y, p = np.asarray(y), np.asarray(p)
    q = np.quantile(p, np.linspace(0, 1, bins + 1)); q[0], q[-1] = -1, 2
    idx = np.clip(np.digitize(p, q[1:-1]), 0, bins - 1)
    return float(sum(abs(y[idx == b].mean() - p[idx == b].mean()) * (idx == b).mean()
                     for b in range(bins) if (idx == b).any()))


def cal_slope_intercept(y, p):
    lp = np.log(np.clip(p, 1e-6, 1 - 1e-6) / (1 - np.clip(p, 1e-6, 1 - 1e-6)))
    m = LogisticRegression(C=1e6, max_iter=1000).fit(lp[:, None], y)
    slope = float(m.coef_[0, 0])
    # calibration-in-the-large: intercept with slope fixed at 1 (offset model) via 1-D Newton
    a = 0.0
    for _ in range(50):
        pp = 1 / (1 + np.exp(-(lp + a))); g = np.sum(y - pp); h = np.sum(pp * (1 - pp)) + 1e-9; a += g / h
    return slope, float(a)


def reliability(y, p, bins=10):
    edges = np.linspace(0, 1, bins + 1)
    idx = np.clip(np.digitize(p, edges[1:-1]), 0, bins - 1)
    return [dict(bin=b, n=int((idx == b).sum()), mean_p=float(p[idx == b].mean()), obs=float(y[idx == b].mean()))
            for b in range(bins) if (idx == b).any()]


def op_point(y, s, thr):
    pred = s >= thr
    tp, fp = np.sum(pred & (y == 1)), np.sum(pred & (y == 0))
    fn, tn = np.sum(~pred & (y == 1)), np.sum(~pred & (y == 0))
    return dict(sens=tp / max(tp + fn, 1), spec=tn / max(tn + fp, 1), ppv=tp / max(tp + fp, 1),
                npv=tn / max(tn + fn, 1))


def metrics(y, s, pid=None, thr=None, prob=True):
    y, s = np.asarray(y), np.asarray(s)
    out = dict(n=len(y), prevalence=float(y.mean()), auc=float(roc_auc_score(y, s)),
               pr_auc=float(average_precision_score(y, s)))
    if prob:
        out.update(brier=float(brier_score_loss(y, s)), logloss=float(log_loss(y, np.clip(s, 1e-6, 1 - 1e-6))),
                   ece=ece(y, s))
        out["cal_slope"], out["cal_intercept"] = cal_slope_intercept(y, s)
    if thr is not None:
        out.update(op_point(y, s, thr))
        if pid is not None:
            fp = (s >= thr) & (y == 0)
            out["fp_per_exam"] = float(fp.sum() / len(np.unique(pid)))
    return out


def cluster_boot(y, s, pid, fn, B=1000, seed=0):
    """Patient-cluster bootstrap 95% CI of fn(y, s)."""
    rng = np.random.default_rng(seed)
    pid = np.asarray(pid); u = np.unique(pid)
    groups = {g: np.flatnonzero(pid == g) for g in u}
    vals = []
    for _ in range(B):
        idx = np.concatenate([groups[g] for g in rng.choice(u, len(u))])
        yy = y[idx]
        if yy.min() == yy.max():
            continue
        vals.append(fn(yy, s[idx]))
    return float(np.percentile(vals, 2.5)), float(np.percentile(vals, 97.5))


def paired_boot_diff(y, s1, s2, pid, fn, B=1000, seed=0):
    rng = np.random.default_rng(seed)
    pid = np.asarray(pid); u = np.unique(pid)
    groups = {g: np.flatnonzero(pid == g) for g in u}
    d = []
    for _ in range(B):
        idx = np.concatenate([groups[g] for g in rng.choice(u, len(u))])
        if y[idx].min() == y[idx].max():
            continue
        d.append(fn(y[idx], s1[idx]) - fn(y[idx], s2[idx]))
    d = np.array(d)
    return dict(diff=float(fn(y, s1) - fn(y, s2)), lo=float(np.percentile(d, 2.5)),
                hi=float(np.percentile(d, 97.5)), p_le0=float(np.mean(d <= 0)))


def choose_C(make, df, y, pid, k=3):
    """Inner patient-grouped CV over C (log loss).  Returns best C."""
    best, bestC = np.inf, None
    for C in C_GRID:
        ll = []
        for tr, va in GroupKFold(k).split(df, y, pid):
            m = make(C).fit(df.iloc[tr], y[tr])
            p = m.proba_uncalibrated(df.iloc[va]); ok = ~np.isnan(p)
            ll.append(log_loss(y[va][ok], np.clip(p[ok], 1e-6, 1 - 1e-6), labels=[0, 1]))
        if np.mean(ll) < best:
            best, bestC = np.mean(ll), C
    return bestC


def nested_oof(make, df, y, pid, k=5, tune=True):
    """Outer patient-grouped CV; C tuned in inner CV on the outer-training part only.  Returns OOF eta and Cs."""
    eta = np.full(len(y), np.nan); Cs = []; folds = np.zeros(len(y), int)
    for f, (tr, te) in enumerate(GroupKFold(k).split(df, y, pid)):
        C = choose_C(make, df.iloc[tr], y[tr], pid[tr]) if tune else 1.0
        m = make(C).fit(df.iloc[tr], y[tr])
        eta[te] = m.eta(df.iloc[te]); Cs.append(C); folds[te] = f
    return eta, Cs, folds
