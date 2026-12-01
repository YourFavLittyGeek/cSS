"""WP1: susceptibility forward model (pre-registered in reports/REVISION_3_RESEARCH_PLAN.md section 2).

chi map (ppm, relative to tissue) -> dipole field deltaB/B0 (ppm) -> fine-grid complex multi-echo signal
-> boxcar average into acquisition voxels (intravoxel dephasing / blooming) -> complex Gaussian noise.

Geometry uses linear partial-volume edges, so the noise-free signal is a continuous function of every geometric
parameter (needed for the Fisher information in WP2).
"""
from __future__ import annotations
import numpy as np

DX = 0.2                    # fine grid (mm)
N = 90                      # 18 mm FOV; divisible by 3, 5, 9, 10 -> 0.6, 1.0, 1.8, 2.0 mm voxels
B0 = 3.0                    # T
GAMMA_HZ = 42.58e6          # Hz/T
R2S_TISSUE = 20.0           # 1/s
TES_MULTI = (0.005, 0.012, 0.020, 0.030)
TES_SINGLE = (0.020,)


def grid(n=N, dx=DX):
    c = (np.arange(n) - (n - 1) / 2) * dx
    return np.meshgrid(c, c, c, indexing="ij")


_G = None


def _coords():
    global _G
    if _G is None:
        _G = grid()
    return _G


def _soft_slab(d, half):
    """Occupancy of |d| < half with linear partial volume across one fine voxel."""
    return np.clip((half - np.abs(d)) / DX + 0.5, 0.0, 1.0)


def axes(theta_deg):
    th = np.deg2rad(theta_deg)
    n = np.array([np.sin(th), 0.0, np.cos(th)])          # normal, angle theta to B0 (z)
    u = np.array([np.cos(th), 0.0, -np.sin(th)])         # long in-plane axis
    v = np.array([0.0, 1.0, 0.0])
    return n, u, v


def sheet(dchi, t, L, z0=0.0, theta=45.0, W=3.0):
    """cSS model: subpial layer, thickness t, length L, width W, offset z0 along its normal."""
    X, Y, Z = _coords(); n, u, v = axes(theta)
    dn = X * n[0] + Y * n[1] + Z * n[2] - z0
    du = X * u[0] + Y * u[1] + Z * u[2]
    dv = X * v[0] + Y * v[1] + Z * v[2]
    return dchi * _soft_slab(dn, t / 2) * _soft_slab(du, L / 2) * _soft_slab(dv, W / 2)


def sphere(dchi, r):
    X, Y, Z = _coords(); rr = np.sqrt(X ** 2 + Y ** 2 + Z ** 2)
    return dchi * np.clip((r - rr) / DX + 0.5, 0, 1)


def cylinder(dchi, r, theta=45.0, L=16.0):
    X, Y, Z = _coords(); _, u, _ = axes(theta)
    a = X * u[0] + Y * u[1] + Z * u[2]
    perp = np.sqrt(np.maximum(X ** 2 + Y ** 2 + Z ** 2 - a ** 2, 0))
    return dchi * np.clip((r - perp) / DX + 0.5, 0, 1) * _soft_slab(a, L / 2)


def dipole_field(chi, pad=2):
    """deltaB/B0 = IFFT[(1/3 - kz^2/k^2) FFT[chi]], zero-padded x`pad` to suppress periodic wrap."""
    n = chi.shape[0]; m = n * pad
    big = np.zeros((m, m, m)); o = (m - n) // 2
    big[o:o + n, o:o + n, o:o + n] = chi
    k = np.fft.fftfreq(m)
    KX, KY, KZ = np.meshgrid(k, k, k, indexing="ij")
    k2 = KX ** 2 + KY ** 2 + KZ ** 2
    with np.errstate(invalid="ignore", divide="ignore"):
        D = 1 / 3 - KZ ** 2 / k2
    D[0, 0, 0] = 0.0
    f = np.real(np.fft.ifftn(D * np.fft.fftn(big)))
    return f[o:o + n, o:o + n, o:o + n]


def fine_signal(field_ppm, tes, m0=1.0, r2s=R2S_TISSUE):
    """Complex signal per fine voxel per echo. field in ppm of B0."""
    w = 2 * np.pi * GAMMA_HZ * B0 * field_ppm * 1e-6           # rad/s
    return np.stack([m0 * np.exp(-te * r2s) * np.exp(-1j * w * te) for te in tes])


def acquire(sig, voxel):
    """Boxcar-average fine complex signal (E, n, n, n) into acquisition voxels (mm tuple)."""
    f = [int(round(v / DX)) for v in voxel]
    E, n = sig.shape[0], sig.shape[1]
    s = sig.reshape(E, n // f[0], f[0], n // f[1], f[1], n // f[2], f[2])
    return s.mean(axis=(2, 4, 6))


def simulate(chi, voxel=(1, 1, 1), tes=TES_MULTI, snr=None, rng=None, m0=1.0):
    mu = acquire(fine_signal(dipole_field(chi), tes, m0), voxel)
    if snr is None:
        return mu
    rng = rng or np.random.default_rng(0); s = 1 / snr
    return mu + rng.normal(0, s / np.sqrt(2), mu.shape) + 1j * rng.normal(0, s / np.sqrt(2), mu.shape)
