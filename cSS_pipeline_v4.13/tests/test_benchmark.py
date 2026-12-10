"""IDEAS_FROM_UNIVERSAL_BRAIN ideas 1 + 2: benchmark scorecard on frozen folds, component learning curve. Synthetic rows only. Isolated."""
import os as _o, sys as _s; _s.path.insert(0, _o.path.dirname(_o.path.abspath(__file__))); import _isolation; _isolation.activate()  # Phase 0: test isolation (must stay first)
import json
import zlib
import os
import sys
import tempfile
import unittest

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "unified_engine"))
from uengine.percival import benchmark as B, analysis as AN, lockbox   # noqa: E402


def cohort(n_pat=40, per=20, signal=1.5, seed=0, shuffle=False, unread_frac=0.3):
    r = np.random.default_rng(seed); rows = []
    for p in range(n_pat):
        css = p % 2 == 0
        for c in range(per):
            y = int(css and r.random() < 0.2)
            x = r.normal(signal * y, 1.0)
            rows.append(dict(patient=f"SYN-{p:03d}", study=f"SYN-{p:03d}-E1", cand_id=c, y=y, x=x, score_albus=r.normal(0.5 * y, 1.0),
                             protocol="1.5T3mm" if p % 3 == 0 else "3T"))
    if shuffle:
        ys = [q["y"] for q in rows]; r.shuffle(ys)
        for q, v in zip(rows, ys): q["y"] = v
    for q in rows:
        if q["y"] == 0 and r.random() < unread_frac: q["y"] = None
    return rows


def fit_x(tr, te, seed):
    """a tiny logistic on one feature (numpy): enough signal path for tests"""
    x = np.array([q["x"] for q in tr]); y = np.array([q["y"] for q in tr], float); w = b = 0.0
    for _ in range(200):
        p = 1 / (1 + np.exp(-(w * x + b))); w -= 0.1 * np.mean((p - y) * x); b -= 0.1 * np.mean(p - y)
    return [w * q["x"] + b for q in te]


def albus(tr, te, seed): return [q["score_albus"] for q in te]


class T(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="bench_"); self.rows = cohort()
        self.F = B.make_folds(self.rows, lockbox_base=self.tmp)

    def test_folds_deterministic_and_frozen(self):
        F2 = B.make_folds(cohort(), lockbox_base=self.tmp); self.assertEqual(self.F["sha256"], F2["sha256"])
        p = os.path.join(self.tmp, "bench", "folds_v1.json"); B.save_folds(self.F, p)
        self.assertEqual(B.load_folds(p)["sha256"], self.F["sha256"])
        with self.assertRaises(FileExistsError): B.save_folds(self.F, p)
        d = json.load(open(p)); d["assignment"]["0"]["SYN-000"] = (d["assignment"]["0"]["SYN-000"] + 1) % 5
        json.dump(d, open(p, "w"))
        with self.assertRaises(ValueError): B.load_folds(p)
        for s in self.F["seeds"]: self.assertEqual(set(self.F["assignment"][str(s)]), set(self.F["patients"]))

    def test_lockbox_patient_refused(self):
        plan = os.path.join(self.tmp, "plan.txt"); open(plan, "w").write("plan")
        lockbox.seal(["SYN-003"], plan, by="tester", reason="synthetic test", confirm=lockbox.CONFIRM, base=self.tmp)
        with self.assertRaises(lockbox.LockboxViolation): B.make_folds(self.rows, lockbox_base=self.tmp)

    def test_row_repeatable_and_signal(self):
        a = B.score_row("x", self.rows, self.F, fit_x, consts={"c": 1}); b = B.score_row("x", self.rows, self.F, fit_x, consts={"c": 1})
        self.assertEqual(json.dumps(a, sort_keys=True, default=float), json.dumps(b, sort_keys=True, default=float))
        self.assertGreater(a["auc_mean"], 0.75)
        self.assertIn("1.5T3mm", a["subgroups"]); self.assertIn("3T", a["subgroups"])
        self.assertEqual(a["top30_model"]["css_patients"], a["top30_albus"]["css_patients"])
        p = os.path.join(self.tmp, "bench", "scorecard.jsonl"); B.append_row(p, a); B.append_row(p, B.score_row("albus", self.rows, self.F, albus, consts={"c": 1}))
        self.assertEqual([r["name"] for r in B.read_rows(p)], ["x", "albus"])

    def test_processor_hash_changes(self):
        c = B.processor_constants(); h = B.processor_hash(c)
        c2 = dict(c, z_clip=[-7.0, 4.0]); self.assertNotEqual(h, B.processor_hash(c2))
        self.assertNotEqual(h, B.processor_hash(c, detector_version="other"))
        self.assertEqual(h, B.processor_hash(B.processor_constants()))

    def test_missed_marks_in_denominator(self):
        st = self.rows[0]["study"]
        a = B.score_row("x", self.rows, self.F, fit_x, consts={}); b = B.score_row("x", self.rows, self.F, fit_x, consts={}, missed={st: 2})
        self.assertEqual(b["top30_model"]["css_lesions"], a["top30_model"]["css_lesions"] + 2)

    def test_grades(self):
        g = {"A": (0, 1), "B": (2, 2), "C": (1, 0)}
        self.assertAlmostEqual(B.grade_agreement(g, g)["kappa_hemisphere"], 1.0)
        self.assertEqual(B.grade_agreement(g, {"Z": (0, 0)})["n_patients"], 0)

    def test_learning_curve_rising_and_flat(self):
        rows = cohort(n_pat=60, signal=1.0, seed=3); F = B.make_folds(rows, lockbox_base=self.tmp)
        LC = AN.component_learning_curve(rows, F, fit_x, fractions=(0.1, 1.0), reps=3)
        self.assertGreater(LC["points"][-1]["auc_mean"], 0.65)
        self.assertGreaterEqual(LC["points"][-1]["n_train_patients"], LC["points"][0]["n_train_patients"])
        sh = cohort(n_pat=60, signal=1.0, seed=3, shuffle=True); Fs = B.make_folds(sh, lockbox_base=self.tmp)
        LS = AN.component_learning_curve(sh, Fs, fit_x, fractions=(0.5, 1.0), reps=3)
        self.assertLess(abs(LS["points"][-1]["auc_mean"] - 0.5), 0.12)

    def test_learning_curve_same_test_patients(self):
        seen = {}
        def spy(tr, te, seed):
            key = tuple(sorted({q["patient"] for q in te})); seen.setdefault(key, set()).add(len({q["patient"] for q in tr})); return fit_x(tr, te, seed)
        AN.component_learning_curve(self.rows, self.F, spy, fractions=(0.25, 1.0), reps=2)
        self.assertEqual(len(seen), self.F["k"])                         # exactly k distinct test sets, reused at every fraction
        self.assertTrue(all(len(v) >= 2 for v in seen.values()))         # with different training sizes

    def test_protocol_holdout(self):
        H = B.protocol_holdout(self.rows, fit_x, lockbox_base=self.tmp)
        self.assertEqual(sorted(H), ["1.5T3mm", "3T"])
        for v in H.values(): self.assertGreater(v["auc"], 0.7)            # signal shared across protocols -> transfers
        # a protocol-specific shortcut: signal only exists in 3T; 1.5T3mm test falls to chance when trained on 3T alone
        rows = cohort(seed=7)
        for q in rows:
            if q["protocol"] == "1.5T3mm": q["x"] = float(np.random.default_rng(zlib.crc32(q["study"].encode()) + q["cand_id"]).normal())
        H2 = B.protocol_holdout(rows, fit_x, lockbox_base=self.tmp)
        self.assertLess(abs(H2["1.5T3mm"]["auc"] - 0.5), 0.15)
        bad = [dict(q) for q in self.rows]; bad[0]["protocol"] = "3T" if bad[0]["protocol"] != "3T" else "1.5T3mm"
        with self.assertRaises(ValueError): B.protocol_holdout(bad, fit_x, lockbox_base=self.tmp)

    def test_ablation_rows(self):
        def make_fit(cols):
            def f(tr, te, seed):
                if "x" in cols: return fit_x(tr, te, seed)
                return [0.0 for _ in te]
            return f
        R = B.ablation_rows(self.rows, self.F, make_fit, ["x", "acq_te_ms"], consts={},
                            ablations={"without x": lambda c: c == "x", "without acquisition": lambda c: c.startswith("acq_"), "none": lambda c: False})
        by = {r["name"]: r for r in R}
        self.assertGreater(by["full"]["auc_mean"], 0.75); self.assertLess(by["without x"]["auc_mean"], 0.6)
        self.assertEqual(by["without acquisition"]["removed"], ["acq_te_ms"]); self.assertEqual(by["none"]["skipped"], "no column matched")


if __name__ == "__main__":
    unittest.main()
