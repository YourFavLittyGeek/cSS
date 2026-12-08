"""v1 evaluation (branch claude/percival-v1-eval): nested_crossfit(score_extra=...) scores rows that are NOT training data with the fold
in which their patient is held out. Synthetic only.
  * the report and every development held-out prediction are identical with and without score_extra (nothing is fitted on extra rows);
  * an extra row of a development patient is scored by that patient's held-out fold, and equals the held-out score of an identical dev row;
  * an extra row's score does not depend on the labels of its own fold's patients only through refitting (fold assignment fixed)."""
import os as _o, sys as _s; _s.path.insert(0, _o.path.dirname(_o.path.abspath(__file__))); import _isolation; _isolation.activate()  # Phase 0: test isolation (must stay first)
import copy, os, sys, unittest
import numpy as np
_R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for _p in (os.path.join(_R, "unified_engine"), os.path.join(_R, "unified_engine", "tests")):
    if _p not in sys.path: sys.path.insert(0, _p)
from uengine.percival import nested as NS     # noqa: E402
from test_nested_leakage import make_rows      # noqa: E402

EP = 3


class TestScoreExtra(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = make_rows(n_pat=20, per=5, seed=4)
        kinds = dict(char_kinds=["logistic"], image_kinds=["pixel_logistic"], fusion_kinds=["feature"])
        cls.extra = [dict(copy.deepcopy(cls.rows[i]), y=None) for i in (0, 7, 33)] + [dict(copy.deepcopy(cls.rows[1]), patient="NEW01", y=None)]
        cls.r0, cls.a0 = NS.nested_crossfit(cls.rows, seed=0, cnn_epochs=EP, ablations=False, kinds=kinds)
        cls.r1, cls.a1 = NS.nested_crossfit(cls.rows, seed=0, cnn_epochs=EP, ablations=False, kinds=kinds, score_extra=cls.extra)

    def test_unchanged_without_effect(self):
        np.testing.assert_array_equal(self.a0["p"], self.a1["p"])
        self.assertEqual(self.r0["percival"].get("auc"), self.r1["percival"].get("auc"))
        self.assertNotIn("extra", self.a0)

    def test_extra_scored_by_heldout_fold(self):
        X = self.a1["extra"]; g = np.array([r["patient"] for r in self.rows])
        for k, i in enumerate((0, 7, 33)):
            f = X["fold"][k]; self.assertIn(g[i], set(g[self.a1["folds"][f][1]]))
            self.assertAlmostEqual(float(X["p"][k]), float(self.a1["p"][i]), places=9)          # same inputs, same fold pipeline
        self.assertTrue(0 <= X["fold"][3] < len(self.a1["folds"])); self.assertTrue(np.isfinite(X["p"][3]))
        self.assertEqual(len(X["math"]), 4)


if __name__ == "__main__":
    unittest.main()
