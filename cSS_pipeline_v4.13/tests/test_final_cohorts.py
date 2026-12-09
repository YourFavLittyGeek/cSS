"""P2.3 part A items 1-4 (FINAL JOB part T, owner decisions 2026-12-09) - synthetic data only (temporary folders; no patient data). Isolated.

1 seal dialog: the number of patients to seal is required (blank / invalid refused by the server); the dry run shows n and the development /
  lockbox patient and exam counts; the seal must use the dry run's n.
2 lockbox eligibility guard: touched_codes() (processed, calls, missed marks, free-read records, audit results) - touched patients never
  enter the pool and the seal refuses them (counts only); the committed audit list is up to date and holds codes only; fresh_test cohort and
  OPEN FINAL TEST retired (routes refuse, buttons gone, earlier data stays readable and sealed); current new-patient policy on screen.
3 release of the internal-validation group into development: new split version, typed phrase / name / reason, recorded; afterwards no new
  internal test group; the lockbox and an earlier fresh cohort stay protected.
4 "Process next N imported exams": only after the seal, development exams only, fixed seeded order, never lockbox / processed / unknown exams."""
import os as _o, sys as _s; _s.path.insert(0, _o.path.dirname(_o.path.abspath(__file__))); import _isolation; _isolation.activate()  # Phase 0: test isolation (must stay first)
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
for p in (os.path.join(ROOT, "app"), os.path.join(ROOT, "scripts"), os.path.join(ROOT, "unified_engine"), os.path.join(ROOT, "tools"), ROOT):
    if p not in sys.path: sys.path.insert(0, p)
import css_app                                                                                     # noqa: E402
import percival_gui as PG                                                                          # noqa: E402
from uengine.percival import lockbox as LB, lockbox_seal as LS, split as SP                         # noqa: E402
from test_p22b import AppBase, write_registry                                                      # noqa: E402

src = lambda rel: open(os.path.join(ROOT, rel)).read()
NODE = shutil.which("node")
D = mock.patch.object(LS, "dicom_study_date", return_value="20240101")


def touch(b, rel, text="x"):
    p = os.path.join(b, rel); os.makedirs(os.path.dirname(p), exist_ok=True); open(p, "w").write(text); return p


# ------------------------------------------------------------------ item 1
class Item1SealN(AppBase):
    def setUp(self):
        super().setUp()
        touch(self.b, "review/X001_candidates.csv", "cand_id\n1\n")
        write_registry(self.b, [("X001", "pA"), ("X003", "pB"), ("X004", "pC"), ("X005", "pD")])
        self.plan = touch(self.b, "plan.md", "plan")
        self.pat("X001", "done"); [self.pat(c, "imported") for c in ("X003", "X004", "X005")]
        css_app.SEAL_DRY.clear()

    def test_blank_or_invalid_n_refused(self):
        for body in ({}, dict(n=""), dict(n="  "), dict(n=None), dict(n="abc"), dict(n="0"), dict(n=-3), dict(n="2.5"), dict(n=True)):
            for op in ("dry_run", "seal"):
                _, r = self.post(f"/api/lockbox/{op}", dict(body, token="t", plan=self.plan, by="owner", reason="r", confirm=LB.CONFIRM))
                self.assertFalse(r["ok"], (op, body)); self.assertTrue(r.get("need_n"), (op, body))
        self.assertIsNone(LB.sealed(self.b)); self.assertEqual(css_app.SEAL_DRY, {})

    def test_dry_run_shows_n_and_counts(self):
        with D: _, d = self.post("/api/lockbox/dry_run", dict(n="2"))
        self.assertTrue(d["ok"], d); self.assertEqual(d["n"], 2); self.assertTrue(d["can_seal"])
        self.assertEqual(d["after"], dict(n_requested=2, development_patients=2, development_exams=2, lockbox_patients=2, lockbox_exams=2,
                                          total_patients=4, total_exams=4))
        self.assertEqual((d["counts"]["development_patients"], d["counts"]["development_studies"], d["counts"]["candidates"]), (1, 1, 3))
        self.assertEqual(d["touched"]["patients_excluded"], 0)
        txt = json.dumps(d); [self.assertNotIn(x, txt) for x in ("pB", "pC", "pD", "X003", "X004", "X005")]
        with D: _, d3 = self.post("/api/lockbox/dry_run", dict(n=5))
        self.assertFalse(d3["can_seal"]); self.assertTrue(any("only 3" in p for p in d3["problems"]))

    def test_seal_needs_the_dry_run_n(self):
        with D:
            _, d = self.post("/api/lockbox/dry_run", dict(n=2))
            _, r = self.post("/api/lockbox/seal", dict(token=d["token"], n=3, plan=self.plan, by="owner", reason="r", confirm=LB.CONFIRM))
            self.assertFalse(r["ok"]); self.assertIn("changed since the dry run", r["error"]); self.assertIsNone(LB.sealed(self.b))
            _, r = self.post("/api/lockbox/seal", dict(token=d["token"], n=2, plan=self.plan, by="owner", reason="r", confirm=LB.CONFIRM))
        self.assertTrue(r["ok"], r); self.assertEqual(r["n_patients"], 2)
        S = LB.sealed(self.b); self.assertEqual(S["selection"]["n_requested"], 2); self.assertIn("eligibility", S)
        self.assertEqual(S["eligibility"]["sources"], [k for k, _ in LS.TOUCH_SOURCES])

    def test_dialog(self):
        h = src("app/css_app.html")
        self.assertIn("Number of patients to seal", h); self.assertIn('api("/api/lockbox/dry_run",{n})', h); self.assertIn("n:d.n", h)
        self.assertIn("Development after the seal", h); self.assertIn("Lockbox (sealed)", h)


# ------------------------------------------------------------------ item 2: eligibility guard
class Item2Touched(unittest.TestCase):
    def setUp(self):
        self.b = tempfile.mkdtemp(); b = self.b
        self.aud = touch(b, "aud.txt", "# comment\nZ-AUD\n\n")
        self._a = mock.patch.object(LS, "AUDIT_USED_FILE", self.aud); self._a.start()
        touch(b, "review/Z-PROC_candidates.csv"); touch(b, "review/Z-CALL_calls_Dr_A.csv"); touch(b, "review/Z-LEG_calls.csv")
        touch(b, "review/Z-EVT_events_dr_a.jsonl"); touch(b, "review/Z-FIN_final_dr_a.json"); touch(b, "review/Z-MIS_missed_by_dr_a.csv")
        touch(b, "review/Z-MIS2_missed.csv"); touch(b, "review/call_history/Z-HIST/Z-HIST_calls.csv"); touch(b, "historical/Z-OLD/review/x.csv")
        touch(b, "percival/reference_standard/records.jsonl", json.dumps(dict(study="Z-FR", phase="A")) + "\n")
        touch(b, "percival/reference_standard/drafts/r2/Z-DR.json"); touch(b, "percival/reference_standard/drafts/r2/Z-DS.submitted.json")
        touch(b, "review/css_scores.csv"); touch(b, "review/call_policy.json")                      # project files: not a study

    def tearDown(self): self._a.stop(); shutil.rmtree(self.b)

    def test_sources(self):
        T = LS.touched_codes(self.b)
        want = {"Z-PROC": {"processed"}, "Z-CALL": {"calls"}, "Z-LEG": {"calls"}, "Z-EVT": {"calls"}, "Z-FIN": {"calls"}, "Z-MIS": {"missed"},
                "Z-MIS2": {"missed"}, "Z-HIST": {"calls"}, "Z-OLD": {"calls"}, "Z-FR": {"free_read"}, "Z-DR": {"free_read"}, "Z-DS": {"free_read"},
                "Z-AUD": {"audit"}}
        self.assertEqual(T, want)
        self.assertEqual([k for k, _ in LS.TOUCH_SOURCES], ["processed", "calls", "missed", "free_read", "audit"])

    def test_audit_list_missing_fails_closed(self):
        os.remove(self.aud)
        with self.assertRaises(LS.SealRefused): LS.touched_codes(self.b)

    def test_pool_excludes_touched_patients_and_seal_refuses_them(self):
        os.remove(os.path.join(self.b, "review", "Z-PROC_candidates.csv"))           # keep the 'before detection' refusal out of this test
        studies = [("D001", "pDev"), ("Z-CALL", "pT1"), ("N001", "pT1"), ("Z-AUD", "pT2"), ("Z-FR", "pT3"), ("Z-MIS", "pT4"),
                   ("N002", "pN1"), ("N003", "pN2"), ("N004", "pN2")]
        R = write_registry(self.b, studies); touch(self.b, "review/D001_candidates.csv")
        plan = touch(self.b, "plan.md", "plan")
        S = LS.plan_selection(self.b, ["D001"], registry=R, date_of=lambda c: "20240101", duplicates=0)
        self.assertEqual(S["problems"], []); self.assertEqual(set(S["patients"]), {"pN1", "pN2"})      # pT1's untouched N001 does not save it
        self.assertEqual(S["touched"]["patients_excluded"], 4)
        self.assertEqual(S["touched"]["exams_by_reason"], dict(audit=1, calls=1, free_read=1, missed=1))
        self.assertEqual(S["after"]["development_patients"], 5); self.assertEqual(S["after"]["lockbox_exams"], 3)
        txt = json.dumps(dict(S["touched"], **S["after"])); [self.assertNotIn(x, txt) for x in ("pT", "Z-", "N00")]
        # the seal's own guard: even if a selection hands it a touched patient, it refuses (counts only) and writes nothing
        bad = dict(S, patients=["pN1", "pT3"], exams_by_patient=dict(pN1=["N002"], pT3=["Z-FR"]), analysis_exam=dict(pN1="N002", pT3="Z-FR"))
        with mock.patch.object(LS, "plan_selection", return_value=bad), self.assertRaises(LS.SealRefused) as e:
            LS.seal_after_import(self.b, plan, "owner", "r", LB.CONFIRM, ["D001"], registry=R)
        self.assertIn("1 patient(s)", str(e.exception)); self.assertIn("free_read 1", str(e.exception)); self.assertNotIn("pT3", str(e.exception))
        self.assertIsNone(LB.sealed(self.b))
        with self.assertRaises(LS.SealRefused): LS.assert_untouched(self.b, ["pT2"], registry=R)
        self.assertTrue(LS.assert_untouched(self.b, ["pN1", "pN2"], registry=R))
        rec = LS.seal_after_import(self.b, plan, "owner", "r", LB.CONFIRM, ["D001"], n=2, registry=R, date_of=lambda c: "20240101")
        self.assertEqual(rec["n_patients"], 2); self.assertEqual(rec["eligibility"]["patients_excluded"], 4)
        for p in ("pT1", "pT2", "pT3", "pT4", "pDev"): self.assertFalse(LB.is_lockbox(p, self.b))
        self.assertNotIn("Z-", json.dumps(rec))

    def test_processed_outside_development_list_still_refused(self):
        R = write_registry(self.b, [("D001", "pDev"), ("Z-PROC", "pX"), ("N002", "pN1")])
        S = LS.plan_selection(self.b, ["D001"], registry=R, date_of=lambda c: "20240101", duplicates=0)
        self.assertTrue(any("before detection" in p for p in S["problems"])); self.assertNotIn("pX", S["patients"])


class Item2AuditList(unittest.TestCase):
    def test_committed_list_is_current_and_codes_only(self):
        import make_audit_used_codes as MK
        codes, files = MK.collect()
        self.assertTrue(files, "no audit JSON found")
        lines = [x.strip() for x in open(LS.AUDIT_USED_FILE) if x.strip() and not x.startswith("#")]
        self.assertEqual(lines, codes, "audit_used_codes.txt is out of date: run python tools/make_audit_used_codes.py")
        for c in lines: self.assertTrue(re.fullmatch(MK.CODE_RX.pattern.replace("(?<![A-Za-z0-9])", "").replace("(?![A-Za-z0-9])", ""), c), c)
        self.assertEqual(LS.audit_used_codes(), frozenset(lines))


# ------------------------------------------------------------------ item 2: one final test (fresh_test retired) + policy on screen
class Item2OneFinalTest(unittest.TestCase):
    def setUp(self):
        self.st = tempfile.mkdtemp()
        S = SP.create(self.st, 0.2, "t", "fixture", patients=[], carry_test=["E1", "E2"])
        for i in range(6): S["assignment"][f"D{i}"] = "development"
        SP._save_current(self.st, S)
        self._p = mock.patch.object(PG, "P", lambda *a: os.path.join(self.st, *a)); self._p.start()
        self._e = mock.patch.object(PG, "_event", lambda *a, **k: None); self._e.start()
        self._c = mock.patch.object(PG, "patient_classes", lambda: {"E1": "css", "E2": "no_css"}); self._c.start()

    def tearDown(self): self._p.stop(); self._e.stop(); self._c.stop(); shutil.rmtree(self.st)

    def test_fresh_and_open_final_refused(self):
        r = PG.test_group_policy("development_only", "Dr A", "owner decision", SP.CONFIRM_DEV_ONLY); self.assertTrue(r["ok"], r)
        r = PG.test_group_policy("fresh_test", "Dr A", "x", SP.CONFIRM_FRESH, 30); self.assertFalse(r["ok"]); self.assertIn("retired", r["error"])
        r = PG.test_group_open("Dr A", "x", SP.CONFIRM_OPEN); self.assertFalse(r["ok"]); self.assertIn("retired", r["error"])
        self.assertNotIn("fresh", SP.current(self.st))
        log = SP.current(self.st)["policy_log"]; self.assertEqual((log[-1]["to"], log[-1]["by"], log[-1]["reason"]), ("development_only", "Dr A", "owner decision"))

    def test_state_shows_policy_and_no_retired_phrases(self):
        I = PG._fresh_info(); self.assertEqual(I["policy"], "random")
        self.assertNotIn("confirm_open", I); self.assertNotIn("confirm_fresh", I); self.assertEqual(I["confirm_release"], SP.CONFIRM_RELEASE)
        self.assertEqual(I["release"]["released"], 2)

    def test_legacy_fresh_to_development(self):
        S = SP.current(self.st); S["policy"] = "fresh_test"; S["fresh"] = dict(members=["F1"], closed=None, opened=None, target_per_class=30, started="t", by="a")
        S["assignment"]["F1"] = "test"; SP._save_current(self.st, S)
        SP.set_policy(self.st, "development_only", "Dr A", "fresh retired", SP.CONFIRM_DEV_ONLY)
        self.assertEqual(SP.partition_of(self.st, "NEW"), "development"); self.assertEqual(SP.sealed(self.st), {"F1"})

    def test_buttons_gone(self):
        js = src("app/percival_view.js")
        self.assertNotIn('id="pv-tg-fresh"', js); self.assertNotIn('id="pv-tg-open"', js); self.assertIn("New patients now go to:", js)
        self.assertNotIn("test_group_open", js)


# ------------------------------------------------------------------ item 3: release the internal-validation group
class Item3Release(unittest.TestCase):
    def setUp(self):
        self.st = tempfile.mkdtemp()
        S = SP.create(self.st, 0.2, "t", "fixture", patients=[], carry_test=["E1", "E2", "E3"])
        for i in range(10): S["assignment"][f"D{i}"] = "development"
        SP._save_current(self.st, S); self.v1 = os.path.join(self.st, "split", "v001.json")

    def tearDown(self): shutil.rmtree(self.st)

    def test_refusals(self):
        with self.assertRaises(SP.SplitError): SP.release_internal_validation(self.st, "Dr A", "why", SP.CONFIRM_RELEASE)   # policy random
        SP.set_policy(self.st, "development_only", "Dr A", "why", SP.CONFIRM_DEV_ONLY)
        with self.assertRaises(PermissionError): SP.release_internal_validation(self.st, "Dr A", "why", "release")
        with self.assertRaises(SP.SplitError): SP.release_internal_validation(self.st, "", "why", SP.CONFIRM_RELEASE)
        with self.assertRaises(SP.SplitError): SP.release_internal_validation(self.st, "Dr A", " ", SP.CONFIRM_RELEASE)
        self.assertEqual(SP.current(self.st)["version"], "v001")
        empty = tempfile.mkdtemp()
        try:
            with self.assertRaises(SP.SplitError): SP.release_internal_validation(empty, "Dr A", "why", SP.CONFIRM_RELEASE)        # no split
        finally: shutil.rmtree(empty)

    def test_release(self):
        SP.set_policy(self.st, "development_only", "Dr A", "why", SP.CONFIRM_DEV_ONLY)
        before = hashlib.sha256(open(self.v1, "rb").read()).hexdigest()
        self.assertEqual(SP.release_plan(self.st)["released"], 3)
        S = SP.release_internal_validation(self.st, "Dr A", "owner decision 2026-12-09", SP.CONFIRM_RELEASE)
        self.assertEqual(S["version"], "v002"); self.assertEqual(S["mode"], "released"); self.assertEqual(set(S["assignment"].values()), {"development"})
        self.assertEqual(len(S["assignment"]), 13); self.assertEqual(S["release"]["n_released"], 3); self.assertEqual(S["release"]["from_version"], "v001")
        self.assertEqual(S["policy"], "development_only"); self.assertIn("released 3", S["policy_log"][-1]["reason"])
        self.assertEqual(hashlib.sha256(open(self.v1, "rb").read()).hexdigest(), before)          # the old version is kept unchanged
        self.assertEqual(S["assignment_sha256"], SP.digest(SP.current(self.st)))                   # stored digest matches the stored assignment
        self.assertEqual(SP.partition_of(self.st, "E1"), "development"); self.assertEqual(SP.partition_of(self.st, "NEW"), "development")
        with self.assertRaises(SP.SplitError): SP.release_internal_validation(self.st, "Dr A", "again", SP.CONFIRM_RELEASE)
        with self.assertRaises(SP.SplitError): SP.new_version(self.st, 0.2, "Dr A", "why", SP.CONFIRM_NEW)      # no new internal test group
        with self.assertRaises(SP.SplitError): SP.balance(self.st, {"D1": "css"}, "Dr A", "why", SP.CONFIRM_BALANCE)
        a = SP.leakage_audit([dict(study="S1", cand_id=1, patient="E1", partition="development", label_source="review")]); self.assertTrue(a["passed"])

    def test_fresh_members_stay_sealed(self):
        S = SP.current(self.st); S["fresh"] = dict(members=["E3"], closed=None, opened=None, target_per_class=30, started="t", by="a"); SP._save_current(self.st, S)
        SP.set_policy(self.st, "development_only", "Dr A", "why", SP.CONFIRM_DEV_ONLY)
        S = SP.release_internal_validation(self.st, "Dr A", "why", SP.CONFIRM_RELEASE)
        self.assertEqual(S["release"]["n_released"], 2); self.assertEqual(S["assignment"]["E3"], "test"); self.assertEqual(SP.sealed(self.st), {"E3"})

    def test_lockbox_unaffected(self):
        b = tempfile.mkdtemp()
        try:
            write_registry(b, [("X001", "pA"), ("X002", "pB")]); touch(b, "review/X001_candidates.csv"); plan = touch(b, "plan.md")
            with D: LS.seal_after_import(b, plan, "owner", "r", LB.CONFIRM, ["X001"], n=1)
            SP.set_policy(self.st, "development_only", "Dr A", "why", SP.CONFIRM_DEV_ONLY)
            SP.release_internal_validation(self.st, "Dr A", "why", SP.CONFIRM_RELEASE)
            with self.assertRaises(LB.LockboxViolation): LB.assert_no_lockbox([dict(patient="pB")], "cycle", base=b)
            self.assertTrue(LB.exam_blocked("X002", b))
        finally: shutil.rmtree(b)

    def test_route_and_wiring(self):
        self.assertIn('"test_group_release"', src("app/css_app.py")); self.assertIn("/api/percival/test_group_release", src("app/percival_view.js"))
        s = src("unified_engine/uengine/percival/split.py"); self.assertIn("What it changes", s); self.assertIn("What stays protected", s)


@unittest.skipIf(NODE is None, "node is not installed")
class Item23Screen(unittest.TestCase):
    def test_policy_line(self):
        js = src("app/percival_view.js"); a = js.index("function pvSplitPolicy(T)"); b = js.index("\nasync function pvPlan", a)
        def html(T):
            r = subprocess.run([NODE, "-e", "const esc=x=>String(x);" + js[a:b] + f";process.stdout.write(pvSplitPolicy({json.dumps(T)}))"],
                               capture_output=True, text=True, timeout=30)
            if r.returncode: raise RuntimeError(r.stderr)
            return r.stdout
        h = html(dict(policy="development_only", release=dict(released=4), early_test=dict(css=2, no_css=2)))
        self.assertIn("New patients now go to:", h); self.assertIn(">development<", h); self.assertIn("pv-tg-rel", h)
        for x in ("pv-tg-fresh", "pv-tg-open", "Open the final test…"): self.assertNotIn(x, h)


# ------------------------------------------------------------------ item 4: process next N
class Item4ProcessNext(AppBase):
    def setUp(self):
        super().setUp()
        dev = [(f"X{i:03d}", f"pd{i}") for i in range(1, 4)]
        write_registry(self.b, dev + [("L001", "pL")])
        for c, _ in dev: touch(self.b, f"review/{c}_candidates.csv", "cand_id\n1\n")
        plan = touch(self.b, "plan.md")
        with D: LS.seal_after_import(self.b, plan, "owner", "r", LB.CONFIRM, [c for c, _ in dev], n=1)      # pL sealed
        self.new = [(f"N{i:03d}", f"pn{i}") for i in range(70)]
        write_registry(self.b, dev + [("L001", "pL"), ("L002", "pL")] + self.new + [("X004", "pd1")])       # L002: lockbox patient imported later
        for c, _ in dev: self.pat(c, "done")
        for c in ["L001", "L002", "X004"] + [c for c, _ in self.new] + ["U001"]: self.pat(c, "imported")    # U001: no identity record
        touch(self.b, "review/X004_candidates.csv")                                                        # imported, but already processed

    def order(self, codes): return sorted(codes, key=lambda c: hashlib.sha256(f"{css_app.PROCESS_NEXT_SEED}|{c}".encode()).hexdigest())

    def test_default_60_seeded_dev_only(self):
        st, r = self.post("/api/process_next", {}); self.assertEqual(st, 200); self.assertTrue(r["ok"], r)
        self.assertEqual(r["n"], 60); self.assertEqual(r["remaining"], 10); self.assertEqual(r["skipped"], dict(lockbox=2, processed=1, no_identity=1))
        waiting = [p["code"] for p in css_app.PAT if p["status"] == "waiting"]
        self.assertEqual(sorted(waiting), sorted(self.order([c for c, _ in self.new])[:60]))
        for c in ("L001", "L002", "X004", "U001"): self.assertEqual(css_app.pget(c)["status"], "imported")
        _, r2 = self.post("/api/process_next", dict(n=5)); self.assertEqual(r2["n"], 5)
        self.assertEqual(sorted(p["code"] for p in css_app.PAT if p["status"] == "waiting"), sorted(self.order([c for c, _ in self.new])[:65]))
        self.assertNotIn("pn", json.dumps(r) + json.dumps(r2))

    def test_plan_is_stable(self):
        a = css_app.process_next_plan(10)["codes"]; css_app.PAT.reverse(); self.assertEqual(css_app.process_next_plan(10)["codes"], a)

    def test_refusals(self):
        for n in ("abc", 0, 501, "-1"):
            r = css_app.process_next(n); self.assertFalse(r["ok"], n)
        os.rename(os.path.join(self.b, "percival", "lockbox", "sealed.json"), os.path.join(self.b, "sealed.aside"))
        r = css_app.process_next(5); self.assertFalse(r["ok"]); self.assertIn("seal the lockbox first", r["error"])
        self.assertFalse(any(p["status"] == "waiting" for p in css_app.PAT))

    def test_fail_closed(self):
        with mock.patch.object(LB, "_view", side_effect=OSError("unreadable")):
            r = css_app.process_next(5)
        self.assertTrue(r["ok"]); self.assertEqual(r["n"], 0); self.assertFalse(any(p["status"] == "waiting" for p in css_app.PAT))
        with mock.patch.object(LB, "_registry_index", side_effect=OSError("unreadable")):
            r = css_app.process_next(5)
        self.assertFalse(r["ok"]); self.assertFalse(any(p["status"] == "waiting" for p in css_app.PAT))

    def test_button(self):
        h = src("app/css_app.html"); self.assertIn('id="lbnext"', h); self.assertIn("/api/process_next", h); self.assertIn('value="60"', h)
        self.assertIn('"/api/process_next"', src("app/css_app.py"))


if __name__ == "__main__":
    unittest.main()
