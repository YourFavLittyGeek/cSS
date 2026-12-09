"""FINAL JOB follow-up (owner 2026-12-09): the G0V gate experiment of scripts/detect_css_exp.py, phantoms only (temporary CSS_BASE). Isolated.

G0V = soft gates on (CSS_SOFT_GATES=1) with the G0_tiny hard drop (< 5 voxels) applied only when the object also fails the G1 volume gate.
  - refused without CSS_SOFT_GATES=1; the production detector file is unchanged (pinned hash)
  - thin slices (PH3B, 0.8 x 0.8 x 1.2 mm: every < 5-voxel object is below 25 mm3): G0V output is byte-identical to D1, nothing kept by the rule
  - thick slices (PHTK = PH3B on a 1.2 x 1.2 x 6 mm grid, the Study-058 geometry): D1 loses BASE objects to G0_tiny (the D1 finding);
    G0V keeps every BASE shown object voxel-identical and in the same order, keeps every D1 shown object, drops as G0_tiny only objects
    below the mm3 gate, and records the voxel count of each object the rule kept."""
import os as _o, sys as _s; _s.path.insert(0, _o.path.dirname(_o.path.abspath(__file__))); import _isolation; _isolation.activate()  # Phase 0: test isolation (must stay first)
import csv
import hashlib
import json
import os
import shutil
import subprocess
import sys
import unittest

import nibabel as nib
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); S = os.path.join(ROOT, "scripts")
sys.path.insert(0, HERE)
from test_final_detector import Fixture, P21, FILES, objects   # noqa: E402

D1 = dict(P21, CSS_SOFT_GATES="1")
G0V = dict(D1, CSS_EXP="G0V")
MIN_MM3 = 25.0


def dropped(sid):
    return list(csv.DictReader(open(f"{Fixture.B}/work/{sid}_dropped.csv")))


def experiment(sid):
    return json.load(open(f"{Fixture.B}/review/{sid}_manifest.json"))["detect"]["parameters"]["experiment"]


def thick_copy(src, dst):
    """the same arrays on a 1.2 x 1.2 x 6 mm grid (in-plane x 1.5, slices x 5): a 3-voxel object is 25.9 mm3 and passes G1"""
    for pat in ("data/{s}_swi.nii", "synthseg/{s}_seg.nii.gz", "work/{s}_seg_swispace.nii.gz", "work/{s}_t1seg_swispace.nii.gz"):
        a = nib.load(f"{Fixture.B}/{pat.format(s=src)}"); A = a.affine.copy()
        A[:3, 0] *= 1.5; A[:3, 1] *= 1.5; A[:3, 2] *= 5.0
        nib.save(nib.Nifti1Image(np.asanyarray(a.dataobj), A), f"{Fixture.B}/{pat.format(s=dst)}")


class G0VGate(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        Fixture.build()

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(Fixture.B, ignore_errors=True); Fixture.B = None

    def test_refused_without_soft_gates_and_detector_pinned(self):
        r = subprocess.run([sys.executable, os.path.join(S, "detect_css_exp.py"), "PH3B"], env=Fixture.env(**dict(P21, CSS_EXP="G0V")),
                           capture_output=True, text=True)
        self.assertNotEqual(r.returncode, 0, "G0V without CSS_SOFT_GATES=1 must be refused")
        sys.path.insert(0, os.path.join(ROOT, "unified_engine")); from uengine import provenance as pv
        self.assertEqual(hashlib.sha256(open(os.path.join(S, "detect_css.py"), "rb").read()).hexdigest(), pv.DETECTOR_SHA256)

    def test_thin_slices_identical_to_d1(self):
        d1 = Fixture.run("detect_css.py", **D1)
        g = Fixture.run("detect_css_exp.py", **G0V)
        for k in FILES:
            self.assertEqual(g[k], d1[k], f"{k} differs from D1 on thin slices")
        rec = experiment("PH3B")
        self.assertEqual(rec["id"], "G0V"); self.assertEqual(rec["g0v_kept_voxels"], []); self.assertEqual(rec["n_new_components"], 0)

    def test_thick_slices_keep_base_objects(self):
        thick_copy("PH3B", "PHTK")
        base = Fixture.run("detect_css.py", sid="PHTK", **P21)
        d1 = Fixture.run("detect_css.py", sid="PHTK", **D1)
        g = Fixture.run("detect_css_exp.py", sid="PHTK", **G0V)
        rec = experiment("PHTK"); drops = dropped("PHTK")
        oB, oD, oG = objects(base["_L"]), objects(d1["_L"]), objects(g["_L"])
        lost_d1 = [i for i, v in oB.items() if v not in set(oD.values())]
        self.assertGreater(len(lost_d1), 0, "phantom does not reproduce the D1 finding (BASE objects lost to G0_tiny)")
        inv = {v: k for k, v in oG.items()}
        for i, v in oB.items():
            self.assertIn(v, inv, f"BASE object {i} not kept voxel-identical under G0V")
        order = [inv[oB[i]] for i in sorted(oB)]
        self.assertEqual(order, sorted(order), "BASE objects changed their order under G0V")
        self.assertTrue(all(v in inv for v in oD.values()), "a D1 shown object is missing under G0V")
        g0 = [r for r in drops if r["gate_id"] == "G0_tiny"]
        self.assertTrue(all(float(r["volume_mm3"]) < MIN_MM3 for r in g0), "G0V dropped an object that passes the mm3 gate")
        kept = rec["g0v_kept_voxels"]
        self.assertGreater(len(kept), 0); self.assertTrue(all(1 <= n < 5 for n in kept))
        self.assertEqual(g["work/{s}_dark.nii.gz"], base["work/{s}_dark.nii.gz"])


if __name__ == "__main__":
    unittest.main()
