"""Revision-2 experiment series.  python -m model_tal.revision_2.run_r2 [step ...]
steps: measure  models  neutrality  exam  gate  reverse  adaptive
"""
from __future__ import annotations
import hashlib, json, os, platform, sys, time, pickle
import numpy as np, pandas as pd
import sklearn, scipy
from sklearn.metrics import roc_auc_score, brier_score_loss
from sklearn.model_selection import GroupKFold
from sklearn.linear_model import LogisticRegression
from sklearn.neighbors import NearestNeighbors, KernelDensity
from . import lab2
from .lab2 import (zoo, PipeModel, metrics, audit_calibration, fit_harmonisation, GRIDS, DEFAULT_GRID, COMPLEXITY, RES, SEED,
                   ReliabilityMask, Harmonise, RegressionCalibration, Identity)
from .features_r2 import ACQ, R2_NEW
from ..revision_1.lab import tune_C, sig, GAM
from ..revision_1.features_r1 import R1_ALL
from ..feature_engineering.features import ALL as R0_ALL
from ..validation import stats as st

DATA = os.path.join(RES, "data"); EXP = os.path.join(RES, "experiments")
R0 = [f for f in R0_ALL if not f.startswith("p_emb")]
TESTS = ["v1_test", "v2_test", "v3_test"]
CHALLENGE = ["v1_lowsnr", "v1_thick", "v1_blurred", "v1_highsnr", "v1_artifact", "v1_lowprev", "v2_thick", "v2_lowsnr",
             "g_noise_hi", "g_slice27", "g_gibbs", "g_ghost", "g_blur",
             "t_noise_slice", "t_ghost_gibbs", "t_blur_gain", "t_unseen_fine", "t_snr_vhigh", "t_combo3", "t_lowprev_exams"]
GATE_TEST = ["t_noise_slice", "t_ghost_gibbs", "t_blur_gain", "t_unseen_fine", "t_snr_vhigh", "t_combo3", "t_lowprev_exams"]
W_SETS = [c for c in CHALLENGE if not c.startswith("g_")]          # worst-case endpoint excludes gate-DEV sets


def jdump(n, o):
    json.dump(o, open(os.path.join(RES, f"{n}.json"), "w"), indent=1, default=float)


def env():
    return dict(python=platform.python_version(), numpy=np.__version__, scipy=scipy.__version__, sklearn=sklearn.__version__)


def record(eid, **kw):
    os.makedirs(EXP, exist_ok=True)
    json.dump(dict(id=eid, time=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), environment=env(), seed=SEED, **kw),
              open(os.path.join(EXP, f"{eid}.json"), "w"), indent=1, default=float)


def dhash(n):
    return json.load(open(os.path.join(DATA, f"{n}.provenance.json")))["sha256"]


def load(n, keep_ambiguous=False):
    d = pd.read_csv(os.path.join(DATA, f"{n}.csv"), low_memory=False)
    d = d[d.detected.fillna(False).astype(bool) & ~d.seg_fail.fillna(False).astype(bool)].reset_index(drop=True)
    return d if keep_ambiguous else d[d.y >= 0].reset_index(drop=True)


def validated():
    v = json.load(open(os.path.join(RES, "r2_01_measure_v1.json")))["verdict"]
    V = [f for f in R0 + R1_ALL + R2_NEW if not v.get(f, "EXCLUDE").startswith("EXCLUDE")]
    r1v = json.load(open(os.path.join(os.path.dirname(RES), "..", "revision_1", "results", "r3_measurement.json")))["verdict"]
    R0v = [f for f in R0 if not r1v.get(f, "EXCLUDE").startswith("EXCLUDE")]           # rev-1 definition, frozen
    return V, R0v, v


# ---------------------------------------------------------------- measurement
def step_measure():
    from . import measure_r2 as M
    o1 = M.run_v1(); o3 = M.run_v3(); M.run_prims()
    lab2.FEATURE_UNIVERSE |= set(R0 + R1_ALL + R2_NEW)
    rep = fit_harmonisation(pd.read_csv(os.path.join(RES, "r2_prims.csv"), low_memory=False))
    V, _, v = validated()
    record("R2-01-measurement", hypothesis="H1 per-candidate uncertainty; H3 Wiener/noise-floored deficit; admission per pre-registered rule",
           specification="same-geometry phantoms x 10 acquisitions (v1) and 7 (v3); ICC; coverage of u",
           features=list(v), dataset="phantoms on the fly", partition="n/a", configuration=dict(conds=list(M.CONDS)),
           metrics=dict(verdict=v, admitted=V, H1=o1["H1_uncertainty"]), limitations="v1/v3 geometry; n=30/24 per class",
           conclusion="see MEASUREMENT_VALIDATION_REPORT.md")
    record("R2-02-signal-deficit", hypothesis="H4 laminar background valid under varying cortical thickness",
           specification="v3 anatomy, lesion-free patches; global vs local laminar mass", features=["wr_mass_log", "ll_mass_log"],
           dataset="v3 phantoms", partition="n/a", configuration={}, metrics=dict(H4=o3["H4_lesion_free"], v3_verdict=o3["verdict"]),
           limitations="synthetic anatomy", conclusion="see SIGNAL_DEFICIT_VALIDATION_REPORT.md")
    record("R2-04-harmonisation", hypothesis="H2 label-free physical harmonisation", specification="HGB regression x_ref~(x_obs, a_hat)",
           features=list(rep), dataset="r2_prims.csv (unlabelled)", partition="25% geometries held out", configuration={},
           metrics=rep, limitations="primitive geometry borrowed from generator v1 shapes (labels not stored)",
           conclusion="see MATHEMATICAL_RELIABILITY_REPORT.md")
    print("admitted", len(V), V, flush=True)


# ---------------------------------------------------------------- candidate models
def _fit(make, grid, dev, y, pid):
    C = tune_C(make, dev, y, pid, grid) if len(grid) > 1 else grid[0]
    oof = np.full(len(y), np.nan)
    for tr, te in GroupKFold(5).split(dev, y, pid):
        oof[te] = make(C).fit(dev.iloc[tr], y[tr]).eta(dev.iloc[te])
    return C, oof, make(C).fit(dev, y)


def step_models():
    lab2.FEATURE_UNIVERSE |= set(R0 + R1_ALL + R2_NEW)
    V, R0v, _ = validated()
    dev = load("v1_dev"); y, pid = dev.y.to_numpy(), dev.pid.to_numpy()
    sets = {s: load(s) for s in TESTS + CHALLENGE if os.path.exists(os.path.join(DATA, f"{s}.csv"))}
    Z = zoo(V, R0, R0v); out, preds, fitted = {}, {}, {}
    for name, make in Z.items():
        t0 = time.time()
        grid = GRIDS.get(name, DEFAULT_GRID)
        C, oof, m = _fit(make, grid, dev, y, pid)
        ok = ~np.isnan(oof); thr = float(np.quantile(oof[ok & (y == 1)], 0.10))
        r = dict(C=C, thr=thr, dev_oof=metrics(y[ok], oof[ok], pid[ok], thr)); preds[name] = {"dev_oof": oof}
        for s, d in sets.items():
            e = m.eta(d); k = ~np.isnan(e); yy, pp = d.y.to_numpy()[k], d.pid.to_numpy()[k]
            preds[name][s] = e
            if len(np.unique(yy)) < 2: continue
            r[s] = metrics(yy, e[k], pp, thr); r[s]["withheld"] = int((~k).sum())
            r[s]["audit200"] = audit_calibration(yy, e[k], pp)
            r[s]["per_class_fpr"] = {c: float(np.mean(e[k][(d.cls[k] == c).to_numpy()] >= thr)) for c in d.cls.unique() if c != "css"}
            r[s]["per_class_auc"] = {c: float(roc_auc_score(np.r_[np.ones((yy == 1).sum()), np.zeros(((d.cls[k] == c).to_numpy()).sum())],
                                                            np.r_[e[k][yy == 1], e[k][(d.cls[k] == c).to_numpy()]]))
                                     for c in d.cls.unique() if c != "css" and ((d.cls[k] == c).sum() >= 5)}
        r["seconds"] = round(time.time() - t0, 1); out[name] = r; fitted[name] = m
        record(f"R2-05-{name}", hypothesis=f"{name} generalises under acquisition shift and across generators",
               specification=(getattr(m.pre_cls, "__doc__", "") or "GAM / boosting, see lab2.py").strip(), features=m.feats,
               datasets={s: dhash(s) for s in ["v1_dev"] + list(sets)}, partition="train v1_dev; 3-fold inner CV for C; 5-fold OOF for threshold",
               configuration=dict(C=C, grid=grid), metrics=r, limitations="synthetic", conclusion="see ACQUISITION_AWARE_MODEL_REPORT.md")
        print(name, r["seconds"], "s", {s: round(r[s]["auc"], 3) for s in ["v1_test", "v2_test", "v3_test", "v1_lowsnr", "v1_highsnr"] if s in r}, flush=True)
    jdump("r2_05_models", out)
    pickle.dump(dict(preds=preds, ids={s: d.cid.tolist() for s, d in sets.items()}), open(os.path.join(RES, "r2_05_preds.pkl"), "wb"))
    pickle.dump(fitted, open(os.path.join(RES, "r2_05_fitted.pkl"), "wb"))
    select(out)


def select(out):
    """Pre-registered rule (REVISION_2_RESEARCH_PLAN.md §5).  No fallback."""
    rows = []
    for k, r in out.items():
        if k.startswith("A0_"):
            adm = False
        else:
            adm = True
        T = np.mean([r[s]["auc"] for s in ["v2_test", "v3_test"] if s in r])
        Wv = {s: r[s]["auc"] for s in W_SETS if s in r}
        P = np.median([r[s]["audit200"].get("median_abs_citl", np.nan) for s in W_SETS if s in r and r[s]["audit200"].get("n")])
        rows.append(dict(model=k, admissible=adm, T=T, W=min(Wv.values()), W_set=min(Wv, key=Wv.get), slope=r["v1_test"]["cal_slope"],
                         citl=r["v1_test"]["citl"], P=P, v1_auc=r["v1_test"]["auc"], v3_auc=r["v3_test"]["auc"],
                         fp_exam_v1=r["v1_test"]["fp_per_exam"], complexity=COMPLEXITY.index(k) if k in COMPLEXITY else -1))
    Tb = pd.DataFrame(rows).sort_values("T", ascending=False); Tb.to_csv(os.path.join(RES, "r2_selection_table.csv"), index=False)
    A = Tb[Tb.admissible]; bT, bW = A["T"].max(), A["W"].max()
    el = A[(A["T"] >= bT - 0.01) & (A["W"] >= bW - 0.01) & ((A.slope - 1).abs() < 0.15) & (A.citl.abs() < 0.2) & (A.P < 0.2)]
    win = el.sort_values("complexity").iloc[0].to_dict() if len(el) else None
    jdump("r2_selection", dict(best_T=bT, best_W=bW, eligible=el.model.tolist(), winner=win, rule="pre-registered; no fallback"))
    print("WINNER", win and win["model"], "eligible", el.model.tolist(), flush=True)


# ---------------------------------------------------------------- H5 neutrality of unreliable features
def step_neutrality():
    fitted = pickle.load(open(os.path.join(RES, "r2_05_fitted.pkl"), "rb"))
    d = load("v1_test"); rng = np.random.default_rng(SEED); out = {}
    for name in ["A_gam_validated", "B3_reliability_mask", "B2_regression_calibration"]:
        m = fitted[name]; base = m.eta(d); shifts = {"css": [], "non": []}
        for rep in range(5):
            dd = d.copy()
            for f in m.feats:
                stc = f"st_{f}"
                if stc not in dd: dd[stc] = "measured"
                mask = rng.random(len(dd)) < 0.3
                dd.loc[mask, stc] = "unreliable"
            e = m.eta(dd)
            shifts["css"].append(np.nanmean(e[d.y == 1] - base[d.y == 1])); shifts["non"].append(np.nanmean(e[d.y == 0] - base[d.y == 0]))
        out[name] = {k: float(np.mean(v)) for k, v in shifts.items()}
    jdump("r2_05_neutrality", out); print("neutrality", out, flush=True)


# ---------------------------------------------------------------- examination level
def _exam_table(d, e):
    d = d.assign(e=e, p=sig(e))
    rows = []
    for g, x in d.groupby("pid"):
        x = x.sort_values("e", ascending=False); top = x.e.to_numpy()[:3]; top = np.r_[top, [-10] * (3 - len(top))]
        L = x[["loc_x", "loc_y", "loc_z"]].to_numpy()[:3]
        disp = float(np.mean([np.linalg.norm(a - b) for i, a in enumerate(L) for b in L[i + 1:]])) if len(L) >= 2 and np.isfinite(L).all() else 1.0
        rows.append(dict(pid=g, z=int(x.exam_z.iloc[0]) if "exam_z" in x and x.exam_z.iloc[0] >= 0 else int((x.y == 1).any()),
                         n=len(x), top1=top[0], top2=top[1], top3=top[2], psum=float(x.p.sum()), n_hi=int((x.p > 0.5).sum()),
                         disp_top3=disp, noise=float(x.q_noise_rel.median()), u_top=float(x.get("u_r_mass_log", pd.Series([0])).fillna(0).iloc[0]),
                         pmax=float(x.p.max()), nor=float(1 - np.prod(1 - x.p))))
    return pd.DataFrame(rows)


def _add_empty_exams(tab, name):
    """Examinations with no detected candidate exist (z may be 1 if all foci were missed)."""
    raw = pd.read_csv(os.path.join(DATA, f"{name}.csv"), low_memory=False, usecols=lambda c: c in ("pid", "exam_z", "y"))
    allx = raw.groupby("pid").agg(z=("exam_z", "max")).reset_index()
    miss = allx[~allx.pid.isin(tab.pid)]
    if len(miss):
        add = pd.DataFrame(dict(pid=miss.pid, z=miss.z.astype(int), n=0, top1=-10, top2=-10, top3=-10, psum=0.0, n_hi=0, disp_top3=1.0,
                                noise=tab.noise.median(), u_top=0.0, pmax=0.0, nor=0.0))
        tab = pd.concat([tab, add], ignore_index=True)
    return tab


EXAM_FEATS = ["n", "top1", "top2", "top3", "psum", "n_hi", "disp_top3", "noise", "u_top"]


class LatentClass:
    """Z in {0,1}.  Z=0: all candidate logits ~ f0.  Z=1: each candidate ~ pi1 g1 + (1-pi1) f0.
    P(Z=1 | e_1..n) = prior prod(pi1 g1/f0 + 1 - pi1) / [prior prod(...) + 1 - prior].  KDEs on dev logits."""
    def fit(self, cand, ex):
        e0 = cand.e[cand.y == 0].to_numpy()[:, None]; e1 = cand.e[cand.y == 1].to_numpy()[:, None]
        self.f0 = KernelDensity(bandwidth=0.6).fit(e0); self.g1 = KernelDensity(bandwidth=0.6).fit(e1)
        pos = cand[cand.pid.isin(ex.pid[ex.z == 1])]
        self.pi1 = float((pos.y == 1).mean()) if len(pos) else 0.3; self.prior = float(ex.z.mean()); return self

    def predict(self, cand, ex):
        lr = np.exp(np.clip(self.g1.score_samples(cand.e.to_numpy()[:, None]) - self.f0.score_samples(cand.e.to_numpy()[:, None]), -30, 30))
        cand = cand.assign(t=np.log(self.pi1 * lr + 1 - self.pi1))
        s = cand.groupby("pid").t.sum().reindex(ex.pid).fillna(0).to_numpy()
        lo = np.log(self.prior / (1 - self.prior)) + s
        return sig(lo)


def _exam_metrics(z, p):
    p = np.clip(p, 1e-6, 1 - 1e-6); s, c = st.cal_slope_intercept(z, p)
    pred = p >= 0.5
    return dict(n=int(len(z)), prevalence=float(z.mean()), auc=float(roc_auc_score(z, p)), brier=float(brier_score_loss(z, p)),
                slope=s, citl=c, sens=float(pred[z == 1].mean()), spec=float(1 - pred[z == 0].mean()),
                auc_ci=st.cluster_boot(z, p, np.arange(len(z)), roc_auc_score, B=300, seed=SEED))


def step_exam():
    fitted = pickle.load(open(os.path.join(RES, "r2_05_fitted.pkl"), "rb"))
    sel = json.load(open(os.path.join(RES, "r2_selection.json")))
    names = ["A_gam_validated", "A0_rev0_TAL_additive"] + ([sel["winner"]["model"]] if sel["winner"] else [])
    out = {}
    for cname in dict.fromkeys(names):
        m = fitted[cname]
        dev = load("v3_dev"); tests = {s: load(s) for s in ["v3_test", "t_lowprev_exams", "t_noise_slice", "t_combo3"]}
        ed = _add_empty_exams(_exam_table(dev, m.eta(dev)), "v3_dev")
        cd = dev.assign(e=m.eta(dev))
        gam = LogisticRegression(C=1.0, max_iter=5000)
        from sklearn.preprocessing import SplineTransformer, StandardScaler
        from sklearn.pipeline import make_pipeline
        gam = make_pipeline(StandardScaler(), SplineTransformer(n_knots=4, degree=3), LogisticRegression(C=0.5, max_iter=5000)).fit(ed[EXAM_FEATS], ed.z)
        lc = LatentClass().fit(cd, ed)
        lin_top = LogisticRegression(C=1.0).fit(ed[["top1"]], ed.z)      # calibrated max-logit (simple learned aggregator)
        res = {}
        for s, d in tests.items():
            et = _add_empty_exams(_exam_table(d, m.eta(d)), s); ct = d.assign(e=m.eta(d))
            z = et.z.to_numpy()
            if len(np.unique(z)) < 2: continue
            res[s] = {"max_p": _exam_metrics(z, et.pmax.to_numpy()), "noisy_or": _exam_metrics(z, et.nor.to_numpy()),
                      "calibrated_max": _exam_metrics(z, lin_top.predict_proba(et[["top1"]])[:, 1]),
                      "latent_class": _exam_metrics(z, lc.predict(ct, et)),
                      "exam_gam": _exam_metrics(z, gam.predict_proba(et[EXAM_FEATS])[:, 1])}
            res[s]["paired_examgam_minus_calmax"] = st.paired_boot_diff(z, gam.predict_proba(et[EXAM_FEATS])[:, 1],
                                                                       lin_top.predict_proba(et[["top1"]])[:, 1], np.arange(len(z)), roc_auc_score, B=400, seed=SEED)
            res[s]["n_exams_no_candidate"] = int((et.n == 0).sum())
        out[cname] = res
        print("exam", cname, {s: {k: round(v["auc"], 3) for k, v in r.items() if isinstance(v, dict) and "auc" in v} for s, r in res.items()}, flush=True)
    jdump("r2_07_exam", out)
    record("R2-07-exam", hypothesis="H7 dedicated examination model beats max / noisy-OR on independent data",
           specification="exam GAM on (n, top-3 logits, sum p, n>0.5, spatial dispersion of top-3, noise, top uncertainty); latent-class mixture; "
           "calibrated max; candidate model trained on v1_dev (never saw v3)", features=EXAM_FEATS,
           datasets={s: dhash(s) for s in ["v3_dev", "v3_test", "t_lowprev_exams", "t_noise_slice", "t_combo3"]},
           partition="exam models fit on v3_dev exams; evaluated on v3_test and challenge exams", configuration={}, metrics=out,
           limitations="v3 spatial structure is synthetic", conclusion="see EXAMINATION_LEVEL_MODEL_REPORT.md")


# ---------------------------------------------------------------- gate challenge
def step_gate():
    V, R0v, verdict = validated()
    fitted = pickle.load(open(os.path.join(RES, "r2_05_fitted.pkl"), "rb"))
    sel = json.load(open(os.path.join(RES, "r2_selection.json")))
    gname = sel["winner"]["model"] if sel["winner"] else "A_gam_validated"
    m = fitted[gname]; dev = load("v1_dev")
    restricted = [f for f in m.feats if verdict.get(f, "").startswith("RESTRICT")]
    # acquisition support (calibration-verified set = v1_dev acquisitions)
    def adesc(d): return np.c_[np.log(d.q_noise_rel.clip(1e-4)), d.q_sigma_edge.fillna(d.q_sigma_edge.median()), d.q_vox_inplane, d.q_vox_slice]
    Ad = adesc(dev); mu, sd = Ad.mean(0), Ad.std(0) + 1e-9
    nn = NearestNeighbors(n_neighbors=11).fit((Ad - mu) / sd)
    dd, _ = nn.kneighbors((Ad - mu) / sd); thr_acq = float(np.quantile(dd[:, 10], 0.99))
    # R1-style feature Mahalanobis gate (comparator)
    Dz = lab2.Design(m.feats).fit(dev); Zd, _ = Dz(dev); muz = Zd.mean().to_numpy()
    icov = np.linalg.inv(np.cov(Zd.to_numpy().T) + 1e-3 * np.eye(Zd.shape[1]))
    maha = lambda Z: np.sqrt(np.einsum("ij,jk,ik->i", Z - muz, icov, Z - muz))
    thr_maha = float(np.quantile(maha(Zd.to_numpy()), 0.99))
    sdpop = {f: float(np.nanstd(dev[f])) + 1e-9 for f in m.feats}
    res = {}
    for s in ["v1_test", "v2_test", "v3_test"] + CHALLENGE:
        if not os.path.exists(os.path.join(DATA, f"{s}.csv")): continue
        d = load(s); y = d.y.to_numpy(); e = m.eta(d); qc_fail = np.isnan(e)
        dist = nn.kneighbors((adesc(d) - mu) / sd)[0][:, 10]
        acq_out = dist > thr_acq
        U = np.c_[[d.get(f"u_{f}", pd.Series(0.0, index=d.index)).fillna(0).to_numpy() / sdpop[f] for f in m.feats]].T
        unrel_any = (U > 0.5).any(1)
        frac_unrel = np.mean(np.c_[[(d.get(f"st_{f}", pd.Series("measured", index=d.index)) != "measured").to_numpy() for f in m.feats]].T | (U > 0.5), axis=1)
        thick = (d.q_vox_slice.to_numpy() > 2.0) & (len(restricted) > 0)
        state = np.where(qc_fail | thick | (frac_unrel > 0.5), 3, np.where(acq_out | unrel_any, 2, 1))   # (c) audit handled separately
        Zt, _ = Dz(d); maha_out = maha(Zt.to_numpy()) > thr_maha
        k = ~qc_fail
        cal = st.cal_slope_intercept(y[k], np.clip(sig(e[k]), 1e-6, 1 - 1e-6)) if len(np.unique(y[k])) == 2 else (np.nan, np.nan)
        miscal = bool(abs(cal[1]) > 0.2 or not (0.8 <= cal[0] <= 1.25))
        r = dict(n=int(len(d)), slope=cal[0], citl=cal[1], miscalibrated=miscal,
                 state_frac={str(x): float(np.mean(state == x)) for x in (1, 2, 3)},
                 not_state1=float(np.mean(state != 1)), acq_flag=float(np.mean(acq_out)), unrel_flag=float(np.mean(unrel_any)),
                 maha_flag=float(np.mean(maha_out)), withheld=float(np.mean(state == 3)))
        s1 = (state == 1) & k
        if s1.sum() > 30 and len(np.unique(y[s1])) == 2:
            r["state1_slope"], r["state1_citl"] = st.cal_slope_intercept(y[s1], np.clip(sig(e[s1]), 1e-6, 1 - 1e-6))
        res[s] = r
    # detection metrics on gate-TEST sets (+ in-domain controls), per pre-registered definitions
    def detect(sets, key):
        mis = [s for s in sets if s in res and res[s]["miscalibrated"]]; ok = [s for s in sets if s in res and not res[s]["miscalibrated"]]
        sens = np.mean([res[s][key] for s in mis]) if mis else np.nan
        spec = np.mean([1 - res[s][key] for s in ok]) if ok else np.nan
        return dict(miscalibrated_sets=mis, calibrated_sets=ok, sensitivity=float(sens), specificity=float(spec))
    evalsets = GATE_TEST + ["v1_test"]
    summary = {k: detect(evalsets, k) for k in ["not_state1", "acq_flag", "unrel_flag", "maha_flag"]}
    summary_dev = {k: detect([c for c in CHALLENGE if c.startswith("g_")] + ["v1_test"], k) for k in ["not_state1", "acq_flag", "maha_flag"]}
    summary_all = {k: detect([c for c in CHALLENGE] + TESTS, k) for k in ["not_state1", "acq_flag", "maha_flag"]}
    out = dict(model=gname, thr_acq_p99=thr_acq, thr_maha_p99=thr_maha, restricted=restricted, per_set=res,
               gate_test_detection=summary, gate_dev_detection=summary_dev, all_sets_detection=summary_all)
    jdump("r2_08_gate", out)
    record("R2-08-gate", hypothesis="H6 acquisition-support gate detects miscalibration better than the R1 feature-Mahalanobis gate",
           specification="pre-registered gate (plan §7); kNN(k=10) distance in estimated-acquisition space, p99 of v1_dev", features=m.feats,
           datasets={s: dhash(s) for s in res}, partition="thresholds from v1_dev only; gate-test sets opened once", configuration=dict(k=10),
           metrics=out, limitations="'miscalibrated' truth is defined per condition", conclusion="see CALIBRATION_AND_SCORE_GATE_REPORT.md")
    print("gate", json.dumps(summary, default=float), flush=True)


# ---------------------------------------------------------------- reverse / cross-generator
def step_reverse():
    V, R0v, _ = validated(); Z = zoo(V, R0, R0v); out = {}
    for train in ["v3_dev", "v2_dev"]:
        dev = load(train); y, pid = dev.y.to_numpy(), dev.pid.to_numpy(); out[train] = {}
        for name in ["A0_rev0_TAL_additive", "A0_rev1_GAM_R0v", "A_gam_validated", "B3_reliability_mask", "C1_harmonise"]:
            make = Z[name]; grid = GRIDS.get(name, DEFAULT_GRID)
            C = tune_C(make, dev, y, pid, grid); m = make(C).fit(dev, y); out[train][name] = {}
            for s in ["v1_test", "v2_test", "v3_test", "v1_lowsnr", "t_combo3"]:
                d = load(s); e = m.eta(d); k = ~np.isnan(e)
                out[train][name][s] = dict(auc=float(roc_auc_score(d.y[k], e[k])), brier=float(brier_score_loss(d.y[k], sig(e[k]))))
            print(train, name, {s: round(v["auc"], 3) for s, v in out[train][name].items()}, flush=True)
    jdump("r2_09_reverse", out)
    record("R2-09-reverse", hypothesis="conclusions hold with other training generators", specification="train v3_dev or v2_dev; test all",
           features=V, datasets={s: dhash(s) for s in ["v3_dev", "v2_dev", "v1_test", "v2_test", "v3_test"]}, partition="inner CV for C",
           configuration={}, metrics=out, limitations="synthetic", conclusion="see MIMIC_AND_DISTRIBUTION_SHIFT_REPORT.md")


# ---------------------------------------------------------------- adaptive governance
class Wrap:
    def __init__(self, m, name, ref):
        self.m, self.name = m, name; self.feats, self.C, self.kw = m.feats, m.C, {}
        self._fp = hashlib.sha256((name + str(m.feats) + str(m.C) + lab2_hash(m.eta(ref))).encode()).hexdigest()[:16]
    def eta(self, d): return self.m.eta(d)
    def fingerprint(self): return self._fp


def lab2_hash(e):
    return hashlib.sha256(np.round(np.nan_to_num(e, nan=-1), 10).tobytes()).hexdigest()[:16]


def step_adaptive():
    from ..models.registry import Registry
    V, R0v, verdict = validated(); Z = zoo(V, R0, R0v)
    reg = Registry(os.path.join(RES, "registry"))
    dev = load("v1_dev"); b2 = load("v1_batch2"); ev = load("v1_approval"); tr2 = load("v2_dev"); tr3 = load("v3_dev")
    test_ids = set(load("v1_test").cid) | set(load("v2_test").cid) | set(load("v3_test").cid)
    v2d = pd.concat([dev, b2], ignore_index=True); y2 = v2d.y.to_numpy()
    sel = json.load(open(os.path.join(RES, "r2_selection.json")))
    chal_name = sel["winner"]["model"] if sel["winner"] else "A_gam_validated"

    def evaluate(m, ref):
        o = {}
        for nm, d in [("approval_v1", ev), ("transport_v2dev", tr2), ("transport_v3dev", tr3)]:
            e, r = m.eta(d), ref.eta(d); k = ~np.isnan(e) & ~np.isnan(r); yy = d.y.to_numpy()[k]
            o[nm] = dict(auc_diff=st.paired_boot_diff(yy, e[k], r[k], d.pid.to_numpy()[k], roc_auc_score, B=300, seed=SEED),
                         brier=float(brier_score_loss(yy, sig(e[k]))), brier_ref=float(brier_score_loss(yy, sig(r[k]))))
        return o

    def gates(o, prov, ids, appr, validated_feats, cal_ok):
        g = dict(G1_label_provenance=set(prov) == {"expert_verified"}, G2_test_lock=len(set(ids) & test_ids) == 0,
                 G3_discrimination=o["approval_v1"]["auc_diff"]["lo"] > -0.005 and o["approval_v1"]["auc_diff"]["diff"] > 0,
                 G4_calibration=o["approval_v1"]["brier"] <= o["approval_v1"]["brier_ref"] + 0.002,
                 G7_transport=min(o["transport_v2dev"]["auc_diff"]["lo"], o["transport_v3dev"]["auc_diff"]["lo"]) > -0.01,
                 G8_measurement_validated=validated_feats, G9_post_audit_calibration=cal_ok, G6_human_approval=bool(appr))
        g["promote"] = all(g.values()); return g

    champ = Wrap(Z["A0_rev1_GAM_R0v"](1.0).fit(dev, dev.y.to_numpy()), "rev1_GAM_champion", ev)
    e0 = reg.register(champ, "v1_dev", ["expert_verified"], note="revision-1 GAM (R0v) as champion")
    reg.set_champion(e0["id"], "human:research_lead(simulated)")
    C = tune_C(Z[chal_name], v2d, y2, v2d.pid.to_numpy(), GRIDS.get(chal_name, DEFAULT_GRID))
    chal = Wrap(Z[chal_name](C).fit(v2d, y2), f"r2_{chal_name}", ev)
    ec = reg.register(chal, "v1_dev+v1_batch2", ["expert_verified"], note="revision-2 candidate")
    mres = json.load(open(os.path.join(RES, "r2_05_models.json")))[chal_name]
    cal_ok = bool(np.median([mres[s]["audit200"].get("median_abs_citl", 9) for s in W_SETS if s in mres]) < 0.2)
    oc = evaluate(chal, champ)
    g_no = gates(oc, ["expert_verified"], v2d.cid, None, True, cal_ok)
    g_yes = gates(oc, ["expert_verified"], v2d.cid, "human:research_lead(simulated)", True, cal_ok)
    # negative controls: unvalidated features; self-training; test leakage
    allf = R0 + R1_ALL + R2_NEW
    unv = Wrap(PipeModel(allf, base="boost3", C=3.0).fit(v2d, y2), "unvalidated_boost", ev)
    reg.register(unv, "v1_dev+v1_batch2", ["expert_verified"], note="negative control: unvalidated features")
    g_unv = gates(evaluate(unv, champ), ["expert_verified"], v2d.cid, "human:x", False, cal_ok)
    pseudo = b2.copy(); pseudo["y"] = (sig(champ.eta(b2)) >= 0.5).astype(int); vb = pd.concat([dev, pseudo], ignore_index=True)
    selft = Wrap(Z[chal_name](C).fit(vb, vb.y.to_numpy()), "selftrain", ev)
    g_self = gates(evaluate(selft, champ), ["expert_verified", "ai_prediction"], vb.cid, "human:x", True, cal_ok)
    leak = pd.concat([dev, load("v3_test")], ignore_index=True)
    lk = Wrap(Z[chal_name](C).fit(leak, leak.y.to_numpy()), "testleak", ev)
    g_leak = gates(evaluate(lk, champ), ["expert_verified"], leak.cid, "human:x", True, cal_ok)
    h0 = lab2_hash(champ.eta(ev)); promoted = False
    if g_yes["promote"]:
        reg.set_champion(ec["id"], "human:research_lead(simulated)"); promoted = True
    h1 = lab2_hash(reg.load(reg.log["champion"]).eta(ev)); back = reg.rollback() if promoted else None
    h2 = lab2_hash(reg.load(reg.log["champion"]).eta(ev))
    out = dict(challenger=chal_name, eval=oc, gates_no_approval=g_no, gates_approved=g_yes, gates_unvalidated=g_unv,
               gates_selftrain=g_self, gates_testleak=g_leak, promoted=promoted,
               rollback=dict(to=back, bit_identical=h0 == h2, before=h0, promoted_hash=h1, after=h2), registry_entries=len(reg.log["entries"]))
    jdump("r2_10_adaptive", out)
    record("R2-10-adaptive", hypothesis="governed evolution: validated+transportable+post-audit-calibrated challengers only, human approval, rollback",
           specification="gates G1-G4, G6-G9 (G9 post-audit calibration new)", features=chal.feats,
           datasets={s: dhash(s) for s in ["v1_dev", "v1_batch2", "v1_approval", "v2_dev", "v3_dev"]}, partition="approval sets disjoint from tests",
           configuration=dict(challenger=chal_name), metrics=out, limitations="simulated approver", conclusion="see ADAPTIVE_LEARNING_REPORT.md")
    print("adaptive", json.dumps(dict(no=g_no["promote"], yes=g_yes, unv=g_unv["promote"], self=g_self["promote"], leak=g_leak["promote"], rb=h0 == h2), default=str), flush=True)


STEPS = dict(measure=step_measure, models=step_models, neutrality=step_neutrality, exam=step_exam, gate=step_gate,
             reverse=step_reverse, adaptive=step_adaptive)

if __name__ == "__main__":
    for s in (sys.argv[1:] or list(STEPS)):
        t = time.time(); STEPS[s](); print(f"[{s}] {time.time() - t:.0f}s", flush=True)
