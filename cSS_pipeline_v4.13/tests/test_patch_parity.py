"""IDEAS_FROM_UNIVERSAL_BRAIN 10.5: preparation parity. The same candidate must give the SAME LUMOS input whichever route makes its patch:
the whole-study route used by training gather and scoring (patches.extract_study -> app _maps) and the per-object route used for marks,
extents and the second look (patches.extract_objects). Synthetic study only (synthetic_images.write_study). Isolated."""
import os as _o, sys as _s; _s.path.insert(0, _o.path.dirname(_o.path.abspath(__file__))); import _isolation; _isolation.activate()  # Phase 0: test isolation (must stay first)
import os
import shutil
import sys
import tempfile
import unittest
from unittest import mock

import nibabel as nib
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
for p in (os.path.join(ROOT, "unified_engine"), os.path.join(ROOT, "app"), os.path.join(ROOT, "scripts")):
    if p not in sys.path: sys.path.insert(0, p)


class Parity(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from uengine.imaging import synthetic_images as SI
        cls.B = tempfile.mkdtemp(prefix="parity_"); SI.write_study(cls.B, "SYN01")
        cls.lab = np.asarray(nib.load(os.path.join(cls.B, "review", "SYN01_candidates.nii.gz")).dataobj)
        cls.ids = sorted(int(i) for i in np.unique(cls.lab) if i > 0)

    @classmethod
    def tearDownClass(cls): shutil.rmtree(cls.B, ignore_errors=True)

    def test_study_route_equals_object_route(self):
        from uengine.imaging import patches as PT
        from uengine.percival.cnn import patch_maps
        S = PT.extract_study(self.B, "SYN01")["patches"]
        O = PT.extract_objects(self.B, "SYN01", {i: self.lab == i for i in self.ids})
        self.assertFalse(O["skipped"]); self.assertTrue(self.ids)
        for i in self.ids:
            a, b = S[("candidates", i)], O["patches"][i]
            for k in ("image_swi", "valid_swi", "object_mask"):
                np.testing.assert_array_equal(np.asarray(a[k]), np.asarray(b[k]), err_msg=f"candidate {i}: {k} differs between routes")
            ma, mb = patch_maps(a), patch_maps(b)
            self.assertIsNotNone(ma); np.testing.assert_array_equal(ma, mb)

    def test_app_scoring_route_equals_extractor(self):
        import percival_gui as PG
        from uengine.imaging import patches as PT
        from uengine.percival.cnn import patch_maps
        with mock.patch.dict(PG.CTX, {"B": self.B, "label": lambda s: s}):
            A = PG._maps("SYN01")
        S = PT.extract_study(self.B, "SYN01")["patches"]
        self.assertEqual(sorted(A), self.ids)
        for i in self.ids: np.testing.assert_array_equal(A[i], patch_maps(S[("candidates", i)]))

    def test_repeat_is_byte_identical(self):
        from uengine.imaging import patches as PT
        r1 = {(r["list"], r["obj_id"]): r.get("patch_sha") for r in PT.extract_study(self.B, "SYN01")["rows"] if r["status"] == "ok"}
        r2 = {(r["list"], r["obj_id"]): r.get("patch_sha") for r in PT.extract_study(self.B, "SYN01")["rows"] if r["status"] == "ok"}
        self.assertEqual(r1, r2); self.assertTrue(all(r1.values()))


if __name__ == "__main__":
    unittest.main()
