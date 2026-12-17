"""Tests for Master Storage Architecture Rebuild, Sync Center preview, and Ejection.

Mission ID: PERCIVAL-STORAGE-CENTER-REBUILD-2026
"""
import os as _o, sys as _s; _s.path.insert(0, _o.path.dirname(_o.path.abspath(__file__))); import _isolation; _isolation.activate()  # Phase 0: test isolation (must stay first)

import os
import shutil
import tempfile
import time
import unittest

from uengine.storage.models import (
    DriveSafetyState,
    VolumeInfo,
    EjectCheckResult,
    SyncPreview
)
from uengine.storage.storage_paths import StoragePathsService, VAULT_DIRNAME
from uengine.storage.storage_state import StorageStateService
from uengine.storage.storage_intelligence import StorageIntelligence
from uengine.storage.eject_manager import EjectManager
from uengine.storage.sync_manager import SyncManager


class TestStorageCenterRebuild(unittest.TestCase):
    def setUp(self):
        self.tmp_dir = tempfile.mkdtemp(prefix="percival_storage_test_")
        self.ssd_dir = os.path.join(self.tmp_dir, "ssd_workspace")
        self.hdd_mount = os.path.join(self.tmp_dir, "mock_hdd")
        self.hdd_vault = os.path.join(self.hdd_mount, VAULT_DIRNAME)
        os.makedirs(self.ssd_dir, exist_ok=True)
        os.makedirs(self.hdd_vault, exist_ok=True)

        self.paths_service = StoragePathsService(
            workspace_root=self.ssd_dir,
            configured_vault_mount=self.hdd_vault
        )
        self.state_service = StorageStateService(
            paths_service=self.paths_service
        )
        self.intelligence = StorageIntelligence(self.paths_service)
        self.eject_manager = EjectManager(
            paths_service=self.paths_service,
            state_service=self.state_service
        )
        self.sync_manager = SyncManager(
            paths_service=self.paths_service,
            state_service=self.state_service
        )

    def tearDown(self):
        shutil.rmtree(self.tmp_dir, ignore_errors=True)

    def test_storage_state_service_journal(self):
        """Test transactional SQLite journal state recording and querying."""
        # 1. Record an auditable event
        self.state_service.record_audit_event(
            action="stage_started",
            result="success",
            study_id="STUDY-TEST-STATE",
            op_id="op_123",
            src="/mock/src",
            dst="/mock/dst",
            details={"notes": "test journal logging"}
        )

        events = self.state_service.get_audit_events(study_id="STUDY-TEST-STATE")
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0]["action"], "stage_started")
        self.assertEqual(events[0]["result"], "success")

        # 2. Get storage overview
        overview = self.state_service.get_storage_overview()
        self.assertIn("mac_internal", overview)
        self.assertIn("external_vault", overview)
        self.assertEqual(overview["active_transfers"], 0)

    def test_eject_manager_safety_block_during_active_transfer(self):
        """Test that active transfer strictly blocks ejection."""
        # When no transfer is active
        check_idle = self.eject_manager.check_ejection_safety()
        self.assertTrue(check_idle.can_eject)
        self.assertIn(check_idle.state, [DriveSafetyState.READY, DriveSafetyState.SAFE_TO_EJECT])

        # Simulate active transfer job in state service journal
        with self.state_service._get_connection() as con:
            con.execute("""
                INSERT INTO transfer_jobs (job_id, study_id, operation, source_root, dest_root, status, created_at, updated_at)
                VALUES ('job_active_01', 'STUDY-ACTIVE', 'archive', '/ssd', '/vault', 'running', ?, ?)
            """, (time.time(), time.time()))

        check_busy = self.eject_manager.check_ejection_safety()
        self.assertFalse(check_busy.can_eject)
        self.assertIn(check_busy.state, [DriveSafetyState.BUSY, DriveSafetyState.TRANSFERRING])
        self.assertEqual(check_busy.active_operations_count, 1)

    def test_sync_manager_preview(self):
        """Test SyncManager calculating diffs (sync execution retired 2026-12-12)."""
        study_id = "STUDY_SYNC_01"
        ws_dir = os.path.join(self.ssd_dir, "work", study_id)
        os.makedirs(ws_dir, exist_ok=True)
        with open(os.path.join(ws_dir, "output.nii"), "wb") as f:
            f.write(b"GENERATED_SWI_OUTPUT" * 100)

        preview = self.sync_manager.generate_sync_preview(study_ids=[study_id])
        self.assertTrue(preview.can_proceed)
        self.assertGreater(preview.total_bytes, 0)
        self.assertEqual(len(preview.items_to_copy), 1)


if __name__ == "__main__":
    unittest.main()
