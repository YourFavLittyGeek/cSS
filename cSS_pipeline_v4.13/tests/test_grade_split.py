"""step B (HANDOVER_UNIVERSAL_BRAIN_WORK): one-time split of the radiologist's graded cases (uengine.percival.grade_split), the lockbox
guards for grade-lockbox patients, and the import guard. Synthetic sheets and projects only. Isolated."""
import os as _o, sys as _s; _s.path.insert(0, _o.path.dirname(_o.path.abspath(__file__))); import _isolation; _isolation.activate()  # Phase 0: test isolation (must stay first)
import csv
import glob
import json
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "unified_engine")); sys.path.insert(0, os.path.join(ROOT, "app"))
from uengine.percival import grade_split as GS, lockbox as LB   # noqa: E402

N = 200


def mrn(i): return f"00{700000 + i}"                       # leading zeros: Excel would drop them


def write_sheet(path, n=N, order=1, extra=()):
    rows = [(f"Name {i}", mrn(i), i % 3, (i // 3) % 3) for i in range(n)][::order]
    with open(path, "w", newline="") as f:
        w = csv.writer(f); w.writerow(["Patient name", "ID", "R css", "L css", "cSS score (0-4)"])
        for nm, m, R, L in rows: w.writerow([nm, m, R, L, R + L])
        for r in extra: w.writerow(r)
    return path


def project(tmp, in_project=()):
    """registry: one study per project patient (Study-NNN -> patient uuid); vault: MRN -> patient uuid"""
    B = os.path.join(tmp, "proj"); os.makedirs(os.path.join(B, "app_data", "identity"))
    studies, vault = {}, {}
    for j, i in enumerate(in_project):
        pu = f"pat-{i}"; studies[f"su-{i}"] = dict(file_key=f"Study-{j:03d}", patient_uuid=pu); vault[pu] = mrn(i)
    with open(os.path.join(B, "app_data", "identity", "registry.json"), "w") as f: json.dump(dict(studies=studies), f)
    resolve = lambda m: sorted(u for u, v in vault.items() if GS.canon_mrn(v) == GS.canon_mrn(m))
    return B, resolve, studies


def plan_file(tmp):
    p = os.path.join(tmp, "plan.md")
    with open(p, "w") as f: f.write("plan")
    return p


class T(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="gsplit_")
        self.sheet = write_sheet(os.path.join(self.tmp, "sheet.csv"))
        self.B, self.res, self.studies = project(self.tmp, in_project=range(0, 20))
        self.plan = plan_file(self.tmp)

    def seal(self, **kw):
        a = dict(sheet=self.sheet, fraction=0.25, by="Owner", reason="test split", confirm=GS.CONFIRM, plan_path=self.plan, resolve=self.res, base=self.B)
        a.update(kw); return GS.seal_split(**a)

    def test_reading_drops_names_and_canonicalises(self):
        E, rc = GS.read_sheet(write_sheet(os.path.join(self.tmp, "s2.csv"), 5, extra=[("X", "", 1, 1), ("Y", "123", "", 1), ("Z", "124", 3, 0)]))
        self.assertEqual(rc, dict(tab="csv", header_line=1, lines=8, graded_lines=5, ungraded_lines=1, lines_without_id=1, lines_out_of_range=1))
        self.assertTrue(all(set(e) == {"mrn", "L", "R", "total"} for e in E))
        self.assertEqual(GS.canon_mrn("00123"), "123"); self.assertEqual(GS.canon_mrn("123.0"), "123"); self.assertEqual(GS.canon_mrn(" a 1 "), "A1")

    def test_reading_workbook_layout(self):
        """the owner's workbook: title lines above the header, 'mrn' + 'R/L superficial siderosis', a notes tab, and a smaller tab with
        'MRN' / 'R css' / 'l css' -> the tab with the most graded lines is read; names never come out"""
        import openpyxl
        p = os.path.join(self.tmp, "book.xlsx"); wb = openpyxl.Workbook(); ws = wb.active; ws.title = "main"
        ws.append(["cohort title"]); ws.append([None, "", "column notes 1", "column notes 2"])
        ws.append(["mrn", "site", "name", "lobar cmb", "R superficial siderosis", "L superficial siderosis", "boston"])
        for i in range(30): ws.append([int(mrn(i)), "S", f"Name {i}", 1, i % 3, (i // 3) % 3, 2])
        ws.append([None, "S", "no id", 1, 1, 1, 2])
        nt = wb.create_sheet("playground"); nt.append([None]); nt.append(["free text note"])
        sm = wb.create_sheet("cSS"); sm.append([None]); sm.append(["Code", "MRN", "Name", "R css", "l css"])
        for i in range(5): sm.append([f"C{i}", int(mrn(i)), f"Name {i}", i % 3, (i // 3) % 3])
        wb.save(p)
        E, rc = GS.read_sheet(p)
        self.assertEqual((rc["tab"], rc["header_line"], rc["graded_lines"], rc["lines_without_id"]), ("main", 3, 30, 1))
        self.assertEqual(sorted(GS.canon_mrn(e["mrn"]) for e in E), sorted(GS.canon_mrn(mrn(i)) for i in range(30)))
        self.assertEqual([(e["R"], e["L"]) for e in E][:4], [(0, 0), (1, 0), (2, 0), (0, 1)])
        self.assertTrue(all(set(e) == {"mrn", "L", "R", "total"} for e in E))
        bad = os.path.join(self.tmp, "bad.csv")
        with open(bad, "w") as f: f.write("a,b\n1,2\n")
        with self.assertRaises(ValueError): GS.read_sheet(bad)

    def test_split_deterministic_stratified_project_dev(self):
        E, _ = GS.read_sheet(self.sheet); E2, _ = GS.read_sheet(write_sheet(os.path.join(self.tmp, "rev.csv"), order=-1))
        P1 = GS.plan_split(E, "salt", 0.25, self.res); P2 = GS.plan_split(E2, "salt", 0.25, self.res)
        self.assertEqual(sorted(P1["lockbox"]), sorted(P2["lockbox"]))                               # order of the sheet does not matter
        self.assertEqual(P1["counts"]["project_patients_development"], 20)
        self.assertTrue(all(k.startswith("pat-") for k, v in P1["development"].items() if v["registry"]))
        self.assertFalse(any(k.startswith("pat-") for k in P1["lockbox"]))                           # a project patient is never lockbox
        for s, c in P1["counts"]["per_stratum"].items():
            self.assertEqual(c["lockbox"], int(0.25 * c["new_patients"] + 0.5))
        self.assertEqual(P1["counts"]["lockbox_patients"] + P1["counts"]["development_patients"], N)
        P3 = GS.plan_split(E, "another-salt", 0.25, self.res)
        self.assertNotEqual(sorted(P1["lockbox"]), sorted(P3["lockbox"]))                            # the salt decides, not a person
        with self.assertRaises(LB.LockboxViolation): GS.plan_split(E, "salt", 0.25, lambda m: None)  # vault locked -> refused

    def test_nothing_changes_without_confirmation(self):
        GS.dry_run(self.sheet, 0.25, self.res, base=self.B)
        for bad in (dict(confirm="seal grade split"), dict(by="claude"), dict(reason=""), dict(plan_path=os.path.join(self.tmp, "none.md"))):
            with self.assertRaises(LB.LockboxViolation): self.seal(**bad)
        self.assertEqual(glob.glob(os.path.join(self.B, "percival", "**", "*.json"), recursive=True), [])
        self.assertFalse(GS.state(self.B)["sealed"])
        with self.assertRaises(LB.LockboxViolation): GS.dev_grades(self.B)                         # no grade read before the split

    def test_seal_once_no_mrn_on_disk(self):
        rec = self.seal()
        self.assertEqual(rec["counts"]["lockbox_patients"], len(rec["lockbox_keys"]))
        with self.assertRaises(LB.LockboxViolation): self.seal()
        blob = "".join(open(p).read() for p in glob.glob(os.path.join(self.B, "percival", "**", "*.json*"), recursive=True))
        for i in range(N):
            self.assertNotIn(str(700000 + i), blob); self.assertNotIn(f"Name {i}", blob)
        self.assertTrue(any(e["kind"] == "grade_split_sealed" for e in LB.events(self.B)))

    def test_lockbox_grade_read_refused(self):
        rec = self.seal(); D = GS.dev_grades(self.B)
        self.assertFalse(set(D) & set(rec["lockbox_keys"]))
        self.assertEqual(len(D), rec["counts"]["development_patients"])
        with self.assertRaises(LB.LockboxViolation): GS.lockbox_grades("a" * 20, "head-v1", base=self.B)
        for bad in (dict(confirm="OPEN"), dict(by="auto"), dict(model_hash="short"), dict(plan_path=self.sheet), dict(grade_head_version=" ")):
            a = dict(model_hash="a" * 20, grade_head_version="head-v1", plan_path=self.plan, by="Owner", reason="final", confirm=GS.EVAL_CONFIRM, base=self.B)
            a.update(bad)
            with self.assertRaises(LB.LockboxViolation): GS.authorize_grade_evaluation(**a)
        r = GS.authorize_grade_evaluation("a" * 20, "head-v1", self.plan, "Owner", "final", GS.EVAL_CONFIRM, base=self.B)
        self.assertEqual((r["model_hash"], r["grade_head_version"]), ("a" * 20, "head-v1"))           # both named and recorded
        with self.assertRaises(LB.LockboxViolation): GS.lockbox_grades("b" * 20, "head-v1", base=self.B)   # another model hash
        with self.assertRaises(LB.LockboxViolation): GS.lockbox_grades("a" * 20, "head-v2", base=self.B)   # another grade head
        self.assertEqual(sorted(GS.lockbox_grades("a" * 20, "head-v1", base=self.B)), rec["lockbox_keys"])
        with self.assertRaises(LB.LockboxViolation):                                                 # spent
            GS.authorize_grade_evaluation("c" * 20, "head-v1", self.plan, "Owner", "again", GS.EVAL_CONFIRM, base=self.B)

    def test_import_guard_blocks_lockbox_patient(self):
        rec = self.seal(); E, _ = GS.read_sheet(self.sheet); salt = LB._salt(self.B)
        lock_m = next(e["mrn"] for e in E if GS.mrn_key(salt, e["mrn"]) in set(rec["lockbox_keys"]))
        dev_m = next(e["mrn"] for e in E[20:] if GS.mrn_key(salt, e["mrn"]) not in set(rec["lockbox_keys"]))
        R = json.load(open(os.path.join(self.B, "app_data", "identity", "registry.json")))
        R["studies"]["su-new"] = dict(file_key="Study-900", patient_uuid="pat-new"); R["studies"]["su-dev"] = dict(file_key="Study-901", patient_uuid="pat-dev")
        json.dump(R, open(os.path.join(self.B, "app_data", "identity", "registry.json"), "w"))
        self.assertFalse(LB.exam_blocked("Study-900", self.B))
        import import_wizard as IW
        class FakeID: B = self.B
        self.assertEqual(IW._grade_guard(FakeID, lock_m.lstrip("0"), "pat-new"), "lockbox")          # Excel dropped the zeros: still found
        self.assertEqual(IW._grade_guard(FakeID, dev_m, "pat-dev"), "development")
        self.assertEqual(IW._grade_guard(FakeID, "", "pat-x"), "no MRN")
        self.assertTrue(LB.exam_blocked("Study-900", self.B)); self.assertTrue(LB.is_lockbox("pat-new", self.B))
        self.assertFalse(LB.exam_blocked("Study-901", self.B)); self.assertFalse(LB.exam_blocked("Study-000", self.B))
        with self.assertRaises(LB.LockboxViolation): LB.assert_no_lockbox([dict(patient="pat-new")], "test", base=self.B)
        self.assertEqual(LB.filter_out_lockbox([dict(patient="pat-new"), dict(patient="pat-dev")], base=self.B), [dict(patient="pat-dev")])
        self.assertIn("Study-900", LB.blocked_names(self.B)); self.assertTrue(LB.request_names_lockbox("/api/x?code=Study-900", base=self.B))
        D = GS.dev_grades(self.B); self.assertIn("pat-dev", D)                                       # the development link is used
        self.assertIsNone(GS.check_mrn("999999999", self.B))

    def test_sealed_lockbox_patients_go_to_grade_lockbox(self):
        """owner rule 2026-12-09: a patient of the existing sealed lockbox goes to the grade lockbox, never to development"""
        sealed_in = ["pat-3", "pat-7"]                                                              # project patients sealed in the main lockbox
        LB.seal(sealed_in, self.plan, "Owner", "main lockbox", LB.CONFIRM, base=self.B)
        dr = GS.dry_run(self.sheet, 0.25, self.res, base=self.B)
        self.assertEqual(dr["counts"]["sealed_lockbox_patients"], 2); self.assertEqual(dr["counts"]["project_patients_development"], 18)
        rec = self.seal(); salt = LB._salt(self.B)
        for i in (3, 7): self.assertIn(GS.mrn_key(salt, mrn(i)), set(rec["lockbox_keys"]))
        D = GS.dev_grades(self.B)
        self.assertFalse(set(D) & set(sealed_in)); self.assertFalse(set(D) & set(rec["lockbox_keys"]))
        dev_raw = json.load(open(GS.dev_path(self.B)))["patients"]
        self.assertFalse(set(dev_raw) & set(sealed_in))                                             # not even stored as development
        self.assertEqual(GS.check_mrn(mrn(3), self.B), "lockbox")
        self.assertEqual(rec["counts"]["lockbox_patients"], 2 + sum(c["lockbox"] for c in rec["counts"]["per_stratum"].values()))

    def test_no_split_changes_nothing(self):
        import import_wizard as IW
        class FakeID: B = self.B
        self.assertIsNone(IW._grade_guard(FakeID, mrn(1), "pat-1"))
        self.assertFalse(LB.exam_blocked("Study-000", self.B)); self.assertEqual(LB.assert_no_lockbox([dict(patient="pat-0")], "t", base=self.B), 0)
        self.assertEqual(LB.blocked_names(self.B), frozenset()); self.assertFalse(LB.request_names_lockbox("/api/x?code=Study-000", base=self.B))
        self.assertFalse(os.path.exists(os.path.join(self.B, "percival")))


if __name__ == "__main__":
    unittest.main()
