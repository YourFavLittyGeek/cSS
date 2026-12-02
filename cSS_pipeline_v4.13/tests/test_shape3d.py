"""NOX-3D step 1 (uengine/imaging/shape3d.py): the four missing 3-D shape descriptors on phantoms of known geometry, their reliability
states, and the study record. Synthetic only; isolated. Recorded only - nothing here is a NOX predictor."""
import os as _o, sys as _s; _s.path.insert(0, _o.path.dirname(_o.path.abspath(__file__))); import _isolation; _isolation.activate()  # Phase 0: test isolation (must stay first)
import os
import sys
import unittest

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.join(ROOT, "unified_engine"))
from uengine.imaging import shape3d as S   # noqa: E402

ISO, MID, THICK = (0.5, 0.5, 0.5), (0.9, 0.9, 1.2), (0.9, 0.9, 3.0)


def grid(vox, L=60):
    n = [int(L / v) for v in vox]; return np.meshgrid(*[(np.arange(k) - k / 2 + 0.5) * v for k, v in zip(n, vox)], indexing="ij")


def sphere_patch(vox, R, t=1.5, half=12):
    X, Y, Z = grid(vox); Z = Z + R - 10; r = np.sqrt(X ** 2 + Y ** 2 + Z ** 2); return (np.abs(r - R) < t / 2) & (np.abs(X) < half) & (np.abs(Y) < half) & (Z > 0)


def cyl_patch(vox, R, t=1.5, half=12):
    X, Y, Z = grid(vox); Z = Z + R - 10; r = np.sqrt(X ** 2 + Z ** 2); return (np.abs(r - R) < t / 2) & (np.abs(X) < half) & (np.abs(Y) < half) & (Z > 0)


def wavy(vox, amp):
    X, Y, Z = grid(vox); return (np.abs(Z - amp * np.sin(2 * np.pi * X / 8)) < 0.75) & (np.abs(X) < 12) & (np.abs(Y) < 12)


def tilted(vox, deg=30):
    X, Y, Z = grid(vox); a = np.deg2rad(deg); return (np.abs(X * np.sin(a) + Z * np.cos(a)) < 0.75) & (np.abs(X) < 12) & (np.abs(Y) < 12)


def ellipsoid(vox, half=False):
    X, Y, Z = grid(vox, 40); m = (X / 12) ** 2 + (Y / 6) ** 2 + (Z / 4) ** 2 < 1; return m & (X > 0) if half else m


def tube(vox, R=20):
    X, Y, Z = grid(vox); Z = Z + R - 10; r = np.sqrt(X ** 2 + Z ** 2); return (np.abs(r - R) < 0.9) & (np.abs(Y) < 0.9) & (Z > 0) & (np.abs(X) < 14)


class TestShape3D(unittest.TestCase):
    def test_curvature_of_known_shapes(self):
        for vox in (ISO, MID, THICK):
            for R in (20, 40):
                d = S.describe(sphere_patch(vox, R), vox); self.assertEqual(d["kind"], "sheet")
                self.assertAlmostEqual(d["bend_k1_inv_mm"], 1 / R, delta=0.35 / R, msg=(vox, R)); self.assertAlmostEqual(d["bend_k2_inv_mm"], 1 / R, delta=0.35 / R)
                self.assertGreater(d["bend_gauss"], 0)                                     # dome, not saddle
            c = S.describe(cyl_patch(vox, 20), vox)
            self.assertAlmostEqual(c["bend_k1_inv_mm"], 0.05, delta=0.0175); self.assertLess(abs(c["bend_k2_inv_mm"]), 0.005)
            f = S.describe(tilted(vox), vox); self.assertLess(f["bend_mean_inv_mm"], 0.003, vox)
            t = S.describe(tube(vox), vox); self.assertEqual(t["kind"], "line"); self.assertAlmostEqual(t["bend_k1_inv_mm"], 0.05, delta=0.0175)

    def test_roughness_separates_waves_from_smooth_bending(self):
        smooth = [S.describe(m, ISO)["roughness_mm"] for m in (wavy(ISO, 0), sphere_patch(ISO, 20), cyl_patch(ISO, 20))]
        wave = S.describe(wavy(ISO, 1.0), ISO)
        self.assertGreater(wave["roughness_mm"], 0.4); self.assertLess(max(smooth), 0.25); self.assertEqual(wave["state"]["roughness_mm"], "reliable")
        w3 = S.describe(wavy(THICK, 1.0), THICK)
        self.assertEqual(w3["state"]["roughness_mm"], "acquisition_limited")             # 3 mm slices across the band: staircase, flagged

    def test_medial_surface_area_and_holes(self):
        for vox in (ISO, MID):
            X, Y, Z = grid(vox); flat = wavy(vox, 0); true = float(np.sum(np.abs(X[:, :, 0]) < 12, 0).max() * vox[0]) ** 2
            d = S.describe(flat, vox); self.assertAlmostEqual(d["medial_area_mm2"], true, delta=0.08 * true); self.assertEqual(d["medial_hole_frac"], 0.0)
            holed = flat & ~((X ** 2 + Y ** 2) < 16); h = S.describe(holed, vox)
            self.assertAlmostEqual(h["medial_hole_frac"], 16 * np.pi / true, delta=0.03)
        self.assertEqual(S.describe(tilted(THICK), THICK)["state"]["medial_area_mm2"], "acquisition_limited")

    def test_asymmetry(self):
        for vox in (ISO, MID):
            self.assertLess(S.describe(ellipsoid(vox), vox)["asym_skew"], 0.05)
            self.assertGreater(S.describe(ellipsoid(vox, half=True), vox)["asym_skew"], 0.3)
            self.assertLess(S.describe(sphere_patch(vox, 20), vox)["asym_skew"], 0.05)      # a dome is bent, not asymmetric

    def test_states(self):
        e = S.describe(ellipsoid(ISO), ISO); self.assertEqual(e["kind"], "compact")
        self.assertEqual(e["state"]["bend_k1_inv_mm"], "unavailable"); self.assertEqual(e["state"]["roughness_mm"], "unavailable")
        tiny = np.zeros((5, 5, 5), bool); tiny[2, 2, 1:4] = True; t = S.describe(tiny, ISO)
        self.assertTrue(all(v == "unavailable" for v in t["state"].values())); self.assertTrue(all(t[d] is None for d in S.DESCRIPTORS))
        tb = S.describe(tube(ISO), ISO); self.assertEqual(tb["state"]["medial_area_mm2"], "unavailable")   # sheet descriptors only for sheets
        for d in (S.describe(sphere_patch(MID, 20), MID),):
            self.assertEqual(set(d["state"]), set(S.DESCRIPTORS)); self.assertTrue(set(d["state"].values()) <= {"reliable", "acquisition_limited", "unavailable"})

    def test_study_record_follows_the_extent(self):
        import tempfile, shutil, json, nibabel as nib
        from scipy import ndimage as ndi
        from uengine.imaging import synthetic_images as SI, refine as RF
        B = tempfile.mkdtemp(prefix="shape3d_")
        try:
            SI.write_study(B, "SYN01"); C = nib.load(os.path.join(B, "review", "SYN01_candidates.nii.gz")); os.makedirs(os.path.join(B, "work"), exist_ok=True)
            nib.save(nib.Nifti1Image(ndi.binary_dilation(np.asarray(C.dataobj) > 0, iterations=2).astype(np.uint8), C.affine), os.path.join(B, "work", "SYN01_dark.nii.gz"))
            self.assertIsNone(S.run(B, "SYN01"))                                            # no extent yet: nothing is made up
            RF.run(B, "SYN01"); rec = S.run(B, "SYN01"); cur = S.current(B, "SYN01")
            self.assertEqual(rec["version"], S.VERSION); self.assertEqual(cur["measures"], json.loads(json.dumps(rec["measures"])))
            ids = {str(int(i)) for i in np.unique(np.asarray(C.dataobj)) if i > 0}; self.assertEqual(set(rec["measures"]), ids)
            xp = RF.current(B, "SYN01")["path"]; X = nib.load(xp); a = np.asarray(X.dataobj).copy(); a[a == int(min(ids, key=int))] = 0
            nib.save(nib.Nifti1Image(a, X.affine, X.header), xp)
            self.assertIsNone(S.current(B, "SYN01"))                                        # the extent changed: the record is stale
        finally: shutil.rmtree(B, ignore_errors=True)

    def test_recorded_only(self):
        src = open(os.path.join(ROOT, "unified_engine", "uengine", "percival", "meta.py")).read()
        for d in S.DESCRIPTORS: self.assertNotIn(d, src)                                   # not a NOX predictor


if __name__ == "__main__":
    unittest.main()
