"""P1 WP1: Phase A free-read reviewer (scripts/free_read_web.py + reference_standard schema / workflow).

Adversarial: a temporary project is filled with candidate, extent, score, call, mark, final-read, radiologist-grade, corrected-
outline and Percival files, each carrying a unique sentinel. Every free-read route and every review_web route is requested;
no response may contain a sentinel, every non-free-read route must answer 404, and the server may open only the images, its
own reference-standard store and the Mac-local reader list / plan. Then the order, washout, R2 and grade/mark rules.
"""
import os as _o, sys as _s; _s.path.insert(0, _o.path.dirname(_o.path.abspath(__file__))); import _isolation; _isolation.activate()  # Phase 0: test isolation (must stay first)
import builtins
import http.client
import importlib.util
import json
import os
import re
import shutil
import sys
import tempfile
import threading
import time
import unittest
from unittest import mock

import nibabel as nib
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
spec = importlib.util.spec_from_file_location("free_read_web", os.path.join(ROOT, "scripts", "free_read_web.py"))
FR = importlib.util.module_from_spec(spec); spec.loader.exec_module(FR)
S, W = FR.S, FR.W
SENT = ["SENTINEL_CAND_987654", "SENTINEL_CALL_11", "SENTINEL_MARK_22", "SENTINEL_FINAL_33", "SENTINEL_GRADE_44", "SENTINEL_SCORE_55",
        "SENTINEL_PCV_66", "SENTINEL_EXCL_77", "SENTINEL_OUTLINE_88", "SENTINEL_EXTENT_99"]
SHAPE = (20, 22, 18)
AFF = np.diag([-0.9, 0.9, 2.0, 1.0])            # LAS on disk -> canonical flips i


def make_project(t):
    B = os.path.join(t, "proj")
    for d in ("data", "work", "review", "percival", "uscore/reports"):
        os.makedirs(os.path.join(B, d))
    rng = np.random.default_rng(7)
    for sid in ("Study-901", "Study-902", "Study-903"):
        I = (rng.random(SHAPE) * 900 + 100).astype(np.float32)
        I[:2] = 0
        nib.save(nib.Nifti1Image(I, AFF), os.path.join(B, "data", f"{sid}_swi.nii"))
        nib.save(nib.Nifti1Image(I * 0.5, AFF), os.path.join(B, "work", f"{sid}_flair_swispace.nii.gz"))
        lab = np.zeros(SHAPE, np.uint16); lab[5:8, 5:8, 5:7] = 3
        for f in ("candidates", "excluded", "candidates_extent"):
            nib.save(nib.Nifti1Image(lab, AFF), os.path.join(B, "review", f"{sid}_{f}.nii.gz"))
        files = {f"review/{sid}_candidates.csv": f"cand_id,score_v4,vox_i\n3,{SENT[0]},5\n",
                 f"review/{sid}_excluded.csv": f"excl_id,reason\n1,E5:{SENT[7]}\n",
                 f"review/{sid}_calls.csv": f"cand_id,call,comment\n3,cSS,{SENT[1]}\n",
                 f"review/{sid}_calls_Old_Reader.csv": f"cand_id,call,comment\n3,cSS,{SENT[1]}\n",
                 f"review/{sid}_missed_by_Old_Reader.csv": f"missed_id,points,comment\n1,\"[[[5,5,5]]]\",{SENT[2]}\n",
                 f"review/{sid}_final_Old_Reader.json": json.dumps(dict(reviewer_score=dict(L_score=2, note=SENT[3]))),
                 f"review/{sid}_score.json": json.dumps(dict(total=SENT[5])),
                 f"review/{sid}_refmask_Old_Reader.json": json.dumps(dict(note=SENT[8])),
                 f"review/{sid}_extent.json": json.dumps(dict(note=SENT[9])),
                 f"uscore/reports/{sid}.json": json.dumps(dict(p=SENT[6]))}
        for k, v in files.items():
            with open(os.path.join(B, k), "w") as f:
                f.write(v)
    with open(os.path.join(B, "review", "radiologist_grades.csv"), "w") as f:
        f.write(f"study_id,R,L\nStudy-901,{SENT[4]},1\n")
    with open(os.path.join(B, "percival", "predictions.json"), "w") as f:
        f.write(json.dumps(dict(p=SENT[6])))
    old = time.time() - 10 * 86400                    # the earlier read was 10 days ago (< 28-day washout)
    for f in os.listdir(os.path.join(B, "review")):
        if "Old_Reader" in f:
            os.utime(os.path.join(B, "review", f), (old, old))
    L = os.path.join(t, "local"); os.makedirs(L)
    with open(os.path.join(L, "reader_list.txt"), "w") as f:
        f.write("Study-901\nStudy-902\nStudy-903\n")
    with open(os.path.join(L, "plan.csv"), "w") as f:
        f.write("study,tier,reasons,mri_access,partition,independent_free_read\nStudy-901,A3,x,ok,development,\n"
                "Study-902,A1,x,ok,development,\nStudy-903,A2,x,ok,development,\n")
    return B, L


def rec_ok(sid, reader, n_marks_L=1):
    les = [dict(id=1, hemisphere="L", shape="point", plane="axial", slice=6, points=[[[4.0, 5.0, 6.0]]])][:n_marks_L]
    return dict(study=sid, lesions=les, hemispheres=dict(L=dict(state="graded", grade=1 if n_marks_L else 0, attested=True),
                                                       R=dict(state="graded", grade=0, attested=True)))


class Client:
    def __init__(self, port):
        self.port = port
        self.bodies = []

    def req(self, method, path, body=None, headers=None):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=30)
        h = {"Host": "127.0.0.1"}
        if method == "POST":
            h.update({"Content-Type": "application/json", "X-CSS": "1"})
        h.update(headers or {})
        c.request(method, path, body=json.dumps(body or {}) if method == "POST" else None, headers=h)
        r = c.getresponse(); data = r.read(); c.close()
        self.bodies.append((method, path, r.status, data))
        return r.status, data

    def j(self, method, path, body=None):
        st, data = self.req(method, path, body)
        try:
            return st, json.loads(data)
        except ValueError:
            return st, data


class FreeReadTest(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.mkdtemp()
        self.B, self.L = make_project(self.t)
        self.opened = []
        self.servers = []

    def tearDown(self):
        for s in self.servers:
            s.shutdown(); s.server_close()
        shutil.rmtree(self.t, ignore_errors=True)

    def start(self, reader, prior=(), threshold=False, plan=True):
        sess = FR.Session(self.B, reader, os.path.join(self.L, "reader_list.txt"), os.path.join(self.L, "plan.csv") if plan else None,
                          prior, threshold)
        srv = FR.serve(sess, port=0)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.servers.append(srv)
        return Client(srv.server_address[1]), sess

    # ------------------------------------------------------------------ adversarial
    def test_no_ai_or_prior_read_data_in_any_response(self):
        real_open, real_load = builtins.open, FR.nib.load
        def rec_open(f, *a, **k):
            self.opened.append(os.path.realpath(str(f))); return real_open(f, *a, **k)
        def rec_load(f, *a, **k):
            self.opened.append(os.path.realpath(str(f))); return real_load(f, *a, **k)
        with mock.patch("builtins.open", rec_open), mock.patch.object(FR.nib, "load", rec_load):
            c, _ = self.start("R2")
            st, state = c.j("GET", "/api/fr/state")
            self.assertEqual(st, 200)
            self.assertEqual([x["study"] for x in state["exams"]], ["Study-901", "Study-902", "Study-903"])
            for sid in ("Study-901", "Study-902", "Study-903"):
                st, o = c.j("GET", f"/api/fr/open?study={sid}"); self.assertEqual(st, 200, o)
                self.assertEqual(set(o), {"study", "shape", "vox", "centre", "midline_i", "seqs", "win", "orientation", "draft"})
                for q in ("swi", "flair", "t1", "phase", "labels", "candidates"):
                    c.req("GET", f"/api/fr/vol?study={sid}&seq={q}")
                c.req("GET", f"/api/fr/draft?study={sid}")
                c.req("POST", "/api/fr/draft", rec_ok(sid, "R2"))
                c.req("GET", f"/api/fr/draft?study={sid}")
            c.req("GET", "/"); c.req("GET", "/freeread")
            src = open(os.path.join(ROOT, "scripts", "review_web.py")).read()
            rw = sorted(set(re.findall(r'\("(GET|POST)", "(/[^"]*)"\)', src)))
            self.assertGreater(len(rw), 30)
            for m, p in rw + [("GET", "/api/vol"), ("GET", "/../review/Study-901_calls.csv"), ("GET", "/review/Study-901_calls.csv"),
                              ("GET", "/api/fr/../meta"), ("POST", "/api/call"), ("GET", "/api/fr/state/../../api/meta")]:
                for qs in ("", "?study=Study-901", "?study=Study-901&cand=3&reviewer=Old%20Reader&kind=extent&mode=validation"):
                    st, _ = c.req(m, p + qs, {"study": "Study-901", "cand_id": 3} if m == "POST" else None)
                    if (m, p) not in FR.ROUTES:
                        self.assertEqual(st, 404, f"{m} {p}{qs} answered {st}")
            c.req("POST", "/api/fr/submit", rec_ok("Study-901", "R2"))
            c.req("GET", "/api/fr/vol?study=Study-901&seq=swi")         # locked now
            c.req("GET", "/api/fr/open?study=Study-901")
        for m, p, st, data in c.bodies:
            txt = data.decode("latin-1")
            for s_ in SENT:
                self.assertNotIn(s_, txt, f"{m} {p} leaked {s_}")
        allowed = (os.path.realpath(os.path.join(self.B, "data")), os.path.realpath(os.path.join(self.B, "percival", "reference_standard")),
                   os.path.realpath(self.L), os.path.realpath(os.path.join(ROOT, "scripts", "free_read.html")))
        works = re.compile(r".*/work/Study-90\d_(flair|t1|t2)_swispace\.nii\.gz$")
        bad = sorted({p for p in self.opened if p.startswith(os.path.realpath(self.t)) and not p.startswith(allowed) and not works.match(p)})
        self.assertEqual(bad, [], "the free-read server opened files it must never read")
        self.assertFalse(any("/review/" in p or "/uscore/" in p for p in self.opened if p.startswith(os.path.realpath(self.t))))

    def test_volume_is_the_canonical_swi_only(self):
        c, _ = self.start("R2")
        st, o = c.j("GET", "/api/fr/open?study=Study-901")
        st, data = c.req("GET", "/api/fr/vol?study=Study-901&seq=swi")
        V = np.frombuffer(data, "<u2").reshape(o["shape"], order="F")
        can = nib.as_closest_canonical(nib.load(os.path.join(self.B, "data", "Study-901_swi.nii"))).get_fdata()
        self.assertEqual(list(V.shape), list(can.shape))
        self.assertGreater(np.corrcoef(V.ravel().astype(float), can.ravel())[0, 1], 0.999)
        st, _ = c.req("GET", "/api/fr/vol?study=Study-901&seq=labels")
        self.assertEqual(st, 404)

    def test_page_calls_only_free_read_routes(self):
        html = open(os.path.join(ROOT, "scripts", "free_read.html")).read()
        apis = set(re.findall(r"/api/[A-Za-z0-9_/]*", html))
        self.assertTrue(apis and all(a.startswith("/api/fr/") for a in apis), apis)
        self.assertNotIn("review_web", re.sub(r"<!--.*?-->", "", html, flags=re.S))

    # ------------------------------------------------------------------ R2 / order / washout rules
    def test_a1_hidden_and_refused_for_r1(self):
        for kw in (dict(prior=["Old Reader"]), dict(threshold=True)):
            c, _ = self.start("R1", **kw)
            st, state = c.j("GET", "/api/fr/state")
            self.assertNotIn("Study-902", [x["study"] for x in state["exams"]], kw)
            self.assertNotIn("A1", json.dumps(state)); self.assertNotIn("tier", json.dumps(state))
            st, o = c.j("GET", "/api/fr/open?study=Study-902"); self.assertEqual(st, 403); self.assertNotIn("A1", json.dumps(o))
            st, o = c.j("POST", "/api/fr/submit", rec_ok("Study-902", "R1")); self.assertEqual(st, 403)
            st, o = c.j("GET", "/api/fr/vol?study=Study-902&seq=swi"); self.assertEqual(st, 403)
        self.assertEqual([r for r in W.load(self.B) if r["study"] == "Study-902"], [])

    def test_a1_accepts_r2_and_flag_is_set_by_the_server(self):
        c, _ = self.start("R2")
        c.j("GET", "/api/fr/open?study=Study-902")
        body = rec_ok("Study-902", "R2"); body["requires_reader_without_prior_read"] = False   # ignored: the server builds the record
        st, o = c.j("POST", "/api/fr/submit", body); self.assertEqual(st, 200, o)
        r = [x for x in W.load(self.B) if x["study"] == "Study-902"][0]
        self.assertTrue(r["requires_reader_without_prior_read"]); self.assertFalse(r["prior_read_by_same_reader"])
        self.assertEqual(r["conditions"]["checklist"], 2)
        self.assertTrue(all(r["conditions"][k] is False for k in S.PHASE_A_HIDDEN_V2))
        self.assertEqual(S.validate(r), [])
        st, o = c.j("GET", "/api/fr/open?study=Study-902"); self.assertEqual(st, 409)       # locked
        st, o = c.j("POST", "/api/fr/submit", rec_ok("Study-902", "R2")); self.assertEqual(st, 409)

    def test_workflow_overrides_a_forged_flag(self):
        rec = dict(schema=S.SCHEMA, phase="A", study="Study-902", reader="R1", started_at="2026-12-03 10:00:00", finished_at="2026-12-03 10:30:00",
                   lesions=[], hemispheres=dict(L=dict(state="graded", grade=0, attested=True), R=dict(state="graded", grade=0, attested=True)),
                   conditions={k: False for k in S.PHASE_A_HIDDEN}, prior_read_by_same_reader=True, washout_days=40,
                   requires_reader_without_prior_read=False)
        with self.assertRaises(S.RecordError):
            W.submit(self.B, rec, plan_path=os.path.join(self.L, "plan.csv"))
        r, fl = W.submit(self.B, dict(rec, study="Study-901"), plan_path=os.path.join(self.L, "plan.csv"))  # not A1: allowed
        self.assertFalse(r["requires_reader_without_prior_read"])

    def test_washout_flag_from_earlier_read(self):
        c, _ = self.start("R1", prior=["Old Reader"])
        c.j("GET", "/api/fr/open?study=Study-901")
        st, o = c.j("POST", "/api/fr/submit", rec_ok("Study-901", "R1")); self.assertEqual(st, 200, o)
        self.assertEqual(o["flags"], [])                                    # the memory flag is not shown to the reader
        r = [x for x in W.load(self.B) if x["study"] == "Study-901"][0]
        self.assertTrue(r["prior_read_by_same_reader"]); self.assertAlmostEqual(r["washout_days"], 10, delta=0.5)
        self.assertTrue(any(f.startswith("memory_caveat") for f in S.validate(r)))
        lvl = S.reference_label([r])["L"]["level"]
        self.assertEqual(lvl, "independent_memory_caveat")

    def test_phase_b_before_a_refused(self):
        b = dict(schema=S.SCHEMA, phase="B", study="Study-903", reader="R2", started_at="2026-12-01 10:00:00", finished_at="2026-12-01 10:30:00",
                 lesions=[], hemispheres=dict(L=dict(state="graded", grade=0), R=dict(state="graded", grade=0)), candidate_calls=[])
        W.submit(self.B, b)
        c, _ = self.start("R2")
        st, o = c.j("GET", "/api/fr/open?study=Study-903"); self.assertEqual(st, 403)
        st, o = c.j("POST", "/api/fr/submit", rec_ok("Study-903", "R2")); self.assertEqual(st, 403)
        a = dict(b, phase="A", started_at="2026-12-02 10:00:00", finished_at="2026-12-02 10:30:00",
                 hemispheres=dict(L=dict(state="graded", grade=0, attested=True), R=dict(state="graded", grade=0, attested=True)),
                 conditions={k: False for k in S.PHASE_A_HIDDEN})
        a.pop("candidate_calls")
        with self.assertRaises(S.RecordError):
            W.submit(self.B, a)

    # ------------------------------------------------------------------ grade / mark consistency
    def test_grade_mark_consistency_and_attestation(self):
        c, _ = self.start("R2")
        c.j("GET", "/api/fr/open?study=Study-903")
        bad = [rec_ok("Study-903", "R2", n_marks_L=0) | dict(hemispheres=dict(L=dict(state="graded", grade=1, attested=True), R=dict(state="graded", grade=0, attested=True))),
               rec_ok("Study-903", "R2") | dict(hemispheres=dict(L=dict(state="graded", grade=0, attested=True), R=dict(state="graded", grade=0, attested=True))),
               rec_ok("Study-903", "R2") | dict(hemispheres=dict(L=dict(state="graded", grade=1, attested=False), R=dict(state="graded", grade=0, attested=True))),
               rec_ok("Study-903", "R2") | dict(hemispheres=dict(L=dict(state="graded", grade=1, attested=True), R=dict(state="non_assessable", attested=True))),
               rec_ok("Study-903", "R2") | dict(hemispheres=dict(L=dict(state="graded", grade=1, attested=True))),
               rec_ok("Study-903", "R2") | dict(hemispheres=dict(L=dict(state="graded", grade=3, attested=True), R=dict(state="graded", grade=0, attested=True)))]
        for b in bad:
            st, o = c.j("POST", "/api/fr/submit", b); self.assertEqual(st, 400, (b["hemispheres"], o))
        for les in ([dict(hemisphere="L", shape="point", plane="axial", slice=6, points=[[[99.0, 5.0, 6.0]]])],
                    [dict(hemisphere="L", shape="rect", plane="axial", slice=6, points=[[[1.0, 1.0, 6.0], [2.0, 2.0, 6.0], [3.0, 3.0, 6.0]]])],
                    [dict(hemisphere="X", shape="point", plane="axial", slice=6, points=[[[1.0, 1.0, 6.0]]])],
                    [dict(hemisphere="L", shape="blob", plane="axial", slice=6, points=[[[1.0, 1.0, 6.0]]])]):
            st, o = c.j("POST", "/api/fr/submit", dict(rec_ok("Study-903", "R2"), lesions=les)); self.assertEqual(st, 400, les)
        self.assertEqual(W.load(self.B), [])
        ok = rec_ok("Study-903", "R2"); ok["hemispheres"]["R"] = dict(state="non_assessable", reason="motion", attested=True)
        st, o = c.j("POST", "/api/fr/submit", ok); self.assertEqual(st, 200, o)
        r = W.load(self.B)[0]
        self.assertIsNone(r["hemispheres"]["R"]["grade"])
        self.assertEqual(S.reference_label([r])["R"]["value"], "non_assessable")

    def test_marks_are_in_the_canonical_grid_of_the_existing_marks(self):
        spec2 = importlib.util.spec_from_file_location("clone_reconcile", os.path.join(ROOT, "reference_audit", "tools", "clone_reconcile.py"))
        CR = importlib.util.module_from_spec(spec2); spec2.loader.exec_module(CR)
        c, _ = self.start("R2")
        c.j("GET", "/api/fr/open?study=Study-901")
        les = [dict(hemisphere="L", shape="rect", plane="axial", slice=6, points=[[[3.0, 4.0, 6.0], [6.0, 8.0, 6.0]]]),
               dict(hemisphere="L", shape="pen", plane="axial", slice=6, points=[[[10.0, 4.0, 6.0], [12.0, 4.0, 6.0], [12.0, 7.0, 6.0], [10.0, 7.0, 6.0]]])]
        st, o = c.j("POST", "/api/fr/submit", dict(rec_ok("Study-901", "R2"), lesions=les)); self.assertEqual(st, 200, o)
        r = W.load(self.B)[0]
        g = CR.Grid(os.path.join(self.B, "data", "Study-901_swi.nii"))
        asmark = lambda l: dict(l, points=json.dumps(l["points"]))   # mark CSVs hold the strokes as a JSON string
        fp = CR.footprint(asmark(r["lesions"][0]), g.shape)
        self.assertEqual(len(fp), 4 * 5 * 1)
        self.assertTrue((fp[:, 2] == 6).all())
        self.assertGreater(len(CR.footprint(asmark(r["lesions"][1]), g.shape)), 4)

    def test_reader_must_be_a_code(self):
        for bad in ("", "auto", "Dr Someone Name"):
            with self.assertRaises(S.RecordError):
                FR.Session(self.B, bad, os.path.join(self.L, "reader_list.txt"))

    def test_protected_ports_never_used(self):
        self.assertTrue({8765, 8773, 8800, 8830, 8831} <= FR.PROTECTED_PORTS)
        with self.assertRaises(SystemExit):
            FR.main(["--base", self.B, "--reader", "R2", "--reader-list", os.path.join(self.L, "reader_list.txt"), "--port", "8800"])


if __name__ == "__main__":
    unittest.main()
