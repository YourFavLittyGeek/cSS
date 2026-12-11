"""lumos3d/trace.py - Part A2: 3-D cortical-surface-constrained lesion extent completion (LUMOS-trace).

Starts from an ALBUS object (never from a reader mark) and grows in 3-D without the per-slice ridge requirement,
constrained to dark voxels inside the cortical/pial band, with geodesic distance limits, thick-slice in-plane
overlap rules, and tube-like (vein-like) continuation stopping.
"""
import heapq
import os
import sys

import numpy as np
from scipy import ndimage as ndi

_SCRIPTS = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "..", "scripts"))
if _SCRIPTS not in sys.path:
    sys.path.insert(0, _SCRIPTS)
import css_shape  # noqa: E402


def _26_offsets(vox, thick_slice_rule=False):
    """Return list of (di, dj, dk, step_mm) for 26-connectivity (or 8-in-plane + 2-vertical for thick slices)."""
    vx, vy, vz = float(vox[0]), float(vox[1]), float(vox[2])
    offs = []
    for di in (-1, 0, 1):
        for dj in (-1, 0, 1):
            for dk in (-1, 0, 1):
                if di == 0 and dj == 0 and dk == 0:
                    continue
                if thick_slice_rule and dk != 0 and (di != 0 or dj != 0):
                    # Thick slices: allow growth to next slice only through in-plane footprint overlap
                    continue
                d = float(np.sqrt((di * vx) ** 2 + (dj * vy) ** 2 + (dk * vz) ** 2))
                offs.append((di, dj, dk, d))
    return offs


def _is_tube_continuation(grown_mask, obj_mask, cortex_mask, pial_sd, vox):
    """Judge ONLY the added voxels (grown_mask & ~obj_mask) for vein-like continuation.

    Growth length alone is never evidence of a vein. The added part is vein-like if:
    1. It leaves the cortex (low cortex share AND long axis along pial normal / deep into WM or CSF), OR
    2. Its cross-section is round (tube-shaped) AND it leaves the cortex / turns normal to the surface.
    """
    added = grown_mask & ~obj_mask
    if added.sum() < 6:
        return False, {}
    coords = np.argwhere(added)
    s1, s2, s3, ev = css_shape.principal(coords, vox)
    vmax = float(np.max(vox))
    cls = css_shape.classify3d(s1, s2, s3, vmax)
    ctx_added = float(cortex_mask[added].mean()) if cortex_mask is not None else 1.0
    cos_n = np.nan
    mean_abs_psd = np.nan
    if pial_sd is not None:
        g = np.stack(np.gradient(pial_sd.astype(np.float32), *vox))
        cen = tuple(np.round(coords.mean(0)).astype(int).clip(0, np.array(added.shape) - 1))
        n_vec = g[(slice(None),) + cen]
        n_norm = float(np.linalg.norm(n_vec))
        if n_norm > 1e-6:
            cos_n = abs(float(ev[:, 0] @ (n_vec / n_norm)))
        mean_abs_psd = float(np.mean(np.abs(pial_sd[added])))

    leaves_cortex = (ctx_added < 0.25) and (
        (np.isfinite(cos_n) and cos_n > 0.65) or (np.isfinite(mean_abs_psd) and mean_abs_psd > 2.5)
    )
    round_tube = (s1 / max(s2, 1e-6) >= 2.5) and (s2 / max(s3, 1e-6) <= 1.8) and (s3 >= 1.5 * vmax)
    vein_like = bool(leaves_cortex or (round_tube and (ctx_added < 0.40 or (np.isfinite(cos_n) and cos_n > 0.55))))
    info = dict(cls=cls, s1=round(s1, 1), s2=round(s2, 1), s3=round(s3, 1), ctx_added=round(ctx_added, 2),
                cos_n=round(cos_n, 2) if np.isfinite(cos_n) else None,
                mean_abs_psd=round(mean_abs_psd, 2) if np.isfinite(mean_abs_psd) else None)
    return vein_like, info


def trace_lesion(obj_mask, z_map, pial_sd, vox, zone_mask=None, cortex_mask=None,
                 grow_z=-1.5, pial_band=(-1.0, 4.0), band_mode="zone",
                 max_geodesic_mm=20.0, thick_slice_mm=1.5, stop_on_tube=True,
                 shell_step_mm=5.0):
    """Grow an ALBUS object in 3-D along the cortical surface without per-slice ridge gating.

    Parameters
    ----------
    obj_mask : bool ndarray (X, Y, Z) - starting ALBUS object
    z_map : float ndarray - darkness z-score map (negative = dark)
    pial_sd : float ndarray - signed pial distance in mm (+ in CSF, - in tissue)
    vox : sequence of 3 floats - voxel spacing in mm
    zone_mask : optional bool ndarray - detector's cortical zone
    cortex_mask : optional bool ndarray - cortical label mask
    grow_z : float - darkness threshold (voxel allowed if z_map < grow_z)
    pial_band : (lo, hi) mm - allowed signed pial distance band
    band_mode : 'zone' (require zone_mask if given AND pial_band), 'pial_band' (ignore zone_mask), 'union' (zone_mask OR pial_band)
    max_geodesic_mm : float - geodesic distance cap along the surface from obj_mask
    thick_slice_mm : float - if max(vox) > thick_slice_mm, enforce in-plane overlap across slices
    stop_on_tube : bool - stop if grown structure becomes a vein-like tube
    shell_step_mm : float - geodesic checkpoint interval for tube stopping

    Returns
    -------
    dict with keys: mask, added_voxels, added_mm3, added_slices, stop_reasons, tube_info, max_dist_mm
    """
    obj = np.asarray(obj_mask, dtype=bool)
    if not obj.any():
        return dict(mask=obj.copy(), added_voxels=0, added_mm3=0.0, added_slices=0,
                    stop_reasons=["empty_object"], tube_info={}, max_dist_mm=0.0)

    vox = np.asarray(vox, dtype=float)
    z_arr = np.asarray(z_map, dtype=np.float32)
    psd = np.asarray(pial_sd, dtype=np.float32) if pial_sd is not None else None

    dark = np.isfinite(z_arr) & (z_arr < float(grow_z))
    if psd is not None:
        in_pial = np.isfinite(psd) & (psd >= float(pial_band[0])) & (psd <= float(pial_band[1]))
    else:
        in_pial = np.ones(obj.shape, dtype=bool)

    if zone_mask is not None:
        zn = np.asarray(zone_mask, dtype=bool)
        if band_mode == "zone":
            allowed_region = zn & in_pial
        elif band_mode == "pial_band":
            allowed_region = in_pial
        elif band_mode == "union":
            allowed_region = zn | in_pial
        else:
            raise ValueError(f"unknown band_mode: {band_mode}")
    else:
        allowed_region = in_pial

    allowed = (dark & allowed_region) | obj
    thick_rule = bool(np.max(vox) > float(thick_slice_mm))
    offs = _26_offsets(vox, thick_slice_rule=thick_rule)

    # Crop to bounding box expanded by max_geodesic_mm for speed
    coords0 = np.argwhere(obj)
    pad = np.ceil(float(max_geodesic_mm) / vox).astype(int) + 2
    lo = np.maximum(coords0.min(0) - pad, 0)
    hi = np.minimum(coords0.max(0) + pad + 1, obj.shape)
    sl = tuple(slice(a, b) for a, b in zip(lo, hi))

    obj_c = obj[sl]
    all_c = allowed[sl]
    psd_c = psd[sl] if psd is not None else None
    ctx_c = cortex_mask[sl] if cortex_mask is not None else None
    sx, sy, sz = obj_c.shape

    dist = np.full(obj_c.shape, np.inf, dtype=np.float32)
    pq = []
    for i, j, k in np.argwhere(obj_c):
        dist[i, j, k] = 0.0
        heapq.heappush(pq, (0.0, int(i), int(j), int(k)))

    # Dijkstra in geodesic shells
    next_check = float(shell_step_mm)
    last_safe_mask = obj_c.copy()
    stop_reasons = []
    tube_info = {}
    max_d = 0.0

    while pq:
        d, i, j, k = heapq.heappop(pq)
        if d > dist[i, j, k]:
            continue
        if stop_on_tube and d >= next_check:
            cur_mask = np.isfinite(dist) & (dist <= next_check)
            vein_like, tinfo = _is_tube_continuation(cur_mask, obj_c, ctx_c, psd_c, vox)
            if vein_like:
                stop_reasons.append("vein_like_continuation")
                tube_info = tinfo
                break
            last_safe_mask = cur_mask
            next_check += float(shell_step_mm)

        if d > max_d:
            max_d = d
        if d >= float(max_geodesic_mm):
            continue

        for di, dj, dk, step_mm in offs:
            ni, nj, nk = i + di, j + dj, k + dk
            if 0 <= ni < sx and 0 <= nj < sy and 0 <= nk < sz and all_c[ni, nj, nk]:
                nd = d + step_mm
                if nd <= float(max_geodesic_mm) and nd < dist[ni, nj, nk]:
                    dist[ni, nj, nk] = nd
                    heapq.heappush(pq, (nd, ni, nj, nk))

    if "vein_like_continuation" in stop_reasons:
        grown_c = last_safe_mask
    else:
        grown_c = np.isfinite(dist) & (dist <= float(max_geodesic_mm))
        if stop_on_tube:
            vein_like, tinfo = _is_tube_continuation(grown_c, obj_c, ctx_c, psd_c, vox)
            if vein_like:
                stop_reasons.append("vein_like_continuation")
                tube_info = tinfo
                grown_c = last_safe_mask
        if max_d >= float(max_geodesic_mm) - float(np.max(vox)):
            stop_reasons.append("geodesic_limit")
        else:
            stop_reasons.append("no_more_dark")

    if thick_rule and not pq:
        stop_reasons.append("thick_slice_inplane_only")

    out_mask = np.zeros(obj.shape, dtype=bool)
    out_mask[sl] = grown_c | obj_c

    added_vox = int((out_mask & ~obj).sum())
    vox_vol = float(np.prod(vox))
    orig_slices = set(np.unique(np.argwhere(obj)[:, 2]).tolist())
    new_slices = set(np.unique(np.argwhere(out_mask)[:, 2]).tolist())
    added_slices = len(new_slices - orig_slices)

    return dict(
        mask=out_mask,
        added_voxels=added_vox,
        added_mm3=round(added_vox * vox_vol, 2),
        added_slices=added_slices,
        stop_reasons=stop_reasons,
        tube_info=tube_info,
        max_dist_mm=round(float(max_d), 2),
    )


def trace_study_objects(label_vol, z_map, pial_sd, vox, zone_mask=None, cortex_mask=None, **kwargs):
    """Run trace_lesion on every object ID (>0) in label_vol. Returns dict {obj_id: trace_result}."""
    lab = np.asarray(label_vol, dtype=np.int32)
    ids = [int(i) for i in np.unique(lab) if i > 0]
    results = {}
    for oid in ids:
        results[oid] = trace_lesion(lab == oid, z_map, pial_sd, vox, zone_mask=zone_mask, cortex_mask=cortex_mask, **kwargs)
    return results
