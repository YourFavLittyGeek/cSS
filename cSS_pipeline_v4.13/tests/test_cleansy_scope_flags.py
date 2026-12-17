"""uscore.decision: unreadable infratentorial / near-ICH values give a flag, never a silent 'in scope'."""
import os as _o, sys as _s; _s.path.insert(0, _o.path.dirname(_o.path.abspath(__file__))); import _isolation; _isolation.activate()  # Phase 0: test isolation (must stay first)
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "unified_score"))

from uscore import decision as dc

F = {"_meta": {"core_voxels": 50, "shape_resolvable": True}}
D = {"status": "ok"}
DET = [{"detector": "surface_vein", "status": "rejected", "support": {}, "against": []}]
STAB = {"unstable": False}


class TestScopeFlags(unittest.TestCase):
    def test_readable_in_scope_has_no_scope_flag(self):
        fl = dc.protective_flags(F, D, DET, STAB, "ok", dict(infra_frac="0.1", infratentorial="0", near_ich_suggest="0"))
        self.assertFalse([f for f in fl if "scope" in f])

    def test_unreadable_value_is_flagged(self):
        fl = dc.protective_flags(F, D, DET, STAB, "ok", dict(infra_frac="n/a"))
        self.assertIn("scope check failed: infratentorial / near-ICH values unreadable", fl)

    def test_out_of_scope_still_detected(self):
        fl = dc.protective_flags(F, D, DET, STAB, "ok", dict(infra_frac="0.5"))
        self.assertIn("out of scope: infratentorial superficial siderosis pattern", fl)


if __name__ == "__main__":
    unittest.main()
