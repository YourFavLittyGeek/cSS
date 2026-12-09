"""FINAL JOB part T training items in uengine.percival.meta / nested (P2.3 items 5-9, 13). Synthetic data only. Isolated.

T5  top30_all: the top 30 of each exam is ranked over ALL candidates; an unread candidate inside a top 30 is counted (exact only when 0);
    a cSS patient whose cSS candidates are all outside the top 30 is lost; drawn missed lesions count in the denominator.
    The simulation of the audit (finding 1): ranking only the labelled candidates overstates the top-30 sensitivity; over all candidates it
    does not. nested_crossfit scores the unread candidates of each held-out patient with that fold's model.
T6  inverse-inclusion label weights; calibration without the patient cap; the same threshold rule (stable_thresholds) in the saved model and
    in every nested fold; calibration of the saved model unbiased on skewed candidate counts (mean predicted ~ observed).
T7  module verdict = paired comparison on the same patients and folds (improved / worse / no measurable change), never the cross-dataset
    log-loss difference.
T8  acquisition_shortcut: acquisition alone predicting the patient's cSS status -> ~0.5 when unrelated, clearly > 0.5 when confounded.
T9  frozen recipe "frozen-v1": NOX logistic, LUMOS off (no image model fitted), PERCIVAL stack_reg, 5 fold seeds; recorded in the model.
T13 nested re-decides the use of the marks inside each outer fold (only that fold's outer-training patients' marks are offered)."""
import os as _o, sys as _s; _s.path.insert(0, _o.path.dirname(_o.path.abspath(__file__))); import _isolation; _isolation.activate()  # Phase 0: test isolation (must stay first)
import os
import sys
import unittest
from unittest import mock

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
if os.path.join(ROOT, "unified_engine") not in sys.path: sys.path.insert(0, os.path.join(ROOT, "unified_engine"))
from uengine.percival import meta as MT, nested as NS          # noqa: E402
from uengine.percival.cnn import IN_SHAPE                      # noqa: E402


def rows(n_pat=30, per=(4, 40), seed=0, acq_confound=False, pc=0.4):
    """candidates with an informative NOX measurement; per-patient candidate counts skewed; acquisition optionally tied to cSS status"""
    r = np.random.default_rng(seed); out = []
    for q in range(n_pat):
        css_pat = r.random() < 0.5; n = int(r.integers(*per))
        te = 40.0 if (acq_confound and css_pat) else (float(r.choice([20.0, 40.0])) if not acq_confound else 20.0)
        for c in range(n):
            y = int(css_pat and r.random() < pc)
            ch = {k: float(r.normal(0.9 * y)) for k in MT.CHAR}
            ch.update(MT.acquisition_features(dict(acquisition=dict(TE_ms=te, field_T=3.0 if te == 20.0 else 1.5, slice_thickness_mm=2.0, sequence="SWI"))))
            out.append(dict(study=f"S{q:02d}", cand_id=c + 1, patient=f"P{q:02d}", y=y, math=float(r.normal(0.7 * y)), char=ch,
                            maps=r.normal(0, 1, IN_SHAPE).astype(np.float32), test=False))
    return out


class Top30(unittest.TestCase):
    def test_exact_counting(self):
        ex = [dict(patient="A", scores=dict(model={str(i): -i for i in range(1, 41)}, albus={str(i): i for i in range(1, 41)}), labels={"1": 1, "2": 0, "35": 1}, missed=1),
              dict(patient="B", scores=dict(model={"1": 0.1}, albus={"1": 0.2}), labels={"1": 0}, missed=0)]
        t = MT.top30_all(ex)
        m, a = t["model"], t["albus"]
        self.assertEqual((m["css_patients"], m["css_lesions"]), (1, 3))              # 2 called + 1 drawn
        self.assertEqual((m["css_patients_found"], m["css_lesions_in_top"]), (1, 1))  # model top 30 = ids 1..30: cand 1 in, 35 out
        self.assertEqual(m["unread_in_top"], 28); self.assertFalse(m["exact"])       # 28 of the 30 were never read
        self.assertEqual((a["css_lesions_in_top"], a["css_patients_found"]), (1, 1))  # albus top 30 = ids 11..40: 35 in
        ex[0]["labels"] = {"35": 1}; t = MT.top30_all(ex)
        self.assertEqual(t["model"]["css_patients_lost"], ["A"]); self.assertEqual(t["model_loses_vs_albus"], ["A"])

    def test_labelled_only_is_optimistic(self):
        """audit simulation: training-review reads label the top 30 + 5 + 5 of ALBUS; a model that pushes UNREAD cSS-free candidates into
        its top 30 looks perfect when only labelled candidates are ranked"""
        r = np.random.default_rng(1); ex_all, ex_lab = [], []
        for q in range(40):
            n = int(r.integers(66, 140)); truth = (r.random(n) < 0.04).astype(int)
            albus = truth * 1.5 + r.normal(0, 1, n); model = truth * 1.0 + r.normal(0, 1.4, n)
            order = np.argsort(-albus); read = set(order[:30].tolist()) | set(r.choice(order[30:60], 5, replace=False).tolist()) | set(r.choice(order[60:], min(5, n - 60), replace=False).tolist())
            lab = {str(i): int(truth[i]) for i in read}
            sc = dict(model={str(i): model[i] for i in range(n)}, albus={str(i): albus[i] for i in range(n)})
            ex_all.append(dict(patient=f"P{q}", scores=sc, labels={str(i): int(truth[i]) for i in range(n)}))
            ex_lab.append(dict(patient=f"P{q}", scores={k: {c: v[c] for c in lab} for k, v in sc.items()}, labels=lab))
        full, onlyl = MT.top30_all(ex_all)["model"], MT.top30_all(ex_lab)["model"]
        self.assertGreater(onlyl["css_lesions_in_top"] / max(onlyl["css_lesions"], 1), full["css_lesions_in_top"] / max(full["css_lesions"], 1))

    def test_nested_scores_unread_candidates(self):
        R = rows(n_pat=24, seed=2); lab = R[::2]; unl = [dict(r, y=None) for r in R[1::2]]
        rep, arr = NS.nested_crossfit(lab, k_outer=3, k_inner=3, seed=0, cnn_epochs=0, ablations=False, kinds=dict(char_kinds=["logistic"], image_kinds=[]), unlabelled=unl)
        self.assertEqual(len(arr["unlabelled_logit"]), len(unl)); self.assertGreater(np.isfinite(arr["unlabelled_logit"]).mean(), 0.9)
        t = MT.nested_top30(lab, arr, unl)
        self.assertIn("model", t); self.assertEqual(t["model"]["unread_in_top"] > 0, True)


class Weights(unittest.TestCase):
    def test_label_and_calibration_weights(self):
        R = [dict(patient="A", incl_p=1.0), dict(patient="A", incl_p=5 / 30), dict(patient="B"), dict(patient="B", incl_p="x")]
        np.testing.assert_allclose(MT.label_weights(R), [1.0, 6.0, 1.0, 1.0])
        self.assertIsNone(MT.calibration_weights([dict(patient="A"), dict(patient="B", incl_p=1)]))
        np.testing.assert_allclose(MT.calibration_weights(R), [1.0, 6.0, 1.0, 1.0])             # no patient cap in calibration
        many = [dict(patient="A")] * 40
        np.testing.assert_allclose(MT.training_weights(many), np.full(40, 0.5))                 # training keeps the patient cap
        for bad in (0, -0.2):                                                                   # review R4: a bad inclusion probability is refused
            with self.assertRaises(ValueError): MT.label_weights([dict(patient="A", incl_p=bad)])

    def test_same_threshold_rule_and_unbiased_calibration(self):
        R = rows(n_pat=40, per=(3, 60), seed=4)
        seen = []; real = MT.choose_thresholds
        def spy(y, p, g, seed=0): seen.append(len(y)); return real(y, p, g, seed)
        with mock.patch.object(MT, "choose_thresholds", side_effect=spy):
            m = MT.train_cycle(R, "v_t", seed=0, cnn_epochs=0, nested=True, recipe="frozen-v1")
        self.assertGreaterEqual(len(seen), 2)                                                   # the saved model AND the nested folds
        self.assertEqual(m["calibration"]["weights"], "unweighted (every label included with probability 1)")
        rel = m["intelligence"]["reliability"]                                                  # saved calibration on the development out-of-fold scores
        mean_pred = sum(b["mean_score"] * b["n"] for b in rel) / sum(b["n"] for b in rel)
        observed = sum(b["observed"] * b["n"] for b in rel) / sum(b["n"] for b in rel)
        self.assertLess(abs(mean_pred / observed - 1.0), 0.15, (mean_pred, observed))          # audit: the patient-capped fit was ~1.37 here


class Paired(unittest.TestCase):
    def test_verdicts(self):
        cm = dict(char=dict(logloss=0.4, auc=0.8, n=10), image=dict(logloss=None), math=dict(logloss=0.5))
        prev = dict(version="v1", component_metrics=dict(char=dict(logloss=0.9)))
        r = MT.module_report(cm, {}, prev, paired=dict(char=dict(delta=0.05, se=0.01, what="x")))
        self.assertEqual(r["NOX"]["verdict"], "worse")                                     # the cross-dataset difference (-0.5) would say "improved"
        r = MT.module_report(cm, {}, prev, paired=dict(char=dict(delta=-0.05, se=0.01, what="x")))
        self.assertEqual(r["NOX"]["verdict"], "improved")
        r = MT.module_report(cm, {}, prev, paired=dict(char=dict(delta=0.005, se=0.01, what="x")))
        self.assertEqual(r["NOX"]["verdict"], "no measurable change")
        r = MT.module_report(cm, {}, prev, paired={})
        self.assertEqual(r["NOX"]["verdict"], "not compared")

    def test_paired_modules_same_folds(self):
        R = rows(n_pat=20, seed=5); FID = MT.V.fold_ids(len(R), MT.folds(np.array([r["patient"] for r in R]), 5, 0, np.array([r["y"] for r in R], float)))
        prev = dict(features=dict(char=MT.CHAR[:3]), component_config=dict(NOX=dict(char_kind="logistic")))
        pm = MT.paired_modules(R, FID, prev, MT.CHAR, "logistic")
        self.assertIn("char", pm); self.assertIsNotNone(pm["char"]["delta"])


class Shortcut(unittest.TestCase):
    def test_unrelated_and_confounded(self):
        a = MT.acquisition_shortcut(rows(n_pat=60, seed=6, acq_confound=False))
        b = MT.acquisition_shortcut(rows(n_pat=60, seed=6, acq_confound=True))
        self.assertLess(abs(a["auc"] - 0.5), 0.2); self.assertFalse(a["shortcut"])
        self.assertGreater(b["auc"], 0.9); self.assertTrue(b["shortcut"])


class Recipe(unittest.TestCase):
    def test_frozen_recipe(self):
        R = rows(n_pat=24, seed=7)
        calls = []; real = MT._fit_image
        with mock.patch.object(MT, "_fit_image", side_effect=lambda *a, **k: calls.append(1) or real(*a, **k)):
            m = MT.train_cycle(R, "v_r", seed=0, cnn_epochs=3, nested=False, recipe="frozen-v1")
        self.assertEqual(calls, [])                                                             # LUMOS: no image model fitted at all
        self.assertEqual(m["recipe"]["name"], "frozen-v1"); self.assertEqual(m["recipe"]["seed_runs"], 5)
        self.assertEqual(m["discovery"]["chosen"], "stack_reg"); self.assertEqual(m["component_config"]["NOX"]["char_kind"], "logistic")
        self.assertIsNone(m["component_config"]["LUMOS"]["image_kind"]); self.assertIn("auc", m["acquisition_shortcut"])
        with self.assertRaises(ValueError): MT.train_cycle(R, "v_x", cnn_epochs=0, nested=False, recipe="nope")

    def test_extra_seeds_never_use_rejected_marks(self):
        """review B1: when the first fold seed rejects the NOX marks, the 4 extra seeds must get no marks either"""
        R = rows(n_pat=24, seed=9)
        XC = [dict(study=f"S{q:02d}", cand_id="missed_1", patient=f"P{q:02d}", y=1, char={k: 0.0 for k in MT.CHAR}) for q in range(24)]
        seen = []; real = MT.component_oof
        def spy(rs, **k):
            Z, fam = real(rs, **k)
            seen.append(len(k.get("char_extra") or []))
            if len(seen) == 1:
                fam.setdefault("char", {})["missed_marks"] = dict(used=False, reason="test: rejected by seed 0")
            return Z, fam
        with mock.patch.object(MT, "component_oof", side_effect=spy):
            MT.train_cycle(R, "v_b1", seed=0, cnn_epochs=0, nested=False, recipe="frozen-v1", char_extra=XC)
        self.assertEqual(len(seen), 5); self.assertGreater(seen[0], 0)
        self.assertEqual(seen[1:], [0, 0, 0, 0])


class NestedMarks(unittest.TestCase):
    def test_marks_redecided_per_outer_fold(self):
        R = rows(n_pat=24, seed=8)
        marks = [dict(study=f"S{q:02d}", cand_id="missed_1", patient=f"P{q:02d}", y=1, maps=np.zeros(IN_SHAPE, np.float32)) for q in range(24)]
        seen = []; real = MT.component_oof
        def spy(rs, **k):
            seen.append((set(str(r["patient"]) for r in rs), set(str(m["patient"]) for m in (k.get("image_extra") or [])), k.get("compare_marks")))
            return real(rs, **k)
        with mock.patch.object(MT, "component_oof", side_effect=spy):
            NS.nested_crossfit(R, k_outer=3, k_inner=3, cnn_epochs=0, ablations=False, kinds=dict(char_kinds=["logistic"], image_kinds=["pixel_logistic"]), image_extra=marks)
        self.assertEqual(len(seen), 3)
        for pats, mk, cm in seen:
            self.assertTrue(cm); self.assertTrue(mk <= pats)                                   # only the fold's outer-training patients' marks


if __name__ == "__main__":
    unittest.main()
