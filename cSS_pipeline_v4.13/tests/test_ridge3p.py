"""CSS_RIDGE3P (ALBUS detection audit finding 1): coronal / sagittal ridge where the surface is flat to the slices. Phantoms only."""
import os as _o, sys as _s; _s.path.insert(0, _o.path.dirname(_o.path.abspath(__file__))); import _isolation; _isolation.activate()  # Phase 0: test isolation (must stay first)
import os, sys, unittest
import numpy as np
from skimage.filters import sato
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.join(ROOT, "scripts"))
import css_ridge3p as R3                                                  # noqa: E402

SIG = (0.6, 1.2, 1.8)


def sheet(vox, tilt, thick=1.5, L=32):
    n = [int(L / v) for v in vox]
    X, Y, Z = np.meshgrid(*[(np.arange(k) - k / 2) * v for k, v in zip(n, vox)], indexing="ij")
    t = np.deg2rad(tilt); nrm = np.array([np.sin(t), 0, np.cos(t)])        # tilt 0 = sheet parallel to the axial slices
    d = X * nrm[0] + Y * nrm[1] + Z * nrm[2]; half = 0.5 * np.abs(np.array(vox) @ np.abs(nrm))
    frac = np.clip((np.minimum(d + half, thick / 2) - np.maximum(d - half, -thick / 2)) / (2 * half), 0, 1)
    img = (100 - 60 * frac + np.random.default_rng(0).normal(0, 3, frac.shape)).astype(np.float32)
    ins = (frac >= 0.5 * frac.max()) & (np.abs(X) < 10) & (np.abs(Y) < 10) & (np.abs(Z) < 10)
    return img, ins, np.full(img.shape, nrm[2], np.float32)


def passes(vox, tilt):
    img, ins, nz = sheet(vox, tilt); sp = [max(.5, m / np.sqrt(vox[0] * vox[1])) for m in SIG]
    Rax = np.stack([sato(img[:, :, k], sigmas=sp, black_ridges=True) for k in range(img.shape[2])], 2)
    shell = np.ones(img.shape, bool); hi, lo, st = R3.ridge_pass(Rax, img, vox, SIG, shell, nz, 85, 80)
    return float((Rax > np.percentile(Rax, 85))[ins].mean()), float(hi[ins].mean()), Rax, hi, lo, st


class TestRidge3P(unittest.TestCase):
    def test_flat_band_now_seeded_at_every_tilt_and_slice_thickness(self):
        for vox in ((0.5, 0.5, 2.0), (0.9, 0.9, 3.0)):
            ax0, new0 = passes(vox, 0)[:2]
            self.assertLess(ax0, 0.3, vox)                                 # the defect: axial-only ridge misses a band parallel to the slices
            for tilt in (0, 15, 30, 60, 90):
                self.assertGreaterEqual(passes(vox, tilt)[1], 0.9, (vox, tilt))

    def test_superset_of_axial_seeds_and_steep_surfaces_unchanged(self):
        ax, new, Rax, hi, lo, st = passes((0.9, 0.9, 1.2), 90)
        self.assertTrue(np.all(hi[Rax > np.percentile(Rax, 85)]))          # never removes a production ridge voxel
        self.assertEqual(st["flat_shell_frac"], 0.0); self.assertEqual(st["added_hi_shell_frac"], 0.0)   # steep surface: nothing added
        self.assertTrue(np.all(hi <= lo))                                  # strong pass is a subset of weak pass

    def test_anisotropic_planes_use_mm_scales(self):
        img, ins, nz = sheet((0.9, 0.9, 3.0), 0)
        P = R3.plane_ridge(img, (0.9, 0.9, 3.0), SIG, 1)
        self.assertGreater(np.median(P[ins]), 5 * np.median(P[~ins]))     # coronal planes see the flat band as a line

    def test_runner_patches_the_pinned_detector_only(self):
        import hashlib, importlib.util
        sp = importlib.util.spec_from_file_location("r3p_runner", os.path.join(ROOT, "scripts", "detect_css_ridge3p.py")); m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m)
        sys.path.insert(0, os.path.join(ROOT, "unified_engine")); from uengine import provenance as pv
        det = open(os.path.join(ROOT, "scripts", "detect_css.py"), "rb").read()
        self.assertEqual(hashlib.sha256(det).hexdigest(), pv.DETECTOR_SHA256); self.assertEqual(m.PINNED, pv.DETECTOR_SHA256)   # production untouched
        src = m.patched_source(); compile(src, "detect_css.py", "exec")                       # every anchor matched exactly once
        self.assertIn("& ~_buf", src); self.assertIn("RIDGE3P_BUF_MM = max(MERGE_GAP_MM, V53_GAP_MM) + float(np.linalg.norm(vox)) + 0.5", src)
        self.assertNotIn("css_ridge3p", det.decode())


if __name__ == "__main__":
    unittest.main()
