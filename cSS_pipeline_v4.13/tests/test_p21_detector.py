"""P2.1 owner decisions on phantoms (temporary CSS_BASE; no patient data). Isolated.

CSS_ZONE_WM_MM  off (unset / "0"): lists, label volumes and manifest keys as without the switch (no "p21" block).
                on (4): the generation zone (work/ID_gen.nii.gz bit 1) contains the production zone and adds only white-matter /
                deep-nucleus voxels within 4 mm of it; the dark map used for outlines (work/ID_dark.nii.gz) is byte-identical; the
                6 phantom lesions are still shown on PH3B (PH3 with WM brighter than cortex, as on real SWI); the manifest records it.
CSS_SOFT_E1_CORE (with CSS_SOFT_RULES=1): on PH4C (PH4 with the cerebellar line relabelled CSF, so E1 fires from proximity but
                no voxel sits on an infratentorial label) the E1 object becomes soft (shown, flagged E1, ranked after the unflagged
                objects); on PH4 (the line on cerebellum labels, core >= 50 %) it stays hard. Without CSS_SOFT_RULES it has no effect.
app pipe_env()  new defaults carry CSS_ZONE_WM_MM=4; "p21_zone_wm": false removes only it; "p21_soft_e1_core" overrides the
                adopt / skip constant; "pipeline_defaults": "production" is unchanged."""
import os as _o, sys as _s; _s.path.insert(0, _o.path.dirname(_o.path.abspath(__file__))); import _isolation; _isolation.activate()  # Phase 0: test isolation (must stay first)
import csv
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

import nibabel as nib
import numpy as np
from scipy import ndimage as ndi

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); S = os.path.join(ROOT, "scripts")
PROD = dict(CSS_V53="1", CSS_ZONE2="1", CSS_CONF="1")
SOFT = dict(PROD, CSS_SOFT_RULES="1", CSS_SOFT_RULES_ORDER="1")
WM_DEEP = None


def md5(p):
    return hashlib.md5(open(p, "rb").read()).hexdigest()


def rows(p):
    with open(p, newline="") as f:
        return list(csv.DictReader(f))


def vol(p):
    return np.asanyarray(nib.load(p).dataobj)


class P21Detector(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        global WM_DEEP
        cls.B = tempfile.mkdtemp(prefix="p21det_")
        for d in ("data", "work", "review", "synthseg", "logs", "fs"):
            os.makedirs(os.path.join(cls.B, d), exist_ok=True)
        with open(os.path.join(cls.B, "fs", "FreeSurferColorLUT.txt"), "w") as f:      # never the real FreeSurfer LUT (as run_tests.sh)
            f.write("0 Unknown 0 0 0 0\n2 Left-Cerebral-White-Matter 245 245 245 0\n8 Left-Cerebellum-Cortex 230 148 34 0\n24 CSF 60 60 60 0\n"
                    "41 Right-Cerebral-White-Matter 245 245 245 0\n47 Right-Cerebellum-Cortex 230 148 34 0\n"
                    "1022 ctx-lh-postcentral 220 20 20 0\n1028 ctx-lh-superiorfrontal 20 220 160 0\n2022 ctx-rh-postcentral 220 20 20 0\n"
                    "2028 ctx-rh-superiorfrontal 20 220 160 0\n")
        env = cls.env()
        run = lambda *a: subprocess.run([sys.executable, *a], env=env, check=True, capture_output=True)  # noqa: E731
        run(os.path.join(HERE, "phantom_v4.py"), "PH3", "1"); run(os.path.join(S, "align_seg.py"), "PH3")
        shutil.copy(f"{cls.B}/work/PH3_seg_swispace.nii.gz", f"{cls.B}/work/PH3_t1seg_swispace.nii.gz")
        # PH3B: PH3 with white matter 1.1 x cortex intensity, as on real SWI (8 real exams: WM / cortex median 1.04-1.14, median 1.10;
        # PH3 has WM 180 < cortex 210, so a 4 mm zone into WM floods the dark WM and merges every lesion - a phantom artifact)
        im = nib.load(f"{cls.B}/data/PH3_swi.nii"); I = np.asanyarray(im.dataobj).astype(np.float32)
        sg = np.asanyarray(nib.load(f"{cls.B}/synthseg/PH3_seg.nii.gz").dataobj).astype(np.int32)
        I[np.isin(sg, (2, 41))] *= 231.0 / 180.0
        nib.save(nib.Nifti1Image(I, im.affine), f"{cls.B}/data/PH3B_swi.nii"); shutil.copy(f"{cls.B}/synthseg/PH3_seg.nii.gz", f"{cls.B}/synthseg/PH3B_seg.nii.gz")
        run(os.path.join(S, "align_seg.py"), "PH3B")
        shutil.copy(f"{cls.B}/work/PH3B_seg_swispace.nii.gz", f"{cls.B}/work/PH3B_t1seg_swispace.nii.gz")
        run(os.path.join(HERE, "phantom_infra.py")); run(os.path.join(S, "align_seg.py"), "PH4")
        shutil.copy(f"{cls.B}/work/PH4_seg_swispace.nii.gz", f"{cls.B}/work/PH4_t1seg_swispace.nii.gz")
        # PH4C: the same image, the cerebellar line relabelled CSF (24) -> E1 fires from proximity, the infratentorial core is 0 %
        img = nib.load(f"{cls.B}/synthseg/PH4_seg.nii.gz"); seg = np.asanyarray(img.dataobj).astype(np.int32)
        line = ndi.binary_dilation(vol(f"{cls.B}/work/PH4_infra_line.nii.gz") > 0)
        seg[line & np.isin(seg, (8, 47))] = 24
        nib.save(nib.Nifti1Image(seg, img.affine), f"{cls.B}/synthseg/PH4C_seg.nii.gz")
        shutil.copy(f"{cls.B}/data/PH4_swi.nii", f"{cls.B}/data/PH4C_swi.nii")
        run(os.path.join(S, "align_seg.py"), "PH4C")
        shutil.copy(f"{cls.B}/work/PH4C_seg_swispace.nii.gz", f"{cls.B}/work/PH4C_t1seg_swispace.nii.gz")
        import ast, re
        src = open(os.path.join(S, "detect_css.py")).read()            # the detector's own WM / DEEP label lists
        WM_DEEP = ast.literal_eval(re.search(r"^WM = (\[.*?\])", src, re.M).group(1)) + ast.literal_eval(re.search(r"^DEEP = (\[.*?\])", src, re.M).group(1))

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.B, ignore_errors=True)

    @classmethod
    def env(cls, **flags):
        env = {k: v for k, v in os.environ.items() if not k.startswith("CSS_")}
        env.update(CSS_BASE=cls.B, FREESURFER_HOME=os.path.join(cls.B, "fs"), PYTHONWARNINGS="ignore", PYTHONDONTWRITEBYTECODE="1", **flags)
        return env

    @classmethod
    def run_det(cls, sid="PH3", **flags):
        r = subprocess.run([sys.executable, os.path.join(S, "detect_css.py"), sid], env=cls.env(**flags), capture_output=True, text=True)
        assert r.returncode == 0, r.stdout[-800:] + r.stderr[-800:]
        out = {k: md5(f"{cls.B}/{k.format(s=sid)}") for k in ("review/{s}_candidates.csv", "review/{s}_excluded.csv", "review/{s}_candidates.nii.gz",
                                                                  "review/{s}_excluded.nii.gz", "work/{s}_dark.nii.gz", "work/{s}_dropped.csv")}
        out["_gen"] = vol(f"{cls.B}/work/{sid}_gen.nii.gz").astype(np.uint8)
        out["_seg"] = vol(f"{cls.B}/work/{sid}_seg_swispace.nii.gz").astype(np.int32)
        out["_man"] = json.load(open(f"{cls.B}/review/{sid}_manifest.json"))["detect"]
        out["_cand"] = rows(f"{cls.B}/review/{sid}_candidates.csv"); out["_excl"] = rows(f"{cls.B}/review/{sid}_excluded.csv")
        out["_L"] = vol(f"{cls.B}/review/{sid}_candidates.nii.gz").astype(int); out["_X"] = vol(f"{cls.B}/review/{sid}_excluded.nii.gz").astype(int)
        return out

    def known(self, sid):
        r = subprocess.run([sys.executable, os.path.join(S, "check_known.py"), sid, "--old", f"{self.B}/work/PH3_truth.nii.gz", "--ids", "1,2,3,4,5,6"],
                           env=self.env(), capture_output=True, text=True)
        return r.stdout

    def test_zone_off_identical(self):
        base = self.run_det(**PROD)
        for extra in (dict(CSS_ZONE_WM_MM=""), dict(CSS_ZONE_WM_MM="0"), dict(CSS_SOFT_E1_CORE="1")):   # E1 core needs CSS_SOFT_RULES
            got = self.run_det(**PROD, **extra)
            for k, v in base.items():
                if not k.startswith("_"):
                    self.assertEqual(got[k], v, f"{k} differs with {extra}")
            self.assertNotIn("p21", got["_man"]); self.assertEqual(got["_man"].get("detector_version"), base["_man"].get("detector_version"))

    def test_zone_on(self):
        off = self.run_det("PH3B", **PROD)
        on = self.run_det("PH3B", **PROD, CSS_ZONE_WM_MM="4")
        z0, z1 = (off["_gen"] & 1) > 0, (on["_gen"] & 1) > 0
        self.assertTrue((z0 <= z1).all(), "the generation zone must contain the production zone")
        add = z1 & ~z0
        self.assertGreater(int(add.sum()), 0)
        self.assertTrue(np.isin(on["_seg"][add], WM_DEEP).all(), "added zone voxels must carry WM / deep-nucleus labels")
        vox = np.array(nib.load(f"{self.B}/data/PH3B_swi.nii").header.get_zooms()[:3], float)
        d = ndi.distance_transform_edt(~z0, sampling=vox)
        self.assertLessEqual(float(d[add].max()), 4.0 + 1e-6)
        self.assertEqual(on["work/{s}_dark.nii.gz"], off["work/{s}_dark.nii.gz"], "the outline dark map must not change")
        self.assertEqual(on["_man"]["p21"]["zone_wm"]["zone_wm_mm"], 4.0); self.assertEqual(on["_man"]["p21"]["zone_wm"]["added_voxels"], int(add.sum()))
        self.assertIn("6 of 6", self.known("PH3B"))

    def _e1_objects(self, run, sid):
        """excluded E1 objects and shown objects flagged with E1 first -> {label: infratentorial voxel share}"""
        seg = run["_seg"]; INFRA = (7, 8, 46, 47, 16, 15)
        hard = {int(r["excl_id"]): float(np.isin(seg[run["_X"] == int(r["excl_id"])], INFRA).mean())
                for r in run["_excl"] if str(r.get("rule_version", "")).startswith("E1@")}
        soft = {int(r["cand_id"]): float(np.isin(seg[run["_L"] == int(r["cand_id"])], INFRA).mean())
                for r in run["_cand"] if str(r.get("soft_rule_first", "")).startswith("E1@")}
        return hard, soft

    def test_soft_e1_core(self):
        for sid, expect_soft in (("PH4C", True), ("PH4", False)):
            ref = self.run_det(sid, **SOFT)
            got = self.run_det(sid, **SOFT, CSS_SOFT_E1_CORE="1")
            h0, s0 = self._e1_objects(ref, sid); h1, s1 = self._e1_objects(got, sid)
            self.assertEqual(s0, {}, "without the switch E1 never becomes soft")
            self.assertGreater(len(h0), 0, f"{sid}: the phantom must give an E1 object")
            self.assertTrue(all(v >= 0.5 for v in h1.values()), f"{sid}: objects still hard must have >= 50 % infratentorial voxels")
            self.assertTrue(all(v < 0.5 for v in s1.values()), f"{sid}: softened objects must have < 50 % infratentorial voxels")
            self.assertEqual(got["_man"]["p21"]["soft_e1_core"]["softened"], len(s1))
            if expect_soft:
                self.assertGreater(len(s1), 0, f"{sid}: the CSF-labelled line must become soft")
                unfl = [int(r["cand_id"]) for r in got["_cand"] if not r.get("soft_rule_first")]
                self.assertTrue(all(c > max(unfl) for c in s1), "softened E1 objects are ranked after the unflagged objects")
            else:
                self.assertEqual(s1, {}, f"{sid}: the cerebellar line must stay hard")

    def score(self, sid, ids, tag):
        r = subprocess.run([sys.executable, os.path.join(S, "score_css.py"), sid, "--accept-ids", ",".join(map(str, ids)), "--tag", tag],
                           env=self.env(), capture_output=True, text=True)
        assert r.returncode == 0, r.stdout[-600:] + r.stderr[-600:]
        return json.load(open(f"{self.B}/review/{sid}_score_{tag}.json"))

    def _set_col(self, sid, ids, col, val, drop=()):
        p = f"{self.B}/review/{sid}_candidates.csv"; rr = rows(p); hdr = [c for c in rr[0].keys() if c not in drop]
        for r in rr:
            if int(r["cand_id"]) in ids: r[col] = str(val)
        with open(p, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=hdr, extrasaction="ignore"); w.writeheader(); w.writerows(rr)

    def test_soft_e1_scored(self):
        """an accepted soft-E1 object counts in the 0-4 score even when its infratentorial flag is 1; a hard-core object never does;
        lists without the infra_core column keep the old rule (infratentorial == 1 is left out). With the column, left out =
        infra_core == 1, or infratentorial == 1 and not e1_softened (owner decision 2026-12-07)"""
        got = self.run_det("PH4C", **SOFT, CSS_SOFT_E1_CORE="1")
        soft = [int(r["cand_id"]) for r in got["_cand"] if r.get("e1_softened") == "1"]
        self.assertGreater(len(soft), 0)
        self.assertTrue(all(r.get("infra_core") == "0" for r in got["_cand"] if int(r["cand_id"]) in soft))
        self._set_col("PH4C", soft, "infratentorial", 1)                     # the neighbourhood flag that score_css used to drop
        a = self.score("PH4C", soft, "p21soft")
        self.assertGreater(a["n_foci_total"], 0, "an accepted soft-E1 object must be scored"); self.assertEqual(a["infratentorial_accepted"], 0)
        self._set_col("PH4C", soft, "e1_softened", 0)                       # infratentorial and NOT softened: left out
        n = self.score("PH4C", soft, "p21notsoft")
        self.assertEqual(n["n_foci_total"], 0); self.assertEqual(n["infratentorial_accepted"], len(soft))
        self._set_col("PH4C", soft, "e1_softened", 1); self._set_col("PH4C", soft, "infratentorial", 0)
        self._set_col("PH4C", soft, "infra_core", 1)                         # hard core without the neighbourhood flag: still left out
        h = self.score("PH4C", soft, "p21core0")
        self.assertEqual(h["n_foci_total"], 0); self.assertEqual(h["infratentorial_accepted"], len(soft))
        self._set_col("PH4C", soft, "infra_core", 0)
        self._set_col("PH4C", soft, "infratentorial", 1, drop=("infra_core_frac", "infra_core", "e1_softened"))   # switches-off list: old rule
        b = self.score("PH4C", soft, "p21old")
        self.assertEqual(b["n_foci_total"], 0); self.assertEqual(b["infratentorial_accepted"], len(soft))
        # hard core: on PH4 the cerebellar line is deleted with the switch; with KEEP_ALL it is listed (infra_core = 1) and never scored
        k = self.run_det("PH4", **SOFT, CSS_SOFT_E1_CORE="1", CSS_KEEP_ALL="1")
        core = [int(r["cand_id"]) for r in k["_cand"] if r.get("infra_core") == "1"]
        self.assertGreater(len(core), 0)
        c = self.score("PH4", core, "p21core")
        self.assertEqual(c["n_foci_total"], 0); self.assertEqual(c["infratentorial_accepted"], len(core))

    def test_manifest_switches(self):
        got = self.run_det(**PROD)
        sw = got["_man"]["parameters"]["switches"]
        for k in ("CSS_E12_INPUTS", "CSS_SOFT_RULES", "CSS_SOFT_RULES_ORDER", "CSS_ZONE_WM_MM", "CSS_SOFT_E1_CORE"):
            self.assertEqual(sw.get(k), "", k)
        on = self.run_det(**SOFT, CSS_ZONE_WM_MM="4", CSS_SOFT_E1_CORE="1")["_man"]["parameters"]["switches"]
        self.assertEqual((on["CSS_SOFT_RULES"], on["CSS_ZONE_WM_MM"], on["CSS_SOFT_E1_CORE"]), ("1", "4", "1"))

    def test_pipe_env(self):
        src = open(os.path.join(ROOT, "app", "css_app.py")).read()
        ns = {}
        exec(compile(src[src.index("PIPE_ENV_PRODUCTION = dict("):src.index("# ------------------------------------------------------------------ persistence")], "css_app", "exec"), ns)
        d = ns["pipe_env"]({})
        self.assertEqual(d["CSS_ZONE_WM_MM"], "4")
        self.assertEqual("CSS_SOFT_E1_CORE" in d, bool(ns["P21_SOFT_E1_CORE"]))
        self.assertNotIn("CSS_ZONE_WM_MM", ns["pipe_env"]({"p21_zone_wm": False}))
        self.assertEqual({k: v for k, v in ns["pipe_env"]({"p21_zone_wm": False}).items()}, {k: v for k, v in d.items() if k != "CSS_ZONE_WM_MM"})
        self.assertEqual(ns["pipe_env"]({"p21_soft_e1_core": True})["CSS_SOFT_E1_CORE"], "1")
        self.assertNotIn("CSS_SOFT_E1_CORE", ns["pipe_env"]({"p21_soft_e1_core": False}))
        self.assertEqual(ns["pipe_env"]({"pipeline_defaults": "production"}), dict(CSS_V53="1", CSS_ZONE2="1", CSS_CONF="1", NOVIEW="1"))


if __name__ == "__main__":
    unittest.main()
