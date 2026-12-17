"""cleansy: quarantine writes the restore record before moving; a failed clean is reported, never hidden."""
import os, sys, tempfile, unittest
from unittest import mock
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "unified_engine"))
from uengine import cleaning_manager as CM


class T(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.m = CM.CleaningManager(self.d)
        self.f = os.path.join(self.d, "logs", "old.log"); os.makedirs(os.path.dirname(self.f))
        with open(self.f, "w") as fh: fh.write("x")
        self.prev = {"files": [{"path": self.f, "category": "logs", "size_bytes": 1}]}
        self.m.policy.check_delete = lambda p: None

    def test_record_failure_keeps_source(self):
        with mock.patch.object(self.m, "preview_clean", return_value=self.prev), \
             mock.patch.object(CM.json, "dump", side_effect=OSError("disk full")):
            r = self.m.execute_clean()
        self.assertTrue(os.path.exists(self.f), "file was moved without a restore record")
        self.assertFalse(r["ok"]); self.assertEqual(r["failed_count"], 1); self.assertEqual(r["items_cleaned"], 0)
        self.assertEqual([x for x in os.listdir(self.m.quarantine_dir) if x.endswith(".meta")], [])

    def test_normal_clean_is_restorable(self):
        with mock.patch.object(self.m, "preview_clean", return_value=self.prev):
            r = self.m.execute_clean()
        self.assertTrue(r["ok"]); self.assertEqual(r["items_cleaned"], 1); self.assertFalse(os.path.exists(self.f))
        q = self.m.list_quarantine(); self.assertEqual(len(q), 1)
        self.assertTrue(self.m.restore_quarantine(q[0]["quarantine_id"])["ok"]); self.assertTrue(os.path.exists(self.f))


if __name__ == "__main__":
    unittest.main()
