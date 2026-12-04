"""P0.4 reference_audit/tools/rule_counterfactual.py: refuses without P0.3 parity; recorded-mode arms on synthetic rows;
clone mode runs a (stub) detector only inside --workdir with CSS_KEEP_ALL=1 CSS_SOFT_GATES=1 and leaves the project unchanged."""
import os as _o, sys as _s; _s.path.insert(0, _o.path.dirname(_o.path.abspath(__file__))); import _isolation; _isolation.activate()  # Phase 0: test isolation (must stay first)
import csv
import importlib.util
import json
import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
spec = importlib.util.spec_from_file_location("rule_counterfactual", os.path.join(ROOT, "reference_audit", "tools", "rule_counterfactual.py"))
CF = importlib.util.module_from_spec(spec); spec.loader.exec_module(CF)
from test_albus_rules import base_row, FIRE  # noqa: E402

MAN = {"detect": {"anatomy": "T1", "args": ["S1", "-2.5", "85", "3"], "parameters": {"v53": True, "keep_all": False,
       "switches": {"CSS_V53": "1", "CSS_ZONE2": "1", "CSS_CONF": "1"}, "confidence": {"exclusion_applied": False}}}}


def wcsv(p, rows):
    keys = sorted({k for r in rows for k in r})
    with open(p, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=keys); w.writeheader(); w.writerows(rows)


def project(t):
    B = os.path.join(t, "proj"); rv = os.path.join(B, "review"); os.makedirs(rv); os.makedirs(os.path.join(B, "data"))
    json.dump(MAN, open(os.path.join(rv, "S1_manifest.json"), "w"))
    json.dump({"anatomy": "T1", "coverage_includes_skull_base": True}, open(os.path.join(rv, "S1_qc.json"), "w"))
    wcsv(os.path.join(rv, "S1_candidates.csv"), [dict(base_row(), cand_id=1)])
    ex = [dict(base_row(**FIRE["E5"]), excl_id=1, rule_version="E5@v4.8"),                       # vascular only
          dict(base_row(**FIRE["E13"], **FIRE["E5"]), excl_id=2, rule_version="E13@v5.3"),       # midline + vascular
          dict(base_row(**FIRE["E24"]), excl_id=3, rule_version="E24@v5.7")]
    for r in ex:
        r.pop("_band", None)
    wcsv(os.path.join(rv, "S1_excluded.csv"), ex)
    wcsv(os.path.join(rv, "S1_missed_by_R.csv"), [dict(missed_id=1, status="active", detector_fate="excluded object 2: midline: in the interhemispheric fissure")])
    open(os.path.join(B, "data", "S1_swi.nii"), "wb").write(b"x")
    return B


def parity(t, ok=True):
    p = os.path.join(t, "par.json")
    json.dump(dict(mismatches=0 if ok else 3, frozen_mismatches=0, parity_kept=1.0, parity_excluded=1.0 if ok else 0.99, studies=1), open(p, "w"))
    return p


class TestCounterfactual(unittest.TestCase):
    def test_refuses_without_parity(self):
        with tempfile.TemporaryDirectory() as t:
            B = project(t)
            with self.assertRaises(SystemExit):
                CF.main(["recorded", "--base", B, "--parity", parity(t, ok=False), "--out", os.path.join(t, "o")])

    def test_recorded_arms(self):
        with tempfile.TemporaryDirectory() as t:
            B = project(t)
            CF.main(["recorded", "--base", B, "--parity", parity(t), "--out", os.path.join(t, "o")])
            r = json.load(open(os.path.join(t, "o", "counterfactual_recorded.json")))
            self.assertEqual(r["n_excluded_production"], 3)
            self.assertEqual(r["per_rule"]["E5"]["removed_only_by_this_rule"], 1)        # object 2 also fires E13
            self.assertEqual(r["per_rule"]["E13"]["removed_only_by_this_rule"], 0)
            self.assertEqual(r["per_group"]["midline"]["expert_marks_recovered"], 0)    # needs vascular removed as well
            self.assertEqual(r["all_rules_off"]["expert_marks_on_excluded_objects"], 1)
            self.assertAlmostEqual(r["per_group"]["midline"]["shapley_expert_marks"] + r["per_group"]["vascular"]["shapley_expert_marks"], 1.0)
            self.assertIn("FLOOR", r["reference"])

    def test_clone_isolated(self):
        with tempfile.TemporaryDirectory() as t:
            B = project(t)
            stub = os.path.join(t, "stub_detect.py")
            with open(stub, "w") as f:
                f.write("import os,sys,csv,json\nnan=float('nan')\nb=os.environ['CSS_BASE']\nassert os.environ['CSS_KEEP_ALL']=='1' and os.environ['CSS_SOFT_GATES']=='1'\n"
                        "rows=" + repr([dict(base_row(**FIRE["E5"]), cand_id=1), dict(base_row(), cand_id=2, soft_gate_fail="G1_volume")]) + "\n"
                        "w=csv.DictWriter(open(os.path.join(b,'review',sys.argv[1]+'_candidates.csv'),'w'),fieldnames=sorted(rows[0].keys()|rows[1].keys()))\n"
                        "w.writeheader();w.writerows(rows)\n")
            before = {p: os.stat(os.path.join(B, p)).st_mtime for p in ("review/S1_candidates.csv", "review/S1_excluded.csv", "review/S1_manifest.json")}
            CF.main(["clone", "--base", B, "--parity", parity(t), "--out", os.path.join(t, "o"), "--workdir", os.path.join(t, "w"),
                     "--detector", stub, "--python", sys.executable])
            after = {p: os.stat(os.path.join(B, p)).st_mtime for p in before}
            self.assertEqual(before, after)
            r = json.load(open(os.path.join(t, "o", "counterfactual_clone.json")))
            self.assertEqual(r["per_study"][0]["status"], "ok")
            self.assertTrue(r["per_study"][0]["live_unchanged"])
            self.assertEqual(r["soft_gate"]["objects"], 1)
            self.assertEqual(r["per_rule"]["E5"]["first_match"], 1)
            with self.assertRaises(SystemExit):
                CF.main(["clone", "--base", B, "--parity", parity(t), "--out", os.path.join(t, "o2"), "--workdir", os.path.join(B, "w")])


if __name__ == "__main__":
    unittest.main()
