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


class M2Groups(unittest.TestCase):
    def test_group_rules(self):
        import final_m2_groups as GR
        sh = lambda **k: dict(dict(wm_deep=0, cortex=0.8, csf=0.1, outside_brain=0, rim=0, zone_gen=1), **k)  # noqa: E731
        base = dict(z_p5=-3.0, ring_z_min=-3.2, sato_max_pct=95, pial_sd=dict(median=-1.0), share=sh())
        self.assertEqual(GR.group_of(None), "G0")
        self.assertEqual(GR.group_of(dict(base, share=sh(wm_deep=0.9), pial_sd=dict(median=-9))), "G1")
        self.assertEqual(GR.group_of(dict(base, share=sh(rim=0.4, outside_brain=0.2))), "G2")
        self.assertEqual(GR.group_of(dict(base, share=sh(wm_deep=0.6), pial_sd=dict(median=-3))), "G3")
        self.assertEqual(GR.group_of(dict(base, z_p5=-1.5)), "G4")
        self.assertEqual(GR.group_of(dict(base, z_p5=-2.2, ring_z_min=-2.8)), "G5")
        self.assertEqual(GR.group_of(dict(base, sato_max_pct=60)), "G6")
        self.assertEqual(GR.group_of(dict(base, z_p5=-2.2, ring_z_min=-2.3)), "G7")
        self.assertEqual(GR.group_of(base), "G8")
        self.assertEqual(GR.protocol(dict(field_T=1.5, slice_mm=3.0, inplane_mm=0.9)), "1.5 T, 3.0 mm slices, thick (> 2 x in-plane)")


class DTable(unittest.TestCase):
    def test_table_and_verdict(self):
        import final_d_table as DT
        def les(src, n, base, arm, rank=None):
            fb = dict(cls=base, bucket="shown_unflagged" if base == "shown" else "never_generated:zone", rank=5 if base == "shown" else None)
            return dict(source=src, lesion=n, fate=dict(BASE=fb, X=dict(cls=arm, rank=rank if arm == "shown" else None, bucket="x")))
        obj = dict(X=dict(extra=3, extra_top30=1, extra_top50=2, base_shown=10, base_shown_kept_identical=10, base_excluded=2, base_excluded_kept_identical=2))
        per = [dict(study="S1", marked=True, free_read=True, objects=obj, lesions=[les("marked", 1, "never_generated", "shown", 40), les("free_read", 1, "never_generated", "shown", 10)]),
               dict(study="S2", marked=False, free_read=True, objects=obj, lesions=[les("free_read", 1, "never_generated", "shown", 12), les("free_read", 2, "never_generated", "shown", 60),
                                                                                  les("free_read", 3, "shown", "shown", 5)])]
        t = DT.arm_table(per, "X")
        self.assertEqual(t["TUNE/all"]["b_newly_shown"]["lesions"], 1)
        self.assertEqual(t["JUDGE/all"]["b_newly_shown"]["lesions"], 2)            # S1 free-read is in a marked exam -> not in JUDGE
        self.assertEqual(t["JUDGE/all"]["d_top30"], dict(base_lesions=1, arm_lesions=2, base_patients=1, arm_patients=1))
        self.assertTrue(DT.verdict(t)["accepted"], DT.verdict(t))
        per[1]["lesions"][2]["fate"]["X"] = dict(cls="never_generated", bucket="x")   # a BASE-shown lesion lost -> rejected
        v = DT.verdict(DT.arm_table(per, "X")); self.assertFalse(v["accepted"]); self.assertIn("(a) a lesion or object lost", v["failed_because"])


if __name__ == "__main__":
    unittest.main()
