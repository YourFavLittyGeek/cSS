"""Independent synthetic generator v3 (no code shared with v1 / v2).

Anatomy  : folded pial surface = level set of a smooth Gaussian random field (GRF) height map, cortical thickness
           varying in space (1.5-4 mm), CSF/GM/WM with depth-dependent GM signal gradient.
cSS      : multifocal BEADED deposits (chains of short sheet segments) hugging the pial surface.
Mimics   : beaded vessel, microbleed cluster, Gibbs band (ringing parallel to the pial interface), sulcal-fundus dark
           anatomy (normal structure), venous-sinus edge, partial-volume sheet, ambiguous (y=-1), noise.
Acquisition: k-space truncation (Gibbs) or Gaussian PSF, anisotropic voxels on a 0.3 mm fine grid
           (grids include unseen 0.6 / 0.9 / 2.7 mm sizes), Rician noise, optional motion ghost along phase axis.
Examinations: patient status Z~Bern(0.4); positives have 1-5 cSS foci spatially clustered on a hemisphere sphere;
           mimic count independent of Z; low SNR adds spurious noise candidates (confounder).
"""
from __future__ import annotations
import numpy as np
from numpy.fft import fftn, ifftn, fftfreq
from scipy.ndimage import gaussian_filter, map_coordinates

H = 0.3
N = 100                         # 30 mm
_ax = (np.arange(N) + 0.5) * H - N * H / 2
_P = np.stack(np.meshgrid(_ax, _ax, _ax, indexing="ij"), -1)
GRIDS_V3 = [(0.6, 0.6, 0.6), (0.6, 0.6, 1.8), (0.3, 0.3, 1.5), (0.9, 0.9, 1.8), (0.6, 0.6, 1.2)]
MIMICS_V3 = ["vessel_beaded", "microbleed_cluster", "gibbs_band", "fundus_dark", "sinus_edge", "partial_volume", "noise"]


def _unit(v):
    v = np.asarray(v, float); return v / np.linalg.norm(v)


def _s(x, e=0.15):
    return 0.5 * (1 - np.tanh(x / (2 * e)))      # smooth step, 1 inside (x<0)


def grf2(rng, n=64, ell=8.0, amp=3.0):
    """2-D Gaussian random field height map on a 30 mm square (spectral synthesis)."""
    k = fftfreq(n, d=30.0 / n)
    KX, KY = np.meshgrid(k, k, indexing="ij")
    spec = np.exp(-(KX ** 2 + KY ** 2) * (np.pi * ell) ** 2 / 2)
    f = np.real(np.fft.ifft2(np.fft.fft2(rng.normal(size=(n, n))) * spec))
    return amp * f / (f.std() + 1e-9)


def anatomy(rng):
    up = _unit(rng.normal(size=3)); e1 = _unit(np.cross(up, rng.normal(size=3))); e2 = np.cross(up, e1)
    hmap = grf2(rng, ell=rng.uniform(5, 10), amp=rng.uniform(1.5, 4.0))
    thick = 1.5 + 2.5 * (0.5 + 0.5 * np.tanh(grf2(rng, ell=10, amp=1.0)))       # 1.5..4 mm
    u, v, w = _P @ e1, _P @ e2, _P @ up
    gu = np.clip((u + 15) / 30 * 63, 0, 63); gv = np.clip((v + 15) / 30 * 63, 0, 63)
    h = map_coordinates(hmap, [gu.ravel(), gv.ravel()], order=1).reshape(u.shape)
    th = map_coordinates(thick, [gu.ravel(), gv.ravel()], order=1).reshape(u.shape)
    s = w - h                       # + CSF, - tissue (approx. signed distance for gentle folds)
    gm_grad = rng.uniform(-0.04, 0.04)                                    # GM signal drifts with depth
    img = np.where(s > 0, 1.08, np.where(s > -th, 1.0 + gm_grad * (s / th), 0.86))
    img = gaussian_filter(img, 0.5)
    return img, s, th, dict(up=up, e1=e1, e2=e2)


def _seg_dist(P, a, b):
    ab = b - a; t = np.clip(((P - a) @ ab) / (ab @ ab), 0, 1)
    return np.linalg.norm(P - a - t[..., None] * ab, axis=-1)


def lesion(rng, cls, s, th, A):
    m = np.zeros(s.shape); depth = 0.0; y = 0; p = {}
    tang = _unit(A["e1"] * np.cos(rng.uniform(0, 6.3)) + A["e2"] * np.sin(rng.uniform(0, 6.3)))
    if cls in ("css", "ambiguous"):
        y = 1 if cls == "css" else -1
        nb = rng.integers(2, 6); L = rng.uniform(2.5, 6); W = rng.uniform(2, 6)
        t = rng.uniform(0.6, 1.8) if y == 1 else rng.uniform(0.3, 0.7)
        depth = rng.uniform(0.3, 0.9) if y == 1 else rng.uniform(0.08, 0.18)
        side = np.cross(A["up"], tang)
        start = -tang * (nb - 1) * L * 0.6
        for b in range(nb):
            c = start + tang * b * L * 1.2 + side * rng.normal(0, 1.0)
            loc = np.maximum(np.abs((_P - c) @ tang) - L / 2, np.abs((_P - c) @ side) - W / 2)
            m = np.maximum(m, _s(np.maximum(np.abs(s - rng.uniform(-0.4, 0.3)) - t / 2, loc)))
        p = dict(nb=int(nb), t=t, depth=depth)
    elif cls == "vessel_beaded":
        r = rng.uniform(0.4, 1.1); depth = rng.uniform(0.35, 0.9)
        pts = [rng.normal(0, 1.5, 3)]; d = tang
        for _ in range(5):
            d = _unit(d + rng.normal(0, 0.5, 3)); pts.append(pts[-1] + d * rng.uniform(3, 5))
        pts = np.array(pts) - np.mean(pts, 0)
        dist = np.min([_seg_dist(_P, a, b) for a, b in zip(pts[:-1], pts[1:])], axis=0)
        bead = 1 + 0.35 * np.sin(np.linalg.norm(_P, axis=-1) * rng.uniform(1.5, 3))
        m = _s(dist - r * bead) * _s(-(s + 1.0), 1.0); p = dict(r=r, depth=depth)
    elif cls == "microbleed_cluster":
        depth = rng.uniform(0.6, 0.95)
        for _ in range(rng.integers(1, 4)):
            c = -A["up"] * rng.uniform(1, 4) + rng.normal(0, 2, 3)
            m = np.maximum(m, _s(np.linalg.norm(_P - c, axis=-1) - rng.uniform(0.8, 2.2), 0.3))
        p = dict(depth=depth)
    elif cls == "gibbs_band":
        # ringing band: oscillating sheet just inside tissue, parallel to the surface, spatially extended
        depth = rng.uniform(0.08, 0.25); k = rng.uniform(1.2, 2.2)
        m = np.clip(np.cos(k * (s + rng.uniform(0.3, 1.2)) * np.pi) * _s(np.abs(s + 1) - 2.5, 0.5), 0, 1)
        m *= _s(np.linalg.norm(_P, axis=-1) - rng.uniform(8, 13), 1.0); p = dict(depth=depth)
    elif cls == "fundus_dark":
        # deep sulcal fundus: CSF pocket tip + slightly darker GM -> normal anatomy that looks dark
        depth = rng.uniform(0.15, 0.35)
        c = -A["up"] * rng.uniform(0, 1.5)
        m = _s(np.linalg.norm((_P - c) * np.array([1, 1, 1.0]), axis=-1) - rng.uniform(2, 4), 0.6) * _s(np.abs(s) - 1.2, 0.4)
        p = dict(depth=depth)
    elif cls == "sinus_edge":
        depth = rng.uniform(0.5, 0.9)
        off = rng.uniform(5, 9)
        m = _s(np.abs(s - off) - rng.uniform(1.5, 3), 0.4); p = dict(depth=depth)
    elif cls == "partial_volume":
        depth = rng.uniform(0.1, 0.3); t = rng.uniform(0.5, 1.2)
        loc = np.linalg.norm(_P - tang * rng.uniform(-3, 3), axis=-1) - rng.uniform(6, 14)
        m = _s(np.maximum(np.abs(s - rng.uniform(0.6, 1.6)) - t / 2, loc)); p = dict(depth=depth)
    elif cls == "noise":
        pass
    return m, depth, y, p


def acquire(rng, img, grid, noise, psf="gauss", blur=0.3, ghost=0.0, gain=1.0):
    if psf == "gibbs":
        # k-space truncation to the target resolution (sinc PSF -> ringing), applied on the fine grid
        F = fftn(img); k = [fftfreq(N, d=H) for _ in range(3)]
        K = np.meshgrid(*k, indexing="ij")
        mask = np.ones_like(img, bool)
        for ax in range(3):
            mask &= np.abs(K[ax]) <= 0.5 / grid[ax]
        img = np.real(ifftn(F * mask))
    if blur > 0:
        img = gaussian_filter(img, blur / H)
    f = [int(round(g / H)) for g in grid]; n = [N // q for q in f]
    a = img[: n[0] * f[0], : n[1] * f[1], : n[2] * f[2]].reshape(n[0], f[0], n[1], f[1], n[2], f[2]).mean(axis=(1, 3, 5))
    if ghost > 0:
        a = a + ghost * np.roll(a, a.shape[1] // 2, axis=1)                    # N/2 ghost along phase axis
    a = np.sqrt((a + rng.normal(0, noise, a.shape)) ** 2 + rng.normal(0, noise, a.shape) ** 2) * gain
    return a.astype(np.float32), tuple(grid)


def surface_on_grid(s, grid):
    f = [int(round(g / H)) for g in grid]; n = [N // q for q in f]
    return s[: n[0] * f[0], : n[1] * f[1], : n[2] * f[2]].reshape(n[0], f[0], n[1], f[1], n[2], f[2]).mean(axis=(1, 3, 5)).astype(np.float32)


def render_v3(rng, cls, acq):
    base, s, th, A = anatomy(rng)
    m, depth, y, p = lesion(rng, cls, s, th, A)
    img = base * (1 - np.clip(depth, 0, 0.97) * m)
    im, sp = acquire(rng, img, acq["grid"], acq["noise"], acq.get("psf", "gauss"), acq.get("blur", 0.3),
                     acq.get("ghost", 0.0), acq.get("gain", 1.0))
    return im, sp, surface_on_grid(s, acq["grid"]), dict(cls=cls, y=y, **p)


def exam_plans(n_exams, seed, acq_sampler, p_pos=0.4, max_mimics=(5, 11)):
    """Examination-level structure.  Each exam: status Z, cSS foci clustered on a unit hemisphere, mimics uniform."""
    rng = np.random.default_rng(seed); plans = []
    for i in range(n_exams):
        acq = acq_sampler(rng)
        z = bool(rng.random() < p_pos)
        cands = []
        if z:
            centre = _unit(rng.normal(size=3) * np.array([1, 1, 0.3]) + np.array([0, 0, 0.8]))
            for _ in range(rng.integers(1, 6)):
                cands.append(("css", _unit(centre + rng.normal(0, 0.18, 3))))
        nm = rng.integers(*max_mimics) + (rng.integers(2, 5) if acq["noise"] > 0.09 else 0)   # confounder
        names = rng.choice(MIMICS_V3 + ["ambiguous"], size=nm, p=[.24, .14, .10, .12, .08, .12, .14, .06])
        for c in names:
            cands.append((str(c), _unit(rng.normal(size=3) * np.array([1, 1, 0.3]) + np.array([0, 0, 0.8]))))
        plans.append(dict(pid=f"X{seed}-{i:04d}", z=z, acq=acq, cands=[(c, loc.tolist()) for c, loc in cands],
                          seg_fail=bool(rng.random() < 0.03), surf_err=float(rng.uniform(0, 1.2)),
                          seed=int(rng.integers(2 ** 31))))
    return plans


def sampler_standard(rng):
    return dict(grid=GRIDS_V3[rng.integers(len(GRIDS_V3))], noise=float(rng.uniform(0.03, 0.09)),
                psf=["gauss", "gibbs"][rng.integers(2)], blur=float(rng.uniform(0.1, 0.5)), ghost=0.0,
                gain=float(rng.uniform(0.6, 1.8)))


def sampler_fixed(**kw):
    def f(rng):
        a = sampler_standard(rng); a.update(kw); return a
    return f
