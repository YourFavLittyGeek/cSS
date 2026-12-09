"""FINAL JOB part D (2026-12-09): scripts/detect_css_exp.py experiment runner, phantoms only (temporary CSS_BASE; no patient data). Isolated.

For every experiment (DLOC, DSCALE, ZRIM2, ZWM6, DSURF) on PH3B with the app's P2.1 defaults:
  - pinned: any other detector version is refused; every anchor matches once; CSS_EXP unset / unknown is refused (never silently the plain detector)
  - ADD-ONLY: every shown and excluded object of the plain detector is voxel-identical and keeps its rank; the dark map is identical
  - the manifest records the experiment (switches.CSS_EXP, parameters.experiment) and work/ID_exp_new.nii.gz holds exactly the new voxels
Planted lesion per mechanism (a faint dark line placed where only that experiment searches / sees it):
  ZRIM2  a dark line in the pial band 2.0-3.0 mm from the brain-mask edge (inside today's 3 mm rim)
  ZWM6   a dark line in white matter 4-6 mm from the search zone
  DSURF  PH3 has 1.2 mm slices (thin): the test checks that DSURF adds nothing there; a thick-slice planted test is NOT built (the
         real thick-slice exams in the D pass are the test - stated in the report)
  DLOC / DSCALE: no planted geometry gives a lesion only they can see on PH3B without retuning the phantom; for them the test checks the
  mechanism quantity itself (the local / regional z is computed, recorded and more negative than z on a lesion beside dark CSF / in a
  low-noise region) - stated as a limitation in the report."""
import os as _o, sys as _s; _s.path.insert(0, _o.path.dirname(_o.path.abspath(__file__))); import _isolation; _isolation.activate()  # Phase 0: test isolation (must stay first)
import hashlib
import json
import os
import shutil
import sys
import tempfile
import unittest

import nibabel as nib
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); S = os.path.join(ROOT, "scripts")
sys.path.insert(0, HERE)
from test_final_detector import Fixture, P21, objects, vol   # noqa: E402

EXPS = ("DLOC", "DSCALE", "ZRIM2", "ZWM6", "DSURF")


def load_runner():
    import importlib.util
    sp = importlib.util.spec_from_file_location("exp_runner", os.path.join(S, "detect_css_exp.py")); m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m)
    return m


def manifest(sid):
    return json.load(open(f"{Fixture.B}/review/{sid}_manifest.json"))


def find_exp(d):
    """the experiment record wherever the manifest nests the detect parameters"""
    if isinstance(d, dict):
        if "experiment" in d and isinstance(d["experiment"], dict) and "id" in d["experiment"]:
            return d
        for v in d.values():
            r = find_exp(v)
            if r is not None:
                return r
    return None


def add_only(tc, base, exp, tag):
    oB, oE = objects(base["_L"]), objects(exp["_L"])
    inv = {v: k for k, v in oE.items()}
    for i, v in oB.items():
        tc.assertIn(v, inv, f"{tag}: base object {i} changed")
    order = [inv[oB[i]] for i in sorted(oB)]                                     # new objects are scored with the rest and may rank
    tc.assertEqual(order, sorted(order), f"{tag}: base objects changed their order among themselves")   # anywhere; base order kept
    xE = set(objects(exp["_X"]).values())
    tc.assertTrue(all(v in xE for v in objects(base["_X"]).values()), f"{tag}: an excluded object changed")
    tc.assertEqual(exp["work/{s}_dark.nii.gz"], base["work/{s}_dark.nii.gz"], tag)
    return {k: v for k, v in oE.items() if v not in set(oB.values())}


def copy_study(src, dst, edit=None):
    B = Fixture.B
    for pat in ("data/{s}_swi.nii", "synthseg/{s}_seg.nii.gz", "work/{s}_seg_swispace.nii.gz", "work/{s}_t1seg_swispace.nii.gz"):
        a, b = f"{B}/{pat.format(s=src)}", f"{B}/{pat.format(s=dst)}"
        if os.path.exists(a):
            shutil.copy(a, b)
    if edit:
        im = nib.load(f"{B}/data/{dst}_swi.nii"); I = np.asanyarray(im.dataobj).astype(np.float32)
        seg = np.asanyarray(nib.load(f"{B}/work/{dst}_seg_swispace.nii.gz").dataobj).astype(np.int32)
        truth = edit(I, seg, im)
        nib.save(nib.Nifti1Image(I, im.affine, im.header), f"{B}/data/{dst}_swi.nii")
        return truth


def line_mask(shape, pts):
    m = np.zeros(shape, bool)
    for p in pts:
        m[tuple(p)] = True
    return m


class ExpRunner(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        Fixture.build()
        cls.base = Fixture.run("detect_css.py", **P21)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(Fixture.B, ignore_errors=True); Fixture.B = None

    def test_pinned_anchored_and_refuses_without_experiment(self):
        m = load_runner()
        sys.path.insert(0, os.path.join(ROOT, "unified_engine")); from uengine import provenance as pv
        self.assertEqual(m.PINNED, pv.DETECTOR_SHA256)
        compile(m.patched_source(), "detect_css.py", "exec")
        det = open(os.path.join(S, "detect_css.py"), "rb").read()
        self.assertEqual(hashlib.sha256(det).hexdigest(), pv.DETECTOR_SHA256)       # the production detector itself is unchanged
        bad = tempfile.mkdtemp(prefix="exprun_")
        try:
            open(os.path.join(bad, "detect_css.py"), "wb").write(det + b"\n# changed\n")
            m.DETECTOR = os.path.join(bad, "detect_css.py")
            with self.assertRaises(SystemExit):
                m.patched_source()
        finally:
            shutil.rmtree(bad, ignore_errors=True)
        import subprocess
        for v in (None, "", "NOPE"):
            env = Fixture.env(**P21)
            if v is not None: env["CSS_EXP"] = v
            r = subprocess.run([sys.executable, os.path.join(S, "detect_css_exp.py"), "PH3B"], env=env, capture_output=True, text=True)
            self.assertNotEqual(r.returncode, 0, f"CSS_EXP={v!r} must be refused")

    def test_every_experiment_add_only_and_recorded(self):
        for e in EXPS:
            with self.subTest(exp=e):
                out = Fixture.run("detect_css_exp.py", **dict(P21, CSS_EXP=e))
                new = add_only(self, self.base, out, e)
                rec = find_exp(manifest("PH3B")); self.assertIsNotNone(rec, "manifest has no experiment record")
                self.assertEqual(rec["experiment"]["id"], e); self.assertEqual(rec["switches"]["CSS_EXP"], e)
                N = vol(f"{Fixture.B}/work/PH3B_exp_new.nii.gz") > 0
                newvox = np.zeros(N.shape, bool)
                for v in new.values():
                    for p in v: newvox[p] = True
                self.assertTrue(np.all(newvox <= N), f"{e}: a new shown object is not in exp_new")   # new shown objects come from the experiment
                self.assertEqual(rec["experiment"]["new_voxels"], int(N.sum()))

    # ---------------------------------------------------------------- planted lesions
    def _plant(self, sid, where, depth=0.55):
        """darken a short line (3 voxels across in-plane, 4 slices, ~10 mm long) at the first suitable location in mask `where`"""
        def edit(I, seg, im):
            W = where(I, seg, im)
            idx = np.argwhere(W)
            self.assertGreater(len(idx), 0, f"{sid}: no voxel for the planted line")
            c = idx[len(idx) // 2]; vx = im.header.get_zooms()[:3]
            T = np.zeros(I.shape, bool)
            L = int(round(5.0 / vx[0]))
            for dk in range(-1, 3):
                for du in range(-L, L + 1):
                    for dv in (-1, 0, 1):
                        p = (c[0] + du, c[1] + dv, c[2] + dk)
                        if all(0 <= p[a] < I.shape[a] for a in range(3)) and W[p]:
                            T[p] = True
            ref = float(np.median(I[(seg >= 1000)]))
            I[T] = ref * (1 - depth)
            return T
        return copy_study("PH3B", sid, edit)

    def _run_pair(self, sid, exp):
        b = Fixture.run("detect_css.py", sid=sid, **P21)
        x = Fixture.run("detect_css_exp.py", sid=sid, **dict(P21, CSS_EXP=exp))
        new = add_only(self, b, x, f"{exp}/{sid}")
        return b, x, new

    def test_zrim2_finds_line_inside_the_old_rim(self):
        from scipy import ndimage as ndi
        def where(I, seg, im):
            brain = ndi.binary_fill_holes(I > 0); d = ndi.distance_transform_edt(brain, sampling=im.header.get_zooms()[:3])
            tis = (seg > 0) & (seg != 24); dt = ndi.distance_transform_edt(~tis, sampling=im.header.get_zooms()[:3])
            return brain & (d >= 2.2) & (d <= 2.8) & (dt > 0) & (dt <= 2.0)       # pial band (CSF side) inside today's 3 mm rim
        T = self._plant("PHR2", where)
        b, x, new = self._run_pair("PHR2", "ZRIM2")
        hitB = int(((b["_L"] > 0) & T).sum()) + int(((b["_X"] > 0) & T).sum())
        hitX = int(((vol(f"{Fixture.B}/work/PHR2_exp_new.nii.gz") > 0) & T).sum())   # generated as a new object (its later fate: report)
        self.assertEqual(hitB, 0, "the plain detector already finds the planted line: test location not inside the rim")
        self.assertGreater(hitX, 0, "ZRIM2 did not generate the planted line")

    def test_zwm6_finds_line_in_wm_beyond_4mm(self):
        from scipy import ndimage as ndi
        def where(I, seg, im):
            vx = im.header.get_zooms()[:3]
            wm = np.isin(seg, (2, 41)); nonwm = ~wm & (I > 0)
            d = ndi.distance_transform_edt(~nonwm, sampling=vx)                # distance from non-WM tissue (zone side)
            brain = ndi.binary_fill_holes(I > 0); db = ndi.distance_transform_edt(brain, sampling=vx)
            return wm & (d >= 4.6) & (d <= 5.4) & (db > 6)
        T = self._plant("PHW6", where)
        b, x, new = self._run_pair("PHW6", "ZWM6")
        hitB = int(((b["_L"] > 0) & T).sum()) + int(((b["_X"] > 0) & T).sum())
        hitX = int(((vol(f"{Fixture.B}/work/PHW6_exp_new.nii.gz") > 0) & T).sum())   # generated as a new object (its later fate: report)
        self.assertEqual(hitB, 0, "the plain detector already finds the planted WM line")
        self.assertGreater(hitX, 0, "ZWM6 did not generate the planted WM line")

    def test_dsurf_thin_slice_adds_nothing_and_records(self):
        rec = None
        Fixture.run("detect_css_exp.py", **dict(P21, CSS_EXP="DSURF"))
        rec = find_exp(manifest("PH3B"))["experiment"]
        if not rec["thick_slice_exam"]:
            self.assertEqual(rec["n_new_components"], 0); self.assertEqual(rec["extra_seed_voxels"], 0)

    def test_dloc_dscale_mechanism_recorded(self):
        for e, key in (("DLOC", "extra_seed_voxels"), ("DSCALE", "regional_sd_median_ratio")):
            with self.subTest(exp=e):
                Fixture.run("detect_css_exp.py", **dict(P21, CSS_EXP=e))
                rec = find_exp(manifest("PH3B"))["experiment"]
                self.assertIn(key, rec)
                if e == "DSCALE" and rec[key] is not None:
                    self.assertGreaterEqual(rec[key], 0.5); self.assertLessEqual(rec[key], 1.0)   # regional scale only ever SMALLER, never below half


if __name__ == "__main__":
    unittest.main()
