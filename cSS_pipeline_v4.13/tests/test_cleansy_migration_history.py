"""cleansy: one damaged line in migration_history.jsonl must not hide the other records."""
import os, sys, tempfile, unittest
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "unified_engine"))
from uengine.legacy_migration import LegacyMigrationEngine as M


class T(unittest.TestCase):
    def test_bad_line_skipped(self):
        d = tempfile.mkdtemp()
        m = M(d)
        os.makedirs(os.path.dirname(m.history_file), exist_ok=True)
        with open(m.history_file, "w") as f:
            f.write('{"a": 1}\n{broken\n{"b": 2}\n')
        self.assertEqual(m.get_migration_history(), [{"a": 1}, {"b": 2}])


if __name__ == "__main__":
    unittest.main()
