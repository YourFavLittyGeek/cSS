"""Model TAL - Stage A synthetic candidate phantoms (research only, not patient data).

Each candidate is a 3-D patch rendered on a fine 0.5 mm isotropic grid in physical (mm) coordinates and then
block-averaged to the scanner grid (true partial volume, anisotropic voxels).  Ground truth is known by
construction.  Labels: Y=1 only for the cSS-like class; every mimic is Y=0 with its own category.

The surface model: signed distance s(p) = n.(p-c) + A sin(2 pi t1.(p-c) / lam)  (+ in CSF / sulcus, - in cortex).
This is a deliberately simple folded-surface caricature, NOT a validated anatomical model.
"""
from __future__ import annotations
import numpy as np
from dataclasses import dataclass, field, asdict

FINE = 0.5            # mm, rendering grid
FOV = 32.0            # mm, patch edge
CLASSES = ["css", "vessel_surface", "vessel_deep", "microbleed", "artifact", "partial_volume", "noise"]
# candidate-mix probabilities per candidate (cSS prevalence ~ 0.2 at the candidate level)
MIX = {"css": .20, "vessel_surface": .20, "vessel_deep": .14, "microbleed": .14, "artifact": .10,
       "partial_volume": .12, "noise": .10}


@dataclass
class Scanner:
    spacing: tuple            # (x, y, z) mm; z = slice axis
    gain: float               # global intensity scale (arbitrary units)
    noise: float              # Rician sigma relative to cortex = 1
    blur_mm: float            # extra PSF blur (image quality)
    bias: float               # amplitude of multiplicative bias field
    ripple: float             # probability of background ripple (artifact environment)
    name: str = "std"


def scanner_for(rng, shift: str | None = None) -> Scanner:
    sp = [(0.5, 0.5, 1.0), (0.5, 0.5, 1.5), (1.0, 1.0, 1.0), (0.5, 0.5, 2.0), (1.0, 1.0, 2.0)]
    s = Scanner(spacing=sp[rng.integers(len(sp))], gain=float(rng.uniform(0.6, 1.6)),
                noise=float(rng.uniform(0.03, 0.08)), blur_mm=float(rng.uniform(0.0, 0.5)),
                bias=float(rng.uniform(0.0, 0.15)), ripple=0.12)
    if shift == "thick_slices":
        s.spacing, s.name = (1.0, 1.0, 3.0), shift
    elif shift == "low_snr":
        s.noise, s.name = float(rng.uniform(0.10, 0.16)), shift
    elif shift == "blurred":
        s.blur_mm, s.name = float(rng.uniform(0.8, 1.2)), shift
    elif shift == "artifact_rich":
        s.ripple, s.name = 0.6, shift
    return s


def _fine_coords():
    n = int(round(FOV / FINE))
    ax = (np.arange(n) + 0.5) * FINE - FOV / 2
    return np.meshgrid(ax, ax, ax, indexing="ij")


_X, _Y, _Z = _fine_coords()


def _unit(v):
    v = np.asarray(v, float); return v / np.linalg.norm(v)


def _frame(rng):
    n = _unit(rng.normal(size=3))
    t1 = _unit(np.cross(n, rng.normal(size=3)))
    t2 = np.cross(n, t1)
    return n, t1, t2


def _soft(d, edge=0.25):  # inside where d<0
    return 1.0 / (1.0 + np.exp(np.clip(d / edge, -40, 40)))


@dataclass
class Truth:
    cls: str
    y: int
    params: dict = field(default_factory=dict)


def render(rng, cls: str, sc: Scanner, patient_shift: float = 0.0, noise_rng=None):
    """Return image (scanner grid), spacing, surface signed-distance on scanner grid (true), truth."""
    n, t1, t2 = _frame(rng)
    A, lam = rng.uniform(0, 2.0), rng.uniform(15, 30)
    off = rng.normal(0, 0.5, 3)  # candidate not exactly at centre
    P = np.stack([_X, _Y, _Z], -1) - off
    u, v, wlin = P @ t1, P @ t2, P @ n
    s = wlin + A * np.sin(2 * np.pi * u / lam)
    # tissue: CSF/sulcus (s>0) 1.15, cortex (-3<s<0) 1.0, WM 0.92
    tissue = 0.92 + 0.08 * _soft(-(s + 3.0), 0.5) + 0.15 * _soft(-s, 0.3)
    m = np.zeros_like(s)
    p = {}
    if cls in ("css", "partial_volume"):
        L, W = rng.uniform(8, 26), rng.uniform(2.5, 9)
        t = rng.uniform(0.8, 2.0) if cls == "css" else rng.uniform(0.6, 1.4)
        w0 = rng.uniform(-0.4, 0.6) if cls == "css" else rng.uniform(0.4, 1.4)
        depth = rng.uniform(0.35, 0.85) if cls == "css" else rng.uniform(0.12, 0.38)
        d = np.maximum.reduce([np.abs(s - w0) - t / 2, np.abs(u) - L / 2, np.abs(v) - W / 2])
        m = _soft(d)
        p = dict(L=L, W=W, t=t, w0=w0, depth=depth)
    elif cls == "vessel_surface":
        L, r = rng.uniform(12, 30), rng.uniform(0.4, 1.2)
        w0, bend = rng.uniform(0.0, 1.2), rng.uniform(-0.03, 0.03)
        depth = rng.uniform(0.35, 0.9)
        d = np.maximum(np.sqrt((s - w0) ** 2 + (v - bend * u ** 2) ** 2) - r, np.abs(u) - L / 2)
        m = _soft(d)
        p = dict(L=L, r=r, w0=w0, depth=depth)
        if rng.random() < 0.4:  # side branch
            dd = _unit(t2 + rng.normal(0, .4, 3)); q = P - t1 * rng.uniform(-L / 3, L / 3)
            proj = q @ dd
            db = np.maximum(np.linalg.norm(q - proj[..., None] * dd, axis=-1) - r * .7, np.abs(proj - 5) - 5)
            m = np.maximum(m, _soft(db))
    elif cls == "vessel_deep":
        L, r = rng.uniform(10, 28), rng.uniform(0.4, 1.2)
        dvec = _unit(n * rng.uniform(0.4, 1.0) + t1 * rng.normal())
        q = P + n * rng.uniform(1, 4)
        proj = q @ dvec
        d = np.maximum(np.linalg.norm(q - proj[..., None] * dvec, axis=-1) - r, np.abs(proj) - L / 2)
        depth = rng.uniform(0.35, 0.9); m = _soft(d)
        p = dict(L=L, r=r, depth=depth)
    elif cls == "microbleed":
        r = rng.uniform(1.0, 3.0); depth = rng.uniform(0.6, 0.95)
        c = -n * rng.uniform(0.5, 4.0)
        m = _soft(np.linalg.norm(P - c, axis=-1) - r, 0.4)  # blooming: softer edge
        p = dict(r=r, depth=depth)
    elif cls == "artifact":
        ax = rng.uniform(4, 12, 3); depth = rng.uniform(0.15, 0.5)
        R = np.stack(_frame(rng))
        Q = (P @ R.T) / ax
        m = _soft(np.linalg.norm(Q, axis=-1) - 1.0, 0.3) * (1 + 0.3 * np.sin(P @ t1 * rng.uniform(0.5, 1.5)))
        m = np.clip(m, 0, 1)
        p = dict(axes=ax.tolist(), depth=depth)
    elif cls == "noise":
        depth = 0.0
    else:
        raise ValueError(cls)
    depth_eff = (p.get("depth", 0.0) if p else 0.0) * (1 + patient_shift)
    img = tissue * (1 - np.clip(depth_eff, 0, 0.97) * m)
    # environment: ripple (artifact environment) appears with artifacts and sometimes elsewhere
    if cls == "artifact" or rng.random() < sc.ripple:
        k = _unit(rng.normal(size=3)) * rng.uniform(0.6, 1.4)
        img = img * (1 + rng.uniform(0.04, 0.12) * np.sin(P @ k))
    # PSF / quality
    from scipy.ndimage import gaussian_filter
    if sc.blur_mm > 0:
        img = gaussian_filter(img, sc.blur_mm / FINE)
    # bias field
    g = _unit(rng.normal(size=3))
    img = img * (1 + sc.bias * np.tanh(P @ g / 20))
    # block-average to scanner grid (partial volume) -> anisotropic voxels
    f = [int(round(sp / FINE)) for sp in sc.spacing]
    img_s = _block(img, f)
    s_s = _block(s, f)
    # Rician noise and global gain
    sig = sc.noise
    nr = noise_rng if noise_rng is not None else rng
    img_s = np.sqrt((img_s + nr.normal(0, sig, img_s.shape)) ** 2 + nr.normal(0, sig, img_s.shape) ** 2)
    img_s = img_s * sc.gain
    return img_s.astype(np.float32), tuple(sc.spacing), s_s.astype(np.float32), Truth(cls, int(cls == "css"), p)


def _block(a, f):
    nx, ny, nz = (a.shape[i] // f[i] for i in range(3))
    a = a[: nx * f[0], : ny * f[1], : nz * f[2]]
    return a.reshape(nx, f[0], ny, f[1], nz, f[2]).mean(axis=(1, 3, 5))


def make_patients(n_patients: int, seed: int, shift: str | None = None, per_patient=(8, 14),
                  seg_fail_rate=0.04, mix=None):
    """Yield (patient_id, scanner, list of (candidate_id, cls)) plans. Deterministic in seed."""
    rng = np.random.default_rng(seed)
    mix = mix or MIX
    names, probs = list(mix), np.array(list(mix.values()), float)
    probs /= probs.sum()
    plans = []
    for i in range(n_patients):
        sc = scanner_for(rng, shift)
        k = int(rng.integers(per_patient[0], per_patient[1] + 1))
        cl = list(rng.choice(names, size=k, p=probs))
        plans.append(dict(pid=f"S{seed}-{i:04d}", scanner=asdict(sc), classes=cl,
                          seg_fail=bool(rng.random() < seg_fail_rate),
                          surf_err=float(rng.uniform(0, 1.2)),        # registration / surface error, mm
                          patient_shift=float(rng.normal(0, 0.08)),  # patient-level random effect
                          seed=int(rng.integers(2**31))))
    return plans
