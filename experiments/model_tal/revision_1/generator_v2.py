"""Independent synthetic generator v2 (written separately from synthetic_data/generator.py; shares no code).

Purpose: falsification.  Gains that only hold on generator v1 are suspected to be generator artefacts.
Differences from v1 (deliberate):
  * geometry: convex gyral crown (sphere, R 18-60 mm) cut by a sulcal CSF cleft (width 1-4 mm) instead of a sinusoid
  * cSS: lines BOTH banks of the cleft (tram-track) or one bank, curved with the crown; label positive
  * vessels: tortuous polylines (6 random-walk nodes) in the CSF/cleft
  * microbleeds: ellipsoids (axis ratio up to 1.6); calcification-like clusters (3-5 tiny very dark spheres)
  * dural / sinus plate: thick dark plate far in CSF (an "other hypointense structure")
  * artifact: dipole-pattern susceptibility field |3cos^2(theta)-1| / r^3 from a source outside the patch
  * ambiguous: very faint thin cSS-like sheet, label = -1 (excluded from training, reported separately)
  * intensities CSF 1.05 / GM 1.0 / WM 0.88, bias up to 0.25, noise = non-central chi (4 coils) x g-factor map
  * fine grid 0.4 mm; voxel grids (0.4,0.4,1.2) (0.8,0.8,0.8) (0.4,0.4,2.0) (0.8,0.8,1.6); shift: (0.8,0.8,2.4)
  * cSS prevalence ~12 %
"""
from __future__ import annotations
import numpy as np
from scipy.ndimage import gaussian_filter

H = 0.4
N = 80                      # 32 mm
_ax = (np.arange(N) + 0.5) * H - N * H / 2
_G = np.stack(np.meshgrid(_ax, _ax, _ax, indexing="ij"), -1)
CLASSES_V2 = ["css", "vessel_tortuous", "microbleed", "calcification", "dural_plate", "dipole_artifact",
              "partial_volume", "ambiguous", "noise"]
MIX_V2 = dict(css=.12, vessel_tortuous=.24, microbleed=.14, calcification=.08, dural_plate=.08, dipole_artifact=.08,
              partial_volume=.12, ambiguous=.06, noise=.08)
GRIDS = [(0.4, 0.4, 1.2), (0.8, 0.8, 0.8), (0.4, 0.4, 2.0), (0.8, 0.8, 1.6)]


def _u(v):
    v = np.asarray(v, float); return v / np.linalg.norm(v)


def _sig(x, e=0.2):
    return 1 / (1 + np.exp(np.clip(x / e, -50, 50)))


def anatomy(rng):
    """Signed distance s (+ CSF, - tissue) of a sphere crown cut by a cleft."""
    up = _u(rng.normal(size=3)); R = rng.uniform(18, 60)
    c0 = -up * (R - rng.uniform(-1, 3))           # crown surface passes near the patch centre
    crown = np.linalg.norm(_G - c0, axis=-1) - R  # + outside sphere (CSF)
    cn = _u(np.cross(up, rng.normal(size=3)))     # cleft normal (tangent to crown)
    off = rng.uniform(-6, 6); w = rng.uniform(1.0, 4.0)
    cleft = w / 2 - np.abs(_G @ cn - off)         # + inside the cleft (CSF)
    s = np.maximum(crown, cleft)                  # CSF if outside sphere OR inside cleft
    return s, dict(up=up, cn=cn, off=off, w=w, R=R)


def _poly_dist(P, nodes):
    d = np.full(P.shape[:-1], np.inf)
    for a, b in zip(nodes[:-1], nodes[1:]):
        ab = b - a; t = np.clip(((P - a) @ ab) / (ab @ ab), 0, 1)
        d = np.minimum(d, np.linalg.norm(P - a - t[..., None] * ab, axis=-1))
    return d


def render_v2(rng, cls, grid, noise=0.05, blur=0.3, gain=1.0, bias=0.1):
    s, A = anatomy(rng)
    tissue = 0.88 + 0.12 * _sig(-(s + 2.5), 0.4) + 0.05 * _sig(-s, 0.25)   # WM .88, GM 1.0, CSF 1.05
    m = np.zeros(s.shape); y = int(cls == "css"); depth = 0.0; p = {}
    if cls in ("css", "ambiguous", "partial_volume"):
        if cls == "css":
            t, depth, w0 = rng.uniform(0.6, 2.2), rng.uniform(0.3, 0.9), rng.uniform(-0.6, 0.4)
        elif cls == "ambiguous":
            t, depth, w0 = rng.uniform(0.4, 0.9), rng.uniform(0.10, 0.22), rng.uniform(-0.3, 0.3); y = -1
        else:
            t, depth, w0 = rng.uniform(0.5, 1.2), rng.uniform(0.10, 0.35), rng.uniform(0.5, 1.5)
        ext = rng.uniform(6, 22)
        band = np.abs(s - w0) - t / 2
        region = np.linalg.norm(_G - _u(rng.normal(size=3)) * rng.uniform(0, 3), axis=-1) - ext
        if cls == "css" and rng.random() < 0.5:   # restrict to the cleft banks (tram-track)
            region = np.maximum(region, np.abs(_G @ A["cn"] - A["off"]) - A["w"] / 2 - 2.5)
        m = _sig(np.maximum(band, region), 0.2); p = dict(t=t, depth=depth, ext=ext)
    elif cls == "vessel_tortuous":
        r, depth = rng.uniform(0.35, 1.3), rng.uniform(0.3, 0.9)
        node = rng.normal(0, 2, 3); nodes = [node]
        step = _u(rng.normal(size=3))
        for _ in range(6):
            step = _u(step + rng.normal(0, 0.6, 3)); node = node + step * rng.uniform(3, 6); nodes.append(node)
        nodes = np.array(nodes) - np.mean(nodes, 0)
        m = _sig(_poly_dist(_G, nodes) - r, 0.2) * _sig(-(s - 0.0) - 0.5 + 2.0, 1.0)  # mostly in CSF / superficial
        p = dict(r=r, depth=depth)
    elif cls == "microbleed":
        ax = rng.uniform(0.8, 2.6) * np.array([1, rng.uniform(1, 1.6), rng.uniform(1, 1.6)]); depth = rng.uniform(0.6, 0.97)
        Rm = np.linalg.qr(rng.normal(size=(3, 3)))[0]
        c = -A["up"] * rng.uniform(0.5, 3.5)
        m = _sig(np.linalg.norm(((_G - c) @ Rm) / ax, axis=-1) - 1, 0.15); p = dict(ax=ax.tolist(), depth=depth)
    elif cls == "calcification":
        depth = rng.uniform(0.7, 0.97)
        for _ in range(rng.integers(3, 6)):
            c = rng.normal(0, 1.5, 3); m = np.maximum(m, _sig(np.linalg.norm(_G - c, axis=-1) - rng.uniform(0.4, 0.9), 0.1))
        p = dict(depth=depth)
    elif cls == "dural_plate":
        depth = rng.uniform(0.5, 0.9); th = rng.uniform(2, 4)
        h = (_G @ A["up"]) - rng.uniform(4, 7)
        m = _sig(np.abs(h) - th / 2, 0.3) * _sig(np.abs(_G @ _u(np.cross(A["up"], A["cn"]))) - rng.uniform(8, 14), 1.0)
        p = dict(depth=depth, th=th)
    elif cls == "dipole_artifact":
        depth = rng.uniform(0.25, 0.6)
        src = _u(rng.normal(size=3)) * rng.uniform(20, 26)
        q = _G - src; r = np.linalg.norm(q, axis=-1); ct = (q @ _u(rng.normal(size=3))) / r
        f = np.abs(3 * ct ** 2 - 1) / r ** 3; m = np.clip(f / np.percentile(f, 99.5), 0, 1)
        p = dict(depth=depth)
    img = tissue * (1 - np.clip(depth, 0, 0.97) * m)
    if blur > 0:
        img = gaussian_filter(img, blur / H)
    g = _u(rng.normal(size=3)); img = img * (1 + bias * np.sin(_G @ g / 15))
    f = [int(round(x / H)) for x in grid]
    n = [N // k for k in f]

    def blk(a):
        a = a[: n[0] * f[0], : n[1] * f[1], : n[2] * f[2]]
        return a.reshape(n[0], f[0], n[1], f[1], n[2], f[2]).mean(axis=(1, 3, 5))
    im, ss = blk(img), blk(s)
    gmap = 1 + 0.5 * gaussian_filter(rng.random(im.shape), 3) ** 2 * 4          # g-factor map
    coils = 4; sig = noise * gmap / np.sqrt(coils)
    acc = sum((im / np.sqrt(coils) + rng.normal(0, 1, im.shape) * sig) ** 2 +
              (rng.normal(0, 1, im.shape) * sig) ** 2 for _ in range(coils))
    im = np.sqrt(acc) * gain
    return im.astype(np.float32), tuple(grid), ss.astype(np.float32), dict(cls=cls, y=y, **p)


def plans_v2(n_patients, seed, grids=None, noise=(0.03, 0.09), mix=None):
    rng = np.random.default_rng(seed); mix = mix or MIX_V2
    names, pr = list(mix), np.array(list(mix.values())); pr = pr / pr.sum()
    grids = grids or GRIDS
    out = []
    for i in range(n_patients):
        out.append(dict(pid=f"V{seed}-{i:04d}", grid=grids[rng.integers(len(grids))],
                        noise=float(rng.uniform(*noise)), blur=float(rng.uniform(0.1, 0.6)),
                        gain=float(rng.uniform(0.5, 2.0)), bias=float(rng.uniform(0, 0.25)),
                        classes=list(rng.choice(names, size=int(rng.integers(7, 13)), p=pr)),
                        seg_fail=bool(rng.random() < 0.04), surf_err=float(rng.uniform(0, 1.5)),
                        seed=int(rng.integers(2**31))))
    return out
