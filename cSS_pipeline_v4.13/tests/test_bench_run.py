"""scripts/bench_run.py (HANDOVER_UNIVERSAL_BRAIN_WORK step A): clone-only guard, protocol labels, rows incl. unread, end-to-end run on a
synthetic clone (frozen folds reused, scorecard append-only, ALBUS row = score_v4 order). Synthetic data only. Isolated."""
import os as _o, sys as _s; _s.path.insert(0, _o.path.dirname(_o.path.abspath(__file__))); import _isolation; _isolation.activate()  # Phase 0: test isolation (must stay first)
import argparse
import json
import os
import pickle
import sys
import tempfile
import unittest

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "scripts")); sys.path.insert(0, os.path.join(ROOT, "unified_engine"))
import bench_run as BR   # noqa: E402
from uengine.percival import meta as MT   # noqa: E402

NOX_SIG = ["darkness_z", "edge_contrast", "pial_dist_mm", "cortex_frac"]


def fake_state(n_pat=30, per=12, seed=0):
    r = np.random.default_rng(seed); lab, unread, marks = [], [], []
    for p in range(n_pat):
        css = p % 2 == 0; st = f"Study-{p:03d}"
        for c in range(per):
            y = int(css and r.random() < 0.25)
            ch = {k: float(r.normal(1.2 * y, 1.0)) for k in NOX_SIG}
            ch.update(acq_field_t=1.5 if p % 3 == 0 else 3.0, acq_slice_mm=3.0 if p % 3 == 0 else 1.0)
            row = dict(patient=f"PAT-{p:03d}", study=st, cand_id=c + 1, math=float(np.exp(r.normal(0.6 * y, 0.7))), char=ch,
                       depth=r.normal(-y, 1.0, (7, 49, 17)).astype(np.float16))
            if y == 0 and r.random() < 0.25: unread.append(dict(row, y=None))
            else: lab.append(dict(row, y=float(y)))
        if css and p % 4 == 0: marks.append(dict(study=st, patient=f"PAT-{p:03d}", y=1.0))
    return dict(labelled=lab, unread=unread, marks=marks, cmarks=[], per={})


def make_clone(tmp, n_pat=30):
    W = os.path.join(tmp, "work"); T = os.path.join(W, "project")
    os.makedirs(os.path.join(T, "review")); os.makedirs(os.path.join(W, "state"))
    with open(os.path.join(W, "state", "prepare.json"), "w") as f: json.dump(dict(tool="p22_v1/1.0"), f)
    D = fake_state(n_pat)
    for p in range(n_pat):
        q = dict(acquisition=dict(field_T=1.5 if p % 3 == 0 else 3.0, slice_thickness_mm=3.0 if p % 3 == 0 else 1.0, sequence="SWI"))
        with open(os.path.join(T, "review", f"Study-{p:03d}_qc.json"), "w") as f: json.dump(q, f)
    with open(os.path.join(W, "state", "l_rows.pkl"), "wb") as f: pickle.dump(D, f)
    return W, T, D


class T(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="benchrun_"); self.live = os.path.join(self.tmp, "live"); os.makedirs(os.path.join(self.live, "review"))
        with open(os.path.join(self.live, "review", "x.csv"), "w") as f: f.write("x")

    def test_refuses_live_and_non_clone(self):
        with self.assertRaises(SystemExit): BR.check_clone(os.path.dirname(self.live), [self.live])          # W/project would wrap the live tree
        os.makedirs(os.path.join(self.tmp, "w2", "project", "review"))
        with self.assertRaises(SystemExit): BR.check_clone(os.path.join(self.tmp, "w2"), [self.live])        # no prepare.json -> not a clone
        with self.assertRaises(SystemExit): BR.check_clone(os.path.join(self.live, "w3"), [self.live])       # inside the live project
        W, T, _ = make_clone(self.tmp)
        self.assertEqual(BR.check_clone(W, [self.live]), T)

    def test_protocol_labels(self):
        P = lambda f, s: BR.protocol_of(dict(acquisition=dict(field_T=f, slice_thickness_mm=s)))
        self.assertEqual(P(1.5, 3.0), "1.5T3mm"); self.assertEqual(P(3, 1.0), "3T"); self.assertEqual(P(3, 3.0), "3T3mm"); self.assertEqual(P(1.5, 2.0), "1.5T")
        self.assertEqual(BR.protocol_of({}), "unknown")
        self.assertEqual(BR.protocol_of(dict(acquisition=dict(field_T=1.5), voxel_mm=[0.5, 0.5, 3.0])), "1.5T3mm")   # slice from the voxel

    def test_rows_include_unread_and_missed(self):
        W, T, D = make_clone(self.tmp); rows, missed = BR.build_rows(D, T)
        self.assertEqual(len(rows), len(D["labelled"]) + len(D["unread"]))
        self.assertEqual(sum(r["y"] is None for r in rows), len(D["unread"]))
        self.assertTrue(all(r["score_albus"] == r["math"] for r in rows))
        self.assertEqual(sum(missed.values()), len(D["marks"]))
        self.assertEqual({r["protocol"] for r in rows}, {"1.5T3mm", "3T"})

    def test_end_to_end_run(self):
        W, T, D = make_clone(self.tmp)
        a = argparse.Namespace(work=W, live=self.live, epochs=1, reps=1, skip_lumos=False)
        env0 = os.environ.get("CSS_BASE")
        self.assertEqual(BR.cmd_run(a), 0)
        self.assertEqual(os.environ.get("CSS_BASE"), env0)                    # the clone base is restored after the command
        out = os.path.join(T, "percival", "benchmark")
        for f in ("folds_v1.json", "scorecard.jsonl", "learning_curve_nox.json", "learning_curve_lumos_depth1.json", "protocol_holdout_nox.json",
                  "ablations_nox.json", "run_summary.json"):
            self.assertTrue(os.path.exists(os.path.join(out, f)), f)
        from uengine.percival import benchmark as BM
        R = BM.read_rows(os.path.join(out, "scorecard.jsonl")); names = [r["name"] for r in R]
        self.assertEqual(names[:3], ["albus", "nox", "frozen-v1"])
        self.assertIn("nox: full", names); self.assertIn("nox: without acquisition", names); self.assertIn("nox: without pial depth", names)
        # ALBUS row: model order == ALBUS order -> identical top 30; the denominator counts the drawn missed marks and the unread candidates are ranked
        al = R[0]; self.assertEqual(al["top30_model"], al["top30_albus"]); self.assertEqual(al["patients_lost_vs_albus"], [])
        rows, missed = BR.build_rows(D, T)
        ex = BM._exams(rows, [r["score_albus"] for r in rows])
        for st, e in zip(dict.fromkeys(r["study"] for r in rows), ex): e["missed"] = missed.get(st, 0)
        ref = MT.top30_all(ex, ("model", "albus"))
        self.assertEqual(al["top30_model"]["css_patients_found"], ref["model"]["css_patients_found"])
        self.assertEqual(al["top30_model"]["css_lesions"], sum(r["y"] == 1 for r in rows) + sum(missed.values()))
        S = json.load(open(os.path.join(out, "run_summary.json")))
        self.assertTrue(S["live_fingerprint_unchanged"]); self.assertGreater(S["unread"], 0)
        self.assertIn(S["learning_curve_nox"]["verdict"], ("still rising", "flat"))
        self.assertEqual(S["ablations_nox"]["without score_v4"]["skipped"], "no column matched")   # NOX has no score_v4 input
        # second run: the frozen fold file is read, never rewritten; scorecard rows are appended
        sha = json.load(open(os.path.join(out, "folds_v1.json")))["sha256"]; n = len(R)
        self.assertEqual(BR.cmd_run(argparse.Namespace(work=W, live=self.live, epochs=1, reps=1, skip_lumos=True)), 0)
        self.assertEqual(json.load(open(os.path.join(out, "folds_v1.json")))["sha256"], sha)
        R2 = BM.read_rows(os.path.join(out, "scorecard.jsonl")); self.assertEqual(len(R2), 2 * n); self.assertEqual(R2[:n], R)


if __name__ == "__main__":
    unittest.main()
