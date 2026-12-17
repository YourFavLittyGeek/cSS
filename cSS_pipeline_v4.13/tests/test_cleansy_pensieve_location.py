import os as _o, sys as _s; _s.path.insert(0, _o.path.dirname(_o.path.abspath(__file__))); import _isolation; _isolation.activate()  # Phase 0: test isolation (must stay first)
# The live Pensieve database location must not depend on words that happen to be in the Vault path.
import os
import sys
import tempfile
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "unified_engine"))

from uengine import pensieve as PN


class TestScratchVault(unittest.TestCase):
    def test_words_in_a_real_path_do_not_count(self):
        with mock.patch.dict(os.environ, {"PERCIVAL_TEST_ISOLATION": "0"}):
            for p in ("/Volumes/Latest/PERCIVAL_VAULT", "/Volumes/Contemporary/PERCIVAL_VAULT", "/Volumes/test drive/PERCIVAL_VAULT"):
                self.assertFalse(PN._is_scratch_vault(p), p)

    def test_temporary_folder_counts(self):
        with mock.patch.dict(os.environ, {"PERCIVAL_TEST_ISOLATION": "0"}):
            self.assertTrue(PN._is_scratch_vault(os.path.join(tempfile.gettempdir(), "x", "PERCIVAL_VAULT")))

    def test_isolation_switch_counts(self):
        with mock.patch.dict(os.environ, {"PERCIVAL_TEST_ISOLATION": "1"}):
            self.assertTrue(PN._is_scratch_vault("/Volumes/Percival/PERCIVAL_VAULT"))


if __name__ == "__main__":
    unittest.main()
