"""2026-12-12 step 3: files that exist but cannot be read now stop with a clear message instead of being treated as
missing (split, store, datasets, component registry, call policy). A missing file still gives the default. Model fit
failures (ValueError, ArithmeticError) are still left out of the folds as before. Temporary folders only.
Isolated (tests/_isolation.py)."""
import os as _o, sys as _s; _s.path.insert(0, _o.path.dirname(_o.path.abspath(__file__))); import _isolation; _isolation.activate()  # Phase 0: test isolation (must stay first)
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
for p in (os.path.join(ROOT, "scripts"), os.path.join(ROOT, "unified_engine")):
    if p not in sys.path: sys.path.insert(0, p)
from uengine.percival import split as SP, store as ST, datasets as DS, component_registry as CR, learners as LR  # noqa: E402
import call_ledger as CL  # noqa: E402


class ClearFailures(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.bad = os.path.join(self.d, "bad.json")
        with open(self.bad, "w") as f: f.write("{not json")
        self.missing = os.path.join(self.d, "missing.json")

    def test_missing_file_gives_default(self):
        for mod in (SP, ST, DS, CR):
            self.assertEqual(mod._jl(self.missing, {"x": 1}), {"x": 1}, mod.__name__)

    def test_unreadable_file_stops(self):
        for mod, err in ((SP, SP.SplitError), (ST, ST.StoreError), (DS, DS.DatasetError), (CR, CR.RegistryError)):
            with self.assertRaises(err, msg=mod.__name__) as cm:
                mod._jl(self.bad, {})
            self.assertIn("cannot be read", str(cm.exception))

    def test_unreadable_call_policy_stops(self):
        p = CL.policy_path(self.d); os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w") as f: f.write("{not json")
        with self.assertRaises(CL.PolicyUnreadable):
            CL.load_policy(self.d)

    def test_fit_errors_are_value_and_arithmetic(self):
        self.assertEqual(LR.FIT_ERRORS, (ValueError, ArithmeticError))


if __name__ == "__main__":
    unittest.main()
