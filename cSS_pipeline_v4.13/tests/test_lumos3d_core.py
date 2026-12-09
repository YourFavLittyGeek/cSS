"""tests/test_lumos3d_core.py - Isolated phantom unit tests for lumos3d (trace, ribbon unfolding, 3D cube, models, selection)."""
import os
import sys
import unittest

import numpy as np

_TESTS = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.abspath(os.path.join(_TESTS, ".."))
if _TESTS not in sys.path:
    sys.path.insert(0, _TESTS)
import _isolation  # noqa: E402
_isolation.activate()

for p in (_ROOT, os.path.join(_ROOT, "unified_engine"), os.path.join(_ROOT, "scripts")):
    if p not in sys.path:
        sys.path.insert(0, p)

import nibabel as nib  # noqa: E402
from uengine.percival.lumos3d import trace as LT  # noqa: E402
from uengine.percival.lumos3d import inputs as LI  # noqa: E402
from uengine.percival.lumos3d import models as LM  # noqa: E402
from uengine.percival.lumos3d import selection as LS  # noqa: E402


class TestLumosTrace(unittest.TestCase):
    def test_recovers_dark_band_along_cortex_without_wm_leak(self):
        shape = (40, 40, 20)
        vox = (1.0, 1.0, 1.0)
        x, y, z = np.meshgrid(np.arange(shape[0]), np.arange(shape[1]), np.arange(shape[2]), indexing="ij")
        # Flat pial surface at y = 20: pial_sd = y - 20 (+ CSF for y > 20, - tissue for y < 20)
        pial_sd = (y - 20.0).astype(np.float32)
        z_map = np.zeros(shape, dtype=np.float32)
        # Dark band along cortex at y in [19, 21], x in [10..30], z_sl = 10
        z_map[10:31, 19:22, 10] = -2.5
        # Deep vein in WM (y = 10) touching? No, separate, plus a vertical bridge at x=25 into WM
        z_map[25, 10:20, 10] = -2.5
        obj = np.zeros(shape, dtype=bool)
        obj[12:15, 19:22, 10] = True
        cortex = (pial_sd >= -3.0) & (pial_sd <= 0.5)

        res = LT.trace_lesion(obj, z_map, pial_sd, vox, cortex_mask=cortex, grow_z=-1.5, pial_band=(-1.0, 4.0), max_geodesic_mm=25.0)
        m = res["mask"]
        true_lesion = (np.arange(shape[0])[:, None, None] >= 10) & (np.arange(shape[0])[:, None, None] <= 30) & (np.abs(y - 20) <= 1) & (z == 10)
        dice_before = 2.0 * (obj & true_lesion).sum() / max(obj.sum() + true_lesion.sum(), 1)
        dice_after = 2.0 * (m & true_lesion).sum() / max(m.sum() + true_lesion.sum(), 1)
        self.assertLess(dice_before, 0.40)
        self.assertGreater(dice_after, 0.85)
        # Should recover x=15..30 along y=19..21
        self.assertTrue(m[28, 20, 10])
        # Should NOT leak into deep WM vein at y=12 (pial_sd = -8 < -1.0)
        self.assertFalse(m[25, 12, 10])
        self.assertGreater(res["added_voxels"], 20)

    def test_tube_continuation_stops(self):
        shape = (50, 50, 20)
        vox = (1.0, 1.0, 1.0)
        x, y, z = np.meshgrid(np.arange(shape[0]), np.arange(shape[1]), np.arange(shape[2]), indexing="ij")
        pial_sd = np.zeros(shape, dtype=np.float32)  # everything inside band to test tube rule
        z_map = np.zeros(shape, dtype=np.float32)
        # Long thin 1x1x1 tube along x from 5 to 45
        z_map[5:46, 25, 10] = -3.0
        obj = np.zeros(shape, dtype=bool)
        obj[5:9, 25, 10] = True
        cortex = np.zeros(shape, dtype=bool)  # outside cortex -> vein-like
        res = LT.trace_lesion(obj, z_map, pial_sd, vox, cortex_mask=cortex, max_geodesic_mm=40.0, stop_on_tube=True, shell_step_mm=5.0)
        self.assertIn("vein_like_continuation", res["stop_reasons"])

    def test_thick_slice_requires_inplane_overlap(self):
        shape = (20, 20, 6)
        vox = (1.0, 1.0, 3.0)
        pial_sd = np.zeros(shape, dtype=np.float32)
        z_map = np.zeros(shape, dtype=np.float32)
        obj = np.zeros(shape, dtype=bool)
        obj[5:7, 5:7, 2] = True
        # Dark voxel on slice 3 ONLY diagonally offset (no in-plane overlap)
        z_map[7:9, 7:9, 3] = -3.0
        res = LT.trace_lesion(obj, z_map, pial_sd, vox, max_geodesic_mm=20.0, thick_slice_mm=1.5, stop_on_tube=False)
        self.assertFalse(res["mask"][7, 7, 3])


class TestLumos3DInputs(unittest.TestCase):
    def test_curved_cortex_unfolds_straight_and_cube_shape(self):
        # Synthetic curved cortex: cylinder along z-axis, radius R=25 mm, center at (40, 40, 25)
        shape = (80, 80, 50)
        aff = np.eye(4, dtype=float)
        x, y, z = np.meshgrid(np.arange(shape[0]), np.arange(shape[1]), np.arange(shape[2]), indexing="ij")
        r = np.sqrt((x - 40.0) ** 2 + (y - 40.0) ** 2)
        pial_sd = (r - 25.0).astype(np.float32)  # 0 at r=25, + outward, - inward
        seg = np.where(r <= 25.0, 1001, 24).astype(np.int32)
        seg[r < 20.0] = 2  # WM inside

        # Dark band right on the curved pial surface (|r - 25| <= 1.2) around z=25, x>=40
        swi = np.full(shape, 100.0, dtype=np.float32)
        band = (np.abs(r - 25.0) <= 1.2) & (np.abs(z - 25.0) <= 1.5) & (x >= 40)
        swi[band] = 40.0

        # Candidate object: small piece of the curved band at (65, 40, 25)
        cand = np.zeros(shape, dtype=bool)
        cand[64:67, 38:43, 24:27] = True
        trace = band.copy()

        swi_img = nib.Nifti1Image(swi, aff)
        pial_img = nib.Nifti1Image(pial_sd, aff)
        seg_img = nib.Nifti1Image(seg, aff)

        out = LI.extract_candidate_inputs(swi_img, pial_img, cand, trace, seg_img=seg_img, slice_thickness_mm=2.5)
        rib = out["ribbon"]
        cube = out["cube"]
        self.assertEqual(rib.shape, (len(LI.RIBBON_CHANNELS), 64, 64, 11))
        self.assertEqual(cube.shape, (len(LI.CUBE_CHANNELS), 40, 40, 40))

        # Check that the unfolded ribbon has the dark band (negative z, ch 0) centred near n=5 (pial_sd ~ 0)
        # along the curved circumference axis u (iu in 16..48), straight along the sheet (std of argmin_n <= 1.0 step)
        z_rib = rib[0]
        n_mins = [int(np.argmin(z_rib[iu, 32, :])) for iu in range(16, 48)]
        self.assertTrue(all(n in (4, 5, 6) for n in n_mins), f"curved band did not unfold straight: {n_mins}")
        self.assertLessEqual(float(np.std(n_mins)), 1.0)
        # Slice thickness channel in cube should be 2.5 / 5.0 = 0.5
        self.assertAlmostEqual(float(cube[11, 0, 0, 0]), 0.5, places=4)


class TestLumos3DModelsAndSelection(unittest.TestCase):
    def test_param_count_forward_backward_pretrain(self):
        net = LM.Lumos3DRibbonNet(in_channels=11, context_dim=8)
        n_params = sum(p.numel() for p in net.parameters())
        self.assertGreaterEqual(n_params, 50_000)
        self.assertLessEqual(n_params, 200_000)

        import torch
        x = torch.randn(4, 11, 64, 64, 11)
        ctx = torch.randn(4, 8)
        logit, seg = net(x, ctx, return_seg=True)
        self.assertEqual(logit.shape, (4,))
        self.assertEqual(seg.shape, (4, 64, 64, 11))
        loss = logit.sum() + seg.sum()
        loss.backward()

        # 2.5-D baseline
        net25 = LM.Lumos25DRibbonNet(in_channels=11, context_dim=8)
        l25 = net25(x, ctx)
        self.assertEqual(l25.shape, (4,))

        # 3-D cube dual-input
        net_c = LM.Lumos3DCubeNet(ribbon_ch=11, cube_ch=13, context_dim=8)
        xc = torch.randn(4, 13, 40, 40, 40)
        lc, sc = net_c(x, xc, ctx, return_seg=True)
        self.assertEqual(lc.shape, (4,))
        self.assertEqual(sc.shape, (4, 64, 64, 11))

    def test_ensemble_and_shuffled_control(self):
        from uengine.percival.meta import auc as _auc
        rng = np.random.default_rng(42)
        n = 30
        X = rng.normal(0, 0.2, size=(n, 11, 64, 64, 11)).astype(np.float32)
        y = np.array([0, 1] * 15, dtype=np.float32)
        # Put clear signal in positives at n=5
        X[y == 1, 0, 28:36, 28:36, 5] = -1.5

        ens = LM.Lumos3DEnsemble(n_seeds=2, arch="3d_ribbon", epochs=5, pretrain_epochs=2, batch_size=8, device="cpu")
        ens.fit(X, y, X_unlabeled=X)
        scores, stds = ens.logit_and_std(X)
        self.assertEqual(scores.shape, (n,))
        self.assertTrue(np.all(np.isfinite(scores)))
        self.assertGreater(_auc(y, scores), 0.90)

        # Shuffled-image control: permute images across candidates (labels fixed) -> AUC must fall near 0.5
        perm = rng.permutation(n)
        X_shuf = X[perm]
        ens_s = LM.Lumos3DEnsemble(n_seeds=2, arch="3d_ribbon", epochs=5, pretrain_epochs=0, batch_size=8, device="cpu")
        ens_s.fit(X_shuf[:20], y[:20])
        shuf_scores = ens_s.logit(X_shuf[20:])
        shuf_auc = _auc(y[20:], shuf_scores)
        self.assertGreaterEqual(shuf_auc, 0.20)
        self.assertLessEqual(shuf_auc, 0.80)

    def test_selection_floor(self):
        rng = np.random.default_rng(0)
        n = 60
        y = np.array([0] * 30 + [1] * 30, dtype=float)
        fid = np.repeat(np.arange(3), 20)
        g = np.repeat(np.arange(15), 4).astype(str)
        # Pure noise scores -> CI lower bound <= 0.60 -> refused
        noise_scores = {"v1": rng.normal(0, 1, size=n), "v2": rng.normal(0, 1, size=n)}
        ch, rep, passed = LS.select_with_floor(noise_scores, y, fid, g, ["v1", "v2"], auc_floor=0.60, n_boot=100)
        self.assertIsNone(ch)
        self.assertFalse(passed)

        # Strong signal -> CI lower bound > 0.60 -> accepted
        good_scores = {"v1": noise_scores["v1"], "v2": y * 3.0 + rng.normal(0, 0.3, size=n)}
        ch2, rep2, passed2 = LS.select_with_floor(good_scores, y, fid, g, ["v1", "v2"], auc_floor=0.60, n_boot=100)
        self.assertEqual(ch2, "v2")
        self.assertTrue(passed2)


if __name__ == "__main__":
    unittest.main()
