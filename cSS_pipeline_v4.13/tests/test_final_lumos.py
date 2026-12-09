"""FINAL JOB part L (2026-12-09): LUMOS repairs. Synthetic data only. Isolated.

L2  lumos-depth1 (uengine.percival.lumos_depth): synthetic patches where cSS and a vein differ ONLY in depth (a dark band of the same
    darkness and thickness just inside the cortex vs out in the CSF, uniform background): the old input (cnn.patch_maps: minIP + mean along
    n) scores ~0.5, the depth input clearly higher. Shape / channel contract; footprint never read; missing labels recorded.
L3  DepthEnsemble = augmented seed ensemble of DepthCNN (no 7 x 5 pooling), JSON round trip through learners.image_model_from.
    PixelLogistic: balanced weights in the fit AND in the penalty selection, grid down to 1e-2, choice + grid-edge flag recorded.
L5  no LUMOS kind evaluable -> LUMOS OFF for the model (chosen None, lumos_off recorded, no image input), never silently the last kind.
Old models: SmallCNN / SeedEnsemble defaults unchanged (same initial weights for the same seed)."""
import os as _o, sys as _s; _s.path.insert(0, _o.path.dirname(_o.path.abspath(__file__))); import _isolation; _isolation.activate()  # Phase 0: test isolation (must stay first)
import json
import os
import sys
import unittest
from unittest import mock

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
for p in (os.path.join(ROOT, "unified_engine"),):
    if p not in sys.path: sys.path.insert(0, p)
from uengine.percival import cnn as CNN, learners as LR, lumos_depth as LD, meta as MT   # noqa: E402

U, V, N = 49, 25, 17


def patch(kind, rng, dark=40.0, noise=6.0):
    """one surface-aligned patch: cortex for n < 8 (WM below n < 3), CSF for n >= 8; uniform intensity 100 everywhere (so minIP and mean
    along n carry NO depth information); a dark band (2 voxels thick in n, 3 across in v, along u) at n 6-7 (cSS: on the cortex) or 10-11
    (vein: in the CSF)"""
    I = 100 + rng.normal(0, noise, (U, V, N)).astype(np.float32)
    L = np.full((U, V, N), 1022, np.int32); L[:, :, :3] = 2; L[:, :, 8:] = 24
    n0 = 6 if kind == "css" else 10
    I[:, V // 2 - 1:V // 2 + 2, n0:n0 + 2] -= dark
    om = np.zeros((U, V, N), bool); om[:, V // 2 - 1:V // 2 + 2, n0:n0 + 2] = True
    return dict(image_swi=I, valid_swi=np.ones((U, V, N), bool), image_labels=L.astype(np.float32), valid_labels=np.ones((U, V, N), bool), object_mask=om)


def dataset(n_pat=16, per=8, seed=0):
    rng = np.random.default_rng(seed); A, y, g = [], [], []
    for q in range(n_pat):
        for c in range(per):
            k = int(rng.random() < 0.5); A.append(patch("css" if k else "vein", rng)); y.append(k); g.append(f"P{q:02d}")
    return A, np.array(y, float), np.array(g)


def auc(y, s):
    from scipy.stats import rankdata
    y = np.asarray(y, float); r = rankdata(np.asarray(s, float)); n1 = y.sum(); n0 = len(y) - n1
    return float((r[y == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * n0))


class DepthInput(unittest.TestCase):
    def test_shape_channels_and_no_footprint(self):
        rng = np.random.default_rng(1); a = patch("css", rng)
        M, info = LD.depth_maps(a, dict(mu=100.0, sd=6.0))
        self.assertEqual(M.shape, LD.DEPTH_SHAPE); self.assertEqual(len(LD.DEPTH_CHANNELS), M.shape[0]); self.assertFalse(info["labels_missing"])
        b = {k: v for k, v in a.items() if k != "object_mask"}                         # the footprint is never an input map: it only leaves
        M2, _ = LD.depth_maps(b, dict(mu=100.0, sd=6.0))                               # the object out of the cortex reference median
        self.assertLess(float(np.abs(M2[:3] - M[:3]).max()), 0.3)
        np.testing.assert_array_equal(M2[3:], M[3:])
        self.assertLess(M[0, U // 2, 6], -1.0); self.assertGreater(M[6, U // 2, 12], 0)   # dark on the cortex; CSF side has + pial distance
        c = dict(a); c.pop("image_labels")
        Mc, ic = LD.depth_maps(c); self.assertTrue(ic["labels_missing"]); self.assertEqual(float(np.abs(Mc[3:]).sum()), 0.0)
        self.assertEqual(ic["scale_source"], "patch MAD (no scan scale given)")
        self.assertIsNone(LD.depth_maps(dict(a, valid_swi=np.zeros((U, V, N), bool)))[0])

    def test_depth_only_difference_old_half_new_high(self):
        A, y, g = dataset()
        old = np.stack([CNN.patch_maps(a) for a in A]); new = np.stack([LD.depth_maps(a)[0] for a in A])
        tr = np.isin(g, [f"P{q:02d}" for q in range(10)]); te = ~tr
        m_old = CNN.SmallCNN(0, use_footprint=False).fit(old[tr], y[tr], g[tr], epochs=15, augment_data=True, balanced=True)
        m_new = CNN.DepthCNN(0).fit(new[tr], y[tr], g[tr], epochs=15, augment_data=True, balanced=True)
        a_old, a_new = auc(y[te], m_old.logit(old[te])), auc(y[te], m_new.logit(new[te]))
        self.assertLess(abs(a_old - 0.5), 0.2, a_old)                                # the old input cannot see depth
        self.assertGreater(a_new, 0.9, a_new)                                       # lumos-depth1 can
        pl = LR.PixelLogistic(0, use_footprint=False).fit(old[tr], y[tr], g[tr])
        self.assertLess(abs(auc(y[te], pl.logit(old[te])) - 0.5), 0.2)

    def test_ensemble_and_json_round_trip(self):
        A, y, g = dataset(n_pat=8, per=6, seed=2)
        X = np.stack([LD.depth_maps(a)[0] for a in A])
        e = CNN.DepthEnsemble(0, k=2).fit(X, y, g, epochs=3)
        d = json.loads(json.dumps(e.to_json()))
        self.assertEqual((d["type"], d["lumos_input"], d["use_footprint"]), ("cnn_depth_ensemble", "lumos-depth1", False))
        e2 = LR.image_model_from(d)
        np.testing.assert_allclose(e2.logit(X), e.logit(X), rtol=1e-5, atol=1e-5)
        self.assertEqual(list(e2.members[0].in_shape), [7, 49, 17])

    def test_old_cnn_unchanged(self):
        a, b = CNN.SmallCNN(5), CNN.SmallCNN(5)
        self.assertEqual(a.p["W1"].shape, (27, 8)); np.testing.assert_array_equal(a.p["W1"], b.p["W1"])
        r = np.random.default_rng(5); he = np.sqrt(2.0 / 27)
        np.testing.assert_array_equal(a.p["W1"], (r.standard_normal((27, 8)) * he).astype(np.float32))   # same draws as before the change
        X = np.zeros((2,) + CNN.IN_SHAPE, np.float32); X[:, 2] = 1.0
        self.assertTrue(np.allclose(CNN.SmallCNN(1, use_footprint=False)._prep(X)[:, 2], 0))           # footprint still blanked for swi2


class PixelSelection(unittest.TestCase):
    def test_weights_grid_and_record(self):
        rng = np.random.default_rng(3); n = 240
        y = (rng.random(n) < 0.12).astype(float); g = np.array([f"P{i % 24:02d}" for i in range(n)])
        M = rng.normal(0, 1, (n,) + CNN.IN_SHAPE).astype(np.float32); M[:, 0, 14:35, 10:15] -= 1.2 * y[:, None, None]
        seen = {}
        real = LR.PenalizedLogistic.fit_nested
        def spy(self, X, yy, pats, offset=None, w=None, n_inner=5, seed=0, lambdas=None):
            seen.update(w=w, lambdas=lambdas, cw=self.class_weight); return real(self, X, yy, pats, offset, w, n_inner, seed, lambdas)
        with mock.patch.object(LR.PenalizedLogistic, "fit_nested", spy):
            pl = LR.PixelLogistic(0, use_footprint=False).fit(M, y, g)
        self.assertEqual(seen["cw"], "none"); self.assertIsNotNone(seen["w"])        # the same weights in the fit and in the log loss
        yy = np.r_[y, y]; pi = yy.mean()
        np.testing.assert_allclose(seen["w"], np.where(yy == 1, 0.5 / pi, 0.5 / (1 - pi)))
        self.assertAlmostEqual(float(min(seen["lambdas"])), 1e-2)
        self.assertIn("chosen", pl.selection); self.assertIn("at_grid_edge", pl.selection)
        self.assertIn("selection", pl.to_json())
        self.assertGreater(float(np.std(pl.logit(M))), 0.05)                        # not a constant output
        self.assertGreater(auc(y, pl.logit(M)), 0.7)


class LumosOff(unittest.TestCase):
    def test_no_kind_evaluable_means_off(self):
        rng = np.random.default_rng(4); rows = []
        for q in range(20):
            for c in range(6):
                yv = int(rng.random() < 0.4)
                rows.append(dict(study=f"S{q:02d}", cand_id=c + 1, patient=f"P{q:02d}", y=yv, math=float(rng.normal(yv)),
                                 char={k: float(rng.normal(yv * 0.5)) for k in MT.CHAR}, maps=rng.normal(0, 1, CNN.IN_SHAPE).astype(np.float32), test=False))
        def boom(*a, **k): raise ValueError("cannot train")
        with mock.patch.object(MT, "_fit_image", side_effect=boom):
            Z, rep = MT.component_oof(rows, k=5, seed=0, cnn_epochs=0, image_kinds=["pixel_logistic", "cnn"], char_kinds=["logistic"], compare_outline=False)
        self.assertIsNone(rep["image"]["chosen"]); self.assertIn("LUMOS is off", rep["image"]["lumos_off"])
        self.assertTrue(np.all(np.isnan(Z["image"])))
        C = MT.Components("logistic", None).fit(rows, 0, cnn_epochs=5)
        self.assertIsNone(C.image)                                                  # the saved model has no image input


if __name__ == "__main__":
    unittest.main()
