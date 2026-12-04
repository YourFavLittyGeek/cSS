"""reference_audit/tools/mark_attribution.py (P0 follow-up 2): exact Shapley values, review-session rule, call names,
refusal of output folders inside the project."""
import os as _o, sys as _s; _s.path.insert(0, _o.path.dirname(_o.path.abspath(__file__))); import _isolation; _isolation.activate()  # Phase 0: test isolation (must stay first)
import importlib.util
import os
import tempfile
import unittest
from datetime import datetime, timedelta

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
spec = importlib.util.spec_from_file_location("mark_attribution", os.path.join(ROOT, "reference_audit", "tools", "mark_attribution.py"))
MA = importlib.util.module_from_spec(spec); spec.loader.exec_module(MA)


class TestMarkAttribution(unittest.TestCase):
    def test_shapley_exact(self):
        # glove game: a mark returns only when BOTH A and B are off -> each gets 1/2; C is a dummy
        v = lambda S: 1.0 if {"A", "B"} <= S else 0.0  # noqa: E731
        self.assertEqual(MA.shapley(["A", "B", "C"], v), {"A": 0.5, "B": 0.5, "C": 0.0})
        # additive game: Shapley = own contribution; efficiency: values sum to v(all)
        w = {"A": 3, "B": 1, "C": 0}
        sh = MA.shapley(list(w), lambda S: float(sum(w[x] for x in S)))
        self.assertEqual(sh, {"A": 3.0, "B": 1.0, "C": 0.0})

    def test_e12_status(self):
        # production evaluation order: E1-E4, E15 come before E12; E16 ... E30 after
        self.assertEqual(MA.E12_BEFORE, ["E1", "E2", "E3", "E4", "E15"])
        self.assertEqual(MA.e12_status("excl", "E12")[0], "known_true")
        self.assertEqual(MA.e12_status("shown", "")[0], "known_false")
        for rid in ("E16", "E13", "E5", "E30"):
            self.assertEqual(MA.e12_status("excl", rid)[0], "known_false", rid)
        for rid in ("E1", "E2", "E3", "E4", "E15", "", "E99"):
            self.assertEqual(MA.e12_status("excl", rid)[0], "unknown", rid)

    def test_sessions(self):
        t0 = datetime(2026, 11, 26, 1, 0)
        times = [t0, t0 + timedelta(minutes=10), t0 + timedelta(minutes=20), t0 + timedelta(hours=5)]
        self.assertEqual(MA.session_of(t0 + timedelta(minutes=15), times), MA.session_of(t0, times))
        self.assertNotEqual(MA.session_of(t0 + timedelta(hours=5, minutes=1), times), MA.session_of(t0, times))
        self.assertIsNone(MA.session_of(None, times))

    def test_parse_and_calls(self):
        self.assertEqual(MA.t("2026-11-25 20:25:30.204").second, 30)
        self.assertEqual(MA.t("2026-11-25 20:25:30").minute, 25)
        self.assertIsNone(MA.t(""))
        self.assertEqual(MA.norm_call("Vein"), "Vessel")

    def test_refuses_inside_project(self):
        with tempfile.TemporaryDirectory() as t:
            B = os.path.join(t, "proj"); os.makedirs(os.path.join(B, "review"))
            for k in ("--out", "--cache", "--workdir"):
                args = {"--out": os.path.join(t, "o"), "--cache": os.path.join(t, "c"), "--workdir": os.path.join(t, "w")}
                args[k] = os.path.join(B, "x")
                with self.assertRaises(SystemExit):
                    MA.main(["--base", B] + [x for kv in args.items() for x in kv])


if __name__ == "__main__":
    unittest.main()
