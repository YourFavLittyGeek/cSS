import os as _o, sys as _s; _s.path.insert(0, _o.path.dirname(_o.path.abspath(__file__))); import _isolation; _isolation.activate()  # Phase 0: test isolation (must stay first)
# Eject: the Vault's Pensieve database is checkpointed before the drive goes; a failure refuses instead of reporting "safe".
import os
import sys
import shutil
import sqlite3
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "unified_engine"))

from uengine.vault import PercivalDataVault
from uengine.storage.eject_manager import EjectManager


class _Paths:
    def __init__(self, vp): self.vp = vp
    def get_vault_path(self): return self.vp


class _NoGetter:
    pass


def _wal_db(path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    con = sqlite3.connect(path); con.execute("PRAGMA journal_mode=WAL"); con.execute("CREATE TABLE t(x)")
    con.execute("INSERT INTO t VALUES (1)"); con.commit(); con.close()


class TestEjectCheckpoint(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="eject_")
        self.vault = PercivalDataVault.create_vault(self.tmp, name="PERCIVAL_VAULT")
        self.db = self.vault.pensieve_db_path()

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_safe_eject_refuses_when_database_unreadable(self):
        if os.path.exists(self.db): os.remove(self.db)
        os.makedirs(os.path.dirname(self.db), exist_ok=True)
        with open(self.db, "wb") as f: f.write(b"this is not a database" * 100)
        ok, msg = self.vault.safe_eject()
        self.assertFalse(ok)
        self.assertIn("Not safe to unmount", msg)
        self.assertTrue(self.vault.is_connected())

    def test_safe_eject_checkpoints_a_healthy_database(self):
        if os.path.exists(self.db): os.remove(self.db)
        _wal_db(self.db)
        ok, msg = self.vault.safe_eject()
        self.assertTrue(ok, msg)
        wal = self.db + "-wal"
        self.assertTrue(not os.path.exists(wal) or os.path.getsize(wal) == 0)

    def test_eject_manager_checkpoint(self):
        em = EjectManager.__new__(EjectManager)
        mount = os.path.dirname(self.vault.root_path)          # the drive: <mount>/PERCIVAL_VAULT
        em.paths = _Paths(self.vault.root_path)
        if os.path.exists(self.db): os.remove(self.db)
        _wal_db(self.db)
        self.assertIsNone(em._checkpoint_pensieve(mount))
        os.remove(self.db)
        with open(self.db, "wb") as f: f.write(b"garbage" * 200)
        self.assertIn("could not be checkpointed", em._checkpoint_pensieve(mount))
        em.paths = _NoGetter()                                  # no configured path: found under the mount
        self.assertIn("could not be checkpointed", em._checkpoint_pensieve(mount))
        self.assertIsNone(em._checkpoint_pensieve(os.path.join(self.tmp, "other_drive")))


if __name__ == "__main__":
    unittest.main()
