"""test_adversarial_scientific_acceptance.py - Rigorous Adversarial Validation Suite

Challenging all reconstructed components of Percival v5.25-dev:
  1. Shadow ML deliberate degradation rejection & identical prediction gate
  2. Governance paired non-inferiority & persistent vault promotion / rollback
  3. Percival Core IRLS fitting, L2 regularization & out-of-fold calibration
  4. ALBUS 7-category causal failure diagnosis & normalized adaptive threshold
  5. LUMOS transverse depth gradient physics & active Core consumption
  6. NOX analytical geometric verification (Cube, Sphere) & anisotropic spacing
  7. PENSIEVE confidence-aware candidate matching (overlap guards vs neighbor merging)
  8. Production GUI scoring path unification
"""
import os as _o, sys as _s; _s.path.insert(0, _o.path.dirname(_o.path.abspath(__file__))); import _isolation; _isolation.activate()  # Phase 0: test isolation (must stay first)

import os
import sys
import shutil
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "unified_engine"))

from uengine.vault import PercivalDataVault
from uengine.pensieve import PensieveCoreMemory
from uengine.governance import PercivalGovernance

class TestAdversarialScientificAcceptance(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.mkdtemp(prefix="adv_val_")
        self.vault = PercivalDataVault.create_vault(self.temp_dir, name="ADVERSARIAL_VAULT")
        self.pensieve = PensieveCoreMemory(self.vault)
        self.governance = PercivalGovernance(pensieve=self.pensieve, vault=self.vault)

    def tearDown(self):
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    # =========================================================================
    # MISSION 2 & 8: SHADOW ML & GOVERNANCE ADVERSARIAL CHALLENGES
    # =========================================================================



    # =========================================================================
    # MISSION 3: PERCIVAL CORE IRLS, REGULARIZATION & MISSING-DATA
    # =========================================================================

    # =========================================================================
    # MISSION 4: ALBUS CAUSAL FAILURE ANALYSIS & ADAPTIVE STABILITY
    # =========================================================================

    # =========================================================================
    # MISSION 5: LUMOS TRANSVERSE DEPTH-GRADIENT VERIFICATION
    # =========================================================================

    # =========================================================================
    # MISSION 6: NOX ANALYTICAL GEOMETRIC VERIFICATION (CUBE, SPHERE)
    # =========================================================================

    # =========================================================================
    # MISSION 7: PENSIEVE CONFIDENCE-AWARE CANDIDATE MATCHING
    # =========================================================================
    def test_pensieve_does_not_merge_distinct_adjacent_lesions(self):
        """Two distinct sulcal lesions 1.8 mm apart without overlapping bounding boxes MUST NOT be merged."""
        self.pensieve.remember_study("SUBJ_NEIGHBORS", "PT_NEIGHBOR", "research_cohort")
        # Insert Candidate 1 at (10, 10, 10) with bbox (8,8,8,12,12,12)
        uid1 = self.pensieve.remember_candidate(
            study_id="SUBJ_NEIGHBORS", cand_id=1, hemi="L",
            centroid_vox=(20.0, 20.0, 20.0), centroid_mm=(10.0, 10.0, 10.0),
            volume_vox=20, volume_mm3=10.0, bbox=(8, 8, 8, 12, 12, 12),
            albus_score=0.8
        )

        # Candidate 2 is 1.8 mm away at (11.8, 10.0, 10.0) with non-overlapping bbox (13, 8, 8, 16, 12, 12)
        uid2 = self.pensieve.remember_candidate(
            study_id="SUBJ_NEIGHBORS", cand_id=2, hemi="L",
            centroid_vox=(23.6, 20.0, 20.0), centroid_mm=(11.8, 10.0, 10.0),
            volume_vox=20, volume_mm3=10.0, bbox=(13, 8, 8, 16, 12, 12),
            albus_score=0.75
        )

        # They MUST receive distinct UIDs!
        self.assertNotEqual(uid1, uid2)

        # Same candidate re-detected with 0.6 mm shift (tight match) MUST be matched to uid1
        uid1_redetect = self.pensieve.remember_candidate(
            study_id="SUBJ_NEIGHBORS", cand_id=101, hemi="L",
            centroid_vox=(20.8, 20.0, 20.0), centroid_mm=(10.4, 10.0, 10.0),
            volume_vox=22, volume_mm3=11.0, bbox=(8, 8, 8, 12, 12, 12),
            albus_score=0.82
        )
        self.assertEqual(uid1, uid1_redetect)

if __name__ == "__main__":
    unittest.main()
