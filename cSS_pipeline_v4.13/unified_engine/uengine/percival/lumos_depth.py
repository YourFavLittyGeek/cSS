"""lumos_depth.py - LUMOS input "lumos-depth1" (FINAL JOB part L2, 2026-12-09). NEW input; earlier models and patch caches are untouched.

Why (verified in cnn.patch_maps, findings F-L1 / F-L2 / F-L5): the "lumos-swi2/3" input collapses the 8 mm along the pial normal n into a
minIP and a mean, so WHERE the dark line sits in depth (on the cortex surface, out in the CSF, down into the white matter) - the property that
separates cSS from a surface / sulcal vein - is thrown away; every patch is normalised to its own median, so the absolute darkness against
normal cortex is lost; the labels channel stored in every patch is never read.

lumos-depth1 keeps the n axis. From the same surface-aligned patch (u along x v across x n outward, 0.5 mm; uengine.imaging.patches) it makes
7 maps on the u x n plane (49 x 17):
  0  z_min_v     min over the central v band (|v| <= 1.5 mm) of z           (u x n section through the candidate)
  1  z_mean_v    mean over the same band
  2  z_min_u     v x n section: min over the central u band (|u| <= 4 mm), its 25 v rows centred in the 49 rows (rest 0)
  3  cortex      share of cortical-label voxels in the central v band         (labels channel, nearest neighbour)
  4  csf         share of CSF voxels (label 24 or unlabelled inside the brain)
  5  wm          share of white-matter / deep-nucleus voxels
  6  pial_dist   signed distance (mm / 4) to the tissue boundary along n (+ in CSF, - in tissue), from the labels
z = (SWI - local cortex reference) / scan cortical MAD: the detector's darkness scale (detect_css.py: z = (I - local cortex mean) / MAD).
The local reference here is the median of the patch's cortical-label voxels outside the object (the detector uses a 10 mm Gaussian of the
cortex; both are local cortex references); the scale is the scan's cortical MAD when given (scan_scale()), else the patch's own cortex MAD
(recorded as scale_source). The object footprint is NOT an input (blanked by construction: it is never read).
Missing labels -> maps 3-6 are 0 and the row records labels_missing; a patch without valid SWI -> None (no LUMOS input), as patch_maps."""
import json

import numpy as np

LUMOS_INPUT_DEPTH = "lumos-depth1"
DEPTH_SHAPE = (7, 49, 17)
DEPTH_CHANNELS = ["z_min_v", "z_mean_v", "z_min_u", "cortex_share", "csf_share", "wm_share", "pial_dist_div4"]
WM_DEEP = (2, 41, 7, 46, 10, 49, 11, 50, 12, 51, 13, 52, 17, 53, 18, 54, 26, 58, 28, 60, 77, 85, 251, 252, 253, 254, 255)
SPACING = 0.5
Z_CLIP = (-8.0, 4.0)


def is_cortex(L):
    return (L >= 1000) | (L == 3) | (L == 42)


def scan_scale(swi, seg):
    """the detector's cortical MAD of one scan (detect_css.py: mu = median, sd = 1.4826 MAD of the cortex intensities) -> dict(mu, sd)"""
    I = np.asarray(swi, np.float32); L = np.asarray(seg)
    c = I[is_cortex(L) & (I > 0)]
    if c.size < 100:
        return None
    hi = float(np.percentile(c, 99.5)); c = np.minimum(c, hi)
    mu = float(np.median(c)); return dict(mu=mu, sd=float(1.4826 * np.median(np.abs(c - mu)) + 1e-6), clip=hi)


def _fit(M, shape):
    out = np.zeros(shape, np.float32)
    h, w = min(M.shape[0], shape[0]), min(M.shape[1], shape[1])
    oh, ow = (shape[0] - h) // 2, (shape[1] - w) // 2; ih, iw = (M.shape[0] - h) // 2, (M.shape[1] - w) // 2
    out[oh:oh + h, ow:ow + w] = M[ih:ih + h, iw:iw + w]
    return out


def _signed_depth(T, valid):
    """per voxel: signed distance (mm) along n to the nearest tissue / non-tissue change in its (u, v) column; + outside tissue"""
    U, V, N = T.shape; D = np.zeros(T.shape, np.float32)
    n = np.arange(N)
    for i in range(U):
        for j in range(V):
            col = T[i, j]; ok = valid[i, j]
            if not ok.any():
                continue
            ch = np.where((col[1:] != col[:-1]) & ok[1:] & ok[:-1])[0]
            if not len(ch):
                D[i, j] = np.where(col, -4.0, 4.0); continue
            b = ch + 0.5
            d = np.min(np.abs(n[:, None] - b[None, :]), axis=1) * SPACING
            D[i, j] = np.where(col, -d, d)
    return D


def depth_maps(a, scale=None):
    """surface-aligned patch arrays (image_swi, valid_swi, image_labels, valid_labels, object_mask) -> (maps (7, 49, 17) float32 or None, info)"""
    swi = np.asarray(a["image_swi"], np.float32); val = np.asarray(a["valid_swi"], bool)
    info = dict(lumos_input=LUMOS_INPUT_DEPTH)
    if not val.any():
        return None, dict(info, reason="no valid SWI")
    om = np.asarray(a.get("object_mask", np.zeros(swi.shape, bool)), bool)
    L = a.get("image_labels"); VL = a.get("valid_labels")
    have_lab = L is not None and VL is not None and np.asarray(VL, bool).any()
    if have_lab:
        L = np.nan_to_num(np.asarray(L, np.float32)).astype(np.int32); VL = np.asarray(VL, bool) & val
    ctx = (is_cortex(L) & VL & ~om) if have_lab else np.zeros(swi.shape, bool)
    if scale and scale.get("clip"):
        swi = np.minimum(swi, scale["clip"])
    if ctx.sum() >= 20:
        ref = float(np.median(swi[ctx])); info["ref_source"] = "patch cortex labels"
    else:
        ref = float(np.median(swi[val & ~om])) if (val & ~om).any() else float(np.median(swi[val])); info["ref_source"] = "patch median (too few cortex voxels)"
    if scale and scale.get("sd"):
        sd = float(scale["sd"]); info["scale_source"] = "scan cortical MAD"
    else:
        base = swi[ctx] if ctx.sum() >= 20 else swi[val]
        sd = float(1.4826 * np.median(np.abs(base - np.median(base))) + 1e-6); info["scale_source"] = "patch MAD (no scan scale given)"
    z = np.clip((swi - ref) / sd, *Z_CLIP); z = np.where(val, z, np.nan)
    U, V, N = swi.shape; cv, cu = V // 2, U // 2
    bv = slice(max(0, cv - 3), cv + 4); bu = slice(max(0, cu - 8), cu + 9)
    import warnings
    with np.errstate(all="ignore"), warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        m0 = np.nan_to_num(np.nanmin(z[:, bv, :], axis=1), nan=0.0)
        m1 = np.nan_to_num(np.nanmean(z[:, bv, :], axis=1), nan=0.0)
        m2 = np.nan_to_num(np.nanmin(z[bu, :, :], axis=0), nan=0.0)
    H, Wn = DEPTH_SHAPE[1], DEPTH_SHAPE[2]
    maps = [_fit(m0 / 4.0, (H, Wn)), _fit(m1 / 4.0, (H, Wn)), _fit(m2 / 4.0, (H, Wn))]
    if have_lab:
        vb = VL[:, bv, :]; nv = np.maximum(vb.sum(1), 1)
        Lb = L[:, bv, :]
        csf = ((Lb == 24) | (Lb == 0)) & vb
        maps += [_fit((is_cortex(Lb) & vb).sum(1) / nv, (H, Wn)), _fit(csf.sum(1) / nv, (H, Wn)), _fit((np.isin(Lb, WM_DEEP) & vb).sum(1) / nv, (H, Wn))]
        T = (L > 0) & (L != 24)
        D = _signed_depth(T, VL)
        maps.append(_fit(np.median(D[:, bv, :], axis=1) / 4.0, (H, Wn)))
        info["labels_missing"] = False
    else:
        maps += [np.zeros((H, Wn), np.float32)] * 4; info["labels_missing"] = True
    M = np.stack(maps).astype(np.float32)
    info.update(ref=round(ref, 3), sd=round(sd, 3))
    return M, info


def meta_of(a):
    try:
        return json.loads(str(a.get("metadata_json"))) if a.get("metadata_json") is not None else {}
    except (TypeError, ValueError):
        return {}


AUGMENT_DEPTH_DOC = ("lumos-depth1 augmentation (training batches only): u-flip; intensity scale +-10 % on the z maps; a shift of +-1 voxel "
                     "(0.5 mm) along n of every map (label / registration jitter). No in-plane rotation (the u x n plane is not rotation-invariant).")


def augment_depth(Xb, r):
    X = np.array(Xb, np.float32, copy=True)
    for i in range(len(X)):
        if r.random() < 0.5: X[i] = X[i][:, ::-1, :]
        X[i, :3] *= float(r.uniform(0.9, 1.1))
        s = int(r.integers(-1, 2))
        if s: X[i] = np.roll(X[i], s, axis=2)
    return X
