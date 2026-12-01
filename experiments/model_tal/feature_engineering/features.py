"""Model TAL feature extraction (five evidence groups), physical units, explicit measurement status.

Status values: measured | missing | not_applicable | unreliable | failed_qc.  Missing or unreliable values are never
silently set to 0: they are NaN with a status, and the model layer decides (impute + indicator, or withhold).
All geometry is computed in millimetres from voxel indices x spacing, so anisotropic voxels are handled explicitly.
"""
from __future__ import annotations
import numpy as np
from scipy import ndimage as ndi

EPS = 1e-6
SIGMA_SURF = 1.5   # mm, C_surface width (a free hyper-parameter, not a biological constant)

GROUPS = {
    "signal": ["s_contrast", "s_min_z", "s_hetero", "s_multiscale"],
    "morphology": ["m_log_volume", "m_length", "m_width", "m_thickness", "m_log_elong", "m_log_planarity",
                   "m_log_E"],
    "anatomy": ["a_abs_dist", "a_csurf", "a_conform", "a_align", "a_signed_depth"],
    "appearance": ["p_grad", "p_texture", "p_hess_sheet", "p_hess_tube", "p_emb_0", "p_emb_1", "p_emb_2"],
    "context": ["c_bg_hetero", "c_neighbor_dark", "c_noise", "c_bg_gradient"],
}
ALL = [f for g in GROUPS.values() for f in g]
CRITICAL = {"anatomy"}   # a failed QC here withholds the calibrated score (configurable)
RADII = np.arange(0.0, 9.0, 1.0)  # radial profile radii (mm) for the learned-representation surrogate


def _z_map(img, sp):
    """Local darkness z: (I - smooth local mean) / robust noise.  sigma 5 mm in physical units."""
    bg = ndi.gaussian_filter(img, [5.0 / s for s in sp])
    hp = img - ndi.gaussian_filter(img, [1.0 / s for s in sp])
    noise = 1.4826 * np.median(np.abs(hp - np.median(hp))) + EPS
    return (img - bg) / (noise * 1.6), noise   # 1.6: hp removes part of white noise variance (empirical)


def candidate_mask(img, sp):
    """Detector stand-in: dark connected component nearest the patch centre.  Returns (mask, z, noise) or None."""
    z, noise = _z_map(img, sp)
    seed = z < -3.0
    grow = z < -1.8
    lab, nlab = ndi.label(grow)
    if nlab == 0:
        return None, z, noise
    centre = (np.array(img.shape) - 1) / 2
    idx = np.indices(img.shape).reshape(3, -1).T
    dist = np.linalg.norm((idx - centre) * np.array(sp), axis=1).reshape(img.shape)
    best, bestd = 0, 1e9
    for k in range(1, nlab + 1):
        comp = lab == k
        if not (comp & seed).any():
            continue
        d = dist[comp].min()
        if d < 5.0 and d < bestd:
            best, bestd = k, d
    if best == 0:
        return None, z, noise
    return lab == best, z, noise


def _pca_mm(mask, sp):
    pts = np.argwhere(mask) * np.array(sp)
    c = pts.mean(0)
    if len(pts) < 4:
        return c, np.array([EPS, EPS, EPS]), np.eye(3), pts
    w, V = np.linalg.eigh(np.cov((pts - c).T) + np.eye(3) * (np.prod(sp) ** (2 / 3)) / 12)  # voxel-size floor
    o = np.argsort(w)[::-1]
    return c, w[o], V[:, o], pts


def _shell(mask, sp, r0, r1):
    dt = ndi.distance_transform_edt(~mask, sampling=sp)
    return (dt > r0) & (dt <= r1)


def _hessian_eigs(img, sp, mask, sigma=1.0):
    """Hessian eigenvalues (sorted by |.|) at the darkest candidate voxels, scale sigma mm, physical units."""
    H = np.empty(img.shape + (3, 3), np.float32)
    s = [sigma / x for x in sp]
    for i in range(3):
        for j in range(i, 3):
            order = [0, 0, 0]; order[i] += 1; order[j] += 1
            d = ndi.gaussian_filter(img, s, order=order) / (sp[i] * sp[j]) * sigma ** 2
            H[..., i, j] = H[..., j, i] = d
    vals = np.linalg.eigvalsh(H[mask])
    vals = np.take_along_axis(vals, np.argsort(np.abs(vals), axis=1), axis=1)
    return np.median(vals, axis=0)  # l1 (small) <= l2 <= l3 (large) by magnitude


def radial_profile(img, sp, centroid_mm, scale):
    idx = np.indices(img.shape).reshape(3, -1).T * np.array(sp)
    r = np.linalg.norm(idx - centroid_mm, axis=1)
    flat = img.reshape(-1) / scale
    return np.array([flat[(r >= a) & (r < a + 1.0)].mean() if ((r >= a) & (r < a + 1.0)).any() else np.nan
                     for a in RADII])


def extract(img, sp, surface_sd=None, qc_seg_ok=True):
    """Return dict feature -> value, dict feature -> status, extra (raw profile etc.). None if no candidate."""
    sp = tuple(float(x) for x in sp)
    mask, z, noise = candidate_mask(img, sp)
    if mask is None:
        return None
    F, S = {}, {}

    def put(k, v, st="measured"):
        F[k] = float(v) if st == "measured" else np.nan
        S[k] = st

    touches_edge = (mask[0].any() or mask[-1].any() or mask[:, 0].any() or mask[:, -1].any()
                    or mask[:, :, 0].any() or mask[:, :, -1].any())
    nvox = int(mask.sum())
    # --- signal
    sh = _shell(mask, sp, 2.0, 5.0)
    far = _shell(mask, sp, 8.0, 12.0)
    Ib, Ic = img[sh].mean(), img[mask].mean()
    put("s_contrast", (Ib - Ic) / (abs(Ib) + EPS))
    put("s_min_z", np.percentile(z[mask], 5))
    put("s_hetero", img[mask].std() / (abs(Ib) + EPS))
    if far.sum() > 20:
        put("s_multiscale", ((img[far].mean() - Ic) / (abs(img[far].mean()) + EPS)) / (F["s_contrast"] + EPS))
    else:
        put("s_multiscale", None, "missing")
    # --- morphology (mm)
    c, lam, V, pts = _pca_mm(mask, sp)
    proj = (pts - c) @ V
    ext = proj.max(0) - proj.min(0) + np.array([min(sp)] * 3)
    put("m_log_volume", np.log(nvox * np.prod(sp)))
    st_len = "unreliable" if touches_edge else "measured"
    put("m_length", ext[0], st_len)
    put("m_width", ext[1])
    # thickness is not resolvable when the thinnest extent is ~ one slice
    put("m_thickness", ext[2], "measured" if ext[2] > 1.5 * min(sp) else "unreliable")
    put("m_log_elong", np.log(lam[0] / (lam[1] + EPS)))
    put("m_log_planarity", np.log(lam[1] / (lam[2] + EPS)))
    put("m_log_E", np.log(lam[0] / (lam[2] + EPS)))
    # --- anatomy (requires a surface)
    if surface_sd is None or not qc_seg_ok:
        for k in GROUPS["anatomy"]:
            put(k, None, "failed_qc")
    else:
        sd = surface_sd[mask]
        d = abs(np.median(sd))
        put("a_abs_dist", d)
        put("a_csurf", np.exp(-d ** 2 / (2 * SIGMA_SURF ** 2)))
        put("a_conform", np.mean(np.abs(sd) < 1.5))
        g = np.array(np.gradient(surface_sd, *sp))
        ci = tuple(np.clip(np.round(c / np.array(sp)).astype(int), 0, np.array(img.shape) - 1))
        nrm = g[(slice(None),) + ci]; nrm = nrm / (np.linalg.norm(nrm) + EPS)
        put("a_align", abs(nrm @ V[:, 2]))      # surface normal vs thinnest axis: 1 = lies in the surface
        put("a_signed_depth", np.median(sd))
    # --- appearance
    gm = np.sqrt(sum(gi ** 2 for gi in np.gradient(ndi.gaussian_filter(img, [0.7 / s for s in sp]), *sp)))
    edge = _shell(mask, sp, 0.0, 1.5)
    put("p_grad", gm[edge].mean() / (abs(Ib) + EPS))
    put("p_texture", img[sh].std() / (abs(Ib) + EPS))
    core = mask & (z <= np.percentile(z[mask], 50))
    l1, l2, l3 = _hessian_eigs(img, sp, core if core.sum() > 2 else mask)
    # dark structure -> positive curvature.  sheet: l3 large only; tube: l2, l3 large.
    put("p_hess_sheet", (abs(l3) - abs(l2)) / (abs(l3) + EPS))
    put("p_hess_tube", abs(l2) / (abs(l3) + EPS))
    prof = radial_profile(img, sp, c, abs(Ib) + EPS)
    for k in ("p_emb_0", "p_emb_1", "p_emb_2"):
        put(k, None, "missing")      # filled by the train-only PCA embedding (models layer)
    # --- context
    ring = _shell(mask, sp, 5.0, 12.0)
    put("c_bg_hetero", img[ring].std() / (abs(img[ring].mean()) + EPS))
    put("c_neighbor_dark", np.mean(z[ring] < -2.0))
    put("c_noise", noise / (abs(Ib) + EPS))
    lo = ndi.gaussian_filter(img, [4.0 / s for s in sp])
    gl = np.sqrt(sum(gi ** 2 for gi in np.gradient(lo, *sp)))
    put("c_bg_gradient", gl[ring].mean() / (abs(Ib) + EPS))
    extra = dict(profile=prof, nvox=nvox, touches_edge=bool(touches_edge), centroid_mm=c.tolist(),
                 extent_mm=ext.tolist())
    return F, S, extra


def estimated_surface(true_sd, rng, err_mm):
    """Simulated surface estimate: constant registration offset + smooth error (both mm)."""
    smooth = ndi.gaussian_filter(rng.normal(0, 1, true_sd.shape), 3) * 3
    return true_sd + rng.choice([-1, 1]) * err_mm + 0.3 * err_mm * smooth
