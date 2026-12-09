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


# ------------------------------------------------------------------ T5
NODE = shutil.which("node")


def js_fn(name, end_marker):
    js = src("app/percival_view.js"); a = js.index(f"function {name}("); b = js.index(end_marker, a); return js[a:b]


def run_js(code):
    import subprocess
    return subprocess.run([NODE, "-e", code], capture_output=True, text=True, timeout=30)


class T5Unread(PGBase):
    PATIENTS = ("S1",)

    def test_unlabelled_rows(self):
        g = {1: dict(cand_id=1, y=1, test=False), 2: dict(cand_id=2, test=False), 3: dict(cand_id=3, y=0, test=False), 4: dict(cand_id=4, test=True)}
        U = PG.unlabelled_rows(g, {1})
        self.assertEqual(sorted(r["cand_id"] for r in U), [2, 3]); self.assertTrue(all("y" not in r for r in U))

    def test_train_wiring(self):
        s = src("app/percival_gui.py"); i = s.index("def _train(reason):"); body = s[i:s.index("\ndef ", i + 10)]
        self.assertTrue("UL += unlabelled_rows(g, used)" in body and "unlabelled=UL" in body)
        self.assertIn('M["data"]["unlabelled_candidates"] = len(UL)', body)

    def _project(self):
        lines = ["cand_id,score_v4"] + [f"{i},{100 - i}" for i in range(1, 41)]          # ALBUS order = candidate number
        write(self.b, "review/S1_candidates.csv", "\n".join(lines) + "\n")
        sc = [dict(cand_id=i, percival_score=float(i)) for i in range(1, 41)]            # PERCIVAL order = reversed
        PG._js(PG.P("scores", "S1.json"), dict(model="v001", candidates=sc))
        called = {i: dict(kind="css", y=1) for i in range(1, 26)}                          # 1-25 called
        return mock.patch.object(PG, "label_summary", return_value=dict(detail=called, n_missed=0)), mock.patch.object(PG, "_partition", return_value="development")

    def test_completion_list_and_reviewer_file(self):
        a, b = self._project()
        with a, b:
            R = PG.completion_read()
            self.assertEqual(R["n_studies"], 1)
            ids = {c["cand_id"]: c["in_top_of"] for c in R["studies"][0]["candidates"]}
            self.assertEqual(set(ids), set(range(26, 41)))                                      # ALBUS top 30 = 1-30, PERCIVAL top 30 = 11-40
            self.assertEqual(ids[27], ["ALBUS", "PERCIVAL"]); self.assertEqual(ids[35], ["PERCIVAL"])
            r = PG.completion_publish(); self.assertTrue(r["ok"]); self.assertEqual(r["n_candidates"], 15)
        f = json.load(open(os.path.join(self.b, "review", "S1_completion_read.json")))
        self.assertEqual(f["cand_ids"], list(range(26, 41))); self.assertNotIn("percival_score", json.dumps(f))   # ids only, no score
        import review_web as RW
        old = (RW.B, RW.TRAIN_REVIEW)
        try:
            RW.B = self.b; RW.TRAIN_REVIEW = False; self.assertEqual(RW.completion_ids("S1"), set())   # outside training-review mode: nothing
            RW.TRAIN_REVIEW = True; self.assertEqual(RW.completion_ids("S1", range(1, 31)), set(range(26, 31)))
            class S: sid = "S1"; df = __import__("pandas").DataFrame(dict(cand_id=list(range(1, 101))))
            sh = RW.shown_ids(S(), blind=False)
            self.assertTrue(set(range(26, 41)) <= sh and set(range(1, 31)) <= sh)
        finally:
            RW.B, RW.TRAIN_REVIEW = old
            for x in ("S1_sample_plan.json",): 
                if os.path.exists(os.path.join(self.b, "review", x)): os.remove(os.path.join(self.b, "review", x))
        with mock.patch.object(PG, "label_summary", return_value=dict(detail={i: {} for i in range(1, 41)}, n_missed=0)), \
             mock.patch.object(PG, "_partition", return_value="development"):
            PG.completion_publish()
        self.assertFalse(os.path.exists(os.path.join(self.b, "review", "S1_completion_read.json")))   # list empty -> file removed

    def test_test_partition_and_unreviewed_never_listed(self):
        a, b = self._project()
        with a, mock.patch.object(PG, "_partition", return_value="test"): self.assertEqual(PG.completion_read()["n_studies"], 0)
        with b, mock.patch.object(PG, "label_summary", return_value=dict(detail={}, n_missed=0)): self.assertEqual(PG.completion_read()["n_studies"], 0)

    def test_routes(self):
        s = src("app/css_app.py")
        self.assertIn('if op == "completion_read": return PG.completion_read()', s); self.assertIn('if op == "completion_publish": return PG.completion_publish()', s)

    @unittest.skipIf(NODE is None, "node is not installed")
    def test_model_center_shows_unread(self):
        f = js_fn("pvTop30", "\nasync function pvCompletion")
        T = dict(model=dict(css_patients=4, css_patients_found=3, css_lesions=9, css_lesions_in_top=7, unread_in_top=5, exams_with_unread_in_top=2, exact=False),
                 albus=dict(css_patients=4, css_patients_found=4, css_lesions=9, css_lesions_in_top=8, unread_in_top=0, exams_with_unread_in_top=0, exact=True),
                 model_loses_vs_albus=["P1"])
        r = run_js("const esc=x=>String(x);" + f + f";process.stdout.write(pvTop30({json.dumps(dict(nested=dict(top30=T), data=dict(unlabelled_candidates=12)))}))")
        self.assertEqual(r.returncode, 0, r.stderr); h = r.stdout
        self.assertIn('data-pv="unread-PERCIVAL">5<', h); self.assertIn('data-pv="unread-ALBUS">0<', h); self.assertIn("not exact", h)
        self.assertIn("1 cSS patient(s) found by ALBUS but not by PERCIVAL", h)
        r = run_js("const esc=x=>String(x);" + f + ";process.stdout.write(pvTop30({data:{}}))")
        self.assertIn("trained before", r.stdout)
        T0 = dict(T, model=dict(T["model"], unread_in_top=0, exact=True))                       # unlabelled not supplied: never "0 unread / exact"
        r = run_js("const esc=x=>String(x);" + f + f";process.stdout.write(pvTop30({json.dumps(dict(nested=dict(top30=T0), data={}))}))")
        self.assertIn("unread candidates not scored", r.stdout); self.assertNotIn(">exact<", r.stdout); self.assertNotIn('unread-PERCIVAL">0<', r.stdout)

    def test_bad_incl_p_record_never_passed_on(self):
        write(self.b, "review/S1_final_Dr_A.json", json.dumps(dict(reviewer="Dr A", sample_plan="x", incl_p={"1": 0, "2": -1, "3": "nan", "4": 0.5})))
        of, _ = PG.label_inclusion("S1")
        self.assertEqual([of(i, "Dr A") for i in (1, 2, 3, 4)], [(1.0, "outside_sample")] * 3 + [(0.5, "sample_plan")])


# ------------------------------------------------------------------ T6
class T6Inclusion(PGBase):
    PATIENTS = ("S1",)

    def test_plan_incl_p(self):
        import review_web as RW
        P = RW.sample_plan("SX", list(range(1, 101)), write=False); m = RW.plan_incl_p(P)
        self.assertEqual(len(m), 40)
        for i in P["top"]: self.assertEqual(m[str(i)], 1.0)
        for i in P["mid"]: self.assertAlmostEqual(m[str(i)], 5 / 30)
        for i in P["tail"]: self.assertAlmostEqual(m[str(i)], 5 / 40)
        P = RW.sample_plan("SY", list(range(1, 51)), write=False); m = RW.plan_incl_p(P, completion=[45])
        for i in P["mid"]: self.assertAlmostEqual(m[str(i)], 1.0 if i == 45 else 5 / 20)
        self.assertEqual(RW.plan_incl_p(RW.sample_plan("SZ", list(range(1, 21)), write=False)), {str(i): 1.0 for i in range(1, 21)})
        self.assertIn('fin["incl_p"] = plan_incl_p(', src("scripts/review_web.py"))

    def test_label_inclusion_sources(self):
        of, info = PG.label_inclusion("S1")
        self.assertEqual(of(3, "Dr A"), (1.0, "no_plan")); self.assertEqual(info["training_review_reads"], 0)
        write(self.b, "review/S1_final_Dr_A.json", json.dumps(dict(reviewer="Dr A", sample_plan="review/S1_sample_plan.json",
                                                                       incl_p={"1": 1.0, "35": 5 / 30, "80": 0.125})))
        write(self.b, "review/S1_final_Dr_B.json", json.dumps(dict(reviewer="Dr B")))                      # a full read
        of, info = PG.label_inclusion("S1")
        self.assertEqual(info["training_review_reads"], 1)
        self.assertEqual(of(1, "Dr A"), (1.0, "sample_plan")); self.assertAlmostEqual(of(35, "Dr A")[0], 5 / 30)
        self.assertEqual(of(80, "Dr A"), (0.125, "sample_plan"))
        self.assertEqual(of(50, "Dr A"), (1.0, "outside_sample"))                                         # opened outside the sample
        self.assertEqual(of(35, "Dr B"), (1.0, "full_read"))
        self.assertAlmostEqual(of(35, "")[0], 5 / 30)                                                     # consensus label: the study's plan
        self.assertEqual(of("missed_3", "Dr A"), (1.0, "full_read"))

    def test_plan_recomputed_when_the_final_has_no_map(self):
        import review_web as RW
        old = RW.B
        try:
            RW.B = self.b; P = RW.sample_plan("S1", list(range(1, 101)), write=True)
        finally: RW.B = old
        write(self.b, "review/S1_final_Dr_A.json", json.dumps(dict(reviewer="Dr A", sample_plan="review/S1_sample_plan.json")))
        of, _ = PG.label_inclusion("S1")
        self.assertAlmostEqual(of(P["mid"][0], "Dr A")[0], 5 / 30); self.assertAlmostEqual(of(P["tail"][0], "Dr A")[0], 5 / 40)

    def test_train_wiring_and_engine_weight(self):
        s = src("app/percival_gui.py"); i = s.index("def _train(reason):"); body = s[i:s.index("\ndef ", i + 10)]
        self.assertIn("incl_p=_ip, incl_source=_is", body); self.assertIn('M["data"]["inclusion"] = dict(by_source=INCL', body)
        self.assertIn("labels without a recorded sample plan count as included with probability 1", body)
        self.assertEqual(list(MT.label_weights([dict(incl_p=5 / 30), dict(incl_p=1.0), dict()])), [6.0, 1.0, 1.0])


# ------------------------------------------------------------------ T7
class T7PairedFreeze(PGBase):
    def test_rule(self):
        A = PG.freeze_allowed
        self.assertTrue(A(dict(verdict="first version"))[0])
        self.assertTrue(A(dict(verdict="improved", comparison="paired: same patients, same folds (T7)"))[0])
        for mr in (dict(verdict="improved"), dict(verdict="worse", comparison="paired"), dict(verdict="no measurable change", comparison="paired"),
                   dict(verdict="not compared"), dict(verdict="not improved"), dict(verdict="not evaluable"), {}, None):
            self.assertFalse(A(mr)[0], mr)

    def test_freeze_uses_the_paired_verdict(self):
        from uengine.percival import component_registry as CR
        import _engine_fixtures as FX
        MINS = dict(studies=1, candidates=1, per_class=1)
        M1 = MT.train_cycle(FX.rows(10, 10), "v001", cnn_epochs=0, mins=MINS, nested=False)
        M2 = MT.train_cycle(FX.rows(12, 10, seed=4), "v002", cnn_epochs=0, mins=MINS, nested=False, previous=json.loads(json.dumps(M1, default=float)))
        nox = M2["modules"]["NOX"]; self.assertIn("paired", nox.get("comparison", "")); self.assertIn(nox["verdict"], ("improved", "worse", "no measurable change"))
        for verdict, ok in (("worse", False), ("no measurable change", False), ("improved", True)):
            M = copy.deepcopy(M2); M["modules"]["NOX"]["verdict"] = verdict
            PG._js(PG.P("registry", "v002", "model.json"), M)
            r = PG.component_freeze("NOX", "Dr A", "freeze", CR.CONFIRM)
            self.assertEqual(r["ok"], ok, (verdict, r))
            if ok: CR.rollback(PG.P(), "NOX", "Dr A", "undo", CR.CONFIRM)
            else: self.assertIn("not adopted", r["error"])
        M = copy.deepcopy(M2); M["modules"]["NOX"].pop("comparison"); M["modules"]["NOX"]["verdict"] = "improved"     # old unpaired 'improved'
        PG._js(PG.P("registry", "v002", "model.json"), M)
        r = PG.component_freeze("NOX", "Dr A", "freeze", CR.CONFIRM); self.assertFalse(r["ok"]); self.assertIn("unpaired", r["error"])

    def test_screen_shows_paired(self):
        js = src("app/percival_view.js")
        self.assertIn("paired: same patients, same folds", js); self.assertIn("worse - previous version kept", js); self.assertIn("no measurable change - previous version kept", js)


# ------------------------------------------------------------------ T9
class T9Recipe(PGBase):
    def test_default_is_frozen_v1(self):
        R = PG.recipe_state(); self.assertEqual(R["name"], "frozen-v1"); self.assertTrue(R["is_default"])
        self.assertEqual(PG.current_recipe(), "frozen-v1"); self.assertIn("per-cycle", R["options"]); self.assertEqual(R["spec"]["meta"], "stack_reg")

    def test_change_needs_phrase_name_reason_and_is_logged(self):
        from uengine import event_log as EV
        for args in (("per-cycle", "Dr A", "why", "change recipe"), ("per-cycle", "", "why", PG.RECIPE_CONFIRM), ("per-cycle", "percival", "why", PG.RECIPE_CONFIRM),
                     ("per-cycle", "Dr A", "  ", PG.RECIPE_CONFIRM), ("bogus", "Dr A", "why", PG.RECIPE_CONFIRM), ("frozen-v1", "Dr A", "why", PG.RECIPE_CONFIRM)):
            r = PG.recipe_set(*args); self.assertFalse(r["ok"], args)
        self.assertEqual(PG.current_recipe(), "frozen-v1"); self.assertFalse(os.path.exists(PG.P("recipe.json")))
        r = PG.recipe_set("per-cycle", "Dr A", "recipe review after cycle 2", PG.RECIPE_CONFIRM); self.assertTrue(r["ok"], r)
        self.assertIsNone(PG.current_recipe()); self.assertEqual(PG.recipe_state()["set_by"], "Dr A")
        ev = [e for e in EV.read(PG.P()) if e["type"] == "config_changed" and e["payload"].get("recipe")]
        self.assertEqual(ev[-1]["payload"], dict(recipe="per-cycle", previous="frozen-v1", reason="recipe review after cycle 2")); self.assertEqual(ev[-1]["actor"], "Dr A")
        self.assertTrue(PG.recipe_set("frozen-v1", "Dr A", "back", PG.RECIPE_CONFIRM)["ok"])
        self.assertEqual(len(open(PG.P("recipe_history.jsonl")).read().splitlines()), 2); self.assertEqual(PG.current_recipe(), "frozen-v1")

    def test_wiring(self):
        s = src("app/percival_gui.py"); i = s.index("def _train(reason):"); body = s[i:s.index("\ndef ", i + 10)]
        self.assertIn("RCP = current_recipe()", body); self.assertIn("unlabelled=UL, recipe=RCP)", body)
        a = src("app/css_app.py"); self.assertIn('if op == "recipe": return PG.recipe_state()', a); self.assertIn('if op == "recipe_set": return PG.recipe_set(', a)

    @unittest.skipIf(NODE is None, "node is not installed")
    def test_card(self):
        f = js_fn("pvRecipeCard", "\nasync function pvRecipe(")
        r = run_js("const esc=x=>String(x??'');" + f + f";process.stdout.write(pvRecipeCard({json.dumps(PG.recipe_state())}))")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn('data-pv="recipe-name">frozen-v1<', r.stdout); self.assertIn("type CHANGE RECIPE", r.stdout); self.assertIn("default", r.stdout)


# ------------------------------------------------------------------ T11
def build_train_study(b, sid="S1", n=70):
    """a synthetic study with n candidates (ids 1..n = detector rank) + sentinel AI files that must never reach a training-review read"""
    import nibabel as nib
    import pandas as pd
    for d in ("review", "data", "work", "percival/scores", "home"): os.makedirs(os.path.join(b, d), exist_ok=True)
    sh = (60, 48, 24); I = np.full(sh, 100.0, np.float32); lab = np.zeros(sh, np.int16); rows = []
    for k in range(n):
        cid = k + 1; i, j, z = 2 + 4 * (k % 14), 2 + 9 * ((k // 14) % 5), 4 + 8 * (k // 70)
        lab[i:i + 2, j:j + 3, z:z + 2] = cid; I[lab == cid] = 40.0
        rows.append(dict(cand_id=cid, hemi="L" if k % 2 else "R", region="ctx-lh-postcentral", volume_mm3=float((lab == cid).sum()), vox_i=i, vox_j=j + 1,
                         vox_k=z, extent_mm=3.0, n_slices=2, score_v4=float(100 - k), css_evidence=0.5, vein_evidence=0.2))
    nib.save(nib.Nifti1Image(I, np.eye(4)), os.path.join(b, "data", f"{sid}_swi.nii"))
    nib.save(nib.Nifti1Image(lab, np.eye(4)), os.path.join(b, "review", f"{sid}_candidates.nii.gz"))
    pd.DataFrame(rows).to_csv(os.path.join(b, "review", f"{sid}_candidates.csv"), index=False)
    json.dump(dict(model="SENTINEL_PERCIVAL_MODEL", candidates=[dict(cand_id=c["cand_id"], percival_score=12.3456) for c in rows]),
              open(os.path.join(b, "percival", "scores", f"{sid}.json"), "w"))
    json.dump(dict(multifocality_0_4="SENTINEL_AI_SCORE"), open(os.path.join(b, "review", f"{sid}_score_ai.json"), "w"))
    return rows


class T11TrainingReviewBlind(unittest.TestCase):
    def setUp(self):
        self.b = tempfile.mkdtemp(); self.rows = build_train_study(self.b)

    def tearDown(self): shutil.rmtree(self.b, ignore_errors=True)

    def test_training_review_read_is_blind_primary_and_gets_no_score(self):
        from test_phase3a2_blind import Server
        import review_io as RIO
        import review_roles as RR
        import call_ledger as CL
        LEAK = ("SENTINEL_PERCIVAL", "SENTINEL_AI_SCORE", "12.3456")
        srv = Server(self.b, "--train-review")
        try:
            st, body = srv.raw("GET", "/api/meta?study=S1&reviewer=Dr%20A"); m = json.loads(body)
            self.assertTrue(m["blind"]); self.assertTrue(m["train_review"]); self.assertIsNone(m["percival"]); self.assertIsNone(m["ai_score"])
            for x in LEAK: self.assertNotIn(x, body.decode())
            ins = m["cands"]                                                                          # owner 2026-12-09: membership hidden in the
            self.assertEqual(len(ins), 40)                                                            # blind read - only the sample (top 30 + 5 + 5)
            self.assertTrue(all("prio" not in c for c in ins)); self.assertEqual(m["budget"], 0)      # is sent: no in-sample / below-budget mark, no rank
            for x in ("in_sample", "below_budget", "training sample", '"rank"'): self.assertNotIn(x, body.decode())
            st, lb = srv.raw("GET", "/api/labels?study=S1&reviewer=Dr%20A")                          # the 30 unsampled candidates are not painted
            L = np.frombuffer(lb, "<u2"); self.assertEqual(sorted(set(L[L > 0].tolist())), sorted(c["id"] for c in ins))
            hidden = next(k for k in range(1, 200) if k not in {c["id"] for c in ins})
            self.assertIn("error", srv.post("/api/call", dict(study="S1", reviewer="Dr A", cand_id=hidden, call="cSS")))
            st, body = srv.raw("GET", "/api/second_look?study=S1&reviewer=Dr%20A"); self.assertNotIn("SENTINEL", body.decode())
            for k, c in enumerate(ins): srv.post("/api/call", dict(study="S1", reviewer="Dr A", cand_id=c["id"], call="cSS" if k == 0 else "Normal"))
            r = srv.post("/api/finish", dict(study="S1", reviewer="Dr A", final=True))
            self.assertTrue(r.get("initial_complete"), r); self.assertIsNone(r.get("ai_score"))
            for x in LEAK: self.assertNotIn(x, json.dumps(r))
            self.assertEqual(srv.post("/api/unblind", dict(study="S1", reviewer="Dr A"))["read_phase"]["phase"], "second_look")
            st, body = srv.raw("GET", "/api/meta?study=S1&reviewer=Dr%20A"); m2 = json.loads(body)
            self.assertFalse(m2["blind"]); self.assertIsNone(m2["percival"]); self.assertIsNone(m2["ai_score"])  # second look in training mode: still no score
            self.assertEqual(len(m2["cands"]), 70); self.assertEqual(sum(c["prio"]["in_sample"] for c in m2["cands"]), 40)   # membership shown after the read
            self.assertEqual(sum(c["prio"]["below_budget"] for c in m2["cands"]), 30)
            self.assertNotIn("SENTINEL_PERCIVAL", body.decode())
        finally: srv.stop()
        fin = json.load(open(os.path.join(self.b, "review", "S1_final_Dr_A.json")))
        self.assertEqual((fin["read_phase"], fin["ai_visible"], fin["n_shown"], fin["shown_all_called"]), ("initial", False, 40, True))
        self.assertIn("sample_plan", fin); self.assertEqual(len(fin["incl_p"]), 40)
        self.assertEqual(sorted(set(round(v, 4) for v in fin["incl_p"].values())), [round(5 / 30, 4), 0.5, 1.0])                      # n = 70: tail 5 of 10
        ev, _ = RIO.read_journal(RIO.journal_path(self.b, "S1", "Dr A"))
        calls = [e for e in ev if e.get("kind") == "call"]
        self.assertEqual(len(calls), 40); self.assertTrue(all((e["read_phase"], e["ai_visible"]) == ("initial", False) for e in calls))
        RR.set_role(self.b, "Dr A", "expert", "test fixture", "synthetic expert reviewer (test)", RR.CONFIRM_ROLE)
        E = CL.effective(self.b, "S1")
        got = [r for r in E["rows"] if r.get("history")]
        self.assertEqual(len(got), 40)
        self.assertTrue(all(r["provenance_class"] == "verified_blind_post_3A" and r["primary_eligible"] for r in got), [r.get("provenance_class") for r in got][:3])

    def test_source_rules(self):
        s = src("scripts/review_web.py")
        self.assertIn("no_ai = blind or TRAIN_REVIEW", s); self.assertIn('if TRAIN_REVIEW: return set(sample_plan(s.sid, ids)["shown"])', s)
        self.assertIn("ai_score=None if blind or TRAIN_REVIEW else ai_score(s))", s)


# ------------------------------------------------------------------ T12 + diagnosis rule
def fake_model(v, auc, ci, found, of=10, trained=("S1", "S2"), cm=None, recipe=None):
    return dict(version=v, created="2026-12-09", data=dict(trained_on=list(trained), unlabelled_candidates=5,
                inclusion=dict(by_source=dict(sample_plan=30, no_plan=4), without_recorded_plan=4)),
                nested=dict(percival=dict(auc=auc, auc_ci=ci, calib_slope=0.9, calib_intercept=-0.1, brier=0.1, n=100),
                            ablation={"ALBUS alone": dict(auc=0.7, auc_ci=[0.6, 0.8], calib_slope=1.0, n=100, vs_percival=dict(delta_auc=-0.1, ci=[-0.2, 0.0]))},
                            top30=dict(model=dict(css_patients=of, css_patients_found=found, css_lesions=20, css_lesions_in_top=15, unread_in_top=0, exact=True),
                                       albus=dict(css_patients=of, css_patients_found=8, css_lesions=20, css_lesions_in_top=12, unread_in_top=2, exact=False),
                                       model_loses_vs_albus=[]), support=dict(patients=12)),
                component_metrics=cm or dict(char=dict(auc=0.8, auc_ci=[0.7, 0.9]), image=dict(auc=0.5, auc_ci=[0.4, 0.6])),
                recipe=recipe or dict(name=None))


class T12CycleReport(PGBase):
    def reg(self, *models):
        for M in models: PG._js(PG.P("registry", M["version"], "model.json"), M)

    def test_no_model_and_detector_loss_absent(self):
        R = PG.cycle_report(); self.assertFalse(R["available"])
        self.assertEqual(R["detector_loss"]["text"], "not available"); self.assertFalse(R["detector_loss"]["available"])

    def test_detector_loss_file(self):
        T = {"lesions": 139, "patients": 54, "by_bucket": {"shown": {"lesions": 71, "patients": 40}, "never_generated:darkness": {"lesions": 26, "patients": 15}},
             "shown": 71, "shown_top30": 60, "shown_top50": 66, "patients_with_a_shown_lesion": 40, "patients_with_a_lesion_in_top30": 38, "whole_exam_lost": ["X"]}
        PG._js(PG.P("reports", "detector_loss.json"), dict(run_at="2026-12-09", label="development", tables={"BASE": {"free_read": {"all": T, "excluding_Study-027": T}}}))
        D = PG.detector_loss_section(); self.assertTrue(D["available"]); self.assertEqual(len(D["rows"]), 2)
        r = D["rows"][0]; self.assertEqual((r["arm"], r["source"], r["lesions"], r["patients"], r["whole_exam_lost"]), ("BASE", "free_read", 139, 54, 1))
        self.assertEqual(r["by_bucket"]["never_generated:darkness"]["lesions"], 26)
        PG._js(PG.P("reports", "detector_loss.json"), dict(something="else"))
        self.assertEqual(PG.detector_loss_section()["text"], "not available")
        self.assertNotIn("subprocess", src("app/percival_gui.py")[src("app/percival_gui.py").index("def detector_loss_section"):src("app/percival_gui.py").index("def cycle_report")])

    def test_report_rows_and_stop_rule(self):
        self.reg(fake_model("v001", 0.80, [0.75, 0.85], 6, trained=("S1",)), fake_model("v002", 0.81, [0.76, 0.86], 6), fake_model("v003", 0.80, [0.74, 0.86], 6))
        with mock.patch.object(PG, "selection", return_value=[dict(processed=True, reviewed=False)]):
            R = PG.cycle_report()
        self.assertEqual(R["version"], "v003"); self.assertEqual(R["previous"], "v002"); self.assertEqual(len(R["rows"]), 3)
        new, albus, prev = R["rows"]
        self.assertEqual(new["auc"], 0.80); self.assertEqual(albus["basis"], "same patients, same folds (paired)"); self.assertEqual(albus["top30"]["css_patients_found"], 8)
        self.assertTrue(prev["paired"])                                                       # v002 and v003 trained on the same patients
        self.assertEqual(R["stop_rule"]["adds_by_cycle"], [False, False])
        self.assertIn("stop: two cycles in a row", R["stop_rule"]["decision"]); self.assertEqual(R["inclusion"]["without_recorded_plan"], 4)
        R2 = PG.cycle_report("v002"); self.assertFalse(R2["rows"][2]["paired"]); self.assertIn("NOT paired", R2["rows"][2]["basis"])
        self.reg(fake_model("v004", 0.79, [0.7, 0.85], 4))
        with mock.patch.object(PG, "selection", return_value=[dict(processed=True, reviewed=False)]):
            self.assertIn("worse than the previous one", PG.cycle_report()["stop_rule"]["decision"])
        with mock.patch.object(PG, "selection", return_value=[dict(processed=True, reviewed=True)]):
            self.assertIn("every development patient has been read", PG.cycle_report()["stop_rule"]["decision"])
        self.assertIn('if op == "cycle_report": return PG.cycle_report(', src("app/css_app.py"))

    def test_component_status_rule(self):
        M = fake_model("v001", 0.8, [0.7, 0.9], 5)
        C = PG.component_status(M); self.assertEqual(C["NOX"]["status"], "working"); self.assertEqual(C["LUMOS"]["status"], "not diagnosed")
        PG._js(PG.P("diagnosis", "LUMOS.json"), dict(passed=False, checks={"constant output": False}))
        self.assertEqual(PG.component_status(M)["LUMOS"]["status"], "not working - see diagnosis")
        PG._js(PG.P("diagnosis", "LUMOS.json"), dict(passed=True, at="2026-12-09"))
        self.assertEqual(PG.component_status(M)["LUMOS"]["status"], "needs more data")
        PG._js(PG.P("diagnosis", "LUMOS.json"), dict(passed="yes"))                           # only passed=True counts
        self.assertEqual(PG.component_status(M)["LUMOS"]["status"], "not working - see diagnosis")
        M2 = fake_model("v002", 0.8, [0.7, 0.9], 5, recipe=dict(name="frozen-v1", image_kinds=[]))
        self.assertEqual(PG.component_status(M2)["LUMOS"]["status"], "off (recipe)")
        for st in ("working", "needs more data", "not working - see diagnosis", "not diagnosed"): self.assertNotEqual(PG.component_status(M2)["NOX"]["status"], "")

    def test_diagnosis_checks_from_l1(self):
        good = dict(auc=0.7, constant_output=False, shuffled_labels_auc=0.52, overfit_train_auc=0.95, baseline_patch_min=0.6)
        self.assertTrue(PG.diagnosis_checks(good)["passed"])
        for k, v in (("constant_output", True), ("shuffled_labels_auc", 0.75), ("overfit_train_auc", 0.6), ("baseline_patch_min", 0.8)):
            self.assertFalse(PG.diagnosis_checks(dict(good, **{k: v}))["passed"], k)
        self.assertFalse(PG.diagnosis_checks(dict(auc=0.7))["passed"])                          # checks not run -> not passed
        PG._js(PG.P("diagnosis", "NOX.json"), dict(good, source="final_l.py diag"))
        self.assertTrue(PG.diagnosis_of("NOX")["passed"])

    @unittest.skipIf(NODE is None, "node is not installed")
    def test_card(self):
        self.reg(fake_model("v001", 0.80, [0.75, 0.85], 6, trained=("S1",)), fake_model("v002", 0.81, [0.76, 0.86], 7))
        with mock.patch.object(PG, "selection", return_value=[]): R = PG.cycle_report()
        f = js_fn("pvCycleReport", "\n// FINAL JOB T9")
        pre = "const esc=x=>String(x??'');const g3=v=>v==null?'-':(+v).toFixed(3);"
        cst = src("app/percival_view.js"); cst = cst[cst.index("const PV_CST="):cst.index("\nfunction pvCycleReport")]
        r = run_js(pre + cst + f + f";process.stdout.write(pvCycleReport({json.dumps(R, default=float)}))")
        self.assertEqual(r.returncode, 0, r.stderr); h = r.stdout
        for w in ("ALBUS (score_v4)", "previous version v001", "NOT paired", "Stop rule", "not available", "not diagnosed", "4 without a recorded sample plan"): self.assertIn(w, h)
        r = run_js(pre + cst + f + ";process.stdout.write(pvCycleReport({available:false,text:'no trained model yet',detector_loss:{available:false}}))")
        self.assertIn("no trained model yet", r.stdout); self.assertIn("not available", r.stdout)


# ------------------------------------------------------------------ L4
class L4ConfirmedPatch(unittest.TestCase):
    def test_confirmed_object_patch_replaces_the_drawn_one(self):
        drawn = np.zeros((3, 49, 25), np.float32); obj = np.ones((3, 49, 25), np.float32)
        mk = [dict(cand_id="missed_1", maps=drawn, y=1), dict(cand_id="missed_2", maps=drawn, y=1), dict(cand_id="missed_3", maps=drawn, y=1)]
        cr = [dict(cand_id="missed_1", maps=obj, how="redetect", object_sha="abc"), dict(cand_id="missed_3", maps=None, object_sha="def")]
        out = {m["cand_id"]: m for m in PG.mark_patches(mk, cr)}
        self.assertEqual(out["missed_1"]["origin"], "confirmed"); self.assertIs(out["missed_1"]["maps"], obj); self.assertEqual(out["missed_1"]["object_sha"], "abc")
        self.assertEqual(out["missed_2"]["origin"], "drawn"); self.assertIs(out["missed_2"]["maps"], drawn)
        self.assertEqual(out["missed_3"]["origin"], "drawn")                                   # confirmed but no object patch: the drawn one stays
        self.assertEqual([m["origin"] for m in PG.mark_patches(mk, [])], ["drawn"] * 3)

    def test_wiring(self):
        s = src("app/percival_gui.py"); i = s.index("def _train(reason):"); body = s[i:s.index("\ndef ", i + 10)]
        self.assertTrue("mk = mark_patches(mk, cr)" in body and 'M["data"]["mark_patch_origin"]' in body)
        self.assertIn('origin="mark", patch_origin="confirmed"', s)


# ------------------------------------------------------------------ T14
class T14LockboxOnce(PGBase):
    PATIENTS = ("X001", "X002", "X003", "X004")

    def setUp(self):
        super().setUp()
        from test_p22b import make_project
        import nibabel as nib
        import pandas as pd
        import _engine_fixtures as FX
        make_project(self.b); self.plan = os.path.join(self.b, "plan.md")                       # X003 / X004 = lockbox exams (synthetic)
        sh = (60, 30, 10); lab = np.zeros(sh, np.int16); rows = []; rng = np.random.default_rng(1)
        for k in range(8):
            cid = k + 1; lab[2 + 7 * k:4 + 7 * k, 5:8, 3:5] = cid              # > 5 mm apart (MATCH_RULE centroid)
            rows.append(dict(cand_id=cid, score_v4=float(8 - k), hemi="L", volume_mm3=30.0, **{c: float(rng.normal()) for c in MT.CHAR if c != "log_volume_mm3"}))
        os.makedirs(os.path.join(self.b, "data"), exist_ok=True)
        nib.save(nib.Nifti1Image(np.full(sh, 100.0, np.float32), np.eye(4)), os.path.join(self.b, "data", "X003_swi.nii"))
        nib.save(nib.Nifti1Image(lab, np.eye(4)), os.path.join(self.b, "review", "X003_candidates.nii.gz"))
        pd.DataFrame(rows).to_csv(os.path.join(self.b, "review", "X003_candidates.csv"), index=False)
        rec = dict(phase="A", study="X003", lesions=[dict(shape="rect", plane="axial", slice=3, points=[[[2, 5, 3], [3, 7, 3]]], hemisphere="L"),
                                                     dict(shape="point", plane="axial", slice=9, points=[[[58, 28, 9]]], hemisphere="L")])
        write(self.b, "percival/reference_standard/records.jsonl", json.dumps(rec) + "\n")
        M = MT.train_cycle(FX.rows(10, 10), "v001", cnn_epochs=0, mins=dict(studies=1, candidates=1, per_class=1), nested=False)
        PG._js(PG.P("registry", "v001", "model.json"), M); self.sha = PG.model_sha256("v001")

    def test_refusals_leave_the_lockbox_unopened(self):
        from uengine.percival import lockbox as LB
        C = LB.EVAL_CONFIRM
        for args in (("v001", self.sha, self.plan, "Owner", "final", "open lockbox"), ("v001", self.sha, self.plan, "", "final", C),
                     ("v001", self.sha, self.plan, "claude", "final", C), ("v001", self.sha, self.plan, "Owner", " ", C),
                     ("v001", "0" * 64, self.plan, "Owner", "final", C), ("v001", "", self.plan, "Owner", "final", C), ("v999", self.sha, self.plan, "Owner", "final", C),
                     ("v001", self.sha, write(self.b, "other_plan.md", "another plan"), "Owner", "final", C)):
            r = PG.lockbox_open_once(*args, evaluator=lambda M: self.fail("must not evaluate"))
            self.assertFalse(r["ok"], args)
        self.assertFalse(PG.lockbox_final_state()["opened"]); self.assertFalse(os.path.exists(PG.P("lockbox_final", "evaluation.json")))

    def test_opens_once_evaluates_records_and_refuses_again(self):
        from uengine.percival import lockbox as LB
        st = PG.lockbox_final_state(); self.assertTrue(st["sealed"]); self.assertFalse(st["opened"])
        r = PG.lockbox_open_once("v001", self.sha, self.plan, "Owner", "final evaluation", LB.EVAL_CONFIRM)
        self.assertTrue(r["ok"], r); E = r["evaluation"]; R = E["result"]
        self.assertEqual((E["model"], E["model_sha256"], E["by"]), ("v001", self.sha, "Owner"))
        self.assertNotIn("error", R, R); self.assertEqual(PG._free_read_reference("X003"), ({i: int(i == 1) for i in range(1, 9)}, 1))
        self.assertEqual((R["exams_in_lockbox"], R["exams_evaluated"], R["not_processed"]), (2, 1, 1))
        self.assertEqual(R["css_candidates"], 1); self.assertEqual(R["candidates"], 8)
        t = R["top30"]["model"]; self.assertEqual((t["css_patients"], t["css_lesions"], t["css_lesions_in_top"]), (1, 2, 1))   # the unmatched mark counts as missed
        self.assertTrue(os.path.exists(PG.P("lockbox_final", "evaluation.json"))); self.assertTrue(PG.lockbox_final_state()["opened"])
        self.assertTrue(any(e.get("kind") == "evaluation_authorized" for e in LB.events(self.b)))
        r2 = PG.lockbox_open_once("v001", self.sha, self.plan, "Owner", "again", LB.EVAL_CONFIRM, evaluator=lambda M: self.fail("must not evaluate"))
        self.assertFalse(r2["ok"]); self.assertIn("already opened", r2["error"])
        self.assertEqual(json.load(open(PG.P("lockbox_final", "evaluation.json")))["result"]["exams_evaluated"], 1)    # the record is never replaced

    def test_failed_evaluation_still_spends_the_lockbox(self):
        from uengine.percival import lockbox as LB
        def boom(M): raise RuntimeError("synthetic failure")
        r = PG.lockbox_open_once("v001", self.sha, self.plan, "Owner", "final", LB.EVAL_CONFIRM, evaluator=boom)
        self.assertTrue(r["ok"]); self.assertIn("synthetic failure", r["evaluation"]["result"]["error"])
        self.assertFalse(PG.lockbox_open_once("v001", self.sha, self.plan, "Owner", "retry", LB.EVAL_CONFIRM)["ok"])

    def test_routes_and_screen(self):
        a = src("app/css_app.py"); self.assertIn('if op == "lockbox_open_once": return PG.lockbox_open_once(', a); self.assertIn('if op == "lockbox_final": return PG.lockbox_final_state()', a)
        self.assertIn("OPEN LOCKBOX ONCE", src("unified_engine/uengine/percival/lockbox.py"))
        if NODE is None: return
        from uengine.percival import lockbox as LB
        f = js_fn("pvLockboxFinalCard", "\nasync function pvLockboxFinal(")
        pre = "const esc=x=>String(x??'');const g3=v=>v==null?'-':(+v).toFixed(3);"
        r = run_js(pre + f + f";process.stdout.write(pvLockboxFinalCard({json.dumps(PG.lockbox_final_state())}))")
        self.assertEqual(r.returncode, 0, r.stderr); self.assertIn("type OPEN LOCKBOX ONCE", r.stdout); self.assertIn("Open the lockbox once", r.stdout)
        PG.lockbox_open_once("v001", self.sha, self.plan, "Owner", "final", LB.EVAL_CONFIRM)
        r = run_js(pre + f + f";process.stdout.write(pvLockboxFinalCard({json.dumps(PG.lockbox_final_state(), default=float)}))")
        self.assertIn("Opened once", r.stdout); self.assertNotIn("pv-lb-go", r.stdout); self.assertIn("PERCIVAL (frozen)", r.stdout)


# ------------------------------------------------------------------ T15
class T15Wording(unittest.TestCase):
    def test_model_center_explains_experimental(self):
        js = src("app/percival_view.js"); i = js.index('data-pv="d2-wording"'); t = js[i:i + 900]
        for w in ("experimental", "lockbox", "once", "one frozen model", "development patients only", "not a failure"): self.assertIn(w, t)
        self.assertIn("No model becomes active by itself", js)                                 # existing wording kept (check_app_percival)


if __name__ == "__main__":
    unittest.main()
