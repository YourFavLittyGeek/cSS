"""2026-12-02 reviewer: planes stay in sync and only the outlines a reader needs are drawn. Source contract (behaviour checked in
headless Chrome during development: a click in the coronal plane moved the axial view from slice 45 to 31)."""
import os as _o, sys as _s; _s.path.insert(0, _o.path.dirname(_o.path.abspath(__file__))); import _isolation; _isolation.activate()  # Phase 0: test isolation (must stay first)
import os
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
H = open(os.path.join(ROOT, "scripts", "review_web.html")).read()
F = open(os.path.join(ROOT, "scripts", "review4.html")).read()


class TestViewerSync(unittest.TestCase):
    def test_click_in_any_plane_moves_the_others(self):
        self.assertIn('(d.mode==="pan"||d.mode==="zoom"||d.mode==="wl"||d.mode==="scroll")){cur=d.p0;', H)    # not only with the pan tool
        self.assertIn("showCross=LS(\"cross3\",true)", H)                                                    # reference lines on by default
        self.assertIn("cross:showCross&&(panes.length>1", H)                                                 # ... in multi-plane layouts

    def test_fewer_outlines_by_default(self):
        self.assertIn('showCore=LS("core3",false), showOther=LS("other3",false)', H)
        self.assertNotIn('"ALBUS re-detection of a mark · AI"', H)
        for k in ("core", "track_conf", "track_unc", "traj"):
            self.assertRegex(F, k + r':\{name:"[^"]+",col:"#[0-9a-f]+",dash:\[[^\]]*\],on:false')
        self.assertRegex(F, r'extent:\{name:"[^"]+",col:"#[0-9a-f]+",dash:\[[^\]]*\],on:true')


if __name__ == "__main__":
    unittest.main()
