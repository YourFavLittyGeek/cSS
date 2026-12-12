"""test_final_master_delivery.py - Comprehensive Verification Suite for PERCIVAL Final Master Delivery.

Tests:
1. SetupWizard (Steps 1-6, persistence, resumption)
2. StartupHealthCheck (19 points, auto-repair, status tiers)
4. StorageAdvisor (capacity tiers, retention rules, reclamation recommendations)
5. PercivalDataVault & Disconnection Management (UUID, degraded mode)
8. LegacyMigrationEngine (discovery, structured options; execution retired 2026-12-12)
9. Identity & Password-Free Architecture (default unlocked, optional app lock toggle)
10. FileManager (status classification)
"""
import os as _o, sys as _s; _s.path.insert(0, _o.path.dirname(_o.path.abspath(__file__))); import _isolation; _isolation.activate()  # Phase 0: test isolation (must stay first)

import json
import os
import shutil
import tempfile
import time
import unittest

import sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "unified_engine"))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "app"))

from uengine.wizard import SetupWizard
from uengine.health import StartupHealthCheck, HEALTHY, HEALTHY_WITH_WARNINGS, DEGRADED_MODE, BLOCKED
from uengine.storage_advisor import StorageAdvisor, TIER_HEALTHY, TIER_EMERGENCY
from uengine.vault import PercivalDataVault
from uengine.legacy_migration import LegacyMigrationEngine
from uengine.file_manager import FileManager, STATUS_LOCAL_ONLY, STATUS_DRIVE_REQUIRED
from identity import Identity, IdentityError, VaultLocked


class TestFinalMasterDelivery(unittest.TestCase):
    def setUp(self):
        self.test_dir = tempfile.mkdtemp(prefix="percival_final_delivery_test_")

    def tearDown(self):
        shutil.rmtree(self.test_dir, ignore_errors=True)

    def test_1_setup_wizard_six_steps(self):
        wiz = SetupWizard(self.test_dir)
        self.assertFalse(wiz.is_completed())

        # Step 1
        s1 = wiz.step1_inspect_system()
        self.assertIn("os_name", s1)
        self.assertIn("ram_total_gb", s1)
        self.assertIn("recommended_concurrency", s1)

        # Step 2
        s2 = wiz.step2_configure_storage(local_workspace=self.test_dir)
        self.assertTrue(s2["valid"])

        # Step 3
        s3 = wiz.step3_detect_volumes()
        self.assertIn("volumes", s3)

        # Step 4
        s4 = wiz.step4_scan_legacy_data([self.test_dir])
        self.assertIn("total_items", s4)

        # Step 5
        s5 = wiz.step5_generate_migration_plan()
        self.assertIn("estimated_space_reclaimed_gb", s5)

        # Step 6
        s6 = wiz.step6_finalize()
        self.assertEqual(s6["status"], "completed")
        self.assertTrue(wiz.is_completed())

        # Verify resumption
        wiz_reloaded = SetupWizard(self.test_dir)
        self.assertTrue(wiz_reloaded.is_completed())

    def test_2_startup_health_check_nineteen_checks(self):
        hc = StartupHealthCheck(self.test_dir)
        res = hc.run_all(auto_repair=True)
        self.assertEqual(res["total_checks"], 19)
        self.assertIn(res["status"], [HEALTHY, HEALTHY_WITH_WARNINGS])
        self.assertGreaterEqual(res["passed"], 14)
        self.assertIsInstance(res["repairs_applied"], list)

        # Verify shutdown sentinel
        hc.mark_clean_shutdown()
        self.assertTrue(os.path.exists(hc.sentinel_file))

    def test_4_storage_advisor_and_reclamation(self):
        sa = StorageAdvisor(self.test_dir)
        cap = sa.evaluate_capacity()
        self.assertIn("tier", cap)
        self.assertIn("free_percent", cap)

        # Generate fake expired scratch file
        os.makedirs(sa.scratch_dir, exist_ok=True)
        old_scratch = os.path.join(sa.scratch_dir, "old_tmp.dat")
        with open(old_scratch, "wb") as f:
            f.write(b"SCRATCH_DATA" * 50)
        # Set mtime back 10 days
        past_time = time.time() - (10 * 86400)
        os.utime(old_scratch, (past_time, past_time))

        recs = sa.generate_recommendations(scratch_days=7)
        self.assertGreaterEqual(recs["total_reclaimable_bytes"], 0)
        
        prune_res = sa.execute_prune("prune_scratch", days_threshold=7)
        self.assertGreaterEqual(prune_res["items_removed"], 1)
        self.assertFalse(os.path.exists(old_scratch))

    def test_5_vault_disconnection_and_transfers(self):
        vault_root = os.path.join(self.test_dir, "VOLUMES", "PERCIVAL_VAULT")
        v = PercivalDataVault.create_vault(os.path.dirname(vault_root), name="PERCIVAL_VAULT")
        self.assertTrue(v.is_connected())
        self.assertIsNotNone(v.volume_uuid)

        st = v.get_connection_status()
        self.assertTrue(st["connected"])
        self.assertFalse(st["degraded_mode"])
        self.assertEqual(st["archived_badge"], "ARCHIVED — ACCESSIBLE")

        # Disconnection & degraded mode
        v_disc = PercivalDataVault("/nonexistent/drive")
        st_disc = v_disc.get_connection_status()
        self.assertFalse(st_disc["connected"])
        self.assertTrue(st_disc["degraded_mode"])
        self.assertEqual(st_disc["archived_badge"], "ARCHIVED — DRIVE REQUIRED")
        self.assertIn("DEGRADED MODE", st_disc["banner_message"])

    def test_8_legacy_migration_engine(self):
        lme = LegacyMigrationEngine(self.test_dir)
        # Create mock legacy directory
        leg_dir = os.path.join(self.test_dir, "legacy_study")
        os.makedirs(leg_dir)
        with open(os.path.join(leg_dir, "LEGACY01_candidates.csv"), "w") as f:
            f.write("cand_id,score\n1,0.85\n")

        disc = lme.discover_legacy_data([self.test_dir])
        self.assertGreaterEqual(disc["total_studies"], 1)

        plan = lme.create_migration_plan(disc["studies"], default_strategy="import_pensieve_only")
        self.assertIn("import_pensieve_only", plan["strategy_breakdown"])

    def test_9_password_free_launch_and_optional_lock(self):
        # 1. Default launch: No password required
        idm = Identity(self.test_dir, app_lock_enabled=False)
        self.assertTrue(idm.unlocked())
        self.assertFalse(idm.app_lock_enabled)

        # Can store and view identities without unlocking
        pid = idm.add_patient(mrn="MRN_DEFAULT", name="Free Person")
        sid = idm.add_study(pid, "KEY01", "CODE01", accession="ACC01")
        view_std = idm.view(sid, "standard")
        self.assertEqual(view_std["patient_name"], "Free Person")
        self.assertEqual(view_std["accession"], "ACC01")

        # 2. Optional opt-in to app lock
        idm.enable_app_lock("securepassphrase123")
        self.assertTrue(idm.app_lock_enabled)
        self.assertTrue(idm.vault_exists())

        # When locked, identifiers are guarded
        idm.lock()
        self.assertFalse(idm.unlocked())
        v_locked = idm.view(sid, "standard")
        self.assertTrue(v_locked.get("locked"))
        self.assertNotIn("patient_name", v_locked)

        # Unlocking returns identifiers
        idm.unlock("securepassphrase123")
        self.assertTrue(idm.unlocked())
        v_unlocked = idm.view(sid, "standard")
        self.assertEqual(v_unlocked["patient_name"], "Free Person")

        # 3. Disabling app lock returns to password-free
        idm.disable_app_lock("securepassphrase123")
        self.assertFalse(idm.app_lock_enabled)
        self.assertTrue(idm.unlocked())

    def test_10_file_manager_dual_storage(self):
        vault_path = os.path.join(self.test_dir, "TEST_VAULT")
        v = PercivalDataVault.create_vault(self.test_dir, name="TEST_VAULT")
        fm = FileManager(self.test_dir, vault_root=v.root_path)

        # Create local study
        with open(os.path.join(fm.review_dir, "FM01_candidates.csv"), "w") as f:
            f.write("cand_id\n1\n")

        studies = fm.list_studies()
        self.assertEqual(len(studies), 1)
        self.assertEqual(studies[0]["study_code"], "FM01")
        self.assertEqual(studies[0]["status"], STATUS_LOCAL_ONLY)


if __name__ == "__main__":
    unittest.main()
