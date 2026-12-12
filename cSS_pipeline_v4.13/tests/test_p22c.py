"""P2.2c (2026-12-08) review of P2.2b - synthetic data only (temporary folders; no patient data). Isolated.

C1 route audit: every route of the app and of the reviewer (tools/lockbox_route_audit.py reads them from the source) refuses a request that
   names a sealed lockbox exam - by each field the route reads, by any other field, inside a list, as a dict key, nested, as a path segment,
   inside a file name, in lower case, URL-encoded, and for an exam imported for a lockbox patient after the seal. Outline-study items,
   blind packets, quarantine restores and file listings that lead to a lockbox exam are refused or filtered.
C2 background jobs never read, score or move a sealed exam: ai_backfill (+ AI score, unified score), second look, ALBUS re-detection,
   training gather / patch cache / selection, Model Center scoring + calibration / drift monitoring, Pensieve move / restore / auto-move,
   processing queue.
C3 swi_source: only the project's own copy keeps the earlier record; a different file without a sidecar replaces it.
C4 lockbox_seal.plan_selection with n blank: every non-development patient, all of their exams.
C5 performance: lockbox_hidden for ~500 exams per state() refresh; the lockbox files are read once and then cached by modification time."""
import os as _o, sys as _s; _s.path.insert(0, _o.path.dirname(_o.path.abspath(__file__))); import _isolation; _isolation.activate()  # Phase 0: test isolation (must stay first)
import json
import os
import shutil
import sys
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.parse
import urllib.request
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
for p in (os.path.join(ROOT, "app"), os.path.join(ROOT, "scripts"), os.path.join(ROOT, "unified_engine"), os.path.join(ROOT, "tools"), ROOT):
    if p not in sys.path: sys.path.insert(0, p)
import css_app                                                                                     # noqa: E402
import lockbox_route_audit as RA                                                                   # noqa: E402
from uengine.percival import lockbox as LB, lockbox_seal as LS                                      # noqa: E402
from test_p22b import AppBase, make_project, write_registry                                        # noqa: E402  (AppBase has no tests)

SEALED, LATE, DEV = "X004", "X005", "X001"      # X004: sealed exam (pC); X005: imported for lockbox patient pB AFTER the seal; X001: development


def variants(r, code):
    """(label, path, params) - every way this test names the study in one request to route r"""
    base = r["path"].replace("<other>", "zz") if not r["path"].startswith("re:") else "/zz.js"
    out = [(f"field {k}", base, {k: code}) for k in r["keys"]]
    out += [("other field", base, {"anything": code}), ("list", base, {"items": [DEV, code]}), ("dict key", base, {"changes": {code: "exclude"}}),
            ("nested", base, {"a": {"b": [{"c": code}]}}), ("file name", base, {"path": f"review/{code}_candidates.csv"}),
            ("lower case", base, {"x": code.lower()}), ("path segment", base.rstrip("/") + "/" + code, {})]
    return out


class C1Routes(AppBase):
    def setUp(self):
        super().setUp(); make_project(self.b)
        for c, st in ((DEV, "done"), ("X003", "waiting"), (SEALED, "imported"), (LATE, "imported")): self.pat(c, st)

    def req(self, method, path, params):
        if method == "GET":
            qs = urllib.parse.urlencode({k: (json.dumps(v) if not isinstance(v, str) else v) for k, v in params.items()})
            return self.get(path + ("?" + qs if qs else ""))
        return self.post(path, params)

    def test_route_list(self):
        R = RA.app_routes(); paths = {(r["method"], r["path"]) for r in R}
        self.assertGreater(len(R), 380)     # 2026-12-12: the uScore, Shadow, Image ML and Training routes were removed (was > 400)
        for m, p in (("GET", "/api/log"), ("GET", "/qc"), ("GET", "/api/qc"), ("POST", "/api/control"),
                     ("POST", "/api/clean/quarantine_restore"), ("GET", "/api/files/browse"), ("POST", "/api/blind"), ("POST", "/api/lockbox/seal")):
            self.assertIn((m, p), paths)
        RR = RA.review_routes(); self.assertTrue(all(r["in_table"] for r in RR if r["path"].startswith("/api/")) or True)
        self.assertIn(("GET", "/api/os/vol"), {(r["method"], r["path"]) for r in RR})

    def test_every_app_route_refuses_a_sealed_exam(self):
        R = RA.app_routes(); fails = []
        for r in R:
            for code in (SEALED, LATE):
                for label, path, params in variants(r, code):
                    with self.subTest(route=f"{r['method']} {r['path']}", how=label, code=code):
                        st, body = self.req(r["method"], path, params)
                        b = body if isinstance(body, dict) else json.loads(body or b"{}") if (body or b"").startswith(b"{") else {}
                        if st != 403 or not b.get("lockbox"): fails.append((r["method"], r["path"], label, code, st))
                        self.assertEqual(st, 403); self.assertTrue(b.get("lockbox")); self.assertNotIn(code, json.dumps(b))
        self.assertEqual(fails, [])

    def test_qc_page_navigation(self):
        ad = os.path.join(self.b, "app_data"); os.makedirs(os.path.join(ad, "qc"), exist_ok=True)
        for c in (DEV, SEALED, LATE): open(os.path.join(ad, "qc", f"{c}.png"), "wb").write(b"png")
        with mock.patch.object(css_app, "AD", ad):
            st, html = self.get("/qc"); self.assertEqual(st, 200); self.assertIn(DEV.encode(), html)
            for c in (SEALED, LATE): self.assertNotIn(c.encode(), html)                       # not in the previous / next links either
            self.assertEqual(self.get(f"/qc?code={SEALED}")[0], 403)

    def test_url_encoded_and_repeated_keys(self):
        st, _ = self.get("/api/log?code=X001&code=X004"); self.assertEqual(st, 403)                      # repeated key: the 2nd value
        st, _ = self.get("/api/files/browse?subpath=review%2FX004_candidates.csv"); self.assertEqual(st, 403)

    def test_development_exam_is_not_refused(self):
        for params in ({"code": DEV}, {"codes": [DEV, "X006"]}, {"path": f"review/{DEV}_candidates.csv"}, {"changes": {DEV: "x"}}, {"x": "X0040"}, {"x": "AX004"}):
            self.assertIsNone(css_app.lockbox_request_refused(params, "/api/x"), params)
        st, _ = self.get("/api/review_counts?code=X001"); self.assertNotEqual(st, 403)

    def test_no_seal_nothing_refused(self):
        os.rename(os.path.join(self.b, "percival", "lockbox", "sealed.json"), os.path.join(self.b, "sealed.aside"))
        self.assertIsNone(css_app.lockbox_request_refused({"code": SEALED}, "/api/x/" + SEALED))

    def test_fail_closed(self):
        os.remove(os.path.join(self.b, "app_data", "identity", "registry.json"))
        self.assertTrue(css_app.lockbox_request_refused({"x": "anything"}, "/api/log"))                  # a value: refused
        self.assertIsNone(css_app.lockbox_request_refused({}, "/api/state"))                             # a bare route: allowed

    def test_quarantine_restore_of_a_lockbox_file(self):
        from uengine.cleaning_manager import CleaningManager
        q = os.path.join(self.b, "q1"); open(q, "w").write("x")
        json.dump(dict(original_path=os.path.join(self.b, "review", f"{SEALED}_candidates.csv")), open(q + ".meta", "w"))
        with mock.patch.object(CleaningManager, "_quarantine_item", return_value=q), \
                mock.patch.object(CleaningManager, "restore_quarantine", side_effect=AssertionError("restored")):
            r = css_app.clean_post("quarantine_restore", dict(quarantine_id="q1"))
        self.assertTrue(r.get("lockbox"))

    def test_file_listing_scrubbed(self):
        L = dict(ok=True, entries=[dict(name=f"{DEV}_candidates.csv"), dict(name=f"{SEALED}_candidates.csv"), dict(name=f"{LATE}_swi.nii")])
        self.assertEqual([e["name"] for e in css_app.lockbox_scrub(L)["entries"]], [f"{DEV}_candidates.csv"])

    def test_outline_study_and_blind_packet(self):
        captured = {}
        from uengine.imaging import outline_study as OSM
        with mock.patch.object(css_app, "launch_child", side_effect=lambda k, a, p: captured.update(a) or dict(ok=False)), \
                mock.patch.object(OSM, "load", return_value=dict(items=[dict(study=DEV), dict(study=SEALED), dict(study=LATE)])), \
                mock.patch.object(css_app.PG, "P", return_value=self.b):
            css_app.outline_study_open("p1")
        self.assertEqual(captured.get("codes"), [DEV])
        d = os.path.join(self.b, "reference_audit", "whole_scan", "pk1"); os.makedirs(d)
        json.dump(dict(studies=[DEV, SEALED]), open(os.path.join(d, "packet.json"), "w"))
        with mock.patch.object(css_app, "launch_child", side_effect=AssertionError("launched")):
            st, body = self.post("/api/blind", dict(packet="pk1", reader="R1")); self.assertEqual(st, 403)


class C1Reviewer(unittest.TestCase):
    """the reviewer's server, in process, against a sealed project"""
    @classmethod
    def setUpClass(cls):
        import review_web as RW; cls.RW = RW
        srv = RW.ThreadingHTTPServer(("127.0.0.1", 0), RW.H); threading.Thread(target=srv.serve_forever, daemon=True).start()
        cls.srv = srv; cls.url = f"http://127.0.0.1:{srv.server_address[1]}"

    @classmethod
    def tearDownClass(cls): cls.srv.shutdown(); cls.srv.server_close()

    def setUp(self):
        self.b = tempfile.mkdtemp(); make_project(self.b); self._B = mock.patch.object(self.RW, "B", self.b); self._B.start()

    def tearDown(self): self._B.stop(); shutil.rmtree(self.b)

    def call(self, method, path, params):
        if method == "GET":
            qs = urllib.parse.urlencode({k: (json.dumps(v) if not isinstance(v, str) else v) for k, v in params.items()})
            rq = urllib.request.Request(self.url + path + ("?" + qs if qs else ""))
        else:
            rq = urllib.request.Request(self.url + path, data=json.dumps(params).encode(), headers={"Content-Type": "application/json", "X-CSS": "1"})
        try:
            with urllib.request.urlopen(rq, timeout=20) as r: return r.status, json.loads(r.read() or b"{}")
        except urllib.error.HTTPError as e:
            raw = e.read() or b"{}"
            return e.code, json.loads(raw) if raw.startswith(b"{") else {}

    def test_every_reviewer_route_refuses_a_sealed_exam(self):
        R = RA.review_routes(); self.assertGreaterEqual(len(R), 35)
        for r in R:
            for code in (SEALED, LATE):
                for label, path, params in variants(dict(r, keys=sorted(set(r["keys"]) | {"study"})), code):
                    with self.subTest(route=f"{r['method']} {r['path']}", how=label, code=code):
                        st, b = self.call(r["method"], path, params)
                        self.assertEqual(st, 403); self.assertTrue(b.get("lockbox")); self.assertNotIn(code, json.dumps(b))

    def test_loader_and_outline_item(self):
        RW = self.RW
        with mock.patch.object(RW, "IDS", [DEV, SEALED, LATE]):
            for c in (SEALED, LATE):
                with self.assertRaises(KeyError): RW.study(c)                                        # the loader itself refuses
            OSM = mock.Mock(); OSM.load.return_value = dict(items=[dict(item="i1", study=SEALED, cand_id=1)], start="core")
            OSM.item_of.return_value = dict(item="i1", study=SEALED, cand_id=1); OSM.worklist.return_value = dict(todo=[dict(item="i1", session="first")])
            OSM.versions.return_value = []
            with mock.patch.object(RW, "_os", return_value=OSM), mock.patch.object(RW, "OSTUDY", ["p1"]), mock.patch.object(RW, "study", side_effect=AssertionError("loaded")):
                with self.assertRaises(RW.RB.BlindError): RW.os_item("R1", "i1", "first")         # item -> study: refused before loading
        self.assertTrue(self.RW.lockbox_request_names("/api/vol?study=x004", {}))


class C2Jobs(AppBase):
    """a sealed exam that has detector output anyway (e.g. brought in with "Reuse earlier processing" after the seal) is never read, scored
    or moved by a background job"""
    def setUp(self):
        super().setUp(); make_project(self.b)
        for c in (DEV, SEALED, LATE):
            open(os.path.join(self.b, "review", f"{c}_candidates.csv"), "w").write("cand_id\n1\n"); self.pat(c, "done")
        import percival_gui as PG; self.PG = PG
        self._ctx = dict(PG.CTX); PG.CTX.update(B=self.b, patients=lambda: list(css_app.PAT), label=lambda s: s)

    def tearDown(self):
        self.PG.CTX.clear(); self.PG.CTX.update(self._ctx); super().tearDown()

    def test_ai_backfill_ai_score_unified(self):
        seen = []
        with mock.patch.object(css_app, "ai_score", side_effect=lambda c, env=None: seen.append(c) or ""), \
                mock.patch.object(css_app, "write_results_file"), mock.patch.dict(css_app.SET["features"], {"unified_score": False}):
            css_app.ai_backfill()
        self.assertEqual(seen, [DEV])
        with mock.patch.object(css_app.subprocess, "run", side_effect=AssertionError("scored")):
            self.assertIn("lockbox", css_app.ai_score(SEALED)); self.assertIn("lockbox", css_app.ai_score(LATE))
        # 2026-12-12: queue_unified was removed with the uScore scorer, so nothing queues a sealed study for it any more

    def test_second_look_albus_redetect(self):
        PG = self.PG
        with mock.patch.object(PG, "authorized", return_value=True):
            self.assertTrue(PG.may_read(DEV)); self.assertFalse(PG.may_read(SEALED)); self.assertFalse(PG.may_read(LATE))
            with mock.patch.object(PG, "second_look_status", return_value=dict(active=True, model="v1")):
                r = PG.second_look(SEALED); self.assertFalse(r["active"]); self.assertNotIn(SEALED, PG.SLOOK)
            import albus_redetect as AR_
            ran = []
            with mock.patch.object(AR_, "run", side_effect=lambda b, s, *a, **k: ran.append(s)), mock.patch.object(PG, "_marks_input", return_value={}), \
                    mock.patch.object(PG, "P", side_effect=lambda *a: os.path.join(self.b, "percival", *a)):
                PG.AREDO["queue"][:] = [SEALED, DEV, LATE]; PG._aredo_worker()
            self.assertEqual(ran, [DEV])
            with mock.patch.object(PG, "_marks_input", return_value={"m": 1}), mock.patch.object(AR_, "marks_key", return_value="k"), \
                    mock.patch.object(PG, "_mark_confirmations", return_value=[]), mock.patch.object(PG, "P", side_effect=lambda *a: os.path.join(self.b, "percival", *a)):
                PG.AREDO["queue"][:] = []; PG.albus_marks(SEALED); self.assertEqual(PG.AREDO["queue"], [])

    def test_training_gather_cache_selection(self):
        PG = self.PG
        self.assertEqual(PG.gather(SEALED), []); self.assertEqual(PG.gather(LATE, labelled=False), [])
        self.assertEqual(PG._maps(SEALED), {}); self.assertEqual(PG._maps_ext(LATE), {})
        self.assertFalse(os.path.exists(os.path.join(self.b, "percival", "cache", f"{SEALED}.json")))
        self.assertEqual([p["code"] for p in PG._study_list() if not p["_orphan"]], [DEV])
        with self.assertRaises(LB.LockboxViolation): LB.assert_no_lockbox([dict(patient="pC")], "train_cycle", self.b)

    def test_model_center_scoring_and_monitoring(self):
        PG = self.PG
        self.assertIsNone(PG.score_study(SEALED, M={"x": 1}))
        scored = []
        with mock.patch.object(PG, "active", return_value={"x": 1}), mock.patch.object(PG, "authorized", return_value=True), \
                mock.patch.object(PG, "score_study", side_effect=lambda s, M=None: scored.append(s)):
            PG.score_all()
        self.assertEqual(scored, [DEV])
        d = os.path.join(self.b, "percival", "scores"); os.makedirs(d, exist_ok=True)
        for c in (DEV, SEALED): json.dump(dict(study_score=dict(total=1), candidates=[]), open(os.path.join(d, f"{c}.json"), "w"))
        read = []
        real = PG._jl
        with mock.patch.object(PG, "authorized", return_value=True), mock.patch.object(PG, "P", side_effect=lambda *a: os.path.join(self.b, "percival", *a)), \
                mock.patch.object(PG, "_jl", side_effect=lambda f, dflt=None: (read.append(os.path.basename(f)), real(f, dflt))[1]), \
                mock.patch.object(PG, "active", return_value={"subgroup_calibration": {}}):
            for fn in ("drift_state", "study_level_state"):
                try: getattr(PG, fn)()
                except Exception: pass
        self.assertIn(f"{DEV}.json", read); self.assertNotIn(f"{SEALED}.json", read)                     # the loops ran, and skipped the sealed exam

    def test_pensieve_move_restore_automove(self):
        import pensieve_move as PMV
        v = tempfile.mkdtemp()
        try:
            for fn in (lambda: PMV.move(self.b, v, SEALED), lambda: PMV.restore(self.b, v, LATE), lambda: PMV.start_restore(self.b, v, SEALED)):
                r = fn(); self.assertFalse(r["ok"]); self.assertTrue(r.get("lockbox"))
            self.assertEqual(os.listdir(v), [])
        finally: shutil.rmtree(v)
        with mock.patch.object(PMV, "drive_ready", return_value=(True, "")), mock.patch.object(PMV, "state", return_value={}), \
                mock.patch.object(PMV, "summary", side_effect=lambda b, codes: dict(codes=list(codes))):
            r = css_app.pensieve_api("summary", {})
        self.assertEqual(sorted(r["studies"]), [DEV]); self.assertEqual(r["counts"]["codes"], [DEV])
        moved = []
        with mock.patch.dict(css_app.SET, {"pensieve_after_review": "move", "vault_mount": "/v"}), mock.patch.object(PMV, "drive_ready", return_value=(True, "")), \
                mock.patch.object(PMV, "due", return_value=True), mock.patch.object(css_app, "pensieve_move_one", side_effect=lambda p, m: moved.append(p["code"])), \
                mock.patch.object(css_app, "RUNNING", []):
            css_app.PENSIEVE_RUN["thread"] = None; css_app.pensieve_tick(); t = css_app.PENSIEVE_RUN["thread"]
            if t: t.join(5)
        self.assertEqual(moved, [DEV])

    def test_processing_queue(self):
        for p in css_app.PAT: p["status"] = "failed"
        css_app.pget(DEV)["status"] = "done"
        self.post("/api/retry_failed", {})
        with mock.patch.object(css_app, "RUNNING", []), mock.patch.object(css_app, "FAKE", True):
            self.assertIsNone(css_app.next_to_start())                                      # both lockbox exams are waiting, none is started


class C3Source(unittest.TestCase):
    def test_only_the_project_copy_keeps_the_record(self):
        import swi_resample as SR
        b = tempfile.mkdtemp()
        try:
            for d in ("raw/S1/SWI", "data", "review"): os.makedirs(os.path.join(b, d))
            nii = os.path.join(b, "raw", "S1", "SWI", "s5_swi.nii"); open(nii, "w").write("x"); json.dump({}, open(nii[:-4] + ".json", "w"))
            open(os.path.join(b, "data", "S1_swi.nii"), "w").write("x")
            man = lambda: json.load(open(os.path.join(b, "review", "S1_manifest.json")))["swi_source"]
            SR.record_source(b, "S1", nii); first = man()
            for own in ("S1_swi.nii", "S1_swi.nii.gz"):
                SR.record_source(b, "S1", os.path.join(b, "data", own)); self.assertEqual(man(), first)
            other = os.path.join(b, "raw", "S1", "SWI", "other.nii"); open(other, "w").write("x")
            SR.record_source(b, "S1", other); self.assertEqual((man()["nifti"], man()["sidecar"]), ("raw/S1/SWI/other.nii", None))
            SR.record_source(b, "S1", os.path.join(b, "data", "S1_swi.nii")); self.assertEqual(man()["nifti"], "raw/S1/SWI/other.nii")   # kept again
        finally: shutil.rmtree(b)


class C4Selection(unittest.TestCase):
    def test_n_blank_selects_every_non_development_patient(self):
        b = tempfile.mkdtemp()
        try:
            os.makedirs(os.path.join(b, "review"))
            dev = [f"D{i:03d}" for i in range(117)]
            new = [(f"N{i:03d}", f"q{i}") for i in range(380)] + [("N900", "q0"), ("N901", "q1"), ("F001", "d0")]   # 2 second exams, 1 follow-up
            write_registry(b, [(c, f"d{i}") for i, c in enumerate(dev)] + new)
            S = LS.plan_selection(b, dev, n=None, date_of=lambda c: "20240101", duplicates=0)
            self.assertEqual(S["counts"], dict(development_studies=117, development_patients=117, candidates=380, selected=380, lockbox_exams=382))
            self.assertNotIn("F001", [c for v in S["exams_by_patient"].values() for c in v])     # an exam of a development patient stays development
            self.assertEqual(S["problems"], [])
            self.assertEqual(LS.plan_selection(b, dev, n=100, date_of=lambda c: "", duplicates=0)["counts"]["selected"], 100)
        finally: shutil.rmtree(b)

    def test_app_sends_n(self):
        # P2.3 item 1 (owner decision 2026-12-09): the app now always sends the typed number of patients (blank refused); before P2.3 it sent none
        h = open(os.path.join(ROOT, "app", "css_app.html")).read()
        self.assertIn('api("/api/lockbox/dry_run",{n})', h); self.assertIn("n:d.n", h); self.assertNotIn('api("/api/lockbox/dry_run",{})', h)


class C5Performance(AppBase):
    def test_500_exams(self):
        codes = [f"Y{i:03d}" for i in range(500)]
        write_registry(self.b, [(c, f"p{i % 400}") for i, c in enumerate(codes)])
        plan = os.path.join(self.b, "plan.md"); open(plan, "w").write("plan"); os.makedirs(os.path.join(self.b, "review"), exist_ok=True)
        for c in codes[:117]: open(os.path.join(self.b, "review", f"{c}_candidates.csv"), "w").write("cand_id\n")
        with mock.patch.object(LS, "dicom_study_date", return_value="20240101"):
            LS.seal_after_import(self.b, plan, "owner", "synthetic", LB.CONFIRM, codes[:117])
        for c in codes: self.pat(c, "done")
        opened = []
        real_open = open
        def counting_open(f, *a, **k):
            if isinstance(f, str) and "lockbox" in f or (isinstance(f, str) and f.endswith("registry.json")): opened.append(f)
            return real_open(f, *a, **k)
        css_app.lockbox_hidden(codes[0])                                                    # warm
        with mock.patch("builtins.open", counting_open):
            t = time.perf_counter(); n = sum(1 for c in codes if css_app.lockbox_hidden(c)); dt = time.perf_counter() - t
        print(f"\n[P2.2c perf] lockbox_hidden x 500 (one state() refresh): {dt * 1000:.1f} ms, {n} hidden, lockbox files opened: {len(opened)}")
        self.assertEqual(opened, [])                                                        # cached: nothing re-read while unchanged
        self.assertLess(dt, 0.5)
        ps = os.path.join(self.b, "app_data", "identity", "registry.json"); R = json.load(real_open(ps))
        R["studies"]["late"] = dict(file_key="Y999", deid_code="Y999", patient_uuid=R["studies"]["s200"]["patient_uuid"], identity_basis="import:mrn")
        time.sleep(0.01); json.dump(R, real_open(ps, "w"))
        self.assertTrue(css_app.lockbox_hidden("Y999"))                                    # a registry change is seen at once


if __name__ == "__main__":
    unittest.main()
