"""TAL-01 mathematical correctness + TAL-02 known-geometry measurement + TAL-09 presentation rules.
Run:  cd experiments && python3 -m pytest -q model_tal/tests   (or python3 -m model_tal.tests.test_tal01_core)
"""
import numpy as np
import pandas as pd
from model_tal.mathematical_core.tal import TALModel, sigmoid, PRESPEC, PROF, withheld_mask
from model_tal.mathematical_core.score import present
from model_tal.feature_engineering.features import GROUPS, ALL, extract, _pca_mm
from model_tal.synthetic_data.generator import render, Scanner


def _toy(n=400, seed=0, interaction=False):
    rng = np.random.default_rng(seed)
    d = pd.DataFrame(rng.normal(size=(n, len(ALL))), columns=ALL)
    for c in PROF:
        d[c] = rng.normal(1, .1, n)
    for f in ALL:
        d[f"st_{f}"] = "measured"
    eta = 1.5 * d.s_contrast - 1.0 * d.a_abs_dist + (2.0 * d.s_contrast * d.m_log_planarity if interaction else 0)
    d["y"] = (rng.random(n) < sigmoid(eta.to_numpy())).astype(int)
    d["pid"] = np.arange(n) // 10
    return d


def test_sigmoid_bounds_and_stability():
    z = np.array([-1e6, -800, -40, 0, 40, 800, 1e6])
    p = sigmoid(z)
    assert np.all(np.isfinite(p)) and np.all(p >= 0) and np.all(p <= 1)
    assert p[3] == 0.5 and p[0] == 0.0 and p[-1] == 1.0
    assert np.all(np.diff(p) >= 0)


def test_eta_equals_linear_formula():
    d = _toy()
    m = TALModel(interactions=PRESPEC, C=1.0).fit(d, d.y.to_numpy())
    contrib, b0 = m.contributions(d)
    assert np.allclose(contrib.sum(axis=1).to_numpy() + b0, m.eta(d), atol=1e-8)
    # interaction column equals product of the two f-transformed columns
    D = m._design(d)
    a, b = PRESPEC[0]
    assert np.allclose(D[f"{a}*{b}"], D[a] * D[b])


def test_transform_bounded_and_train_only():
    d = _toy(); m = TALModel().fit(d, d.y.to_numpy())
    big = d.copy(); big["s_contrast"] = 1e9
    D = m._design(big)
    assert D["s_contrast"].abs().max() <= 5.0 + 1e-12
    assert np.isfinite(m.proba(big)).all()


def test_coefficient_recovery_and_interaction_detection():
    d = _toy(n=6000, seed=1, interaction=True)
    m0 = TALModel(C=10).fit(d, d.y.to_numpy())
    m1 = TALModel(interactions=PRESPEC, C=10).fit(d, d.y.to_numpy())
    w = dict(zip(m1.columns_, m1.lr_.coef_[0]))
    assert w["s_contrast"] > 0.5 and w["a_abs_dist"] < -0.3
    assert w["s_contrast*m_log_planarity"] > 0.5            # true interaction found
    assert abs(w["a_csurf*p_texture"]) < 0.25                 # absent interaction stays small


def test_missing_is_not_silent_zero_and_indicator_added():
    d = _toy(); d.loc[:50, "m_length"] = np.nan; d.loc[:50, "st_m_length"] = "unreliable"
    m = TALModel().fit(d, d.y.to_numpy())
    assert "miss_m_length" in m.columns_
    D = m._design(d)
    assert (D.loc[:50, "miss_m_length"] == 1).all() and (D.loc[51:, "miss_m_length"] == 0).all()


def test_critical_qc_failure_withholds():
    d = _toy(); m = TALModel().fit(d, d.y.to_numpy())
    d2 = d.copy()
    for f in GROUPS["anatomy"]:
        d2.loc[:9, f] = np.nan; d2.loc[:9, f"st_{f}"] = "failed_qc"
    e = m.eta(d2)
    assert np.isnan(e[:10]).all() and np.isfinite(e[10:]).all()
    assert np.isnan(m.proba(d2)[:10]).all()
    # a model that does not use anatomy is not withheld
    ms = TALModel(groups=("signal",)).fit(d, d.y.to_numpy())
    assert np.isfinite(ms.eta(d2)).all()


def test_reproducible():
    d = _toy()
    a = TALModel(interactions=PRESPEC).fit(d, d.y.to_numpy())
    b = TALModel(interactions=PRESPEC).fit(d, d.y.to_numpy())
    assert a.fingerprint() == b.fingerprint()
    assert np.array_equal(a.eta(d), b.eta(d))


def test_calibration_monotone_and_bounded():
    d = _toy()
    m = TALModel().fit(d, d.y.to_numpy())
    e = m.eta(d)
    for kind in ("platt", "isotonic"):
        m.calibrate(e, d.y.to_numpy(), kind)
        p = m.proba(d)
        assert np.all((p >= 0) & (p <= 1))
        o = np.argsort(e)
        assert np.all(np.diff(p[o]) >= -1e-12)


def test_pca_physical_units_anisotropy():
    # 20 mm rod along z rendered at 2 mm slices and along x at 0.5 mm must measure ~ the same length
    m1 = np.zeros((40, 40, 20), bool); m1[20, 20, 5:15] = True        # 10 slices * 2 mm
    m2 = np.zeros((80, 80, 80), bool); m2[20:60, 40, 40] = True       # 40 vox * 0.5 mm
    for m, sp in ((m1, (0.5, 0.5, 2.0)), (m2, (0.5, 0.5, 0.5))):
        c, lam, V, pts = _pca_mm(m, sp)
        proj = (pts - c) @ V
        L = proj[:, 0].max() - proj[:, 0].min()
        assert 17.5 < L < 20.5, (sp, L)


def test_known_geometry_sheet_vs_tube():
    # noise 0.05 = inside the generator's range.  NOTE (finding F-02-3): at noise 0.02 the z-threshold mask of a deep
    # vessel leaks along the cortex/WM interface and becomes sheet-like; see report 2.
    sc = Scanner(spacing=(0.5, 0.5, 1.0), gain=1.0, noise=0.05, blur_mm=0.0, bias=0.0, ripple=0.0)
    pl = {}
    for cls in ("css", "vessel_deep"):
        vals = []
        for s in range(6):
            img, sp, sd, tr = render(np.random.default_rng(100 + s), cls, sc)
            r = extract(img, sp, sd)
            if r:
                vals.append(r[0]["m_log_planarity"])
        pl[cls] = np.median(vals)
    assert pl["css"] > pl["vessel_deep"] + 0.5, pl


def test_presentation_one_score():
    r = present(1.2, 0.71, True, True, True, "m", "c")
    assert r["display"] == 71 and r["label"].startswith("Percival Score")
    r = present(1.2, 0.71, True, False, True, "m", "c")
    assert "not a probability" in r["label"] and r["display"] == int(round(100 * sigmoid(np.array([1.2]))[0]))
    r = present(np.nan, np.nan, False, True, True, "m", "c")
    assert r["display"] is None and "withheld" in r["label"]
    r = present(1.2, 0.71, True, True, False, "m", "c")      # out of validated domain -> not a probability
    assert "not a probability" in r["label"]
    assert set(r) == {"display", "label", "audit"}           # one visible number only


if __name__ == "__main__":
    import sys
    fails = 0
    for k, f in list(globals().items()):
        if k.startswith("test_"):
            try:
                f(); print("PASS", k)
            except Exception as e:
                fails += 1; print("FAIL", k, repr(e))
    sys.exit(fails)
