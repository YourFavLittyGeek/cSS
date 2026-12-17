import os as _o, sys as _s; _s.path.insert(0, _o.path.dirname(_o.path.abspath(__file__))); import _isolation; _isolation.activate()  # Phase 0: test isolation (must stay first)
# Storage diagnostics: Vault lookup, internal disk not counted as an external drive, reported mount = the Vault's drive.
import os
import sys
import shutil
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "unified_engine"))

from uengine.storage_service import StorageService


def _by_id(tests):
    return {t["id"]: t for t in tests}


class TestStorageDiagnostics(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="diag_")
        self.vols = os.path.join(self.tmp, "Volumes")
        self.base = os.path.join(self.tmp, "project")
        os.makedirs(self.base)
        self._old = os.environ.get("PERCIVAL_VOLUMES_ROOT")
        os.environ["PERCIVAL_VOLUMES_ROOT"] = self.vols

    def tearDown(self):
        if self._old is None: os.environ.pop("PERCIVAL_VOLUMES_ROOT", None)
        else: os.environ["PERCIVAL_VOLUMES_ROOT"] = self._old
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_internal_disk_alone_is_not_an_external_drive(self):
        os.makedirs(os.path.join(self.vols, "Macintosh HD"))
        t = _by_id(StorageService.run_storage_diagnostics(self.base, vault_root=None))
        self.assertEqual(t["external_hdd_detected"]["status"], "WARNING")

    def test_reports_the_drive_that_holds_the_vault(self):
        for d in ("Macintosh HD", "AAA_Other", "Percival"):
            os.makedirs(os.path.join(self.vols, d))
        vault = os.path.join(self.vols, "Percival", "PERCIVAL_VAULT")
        os.makedirs(vault)
        t = _by_id(StorageService.run_storage_diagnostics(self.base, vault_root=vault))
        self.assertEqual(t["external_hdd_detected"]["status"], "PASS")
        self.assertIn(os.path.join(self.vols, "Percival"), t["external_hdd_detected"]["details"])

    def test_no_vault_root_given_does_not_crash(self):
        t = _by_id(StorageService.run_storage_diagnostics(self.base, vault_root=None))
        self.assertIn("external_hdd_detected", t)


if __name__ == "__main__":
    unittest.main()
