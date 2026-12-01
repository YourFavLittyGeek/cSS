"""SYNTHETIC phantoms with a known 3-D truth for the 3D tracker (2026-12-01). Mechanism / implementation evidence only - never evidence about
real lesions. One physical object (defined in patient mm) is sampled onto native grids with any voxel size, axis order and oblique
rotation, so the same lesion can be seen through different acquisitions (equivariance tests)."""
import numpy as np
from scipy import ndimage as ndi


def _rot(deg):
    a, b, c = np.deg2rad(deg)
    Rx = np.array([[1, 0, 0], [0, np.cos(a), -np.sin(a)], [0, np.sin(a), np.cos(a)]]); Ry = np.array([[np.cos(b), 0, np.sin(b)], [0, 1, 0], [-np.sin(b), 0, np.cos(b)]])
    Rz = np.array([[np.cos(c), -np.sin(c), 0], [np.sin(c), np.cos(c), 0], [0, 0, 1]]); return Rz @ Ry @ Rx


def hash01(X, seed=0):
    """a deterministic pseudo-random value in [0, 1) per PATIENT-SPACE point (so a permuted / rotated acquisition of the same object sees the
    same noise and the same core dropout)"""
    v = np.sin(X @ np.array([12.9898, 78.233, 37.719]) + 0.618 * seed) * 43758.5453
    return v - np.floor(v)


def truth_fn(X, thick=2.0, vessel_gap=None):
    """patient-mm points (n, 3) -> (lesion bool, vessel bool, csf bool). Lesion: a curved cortical sheet (depth 0..thick below a wavy pial
    surface x = 3 sin(y / 7), |y| <= 12, |z| <= 7); vessel: a tube of radius 1 mm in the sulcal CSF, gap mm outside the surface;
    CSF: a dark sphere away from the lesion"""
    x, y, z = X[:, 0], X[:, 1], X[:, 2]; surf = 3 * np.sin(y / 7.0); depth = x - surf
    les = (depth >= 0) & (depth <= thick) & (np.abs(y) <= 12) & (np.abs(z) <= 7)
    ves = np.zeros(len(X), bool) if vessel_gap is None else (((x - (surf - vessel_gap - 1.0)) ** 2 + z ** 2 <= 1.0) & (np.abs(y) <= 16))
    csf = ((x + 8) ** 2 + (y - 12) ** 2 + z ** 2) <= 6.0
    return les, ves, csf


def phantom(vox=(0.86, 0.86, 2.0), rot_deg=(0, 0, 0), perm=(0, 1, 2), thick=2.0, vessel_gap=None, seed=0, noise=0.04, fov_mm=44.0):
    """-> dict in the shape track3d.load() returns (+ truth / vessel masks on the native grid). perm reorders the array axes (the same
    physical object stored with a different slice axis); the affine follows, so patient space is identical."""
    rng = np.random.default_rng(seed); vox = np.asarray(vox, float)
    n = np.ceil(fov_mm / vox).astype(int); R = _rot(rot_deg)
    M0 = R @ np.diag(vox); t0 = -M0 @ (n / 2.0)
    P = np.eye(3)[list(perm)]                                                    # new axis a = old axis perm[a]
    n2 = n[list(perm)]; M = M0 @ P.T; A = np.eye(4); A[:3, :3] = M; A[:3, 3] = t0
    sub = 3; off = (np.arange(sub) + 0.5) / sub - 0.5                           # partial volume: 27 sub-samples per voxel
    idx = np.indices(n2).reshape(3, -1).T.astype(float); les_f = np.zeros(len(idx)); ves_f = np.zeros(len(idx)); csf_f = np.zeros(len(idx))
    for a in off:
        for b in off:
            for c in off:
                X = (M @ (idx + [a, b, c]).T).T + t0; l, v, cs = truth_fn(X, thick, vessel_gap); les_f += l; ves_f += v; csf_f += cs
    k = sub ** 3; les_f /= k; ves_f /= k; csf_f /= k
    Xc = (M @ idx.T).T + t0
    I = 1.0 - 0.7 * np.clip(les_f + ves_f, 0, 1) - 0.35 * csf_f + noise * 2.0 * (hash01(Xc, seed) - 0.5) * np.sqrt(3)   # noise tied to patient space
    shp = tuple(int(x) for x in n2)
    I = I.reshape(shp).astype(np.float32); truth = (les_f >= 0.5).reshape(shp); vessel = (ves_f >= 0.5).reshape(shp)
    # detector-like ridge core: the central layer of the lesion with 30 % of its voxels dropped, largest piece
    X = (M @ idx.T).T + t0; depth = X[:, 0] - 3 * np.sin(X[:, 1] / 7.0)
    mid = (np.abs(depth - thick / 2) <= max(0.35 * thick, 0.6 * vox.min())).reshape(shp) & truth & (hash01(np.round(X / 1.5) * 1.5, seed + 7).reshape(shp) > 0.3)
    L, nl = ndi.label(mid, structure=ndi.generate_binary_structure(3, 1))
    core = L == (np.argmax(np.bincount(L.ravel())[1:]) + 1) if nl else mid
    # labels: cortex (1003) around the lesion depth band, CSF (24) outside the surface, WM (2) deeper
    seg = np.where(depth.reshape(shp) < 0, 24, np.where(depth.reshape(shp) <= 4.0, 1003, 2)).astype(np.int16)
    pial_sd = depth.reshape(shp).astype(np.float32) * -1.0                       # - in tissue, + in CSF (the detector's convention)
    dark = (I < 0.6) & (seg != 2)
    return dict(A=A, swi=I, shape=shp, cand=core.astype(np.int16), dark=dark, seg=seg, vessels=vessel.astype(np.uint8), pial_sd=pial_sd,
                brain=np.ones(shp, np.uint8), inputs={}, truth=truth, vessel=vessel, vox=vox, perm=perm, rot_deg=rot_deg)


def to_patient_mask(mask, A, h=0.5, lo=(-22, -22, -22), hi=(22, 22, 22)):
    """a native mask sampled on a common patient-space grid (nearest) - to compare acquisitions of the same object"""
    g = np.mgrid[lo[0]:hi[0]:h, lo[1]:hi[1]:h, lo[2]:hi[2]:h].reshape(3, -1).T; Ai = np.linalg.inv(A); v = (Ai[:3, :3] @ g.T).T + Ai[:3, 3]
    return ndi.map_coordinates(mask.astype(np.float32), v.T, order=0, mode="constant", cval=0.0) > 0.5


def dice(a, b):
    s = a.sum() + b.sum(); return float(2 * (a & b).sum() / s) if s else 1.0
