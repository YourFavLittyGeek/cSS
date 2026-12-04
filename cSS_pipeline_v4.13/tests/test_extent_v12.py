"""albus-extent/1.2 (P1 merge review): soft rules are ORDERING ONLY, so soft-flagged candidates must not change the extent of any
non-flagged candidate. Synthetic phantom only (no patient data). Isolated.
  * non-flagged extents (voxels and measures) are identical with or without the flagged objects in the list, when production treats
    the flagged objects as excluded (barriers);
  * with no flagged objects 1.2 is byte-identical to 1.1 (golden hashes from the 1.1 refine.py of commit 8b5515a on this phantom);
  * a flagged object never takes a voxel a non-flagged candidate gets in production;
  * run() reads the flagged ids from candidates.csv; a stored 1.1 extent stays current for a list without flagged objects."""
import os as _o, sys as _s; _s.path.insert(0, _o.path.dirname(_o.path.abspath(__file__))); import _isolation; _isolation.activate()  # Phase 0: test isolation (must stay first)
import csv
import hashlib
import json
import os
import shutil
import sys
import tempfile
import unittest

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "unified_engine"))
from uengine.imaging import refine as RF  # noqa: E402

# 1.1 output on phantom() (computed with the 1.1 refine.py, commit 8b5515a): sha256[:16] of the extent bytes and of the measures JSON
GOLDEN_11 = {"none": ("5c022723295de27a", "8e691fae1b59c931"), "excl": ("5d5dd57e4e7971b9", "2fc5cc60ed7166ca")}
FLAGGED = [3]


def phantom():
    sh = (48, 40, 16); vox = (0.5, 0.5, 1.2)
    rng = np.random.default_rng(7)
    dark = np.zeros(sh, bool); dark[4:44, 4:36, 3:13] = True
    dark &= rng.random(sh) > 0.08                                   # holes, so growth paths matter
    lab = np.zeros(sh, np.int32)
    lab[8:12, 8:30, 6:8] = 1; lab[16:19, 6:32, 6:8] = 2; lab[24:27, 10:28, 7:9] = 3; lab[32:35, 8:30, 6:8] = 4; lab[39:42, 12:26, 7:9] = 5
    excl = np.zeros(sh, bool); excl[20:22, 8:30, 6:8] = True         # an excluded object (barrier in both versions)
    swi = (1000 - 400 * dark + rng.normal(0, 20, sh)).astype(np.float32)
    return lab, dark, swi, vox, excl


def h(out, M):
    return (hashlib.sha256(np.ascontiguousarray(out).tobytes()).hexdigest()[:16],
            hashlib.sha256(json.dumps({str(k): v for k, v in M.items()}, sort_keys=True).encode()).hexdigest()[:16])


class TestExtent12(unittest.TestCase):
    def setUp(self):
        self.lab, self.dark, self.swi, self.vox, self.excl = phantom()

    def test_version(self):
        self.assertEqual(RF.VERSION, "albus-extent/1.2"); self.assertIn("albus-extent/1.1", RF.COMPATIBLE); self.assertEqual(RF.GROW_MM, 5.0)

    def test_byte_identical_to_11_without_flagged(self):
        for key, bar in (("none", None), ("excl", self.excl)):
            for fl in (None, []):
                out, M = RF.refine(self.lab, self.dark, self.swi, self.vox, barrier=bar, flagged=fl)
                self.assertEqual(out.dtype, np.int16)
                self.assertEqual(h(out, M), GOLDEN_11[key], (key, fl))

    def production(self):
        """production view of the same list: the flagged objects are EXCLUDED (removed from the candidates, barriers)"""
        isf = np.isin(self.lab, FLAGGED)
        return RF.refine(np.where(isf, 0, self.lab), self.dark, self.swi, self.vox, barrier=self.excl | isf)

    def test_non_flagged_extents_identical(self):
        pe, PM = self.production()
        ne, NM = RF.refine(self.lab, self.dark, self.swi, self.vox, barrier=self.excl, flagged=FLAGGED)
        for i in (1, 2, 4, 5):
            self.assertTrue(np.array_equal(pe == i, ne == i), i)
            self.assertEqual(PM[i], {k: v for k, v in NM[i].items() if k != "flagged"}, i)
            self.assertFalse(NM[i]["flagged"])
        self.assertTrue(NM[3]["flagged"]); self.assertGreaterEqual(NM[3]["extent_vox"], NM[3]["core_vox"])
        # here object 3 lies between 2 and 4, whose production extents cover its whole neighbourhood: it keeps only its core (by design;
        # growth without competition: test_flagged_without_competition_grows_normally)

    def test_flagged_never_takes_a_production_voxel(self):
        pe, _ = self.production()
        ne, _ = RF.refine(self.lab, self.dark, self.swi, self.vox, barrier=self.excl, flagged=FLAGGED)
        f = np.isin(ne, FLAGGED)
        self.assertFalse((f & (pe > 0)).any())                       # never a voxel any non-flagged candidate gets in production
        self.assertFalse((f & self.excl).any())                      # never inside an excluded object
        self.assertTrue(np.array_equal(f & np.isin(self.lab, FLAGGED), np.isin(self.lab, FLAGGED)))     # its own core is kept

    def test_flagged_without_competition_grows_normally(self):
        only = np.where(self.lab == 3, 3, 0)
        a, _ = RF.refine(only, self.dark, self.swi, self.vox)
        b, _ = RF.refine(only, self.dark, self.swi, self.vox, flagged=[3])
        self.assertTrue(np.array_equal(a, b))

    def test_run_reads_flags_and_current_accepts_11(self):
        import nibabel as nib
        b = tempfile.mkdtemp(prefix="ext12_")
        try:
            for d in ("data", "work", "review"): os.makedirs(os.path.join(b, d))
            A = np.diag(list(self.vox) + [1.0])
            nib.save(nib.Nifti1Image(self.swi, A), f"{b}/data/S1_swi.nii")
            nib.save(nib.Nifti1Image(self.lab.astype(np.int16), A), f"{b}/review/S1_candidates.nii.gz")
            nib.save(nib.Nifti1Image(self.dark.astype(np.uint8), A), f"{b}/work/S1_dark.nii.gz")
            nib.save(nib.Nifti1Image(self.excl.astype(np.uint8), A), f"{b}/review/S1_excluded.nii.gz")
            def write_list(soft):
                with open(f"{b}/review/S1_candidates.csv", "w", newline="") as f:
                    w = csv.writer(f); w.writerow(["cand_id", "soft_rule_first"] if soft else ["cand_id"])
                    for i in range(1, 6): w.writerow([i, "E15@v4.18" if (soft and i in FLAGGED) else ""] if soft else [i])
            write_list(False)
            r = RF.run(b, "S1"); self.assertNotIn("flagged", r); self.assertEqual(RF.flagged_ids(b, "S1"), [])
            jp = f"{b}/review/S1_extent.json"; J = json.load(open(jp)); J["version"] = "albus-extent/1.1"; json.dump(J, open(jp, "w"))
            self.assertIsNotNone(RF.current(b, "S1"))                 # stored 1.1 extent stays current: no flagged objects
            write_list(True)
            self.assertEqual(RF.flagged_ids(b, "S1"), FLAGGED)
            self.assertIsNone(RF.current(b, "S1"))                    # with flagged objects a 1.1 extent is stale
            r = RF.run(b, "S1"); self.assertEqual(r["flagged"], FLAGGED); self.assertEqual(r["version"], "albus-extent/1.2")
            self.assertTrue(r["measures"]["3"]["flagged"]); self.assertFalse(r["measures"]["1"]["flagged"])
            self.assertIsNotNone(RF.current(b, "S1"))
        finally:
            shutil.rmtree(b, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
