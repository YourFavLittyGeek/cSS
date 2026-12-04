"""P1 WP2 D1 / D5 and WP3 soft rules on the PH3 phantom (temporary CSS_BASE; no patient data). Isolated.

D5  CSS_E12_INPUTS=1: every production column and both label volumes are byte-identical; e12_first_pass_mm3 / e12_band are the
    last columns of candidates.csv and excluded.csv; e12_band == (e12_first_pass_mm3 > E12_MM3); albus_rules reproduces every
    first match with E12 RECOMPUTED from the recorded volume (no reason text used).
D1  app pipe_env(): default = production (CSS_CONF=1); d1_conf_off -> CSS_CONF=0: with a lopo_min model whose cut excludes
    everything, CSS_CONF=1 fires E30 and CSS_CONF=0 never does, while confidence_pct is still recorded.
WP3 CSS_SOFT_RULES=1: the same objects (voxel union) as production; only E1 / E16 still exclude; every moved object carries
    soft_rule_first = the production rule and rule_flags; in-detector parity mismatches 0; CSS_SOFT_RULES_ORDER=1 ranks the
    flagged objects after the unflagged ones; with the flags off the output is byte-identical."""
import os as _o, sys as _s; _s.path.insert(0, _o.path.dirname(_o.path.abspath(__file__))); import _isolation; _isolation.activate()  # Phase 0: test isolation (must stay first)
import csv
import glob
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

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); S = os.path.join(ROOT, "scripts")
sys.path.insert(0, S)
import albus_rules as AR  # noqa: E402

PROD = dict(CSS_V53="1", CSS_ZONE2="1", CSS_CONF="1")
OUT = ("review/PH3_candidates.csv", "review/PH3_excluded.csv", "review/PH3_candidates.nii.gz", "review/PH3_excluded.nii.gz")


def md5(p):
    return hashlib.md5(open(p, "rb").read()).hexdigest()


def rows(p):
    with open(p, newline="") as f:
        return list(csv.DictReader(f))


class P1Detector(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.B = tempfile.mkdtemp(prefix="p1det_")
        for d in ("data", "work", "review", "synthseg", "logs", "fs"):
            os.makedirs(os.path.join(cls.B, d), exist_ok=True)
        with open(os.path.join(cls.B, "fs", "FreeSurferColorLUT.txt"), "w") as f:      # never the real FreeSurfer LUT (as run_tests.sh)
            f.write("0 Unknown 0 0 0 0\n2 Left-Cerebral-White-Matter 245 245 245 0\n24 CSF 60 60 60 0\n41 Right-Cerebral-White-Matter 245 245 245 0\n"
                    "1022 ctx-lh-postcentral 220 20 20 0\n1028 ctx-lh-superiorfrontal 20 220 160 0\n2022 ctx-rh-postcentral 220 20 20 0\n"
                    "2028 ctx-rh-superiorfrontal 20 220 160 0\n")
        env = cls.env()
        subprocess.run([sys.executable, os.path.join(HERE, "phantom_v4.py"), "PH3", "1"], env=env, check=True, capture_output=True)
        subprocess.run([sys.executable, os.path.join(S, "align_seg.py"), "PH3"], env=env, check=True, capture_output=True)
        shutil.copy(f"{cls.B}/work/PH3_seg_swispace.nii.gz", f"{cls.B}/work/PH3_t1seg_swispace.nii.gz")
        cls.base = cls.run_det(**PROD)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.B, ignore_errors=True)

    @classmethod
    def env(cls, **flags):
        env = {k: v for k, v in os.environ.items() if not k.startswith("CSS_")}
        env.update(CSS_BASE=cls.B, FREESURFER_HOME=os.path.join(cls.B, "fs"), PYTHONWARNINGS="ignore", PYTHONDONTWRITEBYTECODE="1", **flags)
        return env

    @classmethod
    def run_det(cls, **flags):
        env = cls.env(**flags)
        r = subprocess.run([sys.executable, os.path.join(S, "detect_css.py"), "PH3"], env=env, capture_output=True, text=True)
        assert r.returncode == 0, r.stdout[-800:] + r.stderr[-800:]
        snap = {k: md5(os.path.join(cls.B, k)) for k in OUT}
        snap["_cand"] = rows(f"{cls.B}/review/PH3_candidates.csv"); snap["_excl"] = rows(f"{cls.B}/review/PH3_excluded.csv")
        snap["_cand_hdr"] = open(f"{cls.B}/review/PH3_candidates.csv").readline().strip().split(",")
        snap["_excl_hdr"] = open(f"{cls.B}/review/PH3_excluded.csv").readline().strip().split(",")
        snap["_man"] = json.load(open(f"{cls.B}/review/PH3_manifest.json"))["detect"]
        snap["_L"] = np.asanyarray(nib.load(f"{cls.B}/review/PH3_candidates.nii.gz").dataobj).astype(int)
        snap["_X"] = np.asanyarray(nib.load(f"{cls.B}/review/PH3_excluded.nii.gz").dataobj).astype(int)
        return snap

    def test_flags_off_byte_identical(self):
        again = self.run_det(**PROD, CSS_E12_INPUTS="", CSS_SOFT_RULES="", CSS_SOFT_RULES_ORDER="1")   # ORDER needs SOFT_RULES
        for k in OUT:
            self.assertEqual(again[k], self.base[k], k)
        self.assertNotIn("detector_version", again["_man"])

    def test_d5_e12_inputs(self):
        d5 = self.run_det(**PROD, CSS_E12_INPUTS="1")
        for k in ("review/PH3_candidates.nii.gz", "review/PH3_excluded.nii.gz"):
            self.assertEqual(d5[k], self.base[k])
        for lst, hdr in (("_cand", "_cand_hdr"), ("_excl", "_excl_hdr")):
            self.assertEqual(d5[hdr][-2:], AR.E12_COLS if hasattr(AR, "E12_COLS") else ["e12_first_pass_mm3", "e12_band"])
            self.assertEqual(d5[hdr][:-2], self.base[hdr])
            v419 = lambda r: dict(r, rule_version="v4.18") if r["rule_version"] == "v4.19" else r      # D5: shown rows say v4.19, nothing else changes
            self.assertEqual([v419({k: r[k] for k in self.base[hdr]}) for r in d5[lst]], self.base[lst])
        self.assertEqual(d5["_man"]["detector_version"], "v4.19")
        self.assertTrue(all(r["rule_version"] == "v4.19" for r in d5["_cand"] if not r.get("soft_rule_first")))
        man = dict(detect=d5["_man"]); qc = json.load(open(f"{self.B}/review/PH3_qc.json"))
        ctx = AR.context_from_records(man, qc)
        n = 0
        for r in d5["_cand"] + d5["_excl"]:
            v = float(r["e12_first_pass_mm3"]); band = v > AR.E12_MM3
            self.assertEqual(int(r["e12_band"]), int(band))
            got = AR.first_match(dict(r, _band=str(band)), ctx, unknown="raise")
            self.assertEqual(AR.rule_version(got) or "v4.19", r["rule_version"])
            n += 1
        self.assertGreater(n, 0)

    def test_d1_conf_off(self):
        sys.path.insert(0, os.path.join(ROOT, "app"))
        src = open(os.path.join(ROOT, "app", "css_app.py")).read()
        ns = {}
        exec(compile(src[src.index("PIPE_ENV_PRODUCTION = dict("):src.index("# ------------------------------------------------------------------ persistence")], "css_app", "exec"), ns)
        d = ns["pipe_env"]({})                                                            # owner decisions P1: the new defaults
        self.assertEqual((d["CSS_CONF"], d["CSS_E12_INPUTS"], d["CSS_SOFT_RULES"], d["CSS_SOFT_RULES_ORDER"]), ("0", "1", "1", "1"))
        self.assertEqual(ns["pipe_env"]({"d1_conf_off": False})["CSS_CONF"], "1")       # explicit opt-back-in to E30 (rollback of D1 only)
        self.assertEqual(ns["pipe_env"]({"d1_conf_off": "no"})["CSS_CONF"], "0")        # only a real False switches it back
        prod = ns["pipe_env"]({"pipeline_defaults": "production"})                        # full rollback = production 0722a2c environment
        self.assertEqual(prod, ns["PIPE_ENV_PRODUCTION"]); self.assertEqual(prod, dict(CSS_V53="1", CSS_ZONE2="1", CSS_CONF="1", NOVIEW="1"))
        import css_confidence as CC
        nf = len(CC.FEATURES)                     # a constant model (every weight 0 -> 50 %) with a cut above 100 %: E30 would exclude all
        model = dict(schema=CC.SCHEMA, features=CC.FEATURES, med=[0.0] * nf, mu=[0.0] * nf, sd=[1.0] * nf, w=[0.0] * nf, b=0.0, l2=1.0,
                     cut_pct=101.0, cut_method="lopo_min", studies=["Q1"])
        mp = f"{self.B}/review/confidence_model.json"
        json.dump(model, open(mp, "w")); CC.load(mp)
        try:
            on = self.run_det(**PROD, CSS_CONF_GUARD="0")
            off = self.run_det(**dict(PROD, CSS_CONF="0"), CSS_CONF_GUARD="0")
        finally:
            os.remove(mp)
        self.assertTrue(any(r["rule_version"].startswith("E30") for r in on["_excl"]))
        self.assertFalse(any(r["rule_version"].startswith("E30") for r in off["_cand"] + off["_excl"]))
        self.assertTrue(all(float(r["confidence_pct"]) == 50.0 for r in off["_cand"] + off["_excl"]))   # still recorded

    def test_soft_rules(self):
        sr = self.run_det(**PROD, CSS_SOFT_RULES="1")
        self.assertEqual(sr["_man"]["soft_rule_parity_mismatches"], 0)
        u0 = (self.base["_L"] > 0) | (self.base["_X"] > 0); u1 = (sr["_L"] > 0) | (sr["_X"] > 0)
        self.assertTrue((u0 == u1).all())
        self.assertTrue(all(set(r["rule_flags"].split(";")) & set(AR.SOFT_HARD) for r in sr["_excl"]))   # only hard-flagged objects stay out
        self.assertFalse(any(set(r["rule_flags"].split(";")) & set(AR.SOFT_HARD) for r in sr["_cand"]))
        prod_rule = {(r["vox_i"], r["vox_j"], r["vox_k"]): r["rule_version"] for r in self.base["_excl"]}
        moved = [r for r in sr["_cand"] if r["soft_rule_first"]]
        self.assertEqual(len(moved) + len(sr["_excl"]), len(self.base["_excl"]))
        for r in moved:
            self.assertEqual(r["soft_rule_first"], prod_rule[(r["vox_i"], r["vox_j"], r["vox_k"])])
            self.assertIn(r["soft_rule_first"].split("@")[0], r["rule_flags"].split(";"))
        self.assertEqual(sr["_cand_hdr"][-len(AR.SOFT_COLS):], AR.SOFT_COLS)
        for r in sr["_cand"]:
            for c in AR.MARGIN_COLS:
                float(r[c] or "nan")                              # numeric or empty (input not recorded)
        e4 = [r for r in sr["_cand"] if r["rm_E4_extent_mm"] not in ("", "nan")]
        self.assertTrue(e4)
        self.assertTrue(all((float(r["rm_E4_extent_mm"]) > 0) == (float(r["extent_mm"]) < AR.MIN_EXTENT_MM) for r in e4))
        so = self.run_det(**PROD, CSS_SOFT_RULES="1", CSS_SOFT_RULES_ORDER="1")
        fl = [bool(r["soft_rule_first"]) for r in so["_cand"] if not r.get("soft_gate_fail")]
        self.assertEqual(fl, sorted(fl))
        self.assertEqual(len(so["_cand"]), len(sr["_cand"]))
        if moved:
            self.assertFalse(fl[0] and not all(fl))


if __name__ == "__main__":
    unittest.main()
