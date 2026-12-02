"""tools/segmentation_geometry_audit.py (2026-12-01): the audit reproduces the production extent exactly, its statistics are correct, and it is
read only (nothing in the project is written). Synthetic data only; isolated (tests/_isolation.py)."""
import os as _o, sys as _s; _s.path.insert(0, _o.path.dirname(_o.path.abspath(__file__))); import _isolation; _isolation.activate()  # Phase 0: test isolation (must stay first)
import hashlib
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

import nibabel as nib
import numpy as np
from scipy import ndimage as ndi

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
for p in (os.path.join(ROOT, "unified_engine"), os.path.join(ROOT, "tools")):
    if p not in sys.path: sys.path.insert(0, p)
import segmentation_geometry_audit as A                      # noqa: E402
from uengine.imaging import refine as RF                     # noqa: E402


def tree_sha(d):
    h = hashlib.sha256()
    for root, _, files in sorted(os.walk(d)):
        for f in sorted(files):
            p = os.path.join(root, f); h.update(p.encode()); h.update(open(p, "rb").read())
    return h.hexdigest()


class TestAudit(unittest.TestCase):
    def test_growth_rule_equals_production_and_limits_are_monotone(self):
        core, dark, truth, ves, vx = A.phantom(2.0, 0.0, (0.5, 0.5, 2.0), 0)
        swi = np.where(dark, 0.3, 1.0).astype(np.float32)
        F = A.Field(core, dark, vx); e, M = RF.refine_v10(core, dark, swi, vx)
        self.assertTrue((F.grow(RF.GROW_MM) == e).all())
        self.assertEqual(A.measures(e == 1, core == 1, swi, vx, F.dist), {k: M[1][k] for k in A.MEAS})
        v = [int((F.grow(g) == 1).sum()) for g in A.FIXED]; self.assertEqual(v, sorted(v))        # a larger limit never shrinks the extent
        self.assertTrue(((F.grow(8.0) == 1) & ves).any())                                         # a touching vessel IS captured (the leak)

    def test_icc_and_spearman(self):
        a = np.arange(20, dtype=float)
        self.assertAlmostEqual(A.icc_a1(a, a), 1.0); self.assertLess(A.icc_a1(a, a + 10), 0.75)    # absolute agreement penalises a bias
        self.assertAlmostEqual(A.spearman(a, a ** 3), 1.0); self.assertIsNone(A.icc_a1(a[:3], a[:3]))

    def test_read_only_and_refuses_output_inside_the_project(self):
        from uengine.imaging import synthetic_images as SI
        B = tempfile.mkdtemp(prefix="sga_proj_"); out = tempfile.mkdtemp(prefix="sga_out_")
        try:
            SI.write_study(B, "SYN01"); C = nib.load(os.path.join(B, "review", "SYN01_candidates.nii.gz")); lab = np.asarray(C.dataobj)
            os.makedirs(os.path.join(B, "work"), exist_ok=True)
            nib.save(nib.Nifti1Image(ndi.binary_dilation(lab > 0, iterations=2).astype(np.uint8), C.affine), os.path.join(B, "work", "SYN01_dark.nii.gz"))
            before = tree_sha(B)
            r = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "segmentation_geometry_audit.py"), B, os.path.join(B, "audit")], capture_output=True, text=True)
            self.assertNotEqual(r.returncode, 0); self.assertIn("outside the project", r.stdout + r.stderr)
            res = A.shell_part(B, ["SYN01"], out, robust_max=1)
            self.assertEqual(res["candidates"], len(np.unique(lab)) - 1)
            self.assertEqual(res["robustness"]["repeat"]["extent_mm3"]["icc_a1"], 1.0)             # exact repeat
            self.assertEqual(res["robustness"]["translation"]["extent_mm3"]["median_rel_change"], 0.0)
            self.assertEqual(tree_sha(B), before)                                                   # the project is untouched
        finally: shutil.rmtree(B, ignore_errors=True); shutil.rmtree(out, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
