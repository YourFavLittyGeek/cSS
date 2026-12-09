"""FINAL JOB part T - the APP side of the training items (percival_gui, percival_view.js, review_web). Synthetic temporary projects only
(no patient data, never the live project). Isolated.

T13a a missing score_v4 is missing (None), never 0.0 - also for a feature cache written before the fix; the ALBUS recalibration leaves
     missing scores out of its fit.
T5   the training gather passes the UNREAD candidates of the development exams to train_cycle(unlabelled=...); Model Center shows
     unread_in_top; the top-30 completion read list (uncalled candidates inside the model's or ALBUS's top 30) reaches the reviewer.
T6   incl_p of each label from the sample plan that drew it (top 30 -> 1, ranks 31-60 -> 5/30, tail -> 5/n_tail); labels without a
     recorded plan get incl_p = 1 and are counted.
T7   component freeze follows the paired verdict (improved / first version only).
T9   recipe frozen-v1 by default; a change needs the typed phrase, a named person and a reason, and is logged.
T11  training-review reads never load PERCIVAL scores; they run in the blind initial read (read_phase initial, ai_visible False) and are
     primary ground truth; no score reaches the client.
T12  per-cycle paired report (new / previous / ALBUS, top 30, AUC + CI, calibration, stop rule) + detector-loss section from an optional
     percival/reports/detector_loss.json ("not available" when absent).
DX   Model Center: "needs more data" only after a passed diagnosis; otherwise "not working - see diagnosis" / "not diagnosed".
L4   a mark that ALBUS re-detected as a confirmed object teaches LUMOS with the object's patch; origin drawn / confirmed on the row.
T14  OPEN LOCKBOX ONCE: frozen model hash + sealed plan + typed phrase / name / reason; evaluates once, records, refuses a second opening.
T15  Model Center wording (D2: cycle models are experimental; acceptance only through the lockbox)."""
import os as _o, sys as _s; _s.path.insert(0, _o.path.dirname(_o.path.abspath(__file__))); import _isolation; _isolation.activate()  # Phase 0: test isolation (must stay first)
import copy
import json
import os
import shutil
import sys
import tempfile
import unittest
from unittest import mock

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
for p in (os.path.join(ROOT, "app"), os.path.join(ROOT, "scripts"), os.path.join(ROOT, "unified_engine"), ROOT, HERE):
    if p not in sys.path: sys.path.insert(0, p)
import percival_gui as PG                                     # noqa: E402
from uengine.percival import meta as MT                       # noqa: E402

src = lambda rel: open(os.path.join(ROOT, rel)).read()


def write(b, rel, text):
    p = os.path.join(b, rel); os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w") as f: f.write(text)
    return p


class PGBase(unittest.TestCase):
    """percival_gui on a temporary project (own CTX; restored afterwards)"""
    PATIENTS = ()

    def setUp(self):
        self.b = tempfile.mkdtemp(); self._ctx = dict(PG.CTX); self._store = dict(PG.STORE)
        self.SET = dict(features={})
        PG.STORE.update(ok=True, error="", migration=None)
        PG.init(B=self.b, SC=os.path.join(ROOT, "scripts"), SET=self.SET, patients=lambda: [dict(code=c, cohort="") for c in self.PATIENTS],
                is_reviewed=lambda c: False, label=lambda c: c, patient_of=lambda c: "P-" + c, fingerprint_of=lambda c: "",
                save_settings=lambda: None, notify=lambda *a: None, other_projects=lambda: [])

    def tearDown(self):
        PG.CTX.clear(); PG.CTX.update(self._ctx); PG.STORE.clear(); PG.STORE.update(self._store); PG._LCACHE.clear()
        shutil.rmtree(self.b, ignore_errors=True)


# ------------------------------------------------------------------ T13a
class T13aMissingScore(PGBase):
    PATIENTS = ("S1",)

    def test_score_v4_helper(self):
        import pandas as pd
        cols = ["cand_id", "score_v4"]
        self.assertIsNone(PG._score_v4(pd.Series(dict(cand_id=1)), ["cand_id"]))                 # no column
        self.assertIsNone(PG._score_v4(pd.Series(dict(cand_id=1, score_v4=np.nan)), cols))
        self.assertIsNone(PG._score_v4(pd.Series(dict(cand_id=1, score_v4="")), cols))
        self.assertIsNone(PG._score_v4(pd.Series(dict(cand_id=1, score_v4=np.inf)), cols))
        self.assertEqual(PG._score_v4(pd.Series(dict(cand_id=1, score_v4=0.0)), cols), 0.0)       # a real 0 stays 0
        self.assertEqual(PG._score_v4(pd.Series(dict(cand_id=1, score_v4=1.25)), cols), 1.25)

    def test_gather_keeps_missing_missing_also_from_an_old_cache(self):
        write(self.b, "review/S1_candidates.csv", "cand_id,score_v4,volume_mm3,hemi\n1,1.5,30,L\n2,,40,R\n3,0.0,50,L\n")
        with mock.patch.object(PG, "may_read", return_value=False):
            R = {r["cand_id"]: r for r in PG.gather("S1", labelled=False)}
            self.assertEqual((R[1]["math"], R[2]["math"], R[3]["math"]), (1.5, None, 0.0))
            C = json.load(open(PG.P("cache", "S1.json")))
            self.assertIsNone(next(r for r in C["rows"] if r["cand_id"] == 2)["math"])
            for r in C["rows"]:                                                    # a cache written before T13a: 0.0 for the missing score
                if r["cand_id"] == 2: r["math"] = 0.0
            json.dump(C, open(PG.P("cache", "S1.json"), "w"))
            R = {r["cand_id"]: r for r in PG.gather("S1", labelled=False)}
        self.assertIsNone(R[2]["math"]); self.assertEqual(R[3]["math"], 0.0)
        self.assertNotIn('else 0.0,', src("app/percival_gui.py")[src("app/percival_gui.py").index("def _gather("):][:6000])

    def test_consumers_cope_with_missing(self):
        from uengine.percival import component_api as CI
        from uengine.ml_component import MathRecalibration
        import _engine_fixtures as FX
        R = FX.rows(12, 10)
        for i, r in enumerate(R):
            if i % 6 == 0: r["math"] = None
        self.assertTrue(np.isnan(CI.ALBUS.features(R)["math"][0]))
        s = np.array([np.nan if r["math"] is None else r["math"] for r in R]); y = np.array([r["y"] for r in R], float)
        a = MathRecalibration().fit(s, y); m = np.isfinite(s); b = MathRecalibration().fit(s[m], y[m])
        self.assertAlmostEqual(a.a, b.a); self.assertAlmostEqual(a.b, b.b)                      # missing scores are left out of the fit
        self.assertTrue(np.isnan(a.logit(np.array([np.nan])))[0])
        M = MT.train_cycle(R, "v001", cnn_epochs=0, mins=dict(studies=1, candidates=1, per_class=1), nested=False)
        S = MT.score_rows(json.loads(json.dumps(M, default=float)), [dict(r) for r in R[:6]])
        self.assertEqual(len(S), 6)
        ex = MT.exams_for_top30(R[:10], np.zeros(10))
        self.assertTrue(np.isnan(ex[0]["scores"]["albus"]["1"]))                                # missing ALBUS score ranks last, never 0
        self.assertEqual(MT.top30_all(ex)["albus"]["css_patients"], MT.top30_all(ex)["model"]["css_patients"])


if __name__ == "__main__":
    unittest.main()
