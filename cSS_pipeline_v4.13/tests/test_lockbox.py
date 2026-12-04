"""P0.5 uengine/percival/lockbox.py + tools/lockbox_evaluate.py + the guard calls in meta.train_cycle / nox_extent_validation.

* without a seal every guard is inert (backward compatible);
* sealing refuses unnamed / automated actors, a missing plan, development patients, and a second seal;
* a sealed patient in train_cycle / NOX-37 rows (incl. image / char extras) is refused and logged;
* evaluation authorisation needs the matching plan hash, a frozen model hash, a named person and the phrase, and only once;
* the historical test group is classified as internal validation; nothing on disk is relabelled;
* patient identifiers never appear in the sealed record.
"""
import os as _o, sys as _s; _s.path.insert(0, _o.path.dirname(_o.path.abspath(__file__))); import _isolation; _isolation.activate()  # Phase 0: test isolation (must stay first)
import importlib.util
import inspect
import json
import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "unified_engine"))
from uengine.percival import lockbox as LB  # noqa: E402
from uengine.percival import meta as MT  # noqa: E402
from uengine.percival import nox_extent_validation as NX  # noqa: E402

spec = importlib.util.spec_from_file_location("lockbox_evaluate", os.path.join(ROOT, "tools", "lockbox_evaluate.py"))
CLI = importlib.util.module_from_spec(spec); spec.loader.exec_module(CLI)


def rows(pats):
    return [dict(study=f"S{i}", patient=p, y=i % 2, cand_id=1) for i, p in enumerate(pats)]


class TestLockbox(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory(); self.B = self.t.name
        self.plan = os.path.join(self.B, "plan.json"); json.dump({"primary": "patient-level sensitivity"}, open(self.plan, "w"))

    def tearDown(self):
        self.t.cleanup()

    def seal(self, pats=("lb-1", "lb-2"), **kw):
        return LB.seal(pats, self.plan, "Named Person", "fresh consecutive cohort", LB.CONFIRM, base=self.B, **kw)

    def test_inert_without_seal(self):
        self.assertIsNone(LB.sealed(self.B))
        self.assertEqual(LB.assert_no_lockbox(rows(["a", "b"]), "train_cycle", base=self.B), 0)
        self.assertEqual(len(LB.filter_out_lockbox(rows(["a"]), base=self.B)), 1)
        self.assertFalse(os.path.exists(os.path.join(self.B, "percival", "lockbox")))

    def test_seal_refusals(self):
        for kw in (dict(by="auto"), dict(reason=""), dict(confirm="yes")):
            args = dict(by="Named Person", reason="r", confirm=LB.CONFIRM); args.update(kw)
            with self.assertRaises(LB.LockboxViolation):
                LB.seal(["x"], self.plan, args["by"], args["reason"], args["confirm"], base=self.B)
        with self.assertRaises(LB.LockboxViolation):
            LB.seal(["x"], os.path.join(self.B, "missing.json"), "Named Person", "r", LB.CONFIRM, base=self.B)
        with self.assertRaises(LB.LockboxViolation):
            self.seal(development_patients=["lb-1"])
        rec = self.seal()
        self.assertEqual(rec["n_patients"], 2)
        self.assertNotIn("lb-1", json.dumps(rec))
        with self.assertRaises(LB.LockboxViolation):
            self.seal(("lb-3",))

    def test_guard_refuses_and_logs(self):
        self.seal()
        with self.assertRaises(LB.LockboxViolation):
            LB.assert_no_lockbox(rows(["dev-1", "lb-2"]), "train_cycle", base=self.B)
        self.assertEqual(LB.assert_no_lockbox(rows(["dev-1"]), "train_cycle", base=self.B), 0)
        self.assertEqual([r["patient"] for r in LB.filter_out_lockbox(rows(["dev-1", "lb-1"]), base=self.B)], ["dev-1"])
        self.assertEqual([e["kind"] for e in LB.events(self.B)], ["sealed", "violation_refused"])

    def test_train_cycle_and_nox_paths_guarded(self):
        self.seal()
        old = os.environ.get("CSS_BASE"); os.environ["CSS_BASE"] = self.B
        try:
            with self.assertRaises(LB.LockboxViolation):
                MT.train_cycle(rows([f"dev-{i}" for i in range(12)] + ["lb-1"]), "vT")
            with self.assertRaises(LB.LockboxViolation):          # lockbox patient hidden in the missed-mark extras
                MT.train_cycle(rows([f"dev-{i}" for i in range(12)]), "vT", image_extra=[dict(patient="lb-2")])
            with self.assertRaises(LB.LockboxViolation):
                NX.check_rows(rows(["dev-1", "lb-1"]))
        finally:
            if old is None:
                os.environ.pop("CSS_BASE", None)
            else:
                os.environ["CSS_BASE"] = old
        self.assertIn("assert_no_lockbox", inspect.getsource(MT.train_cycle))

    def test_authorize_once(self):
        self.seal()
        bad_plan = os.path.join(self.B, "other.json"); json.dump({"x": 1}, open(bad_plan, "w"))
        for args in ((None, self.plan), ("abc", self.plan), ("0123456789abcdef", bad_plan)):
            with self.assertRaises(LB.LockboxViolation):
                LB.authorize_evaluation(args[0], args[1], "Named Person", "final", LB.EVAL_CONFIRM, base=self.B)
        with self.assertRaises(LB.LockboxViolation):
            LB.authorize_evaluation("0123456789abcdef", self.plan, "claude", "final", LB.EVAL_CONFIRM, base=self.B)
        r = LB.authorize_evaluation("0123456789abcdef", self.plan, "Named Person", "final", LB.EVAL_CONFIRM, base=self.B)
        self.assertEqual(r["n_patients"], 2)
        with self.assertRaises(LB.LockboxViolation):
            LB.authorize_evaluation("fedcba9876543210", self.plan, "Named Person", "again", LB.EVAL_CONFIRM, base=self.B)
        kinds = [e["kind"] for e in LB.events(self.B)]
        self.assertEqual(kinds.count("evaluation_authorized"), 1)
        self.assertGreaterEqual(kinds.count("evaluation_refused"), 5)

    def test_historical_status_and_cli(self):
        cons = [dict(version="v001", test_digest="a"), dict(version="v002", test_digest="b"), dict(version="v003", test_digest="b")]
        st = LB.historical_test_status(cons)
        self.assertEqual(st["status"], "internal validation")
        self.assertEqual(st["n_consultations"], 3)
        os.makedirs(os.path.join(self.B, "percival", "split"))
        p = os.path.join(self.B, "percival", "split", "test_consultations.jsonl")
        with open(p, "w") as f:
            f.write("\n".join(json.dumps(c) for c in cons) + "\n")
        before = open(p).read()
        self.assertEqual(CLI.main(["status", "--base", self.B]), 0)
        self.assertEqual(open(p).read(), before)
        self.assertFalse(os.path.exists(os.path.join(self.B, "percival", "lockbox")))
        self.assertEqual(CLI.main(["authorize", "--base", self.B, "--model", "v9", "--plan", self.plan, "--by", "N P", "--reason", "r",
                                   "--confirm", LB.EVAL_CONFIRM]), 3)


if __name__ == "__main__":
    unittest.main()
