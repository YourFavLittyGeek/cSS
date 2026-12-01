"""Revision-1 derivation checks.  cd experiments && python3 -m pytest -q model_tal/revision_1/tests"""
import numpy as np
from scipy import ndimage as ndi
from model_tal.revision_1.features_r1 import _moments, laminar_background, deficit_features
from model_tal.revision_1.lab import Linear, GAM, MimicSoftmax, sig, exam_level
import pandas as pd


def _slab(t=2.0, h=0.25, n=128):
    ax = (np.arange(n) + 0.5) * h - n * h / 2
    X, Y, Z = np.meshgrid(ax, ax, ax, indexing="ij")
    d0 = ((np.abs(Z) < t / 2) & (np.abs(X) < 8) & (np.abs(Y) < 5)).astype(float) * 0.6
    return d0, h


def _block(a, f):
    n = [s // k for s, k in zip(a.shape, f)]
    return a[:n[0]*f[0], :n[1]*f[1], :n[2]*f[2]].reshape(n[0], f[0], n[1], f[1], n[2], f[2]).mean(axis=(1, 3, 5))


def _mom(d, sp):
    P = np.stack(np.meshgrid(*[(np.arange(n) + .5) * s for n, s in zip(d.shape, sp)], indexing="ij"), -1).reshape(-1, 3)
    w = d.ravel(); m0, c, C = _moments(w, P)
    return m0 * np.prod(sp), C


def test_mass_invariant_under_blur_and_voxelisation():
    d0, h = _slab()
    m_ref, _ = _mom(d0, (h,) * 3)
    for sig_mm in (0.0, 0.5, 1.0):
        d = ndi.gaussian_filter(d0, sig_mm / h, mode="constant") if sig_mm else d0
        for f in ((1, 1, 1), (4, 4, 4), (2, 2, 12)):
            m, _ = _mom(_block(d, f), tuple(h * k for k in f))
            assert abs(m / m_ref - 1) < 1e-6, (sig_mm, f, m / m_ref)


def test_covariance_blur_exact_and_voxel_sheppard_only_when_resolved():
    # (1) continuous convolution: Cov adds EXACTLY (fine grid, no voxelisation)
    d0, h = _slab(t=2.0)
    _, C0 = _mom(d0, (h,) * 3)
    s = 0.8
    _, Cb = _mom(ndi.gaussian_filter(d0, s / h, mode="constant"), (h,) * 3)
    assert abs(Cb[2, 2] - (C0[2, 2] + s ** 2)) < 0.01
    # (2) voxelisation = block integration + sampling: Sheppard's term (sp^2 - h^2)/12 holds only when the
    #     structure is wide relative to the voxel (resolved regime) ...
    dw, _ = _slab(t=8.0); dwb = ndi.gaussian_filter(dw, s / h, mode="constant")
    _, Cw = _mom(dwb, (h,) * 3); _, Cwv = _mom(_block(dwb, (1, 1, 6)), (h, h, 6 * h))
    assert abs(Cwv[2, 2] - (Cw[2, 2] + ((6 * h) ** 2 - h ** 2) / 12)) < 0.05 * Cw[2, 2]
    # ... and UNDER-predicts the sampled variance correction for an unresolved slab (phase/aliasing regime):
    f = (2, 2, 12); sp = tuple(h * k for k in f)
    _, Cv = _mom(_block(ndi.gaussian_filter(d0, s / h, mode="constant"), f), sp)
    sheppard = Cb[2, 2] + (sp[2] ** 2 - h ** 2) / 12
    assert Cv[2, 2] < sheppard - 0.1            # documented limitation: correction over-subtracts -> 'unresolvable'


def test_unresolvable_product_identifiability():
    # two slabs with equal delta*t but different t become indistinguishable in mass per area after a 3 mm box
    a, h = _slab(t=1.0); b, _ = _slab(t=2.0); a = a * 1.0; b = b * 0.5
    f = (4, 4, 12)
    ma, Ca = _mom(_block(a, f), (1, 1, 3)); mb, Cb = _mom(_block(b, f), (1, 1, 3))
    assert abs(ma / mb - 1) < 1e-6        # same deficit mass -> A = delta*t identical
    # normal variance differs only by (t_b^2 - t_a^2)/12 = 0.25 mm^2, below the 0.75 mm^2 box variance
    assert Cb[2, 2] - Ca[2, 2] < 0.75 * 0.5


def test_laminar_background_removes_tissue_steps():
    n, h = 48, 0.5
    ax = (np.arange(n) + .5) * h - n * h / 2
    X, Y, Z = np.meshgrid(ax, ax, ax, indexing="ij")
    sd = Z.copy()                                     # flat surface, + CSF above
    img = np.where(sd > 0, 1.15, np.where(sd > -3, 1.0, 0.92)).astype(float)
    img = ndi.gaussian_filter(img, 0.6)
    B, sig_edge = laminar_background(img, (h, h, h), sd)
    d = 1 - img / B
    assert np.abs(d).max() < 0.03                     # no fake deficit at the GM/WM step
    assert 0.3 < sig_edge < 1.2


def test_no_candidate_in_pure_noise_or_flat_tissue():
    rng = np.random.default_rng(0)
    img = 1 + rng.normal(0, 0.03, (32, 32, 16)); sd = np.tile(np.linspace(-8, 8, 16), (32, 32, 1))
    r = deficit_features(img, (1, 1, 2), sd)
    assert r is None or r[0]["r_mass_log"] < 1.5


def _toy(n=600, seed=0):
    rng = np.random.default_rng(seed)
    d = pd.DataFrame(dict(a=rng.normal(size=n), b=rng.normal(size=n), pid=np.arange(n) // 6))
    eta = 2 * np.tanh(d.a) - d.b ** 2 + 0.5
    d["y"] = (rng.random(n) < sig(eta.to_numpy())).astype(int)
    d["cls"] = np.where(d.y == 1, "css", np.where(d.b > 0, "m1", "m2"))
    for f in "ab": d[f"st_{f}"] = "measured"
    return d


def test_gam_beats_linear_on_nonlinear_truth_and_is_bounded():
    d = _toy(3000)
    from sklearn.metrics import roc_auc_score
    lin = Linear(["a", "b"], 10).fit(d, d.y.to_numpy()); gam = GAM(["a", "b"], 10).fit(d, d.y.to_numpy())
    t = _toy(2000, 1)
    assert roc_auc_score(t.y, gam.eta(t)) > roc_auc_score(t.y, lin.eta(t)) + 0.05
    assert np.isfinite(gam.eta(t)).all()


def test_unreliable_status_is_missing_not_zero():
    d = _toy(); d.loc[:99, "st_a"] = "unreliable"
    m = Linear(["a", "b"]).fit(d, d.y.to_numpy())
    assert "a" in m.D.miss
    Z, M = m.D(d)
    assert (M["miss_a"][:100] == 1).all() and (Z["a"][:100] == 0).all()


def test_mimic_softmax_probability_bounds():
    d = _toy()
    m = MimicSoftmax(["a", "b"], 1.0).fit(d, d.y.to_numpy())
    p = sig(m.eta(d)); assert ((p > 0) & (p < 1)).all()


def test_exam_level_separate_from_candidate():
    d = _toy(); e = np.zeros(len(d))
    out = exam_level(d, e)
    assert out["n_exams"] == d.pid.nunique()
