"""cleansy: a health check that cannot read its data must not report HEALTHY."""
import os, sys, tempfile, unittest
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "unified_engine"))
from uengine import health as H


class T(unittest.TestCase):
    def test_damaged_journal_is_not_healthy(self):
        d = tempfile.mkdtemp(); h = H.StartupHealthCheck(d, settings={})
        with open(os.path.join(h.app_data_dir, "recovery_journal.json"), "w") as f: f.write("{damaged")
        r = h._chk_9_recovery_journal()
        self.assertNotEqual(r["status"], H.HEALTHY)
        self.assertIn("Could not be checked", r["details"])

    def test_clean_journal_still_healthy(self):
        d = tempfile.mkdtemp(); h = H.StartupHealthCheck(d, settings={})
        self.assertEqual(h._chk_9_recovery_journal()["status"], H.HEALTHY)


if __name__ == "__main__":
    unittest.main()
