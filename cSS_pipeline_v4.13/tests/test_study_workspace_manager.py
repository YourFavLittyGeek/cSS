"""test_study_workspace_manager.py - Unit tests for Central Study Workspace Manager & Queue"""
import os as _o, sys as _s; _s.path.insert(0, _o.path.dirname(_o.path.abspath(__file__))); import _isolation; _isolation.activate()  # Phase 0: test isolation (must stay first)

import os
import sys
import shutil
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "unified_engine"))

from uengine.vault import PercivalDataVault
from uengine.study_workspace_manager import StudyWorkspaceManager, StudyLifecycleState


class TestStudyWorkspaceManager(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="swm_test_")
        self.base_dir = os.path.join(self.tmp, "workspace")
        self.vault_dir = os.path.join(self.tmp, "PERCIVAL_VAULT")
        os.makedirs(self.base_dir, exist_ok=True)
        self.vault = PercivalDataVault.create_vault(self.tmp, name="PERCIVAL_VAULT")
        self.swm = StudyWorkspaceManager(self.base_dir, vault_root=self.vault.root_path)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_study_registration(self):
        # Register study
        rec = self.swm.register_study("TEST_STUDY_01", "/fake/original/mri")
        self.assertEqual(rec["study_id"], "TEST_STUDY_01")
        self.assertEqual(rec["state"], StudyLifecycleState.REGISTERED.value)
        self.assertEqual(self.swm.get_study("TEST_STUDY_01")["state"], StudyLifecycleState.REGISTERED.value)

    def test_capacity_estimation(self):
        # Create a mock source MRI file
        src_dir = os.path.join(self.tmp, "mock_source")
        os.makedirs(src_dir, exist_ok=True)
        src_file = os.path.join(src_dir, "t1.nii")
        with open(src_file, "wb") as f:
            f.write(b"\0" * (10 * 1024 * 1024)) # 10 MB

        self.swm.register_study("CAP_TEST", src_dir)
        cap = self.swm.estimate_capacity("CAP_TEST", [src_file])
        self.assertGreaterEqual(cap["source_mb"], 10.0)
        self.assertGreaterEqual(cap["projected_required_mb"], 50.0)
        self.assertTrue(cap["admissible"])

if __name__ == "__main__":
    unittest.main()
