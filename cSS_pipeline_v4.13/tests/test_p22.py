"""P2.2 "start training quickly" (2026-12-08) on synthetic data only (temporary folders; no patient data). Isolated.

1  patient weights reach the calibration, the meta-ensemble bootstrap and the validation logloss of fit_nested
2  LUMOS: new training without the footprint map, old models load with it; the image origin check (AUC > 0.75 -> marks not used)
3  NOX v000-p22: x2_core_contrast_nu out, acquisition in (missing TE / field = None + indicator, never 0)
4  top-30 gates: patients lost / lesion sensitivity vs the ALBUS ordering; "not evaluable" without data
5  code hashes in every model / dataset manifest; the reference-standard submit refuses a broken chain
6  import: several MRN matches reuse one patient + record a conflict; duplicate-patient and unlinked reports (codes / counts only)
7  lockbox seal: seed + selection, all exams of a patient, earliest exam, refusals (unlinked / duplicates / detected)
8  lockbox exams blocked in the app, the reviewer and the export; the free-read server logs access
9  training-review sample plan: top 30 + 5 + 5, seeded, saved, reused
10 the blind completion gate counts the SHOWN candidates; uncalled candidates are never negatives
12 series choice: < 10 slices skipped, DERIVED / MPR last, oversized refused when a native SWI exists; oversized-only resampled
13 acquisition from the chosen SWI's sidecar (legacy exams unchanged); sequence from ImageType OR description; slice from the voxel"""
import os as _o, sys as _s; _s.path.insert(0, _o.path.dirname(_o.path.abspath(__file__))); import _isolation; _isolation.activate()  # Phase 0: test isolation (must stay first)
import hashlib
import json
import os
import shutil
import sys
import tempfile
import unittest
from unittest import mock

import nibabel as nib
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
for p in (os.path.join(ROOT, "app"), os.path.join(ROOT, "scripts"), os.path.join(ROOT, "unified_engine"),
          os.path.join(ROOT, "reference_audit", "reference_standard")):
    if p not in sys.path: sys.path.insert(0, p)
from uengine.percival import meta as MT, validation as V, cnn as CNN, learners as LR, lockbox as LB, lockbox_seal as LS   # noqa: E402
from uengine import provenance as PV                                                                                    # noqa: E402

src = lambda rel: open(os.path.join(ROOT, rel)).read()


class T1Weights(unittest.TestCase):
    def test_weights_are_passed(self):
        s = src("unified_engine/uengine/percival/meta.py")
        # FINAL JOB T6 (owner, 2026-12-09): calibration still gets weights, now the inverse-inclusion weights without the patient cap
        self.assertIn("V.calibrate(meta_oof, y, MFID, calibration_weights(dev), CAL_LAMBDA)", s)
        self.assertIn("MT.V.calibrate(oofs_in[chosen], ytr, mfid, MT.calibration_weights(R), MT.CAL_LAMBDA)", src("unified_engine/uengine/percival/nested.py"))
        self.assertIn("y[idx], g[idx], w[idx])", s)
        self.assertIn("np.asarray(w, float)[te]", src("unified_engine/uengine/ml_component.py"))

    def test_weighted_calibration_differs(self):
        rng = np.random.default_rng(0); z = rng.normal(0, 2, 200); y = (rng.random(200) < 1 / (1 + np.exp(-z))).astype(float)
        w = np.where(np.arange(200) < 20, 10.0, 0.5)
        f = np.repeat(np.arange(5), 40); a = V.calibrate(z, y, f, None, 1.0); b = V.calibrate(z, y, f, w, 1.0)
        self.assertNotEqual(json.dumps(a, sort_keys=True, default=str), json.dumps(b, sort_keys=True, default=str))

    def test_fit_nested_runs_with_weights(self):
        from uengine.ml_component import PenalizedLogistic
        rng = np.random.default_rng(1); X = rng.normal(size=(120, 2)); y = (X[:, 0] + rng.normal(0, 1, 120) > 0).astype(float)
        g = np.repeat(np.arange(12).astype(str), 10)
        m = PenalizedLogistic(["a", "b"]).fit_nested(X, y, g, w=rng.uniform(0.2, 3, 120))
        self.assertTrue(np.isfinite(m.logit(X)).all())


class T2Lumos(unittest.TestCase):
    def test_footprint_blanked_for_new_training_only(self):
        X = np.ones((2,) + CNN.IN_SHAPE, np.float32)
        Y = CNN.input_maps(X, False); self.assertEqual(float(Y[:, 2].sum()), 0.0); self.assertEqual(float(X[:, 2].sum()), 2 * 49 * 25)
        self.assertIs(CNN.input_maps(X, True), X)
        self.assertFalse(CNN.FOOTPRINT_NEW); self.assertEqual(CNN.channels_of(False), CNN.CHANNELS[:2])
        self.assertIn("use_footprint=FOOTPRINT_NEW", src("unified_engine/uengine/percival/meta.py"))

    def test_old_models_load_with_footprint(self):
        m = CNN.SmallCNN(0); d = m.to_json() if getattr(m, "p", None) else None
        if d is None:
            m.p = {"w": np.zeros(2, np.float32)}; m.history = []; d = m.to_json()
        old = {k: v for k, v in d.items() if k not in ("use_footprint", "lumos_input")}
        self.assertTrue(CNN.SmallCNN.from_json(old).use_footprint)
        n = CNN.SmallCNN(0, use_footprint=False); n.p = m.p; n.history = []
        self.assertFalse(CNN.SmallCNN.from_json(n.to_json()).use_footprint); self.assertEqual(n.to_json()["lumos_input"], CNN.LUMOS_INPUT_NEW)
        self.assertTrue(LR.PixelLogistic().use_footprint); self.assertFalse(LR.PixelLogistic(use_footprint=False).use_footprint)
        self.assertIn('d.get("use_footprint", True)', src("unified_engine/uengine/percival/learners.py"))

    def test_image_origin_check(self):
        rng = np.random.default_rng(2)
        P = rng.normal(0, 1, (40,) + CNN.IN_SHAPE).astype(np.float32)
        Mk = rng.normal(0, 1, (40,) + CNN.IN_SHAPE).astype(np.float32); Mk[:, 0] += 3.0          # marks differ in the SWI maps
        g1 = [f"p{i % 10}" for i in range(40)]; g2 = [f"q{i % 10}" for i in range(40)]
        self.assertGreater(MT.image_origin_auc(P, Mk, g1, g2), MT.ORIGIN_AUC_MAX)
        F = rng.normal(0, 1, (40,) + CNN.IN_SHAPE).astype(np.float32); F[:, 2] += 5.0              # differ in the footprint only
        a = MT.image_origin_auc(P, F, g1, g2); self.assertLess(a, MT.ORIGIN_AUC_MAX)              # blanked -> cannot tell
        self.assertGreater(MT.image_origin_auc(P, F, g1, g2, use_footprint=True), MT.ORIGIN_AUC_MAX)
        self.assertIsNone(MT.image_origin_auc(P[:2], Mk[:2], g1[:2], g2[:2]))
        s = src("unified_engine/uengine/percival/meta.py")
        self.assertIn("not used: the LUMOS input reveals", s)


class T3Nox(unittest.TestCase):
    def test_feature_set(self):
        self.assertNotIn("x2_core_contrast_nu", MT.CHAR_NEW); self.assertIn("x2_core_contrast_nu", MT.CHAR)
        for c in MT.ACQ_FEATURES: self.assertIn(c, MT.CHAR_NEW)
        self.assertEqual(MT.NOX_BUILTIN_VERSION_NEW, "v000-p22")

    def test_acquisition_missing_never_zero(self):
        a = MT.acquisition_features(dict(acquisition=dict(TE_ms=20.0, field_T=3, slice_thickness_mm=1.2, sequence="SWI")))
        self.assertEqual((a["acq_te_ms"], a["acq_field_t"], a["acq_slice_mm"], a["acq_seq_swi"]), (20.0, 3.0, 1.2, 1.0))
        self.assertEqual((a["acq_te_missing"], a["acq_field_missing"]), (0.0, 0.0))
        b = MT.acquisition_features(dict(acquisition=dict(TE_ms=0, field_T=None, sequence="T2*-GRE", series_description="SWAN 3D"), voxel_mm=[0.5, 0.5, 2.0]))
        self.assertIsNone(b["acq_te_ms"]); self.assertIsNone(b["acq_field_t"]); self.assertEqual((b["acq_te_missing"], b["acq_field_missing"]), (1.0, 1.0))
        self.assertEqual(b["acq_slice_mm"], 2.0); self.assertEqual(b["acq_seq_swi"], 1.0)
        c = MT.acquisition_features({}); self.assertIsNone(c["acq_seq_swi"]); self.assertEqual(c["acq_te_missing"], 1.0)


class T4Gates(unittest.TestCase):
    def setUp(self):
        # 2 exams / 2 patients, 40 candidates each; cSS: P1 rank 1 and rank 35, P2 rank 2
        self.st = np.r_[["E1"] * 40, ["E2"] * 40]; self.g = np.r_[["P1"] * 40, ["P2"] * 40]
        self.y = np.zeros(80); self.y[[0, 34, 41]] = 1
        self.albus = -np.r_[np.arange(40), np.arange(40)].astype(float)

    def test_pass_and_fail(self):
        A = V.top_k(self.y, self.albus, self.st, self.g)
        self.assertEqual(A["n_caught"], 2); self.assertAlmostEqual(A["lesion_sensitivity"], 2 / 3)
        better = self.albus.copy(); better[34] = 10
        self.assertEqual(V.top_k_gates(A, V.top_k(self.y, better, self.st, self.g))["status"], "pass")
        worse = self.albus.copy(); worse[41] = -100                     # P2's only cSS falls out of the top 30
        G = V.top_k_gates(A, V.top_k(self.y, worse, self.st, self.g))
        self.assertEqual(G["status"], "fail"); self.assertEqual(G["lost_patients"], 1); self.assertEqual(len(G["reasons"]), 2)

    def test_missed_in_denominator_and_not_evaluable(self):
        self.assertAlmostEqual(V.top_k(self.y, self.albus, self.st, self.g, n_missed=1)["lesion_sensitivity"], 2 / 4)
        z = V.top_k(np.zeros(80), self.albus, self.st, self.g)
        self.assertEqual(V.top_k_gates(z, z)["status"], "not evaluable")
        self.assertEqual(V.top_k_gates(None, None)["status"], "not evaluable")

    def test_acceptance_uses_gates(self):
        s = src("unified_engine/uengine/percival/meta.py")
        self.assertIn("top_k_gates=gk", s)


class T5Provenance(unittest.TestCase):
    def test_code_hashes(self):
        h = PV.code_hashes()
        for r in PV.CODE_HASHED: self.assertIn(r, h["files"]); self.assertIsNotNone(h["files"][r])
        self.assertTrue(any(r.startswith("unified_engine/uengine/percival/") for r in h["files"]))
        self.assertEqual(len(h["digest"]), 64); self.assertEqual(h, PV.code_hashes())
        self.assertIn('model["code_sha256"] = _PV.code_hashes()', src("unified_engine/uengine/percival/meta.py"))
        self.assertIn("code_sha256", src("unified_engine/uengine/percival/datasets.py"))

    def test_submit_refuses_a_broken_chain(self):
        import workflow as W, schema as S
        b = tempfile.mkdtemp(); p = W._store(b); os.makedirs(os.path.dirname(p))
        with open(p, "w") as f: f.write(json.dumps(dict(phase="A", study="X", record_sha256="0" * 64, prev_sha256=None)) + "\n")
        before = open(p).read()
        with self.assertRaises(S.RecordError) as c: W.submit(b, dict(phase="A", study="Y"))
        self.assertIn("does not verify", str(c.exception)); self.assertEqual(open(p).read(), before)
        shutil.rmtree(b)


class FakeID:
    def __init__(self, R, unlocked=True): self.R, self._u, self.problem = R, unlocked, None
    def unlocked(self): return self._u


def registry(studies, conflicts=()):
    R = dict(patients={}, studies={}, conflicts=list(conflicts))
    for i, (code, pat, extra) in enumerate(studies):
        R["patients"].setdefault(pat, dict(created=f"2026-01-{i + 1:02d}"))
        R["studies"][f"s{i}"] = dict(file_key=code, deid_code=code, patient_uuid=pat, **extra)
    return R


LINK = dict(identity_basis="import:excel")


class T6Import(unittest.TestCase):
    def test_multi_mrn_reuses_and_records(self):
        import import_wizard as IW
        R = registry([("Study-001", "pB", LINK), ("Study-002", "pA", LINK)]); R["patients"]["pA"]["created"] = "2025-01-01"
        ID = FakeID(R)
        self.assertEqual(IW._reuse_with_conflict(ID, ["pB", "pA"], "Study-003", "owner"), "pA")
        c = R["conflicts"][0]; self.assertEqual((c["kind"], c["resolved"], c["file_key"]), ("mrn_matches_several_patients", False, "Study-003"))
        self.assertNotIn("mrn", json.dumps(c).lower().replace("mrn_matches", ""))
        s = src("app/import_wizard.py"); self.assertIn("existing = [_reuse_with_conflict(ID, existing, fk, by)]", s)

    def test_locked_vault_refused(self):
        s = src("app/import_wizard.py")
        self.assertIn("if ID is not None and (not ID.unlocked() or getattr(ID, \"problem\", None)):", s)

    def test_reports(self):
        import import_wizard as IW
        b = tempfile.mkdtemp(); os.makedirs(os.path.join(b, "app_data", "identity"))
        R = registry([("Study-001", "pA", dict(LINK, fingerprint="f1")), ("Study-002", "pB", dict(LINK, fingerprint="f1")),
                      ("Study-003", "pC", dict(identity_basis="assumed:one-patient-per-study")), ("Study-004", "pD", {})],
                     conflicts=[dict(kind="mrn_matches_several_patients", file_key="Study-001", resolved=False)])
        json.dump(R, open(IW.registry_path(b), "w"))
        D = IW.duplicate_patient_report(b)
        self.assertEqual(D["image_groups"][0]["studies"], ["Study-001", "Study-002"]); self.assertEqual(D["recorded_mrn_conflicts"]["unresolved"], 1)
        self.assertIn("not evaluated", D["mrn_groups"]); self.assertEqual(D["n_groups"], 2)
        U = IW.unlinked_report(b, ["Study-001", "Study-003", "Study-004", "Study-009"])
        self.assertEqual((U["missing"], U["assumed"], U["unconfirmed"], U["n_unlinked"]), (["Study-009"], ["Study-003"], ["Study-004"], 3))
        shutil.rmtree(b)


class T7Seal(unittest.TestCase):
    def setUp(self):
        self.b = tempfile.mkdtemp(); os.makedirs(os.path.join(self.b, "review"))
        self.R = registry([("Study-001", "pA", LINK), ("Study-002", "pB", LINK), ("Study-003", "pB", LINK), ("Study-004", "pC", LINK),
                           ("Study-005", "pD", LINK)])
        self.dates = {"Study-002": "20240105", "Study-003": "20230101", "Study-004": "20220202", "Study-005": "20210303"}
        self.plan = os.path.join(self.b, "plan.md"); open(self.plan, "w").write("plan")
        os.makedirs(os.path.join(self.b, "app_data", "identity"))                       # P2.2b: the guards also read the registry (patient check)
        json.dump(self.R, open(os.path.join(self.b, "app_data", "identity", "registry.json"), "w"))
        self._env = mock.patch.dict(os.environ, {"CSS_BASE": self.b}); self._env.start()     # restored in tearDown
        # P2.3 item 2: the synthetic codes Study-001..005 are also real codes in the committed audit list (audit_used_codes.txt), which would
        # (correctly) keep them out of the lockbox; this fixture tests the selection itself, so it uses an empty audit list
        aud = os.path.join(self.b, "audit_used_codes.txt"); open(aud, "w").write("# empty\n")
        self._aud = mock.patch.object(LS, "AUDIT_USED_FILE", aud); self._aud.start()

    def tearDown(self): self._aud.stop(); self._env.stop(); shutil.rmtree(self.b)

    def test_selection(self):
        sel = LS.plan_selection(self.b, ["Study-001"], registry=self.R, date_of=self.dates.get, duplicates=0)
        self.assertEqual(sel["problems"], []); self.assertEqual(set(sel["patients"]), {"pB", "pC", "pD"})
        order = sorted(["pB", "pC", "pD"], key=lambda u: hashlib.sha256(f"percival-lockbox-v1|{u}".encode()).hexdigest())
        self.assertEqual(sel["patients"], order)
        self.assertEqual(sel["exams_by_patient"]["pB"], ["Study-002", "Study-003"]); self.assertEqual(sel["analysis_exam"]["pB"], "Study-003")
        one = LS.plan_selection(self.b, ["Study-001"], n=1, registry=self.R, date_of=self.dates.get, duplicates=0)
        self.assertEqual(one["patients"], order[:1])

    def test_refusals(self):
        R = registry([("Study-001", "pA", LINK), ("Study-002", "pB", {})])
        self.assertTrue(any("unlinked" in p for p in LS.plan_selection(self.b, ["Study-001"], registry=R, date_of=self.dates.get, duplicates=0)["problems"]))
        self.assertTrue(any("duplicate" in p for p in LS.plan_selection(self.b, ["Study-001"], registry=self.R, date_of=self.dates.get, duplicates=1)["problems"]))
        open(os.path.join(self.b, "review", "Study-004_candidates.csv"), "w").write("cand_id\n")
        self.assertTrue(any("before detection" in p for p in LS.plan_selection(self.b, ["Study-001"], registry=self.R, date_of=self.dates.get, duplicates=0)["problems"]))
        with self.assertRaises(LS.SealRefused):
            LS.seal_after_import(self.b, self.plan, "owner", "test", LB.CONFIRM, ["Study-001"], registry=self.R, date_of=self.dates.get)
        self.assertIsNone(LB.sealed(self.b))

    def test_seal_record_and_guards(self):
        with mock.patch.object(LS, "_duplicates", return_value=0):
            rec = LS.seal_after_import(self.b, self.plan, "owner", "test", LB.CONFIRM, ["Study-001"], registry=self.R, date_of=self.dates.get)
        self.assertEqual(rec["selection"]["seed"], "percival-lockbox-v1"); self.assertEqual(rec["selection"]["selected"], 3)
        self.assertEqual(len(rec["exam_hashes"]), 4); self.assertEqual(len(rec["analysis_exam_hashes"]), 3)
        txt = json.dumps(rec); self.assertNotIn("Study-00", txt); self.assertNotIn("pB", txt)
        self.assertTrue(LB.is_lockbox_study("Study-003", self.b)); self.assertFalse(LB.is_lockbox_study("Study-001", self.b))
        self.assertTrue(LB.is_lockbox("pC", self.b)); self.assertFalse(LB.is_lockbox("pA", self.b))
        # item 8: the guards
        import study_export as SE
        self.assertTrue(SE._lockbox(self.b, "Study-002", {})); self.assertFalse(SE._lockbox(self.b, "Study-001", {}))
        self.assertTrue(SE._lockbox(self.b, "Study-099", dict(patient_uuid="pD")))
        import review_web as RW
        with mock.patch.object(RW, "B", self.b):
            self.assertTrue(RW.lockbox_blocked("Study-004")); self.assertFalse(RW.lockbox_blocked("Study-001"))
        import percival_gui as PG
        with mock.patch.object(PG, "B", return_value=self.b), mock.patch.object(PG, "IDS", return_value=mock.Mock(patient=lambda s: "pZ")):
            self.assertTrue(PG.lockbox_blocked("Study-005")); self.assertFalse(PG.lockbox_blocked("Study-001"))
        with mock.patch.object(PG, "B", return_value=self.b), mock.patch.object(LB, "_registry_index", side_effect=RuntimeError("x")):
            self.assertTrue(PG.lockbox_blocked("Study-001"))                                        # fail closed (P2.2c: one rule, lockbox.exam_blocked)
        LB.log_access(self.b, "owner", "Study-002", "volume:swi")
        ev = [e for e in LB.events(self.b) if e.get("event", e.get("kind")) == "free_read_access" or "free_read_access" in json.dumps(e)]
        self.assertTrue(ev); self.assertNotIn("Study-002", json.dumps(ev))
        for f, words in (("app/percival_gui.py", ("lockbox_blocked(sid)",)), ("scripts/review_web.py", ("lockbox_blocked(",)),
                         ("scripts/free_read_web.py", ("lockbox_log(",))):
            for w in words: self.assertIn(w, src(f))

    def test_no_seal_no_block(self):
        import study_export as SE
        self.assertFalse(SE._lockbox(self.b, "Study-002", {}))


class T9T10Review(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import review_web as RW
        cls.RW = RW

    def test_sample_plan(self):
        RW = self.RW; ids = list(range(1, 101))
        P = RW.sample_plan("SPL01", ids, write=True)
        self.assertEqual(P["top"], list(range(1, 31))); self.assertEqual(len(P["mid"]), 5); self.assertEqual(len(P["tail"]), 5)
        self.assertTrue(all(31 <= i <= 60 for i in P["mid"])); self.assertTrue(all(i > 60 for i in P["tail"]))
        self.assertTrue(os.path.exists(os.path.join(RW.B, "review", "SPL01_sample_plan.json")))
        self.assertEqual(RW.sample_plan("SPL01", ids)["created"], P["created"])                     # reused
        os.remove(os.path.join(RW.B, "review", "SPL01_sample_plan.json"))
        self.assertEqual(RW.sample_plan("SPL01", ids, write=False)["shown"], P["shown"])            # deterministic
        self.assertNotEqual(RW.sample_plan("SPL02", ids, write=False)["mid"] + RW.sample_plan("SPL02", ids, write=False)["tail"], P["mid"] + P["tail"])
        small = RW.sample_plan("SPL03", list(range(1, 21)), write=False); self.assertEqual(small["shown"], list(range(1, 21)))

    def test_completion_counts_shown(self):
        s = src("scripts/review_web.py")
        self.assertIn('if blind and fin["shown_all_called"]:', s); self.assertIn('_sh <= set(int(k) for k in c)', s)
        self.assertIn("active_seconds", s); self.assertIn("ACT.secs()", src("scripts/review_web.html"))

    def test_uncalled_never_negative(self):
        s = src("app/percival_gui.py")
        i = s.index("def label_summary(sid):"); body = s[i:i + 6000]
        self.assertIn("H = r.get(\"history\") or []\n            if not H: continue", body)


class T12Series(unittest.TestCase):
    def test_choose(self):
        import series_detect as SD
        S = lambda p, **k: dict(path=p, ok=True, type="SWI", format="NIfTI", files=1, **k)
        loc = S("loc", voxel=[0.4, 0.4, 5], shape=[512, 512, 3])
        mpr = S("mpr", voxel=[0.3, 0.3, 0.6], shape=[300, 300, 200], image_type="DERIVED\\SECONDARY\\MPR")
        big = S("big", voxel=[0.17, 0.17, 1.2], shape=[1072, 1272, 120])
        nat = S("nat", voxel=[0.5, 0.5, 1.2], shape=[448, 512, 120])
        self.assertEqual(SD.choose([loc, mpr, big, nat])[0]["SWI"], "nat")
        self.assertEqual(SD.choose([loc, mpr, nat])[0]["SWI"], "nat")             # finer reformat goes last
        p, a, n = SD.choose_detail([loc, big])
        self.assertEqual(p["SWI"], "big"); self.assertTrue(any("resampled" in x["reason"] for x in n))
        self.assertNotIn("SWI", SD.choose([loc])[0])
        d = dict(path="d", ok=True, type="T1", format="DICOM", files=30, voxel=[0.9, 0.9, 1.0], shape=[256, 256, 30])
        self.assertLess(SD.extent_mm(d), 100)                                     # DICOM coverage still from the slice axis only
        self.assertEqual(SD._sidecar_te_field({"EchoTime": 0.02, "MagneticFieldStrength": 3}), (20.0, 3.0))
        self.assertEqual(SD._sidecar_te_field({"EchoTime": 0}), (None, None))

    def test_resample(self):
        import swi_resample as SR
        b = tempfile.mkdtemp()
        for d in ("data", "work", "review"): os.makedirs(os.path.join(b, d))
        A = np.diag([0.2, 0.2, 1.5, 1.0])
        a = np.zeros((100, 80, 6), np.float32); a[40:60, 30:50, :] = 100.0
        nib.save(nib.Nifti1Image(a, A), os.path.join(b, "data", "RS1_swi.nii"))
        nib.save(nib.Nifti1Image(np.where(a > 0, 1.0, -1.0).astype(np.float32), A), os.path.join(b, "data", "RS1_phase.nii.gz"))
        with mock.patch.dict(os.environ, {"CSS_BASE": b}), mock.patch.object(SR, "MAX_VOXELS", 10_000):
            SR.main(["RS1"])
        o = nib.load(os.path.join(b, "data", "RS1_swi.nii")); self.assertEqual(o.shape, (40, 32, 6))
        self.assertTrue(np.allclose(o.header.get_zooms()[:3], (0.5, 0.5, 1.5)))
        c0 = nib.load(os.path.join(b, "work", "RS1_swi_original.nii")).affine @ [49.5, 39.5, 0, 1]
        self.assertTrue(np.allclose(o.affine @ [19.5, 15.5, 0, 1], c0, atol=1e-4))               # same field of view
        ph = np.asarray(nib.load(os.path.join(b, "data", "RS1_phase.nii.gz")).dataobj); self.assertEqual(set(np.unique(ph)), {-1.0, 1.0})
        m = json.load(open(os.path.join(b, "review", "RS1_manifest.json")))["swi_resample"]
        self.assertEqual(m["new_shape"], [40, 32, 6]); self.assertIn("flag", m)
        shutil.rmtree(b)
        b = tempfile.mkdtemp(); os.makedirs(os.path.join(b, "data")); os.makedirs(os.path.join(b, "review"))
        nib.save(nib.Nifti1Image(a, A), os.path.join(b, "data", "RS2_swi.nii"))
        with mock.patch.dict(os.environ, {"CSS_BASE": b}):
            SR.main(["RS2"])                                                   # 48 k voxels: kept, nothing written
        self.assertEqual(nib.load(os.path.join(b, "data", "RS2_swi.nii")).shape, (100, 80, 6)); self.assertFalse(os.path.exists(os.path.join(b, "review", "RS2_manifest.json")))
        shutil.rmtree(b)
        self.assertIn('python $SC/swi_resample.py $S "$SRC"', src("scripts/run_css.sh"))


class T13Acquisition(unittest.TestCase):
    def setUp(self):
        self.b = tempfile.mkdtemp()
        for d in ("data", "work", "review", "raw/AQ1/SWI"): os.makedirs(os.path.join(self.b, d))
        nib.save(nib.Nifti1Image(np.zeros((4, 4, 4), np.float32), np.diag([0.5, 0.5, 2.0, 1])), os.path.join(self.b, "data", "AQ1_swi.nii"))
        W = lambda n, d: json.dump(d, open(os.path.join(self.b, "raw", "AQ1", "SWI", n), "w"))
        W("a_other.json", dict(ImageType=["ORIGINAL", "PRIMARY", "M"], EchoTime=0.005, MagneticFieldStrength=1.5, SliceThickness=5))
        W("b_swan.json", dict(ImageType=["ORIGINAL", "PRIMARY", "M"], SeriesDescription="SWAN 3D", EchoTime=0.025))
        open(os.path.join(self.b, "raw", "AQ1", "SWI", "b_swan.nii"), "w").write("")

    def tearDown(self): shutil.rmtree(self.b)

    def test_legacy_unchanged_and_chosen(self):
        import css_qc as Q
        old = Q.read_acq(self.b, "AQ1")                                          # no manifest record: the pre-P2.2 rule
        self.assertEqual((old["TE_ms"], old["field_T"], old["slice_thickness_mm"], old["sequence"]), (5.0, 1.5, 5, "T2*-GRE"))
        self.assertEqual(set(old), {"sequence", "image_type", "manufacturer", "field_T", "TE_ms", "TR_ms", "slice_thickness_mm", "acq_dim"})
        import swi_resample as SR
        SR.record_source(self.b, "AQ1", os.path.join(self.b, "raw", "AQ1", "SWI", "b_swan.nii"))
        m = json.load(open(os.path.join(self.b, "review", "AQ1_manifest.json")))["swi_source"]
        self.assertEqual(m["sidecar"], "raw/AQ1/SWI/b_swan.json"); self.assertNotIn(self.b, json.dumps(m))
        new = Q.read_acq(self.b, "AQ1")
        self.assertEqual((new["TE_ms"], new["field_T"], new["sequence"]), (25.0, None, "SWI"))      # field missing = None, never 0
        self.assertEqual((new["slice_thickness_mm"], new["slice_thickness_source"]), (2.0, "nifti_voxel"))

    def test_score_css_uses_the_helper(self):
        s = src("scripts/score_css.py")
        self.assertIn('if _mode == "legacy":', s); self.assertIn('elif _mode == "chosen":', s)
        import css_common as CC
        self.assertEqual(CC.swi_sequence(dict(ImageType=["M"], SeriesDescription="SWIp")), "SWI")
        self.assertEqual(CC.swi_sequence(dict(ImageType=["M"], SeriesDescription="T2* GRE")), "T2*-GRE")
        self.assertEqual(CC.swi_sequence(None), "unknown")


if __name__ == "__main__":
    unittest.main()
