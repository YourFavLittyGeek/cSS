"""P1 WP6: NOX measurement registry v1 - one test per registry entry on synthetic objects (no patient data), plus ICC(2,1) and the
duplicate rule (reproducibility only). Isolated."""
import os as _o, sys as _s; _s.path.insert(0, _o.path.dirname(_o.path.abspath(__file__))); import _isolation; _isolation.activate()  # Phase 0: test isolation (must stay first)
import importlib.util
import os
import sys
import unittest

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
for p in (os.path.join(ROOT, "unified_engine"), os.path.join(ROOT, "unified_score")):
    if p not in sys.path: sys.path.insert(0, p)
from uengine.percival import registry_measurements as RM  # noqa: E402

SH = (40, 40, 30); VOX = np.array([1.0, 1.0, 1.0])


def ctx(kind="sheet", dark=300.0, base=1000.0, seed=0):
    rng = np.random.default_rng(seed)
    img = (base + rng.normal(0, 20, SH)).astype(np.float32)
    cand = np.zeros(SH, bool)
    if kind == "sheet":
        cand[12:28, 12:28, 15] = True                       # flat sheet (normal along z)
    elif kind == "tube":
        cand[19:21, 19:21, 5:25] = True                     # tube along z
    img[cand] = dark
    brain = np.ones(SH, bool); brain[:2] = False; img[~brain] = 0
    z = np.arange(SH[2])[None, None, :] * 1.0
    psd = np.broadcast_to(z - 15.0, SH).astype(np.float32).copy()          # surface at z = 15, normal along z
    seg = np.full(SH, 2, np.int32); seg[:, :, 13:18] = 1028                 # WM below, superior frontal cortex band
    ves = np.zeros(SH, bool); ves[20, 20, 0:16] = True                      # a vessel running from the object into WM
    aff = np.eye(4)
    edge = np.zeros(SH, bool); edge[[0, -1]] = edge[:, [0, -1]] = edge[:, :, [0, -1]] = True
    return dict(cand=cand, img=img, raw=img.copy(), ves=ves, psd=psd, brain=brain, seg=seg, vox=VOX, aff=aff, z_lo=0.0, z_hi=29.0,
                mid_x=20.0, edge=edge, reg="ok")


class TestRegistry(unittest.TestCase):
    def test_entries_complete(self):
        need = {"status", "registration_sensitive", "id", "version", "formula", "source_maps", "unit", "category", "acquisition_dependence", "reliability_rule", "implementation", "test"}
        self.assertGreaterEqual(len([m for m in RM.MEASUREMENTS if m["fn"] is not None]), 14)
        for m in RM.describe():
            self.assertTrue(need <= set(m), m["id"])
            self.assertIn(m["category"], ("measured", "derived", "physics-informed", "biomarker", "latent"))
            self.assertTrue(hasattr(self, m["test"].split("::")[1]), m["test"])
        self.assertEqual(RM.BY_ID["attenuation_A"]["label"], "apparent"); self.assertEqual(RM.BY_ID["cos2_b0_apparent"]["label"], "apparent")

    def test_attenuation_A(self):
        v = RM.attenuation(ctx(dark=300.0)); self.assertAlmostEqual(v, 0.7, delta=0.02)
        self.assertLess(RM.attenuation(ctx(dark=900.0)), v)

    def test_darkness_p10(self):
        self.assertGreater(RM.darkness_p10(ctx(dark=300.0)), RM.darkness_p10(ctx(dark=800.0)))

    def test_darkness_median(self):
        self.assertAlmostEqual(RM.darkness_median(ctx(dark=300.0)), 700 / 20, delta=6)

    def test_x2_core_contrast(self):
        self.assertIsNotNone(RM.x2_core(ctx()))

    def test_edge_contrast(self):
        self.assertGreater(RM.edge_contrast(ctx()), 10)

    def test_pial_distance(self):
        self.assertAlmostEqual(RM.pial_distance(ctx()), 0.0, delta=1e-6)

    def test_bank_share(self):
        self.assertEqual(RM.bank_share(ctx()), 1.0)

    def test_tram(self):
        self.assertFalse(RM.BY_ID["tram"]["perturbable"])

    def test_tube_ratio(self):
        self.assertGreater(RM.tube_ratio(ctx("tube")), RM.tube_ratio(ctx("sheet")))

    def test_venous_x1(self):
        c = ctx(); self.assertIsNotNone(RM.x1_vessel(c))
        c["ves"] = None; self.assertIsNone(RM.x1_vessel(c))

    def test_venous_wm_reach(self):
        self.assertGreater(RM.vessel_wm_reach(ctx()), 5.0)
        c = ctx(); c["ves"][:] = False; self.assertEqual(RM.vessel_wm_reach(c), 0.0)

    def test_extracerebral_x5(self):
        c = ctx(); c["raw"] = None; self.assertIsNone(RM.x5_extracranial(c))
        self.assertIsNotNone(RM.x5_extracranial(ctx()))

    def test_skull_proximity(self):
        self.assertEqual(RM.skull_proximity(ctx()), 0.0)

    def test_midline_distance(self):
        self.assertAlmostEqual(RM.midline_distance(ctx("tube")), 0.5, delta=0.6)

    def test_skullbase_share(self):
        self.assertEqual(RM.skullbase_share(ctx()), 0.0)
        c = ctx(); c["seg"][c["seg"] == 1028] = 1012; self.assertEqual(RM.skullbase_share(c), 1.0)

    def test_relative_height(self):
        self.assertAlmostEqual(RM.relative_height(ctx()), 15 / 29, delta=1e-6)

    def test_cos2_b0_apparent(self):
        self.assertAlmostEqual(RM.cos2_b0(ctx()), 1.0, delta=1e-3)          # pial normal along world z
        c = ctx(); c["psd"] = np.broadcast_to((np.arange(SH[0]) - 20.0)[:, None, None], SH).astype(np.float32).copy()
        self.assertAlmostEqual(RM.cos2_b0(c), 0.0, delta=1e-3)

    def test_flair_csf_z(self):
        self.assertFalse(RM.BY_ID["flair_csf_z"]["perturbable"])

    def test_phase_polarity_t(self):
        self.assertFalse(RM.BY_ID["phase_polarity_t"]["perturbable"])

    def test_pial_area_geodesic(self):
        self.assertFalse(RM.BY_ID["pial_area_geodesic"]["perturbable"])

    def test_rule_margins(self):
        sys.path.insert(0, os.path.join(ROOT, "scripts"))
        import albus_rules as AR
        c = AR.Context(t1_anat=True, full_bottom=True, v53=True)
        m = AR.margins(dict(extent_mm="4", skull_frac="0.8", pial_dist_mm="1"), c)
        self.assertAlmostEqual(m["rm_E4_extent_mm"], 2.0); self.assertAlmostEqual(m["rm_E15_skull_frac"], 0.1, places=6)
        self.assertTrue(np.isnan(m["rm_E16_vent_frac"]))
        self.assertEqual(AR.rule_flags(dict(extent_mm="4", skull_frac="0.8", pial_dist_mm="1"), c)[:2], ["E4", "E15"])

    def test_owner_decisions(self):
        self.assertEqual(RM.REGISTRY_VERSION, "nox-registry/1.1")
        self.assertEqual(RM.ACCEPTED, {"darkness": "darkness_p10", "venous": "venous_wm_reach", "extracerebral": "skull_proximity"})
        self.assertEqual(RM.BY_ID["x2_core_contrast"]["status"], "dropped"); self.assertNotIn("x2_core_contrast", RM.compute(ctx()))
        for i in RM.ACCEPTED.values(): self.assertEqual(RM.BY_ID[i]["status"], "accepted")
        self.assertEqual({m["id"] for m in RM.MEASUREMENTS if m["registration_sensitive"]}, {"pial_distance", "bank_share"})
        self.assertIn("E5, E7 and E15", RM.BY_ID["pial_distance"]["status_reason"])
        r = RM.choose_representatives({"darkness_p10": 0.94})
        self.assertEqual(r["darkness"]["accepted_by_owner"], "darkness_p10")

    def test_compute_and_icc(self):
        v = RM.compute(ctx()); self.assertEqual(set(v), {m["id"] for m in RM.MEASUREMENTS if m["fn"] is not None and m["status"] != "dropped"})
        rng = np.random.default_rng(1); t = rng.normal(0, 1, 50)
        Y = np.c_[t, t, t]; self.assertAlmostEqual(RM.icc_2_1(Y), 1.0)
        Yn = np.c_[t, t + rng.normal(0, 1, 50), t + rng.normal(0, 1, 50)]
        self.assertLess(RM.icc_2_1(Yn), 0.8); self.assertGreater(RM.icc_2_1(Yn), 0.2)
        Yb = np.c_[t, t + 5]; self.assertLess(RM.icc_2_1(Yb), 0.2)           # absolute agreement: a constant offset lowers ICC(2,1)
        r = RM.choose_representatives({"darkness_p10": 0.9, "darkness_median": 0.95, "x2_core_contrast": None, "venous_x1": 0.4,
                                       "venous_wm_reach": 0.7, "extracerebral_x5": None, "skull_proximity": None})
        self.assertEqual(r["darkness"]["chosen"], "darkness_median"); self.assertEqual(r["venous"]["chosen"], "venous_wm_reach")
        self.assertIsNone(r["extracerebral"]["chosen"])

    def test_runner_shift_and_conditions(self):
        spec = importlib.util.spec_from_file_location("registry_icc", os.path.join(ROOT, "reference_audit", "tools", "registry_icc.py"))
        RI = importlib.util.module_from_spec(spec); spec.loader.exec_module(RI)
        c = ctx(); names = [n for n, _ in RI.conditions(c)]
        self.assertEqual(len(names), 11); self.assertEqual(names[0], "baseline")
        s = RI._shift(c["seg"], 1, 2); self.assertTrue((s[:, :, 14:19] == 1028).all())
        p = RI._shift(c["psd"], 1, 2); self.assertAlmostEqual(float(p[5, 5, 16]), 0.0, places=5)
        C = dict(c); C["img"] = c["img"].copy(); C["img"][12:28, 12:28, 14] = 600.0      # a fainter layer next to the sheet
        grow, shrink = RI.resegment(C, -0.25), RI.resegment(C, 0.25)
        self.assertGreaterEqual(grow.sum(), shrink.sum()); self.assertTrue(grow.any() and shrink.any())
        conds = dict(RI.conditions(dict(c)))
        self.assertNotEqual(conds["registration_z+1vox"]["z_lo"], c["z_lo"])


if __name__ == "__main__":
    unittest.main()
