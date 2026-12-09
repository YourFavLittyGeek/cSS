"""Owner 2026-12-09: ROC points for a slide (final_l.py roc). Synthetic arrays only, no MRI. Isolated."""
import os as _o, sys as _s; _s.path.insert(0, _o.path.dirname(_o.path.abspath(__file__))); import _isolation; _isolation.activate()  # Phase 0: test isolation (must stay first)
import os
import sys
import unittest

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
for p in (os.path.join(ROOT, "reference_audit", "tools"), os.path.join(ROOT, "unified_engine"), os.path.join(ROOT, "app"), os.path.join(ROOT, "scripts")):
    if p not in sys.path: sys.path.insert(0, p)


def data(n=400, seed=0):
    r = np.random.default_rng(seed); y = (r.random(n) < 0.2).astype(float); s = r.normal(size=n) + 1.5 * y
    s[:5] = np.nan; s[10:20] = 0.25                                                   # missing scores and ties
    return y, s


class Roc(unittest.TestCase):
    def test_auc_matches_engine_and_trapezoid(self):
        import final_l as FL
        from uengine.percival.meta import auc
        y, s = data()
        self.assertAlmostEqual(FL.fast_auc(y, s), auc(y, s), places=10)
        f, t, thr = FL.roc_curve(y, s)
        area = float(np.sum(np.diff(f) * (t[1:] + t[:-1]) / 2))
        self.assertAlmostEqual(area, FL.fast_auc(y, s), places=10)                     # ties = straight segments (half credit)
        self.assertEqual((f[0], t[0], f[-1], t[-1]), (0.0, 0.0, 1.0, 1.0))
        self.assertTrue(np.all(np.diff(f) >= 0) and np.all(np.diff(t) >= 0) and np.all(np.diff(thr[1:]) < 0))

    def test_thin_and_threshold_meaning(self):
        import final_l as FL
        y, s = data(3000, 1)
        f, t, thr = FL.roc_curve(y, s); ix = FL.thin(f, t)
        self.assertLessEqual(len(ix), 100); self.assertGreaterEqual(len(ix), 50); self.assertEqual((ix[0], ix[-1]), (0, len(f) - 1))
        m = np.isfinite(s); i = ix[len(ix) // 2]
        self.assertAlmostEqual(t[i], ((s[m] >= thr[i]) & (y[m] == 1)).sum() / (y[m] == 1).sum(), places=12)
        self.assertAlmostEqual(f[i], ((s[m] >= thr[i]) & (y[m] == 0)).sum() / (y[m] == 0).sum(), places=12)

    def test_operating_points(self):
        import final_l as FL
        y, s = data()
        f, t, thr = FL.roc_curve(y, s); op = FL.operating_points(f, t, thr)
        a = op["sensitivity_at_90pct_specificity"]; b = op["specificity_at_90pct_sensitivity"]; j = op["youden"]
        self.assertGreaterEqual(a["specificity"], 0.9 - 1e-4); self.assertGreaterEqual(b["sensitivity"], 0.9 - 1e-4)
        self.assertAlmostEqual(j["J"], float((t - f).max()), places=4)
        self.assertEqual(a["sensitivity"], round(FL.sens_at_fpr(f, t, 0.1), 4))

    def test_top30_point(self):
        import final_l as FL
        L = [dict(study="S1", cand_id=i, y=float(i < 3)) for i in range(40)] + [dict(study="S2", cand_id=i, y=float(i == 39)) for i in range(40)]
        U = [dict(study="S1", cand_id=99, y=None)]
        sL = np.r_[np.arange(40, 0, -1), np.arange(40, 0, -1)].astype(float); sU = np.array([100.0])
        p = FL.top30_point(L, sL, U, sU)                  # S1: the unread candidate takes one top slot -> 29 read in top; S2: its cSS ranks last
        self.assertEqual(p["css_in_top30"], 3); self.assertEqual(p["non_css_in_top30"], 26 + 30)
        self.assertAlmostEqual(p["sensitivity"], 0.75, places=4); self.assertAlmostEqual(p["specificity"], round(1 - 56 / 76, 4), places=4)


if __name__ == "__main__":
    unittest.main()
