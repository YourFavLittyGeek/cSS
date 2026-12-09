"""P2.2b (2026-12-08) before importing new exams - synthetic data only (temporary folders; no patient data). Isolated.

B1 review_web blocks lockbox access by PATIENT: every exam of a lockbox patient, including an exam imported after the seal
B2 app: Study Manager / dashboard (state), results (Results view, workbook, exports), the queue and every request naming a lockbox study;
   css_report's workbook
B3 swi_resample.record_source: a re-run on data/<ID>_swi.nii keeps the earlier swi_source record (P2.2c: only the project copy)
B4 app buttons: duplicate-patient report, unlinked-exam report, Seal lockbox (dry run first, then the typed phrase), training-review mode
B5 "Import only, do not process": exams wait as "imported", are never started, can be held / processed; the seal works before detection"""
import os as _o, sys as _s; _s.path.insert(0, _o.path.dirname(_o.path.abspath(__file__))); import _isolation; _isolation.activate()  # Phase 0: test isolation (must stay first)
import json
import os
import shutil
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
for p in (os.path.join(ROOT, "app"), os.path.join(ROOT, "scripts"), os.path.join(ROOT, "unified_engine"), ROOT):
    if p not in sys.path: sys.path.insert(0, p)
import css_app                                                                                     # noqa: E402
from uengine.percival import lockbox as LB, lockbox_seal as LS                                      # noqa: E402

src = lambda rel: open(os.path.join(ROOT, rel)).read()
LINK = dict(identity_basis="import:mrn")


def write_registry(b, studies):
    R = dict(patients={}, studies={}, conflicts=[])
    for i, (code, pat) in enumerate(studies):
        R["patients"].setdefault(pat, dict(created=f"2026-01-{i + 1:02d}"))
        R["studies"][f"s{i}"] = dict(file_key=code, deid_code=code, patient_uuid=pat, **LINK)
    os.makedirs(os.path.join(b, "app_data", "identity"), exist_ok=True)
    with open(os.path.join(b, "app_data", "identity", "registry.json"), "w") as f: json.dump(R, f)
    return R


def make_project(b):
    """X001 / X002 development (processed); X003 (pB) and X004 (pC) new; sealed. Then X005 is imported for pB AFTER the seal."""
    os.makedirs(os.path.join(b, "review"), exist_ok=True)
    for c in ("X001", "X002"):
        open(os.path.join(b, "review", f"{c}_candidates.csv"), "w").write("cand_id\n1\n")
    write_registry(b, [("X001", "pA"), ("X002", "pA"), ("X003", "pB"), ("X004", "pC")])
    plan = os.path.join(b, "plan.md"); open(plan, "w").write("plan")
    with mock.patch.object(LS, "dicom_study_date", return_value="20240101"):
        LS.seal_after_import(b, plan, "owner", "synthetic", LB.CONFIRM, ["X001", "X002"])
    write_registry(b, [("X001", "pA"), ("X002", "pA"), ("X003", "pB"), ("X004", "pC"), ("X005", "pB"), ("X006", "pN")])


class B1Reviewer(unittest.TestCase):
    def setUp(self):
        self.b = tempfile.mkdtemp(); make_project(self.b)

    def tearDown(self): shutil.rmtree(self.b)

    def test_by_patient_including_after_seal(self):
        self.assertTrue(LB.exam_blocked("X003", self.b))           # sealed exam
        self.assertTrue(LB.exam_blocked("X005", self.b))           # imported for a lockbox patient AFTER the seal (not in the exam hashes)
        self.assertFalse(LB.is_lockbox_study("X005", self.b))      # ... which the P2.2 hash-only check missed
        self.assertFalse(LB.exam_blocked("X001", self.b)); self.assertFalse(LB.exam_blocked("X006", self.b))
        self.assertFalse(LB.exam_blocked("X999", self.b))          # no record yet (being imported) -> not a lockbox exam
        self.assertEqual(LB.blocked_codes(["X001", "X003", "X005", "X006"], self.b), {"X003", "X005"})

    def test_fail_closed(self):
        with mock.patch.object(LB, "_registry_index", side_effect=OSError("unreadable")):
            self.assertTrue(LB.exam_blocked("X001", self.b))
        os.remove(os.path.join(self.b, "app_data", "identity", "registry.json"))
        self.assertTrue(LB.exam_blocked("X001", self.b))           # a seal without a readable registry: blocked

    def test_review_web(self):
        import review_web as RW
        with mock.patch.object(RW, "B", self.b):
            self.assertTrue(RW.lockbox_blocked("X005")); self.assertTrue(RW.lockbox_blocked("X003")); self.assertFalse(RW.lockbox_blocked("X001"))
            r = RW.lockbox_refusal("X005"); self.assertFalse(r.get("ok", False)); self.assertNotIn("X005", json.dumps(r))
        s = src("scripts/review_web.py")
        self.assertIn('if (_sid and lockbox_blocked(_sid)) or lockbox_request_names(self.path, q):', s)   # GET: every route (P2.2c)
        self.assertIn('lockbox_blocked(str(d.get("study")))', s)                                        # POST
        self.assertIn("lockbox exam(s) left out of the reviewer", s)                                    # start list

    def test_no_seal_nothing_blocked(self):
        b = tempfile.mkdtemp(); write_registry(b, [("X001", "pA")])
        self.assertFalse(LB.exam_blocked("X001", b)); self.assertEqual(LB.blocked_codes(["X001"], b), set()); shutil.rmtree(b)


class B3Source(unittest.TestCase):
    def setUp(self):
        self.b = tempfile.mkdtemp()
        for d in ("raw/S1/SWI", "data", "review"): os.makedirs(os.path.join(self.b, d))
        self.nii = os.path.join(self.b, "raw", "S1", "SWI", "s5_swi.nii"); open(self.nii, "w").write("x")
        json.dump({"EchoTime": 0.02}, open(self.nii[:-4] + ".json", "w"))
        open(os.path.join(self.b, "data", "S1_swi.nii"), "w").write("x")

    def tearDown(self): shutil.rmtree(self.b)

    def man(self): return json.load(open(os.path.join(self.b, "review", "S1_manifest.json")))["swi_source"]

    def test_rerun_keeps_sidecar(self):
        import swi_resample as SR
        SR.record_source(self.b, "S1", self.nii)
        first = self.man(); self.assertEqual(first["sidecar"], "raw/S1/SWI/s5_swi.json")
        SR.record_source(self.b, "S1", os.path.join(self.b, "data", "S1_swi.nii"))     # run_css.sh S1 data/S1_swi.nii
        self.assertEqual(self.man(), first)
        other = os.path.join(self.b, "raw", "S1", "SWI", "nosc.nii"); open(other, "w").write("x")
        SR.record_source(self.b, "S1", other)                                           # P2.2c: a DIFFERENT file without a sidecar replaces it
        self.assertEqual(self.man()["nifti"], "raw/S1/SWI/nosc.nii"); self.assertIsNone(self.man()["sidecar"])

    def test_first_record_and_new_import(self):
        import swi_resample as SR
        SR.record_source(self.b, "S1", os.path.join(self.b, "data", "S1_swi.nii"))     # no earlier record: written (sidecar None) as before
        self.assertIsNone(self.man()["sidecar"])
        SR.record_source(self.b, "S1", self.nii)                                        # a real import with its own sidecar replaces it
        self.assertEqual(self.man()["sidecar"], "raw/S1/SWI/s5_swi.json")


class AppBase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        srv = css_app.ThreadingHTTPServer(("127.0.0.1", 0), css_app.H)
        threading.Thread(target=srv.serve_forever, daemon=True).start(); cls.srv = srv
        cls.url = f"http://127.0.0.1:{srv.server_address[1]}"

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown(); cls.srv.server_close(); css_app.transfer_pool_shutdown(5)

    def setUp(self):
        self.b = tempfile.mkdtemp(); self._B = mock.patch.object(css_app, "B", self.b); self._B.start()
        self._pat = list(css_app.PAT); css_app.PAT[:] = []
        self._save = mock.patch.object(css_app, "save_pat", lambda: None); self._save.start()

    def tearDown(self):
        css_app.PAT[:] = self._pat; self._save.stop(); self._B.stop(); shutil.rmtree(self.b)

    def post(self, path, d):
        rq = urllib.request.Request(self.url + path, data=json.dumps(d).encode(), headers={"Content-Type": "application/json", "X-CSS-App": "1"})
        try:
            with urllib.request.urlopen(rq, timeout=20) as r: return r.status, json.loads(r.read())
        except urllib.error.HTTPError as e: return e.code, json.loads(e.read() or b"{}")

    def get(self, path):
        try:
            with urllib.request.urlopen(self.url + path, timeout=20) as r: return r.status, r.read()
        except urllib.error.HTTPError as e: return e.code, e.read()

    def pat(self, code, status): css_app.PAT.append(dict(code=code, status=status, cohort="", mode="semi", pathway="synthseg", series={}, steps_done={}))


class B2App(AppBase):
    def setUp(self):
        super().setUp(); make_project(self.b)
        for c, st in (("X001", "done"), ("X003", "waiting"), ("X005", "imported"), ("X006", "waiting")): self.pat(c, st)

    def test_hidden_and_refused(self):
        self.assertTrue(css_app.lockbox_hidden("X003")); self.assertTrue(css_app.lockbox_hidden("X005")); self.assertFalse(css_app.lockbox_hidden("X001"))
        self.assertTrue(css_app.lockbox_request_refused(dict(code="X005"))); self.assertTrue(css_app.lockbox_request_refused(dict(codes=["X001", "X003"])))
        self.assertFalse(css_app.lockbox_request_refused(dict(code="X001")))
        self.assertEqual(css_app.lockbox_n_hidden(), 2)
        with mock.patch.object(css_app, "RUNNING", []), mock.patch.object(css_app, "FAKE", True):
            self.assertEqual(css_app.next_to_start()["code"], "X006")                  # the lockbox exam X003 is never started
        st, body = self.post("/api/control", dict(code="X005", action="process")); self.assertEqual(st, 403); self.assertTrue(body.get("lockbox"))
        self.assertNotIn("X005", json.dumps(body))
        st, _ = self.get("/api/results?code=X003"); self.assertEqual(st, 403)
        st, _ = self.post("/api/review", dict(codes=["X001", "X005"])); self.assertEqual(st, 403)
        r = css_app.process_imported(); self.assertEqual((r["n"], r["lockbox_skipped"]), (0, 1))
        for c in ("X003", "X005"): open(os.path.join(self.b, "review", f"{c}_candidates.csv"), "w").write("cand_id\n1\n")
        css_app.pget("X003")["status"] = "done"
        with mock.patch.object(css_app, "review_open", return_value=True):
            self.assertEqual(css_app.review_selection(), ["X001"]); self.assertEqual(sum(x["total"] for x in css_app.review_counts()), 1)
        self.assertEqual([r["code"] for r in css_app.results()], ["X001", "X006"])
        with mock.patch.object(css_app.PM, "studies_on_disk", return_value=["X001", "X003", "X005"]), mock.patch.object(css_app.PM, "Study"):
            self.assertEqual([x["code"] for x in css_app.proc_get("studies", {})["studies"]], ["X001"])
        self.assertEqual(css_app.pget("X005")["status"], "imported")

    def test_results_state_report(self):
        s = src("app/css_app.py")
        for anchor in ("lockbox_hidden=lockbox_n_hidden()", 'not lockbox_hidden(p["code"])', "def lockbox_request_refused("):
            self.assertIn(anchor, s)
        import css_report as CR
        self.assertEqual(CR._lockbox_codes(self.b, {"X001", "X003", "X005"}), {"X003", "X005"})
        with mock.patch.object(LB, "blocked_codes", side_effect=RuntimeError("x")):
            self.assertEqual(CR._lockbox_codes(self.b, {"X001", "X003"}), {"X001", "X003"})        # cannot check while sealed: hide all


class B4B5Buttons(AppBase):
    def setUp(self):
        super().setUp()
        os.makedirs(os.path.join(self.b, "review"))
        open(os.path.join(self.b, "review", "X001_candidates.csv"), "w").write("cand_id\n1\n")
        write_registry(self.b, [("X001", "pA"), ("X003", "pB"), ("X004", "pC")])
        self.plan = os.path.join(self.b, "plan.md"); open(self.plan, "w").write("plan")
        self._d = mock.patch.object(LS, "dicom_study_date", return_value="20240101"); self._d.start()

    def tearDown(self): self._d.stop(); super().tearDown()

    def test_import_only_and_hold(self):
        it = lambda c: dict(code=c, chosen=dict(SWI="x"), pathway="synthseg")
        r = css_app.add_to_queue([it("X003"), it("X004")], dict(import_only=True)); self.assertTrue(r["ok"])
        self.assertEqual({p["status"] for p in css_app.PAT}, {"imported"})
        with mock.patch.object(css_app, "RUNNING", []), mock.patch.object(css_app, "FAKE", True):
            self.assertIsNone(css_app.next_to_start())                                 # imported exams are never started
        self.assertEqual(self.post("/api/control", dict(code="X003", action="process"))[1], dict(ok=True))
        self.assertEqual(css_app.pget("X003")["status"], "waiting")
        self.assertEqual(self.post("/api/control", dict(code="X003", action="hold"))[1], dict(ok=True))
        self.assertEqual(css_app.pget("X003")["status"], "imported")
        s = src("app/css_app.py"); self.assertIn("import_only=bool(d.get(\"import_only\"))", s)
        v = src("app/import_wizard_view.js"); self.assertIn("Import only, do not process", v); self.assertIn("import_only:io", v)

    def test_reports(self):
        st, r = self.post("/api/lockbox/duplicates", {}); self.assertEqual((st, r["ok"]), (200, True)); self.assertEqual(r["report"]["n_groups"], 0)
        self.pat("X001", "done"); self.pat("X007", "imported")
        st, r = self.post("/api/lockbox/unlinked", {}); self.assertEqual(r["report"]["missing"], ["X007"])
        self.assertNotIn("pA", json.dumps(r))

    def test_seal_dry_run_first_then_phrase(self):
        self.pat("X001", "done"); self.pat("X003", "imported"); self.pat("X004", "imported")
        # P2.3 item 1: every dry run / seal now carries the typed number of patients (n = 2 here); a blank n is tested in test_final_cohorts.py
        st, r = self.post("/api/lockbox/seal", dict(token="nope", n=2, plan=self.plan, by="owner", reason="r", confirm=LB.CONFIRM))
        self.assertFalse(r["ok"]); self.assertIn("dry run first", r["error"])
        _, d = self.post("/api/lockbox/dry_run", dict(n=2)); self.assertTrue(d["can_seal"]); self.assertEqual(d["phrase"], "SEAL LOCKBOX")
        self.assertEqual((d["counts"]["development_patients"], d["counts"]["selected"]), (1, 2)); self.assertIsNone(LB.sealed(self.b))
        _, r = self.post("/api/lockbox/seal", dict(token=d["token"], n=2, plan=self.plan, by="owner", reason="r", confirm="seal lockbox"))
        self.assertFalse(r["ok"]); self.assertIn("SEAL LOCKBOX", r["error"]); self.assertIsNone(LB.sealed(self.b))
        _, r = self.post("/api/lockbox/seal", dict(token=d["token"], n=2, plan=self.plan, by="owner", reason="r", confirm="SEAL LOCKBOX"))
        self.assertTrue(r["ok"], r); self.assertEqual(r["n_patients"], 2); self.assertTrue(LB.sealed(self.b))
        self.assertEqual(r["hidden"], 2); self.assertNotIn("pB", json.dumps(r))
        self.assertEqual(css_app.process_imported()["lockbox_skipped"], 2)

    def test_seal_refused_when_selection_changed_or_queued(self):
        self.pat("X001", "done"); self.pat("X003", "imported"); self.pat("X004", "waiting")
        _, d = self.post("/api/lockbox/dry_run", dict(n=2)); self.assertFalse(d["can_seal"]); self.assertTrue(any("hold them first" in p for p in d["problems"]))
        css_app.pget("X004")["status"] = "imported"
        _, d = self.post("/api/lockbox/dry_run", dict(n=2)); self.assertTrue(d["can_seal"])
        # new exams after the dry run (P2.3: with n = 2 a new patient alone might not change the pick, so pB also gets a second exam)
        write_registry(self.b, [("X001", "pA"), ("X003", "pB"), ("X004", "pC"), ("X008", "pE"), ("X009", "pB")])
        _, r = self.post("/api/lockbox/seal", dict(token=d["token"], n=2, plan=self.plan, by="owner", reason="r", confirm="SEAL LOCKBOX"))
        self.assertFalse(r["ok"]); self.assertIn("changed since the dry run", r["error"]); self.assertIsNone(LB.sealed(self.b))

    def test_training_review_mode(self):
        seen = {}
        class P:
            pid = 1
            def poll(self): return 1
            def terminate(self): pass
        def fake(cmd, **kw): seen.update(kw["env"]); return P()
        os.makedirs(os.path.join(css_app.AD, "logs"), exist_ok=True)
        with mock.patch.object(css_app.subprocess, "Popen", side_effect=fake), mock.patch.object(css_app, "free_port", return_value=1), \
             mock.patch.object(css_app.time, "sleep", lambda s: None):
            css_app.launch_child("review", dict(codes=["X001"], train_review=True), 8765)
            self.assertEqual(seen["CSS_TRAIN_REVIEW"], "1")
            css_app.launch_child("review", dict(codes=["X001"]), 8765)
            self.assertEqual(seen["CSS_TRAIN_REVIEW"], "0")
        h = src("app/css_app.html"); w = src("app/workstation_view.js")
        self.assertIn('train_review:localStorage.getItem("cssapp_train_review")==="1"', h)
        self.assertIn("Training-review mode (top 30 + 5 + 5)", w)
        for b in ('id="lbdup"', 'id="lbunl"', 'id="lbseal"', "/api/lockbox/dry_run", "/api/lockbox/seal", "/api/process_imported"):
            self.assertIn(b, h)


if __name__ == "__main__":
    unittest.main()
