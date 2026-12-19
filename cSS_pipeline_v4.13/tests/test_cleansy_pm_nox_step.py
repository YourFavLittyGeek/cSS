"""Processing Manager step 'unified' after the uScore scorer was removed (cleansy): it (re)extracts the NOX extra measurements x1 / x2 / x5
into uscore/features/<ID>.json exactly as the retired uScore app step did, so a Processing Manager re-run no longer fails at its last
step (which restored the previous outputs and discarded the new align / detect results). The stage is judged by the measurements file,
not by the retired uScore report. Synthetic data only. Isolated (tests/_isolation.py)."""
import os as _o, sys as _s; _s.path.insert(0, _o.path.dirname(_o.path.abspath(__file__))); import _isolation; _isolation.activate()  # Phase 0: test isolation (must stay first)
import json
import os
import sys
import tempfile
import time
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
for p in (os.path.join(ROOT, "scripts"), os.path.join(ROOT, "app"), os.path.join(ROOT, "unified_engine"), os.path.join(ROOT, "unified_score"), ROOT, HERE):
    if p not in sys.path:
        sys.path.insert(0, p)

import processing_manager as PM                                           # noqa: E402

PRED = ("x1_vessel_continuity_mm", "x2_core_contrast_nu", "x5_extracranial_mm")


class TestStageCheck(unittest.TestCase):
    """the 'unified' stage is complete when the measurements file exists and is not older than the candidate list"""
    def setUp(self):
        self.B = tempfile.mkdtemp(prefix="pm_nox_", dir=os.environ["CSS_BASE"])
        for d in ("review", "uscore/features"): os.makedirs(os.path.join(self.B, d), exist_ok=True)
        self.cand = os.path.join(self.B, "review", "S1_candidates.csv"); open(self.cand, "w").write("cand_id\n1\n")
        self.fp = os.path.join(self.B, "uscore", "features", "S1.json")
        self.st = PM.Study(self.B, "S1"); self.m = dict(swi="h", t1=None)

    def check(self): return self.st._check("unified", self.m, dict(swi="h"))

    def test_missing_measurements_incomplete(self):
        self.assertEqual(self.check()["status"], PM.INCOMPLETE)

    def test_measurements_without_uscore_report_are_reusable(self):
        json.dump(dict(records=[]), open(self.fp, "w"))
        self.assertFalse(os.path.exists(os.path.join(self.B, "uscore", "reports", "S1.json")))
        self.assertIn(self.check()["status"], PM.REUSABLE)

    def test_measurements_older_than_candidates_incompatible(self):
        json.dump(dict(records=[]), open(self.fp, "w")); t = time.time()
        os.utime(self.fp, (t - 100, t - 100)); os.utime(self.cand, (t, t))
        self.assertEqual(self.check()["status"], PM.INCOMPAT)

    def test_rerun_from_detect_still_ends_with_the_measurements(self):
        self.assertEqual(PM.STAGES[-1], "unified")


class TestNoxMeasurementsStep(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import uscore_synthbase as sb
        cls.B = tempfile.mkdtemp(prefix="pm_nox_x_", dir=os.environ["CSS_BASE"])
        sb.write_base(cls.B, n_dev=1, n_ho=0)
        import css_app
        cls.app = css_app

    def test_extracts_like_the_retired_uscore_step(self):
        logf = os.path.join(self.B, "run.log")
        with mock.patch.object(self.app, "B", self.B):
            err = self.app.pm_nox_measurements("SYN01", logf, dict(os.environ))
        self.assertEqual(err, "", open(logf).read()[-2000:] if os.path.exists(logf) else "")
        F = json.load(open(os.path.join(self.B, "uscore", "features", "SYN01.json")))
        self.assertGreater(F["n"], 0); self.assertEqual(F["n"], len(F["records"]))
        self.assertTrue(F["role"].startswith("application"))                  # never added to a cohort
        for r in F["records"]:
            for k in PRED: self.assertIn(k, r["F"])
            self.assertIn("stability", r)                                        # perturbations on, as the retired app step
        self.assertFalse(os.path.exists(os.path.join(self.B, "uscore", "reports")))   # the retired uScore report is not written
        self.assertIn("NOX extra measurements", open(logf).read())

    def test_failure_is_reported_not_raised(self):
        logf = os.path.join(self.B, "run_fail.log")
        with mock.patch.object(self.app, "B", self.B):
            err = self.app.pm_nox_measurements("NOPE99", logf, dict(os.environ))
        self.assertTrue(err)

    def test_pm_execute_runs_the_step(self):
        """a plan ending with 'unified' finishes instead of failing with 'cannot run from the Processing Manager'"""
        done = {}
        class FakeStudy:
            SD = self.B
            def __init__(self, *a, **k): pass
            def start_run(self, plan, note, software=None): return dict(run_id="r1", log="pm_r1.log")
            def stage_state(self, *a): pass
            def stage_done(self, rid, stage, ok=True, msg=""): done[stage] = (ok, msg)
            def finish_run(self, rid, ok=True, msg=""): done["_finish"] = (ok, msg)
            def _upd(self, *a, **k): pass
        calls = []
        class NowThread:
            def __init__(self, target=None, daemon=None): self.t = target
            def start(self): self.t()
        with mock.patch.object(self.app, "B", self.B), mock.patch.object(self.app.PM, "Study", FakeStudy), \
             mock.patch.object(self.app, "ensure_local", lambda c: dict(ok=True)), mock.patch.object(self.app, "fs_env", lambda: dict(os.environ)), \
             mock.patch.object(self.app, "pm_nox_measurements", lambda c, l, e: calls.append(c) or ""), \
             mock.patch.object(self.app, "notify_c", lambda *a, **k: None), mock.patch.object(self.app.threading, "Thread", NowThread):
            self.app.pm_execute("SYN01", dict(run=["unified"], reuse=[]), "test")
        self.assertEqual(calls, ["SYN01"])
        self.assertEqual(done.get("unified"), (True, "")); self.assertEqual(done["_finish"][0], True, done)


if __name__ == "__main__":
    unittest.main()
