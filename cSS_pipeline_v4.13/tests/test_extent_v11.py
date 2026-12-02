"""albus-extent/1.1 (2026-12-02 ALBUS audit findings 4-8): thickness, cap share, assignment, barriers, length. Synthetic phantoms only;
isolated. Each test is the case that showed the 1.0 defect."""
import os as _o, sys as _s; _s.path.insert(0, _o.path.dirname(_o.path.abspath(__file__))); import _isolation; _isolation.activate()  # Phase 0: test isolation (must stay first)
import os
import sys
import unittest

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.join(ROOT, "unified_engine"))
from uengine.imaging import refine as RF   # noqa: E402

VOXES = ((0.5, 0.5, 0.5), (0.9, 0.9, 1.2), (0.5, 0.5, 2.0), (0.9, 0.9, 3.0))


def grid(vox, mm=(40, 40, 40)):
    n = [int(round(m / v)) for m, v in zip(mm, vox)]; c = [np.arange(k) * v - k * v / 2 for k, v in zip(n, vox)]
    return np.meshgrid(*c, indexing="ij")


class TestExtentV11(unittest.TestCase):
    def test_thickness_is_continuous(self):
        """1.0: 0.5 / 1 / 1.5 / 2 mm slabs all read 1.0 mm (2 x median edge distance, voxel-quantised)"""
        vox = (0.5, 0.5, 0.5); X, Y, Z = grid(vox)
        got = []
        for t in (0.5, 1.5, 2.5, 3.5, 5.5, 7.5):                                             # odd voxel counts at 0.5 mm
            dark = (np.abs(X) < t / 2 + 0.01) & (np.abs(Y) < 10) & (np.abs(Z) < 10); core = (np.abs(X) < 0.3) & (np.abs(Y) < 9) & (np.abs(Z) < 9) & dark
            _, M = RF.refine(core.astype(int), dark, np.ones(dark.shape, np.float32), vox); th = M[1]["thickness_mm"]; got.append(th)
            tv = dark.any(axis=(1, 2)).sum() * vox[0]; L = dark.any(axis=(0, 2)).sum() * vox[1]          # the voxelised truth
            self.assertAlmostEqual(th, tv / (1 + 2 * tv / L), delta=0.1 * tv + 0.05, msg=(t, tv, th))
        self.assertEqual(len(set(got)), len(got)); self.assertTrue(all(a < b for a, b in zip(got, got[1:])))          # monotone, no plateaus

    def test_cap_share_does_not_depend_on_slice_thickness(self):
        """1.0: the same geometry read 0.15 / 0.29 / 0.53 / 0.76 across voxel sizes. 1.1: bounded by the image -> ~0 everywhere;
        stopped by the limit all round -> high everywhere"""
        for vox in VOXES:
            X, Y, Z = grid(vox); R = np.sqrt(X ** 2 + Y ** 2 + Z ** 2); core = R < max(vox) * 1.01
            _, M = RF.refine(core.astype(int), R < 3.5, np.ones(R.shape, np.float32), vox); self.assertLess(M[1]["cap_frac"], 0.05, vox)   # dark blob ends inside 5 mm
            _, M = RF.refine(core.astype(int), R < 15, np.ones(R.shape, np.float32), vox); self.assertGreater(M[1]["cap_frac"], 0.9, vox)  # dark goes on: the limit stopped it
            self.assertTrue(M[1]["leak_warning"])

    def test_assignment_by_reach_not_straight_line(self):
        """1.0 Voronoi: band A voxels nearer core B across a non-dark gap belonged to nobody (300 / 1500 lost)"""
        vox = (0.5, 0.5, 0.5); X, Y, Z = grid(vox)
        bandA = (np.abs(X + 1.5) < 1.0) & (np.abs(Y) < 8) & (np.abs(Z) < 3)                # band A along y, near the gap
        coreA = bandA & (np.abs(Y + 6) < 1.0); coreB = (np.abs(X - 1.5) < 0.6) & (np.abs(Y - 4) < 1.0) & (np.abs(Z) < 2)   # B across a 1.5 mm non-dark gap
        lab = coreA.astype(int) + 2 * coreB.astype(int); dark = bandA | coreB
        ext, M = RF.refine(lab, dark, np.ones(lab.shape, np.float32), vox)
        own = np.abs(Y + 6) <= 5.0                             # band A within 5 mm of core A along the band
        self.assertTrue((ext[bandA & own] == 1).all())                                     # every reachable band-A voxel is A's
        self.assertFalse((ext[bandA] == 2).any())                                          # nothing of A goes to B across the gap

    def test_excluded_objects_are_barriers(self):
        vox = (0.5, 0.5, 0.5); X, Y, Z = grid(vox); R = np.sqrt(X ** 2 + Y ** 2 + Z ** 2)
        core = R < 0.6; dark = R < 4.5; excl = (X > 1.5) & dark
        e0, _ = RF.refine(core.astype(int), dark, np.ones(R.shape, np.float32), vox)
        e1, _ = RF.refine(core.astype(int), dark, np.ones(R.shape, np.float32), vox, barrier=excl)
        self.assertTrue((e0[excl] == 1).any()); self.assertFalse((e1[excl] == 1).any()); self.assertTrue((e1[dark & ~excl & (R < 4.4)] == 1).all())

    def test_fortran_ordered_inputs_give_the_same_extent(self):
        """real NIfTI arrays are Fortran-ordered; a mixed layout once made the watershed stop at the core"""
        vox = (0.9, 0.9, 1.2); X, Y, Z = grid(vox); R = np.sqrt(X ** 2 + Y ** 2 + Z ** 2); core = (R < 1.0).astype(np.int16); dark = R < 4.0
        e0, M0 = RF.refine(core, dark, np.ones(R.shape, np.float32), vox)
        for bar in (None, np.zeros(R.shape, bool), np.asfortranarray(np.zeros(R.shape, bool))):
            e1, M1 = RF.refine(np.asfortranarray(core), np.asfortranarray(dark), np.asfortranarray(np.ones(R.shape, np.float32)), vox, barrier=bar)
            self.assertTrue((e0 == e1).all()); self.assertEqual(M0[1]["extent_vox"], M1[1]["extent_vox"]); self.assertGreater(M1[1]["extent_vox"], 3 * M1[1]["core_vox"])

    def test_extent_length_counts_the_end_voxels(self):
        vox = (0.9, 0.9, 3.0); X, Y, Z = grid(vox)
        core = (np.abs(X) < 0.45) & (np.abs(Y) < 0.45) & (Z >= 0) & (Z < 6)                 # 2 slices of 3 mm
        _, M = RF.refine(core.astype(int), core, np.ones(core.shape, np.float32), vox)
        self.assertGreaterEqual(M[1]["extent_mm"], 6.0); self.assertEqual(M[1]["extent_slices"], 2)

    def test_study_run_uses_excluded_objects_and_current_returns_the_extent(self):
        import tempfile, shutil, nibabel as nib
        from scipy import ndimage as ndi
        from uengine.imaging import synthetic_images as SI
        B = tempfile.mkdtemp(prefix="ext11_")
        try:
            SI.write_study(B, "SYN01"); C = nib.load(os.path.join(B, "review", "SYN01_candidates.nii.gz")); os.makedirs(os.path.join(B, "work"), exist_ok=True)
            nib.save(nib.Nifti1Image(ndi.binary_dilation(np.asarray(C.dataobj) > 0, iterations=2).astype(np.uint8), C.affine), os.path.join(B, "work", "SYN01_dark.nii.gz"))
            rec = RF.run(B, "SYN01"); cur = RF.current(B, "SYN01")
            self.assertEqual(os.path.basename(cur["path"]), "SYN01_candidates_extent.nii.gz")          # (a shadowed name once returned the excluded map)
            self.assertEqual("excl" in rec["inputs"], os.path.exists(os.path.join(B, "review", "SYN01_excluded.nii.gz")))
            X = np.asarray(nib.load(cur["path"]).dataobj); L = np.asarray(C.dataobj)
            for i in np.unique(L[L > 0]): self.assertTrue(((X == i) | (L != i)).all())                    # every core is inside its own extent
        finally: shutil.rmtree(B, ignore_errors=True)

    def test_version_and_rule(self):
        self.assertEqual(RF.VERSION, "albus-extent/1.1"); self.assertEqual(RF.GROW_MM, 5.0)                           # the 5 mm rule is not changed


if __name__ == "__main__":
    unittest.main()
