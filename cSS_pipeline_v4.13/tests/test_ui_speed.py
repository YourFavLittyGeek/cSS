"""GUI speed caches (app/ui_cache.py, 2026-12-02) give exactly the uncached answers, and the redesigned MRI Workstation is wired in.
Temp folders only; isolated."""
import os as _o, sys as _s; _s.path.insert(0, _o.path.dirname(_o.path.abspath(__file__))); import _isolation; _isolation.activate()  # Phase 0: test isolation (must stay first)
import glob
import json
import os
import shutil
import sys
import tempfile
import threading
import time
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); APP = os.path.join(ROOT, "app"); sys.path.insert(0, APP)
import ui_cache as UC   # noqa: E402

REAL = UC._real_glob


def age(p, s=10):
    t = time.time() - s; os.utime(p, (t, t))


class TestFastGlob(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(prefix="uic_")
        for n in ["Study-001_candidates.csv", "Study-001_calls.csv", "Study-0010_calls.csv", "Study-002_calls.csv", ".hidden_x", "a[1].txt", "M01_swi.nii.gz", "m01_swi.nii.gz"]:
            open(os.path.join(self.d, n), "w").close()
        os.makedirs(os.path.join(self.d, "sub")); open(os.path.join(self.d, "sub", "Study-001_x"), "w").close(); age(self.d)

    def tearDown(self): shutil.rmtree(self.d, ignore_errors=True)

    def same(self, pat):
        self.assertEqual(sorted(UC.fast_glob(pat)), sorted(REAL(pat)), pat)

    def test_matches_glob(self):
        D = self.d
        for pat in [f"{D}/Study-001_*", f"{D}/Study-00?_calls.csv", f"{D}/*", f"{D}/.*", f"{D}/[Mm]01_*", f"{D}/M01_swi.nii*", f"{D}/a[[]1].txt",
                    f"{D}/*/Study-001_*", f"{D}/**", f"{D}/Study-001_candidates.csv", f"{D}/nothing_*", f"{D}/missing/*", f"{D}/sub/*"]:
            self.same(pat)
        self.assertEqual(sorted(UC.fast_glob(f"{D}/**", recursive=True)), sorted(REAL(f"{D}/**", recursive=True)))

    def test_new_and_removed_files_are_seen(self):
        D = self.d; pat = f"{D}/Study-003_*"
        self.assertEqual(UC.fast_glob(pat), [])
        open(f"{D}/Study-003_calls.csv", "w").close()                     # directory changed just now -> listed fresh
        self.assertEqual(UC.fast_glob(pat), [f"{D}/Study-003_calls.csv"])
        age(D); self.same(pat)
        os.remove(f"{D}/Study-003_calls.csv"); self.assertEqual(UC.fast_glob(pat), [])
        age(D); os.rename(f"{D}/Study-002_calls.csv", f"{D}/Study-004_calls.csv"); self.same(f"{D}/Study-00*")

    def test_installed_in_the_app(self):
        import css_app   # noqa: F401
        self.assertIs(glob.glob, UC.fast_glob)


class TestStatMemo(unittest.TestCase):
    def test_changed_file_is_recomputed(self):
        d = tempfile.mkdtemp(prefix="uic_"); p = os.path.join(d, "x.csv"); n = [0]
        def f(q): n[0] += 1; return open(q).read()
        try:
            open(p, "w").write("a"); self.assertEqual(UC.stat_memo("t", p, f), "a"); self.assertEqual(UC.stat_memo("t", p, f), "a"); self.assertEqual(n[0], 2)  # just written
            age(p); UC.stat_memo("t", p, f); UC.stat_memo("t", p, f); self.assertEqual(n[0], 3)                         # settled -> remembered
            open(p, "w").write("b"); self.assertEqual(UC.stat_memo("t", p, f), "b")                                      # same size, rewritten
            age(p); self.assertEqual(UC.stat_memo("t", p, f), "b")
            t = time.time() - 10; open(p, "w").write("c"); os.utime(p, (t, t))
            if os.name != "nt":                                                                                          # Windows st_ctime is creation time and does not update on os.utime()
                self.assertEqual(UC.stat_memo("t", p, f), "c")                                                           # mtime forced back: ctime changed
        finally: shutil.rmtree(d, ignore_errors=True)

    def test_review_file_key_follows_content(self):
        import review_calls_gui as RCG
        d = tempfile.mkdtemp(prefix="uic_"); p = os.path.join(d, "S_calls.csv")
        try:
            open(p, "w").write("cand_id,call\n1,cSS\n"); age(p); k1 = RCG.file_key([p])
            open(p, "w").write("cand_id,call\n1,Vsl\n"); self.assertNotEqual(RCG.file_key([p]), k1)                    # same size
            age(p); self.assertEqual(RCG.file_key([p]), RCG.file_key([p]))
        finally: shutil.rmtree(d, ignore_errors=True)

    def test_readable_persisted_and_truncation_found(self):
        import gzip, processing_manager as PM, nibabel as nib, numpy as np
        d = tempfile.mkdtemp(prefix="uic_"); p = os.path.join(d, "a.nii.gz"); cache = os.path.join(d, "cache", "file_checks.json")
        try:
            nib.save(nib.Nifti1Image(np.random.rand(30, 30, 30).astype(np.float32), np.eye(4)), p); age(p)
            UC.persist("readable", cache); self.assertTrue(PM._readable(p)); UC.flush(0)
            self.assertIn(p, json.load(open(cache))["files"])
            raw = open(p, "rb").read(); open(p, "wb").write(raw[: len(raw) // 2]); age(p)
            self.assertFalse(PM._readable(p))                                                                          # truncated -> checked again
        finally: UC._PERSIST.pop("readable", None); shutil.rmtree(d, ignore_errors=True)


class TestCoalesce(unittest.TestCase):
    def test_shared_then_expires_and_post_invalidates(self):
        n = [0]
        def slow(): n[0] += 1; time.sleep(0.2); return {"v": n[0]}
        out = []; ts = [threading.Thread(target=lambda: out.append(UC.coalesce("t1", 5, slow))) for _ in range(5)]
        [t.start() for t in ts]; [t.join() for t in ts]
        self.assertEqual(n[0], 1); self.assertEqual({o["v"] for o in out}, {1})
        out[0]["v"] = 99; self.assertEqual(UC.coalesce("t1", 5, slow)["v"], 1)                                       # callers get copies
        UC.bump(); self.assertEqual(UC.coalesce("t1", 5, slow)["v"], 2)                                                 # a POST happened
        self.assertEqual(UC.coalesce("t1", 0, slow)["v"], 3)                                                            # ttl over
        self.assertEqual(UC.coalesce("t1", 5, slow, key=lambda: "other")["v"], 4)                                       # input changed

    def test_error_is_not_kept(self):
        n = [0]
        def bad():
            n[0] += 1
            if n[0] == 1: raise ValueError("x")
            return 1
        with self.assertRaises(ValueError): UC.coalesce("t2", 5, bad)
        self.assertEqual(UC.coalesce("t2", 5, bad), 1)


class TestWorkstation(unittest.TestCase):
    def test_wired_in(self):
        html = open(os.path.join(APP, "css_app.html")).read(); js = open(os.path.join(APP, "workstation_view.js")).read()
        self.assertIn('<script src="/workstation_view.js"></script>', html); self.assertIn("return workstationView(v)", html)
        self.assertIn('"/workstation_view.js"', open(os.path.join(APP, "css_app.py")).read())
        for need in ("/api/results", "/api/blind", "review(", "needs_rereview", "Blind read"): self.assertIn(need, js)
        self.assertNotIn("ai_total", js)                                       # the worklist never shows AI scores


if __name__ == "__main__":
    unittest.main()
