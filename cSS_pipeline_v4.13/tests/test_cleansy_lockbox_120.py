"""cleansy: the owner's plan at full scale - a sealed final test group (lockbox) of 120 patients next to 117 development exams.

Synthetic registry only (temporary folder; no patient data). Checks, at n = 120:
  selection   exactly 120 patients, deterministic, never a development patient, never a 'touched' patient;
  all exams   every exam of a chosen patient (follow-ups included) is in the lockbox; an exam imported for that patient AFTER the seal
              is blocked as well;
  training    assert_no_lockbox refuses training rows that contain any lockbox patient; development rows pass;
  opening     the final evaluation can be authorised exactly once; a second opening is refused;
  privacy     sealed.json holds salted hashes only - no study code or patient id."""
import os as _o, sys as _s; _s.path.insert(0, _o.path.dirname(_o.path.abspath(__file__))); import _isolation; _isolation.activate()  # must stay first
import json
import os
import sys
import tempfile
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "unified_engine"))
from uengine.percival import lockbox as LB, lockbox_seal as LS          # noqa: E402

LINK = dict(identity_basis="import:test")


def build(b):
    """100 development patients with 117 exams; 300 new patients (40 with 2 exams, 10 with 3); 5 new patients 'touched'."""
    R = dict(patients={}, studies={}, conflicts=[]); dev, i = [], 0
    def add(code, pat):
        nonlocal i
        R["patients"].setdefault(pat, {}); R["studies"][f"s{i}"] = dict(file_key=code, deid_code=code, patient_uuid=pat, **LINK); i += 1
    for k in range(100):
        for e in range(2 if k < 17 else 1):
            c = f"D{k:03d}_{e}"; add(c, f"dev{k}"); dev.append(c)
    for k in range(300):
        for e in range(3 if k < 10 else 2 if k < 50 else 1):
            add(f"N{k:03d}_{e}", f"new{k}")
    os.makedirs(os.path.join(b, "app_data", "identity"), exist_ok=True)
    with open(os.path.join(b, "app_data", "identity", "registry.json"), "w") as f: json.dump(R, f)
    touched = {f"N{k:03d}_0": {"calls"} for k in range(250, 255)}
    return R, dev, touched


class Lockbox120(unittest.TestCase):
    def setUp(self):
        self.b = tempfile.mkdtemp(); self.R, self.dev, self.T = build(self.b)
        self.plan = os.path.join(self.b, "plan.md"); open(self.plan, "w").write("final evaluation plan: 120 patients, opened once\n")
        self.date = mock.patch.object(LS, "dicom_study_date", side_effect=lambda base, c: "2024010" + c[-1])
        self.date.start(); self.addCleanup(self.date.stop)
        LB._VIEW.clear() if hasattr(LB, "_VIEW") else None

    def sel(self):
        return LS.plan_selection(self.b, self.dev, n=120, registry=self.R, duplicates=0, touched=self.T)

    def seal(self):
        return LS.seal_after_import(self.b, self.plan, "owner", "final test group", LB.CONFIRM, self.dev, n=120, registry=self.R, touched=self.T)

    def test_selection_120(self):
        s = self.sel()
        self.assertEqual(s["problems"], []); self.assertEqual(len(s["patients"]), 120); self.assertEqual(s["patients"], self.sel()["patients"])
        self.assertFalse(any(p.startswith("dev") for p in s["patients"]))
        self.assertFalse({f"new{k}" for k in range(250, 255)} & set(s["patients"]))
        self.assertEqual(s["counts"]["candidates"], 295)                                   # 300 new - 5 touched
        for p, es in s["exams_by_patient"].items():
            k = int(p[3:]); self.assertEqual(len(es), 3 if k < 10 else 2 if k < 50 else 1)
            self.assertEqual(s["analysis_exam"][p], sorted(es)[0])                          # earliest exam
        self.assertEqual(s["after"]["development_patients"], 400 - 120)

    def test_seal_training_guard_and_one_opening(self):
        rec = self.seal(); pats = self.sel()["patients"]
        txt = open(os.path.join(self.b, "percival", "lockbox", "sealed.json")).read()
        self.assertEqual(rec["n_patients"], 120)
        for x in pats[:20] + self.dev[:20]: self.assertNotIn(x, txt)
        for p in pats:
            for c in self.sel_exams(p): self.assertTrue(LB.exam_blocked(c, self.b), c)
        for c in self.dev: self.assertFalse(LB.exam_blocked(c, self.b), c)
        # an exam imported for a lockbox patient after the seal is blocked too
        R = json.load(open(os.path.join(self.b, "app_data", "identity", "registry.json")))
        R["studies"]["late"] = dict(file_key="LATE_1", deid_code="LATE_1", patient_uuid=pats[0], **LINK)
        with open(os.path.join(self.b, "app_data", "identity", "registry.json"), "w") as f: json.dump(R, f)
        self.assertTrue(LB.exam_blocked("LATE_1", self.b))
        # training refuses any lockbox row; development rows pass
        devrows = [dict(patient=f"dev{k}", y=1) for k in range(100)]
        self.assertEqual(LB.assert_no_lockbox(devrows, "train_cycle", base=self.b), 0)
        with self.assertRaises(LB.LockboxViolation): LB.assert_no_lockbox(devrows + [dict(patient=pats[119], y=0)], "train_cycle", base=self.b)
        self.assertEqual(len(LB.filter_out_lockbox(devrows + [dict(patient=p) for p in pats], base=self.b)), 100)
        # a second seal is refused; the evaluation opens once
        with self.assertRaises(LB.LockboxViolation): self.seal()
        LB.authorize_evaluation("modelhash0123456", self.plan, "owner", "final", LB.EVAL_CONFIRM, base=self.b)
        with self.assertRaises(LB.LockboxViolation):
            LB.authorize_evaluation("modelhash0123456", self.plan, "owner", "again", LB.EVAL_CONFIRM, base=self.b)

    def sel_exams(self, p):
        return sorted(st["file_key"] for st in self.R["studies"].values() if st["patient_uuid"] == p)

    def test_too_few_untouched_patients_refused(self):
        s = LS.plan_selection(self.b, self.dev, n=296, registry=self.R, duplicates=0, touched=self.T)
        self.assertTrue(any("only 295" in p for p in s["problems"]))


if __name__ == "__main__":
    unittest.main()
