"""NOX 37-measurement incremental value validation (user's framework, 2026-12-01). Synthetic rows / studies only: they verify the
implementation and the mathematics - they can never establish real-world benefit (synthetic runs are marked and cannot be adopted).
Isolated (tests/_isolation.py)."""
import os as _o, sys as _s; _s.path.insert(0, _o.path.dirname(_o.path.abspath(__file__))); import _isolation; _isolation.activate()  # Phase 0: test isolation (must stay first)
import json
import os
import shutil
import sqlite3
import sys
import tempfile
import unittest
from unittest import mock

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
for p in (os.path.join(ROOT, "unified_engine"), os.path.join(ROOT, "app"), os.path.join(ROOT, "scripts")):
    if p not in sys.path: sys.path.insert(0, p)
from uengine.percival import nox_extent_validation as NV, component_registry as CR   # noqa: E402


def rows(sig=1.5, n_pat=24, per=10, seed=1, signal="extent_growth_ratio"):
    """synthetic candidates: cSS signal in ONE extent measure (sig) and weakly in one core measure; two field-strength subgroups"""
    r = np.random.default_rng(seed); out = []
    for q in range(n_pat):
        for c in range(per):
            y = int(r.random() < 0.4)
            out.append(dict(study=f"S{q:02d}", cand_id=c + 1, patient=f"P{q:02d}", y=y,
                            char={k: float(r.normal(0.3 * y if k == "darkness_z" else 0)) for k in NV.CORE},
                            extent={e: float(r.normal(sig * y if e == signal else 0)) for e in dict.fromkeys(NV.EXTENT_V1 + NV.EXTENT)},
                            subgroups=dict(field_strength="3T" if q % 2 else "1.5T")))
    return out


class TestHelpers(unittest.TestCase):
    def test_holm(self):
        a = NV.holm(dict(a=0.01, b=0.04, c=0.03, d=None))
        self.assertAlmostEqual(a["a"], 0.03); self.assertAlmostEqual(a["c"], 0.06); self.assertAlmostEqual(a["b"], 0.06); self.assertNotIn("d", a)

    def test_operating_points(self):
        y = np.array([1, 1, 1, 0, 0, 0, 0]); p = np.array([.9, .8, .3, .7, .6, .2, .1]); st = np.array(["a", "a", "b", "a", "b", "b", "a"])
        self.assertEqual(NV.sens_at_fp(y, p, st, 0.5)[0], 2 / 3)       # 1 FP allowed over 2 studies: threshold just above 0.6
        self.assertEqual(NV.sens_at_fp(y, p, st, 0.0)[0], 2 / 3)       # no FP: above 0.7
        self.assertEqual(NV.fp_at_sens(y, p, st, 1.0), 1.0)            # all 3 cSS -> threshold 0.3 -> 2 FP over 2 studies
        self.assertLess(NV.ece(np.array([0, 1] * 50), np.full(100, 0.5)), 1e-9)

    def test_matrix_reads_core_extent_more_and_interactions(self):
        r = dict(char=dict(a=2.0), extent=dict(extent_cap_frac=0.5), more=dict(b=3.0))
        X = NV.matrix([r], ["a", "extent_cap_frac", "b", "a*b", "missing"])
        self.assertEqual(X[0, :4].tolist(), [2.0, 0.5, 3.0, 6.0]); self.assertTrue(np.isnan(X[0, 4]))

    def test_locked_test_rows_and_unlabelled_rows_refused(self):
        R = rows(n_pat=4, per=3)
        with self.assertRaises(NV.ValidationError): NV.check_rows(R + [dict(R[0], test=True)])
        with self.assertRaises(NV.ValidationError): NV.check_rows(R + [dict(R[0], partition="test")])
        with self.assertRaises(NV.ValidationError): NV.check_rows(R + [dict(R[0], y=None)])

    def test_configurations_keep_the_30_and_cover_the_framework(self):
        C = NV.configurations("1.0")
        for n in ("A", "B", "A_nl", "C"): self.assertIn(n, C)
        for n, (_, cols, _) in C.items(): self.assertTrue(set(NV.CORE) <= set(cols), n)       # the 30 core measurements are always kept
        self.assertEqual(sum(n.startswith("D_add_") for n in C), 7); self.assertEqual(sum(n.startswith("D_drop_") for n in C), 7)
        self.assertEqual(C["B"][2], "A"); self.assertEqual(C["C"][2], "A_nl"); self.assertEqual(C["D_drop_extent_cap_frac"][2], "B")


class TestRealPassRun(unittest.TestCase):
    """a NON-synthetic run on rows with a real signal in one extent measure (as a real project would give)"""
    @classmethod
    def setUpClass(cls):
        cls.st = tempfile.mkdtemp(prefix="nx37_"); cls.R = NV.run(cls.st, rows(), n_boot=100, spec="1.0")   # the frozen baseline stays reproducible

    @classmethod
    def tearDownClass(cls): shutil.rmtree(cls.st, ignore_errors=True)

    def test_same_outer_folds_for_every_model(self):
        F = self.R["folds"]; pats = [p for f in F for p in f]
        self.assertEqual(len(pats), len(set(pats))); self.assertEqual(len(pats), 24)            # patient-grouped, disjoint, complete
        for n, m in self.R["metrics"].items(): self.assertEqual(m["n"], 240, n)              # every model scored every candidate out of fold

    def test_signal_found_noise_not(self):
        V = self.R["verdicts"]
        self.assertEqual(V["B"]["status"], "pass"); self.assertEqual(V["D_add_extent_growth_ratio"]["status"], "pass")
        self.assertNotEqual(V["D_add_extent_cap_frac"]["status"], "pass")                    # pure noise: never accepted
        self.assertNotEqual(V["D_drop_extent_growth_ratio"]["status"], "pass")               # removing the informative one hurts
        self.assertLess(self.R["comparisons"]["B"]["logloss"]["delta"], 0)
        self.assertIn("B", self.R["accepted"]); self.assertTrue(any(r["configuration"] == "D_add_extent_cap_frac" for r in self.R["rejected"]))

    def test_metrics_and_feature_analysis_are_complete(self):
        m = self.R["metrics"]["B"]
        for k in ("auc", "pr_auc", "logloss", "brier", "calib_slope", "ece", "sens_at_fp", "operating_point", "patient", "subgroups"): self.assertIn(k, m)
        self.assertIn("field_strength", m["subgroups"]); self.assertIn("field_strength=3T", self.R["comparisons"]["B"]["subgroups"])
        FA = self.R["feature_analysis"]
        self.assertEqual(set(FA["redundancy"]), set(NV.EXTENT_V1)); self.assertIn("extent_growth_ratio", FA["vif"])
        self.assertEqual(FA["coefficient_stability"]["extent_growth_ratio"]["sign_consistency"], 1.0)
        self.assertIn("descriptive only", FA["note"]); self.assertIn("C", FA["interaction_depth_chosen"])

    def test_record_is_immutable_and_indexed_in_pensieve(self):
        p = os.path.join(self.st, "experiments", f"{self.R['id']}.json"); self.assertTrue(os.path.exists(p))
        with self.assertRaises(NV.ValidationError): NV._write(p, {})
        self.assertEqual(NV.listing(self.st)[-1]["id"], self.R["id"])
        from uengine import pensieve_index as PI
        base = tempfile.mkdtemp(prefix="nx37_base_")
        try:
            shutil.copytree(self.st, os.path.join(base, "percival"))
            self.assertEqual(PI.update_experiments(base)["n"], len(self.R["verdicts"]))
            con = sqlite3.connect(PI.path(base))
            st = dict(con.execute("SELECT configuration, status FROM experiments").fetchall()); con.close()
            self.assertEqual(st["B"], "pass"); self.assertNotEqual(st["D_add_extent_cap_frac"], "pass")   # rejected configurations are kept too
            R2 = PI.rebuild(base, studies=[]); self.assertEqual(R2["counts"].get("experiments", None), None)   # TABLES counts only
            self.assertEqual(PI.summary(base)["counts"]["experiments"], len(self.R["verdicts"]))
        finally: shutil.rmtree(base, ignore_errors=True)

    def test_adopt_only_a_passing_configuration(self):
        with self.assertRaises(NV.ValidationError): NV.adopt(self.st, self.R["id"], "D_add_extent_cap_frac", "Dr Test", "noise", CR.CONFIRM)
        Vn = NV.adopt(self.st, self.R["id"], "B", "Dr Test", "validated incremental value", CR.CONFIRM)
        self.assertEqual(Vn["config"]["feature_set"], NV.CORE + NV.EXTENT_V1); self.assertEqual(Vn["config"]["validation_run"], self.R["id"])
        self.assertEqual(CR.active(self.st, "NOX")["version"], Vn["version"])
        CR.rollback(self.st, "NOX", "Dr Test", "undo", CR.CONFIRM); self.assertEqual(CR.active(self.st, "NOX")["version"], "v000")


class TestNotEvidence(unittest.TestCase):
    def test_synthetic_run_is_an_implementation_check_and_cannot_be_adopted(self):
        st = tempfile.mkdtemp(prefix="nx37_syn_")
        try:
            R = NV.run(st, rows(), n_boot=60, synthetic=True, spec="1.0")
            self.assertTrue(all(v["status"] == "implementation_check_only" for v in R["verdicts"].values())); self.assertEqual(R["accepted"], [])
            with self.assertRaises(NV.ValidationError): NV.adopt(st, R["id"], "B", "Dr Test", "x", CR.CONFIRM)
        finally: shutil.rmtree(st, ignore_errors=True)

    def test_too_few_patients_is_insufficient_data(self):
        st = tempfile.mkdtemp(prefix="nx37_few_")
        try:
            R = NV.run(st, rows(n_pat=8), n_boot=60, spec="1.0")
            self.assertFalse(R["data"]["sufficient"]); self.assertIn("patients", R["data"]["short"])
            self.assertTrue(all(v["status"] == "insufficient_data" for v in R["verdicts"].values()))
        finally: shutil.rmtree(st, ignore_errors=True)

    def test_hypothesis_configuration_is_validated_with_the_same_framework(self):
        st = tempfile.mkdtemp(prefix="nx37_h_")
        try:
            R0 = rows(n_pat=8, per=6)
            for r in R0: r["more"] = dict(new_width_mm=float(r["y"]))
            R = NV.run(st, R0, n_boot=60, extra={"H_H001": ("logistic", NV.CORE + ["new_width_mm"], "A")}, purpose="shadow H001", spec="1.0")
            self.assertIn("H_H001", R["verdicts"]); self.assertEqual(R["purpose"], "shadow H001")
        finally: shutil.rmtree(st, ignore_errors=True)


class TestMeasurementValidation(unittest.TestCase):
    def test_robustness_on_a_synthetic_study(self):
        import nibabel as nib
        from scipy import ndimage as ndi
        from uengine.imaging import synthetic_images as SI
        B = tempfile.mkdtemp(prefix="nx37_img_")
        try:
            SI.write_study(B, "SYN01"); C = nib.load(os.path.join(B, "review", "SYN01_candidates.nii.gz")); lab = np.asarray(C.dataobj)
            os.makedirs(os.path.join(B, "work"), exist_ok=True)
            nib.save(nib.Nifti1Image(ndi.binary_dilation(lab > 0, iterations=2).astype(np.uint8), C.affine), os.path.join(B, "work", "SYN01_dark.nii.gz"))
            before = sorted(os.listdir(os.path.join(B, "review")))
            M = NV.robustness(B, ["SYN01", "MISSING"])
            self.assertEqual(M["studies"], ["SYN01"]); self.assertTrue(M["invariants"]["ok"], M["invariants"]); self.assertTrue(M["reproducible_exactly"])
            for k, v in M["median_relative_change"].items(): self.assertEqual(v["translation"], 0.0, k)     # pure translation changes nothing
            self.assertIsNotNone(M["median_relative_change"]["extent_extent_mm3"]["registration"])
            self.assertEqual(sorted(os.listdir(os.path.join(B, "review"))), before)                         # read only
        finally: shutil.rmtree(B, ignore_errors=True)


class TestSpec2(unittest.TestCase):
    """2026-12-01 revised experimental specification (after the segmentation geometry audit)"""
    def test_spec2_measures(self):
        S = NV.SPECS["2.0"]; self.assertEqual(NV.SPEC_DEFAULT, "2.0")
        self.assertEqual(set(S["predictors"]), {"extent_extent_mm3", "extent_thickness_mm", "extent_contrast_in_out", "extent_extent_mm", "extent_cc_mm"})
        self.assertEqual(set(S["provisional"]), {"extent_contrast_in_out", "extent_extent_mm"})
        self.assertNotIn("extent_growth_ratio", S["predictors"]); self.assertNotIn("extent_extent_slices", S["predictors"])
        self.assertNotIn("extent_cap_frac", S["predictors"]); self.assertEqual(S["qc"], "extent_cap_frac")
        for n, (_, cols, _) in NV.configurations("2.0").items():
            self.assertNotIn("extent_cap_frac", cols, n); self.assertNotIn("extent_growth_ratio", cols, n)       # never a predictor
        self.assertEqual(NV.SPECS["1.0"]["predictors"], NV.EXTENT_V1)                                          # the frozen set is unchanged

    def test_cap_frac_is_a_qc_stratum_and_cc_mm_is_resolution_independent(self):
        self.assertEqual(NV.qc_stratum(dict(extent=dict(extent_cap_frac=0.5)), "2.0"), "cap-bounded")
        self.assertEqual(NV.qc_stratum(dict(extent=dict(extent_cap_frac=0.1)), "2.0"), "image-bounded")
        self.assertEqual(NV.qc_stratum(dict(extent={}), "2.0"), "unknown"); self.assertIsNone(NV.qc_stratum(dict(extent={}), "1.0"))
        M = {1: dict(extent_slices=10)}
        self.assertEqual(NV.with_cc(M, (0.5, 0.5, 1.0))[1]["cc_mm"], 10.0); self.assertEqual(NV.with_cc({1: dict(extent_slices=5)}, (0.5, 0.5, 2.0))[1]["cc_mm"], 10.0)

    def test_spec2_run_records_spec_and_qc(self):
        st = tempfile.mkdtemp(prefix="nx37_v2_")
        try:
            R0 = rows(n_pat=8, per=6, signal="extent_thickness_mm")
            for i, r in enumerate(R0): r["extent"]["extent_cap_frac"] = 0.5 if i % 3 == 0 else 0.05
            R = NV.run(st, R0, n_boot=60)
            self.assertEqual(R["spec"]["version"], "2.0"); self.assertEqual(R["segmentation_qc"]["indicator"], "extent_cap_frac")
            self.assertIn("cap-bounded", R["segmentation_qc"]["share"]); self.assertIn("segmentation_qc", R["metrics"]["B"]["subgroups"])
            self.assertIn("D_add_extent_cc_mm", R["verdicts"]); self.assertNotIn("D_add_extent_growth_ratio", R["verdicts"])
        finally: shutil.rmtree(st, ignore_errors=True)


class TestAppIntegration(unittest.TestCase):
    def test_shadow_lab_nox_approval_needs_a_framework_pass(self):
        import percival_gui as PG
        from uengine import shadow_governed as SG
        st = tempfile.mkdtemp(prefix="nx37_app_")
        try:
            with mock.patch.object(PG, "P", side_effect=lambda *a: os.path.join(st, *a)):
                H = SG.register(st, "NOX", "nox_measurement", ["extent_growth_ratio"], "test")
                H.update(status="confirmed", discovery=dict(synthetic=False)); SG._js(os.path.join(SG._dir(st, "hypotheses"), f"{H['id']}.json"), H)
                r = PG.shadow_gov_post("approve", dict(id=H["id"], by="Dr Test", reason="x", confirm=CR.CONFIRM))
                self.assertFalse(r["ok"]); self.assertIn("37-measurement validation", r["error"])
                self.assertEqual(CR.active(st, "NOX")["version"], "v000")                     # nothing changed
                H["framework"] = dict(run="nox37_run001", status="no_improvement"); SG._js(os.path.join(SG._dir(st, "hypotheses"), f"{H['id']}.json"), H)
                self.assertIn("no_improvement", PG.shadow_gov_post("approve", dict(id=H["id"], by="Dr Test", reason="x", confirm=CR.CONFIRM))["error"])
        finally: shutil.rmtree(st, ignore_errors=True)

    def test_gather_rows_carry_the_extent_measures_and_routes_exist(self):
        src = open(os.path.join(ROOT, "app", "percival_gui.py")).read(); app = open(os.path.join(ROOT, "app", "css_app.py")).read()
        self.assertIn("extent={e: _extent_value(EXM.get(cid), e) for e in EXTENT_ROW}", src); self.assertIn("v=11", src)
        for r in ('op == "nox37"', 'op == "nox37_run"', 'op == "nox37_adopt"'): self.assertIn(r, app)
        js = open(os.path.join(ROOT, "app", "percival_view.js")).read()
        self.assertIn('data-pv="nox37"', js); self.assertIn('data-shg="validate"', js)


if __name__ == "__main__":
    unittest.main()
