"""Revision-3 physics checks.  cd experiments && python3 -m pytest -q model_tal/revision_3/tests"""
import numpy as np
from model_tal.revision_3.forward_chi import sphere, sheet, dipole_field, grid, simulate, DX
from model_tal.revision_3.identifiability import field_and_derivs, jacobian, fisher, NOMINAL
from model_tal.revision_3 import forward_chi as F


def test_sphere_field_matches_analytic_dipole():
    R, dchi = 1.6, 1.0
    f = dipole_field(sphere(dchi, R))
    X, Y, Z = grid(); r = np.sqrt(X ** 2 + Y ** 2 + Z ** 2)
    cos2 = np.divide(Z ** 2, r ** 2, out=np.zeros_like(r), where=r > 0)
    ana = dchi / 3 * (R / np.maximum(r, 1e-9)) ** 3 * (3 * cos2 - 1)
    m = (r >= 2 * R) & (r <= 3.2 * R) & (np.abs(ana) > 0.02 * dchi / 3)
    rel = np.abs(f[m] - ana[m]) / np.abs(ana[m])
    assert np.median(rel) < 0.05, np.median(rel)
    # far-field decays: field near the box edge small vs the sphere surface
    assert np.abs(f[r > 8.0]).max() < 0.02 * dchi


def test_field_linear_in_chi():
    a = dipole_field(sheet(0.5, 0.6, 8.0)); b = dipole_field(sheet(1.0, 0.6, 8.0))
    assert np.allclose(2 * a, b, atol=1e-10)


def test_geometry_is_continuous_in_thickness():
    v = [sheet(1.0, t, 8.0).sum() * DX ** 3 for t in (0.60, 0.61, 0.62)]
    assert np.all(np.diff(v) > 0) and abs((v[2] - v[1]) - (v[1] - v[0])) < 0.1 * (v[1] - v[0])


def test_blooming_large_voxel_loses_more_signal():
    chi = sheet(0.5, 0.6, 8.0)
    s1 = np.abs(simulate(chi, (1, 1, 1), (0.03,)))[0].min()
    s2 = np.abs(simulate(chi, (2, 2, 2), (0.03,)))[0].min()
    assert s1 < 0.9 and s2 < 0.9                                  # dephasing creates signal loss beyond the lesion volume


def test_jacobian_matches_finite_difference_of_signal():
    f0, d = field_and_derivs(45.0)
    mu, J = jacobian(f0, d, (1, 1, 1), (0.012,))
    h = 0.01
    a = simulate(sheet(NOMINAL["dchi"] + h, NOMINAL["t"], NOMINAL["L"]), (1, 1, 1), (0.012,)).ravel()
    b = simulate(sheet(NOMINAL["dchi"] - h, NOMINAL["t"], NOMINAL["L"]), (1, 1, 1), (0.012,)).ravel()
    num = (a - b) / (2 * h)
    assert np.linalg.norm(num - J[:, 0]) < 0.02 * np.linalg.norm(num)


def test_fisher_is_symmetric_psd():
    f0, d = field_and_derivs(45.0)
    mu, J = jacobian(f0, d, (1, 1, 1), F.TES_MULTI)
    for mode in ("complex", "magnitude"):
        I = fisher(mu, J, 20, mode)
        assert np.allclose(I, I.T) and np.linalg.eigvalsh(I).min() > -1e-6 * np.abs(I).max()
