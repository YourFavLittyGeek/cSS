"""P1 WP2 D2 (owner decision: on by default; CSS_PERCIVAL_D2=0 = production): with D2 on a training cycle never reads the internal-validation (locked test) or lockbox partitions,
records a development-only internal check, and stored test blocks are labelled 'historical, not independent'. With the flag off
(production) train_cycle still evaluates the locked test cohort exactly as before. Synthetic rows only. Isolated."""
import os as _o, sys as _s; _s.path.insert(0, _o.path.dirname(_o.path.abspath(__file__))); import _isolation; _isolation.activate()  # Phase 0: test isolation (must stay first)
import os
import sys
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
for p in (os.path.join(ROOT, "app"), os.path.join(ROOT, "unified_engine")):
    if p not in sys.path: sys.path.insert(0, p)
from uengine.percival import meta as MT        # noqa: E402
from test_lumos_missed_marks import rows_and_marks          # noqa: E402


class Poison(dict):
    """a locked-test row: only its partition marker may be read"""
    def _no(self, k):
        if k != "test":
            raise AssertionError(f"train_cycle read '{k}' of an internal-validation row")
    def __getitem__(self, k): self._no(k); return dict.__getitem__(self, k)
    def get(self, k, d=None): self._no(k); return dict.get(self, k, d)
    def __iter__(self): raise AssertionError("train_cycle iterated an internal-validation row")
    def keys(self): raise AssertionError("keys of an internal-validation row")
    def items(self): raise AssertionError("items of an internal-validation row")


class TestD2(unittest.TestCase):
    def setUp(self):
        self.rows, self.marks = rows_and_marks()

    def test_default_is_on(self):
        env = {k: v for k, v in os.environ.items() if k != MT.D2_ENV}
        with mock.patch.dict(os.environ, env, clear=True):
            self.assertTrue(MT.d2_enabled())
        with mock.patch.dict(os.environ, {MT.D2_ENV: ""}):
            self.assertTrue(MT.d2_enabled())                  # only an explicit "0" switches it off

    def test_flag_off_is_production(self):
        with mock.patch.dict(os.environ, {MT.D2_ENV: "0"}):
            self.assertFalse(MT.d2_enabled())
            m = MT.train_cycle(self.rows, "v980", cnn_epochs=0, nested=False)
        self.assertGreater(m["test"].get("n", 0), 0)
        self.assertNotIn("internal_check", m)

    def test_never_reads_the_internal_validation_rows(self):
        rows = [Poison(r) if r["test"] else r for r in self.rows]
        cm = [Poison(r) if r.get("test") else r for r in self.marks]
        with mock.patch.dict(os.environ, {MT.D2_ENV: "1"}):
            with mock.patch.object(MT, "evaluate_test", side_effect=AssertionError("evaluate_test called")), \
                 mock.patch.object(MT, "evaluate_marks", side_effect=AssertionError("evaluate_marks called")):
                m = MT.train_cycle(rows, "v981", cnn_epochs=0, nested=True, char_extra=cm, test_css_patients={"x"})
        self.assertEqual(m["test"], dict(n=0, not_evaluated=True, note=MT.D2_NOTE))
        self.assertEqual(m["data"]["test_candidates"], 0)
        ic = m["internal_check"]
        self.assertIn("NOT independent", ic["basis"]); self.assertIn("no validation claim", ic["basis"])
        self.assertIsNotNone(ic["nested"]); self.assertTrue(ic["single_level_oof"]["components"])
        a = MT.acceptance(m, None)
        self.assertFalse(a["passed"])                        # no promotion path from a D2 cycle without an independent cohort

    def test_acceptance_reason_under_d2(self):
        with mock.patch.dict(os.environ, {MT.D2_ENV: "1"}):
            m = MT.train_cycle(self.rows, "v983", cnn_epochs=0, nested=False)
        a = MT.acceptance(m, None)
        self.assertFalse(a["passed"])                         # never a candidate: registered experimental, activation needs an override
        self.assertIn("D2: no independent test evaluation in training cycles; acceptance needs a sealed lockbox evaluation or a recorded "
                      "owner override", a["reasons"])
        self.assertFalse(any("too few test candidates" in r for r in a["reasons"]))
        old = dict(m, test=dict(n=0))                         # a cycle that did evaluate but had no AUC keeps the old reason
        self.assertTrue(any("too few test candidates" in r for r in MT.acceptance(old, None)["reasons"]))

    def test_lockbox_rows_are_refused_not_read(self):
        from uengine.percival import lockbox as LB
        with mock.patch.dict(os.environ, {MT.D2_ENV: "1"}), \
             mock.patch.object(LB, "assert_no_lockbox", side_effect=LB.LockboxError("lockbox") if hasattr(LB, "LockboxError") else PermissionError("lockbox")) as g:
            with self.assertRaises(Exception):
                MT.train_cycle(self.rows, "v982", cnn_epochs=0, nested=False)
            self.assertTrue(g.called)
            seen = g.call_args[0][0]
            self.assertFalse(any(isinstance(r, dict) and dict.get(r, "test") for r in seen))   # test rows dropped before the check

    def test_historical_label(self):
        old = dict(test=dict(n=40, percival=dict(auc=0.8)))
        self.assertEqual(MT.test_block(old)["label"], MT.HISTORICAL_TEST_LABEL)
        self.assertEqual(old["test"].get("label"), None)                # read-only: the stored block is not changed
        self.assertNotIn("label", MT.test_block(dict(test=dict(n=0, not_evaluated=True))))
        import percival_gui as PG
        with mock.patch.dict(os.environ, {MT.D2_ENV: "0"}):
            self.assertEqual(PG._d2_labels(old), {})
        with mock.patch.dict(os.environ, {MT.D2_ENV: "1"}):
            self.assertEqual(PG._d2_labels(old)["test_label"], "historical, not independent")


if __name__ == "__main__":
    unittest.main()
