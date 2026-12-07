"""P0.3 scripts/albus_rules.py: independent re-implementation of the ALBUS exclusion cascade.

Checks, without executing or changing detect_css.py:
  * every constant equals the value assigned in detect_css.py (AST);
  * the rule ORDER equals the order of the `return "E..@v.."` statements in detect_css.py exclusion_v4 (source parse);
  * each rule fires on a minimal synthetic row and the cascade is first-match;
  * context gating (T1 / V53 / ZONE2 / KEEP_ALL / E30 conditions) matches the documented production semantics;
  * counterfactual helpers (disabled / only) behave as specified;
  * detect_css.py is byte-identical to the pinned detector (P1 re-pin; production 0722a2c = c15b29f6, flags-off parity verified).
Real-data parity (117 studies) is a read-only tool: reference_audit/tools/rule_parity.py (tests never read live projects).
"""
import os as _o, sys as _s; _s.path.insert(0, _o.path.dirname(_o.path.abspath(__file__))); import _isolation; _isolation.activate()  # Phase 0: test isolation (must stay first)
import ast
import hashlib
import math
import os
import re
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import albus_rules as AR  # noqa: E402

DETECT = os.path.join(ROOT, "scripts", "detect_css.py")
PINNED_SHA_PREFIX = "49c1c728e6698b8c"   # P1 re-pin (D5 additive columns + v4.19 + soft-rule ordering; parity-verified): flags off byte-identical to 0722a2c on the 26 marked exams (audit/p1_results/p1_merge_verify.json); production c15b29f69af7af29


def _detect_constants():
    """top-level constant assignments in detect_css.py (literals, tuples, float(os.environ.get(k, default)))"""
    tree = ast.parse(open(DETECT).read())
    out = {}

    def val(node):
        if isinstance(node, ast.Constant):
            return node.value
        if isinstance(node, ast.Tuple):
            return tuple(val(e) for e in node.elts)
        if isinstance(node, ast.Call) and getattr(node.func, "id", "") == "float" and node.args:
            a = node.args[0]
            if isinstance(a, ast.Call) and getattr(a.func, "attr", "") == "get" and len(a.args) == 2:
                return float(val(a.args[1]))
            return float(val(a))
        raise ValueError
    for n in tree.body:
        if isinstance(n, ast.Assign):
            try:
                v = val(n.value)
            except Exception:
                continue
            for t in n.targets:
                if isinstance(t, ast.Name):
                    out[t.id] = v
                elif isinstance(t, ast.Tuple) and isinstance(v, tuple) and len(t.elts) == len(v):
                    for e, x in zip(t.elts, v):
                        if isinstance(e, ast.Name):
                            out[e.id] = x
    return out


def base_row(**kw):
    """an object that no rule excludes (a plausible kept cSS)"""
    r = dict(infratentorial=0, infra_frac=0.0, basal_frac=0.0, rel_height=0.6, extent_mm=20.0, skull_frac=0.0, pial_dist_mm=-0.5,
             _band="False", vent_frac=0.0, out_frac=0.0, cortex_frac=0.7, tram_frac=0.5, volume_mm3=200.0, darkness_z=3.0,
             edge_contrast=2.5, zone2_frac=0.9, sylvian_frac=0.0, struct_cls="RIBBON", struct_ctx_frac=0.8, struct_cont=1.0,
             struct_surf_cos=0.1, dual_contact_frac=0.0, midline_frac=0.0, piece_sheet=0, plane_dist_mm=40.0, cos_plane=0.1,
             ext_major_mm=20.0, skullbase_frac=0.0, region="superiorparietal", mask_edge_mm=20.0, tube_ratio=0.2,
             vessel_wm_mm=0.0, axis_normal=0.1, artifact_zone=False, mimic_class="", mimic_score=0.0, confidence_pct=float("nan"))
    r.update(kw)
    return r


T1 = AR.Context(t1_anat=True, full_bottom=True, v53=True, zone2=True)
SWI = AR.Context(t1_anat=False, full_bottom=True, v53=False, zone2=True)

# one firing example per rule, in the T1/V53/ZONE2 production context
FIRE = {"E1": dict(infratentorial=1), "E2": dict(basal_frac=0.3), "E3": dict(rel_height=0.1), "E4": dict(extent_mm=5.0),
        "E15": dict(skull_frac=0.7, pial_dist_mm=0.1), "E12": dict(_band="True"), "E16": dict(vent_frac=0.3),
        "E17": dict(out_frac=0.6, cortex_frac=0.39, tram_frac=0.1), "E20": dict(volume_mm3=1001, skull_frac=0.3),
        "E19": dict(darkness_z=4.6, skull_frac=0.3), "E21": dict(cortex_frac=0.32, skull_frac=0.3), "E18": dict(edge_contrast=1.4),
        "E27": dict(sylvian_frac=0.2), "E25": dict(dual_contact_frac=0.3), "E13": dict(midline_frac=0.5), "E22": dict(piece_sheet=1),
        "E24": dict(skullbase_frac=0.2), "E14": dict(region="lateralorbitofrontal", mask_edge_mm=7.9),
        "E5": dict(pial_dist_mm=0.6, tube_ratio=0.5, tram_frac=0.1), "E6": dict(vessel_wm_mm=4.0, axis_normal=0.5, tram_frac=0.3),
        "E7": dict(cortex_frac=0.29, pial_dist_mm=0.31, tram_frac=0.1), "E8": dict(artifact_zone=True, rel_height=0.39)}


class TestConstantsAndOrder(unittest.TestCase):
    def test_detector_unchanged(self):
        h = hashlib.sha256(open(DETECT, "rb").read()).hexdigest()
        self.assertTrue(h.startswith(PINNED_SHA_PREFIX), f"detect_css.py changed ({h[:16]}): re-check parity before use")

    def test_constants_equal_detector(self):
        D = _detect_constants()
        names = ["MIN_EXTENT_MM", "MIN_EDGE_SD", "E12_MM3", "E13_FRAC_V533", "E14_EDGE_MM", "E15_SKULL", "E16_FRAC", "E17_FRAC", "E17_CTX",
                 "V53_OUT_MM", "E18_EDGE", "E19_DARK", "E19_SKULL", "E20_VOL", "E21_CTX", "E22_PLANE_MM", "E22_COS", "E22_EXT_MM",
                 "E24_FRAC", "E25_FRAC", "E25_REACH_MM", "ZONE2_FRAC", "SYLV_FRAC", "STRUCT_BALL_CTX", "STRUCT_TUBE_CONT",
                 "STRUCT_TUBE_COS", "OFF_CTX_FRAC", "OFF_PIAL_MM", "VES_EXCL_WM_MM", "VES_EXCL_AXIS", "MIMIC_CALC_EXCL", "MIMIC_MB_EXCL",
                 "RULESET"]
        for n in names:
            self.assertIn(n, D, n)
            self.assertEqual(D[n], getattr(AR, n), n)

    def test_order_equals_detector_source(self):
        src = open(DETECT).read()
        body = src[src.index("def exclusion_v4(r):"):src.index("# ---- 11b. case QC")]
        found = re.findall(r'return "(E\d+)@(v[\d.]+)"', body)
        self.assertEqual([r for r, _ in found], AR.ORDER_PRE + AR.ORDER_V53 + AR.ORDER_POST)
        for r, v in found:
            self.assertEqual(AR.RULE_VERSION[r], v, r)
        e30 = re.search(r'rv, why = "E30@(v[\d.]+)"', src)
        self.assertEqual(AR.RULE_VERSION["E30"], e30.group(1))


class TestCascade(unittest.TestCase):
    def test_base_row_kept(self):
        self.assertEqual(AR.first_match(base_row(), T1), "")
        self.assertEqual(AR.first_match(base_row(), SWI), "")

    def test_each_rule_fires_alone(self):
        for rule, kw in FIRE.items():
            r = base_row(**kw)
            self.assertEqual(AR.first_match(r, T1), rule, rule)
            self.assertTrue(AR.predicates(r, T1)[rule], rule)

    def test_first_match_order(self):
        r = base_row(**FIRE["E5"], **FIRE["E24"])          # E24 (V53 block) precedes E5
        self.assertEqual(AR.first_match(r, T1), "E24")
        self.assertEqual(AR.evaluate(r, T1)["fired"], ["E24", "E5"])

    def test_swi_only_context(self):
        # v5.3 rules, E2/E3/E7/E8 need T1; E9 is reachable only without V53 (E18 fires first otherwise)
        for rule in ("E2", "E3", "E7", "E8", "E15", "E18", "E24", "E25", "E27"):
            self.assertNotEqual(AR.first_match(base_row(**FIRE[rule]), SWI), rule, rule)
        r = base_row(edge_contrast=0.7)
        self.assertEqual(AR.first_match(r, T1), "E18")
        self.assertEqual(AR.first_match(r, SWI), "E9")
        self.assertEqual(AR.first_match(base_row(infra_frac=0.4), SWI), "")     # SWI-only E1 needs >= 0.5
        self.assertEqual(AR.first_match(base_row(infra_frac=0.5), SWI), "E1")

    def test_zone2_and_e26_inert(self):
        self.assertEqual(AR.first_match(base_row(sylvian_frac=0.5), AR.Context(True, True, True, zone2=False)), "")
        self.assertFalse(AR.predicates(base_row(zone2_frac=0.0), T1)["E26"])     # threshold 0 -> never < 0

    def test_keep_all(self):
        ka = AR.Context(True, True, True, zone2=True, keep_all=True)
        self.assertEqual(AR.first_match(base_row(infratentorial=1), ka), "")

    def test_e30_conditions(self):
        r = base_row(confidence_pct=10.0)
        self.assertEqual(AR.first_match(r, T1), "")                         # no model / CSS_CONF off
        on = AR.Context(True, True, True, zone2=True, conf=True, conf_cut_ok=True, conf_cut_pct=20.0)
        self.assertEqual(AR.first_match(r, on), "E30")
        self.assertEqual(AR.first_match(base_row(confidence_pct=30.0), on), "")
        off = AR.Context(True, True, True, zone2=True, conf=True, conf_cut_ok=False, conf_cut_pct=20.0)   # cut_method != lopo_min
        self.assertEqual(AR.first_match(r, off), "")
        self.assertEqual(AR.first_match(base_row(confidence_pct=float("nan")), on), "")

    def test_nan_semantics(self):
        self.assertEqual(AR.first_match(base_row(edge_contrast=float("nan")), T1), "")
        self.assertEqual(AR.first_match(base_row(tube_ratio=float("nan"), pial_dist_mm=1.0), T1), "")
        self.assertEqual(AR.first_match(base_row(pial_dist_mm=0.6, tube_ratio=0.5, tram_frac=float("nan")), T1), "E5")
        r = base_row(); r.pop("_band")
        self.assertIsNone(AR.predicates(r, T1)["E12"])
        self.assertEqual(AR.first_match(r, T1, unknown="mark"), "E12?")
        self.assertEqual(AR.first_match(r, T1, unknown="false"), "")

    def test_csv_strings(self):
        r = {k: (str(v) if not isinstance(v, float) or not math.isnan(v) else "") for k, v in base_row(**FIRE["E6"]).items()}
        self.assertEqual(AR.first_match(r, T1), "E6")

    def test_counterfactual(self):
        r = base_row(**FIRE["E24"], **FIRE["E5"])
        self.assertEqual(AR.first_match(r, T1, disabled={"E24"}), "E5")
        self.assertEqual(AR.first_match(r, T1, disabled={"E24", "E5"}), "")
        self.assertEqual(AR.first_match(r, T1, only={"E5"}), "E5")
        self.assertEqual(AR.first_match(r, T1, only={"E1"}), "")

    def test_reason_text(self):
        r = base_row(**FIRE["E25"])
        self.assertTrue(AR.reason_text("E25", r, T1).startswith("interhemispheric fissure: left and right cortex both within 3 mm of 30 %"))
        self.assertEqual(AR.rule_version("E5"), "E5@v4.8")

    def test_context_from_records(self):
        man = {"detect": {"anatomy": "T1", "parameters": {"v53": True, "keep_all": False, "switches": {"CSS_V53": "1", "CSS_ZONE2": "1", "CSS_CONF": "1"},
                                                        "confidence": {"model": False, "exclusion_applied": False}}}}
        c = AR.context_from_records(man, {"anatomy": "T1", "coverage_includes_skull_base": True})
        self.assertEqual((c.t1_anat, c.full_bottom, c.v53, c.zone2, c.conf, c.conf_cut_ok), (True, True, True, True, True, False))
        c2 = AR.context_from_records(man, None)
        self.assertFalse(c2.full_bottom)
        self.assertTrue(c2.notes)

    def test_groups_cover_rules(self):
        grouped = {r for g in AR.GROUPS.values() for r in g}
        self.assertEqual(grouped, set(AR.ORDER))


if __name__ == "__main__":
    unittest.main()
