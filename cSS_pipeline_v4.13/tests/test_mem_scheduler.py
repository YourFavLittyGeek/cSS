"""Memory-aware scheduling (2026-12-01): measured footprints, learned peaks per pathway, admission by PREDICTED peaks. The case that
prompted it: two SynthSeg studies started 2 s apart on a 36 GB Mac, then needed 13 + 15 GB (later 21 GB) -> compressor thrashing.
Isolated (tests/_isolation.py); no FreeSurfer, no real project."""
import os as _o, sys as _s; _s.path.insert(0, _o.path.dirname(_o.path.abspath(__file__))); import _isolation; _isolation.activate()  # Phase 0: test isolation (must stay first)
import os
import sys
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
for p in (os.path.join(ROOT, "app"), os.path.join(ROOT, "scripts"), os.path.join(ROOT, "unified_engine")):
    if p not in sys.path: sys.path.insert(0, p)
import css_app as A                                                   # noqa: E402

SI = dict(mem_total=36.0, mem_used=34.0)


def study(code, pathway="synthseg", **kw): return dict(code=code, pathway=pathway, **kw)


class TestMemScheduler(unittest.TestCase):
    def setUp(self):
        self.prof = {}
        self.p1 = mock.patch.object(A, "mem_profile", side_effect=lambda: dict(self.prof)); self.p1.start()

    def tearDown(self):
        try: self.p1.stop()
        except RuntimeError: pass

    def test_units(self):
        self.assertAlmostEqual(A._parse_mem("13G"), 13 * 1024 ** 3 / 1e9); self.assertAlmostEqual(A._parse_mem("668M"), 668 * 1024 ** 2 / 1e9)
        self.assertGreater(A.footprint_gb([os.getpid()]), 0.0)                          # this test process has a footprint

    def test_prediction_learns_from_measured_peaks(self):
        self.assertEqual(A.predicted_gb(study("S1")), 12.0)                             # table estimate before anything was measured
        self.prof = {"synthseg": [13.0, 15.0, 21.5]}
        self.assertEqual(A.predicted_gb(study("S1")), 21.5)                             # 90th percentile of this Mac's peaks
        self.assertEqual(A.predicted_gb(study("S2", mem_peak_gb=23.0)), 23.0)           # a retry remembers its own peak
        self.assertEqual(A.predicted_gb(study("S3", mem_now_gb=25.0)), 25.0)            # running: at least what it uses now

    def test_the_case_that_thrashed_is_refused(self):
        run = [study("Study-092", mem_now_gb=13.0)]
        ok, why = A.mem_admit(study("Study-093", mem_peak_gb=15.0), run, dict(mem_total=36.0, mem_used=19.0))
        self.assertFalse(ok); self.assertIn("runs alone", why)                          # 15 GB is more than half of what the studies may use
        self.prof = {"synthseg": [13.0, 15.0, 21.5]}
        ok, why = A.mem_admit(study("Study-095"), run, dict(mem_total=36.0, mem_used=19.0)); self.assertFalse(ok)

    def test_small_studies_still_run_in_parallel_and_the_budget_counts_other_apps(self):
        run = [study("A", pathway="recon", mem_now_gb=4.0)]
        self.assertTrue(A.mem_admit(study("B", pathway="recon"), run, dict(mem_total=36.0, mem_used=12.0))[0])      # 5 GB next to 4 GB: fine
        ok, why = A.mem_admit(study("B", pathway="recon"), run, dict(mem_total=36.0, mem_used=33.0))                 # other apps use 29 GB
        self.assertFalse(ok); self.assertIn("budget", why)
        self.assertTrue(A.mem_admit(study("C"), [], dict(SI))[0])                       # nothing running: the first study always starts

    def test_a_large_running_study_runs_alone(self):
        run = [study("BIG", mem_now_gb=21.5)]
        ok, why = A.mem_admit(study("small", pathway="recon"), run, dict(mem_total=36.0, mem_used=27.0)); self.assertFalse(ok); self.assertIn("alone", why)

    def test_learning_keeps_the_last_20_and_wiring(self):
        saved = {}; self.p1.stop()                                                     # the real mem_profile(), reading the mocked file store
        with mock.patch.object(A, "jload", side_effect=lambda n, d: saved.get(n, d)), mock.patch.object(A, "jsave", side_effect=lambda n, v: saved.__setitem__(n, v)):
            for i in range(25): A.mem_learn(study("S", mem_peak_gb=10 + i))
            A.mem_learn(study("T", mem_peak_gb=0.1))                                  # nothing measured: not learned
        self.assertEqual(len(saved[A.MEM_PROFILE]["synthseg"]), 20); self.assertEqual(saved[A.MEM_PROFILE]["synthseg"][-1], 34)
        src = open(os.path.join(ROOT, "app", "css_app.py")).read()
        self.assertIn("ok, why = mem_admit(cand, run, si)", src); self.assertIn("threading.Thread(target=mem_sampler", src)
        self.assertIn("mem_wait_why", open(os.path.join(ROOT, "app", "css_app.html")).read())


if __name__ == "__main__":
    unittest.main()
