"""Atomic JSON writes from several threads at once: each writer uses its own temporary name (no FileNotFoundError, no torn file)."""
import os as _o, sys as _s; _s.path.insert(0, _o.path.dirname(_o.path.abspath(__file__))); import _isolation; _isolation.activate()  # Phase 0: test isolation (must stay first)
import json
import os
import sys
import tempfile
import threading
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for p in (os.path.join(ROOT, "app"), os.path.join(ROOT, "unified_engine"), os.path.join(ROOT, "scripts")):
    if p not in sys.path:
        sys.path.insert(0, p)


class TestConcurrentWrites(unittest.TestCase):
    def test_processing_manager_js_from_many_threads(self):
        import processing_manager as PM
        p = os.path.join(tempfile.mkdtemp(dir=os.environ["CSS_BASE"]), "state.json")
        errors = []

        def work(n):
            try:
                for i in range(150): PM._js(p, dict(writer=n, i=i, pad="x" * 2000))
            except Exception as e:
                errors.append(repr(e))
        ts = [threading.Thread(target=work, args=(n,)) for n in range(8)]
        [t.start() for t in ts]; [t.join() for t in ts]
        self.assertEqual(errors, [])
        self.assertIn("writer", json.load(open(p)))
        self.assertEqual([f for f in os.listdir(os.path.dirname(p)) if ".tmp" in f], [])


if __name__ == "__main__":
    unittest.main()
