"""Unreadable review records are kept (moved aside) before the reviewer writes over them. Synthetic data only."""
import os as _o, sys as _s; _s.path.insert(0, _o.path.dirname(_o.path.abspath(__file__))); import _isolation; _isolation.activate()  # Phase 0: test isolation (must stay first)
import glob
import json
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))


class TestReviewRecords(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import review_web as RW
        cls.RW = RW
        os.makedirs(os.path.join(RW.B, "review"), exist_ok=True)

    def test_unreadable_reviewers_list_is_kept(self):
        p = os.path.join(self.RW.B, "review", "reviewers.json")
        with open(p, "w") as f: f.write("{not json")
        d = self.RW.reviewers(add="Reader New")
        self.assertEqual(d["names"], ["Reader New"])
        kept = glob.glob(p + ".unreadable_*")
        self.assertEqual(len(kept), 1)
        self.assertEqual(open(kept[0]).read(), "{not json")
        self.assertEqual(json.load(open(p))["names"], ["Reader New"])

    def test_readable_file_is_left_alone(self):
        p = os.path.join(self.RW.B, "review", "ok.json")
        with open(p, "w") as f: json.dump({"a": 1}, f)
        self.assertIsNone(self.RW._set_aside_if_unreadable(p))
        self.assertTrue(os.path.exists(p))
        self.assertIsNone(self.RW._set_aside_if_unreadable(p + ".missing"))


if __name__ == "__main__":
    unittest.main()
