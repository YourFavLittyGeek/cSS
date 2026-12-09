"""FINAL JOB (2026-12-09) detector side, phantoms only (temporary CSS_BASE; no patient data). Isolated.

M2  scripts/detect_css_measure.py: the in-memory dump runner refuses any other detector version, every anchor matches once, and with the
    app's P2.1 defaults its lists, label volumes, dark map, dropped list and generation record are byte-identical to detect_css.py; the
    dump (work/ID_m2maps.npz) holds the z map the detector used (z < -2 exactly where generation bit 8 is set).
D1  app pipe_env(): CSS_SOFT_GATES=1 is OPT-IN again ("p24_soft_gates": true adds only it) after the M pass showed it is not add-only on real
    thick-slice data (G0_tiny); "pipeline_defaults": "production" unchanged.
    On PH3B the soft gates are add-only: every shown / excluded object of the P2.1 defaults is voxel-identical and keeps its rank.
D-*  scripts/detect_css_exp.py experiment runner: see tests/test_final_exp.py."""
import os as _o, sys as _s; _s.path.insert(0, _o.path.dirname(_o.path.abspath(__file__))); import _isolation; _isolation.activate()  # Phase 0: test isolation (must stay first)
import csv
import hashlib
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

import nibabel as nib
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); S = os.path.join(ROOT, "scripts")
P21 = dict(CSS_V53="1", CSS_ZONE2="1", CSS_CONF="0", CSS_E12_INPUTS="1", CSS_SOFT_RULES="1", CSS_SOFT_RULES_ORDER="1", CSS_ZONE_WM_MM="4", CSS_SOFT_E1_CORE="1")
FILES = ("review/{s}_candidates.csv", "review/{s}_excluded.csv", "review/{s}_candidates.nii.gz", "review/{s}_excluded.nii.gz",
         "work/{s}_dark.nii.gz", "work/{s}_dropped.csv", "work/{s}_dropped.nii.gz", "work/{s}_gen.nii.gz")


def md5(p):
    return hashlib.md5(open(p, "rb").read()).hexdigest() if os.path.exists(p) else None


def vol(p):
    return np.asanyarray(nib.load(p).dataobj)


def rows(p):
    with open(p, newline="") as f:
        return list(csv.DictReader(f))


def objects(L):
    return {int(i): frozenset(map(tuple, np.argwhere(L == i).tolist())) for i in np.unique(L) if i > 0}


class Fixture:
    """PH3B (PH3 with white matter 1.1 x cortex, as on real SWI; tests/test_p21_detector.py) in a temporary project"""
    B = None

    @classmethod
    def build(cls):
        if cls.B:
            return cls.B
        cls.B = tempfile.mkdtemp(prefix="finaldet_")
        for d in ("data", "work", "review", "synthseg", "logs", "fs"):
            os.makedirs(os.path.join(cls.B, d), exist_ok=True)
        with open(os.path.join(cls.B, "fs", "FreeSurferColorLUT.txt"), "w") as f:
            f.write("0 Unknown 0 0 0 0\n2 Left-Cerebral-White-Matter 245 245 245 0\n8 Left-Cerebellum-Cortex 230 148 34 0\n24 CSF 60 60 60 0\n"
                    "41 Right-Cerebral-White-Matter 245 245 245 0\n47 Right-Cerebellum-Cortex 230 148 34 0\n"
                    "1022 ctx-lh-postcentral 220 20 20 0\n1028 ctx-lh-superiorfrontal 20 220 160 0\n2022 ctx-rh-postcentral 220 20 20 0\n"
                    "2028 ctx-rh-superiorfrontal 20 220 160 0\n")
        env = cls.env()
        run = lambda *a: subprocess.run([sys.executable, *a], env=env, check=True, capture_output=True)  # noqa: E731
        run(os.path.join(HERE, "phantom_v4.py"), "PH3", "1"); run(os.path.join(S, "align_seg.py"), "PH3")
        im = nib.load(f"{cls.B}/data/PH3_swi.nii"); I = np.asanyarray(im.dataobj).astype(np.float32)
        sg = np.asanyarray(nib.load(f"{cls.B}/synthseg/PH3_seg.nii.gz").dataobj).astype(np.int32)
        I[np.isin(sg, (2, 41))] *= 231.0 / 180.0
        nib.save(nib.Nifti1Image(I, im.affine), f"{cls.B}/data/PH3B_swi.nii"); shutil.copy(f"{cls.B}/synthseg/PH3_seg.nii.gz", f"{cls.B}/synthseg/PH3B_seg.nii.gz")
        run(os.path.join(S, "align_seg.py"), "PH3B")
        shutil.copy(f"{cls.B}/work/PH3B_seg_swispace.nii.gz", f"{cls.B}/work/PH3B_t1seg_swispace.nii.gz")
        shutil.copy(f"{cls.B}/work/PH3_truth.nii.gz", f"{cls.B}/work/PH3B_truth.nii.gz")
        return cls.B

    @classmethod
    def env(cls, **flags):
        env = {k: v for k, v in os.environ.items() if not k.startswith("CSS_")}
        env.update(CSS_BASE=cls.B, FREESURFER_HOME=os.path.join(cls.B, "fs"), PYTHONWARNINGS="ignore", PYTHONDONTWRITEBYTECODE="1", **flags)
        return env

    @classmethod
    def run(cls, script, sid="PH3B", **flags):
        r = subprocess.run([sys.executable, os.path.join(S, script), sid], env=cls.env(**flags), capture_output=True, text=True)
        assert r.returncode == 0, r.stdout[-800:] + r.stderr[-800:]
        out = {k: md5(f"{cls.B}/{k.format(s=sid)}") for k in FILES}
        out["_L"] = vol(f"{cls.B}/review/{sid}_candidates.nii.gz").astype(int); out["_X"] = vol(f"{cls.B}/review/{sid}_excluded.nii.gz").astype(int)
        out["_cand"] = rows(f"{cls.B}/review/{sid}_candidates.csv")
        out["_gen"] = vol(f"{cls.B}/work/{sid}_gen.nii.gz").astype(np.uint8)
        npz = f"{cls.B}/work/{sid}_m2maps.npz"
        if os.path.exists(npz):
            out["_npz"] = dict(np.load(npz)); os.remove(npz)
        return out


class FinalDetector(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        Fixture.build()
        cls.base = Fixture.run("detect_css.py", **P21)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(Fixture.B, ignore_errors=True); Fixture.B = None

    def test_measure_runner_pinned_and_anchored(self):
        import importlib.util
        sp = importlib.util.spec_from_file_location("m_runner", os.path.join(S, "detect_css_measure.py")); m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m)
        sys.path.insert(0, os.path.join(ROOT, "unified_engine")); from uengine import provenance as pv
        det = open(os.path.join(S, "detect_css.py"), "rb").read()
        self.assertEqual(hashlib.sha256(det).hexdigest(), pv.DETECTOR_SHA256); self.assertEqual(m.PINNED, pv.DETECTOR_SHA256)
        compile(m.patched_source(), "detect_css.py", "exec")
        bad = tempfile.mkdtemp(prefix="mrun_")
        try:
            open(os.path.join(bad, "detect_css.py"), "wb").write(det + b"\n# changed\n")
            m.DETECTOR = os.path.join(bad, "detect_css.py")
            with self.assertRaises(SystemExit):
                m.patched_source()                                           # any other detector version is refused
        finally:
            shutil.rmtree(bad, ignore_errors=True)

    def test_measure_runner_byte_identical_and_dump_consistent(self):
        meas = Fixture.run("detect_css_measure.py", **P21)
        for k in FILES:
            self.assertEqual(meas[k], self.base[k], k)                         # off = byte-identical: the dump changes nothing
        self.assertIn("_npz", meas)
        z = meas["_npz"]["z"].astype(np.float32); G = meas["_gen"]
        brain = (meas["_npz"]["masks"] & 1) > 0
        diff = ((G & 8) > 0) != (brain & (z < -2.0))                           # bit 8 = brain & z < Z_LOW: the dump is the detector's own z
        self.assertTrue(np.all(np.abs(z[diff] + 2.0) < 0.01), "z differs beyond float16 rounding")   # z is stored as float16 (~0.002 at |z| = 2)
        self.assertEqual(int(meas["_npz"]["scalars"][8]), 4)                   # zone_wm_mm recorded
        np.testing.assert_array_equal(((G & 1) > 0), (meas["_npz"]["masks"] & 16) > 0)   # generation zone = zone_gen

    def test_d1_soft_gates_add_only(self):
        d1 = Fixture.run("detect_css.py", **dict(P21, CSS_SOFT_GATES="1"))
        oB, oD = objects(self.base["_L"]), objects(d1["_L"])
        inv = {v: k for k, v in oD.items()}
        for i, v in oB.items():
            self.assertIn(v, inv, f"base object {i} changed under soft gates")
            self.assertEqual(inv[v], i, "base object rank changed")            # soft-gate objects are appended last
        xB, xD = objects(self.base["_X"]), set(objects(d1["_X"]).values())
        self.assertTrue(all(v in xD for v in xB.values()))
        self.assertEqual(d1["work/{s}_dark.nii.gz"], self.base["work/{s}_dark.nii.gz"])

    def test_d1_pipe_env_default_and_rollback(self):
        src = open(os.path.join(ROOT, "app", "css_app.py")).read()
        ns = {}
        exec(compile(src[src.index("PIPE_ENV_PRODUCTION = dict("):src.index("# ------------------------------------------------------------------ persistence")], "css_app", "exec"), ns)
        # M pass finding (real data, Study-058): soft gates are NOT add-only (G0_tiny hard-drops shown < 5-voxel objects) -> opt-in again
        off = ns["pipe_env"]({})
        self.assertNotIn("CSS_SOFT_GATES", off); self.assertFalse(ns["P24_SOFT_GATES"])
        d = ns["pipe_env"]({"p24_soft_gates": True})
        self.assertEqual(d, dict(off, CSS_SOFT_GATES="1"))                                 # opt-in adds only this switch
        self.assertEqual(ns["pipe_env"]({"p24_soft_gates": False}), off)
        self.assertEqual(ns["pipe_env"]({"p24_soft_gates": "yes"}), off)                   # only a real True switches it on
        self.assertEqual(ns["pipe_env"]({"pipeline_defaults": "production"}), dict(CSS_V53="1", CSS_ZONE2="1", CSS_CONF="1", NOVIEW="1"))
        self.assertEqual((d["CSS_ZONE_WM_MM"], d.get("CSS_SOFT_E1_CORE")), ("4", "1"))     # P2.1 decisions kept


if __name__ == "__main__":
    unittest.main()
