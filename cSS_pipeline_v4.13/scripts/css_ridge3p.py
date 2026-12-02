"""Orientation-fair ridge for candidate generation (ALBUS detection audit finding 1, 2026-12-02). OPT-IN: CSS_RIDGE3P=1.

The production ridge is skimage Sato on each AXIAL slice. A dark band lying parallel to the slices (vertex, superior convexity, tentorial
surface) is a plate inside one axial slice, not a line, and gets no ridge response -> no strong seed -> never a candidate
([SYN] 0.5x0.5x2 mm: ridge pass 0 at <= 15 deg tilt; 3 mm slices: 0 at 30 deg).

Fix (kept deliberately small so every production seed survives): the same 2-D ridge measured in the CORONAL and SAGITTAL planes, where
such a band is a line again. It is used only where the local pial surface is flat to the slices (|pial normal . z| >= FLAT_COS, i.e. the
surface is tilted < 45 deg from the axial plane); everywhere else the axial ridge decides exactly as before. Each plane has its own
study-wide percentile threshold (the same 85th / 80th percentiles as the axial ridge, over the same search shell), so "top 15 % of the
ridge response" means the same thing in every plane. Ridge pass = axial pass OR (flat surface AND coronal / sagittal pass): a superset of
the production seeds.

The in-plane ridge for coronal / sagittal is a mm-scaled 2-D Hessian (Gaussian derivatives with sigma = s_mm / voxel size per axis, floor
0.5 voxel, scale-normalised by s_mm^2); response = largest eigenvalue if positive (dark line = intensity minimum = positive curvature
across it), max over the detector's Sato scales. skimage.sato assumes square pixels, which coronal / sagittal planes of 0.9 x 3 mm
voxels are not. The axial ridge is NOT recomputed here: detect_css keeps its own skimage result."""
import numpy as np
from scipy import ndimage as ndi

FLAT_COS = float(np.cos(np.deg2rad(45.0)))     # |n_z| >= cos 45 deg -> surface within 45 deg of the axial plane
VERSION = "ridge3p/1.0"


def plane_ridge(If, vox, sigmas_mm, normal_axis):
    """2-D dark-ridge response in the planes perpendicular to array axis `normal_axis` (1 = coronal planes x-z, 0 = sagittal y-z),
    computed for the whole volume at once (sigma 0 along the plane normal = each plane filtered on its own)."""
    vox = np.asarray(vox, float); a, b = [k for k in range(3) if k != normal_axis]
    img = np.ascontiguousarray(If, dtype=np.float32); out = np.zeros(img.shape, np.float32)
    for s_mm in sigmas_mm:
        sg = [0.0, 0.0, 0.0]; sg[a] = max(0.5, s_mm / vox[a]); sg[b] = max(0.5, s_mm / vox[b])
        def d(o):
            order = [0, 0, 0]
            for k in o: order[k] += 1
            return ndi.gaussian_filter(img, sg, order=order) / float(np.prod([vox[k] for k in o])) * s_mm ** 2
        haa, hbb, hab = d((a, a)), d((b, b)), d((a, b))
        tr = 0.5 * (haa + hbb); det = np.sqrt(np.maximum(0.25 * (haa - hbb) ** 2 + hab ** 2, 0))
        lmax = tr + det                                  # larger eigenvalue of the 2x2 Hessian
        np.maximum(out, np.maximum(lmax, 0), out=out)
        del haa, hbb, hab, tr, det, lmax
    return out


def flat_surface(normal_z):
    """voxels whose pial surface lies within 45 deg of the axial plane"""
    return np.abs(normal_z) >= FLAT_COS


def ridge_pass(R_ax, If, vox, sigmas_mm, shell, normal_z, pct_hi, pct_lo):
    """returns (pass_hi, pass_lo, stats). pass_* = axial ridge above its percentile, OR (flat surface AND coronal or sagittal ridge above
    that plane's own percentile). Percentiles over `shell`, as in detect_css."""
    r_hi = np.percentile(R_ax[shell], pct_hi); r_lo = np.percentile(R_ax[shell], pct_lo)
    hi = R_ax > r_hi; lo = R_ax > r_lo; flat = flat_surface(normal_z); st = dict(version=VERSION, flat_cos=round(FLAT_COS, 4))
    add_hi = np.zeros(R_ax.shape, bool); add_lo = np.zeros(R_ax.shape, bool)
    for name, ax in (("coronal", 1), ("sagittal", 0)):
        P = plane_ridge(If, vox, sigmas_mm, ax)
        p_hi = float(np.percentile(P[shell], pct_hi)); p_lo = float(np.percentile(P[shell], pct_lo))
        add_hi |= flat & (P > p_hi); add_lo |= flat & (P > p_lo); st[f"{name}_hi"] = round(p_hi, 4); st[f"{name}_lo"] = round(p_lo, 4)
        del P
    st["flat_shell_frac"] = round(float(flat[shell].mean()), 4) if shell.any() else 0.0
    st["added_hi_shell_frac"] = round(float((add_hi & ~hi)[shell].mean()), 4) if shell.any() else 0.0
    st["added_lo_shell_frac"] = round(float((add_lo & ~lo)[shell].mean()), 4) if shell.any() else 0.0
    return hi | add_hi, lo | add_lo, st
