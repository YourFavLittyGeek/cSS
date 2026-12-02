"""NOX-3D step 1 (docs/percival_app/DESIGN_3D_SHAPE_LEARNING.md, approved 2026-12-02): the four MISSING 3-D shape descriptors of a candidate's
full extent, each with a reliability state. RECORDED ONLY: nothing here is a NOX predictor, a rule or a model input. A descriptor may become
a SHADOW hypothesis only after step 2 (outline-study measurement validity: reader ICC >= 0.5, AI vs expert agreement).

All values in mm, from the physical coordinates of the voxel centres of the candidate's albus-extent mask, in the lesion's own PCA frame
(u = longest axis, v, w = across). Kind: 'line' (s2 / s1 < LINE_RATIO), 'sheet' (s3 / s2 < SHEET_RATIO), else 'compact' (a blob, or a band folded into a U - both banks
of a sulcus - which is not one surface in any single frame).
  bend_k1_inv_mm, bend_k2_inv_mm, bend_mean_inv_mm, bend_gauss   lesion CURVATURE (how strongly the lesion bends as a whole). Sheet:
        least-squares quadric w = a u^2 + b u v + c v^2 + d u + e v + f; principal curvatures = eigenvalues of [[2a, b], [b, 2c]], k1 = the
        larger in size and >= 0, k2 signed relative to k1 (k2 < 0 = saddle). Line: quadratic space curve, k1 at its middle, k2 = 0. Flat band
        0; sphere patch of radius R 1 / R twice; cylinder patch 1 / R and 0. Compact: unavailable.
  roughness_mm    SURFACE IRREGULARITY of a sheet: RMS of the residual of a smooth quartic surface w(u, v) beyond what the sheet's own
                  thickness (t = 2V/A, uniform across t: t^2 / 12) and the grid sampling across it (s^2 / 12) explain. A smooth bent band
                  reads ~0; a band with 1 mm waves of 8 mm wavelength ~0.6 mm. Sheets only; acquisition_limited when thick slices sample
                  across the sheet (their staircase adds to the residual).
  medial_area_mm2, medial_hole_frac   MEDIAL SURFACE of a sheet: footprint on the fitted quadric (cells = the voxel's projected width along u and v,
                  each weighted by the area element sqrt(1 + |grad w|^2)); hole share = holes inside the footprint (a fenestrated band).
                  A sheet folded over itself in this frame is 'unavailable (folded)'. (A medial / surface-area ratio was tried and dropped:
                  on 1-2 voxel thick sheets the mesh area is dominated by staircasing, 0.47-0.94 for the same flat band.)
  asym_skew       SHAPE ASYMMETRY: largest |skewness| of the voxel cloud along the axes that span the lesion (u, v for a sheet, u for a line,
                  all three for a blob): 0 for any symmetric shape, ~0.4-0.6 for a half-ellipsoid or a band thickening towards one end.
State per descriptor: reliable / acquisition_limited / unavailable (+ why). A direction is resolved when the object spans >= K_RESOLVED grid
samples along it (as css_morph3d). Output: review/ID_shape3d.json (version, inputs = sha of the extent file it was computed on)."""
import hashlib, json, os
import numpy as np
from scipy import ndimage as ndi

VERSION = "nox3d-shape/1.0"
K_RESOLVED = 2.2          # = css_morph3d.K_RESOLVED
LINE_RATIO = 0.3          # s2 / s1 below this: line-like
SHEET_RATIO = 0.5         # s3 / s2 below this: sheet-like; otherwise a blob
FOLD_SHARE = 0.2          # share of footprint cells whose voxels spread across > 2 x (thickness + sampling): folded
MIN_VOX = 8
DESCRIPTORS = ("bend_k1_inv_mm", "bend_k2_inv_mm", "bend_mean_inv_mm", "bend_gauss", "roughness_mm", "medial_area_mm2", 
               "medial_hole_frac", "asym_skew")


def _pca(P):
    c = P.mean(0); Q = P - c; w, V = np.linalg.eigh(np.cov(Q.T) if len(P) > 3 else np.eye(3))
    o = np.argsort(w)[::-1]; return c, np.sqrt(np.maximum(w[o], 0)), V[:, o]


def _width(axis, vox):
    """sampling width along a unit direction = the voxel's extent projected on it"""
    return float(np.sum(np.abs(axis) * vox))


def _area(mask, vox):
    from skimage import measure
    v, f, _, _ = measure.marching_cubes(np.pad(mask, 1).astype(np.float32), 0.5, spacing=tuple(float(x) for x in vox))
    return float(0.5 * np.linalg.norm(np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]]), axis=1).sum())


def _kind(sd):
    return "line" if sd[1] < LINE_RATIO * sd[0] else ("sheet" if sd[2] < SHEET_RATIO * sd[1] else "compact")


def quadric(Q):
    u, v, w = Q[:, 0], Q[:, 1], Q[:, 2]; A = np.stack([u ** 2, u * v, v ** 2, u, v, np.ones_like(u)], 1)
    a = np.linalg.lstsq(A, w, rcond=None)[0]; return a, w - A @ a


def quartic_residual(Q):
    u, v = Q[:, 0] / max(float(np.ptp(Q[:, 0])), 1e-6), Q[:, 1] / max(float(np.ptp(Q[:, 1])), 1e-6)
    A = np.stack([u ** i * v ** j for i in range(5) for j in range(5 - i)], 1)
    return Q[:, 2] - A @ np.linalg.lstsq(A, Q[:, 2], rcond=None)[0]


def bending(Q, kind):
    """principal bending curvatures (1/mm) in the PCA frame Q (N x 3)"""
    u = Q[:, 0]
    if kind == "line":
        A = np.stack([u ** 2, u, np.ones_like(u)], 1); a = np.linalg.lstsq(A, Q[:, 1:], rcond=None)[0]; sl = a[1]
        return float(2 * np.linalg.norm(a[0]) / (1 + float(sl @ sl)) ** 1.5), 0.0
    a, _ = quadric(Q); ev = np.linalg.eigvalsh(np.array([[2 * a[0], a[1]], [a[1], 2 * a[2]]])); ev = ev[np.argsort(-np.abs(ev))]
    sg = 1.0 if ev[0] >= 0 else -1.0; return float(abs(ev[0])), float(ev[1] * sg)


def skew_asym(Q, kind):
    axes = [0] if kind == "line" else ([0, 1] if kind == "sheet" else [0, 1, 2]); out = 0.0
    for k in axes:
        s = float(np.std(Q[:, k]))
        if s > 1e-6: out = max(out, abs(float(np.mean((Q[:, k] - Q[:, k].mean()) ** 3))) / s ** 3)
    return out


def describe(mask, vox):
    """{descriptor: value, 'state': {...}, 'why': {...}, 'kind', 'samples', 'version'} for ONE object mask (crop)"""
    vox = np.asarray(vox, float); idx = np.argwhere(mask); out = {d: None for d in DESCRIPTORS}
    st = {d: "unavailable" for d in DESCRIPTORS}; why = {d: f"fewer than {MIN_VOX} voxels" for d in DESCRIPTORS}
    out.update(state=st, why=why, kind=None, samples=None, version=VERSION)
    if len(idx) < MIN_VOX: return out
    P = idx * vox; c, sd, V = _pca(P); Q = (P - c) @ V; kind = _kind(sd); out["kind"] = kind
    wid = [_width(V[:, a], vox) for a in range(3)]; k = [float(np.ptp(Q[:, a])) / max(wid[a], 1e-6) + 1.0 for a in range(3)]
    out["samples"] = [round(x, 2) for x in k]
    def put(names, val, state, reason=""):
        for n_, v_ in zip(names, val):
            out[n_] = None if v_ is None else round(float(v_), 5); st[n_] = state; why[n_] = reason
    B = ("bend_k1_inv_mm", "bend_k2_inv_mm", "bend_mean_inv_mm", "bend_gauss")
    # curvature
    if kind == "compact": put(B, [None] * 4, "unavailable", "compact (blob or U-fold): no single surface or axis to bend")
    else:
        k1, k2 = bending(Q, kind); need = [0] if kind == "line" else [0, 1]; bad = [a for a in need if k[a] < 2 * K_RESOLVED]
        put(B, [k1, k2, (abs(k1) + abs(k2)) / 2, k1 * k2], "acquisition_limited" if bad else "reliable",
            f"spans < {2 * K_RESOLVED} samples along principal axis {bad}" if bad else "")
    # asymmetry
    put(["asym_skew"], [skew_asym(Q, kind)], "acquisition_limited" if k[0] < K_RESOLVED else "reliable",
        "spans < 2.2 samples along the main axis" if k[0] < K_RESOLVED else "")
    M = ("roughness_mm", "medial_area_mm2", "medial_hole_frac")
    if kind != "sheet":
        put(M, [None] * 4, "unavailable", f"{kind}: sheet descriptors only"); return out
    # sheet: thickness, sampling across, roughness, medial surface
    try: A_ = _area(mask, vox)
    except Exception: A_ = None
    t = 2 * len(idx) * float(np.prod(vox)) / A_ if A_ else float(min(vox))
    a, res = quadric(Q); ws = wid[2]
    gu = 2 * a[0] * Q[:, 0] + a[1] * Q[:, 1] + a[3]; gv = a[1] * Q[:, 0] + 2 * a[2] * Q[:, 1] + a[4]
    rn = quartic_residual(Q) / np.sqrt(1 + gu ** 2 + gv ** 2)                 # residual along the surface normal, not along w
    rough = float(np.sqrt(max(float(np.mean(rn ** 2)) - (t ** 2 + ws ** 2) / 12.0, 0.0)))
    thin_lim = ws > 1.5 * float(min(vox[0], vox[1]))
    put(["roughness_mm"], [rough], "acquisition_limited" if thin_lim else "reliable",
        "the sheet is sampled by thick slices across its thickness: slice staircasing adds to the residual" if thin_lim else "")
    hu, hv = wid[0], wid[1]                                                   # cell = the voxel's projected width: no sampling gaps on any grid
    iu = np.round((Q[:, 0] - Q[:, 0].min()) / hu).astype(int); iv = np.round((Q[:, 1] - Q[:, 1].min()) / hv).astype(int)
    G = np.zeros((iu.max() + 1, iv.max() + 1), bool); G[iu, iv] = True
    cell = iu * (iv.max() + 1) + iv; o = np.argsort(cell); cs = cell[o]; wsr = res[o]; brk = np.flatnonzero(np.diff(cs)) + 1
    spread = np.array([np.ptp(g) for g in np.split(wsr, brk)]) if len(cs) else np.zeros(0)
    if len(spread) and float(np.mean(spread > 2 * (t + ws))) > FOLD_SHARE:
        put(M[1:], [None] * 3, "unavailable", "folded in its own frame (U-shape / both banks): no single medial surface"); return out
    uu = np.arange(G.shape[0]) * hu + Q[:, 0].min(); vv = np.arange(G.shape[1]) * hv + Q[:, 1].min(); U_, V_ = np.meshgrid(uu, vv, indexing="ij")
    el = np.sqrt(1 + (2 * a[0] * U_ + a[1] * V_ + a[3]) ** 2 + (a[1] * U_ + 2 * a[2] * V_ + a[4]) ** 2)
    marea = float((el * G).sum()) * hu * hv; filled = ndi.binary_fill_holes(G)
    holes = float((filled & ~G).sum()) / max(float(filled.sum()), 1.0)
    put(M[1:], [marea, holes], "acquisition_limited" if thin_lim else "reliable",
        "thick slices sample across the sheet: parts of a thin band fall between slices" if thin_lim else "")
    return out


def describe_labels(lab, vox):
    """{object id: describe(...)} for every object of a label image (cropped per object)"""
    res = {}
    for i, sl in enumerate(ndi.find_objects(lab), 1):
        if sl is None: continue
        res[i] = describe(lab[sl] == i, vox)
    return res


def _sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""): h.update(b)
    return h.hexdigest()[:16]


def run(base, sid, write=True):
    """descriptors of every candidate's CURRENT albus extent -> review/ID_shape3d.json; None when there is no current extent"""
    import nibabel as nib
    from . import refine as RF
    rec = RF.current(base, sid)
    if not rec: return None
    xp = rec["path"]; img = nib.load(xp); lab = np.asarray(img.dataobj).astype(np.int32)
    out = dict(version=VERSION, study=sid, extent_version=rec.get("version"), inputs=dict(extent=_sha(xp)),
               measures={str(k): v for k, v in describe_labels(lab, img.header.get_zooms()[:3]).items()})
    if write:
        p = os.path.join(base, "review", f"{sid}_shape3d.json")
        with open(p + ".tmp", "w") as f: json.dump(out, f, indent=1)
        os.replace(p + ".tmp", p)
    return out


def current(base, sid):
    """the stored record if it belongs to the current extent and this version, else None"""
    p = os.path.join(base, "review", f"{sid}_shape3d.json")
    try:
        from . import refine as RF
        rec = json.load(open(p)); ex = RF.current(base, sid)
        if not ex or rec.get("version") != VERSION or rec.get("inputs", {}).get("extent") != _sha(ex["path"]): return None
        return rec
    except Exception:
        return None
