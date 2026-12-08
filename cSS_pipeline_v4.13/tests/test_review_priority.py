"""P1 owner decision 4: soft rules are ORDERING ONLY - the reviewer marks flagged objects and keeps objects beyond the display budget
(K = 50) one click away. Unit checks of review_web.cand_priority (budget boundary, flagged marking, blank in blind / validation reads)
and static checks that the page renders the marks, the one-click toggle and the Priority column, and that the blind redaction drops
the priority. Synthetic rows only. Isolated."""
import os as _o, sys as _s; _s.path.insert(0, _o.path.dirname(_o.path.abspath(__file__))); import _isolation; _isolation.activate()  # Phase 0: test isolation (must stay first)
import os
import sys
import unittest

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); S = os.path.join(ROOT, "scripts")
sys.path.insert(0, S)
_argv = sys.argv; sys.argv = sys.argv[:1]
import review_web as RW  # noqa: E402
import review_blind as RB  # noqa: E402
sys.argv = _argv


def row(first="", flags="", gate=""):
    return pd.Series(dict(cand_id=1, soft_rule_first=first, rule_flags=flags, soft_gate_fail=gate))


class TestCandPriority(unittest.TestCase):
    def test_default_budget_is_50(self):
        self.assertEqual(RW.REVIEW_BUDGET, int(os.environ.get("CSS_REVIEW_BUDGET", "50") or 50))

    def test_budget_boundary(self):
        self.assertFalse(RW.cand_priority(row(), 50, budget=50)["below_budget"])
        self.assertTrue(RW.cand_priority(row(), 51, budget=50)["below_budget"])
        self.assertFalse(RW.cand_priority(row(), 500, budget=0)["below_budget"])          # budget 0 = no budget

    def test_flagged(self):
        p = RW.cand_priority(row("E15@v4.18", "E15;E22"), 3, budget=50)
        self.assertTrue(p["flagged"]); self.assertEqual(p["flag_rule"], "E15"); self.assertEqual(p["flags"], "E15;E22")
        q = RW.cand_priority(row(), 3, budget=50)
        self.assertFalse(q["flagged"]); self.assertEqual(q["flag_rule"], "")

    def test_missing_columns_and_nan(self):
        p = RW.cand_priority(pd.Series(dict(cand_id=1)), 2, budget=50)                    # production list without the soft-rule columns
        self.assertFalse(p["flagged"]); self.assertEqual(p["flags"], "")
        p = RW.cand_priority(pd.Series(dict(soft_rule_first=np.nan, rule_flags=np.nan)), 2, budget=50)
        self.assertFalse(p["flagged"])

    def test_blind_or_validation_blank(self):
        p = RW.cand_priority(row("E15@v4.18", "E15"), 80, budget=50, blind=True)
        self.assertEqual(p, dict(rank=None, below_budget=False, flagged=False, flag_rule="", flags="", gate=""))

    def test_meta_wiring(self):
        src = open(os.path.join(S, "review_web.py")).read()
        self.assertIn('else cand_priority(r, i, budget=bud, blind=blind or mode == "validation")', src)   # P2.2: unchanged outside training-review mode
        self.assertIn('if TRAIN_REVIEW and not blind and mode != "validation"', src)
        self.assertIn('bud = REVIEW_BUDGET if "soft_rule_first" in s.df.columns else 0', src)    # production (117) lists: no budget, unchanged display
        self.assertIn('cands=cands, budget=("training sample" if tr_plan else bud),', src)

    def test_blind_redaction_drops_priority(self):
        class Ctx:
            def to_blind(self, cid): return 7
        out = RB.redact_cand(dict(id=1, prio=dict(flagged=True, below_budget=True)), Ctx())
        self.assertNotIn("prio", out)


class TestPage(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.h = open(os.path.join(S, "review_web.html")).read()

    def test_marks_and_toggle(self):
        h = self.h
        self.assertIn('class="belowbtn" id="belowbtn"', h)                               # the one click
        self.assertIn("below budget</button>", h)
        self.assertIn('prioOf(c).below_budget&&!showBelow?" hid":""', h)                 # hidden, not removed (index painting stays valid)
        self.assertIn('prioOf(c).flagged?" flagged":""', h)
        self.assertIn("would have excluded this object", h)
        self.assertIn(".strip .chip.hid{display:none!important}", h)
        self.assertIn("<th>Priority</th>", h)

    def test_current_below_budget_is_revealed(self):
        self.assertIn('if(i===ci&&prioOf(c).below_budget&&!showBelow){showBelow=true', self.h)


if __name__ == "__main__":
    unittest.main()
