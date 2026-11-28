"""2026-11-28 Stage 1b: the reviewer corrects a candidate's outline -> a reference mask (the lesion border as the reviewer sees it); the full
extent and the ridge core are measured against it (Dice, HD95 - uengine/imaging/seg_metrics.py). Safeguards tested: stored on the detector's
native SWI grid (canonical -> native mapping exact on a flipped grid), one candidate replaced at a time, empty = withdrawn (logged), invalid
input refused, the detector's files and the calls untouched, blinded ids mapped, the summary never becomes a label. Temporary folders only."""
import os as _o, sys as _s; _s.path.insert(0, _o.path.dirname(_o.path.abspath(__file__))); import _isolation; _isolation.activate()  # Phase 0: test isolation (must stay first)
import hashlib
import json
import os
import sys
import tempfile
import unittest
from unittest import mock

import nibabel as nib
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
for p in (os.path.join(ROOT, "scripts"), os.path.join(ROOT, "app"), os.path.join(ROOT, "unified_engine")):
    if p not in sys.path: sys.path.insert(0, p)
H = open(os.path.join(ROOT, "scripts", "review_web.html")).read()


class TestRefMask(unittest.TestCase):
    def setUp(self):
        import review_web as RW
        self.RW = RW; self.b = tempfile.mkdtemp(prefix="s1b_"); os.makedirs(os.path.join(self.b, "review"))
        self.pb = mock.patch.object(RW, "B", self.b); self.pb.start()
        sh = (30, 32, 20); aff = np.diag([-0.5, 0.5, 1.0, 1.0]); aff[:3, 3] = [10, -8, -5]          # LAS-like grid: x flipped -> canonical differs
        native = nib.Nifti1Image(np.ones(sh, np.float32), aff)
        core = np.zeros(sh, np.uint16); core[10:14, 10:16, 8:11] = 1; core[20:23, 20:24, 4:6] = 2
        ext = core.copy(); ext[9:16, 9:18, 7:12][ext[9:16, 9:18, 7:12] == 0] = 1                     # extent of 1 larger than its core
        self.cand_path = os.path.join(self.b, "review", "S1_candidates.nii.gz"); nib.save(nib.Nifti1Image(core, aff), self.cand_path)
        st = RW.Study.__new__(RW.Study); st.sid = "S1"; st.native = native; st.can = nib.as_closest_canonical(native)
        st.shape = st.can.shape[:3]; st.vox = [float(v) for v in st.can.header.get_zooms()[:3]]
        st.c2n = np.linalg.inv(native.affine) @ st.can.affine; st.df = pd.DataFrame(dict(cand_id=[1, 2], volume_mm3=[18.0, 6.0]))
        st.lab = st._grid(self.cand_path, order=0).astype(np.uint16)
        ep = os.path.join(self.b, "review", "S1_candidates_extent.nii.gz"); nib.save(nib.Nifti1Image(ext, aff), ep)
        st._ext = st._grid(ep, order=0).astype(np.uint16); st._ext_rec = dict(version="albus-extent/1.0", inputs=dict(cand="abc"), measures={})
        self.st = st; self.ext_can = st._ext

    def tearDown(self): self.pb.stop()

    def flat(self, m): return np.flatnonzero(m.ravel(order="F")).tolist()

    def test_save_metrics_and_native_grid(self):
        st = self.st; h0 = hashlib.md5(open(self.cand_path, "rb").read()).hexdigest()
        r = st.save_ref("Dr A", 1, self.flat(self.ext_can == 1), start="extent")
        self.assertAlmostEqual(r["extent"]["dice"], 1.0); self.assertLess(r["core"]["dice"], 0.9); self.assertEqual(r["extent"]["hd95_mm"], 0.0)
        V = np.asarray(nib.load(st.refpath("Dr A")).dataobj)                                        # native grid, same voxels as the extent file
        E_nat = np.asarray(nib.load(os.path.join(self.b, "review", "S1_candidates_extent.nii.gz")).dataobj)
        self.assertTrue(np.array_equal(V == 1, E_nat == 1)); self.assertEqual(V.shape, st.native.shape)
        refs, met = st.ref_state("Dr A"); self.assertEqual(refs[1], self.flat(self.ext_can == 1)); self.assertAlmostEqual(met[1]["extent"]["dice"], 1.0)
        self.assertEqual(h0, hashlib.md5(open(self.cand_path, "rb").read()).hexdigest())               # detector file unchanged
        self.assertFalse([f for f in os.listdir(os.path.join(self.b, "review")) if "_calls" in f])      # no call file

    def test_replace_one_candidate_and_withdraw(self):
        st = self.st
        st.save_ref("Dr A", 1, self.flat(self.ext_can == 1)); st.save_ref("Dr A", 2, self.flat(st.lab == 2))
        st.save_ref("Dr A", 1, self.flat(st.lab == 1))                                                # redraw 1 = its core
        refs, met = st.ref_state("Dr A"); self.assertEqual(set(refs), {1, 2}); self.assertAlmostEqual(met[1]["core"]["dice"], 1.0)
        st.save_ref("Dr A", 1, [])                                                                     # withdraw
        refs, met = st.ref_state("Dr A"); self.assertEqual(set(refs), {2}); self.assertNotIn(1, met)
        log = [json.loads(l) for l in open(st.reflog("Dr A"))]; self.assertEqual(len(log), 4); self.assertTrue(log[-1]["cleared"])
        self.assertEqual(st.ref_state("Dr B"), ({}, {}))                                               # reviewers are separate

    def test_refused(self):
        st = self.st; n = int(np.prod(st.shape))
        for args in ((99, [1]), (1, [-1]), (1, [n]), (1, "x"), (1, ["a"])):
            with self.assertRaises(self.RW.RB.BlindError): st.save_ref("Dr A", *args)
        self.assertFalse(os.path.exists(st.refpath("Dr A")))

    def test_routes_blinding_and_viewer(self):
        self.assertEqual((self.RW.ROUTES[("POST", "/api/refmask")], self.RW.ROUTES[("GET", "/api/refmask")]), ("write", "redacted"))
        src = open(os.path.join(ROOT, "scripts", "review_web.py")).read()
        self.assertIn('cid = ctx.to_true(d.get("cand_id", 0)); r_ = s.save_ref(rev, cid', src)
        for t in ("function fixStart(", "function fixPaint(", "function fixEnd(", 'api("/api/refmask"', "const RS=showMark?refSet(curId):null", 'fixol:{l:"Correct the outline (reference)…"',
                  'if(FIX&&k==="Enter")fixEnd(true)', 'data-ref="start"'):
            self.assertIn(t, H)


class TestSummary(unittest.TestCase):
    def test_reference_agreement(self):
        import percival_gui as PG
        b = tempfile.mkdtemp(prefix="s1bq_"); os.makedirs(os.path.join(b, "review"))
        rows = [dict(study="S1", reviewer="A", cand_id=1, vs_extent=dict(dice=0.5, hd95_mm=3.0), vs_core=dict(dice=0.4, hd95_mm=4.0)),
                dict(study="S1", reviewer="A", cand_id=1, vs_extent=dict(dice=0.9, hd95_mm=1.0), vs_core=dict(dice=0.5, hd95_mm=2.0)),   # latest wins
                dict(study="S1", reviewer="A", cand_id=2, vs_extent=dict(dice=0.6, hd95_mm=2.0), vs_core=dict(dice=0.7, hd95_mm=1.5)),
                dict(study="S1", reviewer="A", cand_id=3, vs_extent=dict(dice=0.1), vs_core=dict(dice=0.1)), dict(study="S1", reviewer="A", cand_id=3, cleared=True)]
        with open(os.path.join(b, "review", "S1_refmask_by_A.jsonl"), "w") as f: f.write("\n".join(json.dumps(r) for r in rows) + "\n")
        with mock.patch.object(PG, "B", return_value=b): R = PG.reference_agreement()
        self.assertEqual((R["n"], R["paired"], R["extent_better"], R["core_better"]), (2, 2, 1, 1))
        self.assertEqual(R["extent_dice"]["median"], 0.75); self.assertEqual(R["core_hd95_mm"]["median"], 1.75)
        J = open(os.path.join(ROOT, "app", "percival_view.js")).read(); self.assertIn("${pvRefAgree(Q.reference)}", J)


if __name__ == "__main__":
    unittest.main()
