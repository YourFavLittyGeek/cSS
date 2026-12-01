"""Revision-2 features and per-candidate measurement uncertainty.

New feature families (all computed on the candidate support S of the rev-1 deficit field d, see features_r1):

 Wiener-weighted deficit moments  (H3)
    w(p) = d+(p) * d+(p)^2 / (d+(p)^2 + sigma_d^2)              d+ = max(d,0), sigma_d = deficit noise SD
    a shrinkage weight: voxels whose deficit is at noise level contribute ~d^3/sigma^2 -> 0, strong voxels ~d.
    Moments M0^W = sum w V,  C^W = cov_w(p) - Sigma_h  (PSF-corrected).  Features: wr_*.
    Mass is no longer exactly PSF-invariant (nonlinear weight) - the trade-off is tested, not assumed.

 Local-laminar deficit  (H4)
    T_loc(s) = per-depth median inside a 10 mm sphere around the seed (instead of the whole patch) -> ll_mass_log.

 Structure-tensor coherence
    J = G_rho * (grad I_sigma grad I_sigma^T), sigma = 0.7 mm, rho = 2 mm (physical units, per-axis in voxels);
    eigen mu1>=mu2>=mu3 of the d-weighted mean J over S:
        st_sheet = (mu1 - mu2)/(mu1+mu2+mu3)     (one dominant gradient direction: sheet / edge)
        st_tube  = (mu2 - mu3)/(mu1+mu2+mu3)     (two: tube)
        st_align = |v1 . n|                       (dominant gradient parallel to surface normal)

 Acquisition descriptors (estimated, not labels):  q_noise_rel, q_sigma_edge, q_vox_inplane, q_vox_slice.

Support (R2): connected {d_s > max(0.25 peak, 2.5 sigma(d_s))} - a noise-floored (percolation-bounded) threshold.

Per-candidate uncertainty (H1):  for k = 1..K draw eps_k ~ Rician-consistent N(0, sigma_hat^2) added to the image,
re-extract, u_i = SD_k x_i(I + eps_k).  Under local linearity Var[x(I+eps)] = J^T Sigma J = the variance of x caused by
the noise already present, so u_i estimates the test-retest SD WITHOUT a second acquisition.  Tested in R2-01.
"""
from __future__ import annotations
import numpy as np
from scipy import ndimage as ndi
from ..revision_1.features_r1 import laminar_background, gaussian_background, _moments, deficit_features, R1_ALL
from ..feature_engineering.features import extract, ALL as R0_ALL

EPS = 1e-9
R2_NEW = ["wr_mass_log", "wr_len_mm", "wr_wid_mm", "wr_normal_compact", "wr_depth_mean", "wr_csf_frac",
          "ll_mass_log", "st_sheet", "st_tube", "st_align"]
ACQ = ["q_noise_rel", "q_sigma_edge", "q_vox_inplane", "q_vox_slice"]
UNC_FEATS = [f for f in R0_ALL if not f.startswith("p_emb")] + R1_ALL + R2_NEW   # features that get u_i


def _coords(shape, sp):
    return np.stack(np.meshgrid(*[(np.arange(n) + 0.5) * s for n, s in zip(shape, sp)], indexing="ij"), -1)


def laminar_background_r2(img, sp, sd, bin_mm=0.5):
    """Rev-2 laminar background: as rev 1, but the dark-outlier exclusion threshold scales with the image noise
    (3 sigma instead of a fixed 0.08), which removes the upward bias of b(p) at low SNR."""
    edges = np.arange(-12, 12 + bin_mm, bin_mm)
    idx = np.clip(np.digitize(sd, edges), 0, len(edges))
    T = np.array([np.median(img[idx == k]) if (idx == k).sum() > 20 else np.nan for k in range(len(edges) + 1)])
    good = ~np.isnan(T)
    T = np.interp(np.arange(len(T)), np.flatnonzero(good), T[good])
    Tp = T[idx]; R = img / (Tp + EPS)
    hp = R - ndi.gaussian_filter(R, [1.0 / s for s in sp])
    sR = 1.4826 * np.median(np.abs(hp - np.median(hp))) * 1.6
    sig = [8.0 / s for s in sp]; b = ndi.gaussian_filter(R, sig)
    for _ in range(3):
        keep = (R > b - max(0.08, 3 * sR)).astype(float)
        b = ndi.gaussian_filter(R * keep, sig) / (ndi.gaussian_filter(keep, sig) + 1e-6)
    _, sig_edge = laminar_background(img, sp, sd, bin_mm)
    return Tp * b, sig_edge


def r2_features(img, sp, sd=None, qc_ok=True):
    sp = tuple(float(x) for x in sp)
    use_lam = sd is not None and qc_ok
    B, sig_edge = laminar_background_r2(img, sp, sd) if use_lam else gaussian_background(img, sp)
    d = 1.0 - img / (B + EPS)
    P = _coords(img.shape, sp)
    centre = P.reshape(-1, 3).mean(0)
    # re-centre: the deficit must be 0 on average away from the candidate (robust offset outside 10 mm)
    far = np.linalg.norm(P - centre, axis=-1) > 10.0
    if far.sum() > 100:
        d = d - np.median(d[far])
    hp = d - ndi.gaussian_filter(d, [1.0 / s for s in sp])
    sig_d = 1.4826 * np.median(np.abs(hp - np.median(hp))) * 1.6 + EPS
    ds = ndi.gaussian_filter(d, [1.0 / s for s in sp])
    near = np.linalg.norm(P - centre, axis=-1) < 6.0
    k = np.argmax(np.where(near, ds, -np.inf)); seed = np.unravel_index(k, ds.shape); peak = ds[seed]
    F, S = {}, {}

    def put(kk, v, st="measured"):
        ok = st == "measured" and v is not None and np.isfinite(v)
        F[kk] = float(v) if ok else np.nan; S[kk] = st if (ok or st != "measured") else "missing"
    if peak <= 0.02:
        for kk in R2_NEW: put(kk, None, "r2_none")
        return F, S, dict(sig_d=sig_d, sigma_edge=sig_edge)
    win = np.linalg.norm(P - P[seed], axis=-1) < 12.0
    # noise-floored support: the relative threshold alone percolates through noise at low SNR (R1 failure);
    # 2.5 sd of the smoothed deficit noise keeps the false-connection probability per voxel below ~0.6 %.
    sig_ds = 1.4826 * np.median(np.abs(ds[~win] - np.median(ds[~win]))) if (~win).sum() > 100 else sig_d / 3
    thr = max(0.25 * peak, 2.5 * sig_ds)
    if peak <= thr:
        for kk in R2_NEW: put(kk, None, "r2_none")
        return F, S, dict(sig_d=sig_d, sigma_edge=sig_edge)
    lab, _ = ndi.label((ds > thr) & win)
    core = lab == lab[seed]
    sup = ndi.binary_dilation(core, iterations=1) & win
    vox = float(np.prod(sp))
    dp = np.clip(d[sup], 0, None)
    w = dp * dp ** 2 / (dp ** 2 + sig_d ** 2)
    Ps = P[sup]
    extra = 0.0 if not np.isfinite(sig_edge) else max(sig_edge ** 2 - 0.09 - np.mean(sp) ** 2 / 12, 0)
    Sig = np.diag(np.array(sp) ** 2 / 12) + extra * np.eye(3)
    if w.sum() <= 0:
        for kk in R2_NEW: put(kk, None, "r2_none")
        return F, S, dict(sig_d=sig_d, sigma_edge=sig_edge)
    m0, c, C = _moments(w, Ps); C0 = C - Sig
    ev, V = np.linalg.eigh(C0); o = np.argsort(ev)[::-1]; ev, V = np.clip(ev[o], 0.01, None), V[:, o]
    put("wr_mass_log", np.log(m0 * vox + 1e-3))
    put("wr_len_mm", np.sqrt(12 * ev[0])); put("wr_wid_mm", np.sqrt(12 * ev[1]))
    if use_lam:
        g = np.array(np.gradient(sd, *sp)); ci = tuple(np.clip((c / np.array(sp)).astype(int), 0, np.array(sd.shape) - 1))
        n = g[(slice(None),) + ci]; n = n / (np.linalg.norm(n) + EPS)
        Pt = np.eye(3) - np.outer(n, n); et = np.sort(np.clip(np.linalg.eigvalsh(Pt @ C0 @ Pt), 0.01, None))[::-1]
        put("wr_normal_compact", np.log(max(n @ C0 @ n, 0.01) / et[1]))
        sdv = sd[sup]
        put("wr_depth_mean", (w * sdv).sum() / w.sum())
        put("wr_csf_frac", w[sdv > 0].sum() / w.sum())
        # local laminar background inside a 10 mm sphere
        loc = np.linalg.norm(P - P[seed], axis=-1) < 10.0
        edges = np.arange(-12, 12.5, 0.5); idx = np.digitize(sd, edges)
        T = np.full(len(edges) + 1, np.nan)
        for b in np.unique(idx[loc]):
            sel = loc & (idx == b)
            if sel.sum() > 15:
                T[b] = np.median(img[sel])
        good = ~np.isnan(T)
        if good.sum() >= 3:
            T = np.interp(np.arange(len(T)), np.flatnonzero(good), T[good])
            dl = 1 - img / (T[idx] + EPS)
            put("ll_mass_log", np.log(np.clip(dl[sup], 0, None).sum() * vox + 1e-3))
        else:
            put("ll_mass_log", None, "missing")
    else:
        n = None
        for kk in ("wr_normal_compact", "wr_depth_mean", "wr_csf_frac", "ll_mass_log"): put(kk, None, "failed_qc")
    # structure tensor (physical scales)
    Is = ndi.gaussian_filter(img, [0.7 / s for s in sp])
    gr = np.gradient(Is, *sp)
    J = np.empty((3, 3))
    wt = np.clip(d[sup], 0, None) + 1e-6
    for i in range(3):
        for j in range(i, 3):
            Jij = ndi.gaussian_filter(gr[i] * gr[j], [2.0 / s for s in sp])
            J[i, j] = J[j, i] = (Jij[sup] * wt).sum() / wt.sum()
    mu, Vj = np.linalg.eigh(J); o = np.argsort(mu)[::-1]; mu, Vj = np.clip(mu[o], 0, None), Vj[:, o]
    tot = mu.sum() + EPS
    put("st_sheet", (mu[0] - mu[1]) / tot); put("st_tube", (mu[1] - mu[2]) / tot)
    if use_lam and n is not None:
        put("st_align", abs(Vj[:, 0] @ n))
    else:
        put("st_align", None, "failed_qc")
    return F, S, dict(sig_d=sig_d, sigma_edge=sig_edge)


def acquisition(img, sp, extra):
    med = np.median(img[img > np.percentile(img, 20)])
    hp = img - ndi.gaussian_filter(img, [1.0 / s for s in sp])
    noise = 1.4826 * np.median(np.abs(hp - np.median(hp))) * 1.6
    return dict(q_noise_rel=float(noise / (med + EPS)), q_sigma_edge=float(extra.get("sigma_edge", np.nan)),
                q_vox_inplane=float(max(sp[0], sp[1])), q_vox_slice=float(sp[2]))


def all_features(img, sp, sd, qc_ok, rng_seed):
    """rev-0 + rev-1 + rev-2 features for one image (None if the rev-0 detector finds nothing)."""
    r0 = extract(img, sp, sd if qc_ok else None, qc_seg_ok=qc_ok)
    if r0 is None:
        return None
    F, S, e = r0
    out = dict(F); st = {f"st_{k}": v for k, v in S.items()}
    out.update({f"prof_{i}": v for i, v in enumerate(e["profile"])})
    r1 = deficit_features(img, sp, sd if qc_ok else None, qc_seg_ok=qc_ok, rng=np.random.default_rng(rng_seed))
    if r1 is None:
        out.update({k: np.nan for k in R1_ALL}); st.update({f"st_{k}": "r1_none" for k in R1_ALL}); out["r1_found"] = False
    else:
        out.update(r1[0]); st.update({f"st_{k}": v for k, v in r1[1].items()}); out["r1_found"] = True
    F2, S2, e2 = r2_features(img, sp, sd if qc_ok else None, qc_ok)
    out.update(F2); st.update({f"st_{k}": v for k, v in S2.items()})
    out.update(acquisition(img, sp, e2)); out["touches_edge"] = e["touches_edge"]
    return out, st


def uncertainty(img, sp, sd, qc_ok, base, K=3, seed=0):
    """Per-candidate u_i by noise re-sampling (see module docstring)."""
    rng = np.random.default_rng(seed)
    med = np.median(img[img > np.percentile(img, 20)])
    sig = base.get("q_noise_rel", 0.05) * med
    vals = []
    for _ in range(K):
        noisy = np.sqrt((img + rng.normal(0, sig, img.shape)) ** 2 + rng.normal(0, sig, img.shape) ** 2) - (sig ** 2) / (2 * img.mean())
        r = all_features(noisy.astype(np.float32), sp, sd, qc_ok, seed)
        if r is not None:
            vals.append(r[0])
    out = {}
    for f in UNC_FEATS:
        xs = np.array([v.get(f, np.nan) for v in vals], float)
        ok = np.isfinite(xs)
        out[f"u_{f}"] = float(np.std(xs[ok], ddof=1)) if ok.sum() >= 2 else np.nan
    out["u_redetect_frac"] = len(vals) / K
    return out
