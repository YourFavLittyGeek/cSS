"""WP4-WP6 analysis on dataset v4b (plan Addendum B).  Run: cd experiments && python3 -m model_tal.revision_3.wp5_models"""
from __future__ import annotations
import json, os
import numpy as np, pandas as pd
from scipy.stats import spearmanr
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler, SplineTransformer
from sklearn.pipeline import make_pipeline
from sklearn.model_selection import StratifiedKFold
from sklearn.metrics import roc_auc_score, log_loss
from sklearn.ensemble import HistGradientBoostingClassifier
from ..validation.stats import cal_slope_intercept
from ..revision_2.measure_r2 import icc
from .wp3_estimators import RES

SEED = 20261201
PHYS = ["log_m", "t_hat", "L_hat", "W_hat", "dcost"]
# Revision 2 admission list (34 features, revision_2/run_log.txt)
MAG = ['s_contrast', 's_min_z', 's_hetero', 'm_log_volume', 'm_length', 'm_width', 'm_log_planarity', 'a_abs_dist', 'a_csurf',
       'a_conform', 'a_signed_depth', 'p_grad', 'p_texture', 'c_bg_hetero', 'c_bg_gradient', 'r_mass_log', 'r_peak_def', 'r_len_mm',
       'r_wid_mm', 'r_iso_cross', 'r_tan_aniso', 'r_normal_compact', 'r_depth_mean', 'r_depth_sd', 'r_csf_frac', 'r_mass_persist',
       'r_ring_lowfreq', 'wr_mass_log', 'wr_len_mm', 'wr_wid_mm', 'wr_normal_compact', 'wr_depth_mean', 'wr_csf_frac', 'll_mass_log']
CHAL = ["A_aniso", "A_2mm", "A_lowsnr"]
CGRID = [0.01, 0.03, 0.1, 0.3, 1, 3, 10, 100]


def load():
    rows = [json.loads(l) for l in open(os.path.join(RES, "r3_04_v4b.jsonl"))]
    d = pd.DataFrame(rows)
    d["log_m"] = np.log(np.maximum(d.m_hat, 1e-4))
    for f in MAG:
        v = d.get(f"mag_{f}", pd.Series(np.nan, index=d.index)).astype(float)
        st = d.get(f"magst_{f}", pd.Series("missing", index=d.index))
        d[f] = v.where(st == "measured")
    return d


class Imp:
    """median impute + missing indicators (for magnitude features that the rev-0 detector may not produce)."""
    def fit(self, X):
        self.med = X.median().fillna(0); self.miss = [c for c in X if X[c].isna().any()]; return self

    def __call__(self, X):
        return np.c_[X.fillna(self.med).to_numpy(), X[self.miss].isna().to_numpy(float)]


def make(kind, feats, C):
    if kind == "l1":
        return make_pipeline(StandardScaler(), LogisticRegression(penalty="l1", solver="liblinear", C=C, max_iter=5000))
    return make_pipeline(StandardScaler(), SplineTransformer(n_knots=5, degree=3, knots="quantile", extrapolation="linear"),
                         LogisticRegression(C=C, max_iter=8000))


class M:
    def __init__(self, name, kind, feats):
        self.name, self.kind, self.feats = name, kind, feats

    def fit(self, d):
        self.imp = Imp().fit(d[self.feats]); Xd, y = self.imp(d[self.feats]), d.y.to_numpy()
        cv = StratifiedKFold(5, shuffle=True, random_state=SEED); best = None
        for C in CGRID:
            oof = np.zeros(len(y))
            for a, b in cv.split(Xd, y):
                oof[b] = make(self.kind, self.feats, C).fit(Xd[a], y[a]).predict_proba(Xd[b])[:, 1]
            ll = log_loss(y, np.clip(oof, 1e-6, 1 - 1e-6))
            if best is None or ll < best[0]: best = (ll, C)
        self.C = best[1]; self.m = make(self.kind, self.feats, self.C).fit(Xd, y); return self

    def p(self, d):
        return self.m.predict_proba(self.imp(d[self.feats]))[:, 1]

    def used(self):
        if self.kind == "l1":
            co = self.m[-1].coef_[0][:len(self.feats)]; return [f for f, c in zip(self.feats, co) if abs(c) > 1e-8]
        return list(self.feats)


def met(y, p):
    p = np.clip(p, 1e-6, 1 - 1e-6); s, c = cal_slope_intercept(y, p)
    return dict(n=int(len(y)), auc=float(roc_auc_score(y, p)), slope=float(s), citl=float(c), brier=float(np.mean((p - y) ** 2)),
                sens=float(np.mean(p[y == 1] >= .5)), spec=float(np.mean(p[y == 0] < .5)))


def sobol(model, X, n=4000, seed=SEED):
    """Pick-freeze (Saltelli first order, Jansen total) on the logit over independent dev marginals."""
    rng = np.random.default_rng(seed)
    A = np.c_[[rng.choice(X[:, j], n) for j in range(X.shape[1])]].T
    B = np.c_[[rng.choice(X[:, j], n) for j in range(X.shape[1])]].T
    f = lambda Z: model.decision_function(Z)
    fA, fB = f(A), f(B); V = np.var(np.r_[fA, fB]); S, T = [], []
    for j in range(X.shape[1]):
        ABj = A.copy(); ABj[:, j] = B[:, j]; fABj = f(ABj)
        S.append(float(np.mean(fB * (fABj - fA)) / V)); T.append(float(0.5 * np.mean((fA - fABj) ** 2) / V))
    return S, T


def conformal(p_cal, y_cal, alpha=0.1):
    q = {}
    for c in (0, 1):
        sc = np.sort(1 - np.where(c == 1, p_cal, 1 - p_cal)[y_cal == c]); n = len(sc)
        k = int(np.ceil((n + 1) * (1 - alpha))) - 1
        q[c] = sc[min(k, n - 1)] if k < n else 1.0
    return q


def run():
    d = load(); out = {}
    dev, cal, test = d[d.split == "dev"], d[d.split == "cal"], d[d.split == "test"]
    chal = {a: d[(d.split == "challenge") & (d.acq == a)] for a in CHAL}
    out["n"] = {k: int(len(v)) for k, v in dict(dev=dev, cal=cal, test=test, **chal).items()}
    out["mag_detected_frac"] = {k: float(v.mag_s_contrast.notna().mean()) if "mag_s_contrast" in v else 0.0
                                for k, v in dict(dev=dev, test=test, **chal).items()}
    models = [M("P_phys", "l1", PHYS), M("P_phys_gam", "gam", PHYS), M("M_mag", "gam", MAG), M("H_hybrid", "gam", PHYS + MAG)]
    res, table = {}, []
    for m in models:
        m.fit(dev); r = {"C": m.C, "used": m.used(), "test": met(test.y.to_numpy(), m.p(test))}
        for a, c in chal.items(): r[a] = met(c.y.to_numpy(), m.p(c))
        T = float(np.mean([r[a]["auc"] for a in CHAL])); Wm = float(min(r[a]["auc"] for a in CHAL))
        K = abs(r["test"]["slope"] - 1) < 0.15 and abs(r["test"]["citl"]) < 0.2
        r.update(T=T, W=Wm, K=bool(K)); res[m.name] = r
        table.append(dict(model=m.name, T=T, W=Wm, K=bool(K), test_auc=r["test"]["auc"], slope=r["test"]["slope"], citl=r["test"]["citl"]))
    bT, bW = max(t["T"] for t in table), max(t["W"] for t in table)
    elig = [t["model"] for t in table if t["T"] >= bT - 0.01 and t["W"] >= bW - 0.01 and t["K"]]
    out["models"] = res
    out["selection"] = dict(table=table, best_T=bT, best_W=bW, eligible=elig, winner=elig[0] if elig else None,
                            rule="pre-registered Addendum B; simplest eligible; no fallback")
    # primary success: physics model T vs magnitude, and drift ICC of used physics features (matched seeds)
    ref = test.set_index("seed"); drift = {}
    for f in PHYS:
        drift[f] = {a: icc(ref[f], chal[a].set_index("seed")[f].reindex(ref.index)) for a in CHAL}
    out["drift_icc"] = drift
    prim = {}
    for nm in ("P_phys", "P_phys_gam"):
        used = res[nm]["used"]
        a_ok = res[nm]["T"] >= res["M_mag"]["T"] - 0.01
        b_ok = all(drift[f][a] >= 0.75 for f in used for a in CHAL)
        prim[nm] = dict(T=res[nm]["T"], T_mag=res["M_mag"]["T"], a=bool(a_ok), b=bool(b_ok), used=used, passed=bool(a_ok and b_ok))
    out["primary_success"] = prim
    # magnitude-feature drift for contrast (exploratory)
    out["exploratory_mag_drift_icc_median"] = {a: float(np.nanmedian([icc(ref[f], chal[a].set_index("seed")[f].reindex(ref.index)) for f in MAG]))
                                               for a in CHAL}
    # C2 confounding check
    fr = dev[dev.cls == "free"]
    rho = float(spearmanr(fr.m_hat, fr.th_range).correlation)
    out["C2"] = dict(spearman_mhat_thrange_free=rho, criterion="|rho| < 0.3", passed=bool(abs(rho) < 0.3))
    # S1 Sobol interaction share
    Xd = dev[PHYS].to_numpy(); hgb = HistGradientBoostingClassifier(max_depth=2, max_iter=200, learning_rate=0.05, random_state=SEED).fit(Xd, dev.y)
    S, T = sobol(hgb, Xd); share = float(1 - sum(S) / sum(T))
    out["S1"] = dict(first_order=dict(zip(PHYS, S)), total=dict(zip(PHYS, T)), interaction_share=share, criterion="< 0.10", passed=bool(share < 0.10))
    # G1 Mondrian conformal gate on P_phys
    pp = models[0]; q = conformal(pp.p(cal), cal.y.to_numpy())
    g = {}
    for nm, s in dict(test=test, **chal).items():
        p = pp.p(s); yy = s.y.to_numpy()
        in1 = (1 - p) <= q[1]; in0 = p <= q[0]
        cov = {int(c): float(np.mean(np.where(c == 1, in1, in0)[yy == c])) for c in (0, 1)}
        size = in1.astype(int) + in0.astype(int)
        g[nm] = dict(coverage=cov, state1=float(np.mean(size == 1)), state2_ambiguous=float(np.mean(size == 2)), state3_empty=float(np.mean(size == 0)),
                     within=bool(all(abs(v - 0.9) <= 0.03 for v in cov.values())))
    out["G1"] = dict(q=q, per_set=g, passed=bool(all(v["within"] for v in g.values())))
    # exploratory: per-class mean predicted probability (mimic behaviour) for P_phys
    out["exploratory_mimic_mean_p"] = {nm: {c: float(pp.p(s[s.cls == c]).mean()) for c in s.cls.unique()} for nm, s in dict(test=test, **chal).items()}
    json.dump(out, open(os.path.join(RES, "r3_05_wp5_results.json"), "w"), indent=1, default=float)
    for k in ("n", "mag_detected_frac", "selection", "primary_success", "drift_icc", "exploratory_mag_drift_icc_median", "C2", "S1", "G1"):
        print(k, json.dumps(out[k], default=lambda x: round(float(x), 3)))
    return out


if __name__ == "__main__":
    run()
