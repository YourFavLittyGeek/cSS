"""Research 3-D tracker (three equal planes) + the synchronized four-view reviewer endpoints (2026-12-01). SYNTHETIC only; isolated.
The equivariance tests are the acceptance criteria for "all three planes are equal views of one volume"."""
import os as _o, sys as _s; _s.path.insert(0, _o.path.dirname(_o.path.abspath(__file__))); import _isolation; _isolation.activate()  # Phase 0: test isolation (must stay first)
import hashlib
import json
import os
import shutil
import sys
import tempfile
import threading
import unittest
import urllib.request

import nibabel as nib
import numpy as np
from scipy import ndimage as ndi

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
for p in (os.path.join(ROOT, "unified_engine"), os.path.join(ROOT, "scripts")):
    if p not in sys.path: sys.path.insert(0, p)
from uengine.imaging import track3d as T3, track3d_phantoms as PH, seg_metrics as SM   # noqa: E402


def mask(D, r):
    m = np.zeros(D["shape"], bool); m[tuple(r["idx"][r["prob"] >= 0.5].T)] = True; return m | (D["cand"] > 0)


def patient(D, planes=T3.PLANES):
    return PH.to_patient_mask(mask(D, T3.track_candidate(D, 1, planes)), D["A"])


class TestEqualPlanes(unittest.TestCase):
    def test_axis_relabelling_gives_the_same_lesion(self):
        for vox in ((0.7, 0.7, 0.7), (0.86, 0.86, 2.0)):
            P0 = patient(PH.phantom(vox=vox))
            for perm in ((2, 0, 1), (1, 2, 0), (0, 2, 1)):
                self.assertGreaterEqual(PH.dice(P0, patient(PH.phantom(vox=vox, perm=perm))), 0.98, (vox, perm))   # no plane is privileged

    def test_rotated_acquisition_gives_the_same_lesion(self):
        """an oblique acquisition of the same object: accuracy does not depend on the orientation, and the agreement between acquisitions is
        close to the ceiling set by discretising the truth itself on the two grids"""
        D0 = PH.phantom(vox=(0.7, 0.7, 0.7)); a0 = SM.overlap(D0["truth"], mask(D0, T3.track_candidate(D0, 1)), D0["vox"])["dice"]; P0 = patient(D0)
        T0 = PH.to_patient_mask(D0["truth"], D0["A"])
        acc = []
        for rot in ((10, 0, 0), (0, 20, 0), (15, 10, 25)):
            D1 = PH.phantom(vox=(0.7, 0.7, 0.7), rot_deg=rot); a1 = SM.overlap(D1["truth"], mask(D1, T3.track_candidate(D1, 1)), D1["vox"])["dice"]; acc.append(a1)
            self.assertLess(abs(a1 - a0), 0.08, rot)               # measured limitation: resampling an oblique grid costs ~0.04-0.08 Dice
            ceiling = PH.dice(T0, PH.to_patient_mask(D1["truth"], D1["A"])); self.assertGreaterEqual(PH.dice(P0, patient(D1)), ceiling - 0.06, rot)
        self.assertLess(max(acc) - min(acc), 0.05)                 # no oblique orientation is favoured

    def test_no_double_counting(self):
        rng = np.random.default_rng(1); E = {p: rng.random((5, 5, 5)) for p in T3.PLANES}; W = {p: rng.random((5, 5, 5)) + 0.1 for p in T3.PLANES}
        e1, u1 = T3.fuse(E, W)
        E2 = dict(E, axial2=E["axial"]); W2 = dict(W, axial2=W["axial"] / 2); W2["axial"] = W["axial"] / 2
        e2, u2 = T3.fuse(E2, W2); self.assertLess(np.abs(e1 - e2).max(), 1e-9); self.assertLess(np.abs(u1 - u2).max(), 1e-9)
        same = {p: E["axial"] for p in T3.PLANES}; e3, u3 = T3.fuse(same, W)
        self.assertLess(np.abs(e3 - E["axial"]).max(), 1e-9); self.assertLess(u3.max(), 1e-9)       # three identical views = ONE observation

    def test_plane_dropout_is_graceful_and_not_all_planes_required(self):
        D = PH.phantom(vox=(0.86, 0.86, 2.0)); core = SM.overlap(D["truth"], D["cand"] > 0, D["vox"])["dice"]
        for planes in (("axial",), ("coronal",), ("axial", "coronal")):
            self.assertGreater(SM.overlap(D["truth"], mask(D, T3.track_candidate(D, 1, planes)), D["vox"])["dice"], core, planes)

    def test_plane_resolution_follows_the_affine(self):
        r = T3.plane_resolution(np.diag([0.5, 0.5, 2.0])); self.assertEqual(r["axial"], 0.5); self.assertEqual(r["coronal"], 2.0); self.assertEqual(r["sagittal"], 2.0)


class TestReconstruction(unittest.TestCase):
    def test_better_than_the_core_and_connections_flagged(self):
        for kw in (dict(), dict(rot_deg=(20, 0, 15)), dict(thick=3.0)):
            D = PH.phantom(**kw)
            self.assertGreater(SM.overlap(D["truth"], mask(D, T3.track_candidate(D, 1)), D["vox"])["dice"], SM.overlap(D["truth"], D["cand"] > 0, D["vox"])["dice"] + 0.05, kw)
        r = T3.track_candidate(PH.phantom(vessel_gap=0.0), 1); self.assertTrue(r["summary"]["flags"])                 # touching vessel: flagged, not cut
        r = T3.track_candidate(PH.phantom(vessel_gap=2.0), 1); self.assertFalse(any(f["kind"] == "vessel_bridge" for f in r["summary"]["flags"]))
        s = r["summary"]; self.assertGreater(s["trajectory"]["length_mm"], 15); self.assertTrue(s["trajectory"]["thickness_mm"])
        self.assertEqual(set(s["plane_weight_mean"]), set(T3.PLANES))

    def test_study_outputs_are_new_versioned_files_and_never_touch_the_detector(self):
        from uengine.imaging import synthetic_images as SI
        B = tempfile.mkdtemp(prefix="t3d_")
        try:
            SI.write_study(B, "SYN01"); C = nib.load(os.path.join(B, "review", "SYN01_candidates.nii.gz")); lab = np.asarray(C.dataobj)
            os.makedirs(os.path.join(B, "work"), exist_ok=True)
            nib.save(nib.Nifti1Image(ndi.binary_dilation(lab > 0, iterations=2).astype(np.uint8), C.affine), os.path.join(B, "work", "SYN01_dark.nii.gz"))
            sh = {f: hashlib.sha256(open(os.path.join(B, f), "rb").read()).hexdigest() for f in ("review/SYN01_candidates.nii.gz", "work/SYN01_dark.nii.gz", "data/SYN01_swi.nii")}
            rec = T3.run(B, "SYN01")
            for f, h in sh.items(): self.assertEqual(hashlib.sha256(open(os.path.join(B, f), "rb").read()).hexdigest(), h, f)
            for suf in ("", "_prob", "_class"): self.assertTrue(os.path.exists(os.path.join(B, "review", f"SYN01_track3d{suf}.nii.gz")))
            L = np.asarray(nib.load(os.path.join(B, "review", "SYN01_track3d.nii.gz")).dataobj)
            self.assertTrue(((L == lab) | (lab == 0)).all())                                           # every ridge core kept as it is
            self.assertTrue(T3.current(B, "SYN01")); self.assertEqual(rec["version"], T3.VERSION)
            open(os.path.join(B, "work", "SYN01_dark.nii.gz"), "ab").write(b"\0")
            self.assertIsNone(T3.current(B, "SYN01"))                                                  # stale outputs are never shown
        finally: shutil.rmtree(B, ignore_errors=True)


class TestFourViewReviewer(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from uengine.imaging import synthetic_images as SI
        cls.B = tempfile.mkdtemp(prefix="t3d_rw_"); SI.write_study(cls.B, "SYN01")
        C = nib.load(os.path.join(cls.B, "review", "SYN01_candidates.nii.gz")); lab = np.asarray(C.dataobj)
        os.makedirs(os.path.join(cls.B, "work"), exist_ok=True)
        nib.save(nib.Nifti1Image(ndi.binary_dilation(lab > 0, iterations=2).astype(np.uint8), C.affine), os.path.join(cls.B, "work", "SYN01_dark.nii.gz"))
        import pandas as pd
        cp = os.path.join(cls.B, "review", "SYN01_candidates.csv"); df = pd.read_csv(cp)       # the reviewer's table needs hemisphere / region
        df["hemi"] = np.where(df.vox_i < lab.shape[0] // 2, "R", "L"); df["region"] = "synthetic"; df.to_csv(cp, index=False)
        import review_web as RW
        cls.RW = RW; cls.saved = (RW.B, list(RW.IDS), dict(RW.STUDIES)); RW.B = cls.B; RW.IDS[:] = ["SYN01"]; RW.STUDIES.clear()
        from http.server import ThreadingHTTPServer
        cls.srv = ThreadingHTTPServer(("127.0.0.1", 0), RW.H); cls.port = cls.srv.server_address[1]; threading.Thread(target=cls.srv.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown(); RW = cls.RW; RW.B, ids, st = cls.saved; RW.IDS[:] = ids; RW.STUDIES.clear(); RW.STUDIES.update(st); shutil.rmtree(cls.B, ignore_errors=True)

    def get(self, path):
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{self.port}{path}") as r: return r.status, r.read()
        except urllib.error.HTTPError as e: return e.code, e.read()

    def test_page_blind_refusal_and_meshes(self):
        c, b = self.get("/review4?study=SYN01"); self.assertEqual(c, 200); self.assertIn(b"Synchronized 3-D lesion review", b)
        c, b = self.get("/api/meta?study=SYN01&reviewer=Dr%20Blind"); M = json.loads(b); self.assertTrue(M["blind"])
        cid = M["cands"][0]["id"]
        self.assertEqual(self.get(f"/api/track3d?study=SYN01&cand={cid}&reviewer=Dr%20Blind")[0], 403)          # AI 3-D layer: not in the blind read
        c, b = self.get(f"/api/mesh?study=SYN01&cand={cid}&reviewer=Dr%20Blind&layers=core,extent,track3d"); m = json.loads(b)
        self.assertEqual(c, 200); self.assertIn("core", m["layers"]); self.assertNotIn("track3d", m["layers"])
        self.assertEqual(len(m["affine"]), 4); self.assertTrue(m["layers"]["core"]["f"])
        S = self.RW.study("SYN01"); true_id = int(S.df.cand_id.iloc[0]); t = self.RW.track3d_cand(S, true_id)    # the open read computes it in memory
        self.assertEqual(t["version"], T3.VERSION); self.assertIn("summary", t)
        self.assertFalse(any(f.startswith("SYN01_track3d") for f in os.listdir(os.path.join(self.B, "review"))))   # the reviewer writes no tracker files


if __name__ == "__main__":
    unittest.main()
