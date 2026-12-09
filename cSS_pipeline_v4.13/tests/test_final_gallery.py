"""FINAL JOB part M3 (2026-12-09): reference_audit/tools/final_gallery.py on synthetic arrays only. Isolated.
lost() picks every lesion whose BASE fate is not shown; render() writes one PNG with 3 planes x (SWI | overlays) for a synthetic lesion;
the M2 text carries the bucket and numbers; the tool refuses a gallery / work folder inside the project."""
import os as _o, sys as _s; _s.path.insert(0, _o.path.dirname(_o.path.abspath(__file__))); import _isolation; _isolation.activate()  # Phase 0: test isolation (must stay first)
import os
import sys
import tempfile
import unittest

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "reference_audit", "tools"))


class FakeMaps:
    def __init__(self):
        sh = (60, 70, 40); r = np.random.default_rng(0)
        self.Ic = (100 + r.normal(0, 5, sh)).astype(np.float32); self.z = r.normal(0, 1, sh).astype(np.float32)
        self.masks = np.zeros(sh, np.uint8); self.masks[10:50, 10:60, 5:35] |= 1 | 16
        self.vox = np.array([0.8, 0.8, 1.2])


class Gallery(unittest.TestCase):
    def test_lost_render_text_and_refusal(self):
        import final_gallery as FG
        per = dict(study="S1", lesions=[dict(source="marked", lesion=1, fate=dict(BASE=dict(cls="shown", bucket="shown_unflagged"))),
                                        dict(source="marked", lesion=2, n_marks=1, lobe="parietal",
                                             fate=dict(BASE=dict(cls="never_generated", bucket="never_generated:darkness", stage="not dark")),
                                             m2=dict(z_min=-1.2, share=dict(cortex=0.6))),
                                        dict(source="free_read", lesion=1, fate=dict(BASE=dict(cls="removed_by_gate", bucket="removed_by_gate")))])
        L = FG.lost(per)
        self.assertEqual([(x["source"], x["lesion"]) for x in L], [("marked", 2), ("free_read", 1)])
        txt = FG.numbers_text(L[0])
        self.assertIn("never_generated:darkness", txt); self.assertIn("z_min=-1.2", txt); self.assertIn('"cortex": 0.6', txt)
        M = FakeMaps(); M.Ic[28:32, 30:40, 18:21] = 40; M.z[28:32, 30:40, 18:21] = -6
        fp = np.argwhere(M.Ic == 40)
        shown = np.zeros(M.Ic.shape, np.int32); shown[20:23, 20:30, 15:20] = 1
        d = tempfile.mkdtemp(prefix="gal_"); p = os.path.join(d, "x.png")
        FG.render(p, M, fp, shown, np.zeros_like(shown), "S1 marked lesion 2", txt)
        self.assertTrue(os.path.exists(p)); self.assertGreater(os.path.getsize(p), 10000)
        self.assertEqual(FG.TAGS, ["real cSS, clearly visible", "real but faint", "mark misplaced", "not cSS on second look", "unsure"])
        proj = tempfile.mkdtemp(prefix="proj_")
        os.makedirs(os.path.join(proj, "review"))
        with self.assertRaises(SystemExit):
            FG.main(["--base", proj, "--m-out", d, "--workdir", os.path.join(proj, "w"), "--gallery", os.path.join(proj, "g")])


if __name__ == "__main__":
    unittest.main()
