"""Revision-2 checks.  cd experiments && python3 -m pytest -q model_tal/revision_2/tests"""
import numpy as np, pandas as pd
from model_tal.synthetic_data.generator import render, Scanner
from model_tal.revision_2.features_r2 import r2_features, laminar_background_r2
from model_tal.revision_1.features_r1 import laminar_background
from model_tal.revision_2.lab2 import RegressionCalibration, ReliabilityMask, NaiveWeight
from model_tal.revision_2.run_r2 import LatentClass


def test_r2_background_unbiased_at_low_snr():
    # flat tissue, no lesion: rev-1 background is biased upward at noise 0.12 -> positive mean deficit; rev-2 is not
    rng = np.random.default_rng(0); n = 32
    sd = np.tile(np.linspace(-8, 8, n), (n, n, 1)).astype(float)
    clean = np.where(sd > 0, 1.15, np.where(sd > -3, 1.0, 0.92))
    img = np.sqrt((clean + rng.normal(0, .12, clean.shape)) ** 2 + rng.normal(0, .12, clean.shape) ** 2)
    B1, _ = laminar_background(img, (1, 1, 1), sd); B2, _ = laminar_background_r2(img, (1, 1, 1), sd)
    d1 = np.median(1 - img / B1); d2 = np.median(1 - img / B2)
    assert abs(d2) < abs(d1) and abs(d2) < 0.02, (d1, d2)


def test_deficit_mass_stable_across_snr():
    m = {}
    for nz in (0.05, 0.12):
        sc = Scanner(spacing=(1, 1, 1), gain=1, noise=nz, blur_mm=.2, bias=.05, ripple=0)
        img, sp, sd, _ = render(np.random.default_rng(51), "css", sc)
        m[nz] = r2_features(img, sp, sd)[0]["wr_mass_log"]
    assert abs(m[0.05] - m[0.12]) < 0.5, m


def _df():
    rng = np.random.default_rng(0)
    d = pd.DataFrame(dict(a=rng.normal(5, 2, 500), u_a=np.r_[np.zeros(250), np.full(250, 2.0)]))
    d["st_a"] = "measured"; return d


def test_regression_calibration_shrinks_only_uncertain_values():
    d = _df(); pre = RegressionCalibration().fit(d, ["a"]); x = pre(d)
    assert np.allclose(x.a[:250], d.a[:250])                                  # u = 0 -> unchanged
    lam = pre.s2["a"] / (pre.s2["a"] + 4.0)
    assert np.allclose(x.a[250:] - pre.mu["a"], lam * (d.a[250:] - pre.mu["a"]))


def test_reliability_mask_marks_not_zeroes():
    d = _df(); pre = ReliabilityMask().fit(d, ["a"]); x = pre(d)
    assert (x.st_a[250:] == "unreliable").all() and (x.st_a[:250] == "measured").all()
    assert np.allclose(x.a, d.a)                                              # value untouched; model sees 'missing'


def test_naive_weight_biases_toward_zero():
    d = _df(); x = NaiveWeight().fit(d, ["a"])(d)
    assert x.a[250:].mean() < 0.7 * d.a[250:].mean()                          # documents why B1 is not neutral


def test_latent_class_bounds_and_monotone():
    rng = np.random.default_rng(0)
    cand = pd.DataFrame(dict(pid=np.repeat(np.arange(100), 5), e=rng.normal(-3, 1, 500), y=0))
    pos = np.arange(50); idx = cand.pid.isin(pos) & (np.arange(500) % 5 == 0)
    cand.loc[idx, "e"] = rng.normal(3, 1, idx.sum()); cand.loc[idx, "y"] = 1
    ex = pd.DataFrame(dict(pid=np.arange(100), z=(np.arange(100) < 50).astype(int)))
    p = LatentClass().fit(cand, ex).predict(cand, ex)
    assert ((p > 0) & (p < 1)).all() and p[:50].min() > p[50:].max()     # separation; absolute level depends on pi1 (Bayes)
