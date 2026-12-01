"""Revision 1 feature families: laminar-referenced deficit field + conservation-law (moment) geometry.

Core mathematics (derivations in reports/MATHEMATICAL_DISCOVERY_REPORT.md):

1. Laminar background model.  On SWI magnitude the tissue intensity is, to first order, a function of depth below the
   pial surface times a slowly varying bias:  I0(p) = T(s(p)) * b(p).  The DEFICIT FIELD
        d(p) = 1 - I(p) / (T(s(p)) b(p))
   removes CSF/GM/WM laminar contrast, so the cortex/WM interface no longer looks like a dark sheet (F-02-3 in rev 0).

2. Deficit mass is a conserved quantity.  If the true deficit is d0 and the scanner applies a normalised PSF h
   (blur, then box-averaging into voxels), d = h * d0 (to first order in d).  Then
        M0 = integral d  dV = integral d0 dV                  (mass is invariant to PSF and voxel size)
        Cov[d] = Cov[d0] + Cov[h]                             (second moments add under convolution)
   so the PSF-corrected (deconvolved) moment tensor is   C0 = C - Sigma_h,   Sigma_h >= diag(sp^2/12) (box).
   Unknown extra blur is estimated from the width of the CSF->cortex laminar edge (sigma_edge).

3. Identifiability.  For a slab of thickness t and fractional darkening delta, only the product A = delta*t (mm) is
   identifiable once t << PSF width; t is identifiable only through C0's normal eigenvalue when that eigenvalue is
   large compared with its uncertainty.  Thickness is therefore reported WITH a resolvability flag.

Every feature carries a status (measured / unreliable / failed_qc / missing).  Units are mm unless stated.
"""
from __future__ import annotations
import numpy as np
from scipy import ndimage as ndi

EPS = 1e-9
WIN_MM = 12.0          # analysis window radius around the seed

R1_GROUPS = {
    "mass": ["r_mass_log", "r_peak_def", "r_An_mm", "r_mass_frac_core"],
    "moment_geometry": ["r_len_mm", "r_wid_mm", "r_thick_n_mm", "r_iso_cross", "r_tan_aniso", "r_normal_compact"],
    "laminar": ["r_depth_mean", "r_depth_sd", "r_csf_frac", "r_align_n"],
    "topology": ["r_beta0_mean", "r_mass_persist", "r_branch"],
    "context": ["r_ring_rough", "r_ring_mass_ratio", "r_ring_lowfreq"],
    "acquisition": ["q_sigma_edge", "q_noise_d", "q_vox_max"],     # descriptors, used for gating, not as evidence
}
R1_ALL = [f for g, fs in R1_GROUPS.items() if g != "acquisition" for f in fs]
R1_ACQ = R1_GROUPS["acquisition"]


def _coords(shape, sp):
    return [ (np.arange(n) + 0.5) * s for n, s in zip(shape, sp) ]


def laminar_background(img, sp, sd, bin_mm=0.5):
    """T(s) by robust per-depth-bin median; b(p) by normalised convolution excluding dark outliers."""
    edges = np.arange(-12, 12 + bin_mm, bin_mm)
    idx = np.clip(np.digitize(sd, edges), 0, len(edges))
    T = np.ones(len(edges) + 1)
    flat_i, flat_v = idx.ravel(), img.ravel()
    order = np.argsort(flat_i, kind="stable")
    si, sv = flat_i[order], flat_v[order]
    bounds = np.searchsorted(si, np.arange(len(edges) + 2))
    glob = np.median(flat_v)
    for k in range(len(edges) + 1):
        seg = sv[bounds[k]:bounds[k + 1]]
        T[k] = np.median(seg) if len(seg) > 20 else np.nan
    good = ~np.isnan(T)
    T = np.interp(np.arange(len(T)), np.flatnonzero(good), T[good]) if good.any() else np.full(len(T), glob)
    Tp = T[idx]
    R = img / (Tp + EPS)
    sig = [8.0 / s for s in sp]
    b = ndi.gaussian_filter(R, sig)
    for _ in range(2):   # exclude dark structures from the bias estimate
        keep = (R > b - 0.08).astype(float)
        b = ndi.gaussian_filter(R * keep, sig) / (ndi.gaussian_filter(keep, sig) + 1e-6)
    # laminar edge width -> PSF estimate: fit erf width to T around the CSF/cortex step (bins s in [-3, 3])
    centres = np.r_[edges[0] - bin_mm / 2, (edges[:-1] + edges[1:]) / 2, edges[-1] + bin_mm / 2]
    m = (centres > -3) & (centres < 3)
    prof = T[m]; x = centres[m]
    sigma_edge = np.nan
    if prof.max() - prof.min() > 1e-3:
        g = np.abs(np.gradient(prof, x)); w = g / (g.sum() + EPS)
        mu = (w * x).sum(); sigma_edge = float(np.sqrt((w * (x - mu) ** 2).sum()))
    return Tp * b, sigma_edge


def gaussian_background(img, sp):
    return ndi.gaussian_filter(img, [5.0 / s for s in sp]), np.nan


def _moments(w, P):
    m0 = w.sum()
    c = (w[:, None] * P).sum(0) / m0
    Q = P - c
    C = (w[:, None, None] * (Q[:, :, None] * Q[:, None, :])).sum(0) / m0
    return m0, c, C


def deficit_features(img, sp, sd=None, qc_seg_ok=True, n_boot=6, rng=None):
    """Return (F, S, extra) or None if no candidate is found near the patch centre."""
    sp = tuple(float(x) for x in sp)
    rng = rng or np.random.default_rng(0)
    use_lam = sd is not None and qc_seg_ok
    B, sigma_edge = laminar_background(img, sp, sd) if use_lam else gaussian_background(img, sp)
    d = 1.0 - img / (B + EPS)
    hp = d - ndi.gaussian_filter(d, [1.0 / s for s in sp])
    noise_d = 1.4826 * np.median(np.abs(hp - np.median(hp))) * 1.6 + EPS
    ds = ndi.gaussian_filter(d, [1.0 / s for s in sp])
    X, Y, Z = np.meshgrid(*_coords(img.shape, sp), indexing="ij")
    P = np.stack([X, Y, Z], -1)
    centre = np.array([X.mean(), Y.mean(), Z.mean()])
    r_c = np.linalg.norm(P - centre, axis=-1)
    near = r_c < 6.0
    if not near.any():
        return None
    k = np.argmax(np.where(near, ds, -np.inf)); seed = np.unravel_index(k, ds.shape)
    peak = ds[seed]
    noise_s = noise_d / np.sqrt(np.prod([max(1.0 / s, 1.0) for s in sp]) * 6) + EPS   # smoothed-noise sd (approx.)
    if peak < max(4 * noise_s, 0.04):
        return None
    win = np.linalg.norm(P - P[seed], axis=-1) < WIN_MM
    # support: relative threshold (fraction of peak) => contrast- and SNR-scale-free definition
    lab, _ = ndi.label((ds > 0.25 * peak) & win)
    core = lab == lab[seed]
    support = ndi.binary_dilation(core, iterations=1) & win
    F, S = {}, {}

    def put(kk, v, st="measured"):
        F[kk] = float(v) if st == "measured" and np.isfinite(v) else np.nan
        S[kk] = st if np.isfinite(v) or st != "measured" else "missing"

    vox = float(np.prod(sp))
    w = np.clip(d[support], 0, None)
    Ps = P[support]
    m0, c, C = _moments(w, Ps)
    mass = m0 * vox
    put("r_mass_log", np.log(mass + 1e-3))
    put("r_peak_def", peak)
    put("r_mass_frac_core", (np.clip(d[core], 0, None).sum() * vox) / (mass + EPS))
    # PSF covariance: voxel box + estimated extra blur (laminar-edge width minus intrinsic 0.3 mm soft edge)
    extra = 0.0
    if np.isfinite(sigma_edge):
        extra = max(sigma_edge ** 2 - 0.3 ** 2 - (np.mean(sp) ** 2) / 12, 0.0)
    Sig = np.diag(np.array(sp) ** 2 / 12.0) + extra * np.eye(3)
    C0 = C - Sig
    # parametric bootstrap of the moment tensor under the measured noise -> measurement uncertainty
    boots = []
    for _ in range(n_boot):
        wb = np.clip(d[support] + rng.normal(0, noise_d, w.shape), 0, None)
        boots.append(_moments(wb, Ps)[2] - Sig)
    ev, V = np.linalg.eigh(C0); o = np.argsort(ev)[::-1]; ev, V = ev[o], V[:, o]
    evc = np.clip(ev, 0.01, None)
    put("r_len_mm", np.sqrt(12 * evc[0]), "unreliable" if core[0].any() or core[-1].any() or core[:, 0].any()
        or core[:, -1].any() or core[:, :, 0].any() or core[:, :, -1].any() else "measured")
    put("r_wid_mm", np.sqrt(12 * evc[1]))
    # cross-section isotropy is only defined when the 2nd axis is resolved (> PSF variance projected on it)
    psf2 = V[:, 1] @ Sig @ V[:, 1]
    put("r_iso_cross", evc[2] / evc[1], "measured" if ev[1] > psf2 else "unreliable")
    put("r_tan_aniso", np.log(evc[0] / evc[1]))
    extra_d = dict(sigma_edge=sigma_edge, mass_mm3=mass, C0=C0.tolist(), centroid=c.tolist(), peak=peak)
    if use_lam:
        sdv = sd[support]
        put("r_depth_mean", (w * sdv).sum() / w.sum())
        put("r_depth_sd", np.sqrt((w * (sdv - F["r_depth_mean"]) ** 2).sum() / w.sum()))
        put("r_csf_frac", w[sdv > 0].sum() / w.sum())
        g = np.array(np.gradient(sd, *sp)); ci = tuple(np.clip((c / np.array(sp)).astype(int), 0, np.array(sd.shape) - 1))
        n = g[(slice(None),) + ci]; n = n / (np.linalg.norm(n) + EPS)
        lam_n = n @ C0 @ n
        Pt = np.eye(3) - np.outer(n, n)
        Ct = Pt @ C0 @ Pt
        et = np.sort(np.clip(np.linalg.eigvalsh(Ct), 0.01, None))[::-1][:2]
        lam_n_b = np.array([n @ Cb @ n for Cb in boots])
        sd_ln = lam_n_b.std() + 1e-4
        t_n = np.sqrt(12 * max(lam_n, 0.0))
        # resolvable only if the corrected normal variance is > 2 sd above zero AND above 25% of PSF variance
        resolvable = lam_n > 2 * sd_ln and lam_n > 0.25 * (n @ Sig @ n)
        put("r_thick_n_mm", t_n, "measured" if resolvable else "unreliable")
        put("r_normal_compact", np.log((max(lam_n, 0.01)) / et[1]))
        put("r_align_n", abs(n @ V[:, 2]))
        area = 12 * np.sqrt(et[0] * et[1])                       # L*W for a uniform rectangle
        put("r_An_mm", mass / (area + EPS))                     # identifiable deficit-thickness delta*t
        extra_d.update(lam_n=float(lam_n), sd_lam_n=float(sd_ln), resolvable=bool(resolvable))
    else:
        for kk in ("r_depth_mean", "r_depth_sd", "r_csf_frac", "r_thick_n_mm", "r_normal_compact", "r_align_n", "r_An_mm"):
            put(kk, np.nan, "failed_qc")
    # topology on the smoothed deficit inside the window: components at relative levels
    levels = [0.3, 0.5, 0.7]
    b0 = []
    for L in levels:
        _, nb = ndi.label((ds > L * peak) & win & ndi.binary_dilation(core, iterations=3))
        b0.append(nb)
    put("r_beta0_mean", float(np.mean(b0)))
    put("r_mass_persist", np.clip(d[core & (ds > 0.6 * peak)], 0, None).sum() / (np.clip(d[core], 0, None).sum() + EPS))
    # branching: endpoints/junctions of the core's medial structure are costly; use the excess of components when
    # the core is eroded by 1 voxel (a branched tube splits, a sheet or blob stays whole)
    er = ndi.binary_erosion(core, iterations=1)
    put("r_branch", float(ndi.label(er)[1]) if er.any() else 0.0)
    # context in the laminar residual: ring 4-12 mm outside the support
    dt = ndi.distance_transform_edt(~support, sampling=sp)
    ring = (dt > 4) & (dt < 12)
    if ring.sum() > 50:
        put("r_ring_rough", d[ring].std() / noise_d)
        lf = ndi.gaussian_filter(d, [3.0 / s for s in sp])
        put("r_ring_lowfreq", lf[ring].std())
        put("r_ring_mass_ratio", np.clip(ds[ring] - 3 * noise_s, 0, None).sum() * vox / (mass + EPS))
    else:
        for kk in ("r_ring_rough", "r_ring_lowfreq", "r_ring_mass_ratio"):
            put(kk, np.nan, "missing")
    put("q_sigma_edge", sigma_edge if np.isfinite(sigma_edge) else np.nan, "measured" if np.isfinite(sigma_edge) else "missing")
    put("q_noise_d", noise_d)
    put("q_vox_max", max(sp))
    return F, S, extra_d
