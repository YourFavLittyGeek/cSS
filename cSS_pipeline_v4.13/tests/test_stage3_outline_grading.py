"""Stage 2 follow-up + Stage 3 (2026-11-30, synthetic studies only, isolated):
- SHADOW: the full-extent measures can be proposed as NOX hypotheses (registration only), and an APPROVED extent measure reaches NOX's
  rows from the study's current extent (before this it would have been missing for every candidate);
- score_css --outline extent grades the accepted candidates by their full extent, tagged only (the reader's files are never written);
- compare_outline_grades.py compares core vs extent grading with the expert's 0-4 grades and leaves locked-test patients out."""
import os as _o, sys as _s; _s.path.insert(0, _o.path.dirname(_o.path.abspath(__file__))); import _isolation; _isolation.activate()  # Phase 0: test isolation (must stay first)
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

import nibabel as nib
import numpy as np
import pandas as pd
from scipy import ndimage as ndi

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
for p in (os.path.join(ROOT, "unified_engine"), os.path.join(ROOT, "app"), os.path.join(ROOT, "scripts")):
    if p not in sys.path: sys.path.insert(0, p)
PY = sys.executable


def study(B, sid="SYN01"):
    """a synthetic study with a detector-style dark map, every candidate accepted by the reader"""
    from uengine.imaging import synthetic_images as SI
    SI.write_study(B, sid)
    C = nib.load(os.path.join(B, "review", f"{sid}_candidates.nii.gz")); lab = np.asarray(C.dataobj)
    os.makedirs(os.path.join(B, "work"), exist_ok=True)
    nib.save(nib.Nifti1Image(ndi.binary_dilation(lab > 0, iterations=2).astype(np.uint8), C.affine), os.path.join(B, "work", f"{sid}_dark.nii.gz"))
    cp = os.path.join(B, "review", f"{sid}_candidates.csv"); df = pd.read_csv(cp)
    df["accept"] = 1; df["hemi"] = np.where(df.vox_i < lab.shape[0] // 2, "R", "L"); df["region"] = "synthetic"; df["near_ich"] = 0
    df.to_csv(cp, index=False); return lab


def score(B, sid, *a):
    return subprocess.run([PY, os.path.join(ROOT, "scripts", "score_css.py"), sid, *a], capture_output=True, text=True, env=dict(os.environ, CSS_BASE=B))


class TestExtentGrading(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.B = tempfile.mkdtemp(prefix="s3_grade_"); study(cls.B)

    @classmethod
    def tearDownClass(cls): shutil.rmtree(cls.B, ignore_errors=True)

    def test_extent_grading_is_tagged_only_and_needs_a_current_extent(self):
        r = score(self.B, "SYN01", "--outline", "extent"); self.assertNotEqual(r.returncode, 0); self.assertIn("needs --tag", r.stdout + r.stderr)
        r = score(self.B, "SYN01", "--outline", "extent", "--tag", "x"); self.assertNotEqual(r.returncode, 0)
        self.assertIn("no current full extent", r.stdout + r.stderr)                  # never graded on a stale / missing extent
        from uengine.imaging import refine as RF
        RF.run(self.B, "SYN01")
        for a in (["--tag", "t_core"], ["--outline", "extent", "--tag", "t_ext"]): self.assertEqual(score(self.B, "SYN01", *a).returncode, 0)
        rv = os.path.join(self.B, "review")
        for f in ("SYN01_score.json", "css_scores.csv", "SYN01_css_mask.nii.gz"): self.assertFalse(os.path.exists(os.path.join(rv, f)), f)   # reader files untouched
        c, e = (json.load(open(os.path.join(rv, f"SYN01_score_{t}.json"))) for t in ("t_core", "t_ext"))
        self.assertEqual(e["outline"], "extent"); self.assertNotIn("outline", c)
        self.assertEqual(c["candidate_volume_mm3"], e["candidate_volume_mm3"])         # the same accepted candidates
        self.assertLessEqual(e["L_clusters"] + e["R_clusters"], c["L_clusters"] + c["R_clusters"])   # wider outlines can only join foci

    def test_untagged_reader_score_unchanged(self):
        B = tempfile.mkdtemp(prefix="s3_reader_")
        try:
            study(B); self.assertEqual(score(B, "SYN01").returncode, 0)
            self.assertTrue(os.path.exists(os.path.join(B, "review", "SYN01_css_mask.nii.gz")))
            self.assertNotIn("outline", json.load(open(os.path.join(B, "review", "SYN01_score.json"))))
        finally: shutil.rmtree(B, ignore_errors=True)


class TestCompareOutlineGrades(unittest.TestCase):
    def test_paired_comparison_and_locked_test_left_out(self):
        import compare_outline_grades as COG
        B = tempfile.mkdtemp(prefix="s3_cmp_")
        try:
            for s in ("SYN01", "SYN02"): study(B, s)
            os.makedirs(os.path.join(B, "labels"))
            pd.DataFrame(dict(study_id=["SYN01", "SYN02", "SYN03"], expert_L=[1, 1, 0], expert_R=[2, 2, 0])).to_csv(os.path.join(B, "labels", "g.csv"), index=False)
            pd.DataFrame(dict(study_id=["SYN02"], split=["test"])).to_csv(os.path.join(B, "labels", "study_meta.csv"), index=False)
            R = COG.run(B, os.path.join(B, "labels", "g.csv"), boot=50, out=os.path.join(B, "results", "oc"))
            self.assertTrue(R["ok"], R); self.assertEqual(list(R["patients"].study_id), ["SYN01"])
            why = {d["study_id"]: d["reason"] for d in R["skipped"]}
            self.assertEqual(why["SYN02"], "locked test patient"); self.assertEqual(why["SYN03"], "no candidate list")
            p = R["patients"].iloc[0]
            self.assertEqual((p.core_L, p.core_R, p.extent_L, p.extent_R), (2, 2, 1, 2)); self.assertEqual(p.closer, "extent")
            t = R["paired"].set_index("scale").loc["total"]; self.assertEqual(t.patients_changed, 1); self.assertEqual(t.extent_closer, 1)
            for f in ("patients", "summary", "paired", "skipped"): self.assertTrue(os.path.exists(os.path.join(B, "results", f"oc_{f}.csv")))
            self.assertFalse(os.path.exists(os.path.join(B, "review", "SYN01_score.json")))   # the reader's score is never written
            R2 = COG.run(B, os.path.join(B, "labels", "g.csv"), boot=50, include_test=True); self.assertEqual(R2["n"], 2)
        finally: shutil.rmtree(B, ignore_errors=True)


class TestShadowExtent(unittest.TestCase):
    def test_extent_value(self):
        import percival_gui as PG
        m = dict(growth_ratio=2.5, leak_warning=True, thickness_mm=None, extent_mm3=float("nan"))
        self.assertEqual(PG._extent_value(m, "extent_growth_ratio"), 2.5)
        for n in ("extent_leak_warning", "extent_thickness_mm", "extent_extent_mm3", "growth_ratio", "extent_missing"): self.assertIsNone(PG._extent_value(m, n))

    def test_propose_registers_once_and_skips_unavailable(self):
        import percival_gui as PG
        from uengine import shadow_governed as SG
        st = tempfile.mkdtemp(prefix="s3_store_")
        try:
            rows = [dict(study="S1", cand_id=i, patient=f"P{i}", y=i % 2, features=dict(extent_thickness_mm=1.0 + i, extent_cc_mm=None, extent_growth_ratio=2.0)) for i in range(6)]
            with mock.patch.object(PG, "_shadow_rows", return_value=(rows, "test")), mock.patch.object(PG, "P", side_effect=lambda *a: os.path.join(st, *a)):
                R = PG.shadow_gov_post("propose_extent", dict(by="Dr Test"))
                self.assertTrue(R["ok"]); self.assertEqual(len(R["registered"]), 1)
                H = SG.listing(st); self.assertEqual(H[0]["variables"], ["extent_thickness_mm"]); self.assertEqual(H[0]["status"], "registered")
                self.assertFalse(any(h["variables"] == ["extent_growth_ratio"] for h in H))        # spec 2.0: growth_ratio is never proposed
                self.assertEqual(H[0]["target_component"], "NOX"); self.assertIn("6 of 6", H[0]["rationale"])
                why = {d["measurement"]: d["reason"] for d in R["skipped"]}; self.assertIn("no current extent", why["extent_cc_mm"])
                self.assertEqual(PG.shadow_gov_post("propose_extent", {})["registered"], [])          # never registered twice
            with mock.patch.object(PG, "_shadow_rows", return_value=([], "no dataset yet")), mock.patch.object(PG, "P", side_effect=lambda *a: os.path.join(st, *a)):
                self.assertFalse(PG.shadow_gov_post("propose_extent", {})["ok"])
        finally: shutil.rmtree(st, ignore_errors=True)

    def test_approved_extent_measure_reaches_nox_rows(self):
        """an approved extent_* NOX measurement is read from the study's current extent (not from the candidate CSV, which has none)"""
        import percival_gui as PG
        from uengine.percival.meta import CHAR
        src = open(os.path.join(ROOT, "app", "percival_gui.py")).read()
        self.assertIn('_extent_value(EXM.get(cid), c) if c.startswith("extent_")', src)
        B = tempfile.mkdtemp(prefix="s3_gather_")
        try:
            study(B)
            ctx = {"B": B, "label": lambda s: s, "patient_of": lambda s: "P-" + s, "patients": lambda: [], "SET": {}}
            with mock.patch.dict(PG.CTX, ctx), mock.patch.object(PG, "P", side_effect=lambda *a: os.path.join(B, "percival", *a)), \
                 mock.patch.object(PG, "nox_feature_set", return_value=(list(CHAR) + ["extent_growth_ratio"], "v001")), \
                 mock.patch.object(PG, "may_read", return_value=True), mock.patch.object(PG, "_maps", return_value={}), \
                 mock.patch.object(PG, "_mark_maps", return_value=([], {})), mock.patch.object(PG, "_predictors", return_value={}):
                rows = PG.gather("SYN01", labelled=False)
            self.assertTrue(rows)
            from uengine.imaging import refine as RF
            M = RF.current(B, "SYN01")["measures"]
            for r in rows: self.assertEqual(r["char"]["extent_growth_ratio"], M[str(r["cand_id"])]["growth_ratio"])
        finally: shutil.rmtree(B, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
