"""lumos3d/inputs.py - Part B1: 3-D cortical ribbon unfolding and native 3-D cube inputs for LUMOS-3D.

Builds two 3-D volumetric representations per candidate without modifying existing patches:
1. Cortical ribbon volume (11, 64, 64, 11): 48 x 48 mm along the curved cortical surface (0.75 mm steps)
   and -4..+4 mm along the local outward pial normal (11 steps, 0.8 mm).
2. Native 3-D cube (13, 40, 40, 40): 40 mm isotropic 1.0 mm cube in scanner space, plus true slice thickness
   and a real-vs-interpolated acquired plane mask.
"""
import os
import sys

import numpy as np
from scipy import ndimage as ndi

_SCRIPTS = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "..", "scripts"))
if _SCRIPTS not in sys.path:
    sys.path.insert(0, _SCRIPTS)
import surface_aligned_patch as SAP  # noqa: E402

from .. import lumos_depth as LD  # noqa: E402

RIBBON_SIZE_UV = 64
RIBBON_STEP_UV = 0.75       # 64 * 0.75 = 48 mm
RIBBON_N_STEPS = 11
RIBBON_N_RANGE = (-4.0, 4.0)
CUBE_SIZE = 40              # 40 x 40 x 40 at 1.0 mm isotropic

RIBBON_CHANNELS = [
    "z", "phase", "phase_present", "flair", "flair_present",
    "cortex", "csf", "wm", "pial_dist", "cand_mask", "trace_mask",
]
CUBE_CHANNELS = RIBBON_CHANNELS + ["slice_thickness_div5", "real_plane_mask"]


def _unit(x, eps=1e-8):
    n = float(np.linalg.norm(x))
    return x / n if n >= eps else np.array([0.0, 0.0, 1.0], dtype=np.float64)


def _smoothed_pial_grad(pial_sd, aff, vox):
    """Precompute smoothed pial_sd and its world-space gradient field for fast surface stepping."""
    sig = np.maximum(1.0 / np.asarray(vox, float), 0.3)
    psd_s = ndi.gaussian_filter(np.asarray(pial_sd, np.float32), sigma=sig)
    # Gradient in voxel indices, then mapped to world covector via inv(A[:3,:3]).T
    gi, gj, gk = np.gradient(psd_s.astype(np.float32))
    inv_AT = np.linalg.inv(np.asarray(aff, float)[:3, :3]).T
    return psd_s, gi, gj, gk, inv_AT


def _sample_scalar(arr, aff, xyz, order=1, cval=np.nan):
    co = np.moveaxis(SAP.to_voxel(aff, xyz), -1, 0)
    return ndi.map_coordinates(arr, co, order=order, mode="constant", cval=cval, prefilter=False).astype(np.float32)


def _local_normal(grad_pack, aff, xyz, prev_n=None):
    """Evaluate outward unit normal at world point(s) xyz, keeping orientation consistent with prev_n."""
    psd_s, gi, gj, gk, inv_AT = grad_pack
    co = SAP.to_voxel(aff, xyz).reshape(3, 1)
    gx = float(ndi.map_coordinates(gi, co, order=1, mode="nearest", prefilter=False)[0])
    gy = float(ndi.map_coordinates(gj, co, order=1, mode="nearest", prefilter=False)[0])
    gz = float(ndi.map_coordinates(gk, co, order=1, mode="nearest", prefilter=False)[0])
    n_vec = inv_AT @ np.array([gx, gy, gz], dtype=np.float64)
    if np.linalg.norm(n_vec) < 1e-6:
        return prev_n if prev_n is not None else np.array([0.0, 0.0, 1.0])
    n = _unit(n_vec)
    if prev_n is not None and float(n @ prev_n) < 0:
        n = -n
    return n


def unfold_ribbon_grid(center_world, u0, v0, n0, pial_sd, aff, vox,
                       size_uv=RIBBON_SIZE_UV, step_uv=RIBBON_STEP_UV,
                       n_steps=RIBBON_N_STEPS, n_range=RIBBON_N_RANGE, grad_pack=None):
    """Step along the curved cortical surface from center_world to build a (U, V, N, 3) world-coordinate grid.

    Uses 2-D tangent stepping + projection onto the local pial_sd level set so a curved gyrus unfolds flat.
    Pass precomputed `grad_pack` from `_smoothed_pial_grad` to avoid recomputing per candidate.
    """
    if grad_pack is None:
        grad_pack = _smoothed_pial_grad(pial_sd, aff, vox)
    psd_s = grad_pack[0]
    psd0 = float(_sample_scalar(psd_s, aff, center_world.reshape(1, 3), order=1, cval=0.0)[0])
    if not np.isfinite(psd0):
        psd0 = 0.0

    U = int(size_uv)
    V = int(size_uv)
    cu = U // 2
    cv = V // 2

    S = np.zeros((U, V, 3), dtype=np.float64)
    N_field = np.zeros((U, V, 3), dtype=np.float64)
    U_field = np.zeros((U, V, 3), dtype=np.float64)
    V_field = np.zeros((U, V, 3), dtype=np.float64)

    S[cu, cv] = np.asarray(center_world, dtype=np.float64)
    N_field[cu, cv] = _unit(n0)
    U_field[cu, cv] = _unit(u0)
    V_field[cu, cv] = _unit(v0)

    def _step_from(p_prev, u_prev, v_prev, n_prev, direction_vec, ds):
        p = p_prev + ds * direction_vec
        n_loc = _local_normal(grad_pack, aff, p, prev_n=n_prev)
        # Project back onto psd0 level set (2 damped Newton steps, capped at +-2.5 mm)
        for _ in range(2):
            val = float(_sample_scalar(psd_s, aff, p.reshape(1, 3), order=1, cval=psd0)[0])
            if np.isfinite(val):
                corr = np.clip(val - psd0, -2.5, 2.5)
                p = p - 0.8 * corr * n_loc
        n_loc = _local_normal(grad_pack, aff, p, prev_n=n_prev)
        u_loc = _unit(u_prev - (u_prev @ n_loc) * n_loc)
        v_loc = _unit(np.cross(n_loc, u_loc))
        return p, u_loc, v_loc, n_loc

    # Spine along u from cu
    for iu in range(cu + 1, U):
        S[iu, cv], U_field[iu, cv], V_field[iu, cv], N_field[iu, cv] = _step_from(
            S[iu - 1, cv], U_field[iu - 1, cv], V_field[iu - 1, cv], N_field[iu - 1, cv], U_field[iu - 1, cv], step_uv
        )
    for iu in range(cu - 1, -1, -1):
        S[iu, cv], U_field[iu, cv], V_field[iu, cv], N_field[iu, cv] = _step_from(
            S[iu + 1, cv], U_field[iu + 1, cv], V_field[iu + 1, cv], N_field[iu + 1, cv], -U_field[iu + 1, cv], step_uv
        )

    # Ribs along v from each spine point
    for iu in range(U):
        for iv in range(cv + 1, V):
            S[iu, iv], U_field[iu, iv], V_field[iu, iv], N_field[iu, iv] = _step_from(
                S[iu, iv - 1], U_field[iu, iv - 1], V_field[iu, iv - 1], N_field[iu, iv - 1], V_field[iu, iv - 1], step_uv
            )
        for iv in range(cv - 1, -1, -1):
            S[iu, iv], U_field[iu, iv], V_field[iu, iv], N_field[iu, iv] = _step_from(
                S[iu, iv + 1], U_field[iu, iv + 1], V_field[iu, iv + 1], N_field[iu, iv + 1], -V_field[iu, iv + 1], step_uv
            )

    n_ax = np.linspace(float(n_range[0]), float(n_range[1]), int(n_steps))
    grid_xyz = S[:, :, None, :] + n_ax[None, None, :, None] * N_field[:, :, None, :]
    return grid_xyz.astype(np.float32)


def cube_grid(center_world, size=CUBE_SIZE, spacing_mm=1.0):
    """Build a (size, size, size, 3) world-coordinate grid centred on center_world."""
    ax = (np.arange(int(size)) - (int(size) - 1) / 2.0) * float(spacing_mm)
    X, Y, Z = np.meshgrid(ax, ax, ax, indexing="ij")
    return (np.asarray(center_world, float) + np.stack([X, Y, Z], axis=-1)).astype(np.float32)


def compute_study_z_vol(swi, seg, vox, scale=None, sigma_mm=10.0):
    """Compute local-cortex-referenced darkness z-score volume once per study (as in detect_css.py).

    Uses 2-pass normalized Gaussian convolution of cortex intensities (sigma=10 mm) divided by scan cortical MAD.
    """
    I = np.asarray(swi, np.float32)
    if scale is not None and scale.get("clip"):
        I = np.minimum(I, float(scale["clip"]))
    sd = float(scale["sd"]) if (scale and scale.get("sd")) else (
        float(1.4826 * np.median(np.abs(I[I > 0] - np.median(I[I > 0]))) + 1e-6) if (I > 0).any() else 1.0
    )
    fallback_mu = float(scale["mu"]) if (scale and scale.get("mu")) else (float(np.median(I[I > 0])) if (I > 0).any() else 0.0)

    if seg is not None:
        L = np.asarray(seg)
        ctx = (LD.is_cortex(L) & (I > 0)).astype(np.float32)
        if ctx.sum() >= 20:
            sig = np.maximum(float(sigma_mm) / np.asarray(vox, float), 0.5)
            num = ndi.gaussian_filter(I * ctx, sigma=sig)
            den = ndi.gaussian_filter(ctx, sigma=sig)
            # Second pass for smooth extrapolation near cortical boundary
            num = ndi.gaussian_filter(num, sigma=sig * 0.5)
            den = ndi.gaussian_filter(den, sigma=sig * 0.5)
            local_mu = np.where(den > 1e-4, num / np.maximum(den, 1e-4), fallback_mu)
        else:
            local_mu = fallback_mu
    else:
        local_mu = fallback_mu

    z = np.clip((I - local_mu) / max(sd, 1e-6), -8.0, 4.0) / 4.0
    return z.astype(np.float32)


def _normalize_z(swi, seg, obj_mask, scale=None, vox=(1.0, 1.0, 1.0)):
    """Backward-compatible wrapper calling compute_study_z_vol."""
    return compute_study_z_vol(swi, seg, vox=vox, scale=scale)


def fit_midsagittal_plane(seg, aff, swi=None):
    """Fit the brain's mid-sagittal plane (p0_world, n_mid_unit) from hemisphere labels or brain mask."""
    if seg is not None:
        L = np.asarray(seg)
        lh = ((L >= 1000) & (L < 2000)) | (L == 3) | (L == 2)
        rh = (L >= 2000) | (L == 42) | (L == 41)
        if lh.sum() >= 50 and rh.sum() >= 50:
            c_l = SAP.to_world(aff, np.argwhere(lh).mean(0))
            c_r = SAP.to_world(aff, np.argwhere(rh).mean(0))
            p0 = 0.5 * (c_l + c_r)
            n_mid = _unit(c_r - c_l)
            return p0, n_mid
    # Fallback: brain mask centroid and world x-axis
    if swi is not None and (np.asarray(swi) > 0).any():
        c_b = SAP.to_world(aff, np.argwhere(np.asarray(swi) > 0).mean(0))
        return c_b, np.array([1.0, 0.0, 0.0], dtype=np.float64)
    return np.zeros(3, dtype=np.float64), np.array([1.0, 0.0, 0.0], dtype=np.float64)


def mirror_frame_across_plane(center_world, u0, v0, n0, p0, n_mid):
    """Reflect a world point and its (u, v, n) frame across the mid-sagittal plane (p0, n_mid)."""
    def _ref_pt(p):
        return p - 2.0 * float((p - p0) @ n_mid) * n_mid
    def _ref_vec(v):
        return _unit(v - 2.0 * float(v @ n_mid) * n_mid)
    return _ref_pt(center_world), _ref_vec(u0), _ref_vec(v0), _ref_vec(n0)


def _normalize_aux(arr, seg, brain):
    """Robustly z-score an optional channel (phase or FLAIR) inside the brain/cortex."""
    A = np.asarray(arr, np.float32)
    mask = brain if brain is not None else (A != 0)
    if seg is not None:
        ctx = LD.is_cortex(np.asarray(seg)) & mask
        if ctx.sum() >= 20:
            mask = ctx
    vals = A[mask & np.isfinite(A)]
    if vals.size < 20:
        return np.zeros_like(A, dtype=np.float32)
    mu = float(np.median(vals))
    sd = float(1.4826 * np.median(np.abs(vals - mu)) + 1e-6)
    return (np.clip((A - mu) / sd, -6.0, 6.0) / 4.0).astype(np.float32)


def sample_volumes(grid_xyz, swi_aff, z_vol, pial_sd, cand_mask, trace_mask,
                   seg=None, seg_aff=None, phase=None, phase_aff=None,
                   flair=None, flair_aff=None, slice_thickness_mm=None, is_cube=False):
    """Sample all channels onto grid_xyz (U, V, N, 3) -> (C, U, V, N) float32."""
    shape = grid_xyz.shape[:3]
    z_s = np.nan_to_num(_sample_scalar(z_vol, swi_aff, grid_xyz, order=1, cval=0.0), nan=0.0)
    psd_s = np.nan_to_num(_sample_scalar(np.asarray(pial_sd, np.float32), swi_aff, grid_xyz, order=1, cval=0.0), nan=0.0)
    psd_s = np.clip(psd_s / 4.0, -2.0, 2.0)
    cand_s = (_sample_scalar(np.asarray(cand_mask, np.float32), swi_aff, grid_xyz, order=0, cval=0.0) > 0.5).astype(np.float32)
    tr_s = (_sample_scalar(np.asarray(trace_mask, np.float32), swi_aff, grid_xyz, order=0, cval=0.0) > 0.5).astype(np.float32)

    if phase is not None:
        ph_s = np.nan_to_num(_sample_scalar(phase, phase_aff if phase_aff is not None else swi_aff, grid_xyz, order=1, cval=0.0), nan=0.0)
        ph_flag = np.ones(shape, dtype=np.float32)
    else:
        ph_s = np.zeros(shape, dtype=np.float32)
        ph_flag = np.zeros(shape, dtype=np.float32)

    if flair is not None:
        fl_s = np.nan_to_num(_sample_scalar(flair, flair_aff if flair_aff is not None else swi_aff, grid_xyz, order=1, cval=0.0), nan=0.0)
        fl_flag = np.ones(shape, dtype=np.float32)
    else:
        fl_s = np.zeros(shape, dtype=np.float32)
        fl_flag = np.zeros(shape, dtype=np.float32)

    if seg is not None:
        L_s = np.nan_to_num(_sample_scalar(np.asarray(seg, np.float32), seg_aff if seg_aff is not None else swi_aff, grid_xyz, order=0, cval=0.0), nan=0.0).astype(np.int32)
        ctx_s = LD.is_cortex(L_s).astype(np.float32)
        csf_s = ((L_s == 24) | (L_s == 0)).astype(np.float32)
        wm_s = np.isin(L_s, LD.WM_DEEP).astype(np.float32)
    else:
        ctx_s = np.zeros(shape, dtype=np.float32)
        csf_s = np.zeros(shape, dtype=np.float32)
        wm_s = np.zeros(shape, dtype=np.float32)

    chans = [z_s, ph_s, ph_flag, fl_s, fl_flag, ctx_s, csf_s, wm_s, psd_s, cand_s, tr_s]
    if is_cube:
        sth = float(slice_thickness_mm) if slice_thickness_mm is not None else 1.0
        chans.append(np.full(shape, np.clip(sth / 5.0, 0.0, 2.0), dtype=np.float32))
        # Real acquired plane mask: 1 where grid_xyz's k-voxel coordinate is within 0.35 voxels of an integer slice
        co_k = SAP.to_voxel(swi_aff, grid_xyz)[..., 2]
        real_mask = (np.abs(co_k - np.round(co_k)) <= 0.35).astype(np.float32)
        chans.append(real_mask)

    return np.stack(chans, axis=0).astype(np.float32)


def extract_candidate_inputs(swi_img, pial_img, cand_mask, trace_mask, seg_img=None,
                             phase_img=None, flair_img=None, scale=None, slice_thickness_mm=None,
                             precomp=None):
    """Extract unfolded cortical ribbon (11, 64, 64, 11), native 3-D cube (13, 40, 40, 40), and mirrored ribbon z.

    Pass `precomp` dict from `precompute_study_maps` to avoid recomputing z_vol, grad_pack, and mid_plane per candidate.
    """
    swi_aff = swi_img.affine
    vox = np.array(pial_img.header.get_zooms()[:3], float)
    if precomp is not None:
        pial_arr = precomp["pial_arr"]
        seg_arr = precomp["seg_arr"]
        seg_aff = precomp["seg_aff"]
        tissue = precomp["tissue"]
        z_vol = precomp["z_vol"]
        ph_vol = precomp["ph_vol"]
        fl_vol = precomp["fl_vol"]
        grad_pack = precomp["grad_pack"]
        mid_plane = precomp["mid_plane"]
    else:
        swi_arr = np.asarray(swi_img.dataobj, np.float32)
        pial_arr = np.asarray(pial_img.dataobj, np.float32)
        seg_arr = np.asarray(seg_img.dataobj, np.int32) if seg_img is not None else None
        seg_aff = seg_img.affine if seg_img is not None else swi_aff
        tissue = ((seg_arr > 0) & (seg_arr != 24)) if seg_arr is not None else None
        z_vol = compute_study_z_vol(swi_arr, seg_arr, vox=vox, scale=scale)
        brain = swi_arr > 0
        ph_vol = _normalize_aux(np.asarray(phase_img.dataobj, np.float32), seg_arr, brain) if phase_img is not None else None
        fl_vol = _normalize_aux(np.asarray(flair_img.dataobj, np.float32), seg_arr, brain) if flair_img is not None else None
        grad_pack = _smoothed_pial_grad(pial_arr, pial_img.affine, vox)
        mid_plane = fit_midsagittal_plane(seg_arr, swi_aff, swi=swi_arr)

    fr = SAP.frame(np.asarray(cand_mask, bool), pial_arr, pial_img.affine, vox, tissue)
    r_grid = unfold_ribbon_grid(fr["center_world"], fr["u"], fr["v"], fr["n"], pial_arr, pial_img.affine, vox, grad_pack=grad_pack)
    c_grid = cube_grid(fr["center_world"])

    ribbon = sample_volumes(
        r_grid, swi_aff, z_vol, pial_arr, cand_mask, trace_mask,
        seg=seg_arr, seg_aff=seg_aff,
        phase=ph_vol, phase_aff=(phase_img.affine if phase_img is not None else None),
        flair=fl_vol, flair_aff=(flair_img.affine if flair_img is not None else None),
        slice_thickness_mm=slice_thickness_mm, is_cube=False,
    )
    cube = sample_volumes(
        c_grid, swi_aff, z_vol, pial_arr, cand_mask, trace_mask,
        seg=seg_arr, seg_aff=seg_aff,
        phase=ph_vol, phase_aff=(phase_img.affine if phase_img is not None else None),
        flair=fl_vol, flair_aff=(flair_img.affine if flair_img is not None else None),
        slice_thickness_mm=slice_thickness_mm, is_cube=True,
    )

    # Mirrored ribbon across the brain's mid-sagittal plane
    mc, mu, mv, mn = mirror_frame_across_plane(fr["center_world"], fr["u"], fr["v"], fr["n"], *mid_plane)
    mr_grid = unfold_ribbon_grid(mc, mu, mv, mn, pial_arr, pial_img.affine, vox, grad_pack=grad_pack)
    mirror_z_ribbon = np.nan_to_num(_sample_scalar(z_vol, swi_aff, mr_grid, order=1, cval=0.0), nan=0.0)

    return dict(ribbon=ribbon, cube=cube, mirror_ribbon_z=mirror_z_ribbon, frame=fr, ribbon_grid=r_grid)


def precompute_study_maps(swi_img, pial_img, seg_img=None, phase_img=None, flair_img=None, scale=None):
    """Precompute study-level maps (z_vol, grad_pack, mid_plane, aux) once per exam."""
    swi_arr = np.asarray(swi_img.dataobj, np.float32)
    vox = np.array(pial_img.header.get_zooms()[:3], float)
    pial_arr = np.asarray(pial_img.dataobj, np.float32)
    seg_arr = np.asarray(seg_img.dataobj, np.int32) if seg_img is not None else None
    seg_aff = seg_img.affine if seg_img is not None else swi_img.affine
    tissue = ((seg_arr > 0) & (seg_arr != 24)) if seg_arr is not None else None
    z_vol = compute_study_z_vol(swi_arr, seg_arr, vox=vox, scale=scale)
    brain = swi_arr > 0
    ph_vol = _normalize_aux(np.asarray(phase_img.dataobj, np.float32), seg_arr, brain) if phase_img is not None else None
    fl_vol = _normalize_aux(np.asarray(flair_img.dataobj, np.float32), seg_arr, brain) if flair_img is not None else None
    grad_pack = _smoothed_pial_grad(pial_arr, pial_img.affine, vox)
    mid_plane = fit_midsagittal_plane(seg_arr, swi_img.affine, swi=swi_arr)
    return dict(pial_arr=pial_arr, seg_arr=seg_arr, seg_aff=seg_aff, tissue=tissue,
                z_vol=z_vol, ph_vol=ph_vol, fl_vol=fl_vol, grad_pack=grad_pack, mid_plane=mid_plane)


def build_context_vector(cand_row, patient_rows, mirror_ribbon_z=None, cand_ribbon_z=None):
    """Build patient-only context vector (no other patients' labels).

    Features:
      0: mirror hemisphere ribbon min z (in central band)
      1: mirror hemisphere ribbon mean z minus candidate ribbon mean z (asymmetry)
      2: log1p(n_other_candidates_in_patient)
      3: fraction of patient candidates on same hemisphere
      4: spatial spread (std of world centroids in mm / 50.0, or 0)
      5..8: coarse lobe one-hot (frontal, parietal, temporal, occipital/other)
    """
    if mirror_ribbon_z is not None:
        mir_min = float(np.min(mirror_ribbon_z[16:48, 16:48, 3:8]))
        mir_mean = float(np.mean(mirror_ribbon_z[16:48, 16:48, 3:8]))
        cand_mean = float(np.mean(cand_ribbon_z[16:48, 16:48, 3:8])) if cand_ribbon_z is not None else mir_mean
        asym = mir_mean - cand_mean
    else:
        mir_min, asym = 0.0, 0.0

    n_other = max(0, len(patient_rows) - 1)
    hemi = (cand_row.get("char") or {}).get("hemi") or cand_row.get("hemi")
    same_h = 0.0
    if n_other > 0 and hemi is not None:
        same_h = float(np.mean([((r.get("char") or {}).get("hemi") or r.get("hemi")) == hemi for r in patient_rows]))

    pts = []
    for r in patient_rows:
        ch = r.get("char") or {}
        if all(k in ch and ch[k] is not None for k in ("cx_mm", "cy_mm", "cz_mm")):
            pts.append([float(ch["cx_mm"]), float(ch["cy_mm"]), float(ch["cz_mm"])])
    spread = float(np.mean(np.std(np.array(pts), axis=0)) / 50.0) if len(pts) >= 2 else 0.0

    lobe_str = str((cand_row.get("char") or {}).get("lobe") or cand_row.get("lobe") or "").lower()
    lobe_oh = [
        1.0 if "front" in lobe_str else 0.0,
        1.0 if "pariet" in lobe_str else 0.0,
        1.0 if "tempor" in lobe_str else 0.0,
        1.0 if ("occip" in lobe_str or not any(k in lobe_str for k in ("front", "pariet", "tempor"))) else 0.0,
    ]
    return np.array([mir_min, asym, float(np.log1p(n_other)), same_h, spread] + lobe_oh, dtype=np.float32)
