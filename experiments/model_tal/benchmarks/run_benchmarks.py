"""Run Model TAL experiments TAL-02..TAL-09 on the Stage A synthetic data.  Writes results/*.json|csv and figures.

python -m model_tal.benchmarks.run_benchmarks [step ...]   (steps: features benchmark test calibration mimics
                                                             robustness repeat adaptive score)
"""
from __future__ import annotations
import itertools, json, os, sys, time, warnings
warnings.filterwarnings("ignore")
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import roc_auc_score, brier_score_loss
from ..mathematical_core.tal import TALModel, PRESPEC, sigmoid, withheld_mask
from ..feature_engineering.features import GROUPS, ALL, extract, estimated_surface
from ..validation import stats as st

HERE = os.path.dirname(__file__)
DATA = os.path.join(HERE, "..", "results", "data")
RES = os.path.join(HERE, "..", "results")
FIG = os.path.join(RES, "figures")
SEED = 20261130
B = 1000
MIMICS = ["vessel_surface", "vessel_deep", "microbleed", "artifact", "partial_volume", "noise"]


def load(name, scored_only=True):
    d = pd.read_csv(os.path.join(DATA, f"{name}.csv"), low_memory=False)
    d = d[d.detected].reset_index(drop=True)
    return d


def dump(name, obj):
    with open(os.path.join(RES, f"{name}.json"), "w") as f:
        json.dump(obj, f, indent=1, default=float)


# ------------------------------------------------------------------ comparator models
class HGB(TALModel):
    """Nonlinear baseline on the same f_i design (no explicit interactions); eta = logit(p)."""
    def fit(self, df, y):
        super().fit(df, y)
        D = self._design(df)
        self.hgb_ = HistGradientBoostingClassifier(max_depth=3, learning_rate=0.05, max_iter=300,
                                                   l2_regularization=1.0 / self.C, random_state=self.seed)
        self.hgb_.fit(D.to_numpy(), y)
        return self

    def eta(self, df):
        p = np.clip(self.hgb_.predict_proba(self._design(df).to_numpy())[:, 1], 1e-6, 1 - 1e-6)
        e = np.log(p / (1 - p)); e[withheld_mask(df, self.groups)] = np.nan
        return e


class HandRule(TALModel):
    """Fixed hand-designed weights (score_v4-style definition rule): equal weights on 3 definition features.
    Only the scaling is learned from training data; the weights are not."""
    W = {"p_hess_sheet": 1.0, "a_conform": 1.0, "s_contrast": 1.0, "a_align": 1.0}

    def __init__(self, **kw):
        super().__init__(groups=("signal", "anatomy", "appearance"), name="hand_rule")

    def fit(self, df, y):
        self.pca_ = None
        X = df[list(self.W)].astype(float)
        self.med_, self.iqr_ = X.median(), (X.quantile(.75) - X.quantile(.25))
        return self

    def eta(self, df):
        Z = ((df[list(self.W)].astype(float) - self.med_) / self.iqr_).clip(-5, 5).fillna(0)
        e = (Z * pd.Series(self.W)).sum(1).to_numpy().astype(float).copy()
        e[withheld_mask(df, self.groups)] = np.nan
        return e


def cross_group_pairs():
    out = []
    gs = list(GROUPS)
    for a, b in itertools.combinations(gs, 2):
        out += [(f, g) for f in GROUPS[a] for g in GROUPS[b]]
    return out


def model_zoo():
    z = {f"{g}_only": (lambda C, g=g: TALModel(groups=(g,), C=C, name=f"{g}_only")) for g in GROUPS}
    z["additive_unpenalised"] = lambda C: TALModel(C=1e4, name="additive_unpenalised")
    z["additive_l2"] = lambda C: TALModel(C=C, name="additive_l2")
    z["tal_prespec_l2"] = lambda C: TALModel(interactions=PRESPEC, C=C, name="tal_prespec_l2")
    z["tal_allpairs_l1"] = lambda C: TALModel(interactions=cross_group_pairs(), C=C, penalty="l1",
                                              name="tal_allpairs_l1")
    z["hgb_nonlinear"] = lambda C: HGB(C=C, name="hgb_nonlinear")
    z["hand_rule_fixed"] = lambda C: HandRule()
    return z


NOTUNE = {"additive_unpenalised", "hand_rule_fixed"}


# ------------------------------------------------------------------ TAL-02/03 feature analysis
def step_features():
    d = load("dev")
    ok = d[~d.seg_fail]
    out = dict(univariate_auc={}, status_counts={}, spearman_high_pairs=[], vif={})
    for f in ALL:
        if f.startswith("p_emb"):
            continue
        x = ok[[f, "y"]].dropna()
        out["univariate_auc"][f] = float(roc_auc_score(x.y, x[f]))
        out["status_counts"][f] = d[f"st_{f}"].value_counts().to_dict()
    feats = [f for f in ALL if not f.startswith("p_emb")]
    C = ok[feats].corr(method="spearman")
    C.to_csv(os.path.join(RES, "feature_spearman.csv"))
    for a, b in itertools.combinations(feats, 2):
        if abs(C.loc[a, b]) >= 0.7:
            out["spearman_high_pairs"].append((a, b, round(float(C.loc[a, b]), 3)))
    X = ok[feats].fillna(ok[feats].median())
    X = (X - X.mean()) / X.std()
    for f in feats:
        others = [g for g in feats if g != f]
        beta, *_ = np.linalg.lstsq(np.c_[np.ones(len(X)), X[others]], X[f], rcond=None)
        r2 = 1 - np.var(X[f] - np.c_[np.ones(len(X)), X[others]] @ beta) / np.var(X[f])
        out["vif"][f] = float(1 / max(1 - r2, 1e-9))
    # stability of univariate direction across scanners
    out["auc_by_spacing"] = {f: {str(k): float(roc_auc_score(g.y, g[f])) for k, g in ok.dropna(subset=[f]).groupby("sp_z")
                                 if g.y.nunique() == 2} for f in feats}
    dump("tal03_features", out)
    print("features done")


# ------------------------------------------------------------------ TAL-03/04 nested CV benchmark
def step_benchmark():
    d = load("dev"); d = d[~d.seg_fail].reset_index(drop=True)
    y, pid = d.y.to_numpy(), d.pid.to_numpy()
    oof, Cs = {}, {}
    for name, make in model_zoo().items():
        t = time.time()
        oof[name], Cs[name], folds = st.nested_oof(make, d, y, pid, k=5, tune=name not in NOTUNE)
        print(name, round(time.time() - t, 1), "s", Cs[name])
    # ablations: leave one group out of the unified prespecified model (interactions touching the group dropped)
    for g in GROUPS:
        keep = [x for x in GROUPS if x != g]
        inter = [p for p in PRESPEC if all(any(f in GROUPS[k] for k in keep) for f in p)]
        name = f"ablate_minus_{g}"
        oof[name], Cs[name], _ = st.nested_oof(lambda C, keep=keep, inter=inter: TALModel(groups=keep, interactions=inter, C=C, name=name), d, y, pid)
        print(name, Cs[name])
    pd.DataFrame(oof).assign(y=y, pid=pid, cls=d.cls, fold=folds).to_csv(os.path.join(RES, "dev_oof_eta.csv"), index=False)
    res = {}
    for name, e in oof.items():
        prob = name != "hand_rule_fixed"
        s = sigmoid(e) if prob else e
        m = st.metrics(y, s, prob=prob)
        m["auc_ci"] = st.cluster_boot(y, s, pid, roc_auc_score, B=B, seed=SEED)
        m["pr_auc_ci"] = st.cluster_boot(y, s, pid, st.average_precision_score, B=B, seed=SEED)
        if prob:
            m["brier_ci"] = st.cluster_boot(y, s, pid, brier_score_loss, B=B, seed=SEED)
        m["C_per_fold"] = Cs[name]
        res[name] = m
    comps = [("tal_prespec_l2", "additive_l2"), ("tal_allpairs_l1", "additive_l2"), ("additive_l2", "morphology_only"),
             ("additive_l2", "anatomy_only"), ("additive_l2", "appearance_only"), ("hgb_nonlinear", "tal_prespec_l2"),
             ("tal_prespec_l2", "hand_rule_fixed"), ("additive_l2", "additive_unpenalised")]
    comps += [("tal_prespec_l2", f"ablate_minus_{g}") for g in GROUPS]
    diffs = {}
    for a, b in comps:
        diffs[f"{a} - {b}"] = dict(
            auc=st.paired_boot_diff(y, oof[a], oof[b], pid, roc_auc_score, B=B, seed=SEED),
            brier=None if "hand" in a + b else st.paired_boot_diff(y, sigmoid(oof[a]), sigmoid(oof[b]), pid, brier_score_loss, B=B, seed=SEED))
    # interaction stability: refit L1-all-pairs on 20 patient bootstrap resamples, selection frequency
    rng = np.random.default_rng(SEED); u = np.unique(pid)
    Cl1 = float(np.median(Cs["tal_allpairs_l1"]))
    sel = {}
    pres_coef = []
    for b in range(20):
        idx = np.concatenate([np.flatnonzero(pid == g) for g in rng.choice(u, len(u))])
        m = TALModel(interactions=cross_group_pairs(), C=Cl1, penalty="l1", name="x").fit(d.iloc[idx], y[idx])
        for c, w in zip(m.columns_, m.lr_.coef_[0]):
            if "*" in c and abs(w) > 1e-8:
                sel[c] = sel.get(c, 0) + 1
        mp = TALModel(interactions=PRESPEC, C=float(np.median(Cs["tal_prespec_l2"])), name="p").fit(d.iloc[idx], y[idx])
        pres_coef.append({c: float(w) for c, w in zip(mp.columns_, mp.lr_.coef_[0]) if "*" in c})
    pc = pd.DataFrame(pres_coef)
    inter = dict(l1_selection_freq_top=sorted(((k, v / 20) for k, v in sel.items()), key=lambda t: -t[1])[:25],
                 n_pairs_considered=len(cross_group_pairs()),
                 n_selected_ge80pct=sum(v >= 16 for v in sel.values()),
                 prespec_coef_mean=pc.mean().to_dict(), prespec_coef_sd=pc.std().to_dict(),
                 prespec_sign_consistency=((pc > 0).mean()).to_dict())
    dump("tal04_benchmark", dict(models=res, paired=diffs, interactions=inter))
    print("benchmark done")


# ------------------------------------------------------------------ final models, test set (opened once)
def fit_final(d, y, pid, names):
    zoo, out = model_zoo(), {}
    for n in names:
        C = 1.0 if n in NOTUNE else st.choose_C(zoo[n], d, y, pid)
        out[n] = zoo[n](C).fit(d, y)
    return out


def step_test():
    dev = load("dev"); dev = dev[~dev.seg_fail].reset_index(drop=True)
    test_all = load("test")
    test = test_all[~test_all.seg_fail].reset_index(drop=True)
    y, pid = dev.y.to_numpy(), dev.pid.to_numpy()
    oof = pd.read_csv(os.path.join(RES, "dev_oof_eta.csv"))
    names = list(model_zoo())
    final = fit_final(dev, y, pid, names)
    yt, pt = test.y.to_numpy(), test.pid.to_numpy()
    res, preds = {}, {}
    for n, m in final.items():
        thr_eta = np.quantile(oof[n][oof.y == 1].dropna(), 0.10)     # dev-OOF threshold for 90% sensitivity
        e = m.eta(test)
        prob = n != "hand_rule_fixed"
        s = sigmoid(e) if prob else e
        thr = float(sigmoid(np.array([thr_eta]))[0]) if prob else float(thr_eta)
        r = st.metrics(yt, s, pid=pt, thr=thr, prob=prob)
        r["auc_ci"] = st.cluster_boot(yt, s, pt, roc_auc_score, B=B, seed=SEED)
        r["pr_auc_ci"] = st.cluster_boot(yt, s, pt, st.average_precision_score, B=B, seed=SEED)
        r["threshold_from_dev"] = thr
        res[n] = r; preds[n] = e
    paired = {f"{a} - {b}": st.paired_boot_diff(yt, preds[a], preds[b], pt, roc_auc_score, B=B, seed=SEED)
              for a, b in [("tal_prespec_l2", "additive_l2"), ("additive_l2", "morphology_only"),
                           ("hgb_nonlinear", "tal_prespec_l2"), ("tal_prespec_l2", "hand_rule_fixed")]}
    # QC withholding behaviour on the full test set (including segmentation failures)
    m = final["tal_prespec_l2"]
    e_all = m.eta(test_all)
    qc = dict(n=len(test_all), withheld=int(np.isnan(e_all).sum()),
              withheld_are_seg_fail=bool((test_all.seg_fail[np.isnan(e_all)]).all()),
              seg_fail_candidates=int(test_all.seg_fail.sum()))
    pd.DataFrame(preds).assign(y=yt, pid=pt, cls=test.cls).to_csv(os.path.join(RES, "test_eta.csv"), index=False)
    dump("tal04_test", dict(models=res, paired=paired, qc_withholding=qc,
                            note="Independent synthetic test set; opened once after models frozen on dev."))
    print("test done")
    return final


def _final_tal():
    dev = load("dev"); dev = dev[~dev.seg_fail].reset_index(drop=True)
    y, pid = dev.y.to_numpy(), dev.pid.to_numpy()
    oof = pd.read_csv(os.path.join(RES, "dev_oof_eta.csv"))
    C = st.choose_C(model_zoo()["tal_prespec_l2"], dev, y, pid)
    return dev, oof, TALModel(interactions=PRESPEC, C=C, name="tal_prespec_l2").fit(dev, y)


# ------------------------------------------------------------------ TAL-06 calibration (+ TAL-07 shifts)
def step_calibration():
    dev, oof, m = _final_tal()
    sets = ["test", "shift_thick_slices", "shift_low_snr", "shift_blurred", "shift_artifact_rich", "shift_low_prevalence"]
    out = {}
    for kind in ["none", "platt", "isotonic"]:
        m.calibrate(oof["tal_prespec_l2"].to_numpy(), oof.y.to_numpy(), kind)   # dev OOF only
        out[kind] = {}
        for sname in sets:
            t = load(sname); t = t[~t.seg_fail].reset_index(drop=True)
            p = m.proba(t); y, pid = t.y.to_numpy(), t.pid.to_numpy()
            r = st.metrics(y, p, prob=True)
            r["ece_ci"] = st.cluster_boot(y, p, pid, st.ece, B=500, seed=SEED)
            r["brier_ci"] = st.cluster_boot(y, p, pid, brier_score_loss, B=500, seed=SEED)
            r["auc_ci"] = st.cluster_boot(y, p, pid, roc_auc_score, B=500, seed=SEED)
            r["mean_p"] = float(np.mean(p))
            r["reliability"] = st.reliability(y, p)
            r["detected_fraction"] = float(len(t) / max(len(pd.read_csv(os.path.join(DATA, f"{sname}.csv"), usecols=["detected"])), 1))
            out[kind][sname] = r
    dump("tal06_calibration", out)
    _plot_reliability(out)
    print("calibration done")


def _plot_reliability(out):
    import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
    os.makedirs(FIG, exist_ok=True)
    fig, axs = plt.subplots(1, 3, figsize=(12, 4), sharey=True)
    for ax, kind in zip(axs, ["none", "platt", "isotonic"]):
        for sname, r in out[kind].items():
            rb = r["reliability"]
            ax.plot([b["mean_p"] for b in rb], [b["obs"] for b in rb], "o-", ms=3, label=sname.replace("shift_", ""))
        ax.plot([0, 1], [0, 1], "k--", lw=.8); ax.set_title(f"calibration: {kind}"); ax.set_xlabel("predicted")
    axs[0].set_ylabel("observed fraction cSS"); axs[2].legend(fontsize=7)
    fig.tight_layout(); fig.savefig(os.path.join(FIG, "tal06_reliability.png"), dpi=120); plt.close(fig)


# ------------------------------------------------------------------ TAL-05 mimics
def step_mimics():
    tp = pd.read_csv(os.path.join(RES, "test_eta.csv"))
    oof = pd.read_csv(os.path.join(RES, "dev_oof_eta.csv"))
    names = [c for c in tp.columns if c not in ("y", "pid", "cls")]
    out = {}
    for n in names:
        thr = np.quantile(oof[n][oof.y == 1].dropna(), 0.10)
        pos = tp[tp.cls == "css"][n]
        r = {}
        for mc in MIMICS:
            neg = tp[tp.cls == mc][n]
            if len(neg) < 5:
                continue
            yy = np.r_[np.ones(len(pos)), np.zeros(len(neg))]
            r[mc] = dict(n=int(len(neg)), auc_vs_css=float(roc_auc_score(yy, np.r_[pos, neg])),
                         fpr_at_dev90sens=float(np.mean(neg >= thr)))
        r["css_sensitivity_at_thr"] = float(np.mean(pos >= thr))
        out[n] = r
    # which evidence group best separates each mimic
    best = {mc: max((g for g in GROUPS), key=lambda g: out[f"{g}_only"].get(mc, {}).get("auc_vs_css", 0)) for mc in MIMICS
            if mc in out["tal_prespec_l2"]}
    # failure patterns of the unified model: false positives at threshold, by class, with their mean features
    test = load("test"); test = test[~test.seg_fail].reset_index(drop=True)
    thr = np.quantile(oof["tal_prespec_l2"][oof.y == 1], 0.10)
    fp = test[(tp["tal_prespec_l2"] >= thr) & (test.y == 0)]
    fn = test[(tp["tal_prespec_l2"] < thr) & (test.y == 1)]
    cols = ["s_contrast", "m_width", "m_log_planarity", "a_conform", "a_align", "p_hess_sheet", "p_hess_tube", "sp_z"]
    fails = dict(fp_by_class=fp.cls.value_counts().to_dict(), fp_mean_features=fp.groupby("cls")[cols].mean().round(3).to_dict("index"),
                 fn_n=int(len(fn)), fn_mean_features=fn[cols].mean().round(3).to_dict(),
                 tp_mean_features=test[(tp["tal_prespec_l2"] >= thr) & (test.y == 1)][cols].mean().round(3).to_dict(),
                 fn_by_slice=fn.sp_z.value_counts().to_dict(), css_by_slice=test[test.y == 1].sp_z.value_counts().to_dict())
    dump("tal05_mimics", dict(per_model=out, best_group_per_mimic=best, failures=fails))
    print("mimics done")


# ------------------------------------------------------------------ TAL-02/07 repeatability & acquisition reproducibility
def step_repeat(n_per_class=40):
    from ..synthetic_data.generator import render, Scanner
    rows = []
    for ci, cls in enumerate(["css", "vessel_surface", "microbleed", "vessel_deep"]):
        for k in range(n_per_class):
            s0 = SEED + 1000 * ci + k
            for rep, sp in enumerate([(0.5, 0.5, 1.0), (0.5, 0.5, 1.0), (1.0, 1.0, 1.0), (0.5, 0.5, 2.0), (1.0, 1.0, 3.0)]):
                sc = Scanner(spacing=sp, gain=1.0, noise=0.05, blur_mm=0.2, bias=0.05, ripple=0.0)
                rng = np.random.default_rng(s0)                    # same geometry
                img, spp, sd, tr = render(rng, cls, sc, 0.0, noise_rng=np.random.default_rng(s0 * 7 + rep))
                r = extract(img, spp, estimated_surface(sd, np.random.default_rng(s0), 0.3))
                if r is None:
                    continue
                F, S, e = r
                rows.append(dict(cls=cls, item=s0, rep=rep, sp=str(sp), **F, **{f"tr_{a}": b for a, b in tr.params.items() if np.isscalar(b)}))
    df = pd.DataFrame(rows); df.to_csv(os.path.join(RES, "tal02_repeat.csv"), index=False)
    feats = [f for f in ALL if not f.startswith("p_emb") and f in df]

    def icc(a, b):  # ICC(2,1)-like via one-way random effects on paired values
        x = np.c_[a, b]; ok = ~np.isnan(x).any(1); x = x[ok]
        if len(x) < 5:
            return np.nan
        msb = 2 * np.var(x.mean(1), ddof=1); msw = np.mean(np.var(x, axis=1, ddof=1))
        return float((msb - msw) / (msb + msw))
    out = {"test_retest_icc": {}, "spacing_icc_1mm_vs_0.5x0.5x2": {}, "spacing_icc_1mm_vs_1x1x3": {}}
    P = df.pivot_table(index="item", columns="rep", values=feats)
    for f in feats:
        if (f, 0) in P and (f, 1) in P:
            out["test_retest_icc"][f] = icc(P[(f, 0)], P[(f, 1)])
        if (f, 2) in P and (f, 3) in P:
            out["spacing_icc_1mm_vs_0.5x0.5x2"][f] = icc(P[(f, 2)], P[(f, 3)])
        if (f, 2) in P and (f, 4) in P:
            out["spacing_icc_1mm_vs_1x1x3"][f] = icc(P[(f, 2)], P[(f, 4)])
    c = df[df.cls == "css"]
    acc = {}
    for sp_, g in c.groupby("sp"):
        acc[sp_] = dict(n=int(len(g)),
                        length_bias_mm=float((g.m_length - g.tr_L).mean()), length_r=float(np.corrcoef(g.m_length.fillna(g.m_length.median()), g.tr_L)[0, 1]),
                        thickness_bias_mm=float((g.m_thickness - g.tr_t).mean()) if g.m_thickness.notna().any() else None,
                        thickness_unreliable_frac=float(g.m_thickness.isna().mean()),
                        width_bias_mm=float((g.m_width - g.tr_W).mean()), width_r=float(np.corrcoef(g.m_width, g.tr_W)[0, 1]))
    out["css_geometry_accuracy_by_spacing"] = acc
    out["detection_rate_by_spacing"] = df.groupby("sp").size().to_dict()
    dump("tal02_measurement", out)
    print("repeat done")


# ------------------------------------------------------------------ TAL-08 adaptive champion-challenger
def step_adaptive():
    from ..models.registry import Registry, gates, pred_hash, ROOT
    import shutil
    shutil.rmtree(ROOT, ignore_errors=True)
    reg = Registry()
    dev = load("dev"); dev = dev[~dev.seg_fail].reset_index(drop=True)
    b2 = load("approval_batch2"); b2 = b2[~b2.seg_fail].reset_index(drop=True)
    ev = load("approval_eval"); ev = ev[~ev.seg_fail].reset_index(drop=True)
    test_ids = set(load("test").cid)
    zoo = model_zoo()

    def evaluate(m, ref=None):
        e = m.eta(ev); p = sigmoid(e); y = ev.y.to_numpy(); pid = ev.pid.to_numpy()
        thr = np.quantile(e[y == 1], 0.10)
        r = dict(auc=float(roc_auc_score(y, e)), brier=float(brier_score_loss(y, p)),
                 mimic_fpr={mc: float(np.mean(e[(ev.cls == mc).to_numpy()] >= thr)) for mc in MIMICS})
        if ref is not None:
            r["auc_diff"] = st.paired_boot_diff(y, e, ref.eta(ev), pid, roc_auc_score, B=B, seed=SEED)
        return r
    log = {}
    # v1 champion: additive L2 on dataset v1 (dev)
    C = st.choose_C(zoo["additive_l2"], dev, dev.y.to_numpy(), dev.pid.to_numpy())
    champ = TALModel(C=C, name="champion_additive_v1").fit(dev, dev.y.to_numpy())
    e1 = reg.register(champ, "dataset_v1(dev)", ["expert_verified"])
    reg.set_champion(e1["id"], approver="human:research_lead(simulated)")
    ce = evaluate(champ)
    # challenger A: unified TAL with prespecified interactions on dataset v2 = dev + verified batch2
    v2 = pd.concat([dev, b2], ignore_index=True)
    C2 = st.choose_C(zoo["tal_prespec_l2"], v2, v2.y.to_numpy(), v2.pid.to_numpy())
    chA = TALModel(interactions=PRESPEC, C=C2, name="challenger_tal_v2").fit(v2, v2.y.to_numpy())
    eA = reg.register(chA, "dataset_v2(dev+batch2)", ["expert_verified"])
    rA = evaluate(chA, champ)
    gA_noapproval = gates(ce, rA, v2.cid, test_ids, ["expert_verified"], approver=None)
    gA = gates(ce, rA, v2.cid, test_ids, ["expert_verified"], approver="human:research_lead(simulated)")
    # challenger B: self-training on champion's own predictions for batch2 (pseudo-labels) -> must be blocked by G1
    pseudo = b2.copy(); pseudo["y"] = (sigmoid(champ.eta(b2)) >= 0.5).astype(int)
    v2b = pd.concat([dev, pseudo], ignore_index=True)
    chB = TALModel(interactions=PRESPEC, C=C2, name="challenger_selftrain").fit(v2b, v2b.y.to_numpy())
    reg.register(chB, "dataset_v2b(dev+pseudo)", ["expert_verified", "ai_prediction"], note="negative control")
    rB = evaluate(chB, champ)
    gB = gates(ce, rB, v2b.cid, test_ids, ["expert_verified", "ai_prediction"], approver="human:research_lead(simulated)")
    # challenger C: trained with the test set leaked in -> must be blocked by G2
    tl = load("test"); tl = tl[~tl.seg_fail]
    v2c = pd.concat([dev, tl], ignore_index=True)
    chC = TALModel(interactions=PRESPEC, C=C2, name="challenger_testleak").fit(v2c, v2c.y.to_numpy())
    rC = evaluate(chC, champ)
    gC = gates(ce, rC, v2c.cid, test_ids, ["expert_verified"], approver="human:research_lead(simulated)")
    # promotion + rollback verification
    h_before = pred_hash(reg.load(e1["id"]).eta(ev))
    promoted = False
    if gA["promote"]:
        reg.set_champion(eA["id"], approver="human:research_lead(simulated)"); promoted = True
    h_new = pred_hash(reg.load(reg.log["champion"]).eta(ev))
    rolled = reg.rollback() if promoted else None
    h_after = pred_hash(reg.load(reg.log["champion"]).eta(ev))
    # reproducibility: refit champion from scratch -> identical fingerprint
    refit = TALModel(C=C, name="champion_additive_v1").fit(dev, dev.y.to_numpy())
    log = dict(champion_eval=ce, challengerA_eval=rA, gates_A_without_approval=gA_noapproval, gates_A=gA,
               challengerB_selftrain_eval=rB, gates_B=gB, challengerC_testleak_eval=rC, gates_C=gC,
               promoted_A=promoted, rollback_to=rolled, pred_hash_v1_before=h_before, pred_hash_after_promotion=h_new,
               pred_hash_after_rollback=h_after, rollback_bit_identical=h_before == h_after,
               refit_fingerprint_identical=refit.fingerprint() == champ.fingerprint(),
               registry=reg.log)
    dump("tal08_adaptive", log)
    print("adaptive done", gA["promote"], gB["promote"], gC["promote"], h_before == h_after)


# ------------------------------------------------------------------ TAL-09 one-score presentation
def step_score():
    from ..mathematical_core.score import present
    dev, oof, m = _final_tal()
    m.calibrate(oof["tal_prespec_l2"].to_numpy(), oof.y.to_numpy(), "platt")
    cal = json.load(open(os.path.join(RES, "tal06_calibration.json")))
    test_all = load("test")
    e = m.eta(test_all); p = m.proba(test_all)
    validated = cal["platt"]["test"]["ece"] < 0.05 and abs(cal["platt"]["test"]["cal_slope"] - 1) < 0.2
    out_rows = [present(e[i], p[i], not np.isnan(e[i]), validated, True, "tal_prespec_l2@" + m.fingerprint(), "platt@dev-oof")
                for i in range(len(test_all))]
    shown = np.array([np.nan if r["display"] is None else r["display"] for r in out_rows], float)
    ok = ~np.isnan(shown)
    y = test_all.y.to_numpy()
    # agreement of displayed 0-100 score with observed frequencies (score bands)
    bands = []
    for lo in range(0, 100, 20):
        sel = ok & (shown >= lo) & (shown < lo + 20 + (lo == 80))
        if sel.any():
            bands.append(dict(band=f"{lo}-{lo + 20}", n=int(sel.sum()), mean_score=float(shown[sel].mean()), obs_pct=float(100 * y[sel].mean())))
    # shifted domain: what label would be used if calibration failed there
    shift_valid = {k: (v["ece"] < 0.05 and abs(v["cal_slope"] - 1) < 0.2) for k, v in cal["platt"].items()}
    labels = pd.Series([r["label"] for r in out_rows]).value_counts().to_dict()
    example = {k: v for k, v in out_rows[int(np.flatnonzero(ok)[0])].items() if k != "audit"}
    dump("tal09_score", dict(calibration_validated_on_test=validated, labels=labels, bands=bands,
                             auc_displayed_score=float(roc_auc_score(y[ok], shown[ok])),
                             auc_eta=float(roc_auc_score(y[ok], e[ok])),
                             rank_preserved=bool(np.all(np.diff(shown[ok][np.argsort(e[ok])]) >= 0)),
                             platt_valid_by_dataset=shift_valid, example=example,
                             example_audit_keys=list(out_rows[0]["audit"].keys())))
    print("score done")


# ------------------------------------------------------------------ TAL-07 generalisation of competing models under shift
def step_shift():
    dev = load("dev"); dev = dev[~dev.seg_fail].reset_index(drop=True)
    y, pid = dev.y.to_numpy(), dev.pid.to_numpy()
    names = ["morphology_only", "additive_l2", "tal_prespec_l2", "tal_allpairs_l1", "hgb_nonlinear", "hand_rule_fixed"]
    final = fit_final(dev, y, pid, names)
    # label-permutation control: can the all-pairs interaction model 'find' signal in noise?
    yp = np.random.default_rng(SEED).permutation(y)
    perm = st.nested_oof(model_zoo()["tal_allpairs_l1"], dev, yp, pid, k=5)[0]
    out = dict(permutation_control_auc_allpairs_l1=float(roc_auc_score(yp, perm)))
    base = None
    for sname in ["test", "shift_thick_slices", "shift_low_snr", "shift_blurred", "shift_artifact_rich", "shift_low_prevalence"]:
        t = load(sname); t = t[~t.seg_fail].reset_index(drop=True); yt, pt = t.y.to_numpy(), t.pid.to_numpy()
        E = {n: m.eta(t) for n, m in final.items()}
        r = {n: dict(auc=float(roc_auc_score(yt, e)), auc_ci=st.cluster_boot(yt, e, pt, roc_auc_score, B=500, seed=SEED),
                     brier=None if n == "hand_rule_fixed" else float(brier_score_loss(yt, sigmoid(e)))) for n, e in E.items()}
        r["paired_allpairs_minus_prespec"] = st.paired_boot_diff(yt, E["tal_allpairs_l1"], E["tal_prespec_l2"], pt, roc_auc_score, B=500, seed=SEED)
        r["paired_hgb_minus_prespec"] = st.paired_boot_diff(yt, E["hgb_nonlinear"], E["tal_prespec_l2"], pt, roc_auc_score, B=500, seed=SEED)
        r["paired_prespec_minus_additive"] = st.paired_boot_diff(yt, E["tal_prespec_l2"], E["additive_l2"], pt, roc_auc_score, B=500, seed=SEED)
        r["n"], r["n_css"] = int(len(t)), int(yt.sum())
        out[sname] = r
    dump("tal07_shift", out)
    print("shift done")


STEPS = dict(features=step_features, benchmark=step_benchmark, test=step_test, calibration=step_calibration,
             mimics=step_mimics, repeat=step_repeat, adaptive=step_adaptive, score=step_score, shift=step_shift)

if __name__ == "__main__":
    for s in (sys.argv[1:] or list(STEPS)):
        t = time.time(); STEPS[s](); print(f"[{s}] {time.time() - t:.0f}s")
