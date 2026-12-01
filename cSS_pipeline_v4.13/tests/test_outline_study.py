"""Independent expert-outline study + independent-reference experiment + audit preservation (2026-12-01). Synthetic studies only; isolated."""
import os as _o, sys as _s; _s.path.insert(0, _o.path.dirname(_o.path.abspath(__file__))); import _isolation; _isolation.activate()  # Phase 0: test isolation (must stay first)
import json
import os
import shutil
import sqlite3
import sys
import tempfile
import threading
import time
import unittest
import urllib.request
from unittest import mock

import nibabel as nib
import numpy as np
from scipy import ndimage as ndi

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
for p in (os.path.join(ROOT, "unified_engine"), os.path.join(ROOT, "scripts"), os.path.join(ROOT, "tools")):
    if p not in sys.path: sys.path.insert(0, p)
from uengine.imaging import outline_study as OSM, outline_reference_experiment as ORX, refine as RF   # noqa: E402


def project(n=3):
    """a synthetic project: n studies with candidates, a dark map, labels (cortex) and a QC file; extents made (derived)"""
    from uengine.imaging import synthetic_images as SI
    B = tempfile.mkdtemp(prefix="os_proj_")
    for i in range(n):
        sid = f"SYN0{i + 1}"; SI.write_study(B, sid, seed=i) if "seed" in SI.write_study.__code__.co_varnames else SI.write_study(B, sid)
        C = nib.load(os.path.join(B, "review", f"{sid}_candidates.nii.gz")); lab = np.asarray(C.dataobj)
        os.makedirs(os.path.join(B, "work"), exist_ok=True)
        nib.save(nib.Nifti1Image(ndi.binary_dilation(lab > 0, iterations=2).astype(np.uint8), C.affine), os.path.join(B, "work", f"{sid}_dark.nii.gz"))
        nib.save(nib.Nifti1Image(np.where(ndi.binary_dilation(lab > 0, iterations=3), 1003, 24).astype(np.int16), C.affine), os.path.join(B, "work", f"{sid}_seg_swispace.nii.gz"))
        json.dump(dict(acquisition=dict(sequence="SWI", field_T=3, TE_ms=20, TR_ms=27, slice_thickness_mm=2, manufacturer="Synthetic"), voxel_mm=[1, 1, 2], status="ok"),
                  open(os.path.join(B, "review", f"{sid}_qc.json"), "w"))
        json.dump(dict(detect=dict(anatomy="T1", inputs=dict(labels=dict(sha256="x")))), open(os.path.join(B, "review", f"{sid}_manifest.json"), "w"))
        RF.run(B, sid)
    return B


def pool(B, part="development"):
    out = []
    for sid in sorted(f for f in os.listdir(os.path.join(B, "review")) if f.endswith("_candidates.nii.gz")):
        sid = sid[:-len("_candidates.nii.gz")]; lab = np.asarray(nib.load(os.path.join(B, "review", f"{sid}_candidates.nii.gz")).dataobj)
        for i, c in enumerate(int(x) for x in np.unique(lab) if x > 0):
            out.append(dict(study=sid, cand_id=c, patient=f"P_{sid}", partition=part, call="cSS" if i % 2 == 0 else "Vessel", cls="cSS" if i % 2 == 0 else "mimic", stratum="T1|3T"))
    return out


CONF = OSM.CONFIRM


class TestSampleSize(unittest.TestCase):
    def test_design_effect_and_formulae(self):
        s = OSM.sample_size(sd_diff=0.15, margin=0.05, icc_cluster=0.3, per_patient=3)
        self.assertAlmostEqual(s["design_effect"], 1.6)
        self.assertEqual(s["lesions_noninferiority"], 114)                 # (1.96 + 0.84)^2 x 0.15^2 / 0.05^2 = 70.6, x 1.6
        self.assertEqual(s["lesions_icc"], 80)                             # Bonett: 49.8 x 1.6
        self.assertEqual(OSM.sample_size(icc_cluster=0.0, per_patient=3)["design_effect"], 1.0)
        self.assertGreater(OSM.sample_size(per_patient=6)["lesions_required"], s["lesions_required"])   # more lesions per patient = less information each


class TestProtocol(unittest.TestCase):
    @classmethod
    def setUpClass(cls): cls.B = project(); cls.st = os.path.join(cls.B, "percival")

    @classmethod
    def tearDownClass(cls): shutil.rmtree(cls.B, ignore_errors=True)

    def mk(self, **kw):
        a = dict(start="core", repeat_fraction=0.5, washout_days=14, seed=3, targets={"cSS": 4, "mimic": 4}); a.update(kw)
        return OSM.create(self.st, self.B, pool(self.B), ["Reader One", "Reader Two"], "Dr Test", "pilot", CONF, **a)

    def test_refusals(self):
        with self.assertRaises(OSM.StudyError): OSM.create(self.st, self.B, pool(self.B), ["A", "B"], "Dr Test", "x", "yes")              # phrase
        with self.assertRaises(OSM.StudyError): OSM.create(self.st, self.B, pool(self.B), ["Same", "same"], "Dr Test", "x", CONF)          # two readers
        with self.assertRaises(OSM.StudyError): OSM.create(self.st, self.B, pool(self.B, "test"), ["A", "B"], "Dr Test", "x", CONF)        # locked test
        with self.assertRaises(OSM.StudyError): self.mk(washout_days=2)

    def test_prespecified_sample_order_repeat_and_hash(self):
        P = self.mk(); L = OSM.load(self.st, P["id"])
        self.assertEqual(L["protocol_sha256"], P["protocol_sha256"])
        self.assertTrue(set(P["repeat_items"]) <= {it["item"] for it in P["items"]}); self.assertTrue(P["repeat_items"])
        self.assertEqual(sorted(P["order"]["A"]), sorted(P["order"]["B"])); self.assertEqual(len(P["order"]["A"]), len(P["items"]))
        for cls in ("cSS", "mimic"):
            per = {}
            for it in P["items"]:
                if it["cls"] == cls: per[it["patient"]] = per.get(it["patient"], 0) + 1
            self.assertTrue(all(v <= 4 for v in per.values()))
        self.assertIn("AI full extent", P["hidden_from_readers"]); self.assertIn("lesions_required", P["sample_size"])
        p = os.path.join(OSM.root(self.st, P["id"]), "protocol.json"); d = json.load(open(p)); d["washout_days"] = 1
        os.chmod(p, 0o644); json.dump(d, open(p, "w"))
        with self.assertRaises(OSM.StudyError): OSM.load(self.st, P["id"])                    # altered after approval: refused

    def test_versions_are_permanent_with_provenance_and_washout(self):
        P = self.mk(); it = P["items"][0]; sid = it["study"]
        lab = np.asarray(nib.load(os.path.join(self.B, "review", f"{sid}_candidates.nii.gz")).dataobj); vox = (1.0, 1.0, 2.0)
        flat = np.flatnonzero((lab == it["cand_id"]).ravel(order="F"))
        m1 = OSM.save_version(self.st, self.B, P["id"], "Reader One", it["item"], "first", flat, lab.shape, lab, vox, "core")
        m2 = OSM.save_version(self.st, self.B, P["id"], "reader one", it["item"], "first", flat[:-1], lab.shape, lab, vox, "core")
        self.assertEqual((m1["version"], m2["version"]), (1, 2)); self.assertEqual(m2["supersedes"], m1["file"])
        self.assertEqual(len(OSM.versions(self.st, P["id"], "A", it["item"])), 2)                # v1 kept
        self.assertTrue((OSM.load_voxels(self.st, P["id"], m1) == np.unique(flat)).all())
        pv = m1["provenance"]
        for k in ("swi_sha256", "candidates_sha256", "acquisition", "anatomy"): self.assertIn(k, pv["study"])
        self.assertEqual(pv["study"]["acquisition"]["field_T"], 3); self.assertEqual(pv["study"]["anatomy"]["route"], "T1"); self.assertTrue(pv["study"]["anatomy"]["sha256"])
        self.assertEqual(pv["core"]["voxels"], len(flat)); self.assertEqual(pv["expansion"]["grow_mm"], RF.GROW_MM); self.assertTrue(pv["expansion"]["candidate_extent_sha256"])
        with self.assertRaises(OSM.StudyError): OSM._write_once(os.path.join(OSM._vdir(self.st, P["id"], "A"), m1["file"] + ".json"), {})
        rep = P["repeat_items"][0]; it2 = OSM.item_of(P, rep); lab2 = np.asarray(nib.load(os.path.join(self.B, "review", f"{it2['study']}_candidates.nii.gz")).dataobj)
        f2 = np.flatnonzero((lab2 == it2["cand_id"]).ravel(order="F"))
        if rep != it["item"]: OSM.save_version(self.st, self.B, P["id"], "Reader One", rep, "first", f2, lab2.shape, lab2, vox, "core")
        with self.assertRaises(OSM.StudyError): OSM.save_version(self.st, self.B, P["id"], "Reader One", rep, "repeat", f2, lab2.shape, lab2, vox, "core")   # washout
        later = time.time() + 15 * 86400
        with mock.patch.object(OSM.time, "time", return_value=later):
            self.assertTrue(any(w["item"] == rep and w["session"] == "repeat" for w in OSM.worklist(self.st, P["id"], "Reader One")["todo"]))
            OSM.save_version(self.st, self.B, P["id"], "Reader One", rep, "repeat", f2, lab2.shape, lab2, vox, "core")
        not_rep = [i["item"] for i in P["items"] if i["item"] not in P["repeat_items"]][0]
        with self.assertRaises(OSM.StudyError): OSM.save_version(self.st, self.B, P["id"], "Reader One", not_rep, "repeat", f2, lab2.shape, lab2, vox, "core")
        with self.assertRaises(OSM.StudyError): OSM.save_version(self.st, self.B, P["id"], "Somebody", it["item"], "first", flat, lab.shape, lab, vox, "core")
        self.assertIn(it["study"], OSM.pending_studies(self.st, self.B, "Reader Two"))       # B has not outlined it yet


class TestReviewerServer(unittest.TestCase):
    """the outline-study server exposes ONLY its own routes (no AI extent, no meta), and the normal reviewer hides the AI extent from an
    enrolled reader for studies with items they have not delineated"""
    @classmethod
    def setUpClass(cls):
        cls.B = project(2); cls.st = os.path.join(cls.B, "percival")
        cls.P = OSM.create(cls.st, cls.B, pool(cls.B), ["Reader One", "Reader Two"], "Dr Test", "pilot", CONF, seed=1, targets={"cSS": 2, "mimic": 2})
        import review_web as RW
        cls.RW = RW; cls.saved = (RW.B, list(RW.IDS), RW.OSTUDY[0], dict(RW.STUDIES))
        RW.B = cls.B; RW.IDS[:] = sorted({it["study"] for it in cls.P["items"]}); RW.STUDIES.clear()
        from http.server import ThreadingHTTPServer
        cls.srv = ThreadingHTTPServer(("127.0.0.1", 0), RW.H); cls.port = cls.srv.server_address[1]
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown(); RW = cls.RW; RW.B, ids, RW.OSTUDY[0], st = cls.saved; RW.IDS[:] = ids; RW.STUDIES.clear(); RW.STUDIES.update(st)
        shutil.rmtree(cls.B, ignore_errors=True)

    def get(self, path):
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{self.port}{path}") as r: return r.status, r.read(), r.headers.get("Content-Type")
        except urllib.error.HTTPError as e: return e.code, e.read(), e.headers.get("Content-Type")

    def post(self, path, body):
        rq = urllib.request.Request(f"http://127.0.0.1:{self.port}{path}", data=json.dumps(body).encode(), headers={"X-CSS": "1", "Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(rq) as r: return r.status, json.loads(r.read())
        except urllib.error.HTTPError as e: return e.code, json.loads(e.read())

    def test_study_mode_isolated_and_normal_mode_gated(self):
        RW = self.RW; it = self.P["items"][0]; sid = it["study"]
        RW.OSTUDY[0] = self.P["id"]
        try:
            for path in (f"/api/labels?study={sid}&kind=extent&reviewer=Reader%20One", f"/api/meta?study={sid}&reviewer=Reader%20One", "/"):
                self.assertEqual(self.get(path)[0], 403, path)                                   # nothing but the study routes
            c, b, _ = self.get(f"/api/os/state?reader=Reader%20One"); W = json.loads(b); self.assertEqual(c, 200); self.assertEqual(W["slot"], "A")
            first = W["todo"][0]; c, b, _ = self.get(f"/api/os/item?reader=Reader%20One&item={first['item']}&session=first"); I = json.loads(b)
            self.assertEqual(c, 200); self.assertEqual(I["start"], "core"); self.assertTrue(I["start_vox"])
            for leak in ("extent", "ext_volume", "meter", "score", "call", "calls"): self.assertNotIn(leak, I)
            c, v, ct = self.get(f"/api/os/vol?reader=Reader%20One&item={first['item']}&session=first"); self.assertEqual(c, 200); self.assertIn("octet", ct)
            c, r = self.post("/api/os/save", dict(reader="Reader One", item=first["item"], session="first", vox=I["start_vox"], seconds=12)); self.assertEqual(c, 200, r)
            self.assertEqual(r["version"], 1)
            c, r = self.post("/api/os/save", dict(reader="Reader Two", item=first["item"], session="repeat", vox=I["start_vox"])); self.assertNotEqual(c, 200)
            self.assertNotEqual(self.get(f"/api/os/item?reader=Nobody&item={first['item']}&session=first")[0], 200)   # not enrolled
        finally: RW.OSTUDY[0] = ""
        self.assertEqual(self.get("/api/os/state?reader=Reader%20One")[0], 404)                 # normal reviewer: no study routes
        code, _, _ = self.get(f"/api/labels?study={sid}&kind=extent&reviewer=Reader%20Two")
        self.assertEqual(code, 403)                                                              # enrolled + pending: AI extent hidden
        code, _, _ = self.get(f"/api/labels?study={sid}&kind=extent&reviewer=Someone%20Else"); self.assertEqual(code, 200)


class TestReferenceExperimentAndPensieve(unittest.TestCase):
    def test_experiment_record_and_audit_preservation(self):
        B = project(2); st = os.path.join(B, "percival")
        try:
            P = OSM.create(st, B, pool(B), ["Reader One", "Reader Two"], "Dr Test", "pilot", CONF, seed=2, targets={"cSS": 3, "mimic": 3}, repeat_fraction=0.5)
            for it in P["items"]:
                lab = np.asarray(nib.load(os.path.join(B, "review", f"{it['study']}_candidates.nii.gz")).dataobj)
                X = np.asarray(nib.load(os.path.join(B, "review", f"{it['study']}_candidates_extent.nii.gz")).dataobj) == it["cand_id"]
                a = np.flatnonzero(X.ravel(order="F")); b = np.flatnonzero(ndi.binary_erosion(X, iterations=1).ravel(order="F")) if ndi.binary_erosion(X).any() else a
                OSM.save_version(st, B, P["id"], "Reader One", it["item"], "first", a, lab.shape, lab, (1.0, 1.0, 2.0), "core")
                OSM.save_version(st, B, P["id"], "Reader Two", it["item"], "first", b, lab.shape, lab, (1.0, 1.0, 2.0), "core")
            R = ORX.run(st, B, P["id"], n_boot=200)
            C = R["results"]["classes"]; self.assertTrue(C)
            for cls, c in C.items():
                self.assertIn("fixed_5mm", c["strategies"]); self.assertIn("geo_5mm", c["strategies"])
                self.assertIsNotNone(c["readers_dice"]["estimate"])
                self.assertGreater(c["strategies"]["fixed_5mm"]["dice_vs_readers"]["estimate"], c["strategies"]["fixed_0mm"]["dice_vs_readers"]["estimate"])
            self.assertIn("sample_size_reestimate", R["results"]); self.assertEqual(R["production_rule"]["grow_mm"], RF.GROW_MM)
            p = os.path.join(st, "experiments", f"{R['id']}.json"); self.assertTrue(os.path.exists(p))
            R2 = ORX.run(st, B, P["id"], n_boot=50); self.assertNotEqual(R2["id"], R["id"]); self.assertTrue(os.path.exists(p))   # never overwritten
            import pensieve_register_audit as PRA
            res = tempfile.mkdtemp(prefix="os_audit_"); json.dump(dict(x=1), open(os.path.join(res, "audit_results.json"), "w"))
            ap, ix = PRA.register(B, res, "segmentation_geometry_2026_12_01", "Segmentation geometry audit", "b2cd6c2",
                                  [dict(id="F1", summary="5 mm has no documented basis", status="accepted")], "accepted by the user")
            with self.assertRaises(SystemExit): PRA.register(B, res, "segmentation_geometry_2026_12_01", "again", "x", [])
            from uengine import pensieve_index as PI
            con = sqlite3.connect(PI.path(B)); kinds = dict(con.execute("SELECT kind, COUNT(*) FROM experiments GROUP BY kind").fetchall()); con.close()
            self.assertIn("audit", kinds); self.assertIn("outline_reference", kinds)
            self.assertEqual(json.load(open(ap))["files_sha256"]["audit_results.json"][:8], __import__("hashlib").sha256(open(os.path.join(res, "audit_results.json"), "rb").read()).hexdigest()[:8])
            shutil.rmtree(res, ignore_errors=True)
        finally: shutil.rmtree(B, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
