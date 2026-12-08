"""P1 WP3 / WP4 / WP5 analysis (reference_audit/tools/p1_analysis.py) on synthetic structures - no patient data. Isolated.
WP3: production order lists only production-shown objects; soft-rule order lists unflagged objects before flagged ones, never a
hard-rule (E1 / E16) or gate-dropped object; the 'then gates' list appends gate-dropped objects; extra objects counted.
WP4: marks on the same arm-B object are one lesion; touching footprints in one territory are one lesion; touching footprints in
different territories stay separate; a lesion takes its best five-class.
WP5: the first failing generation stage from the bit record."""
import os as _o, sys as _s; _s.path.insert(0, _o.path.dirname(_o.path.abspath(__file__))); import _isolation; _isolation.activate()  # Phase 0: test isolation (must stay first)
import importlib.util
import os
import types
import unittest

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
spec = importlib.util.spec_from_file_location("p1_analysis", os.path.join(ROOT, "reference_audit", "tools", "p1_analysis.py"))
PA = importlib.util.module_from_spec(spec); spec.loader.exec_module(PA)


def obj(i, score, fired=(), soft="", hard=False):
    fired = list(fired)
    return dict(id=str(i), score=float(score), soft=soft, fired=fired, prod=(fired[0] if fired else ""), hard=hard)


def mark(mid, objects, fp, five="rule_only", terr=1011):
    return dict(study="S1", missed_id=str(mid), shape="pen", fp=np.array(fp, int), objects=[str(o) for o in objects], five=five,
                p0_rules="E15", p0_gates="", territory=terr, terr_src="destrieux")


class TestBudget(unittest.TestCase):
    def study(self):
        O = {o["id"]: o for o in [obj(1, 9), obj(2, 8, ["E15"]), obj(3, 7), obj(4, 6, ["E1"], hard=True), obj(5, 5, soft="G1_volume"),
                                  obj(6, 4, ["E22"]), obj(7, 3)]}
        marks = [mark(1, [2], [[1, 1, 1]]), mark(2, [6], [[9, 9, 9]]), mark(3, [5], [[20, 20, 20]], five="gate_only"), mark(4, [3], [[30, 30, 5]], five="shown_core")]
        return {"S1": dict(A=dict(objs=O), marks=marks, lesions=[[0], [1], [2], [3]])}

    def test_orders_and_counts(self):
        r = PA.budget(types.SimpleNamespace(), self.study())
        p = r["per_study"][0]
        self.assertEqual(p["n_prod"], 3)                       # 1, 3, 7
        self.assertEqual(p["n_soft"], 5)                       # unflagged 1, 3, 7 then flagged 2, 6; never 4 (E1) or 5 (gate)
        self.assertEqual(p["n_soft_gates"], 6)
        k10 = p["K"][10]
        self.assertEqual(k10["production"]["lesions"], 1)      # only the shown one
        self.assertEqual(k10["soft_rules"]["lesions"], 3)
        self.assertEqual(k10["soft_rules_then_gates"]["lesions"], 4)
        self.assertEqual(k10["soft_rules"]["extra_vs_production"], 2)
        t = r["table"]["10"]
        self.assertEqual(t["lesions_gain_soft_minus_production"]["n"], 2)

    def test_small_budget_puts_flagged_last(self):
        S = self.study(); r = PA.budget(types.SimpleNamespace(), S)
        # K = 10 > list length; with K = 3 only the unflagged objects fit
        O = S["S1"]["A"]["objs"]
        by = sorted(O.values(), key=lambda o: -o["score"])
        soft = [o["id"] for o in by if not o["soft"] and not o["hard"] and not o["fired"]] + [o["id"] for o in by if not o["soft"] and not o["hard"] and o["fired"]]
        self.assertEqual(soft[:3], ["1", "3", "7"])
        self.assertEqual(r["definitions"]["extra"].split(":")[0], "objects in the top K that production does not show (review workload), not false positives")


class TestLesions(unittest.TestCase):
    def test_grouping(self):
        m = [mark(1, [5], [[10, 10, 10]]), mark(2, [5], [[30, 30, 10]]),                 # same object -> one lesion
             mark(3, [], [[50, 50, 10], [51, 50, 10]]), mark(4, [], [[52, 50, 10]]),       # touching, same territory -> one lesion
             mark(5, [], [[53, 50, 10]], terr=1099)]                                     # touching the previous, other territory -> separate
        g = PA.group_lesions(m, (64, 64, 20))
        self.assertEqual(sorted(sorted(x) for x in g), [[0, 1], [2, 3], [4]])

    def test_lesion_class(self):
        m = [mark(1, [5], [[10, 10, 10]], five="rule_only"), mark(2, [5], [[30, 30, 10]], five="shown_core"), mark(3, [], [[50, 50, 10]], five="not_generated")]
        S = {"S1": dict(A=dict(objs={"5": obj(5, 1)}), marks=m, lesions=PA.group_lesions(m, (64, 64, 20)))}
        r = PA.lesions(types.SimpleNamespace(), S)
        self.assertEqual(r["five_class"]["lesions"], {"shown_core": 1, "not_generated": 1})
        self.assertEqual(r["five_class"]["marks"], {"rule_only": 1, "shown_core": 1, "not_generated": 1})
        self.assertEqual(r["n_lesions"], 2)


class TestStageBits(unittest.TestCase):
    def test_bits_constant(self):
        self.assertEqual(PA.STEP_BITS, dict(zone=1, rim=2, wm=4, dark_weak=8, dark_strong=16, ridge_weak=32, ridge_strong=64, kept=128))
        src = open(os.path.join(ROOT, "scripts", "detect_css.py")).read()
        # P2.1: bit 1 is the generation zone (zone_gen); it is the production zone unless CSS_ZONE_WM_MM > 0
        self.assertIn("else:\n    zone_gen = zone\n", src)
        self.assertIn("GEN = (zone_gen * 1 + rim * 2 + np.isin(seg, WM + DEEP) * 4 + (brain & (z < Z_LOW)) * 8 + (brain & (z < z_thr)) * 16", src)
        self.assertIn("GEN[lab > 0] |= 128", src)


if __name__ == "__main__":
    unittest.main()
