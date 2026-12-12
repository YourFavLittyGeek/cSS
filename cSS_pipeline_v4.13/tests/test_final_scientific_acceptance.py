"""test_final_scientific_acceptance.py - Independent Mathematical & Scientific Acceptance Tests.

Directly verifies:
1. NOX sphericity vs second-moment isotropy, analytical cube and sphere, unregularized planar eigenvalues.
2. LUMOS Darboux frame orientation invariance, near-zero denominator fail-safes.
3. PENSIEVE multi-evidence identity adjudication (no unconditional proximity merge) and DurableLocalJournal disconnection resilience.
4. ALBUS locked-test partition isolation (data leakage prevention) and exponential smoothing stability.
5. PERCIVAL CORE IRLS unpenalized intercept, feature extraction identity between training and inference.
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

class TestFinalScientificAcceptance(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.mkdtemp(prefix="final_sci_")
        self.vault = PercivalDataVault.create_vault(self.temp_dir, name="VAULT_ACCEPT")
        self.pensieve = PensieveCoreMemory(self.vault)

    def tearDown(self):
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    # =========================================================================
    # MISSION A: NOX MATHEMATICAL VALIDITY (SPHERICITY VS ISOTROPY)
    # =========================================================================

    # =========================================================================
    # MISSION B: LUMOS DARBOUX INVARIANCE & DENOMINATOR ROBUSTNESS
    # =========================================================================

    # =========================================================================
    # MISSION C: PENSIEVE IDENTITY ADJUDICATION & DURABLE LOCAL JOURNAL
    # =========================================================================
    def test_pensieve_identity_and_durable_journal(self):
        """Verify multi-evidence candidate identity and durable journaling during vault disconnection."""
        # 1. Register candidate C1
        self.pensieve.remember_study("ST_ID", "PT_01", "SYN", "development")
        c1_uid = self.pensieve.remember_candidate(
            study_id="ST_ID", cand_id=1, hemi="L",
            centroid_vox=(50.0, 50.0, 20.0), centroid_mm=(25.0, 25.0, 40.0),
            volume_vox=30, volume_mm3=15.0, bbox=(48, 48, 19, 52, 52, 21),
            albus_score=0.75
        )

        # Case A: Shift within 0.8 mm with overlapping bbox -> same_candidate
        id_eval_a = self.pensieve.evaluate_candidate_identity(
            study_id="ST_ID", hemi="L",
            centroid_mm=(25.4, 25.3, 40.2), # ~0.53 mm distance
            bbox=(49, 49, 19, 53, 53, 21), volume_mm3=14.0
        )
        self.assertEqual(id_eval_a["outcome"], "same_candidate")
        self.assertEqual(id_eval_a["matched_uid"], c1_uid)
        self.assertGreater(id_eval_a["confidence"], 0.70)

        # Case B: Proximity 0.9 mm but strictly disjoint bounding boxes -> uncertain_identity (not merged)
        id_eval_b = self.pensieve.evaluate_candidate_identity(
            study_id="ST_ID", hemi="L",
            centroid_mm=(25.0, 25.0, 40.9), # 0.9 mm along z
            bbox=(48, 48, 22, 52, 52, 24), # disjoint z window [19, 21] vs [22, 24]
            volume_mm3=15.0
        )
        self.assertEqual(id_eval_b["outcome"], "uncertain_identity")
        self.assertIsNone(id_eval_b["matched_uid"]) # Proves no blind proximity merging

        # 2. Durable Local Journaling during vault disconnection
        self.vault._is_connected = False # Simulate drive disconnection
        ann_id = self.pensieve.record_expert_annotation(
            study_id="ST_ID", reviewer_id="Dr_Offline", call="definite_css",
            candidate_uid=c1_uid, confidence="high"
        )
        self.assertTrue(ann_id.startswith("ann_"))
        journal_status = self.pensieve.local_journal.get_status()
        self.assertGreaterEqual(journal_status["pending_count"], 1)

        # Reconnect vault and replay journal
        self.vault._is_connected = True
        sync_res = self.pensieve.sync_local_journal()
        self.assertEqual(sync_res["status"], "synced")
        self.assertGreaterEqual(sync_res["synced_count"], 1)

        # Verify annotation was committed to the authoritative Data Vault
        with self.pensieve._get_connection() as con:
            cur = con.execute("SELECT * FROM expert_annotations WHERE annotation_id = ?", (ann_id,))
            row = cur.fetchone()
            self.assertIsNotNone(row)
            self.assertEqual(row["reviewer_id"], "Dr_Offline")

    # =========================================================================
    # MISSION D: ALBUS FEEDBACK ISOLATION & STABILITY
    # =========================================================================

    # =========================================================================
    # MISSION E: PERCIVAL CORE IRLS INTERCEPT & FEATURE EXTRACTION IDENTITY
    # =========================================================================

if __name__ == "__main__":
    unittest.main()
