"""P0.6 reference_audit/reference_standard: schema validators, sequence rules, derived reference levels, store, worklist.

* missing is not negative; non_assessable is not 0; grade > 0 needs a localised lesion;
* Phase A needs every aid hidden + per-hemisphere attestation; same-reader re-read below the washout is flagged;
* Phase B never becomes an independent reference and must follow (and reference) the reader's Phase A;
* the legacy validation read is candidate_assisted, read from reviewer_score, reader name pseudonymised;
* the store is append-only and hash-chained; a second Phase A by the same reader is refused without --supersede;
* the worklist writes no grade values, refuses --out inside the project, and the reader list hides the tiers.
"""
import os as _o, sys as _s; _s.path.insert(0, _o.path.dirname(_o.path.abspath(__file__))); import _isolation; _isolation.activate()  # Phase 0: test isolation (must stay first)
import copy
import csv
import importlib.util
import json
import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RS = os.path.join(ROOT, "reference_audit", "reference_standard")
sys.path.insert(0, RS)
import schema as S  # noqa: E402
spec = importlib.util.spec_from_file_location("rs_workflow", os.path.join(RS, "workflow.py"))
W = importlib.util.module_from_spec(spec); spec.loader.exec_module(W)

HIDDEN = {k: False for k in S.PHASE_A_HIDDEN}


def phase_a(reader="R2", L=0, R=1, t0="2027-01-10 09:00", t1="2027-01-10 09:20", **kw):
    les = [dict(id=1, hemisphere="R", plane="axial", slice=40, points=[[1, 2], [3, 4]])] if R else []
    r = dict(schema=S.SCHEMA, phase="A", study="Study-900", reader=reader, started_at=t0, finished_at=t1, conditions=dict(HIDDEN),
             hemispheres=dict(L=dict(state="graded", grade=L, attested=True), R=dict(state="graded", grade=R, attested=True)), lesions=les)
    r.update(kw)
    return r


class TestSchema(unittest.TestCase):
    def test_valid_phase_a(self):
        self.assertEqual(S.validate(phase_a()), [])

    def test_missing_and_non_assessable(self):
        r = phase_a(); del r["hemispheres"]["L"]
        with self.assertRaisesRegex(S.RecordError, "missing is not negative"):
            S.validate(r)
        r = phase_a(); r["hemispheres"]["L"] = dict(state="non_assessable", grade=0, attested=True, reason="motion")
        with self.assertRaisesRegex(S.RecordError, "not 0"):
            S.validate(r)
        r["hemispheres"]["L"] = dict(state="non_assessable", grade=None, attested=True)
        with self.assertRaisesRegex(S.RecordError, "reason"):
            S.validate(r)
        r["hemispheres"]["L"]["reason"] = "motion"
        self.assertEqual(S.validate(r), [])
        lab = S.reference_label([dict(r, record_sha256=S.canonical(r))])
        self.assertEqual(lab["L"]["value"], "non_assessable")
        self.assertEqual(lab["L"]["level"], "independent_single_reader")
        self.assertEqual(S.reference_label([])["R"], dict(value=None, level="missing", used=[], ignored=[], sequence_errors=[]))

    def test_grade_needs_lesion_and_free_read_conditions(self):
        r = phase_a(R=2); r["lesions"] = []
        with self.assertRaisesRegex(S.RecordError, "localised lesion"):
            S.validate(r)
        r = phase_a(); r["conditions"]["albus_candidates_visible"] = True
        with self.assertRaisesRegex(S.RecordError, "not a free read"):
            S.validate(r)
        r = phase_a(); del r["conditions"]["radiologist_grade_visible"]         # absent is not "hidden"
        with self.assertRaises(S.RecordError):
            S.validate(r)
        r = phase_a(); r["hemispheres"]["R"]["attested"] = False
        with self.assertRaisesRegex(S.RecordError, "attestation"):
            S.validate(r)
        for who in ("", "claude", "Percival", "auto"):
            with self.assertRaisesRegex(S.RecordError, "human"):
                S.validate(phase_a(reader=who))
        r = phase_a(prior_read_by_same_reader=True)
        with self.assertRaisesRegex(S.RecordError, "washout"):
            S.validate(r)
        self.assertTrue(S.validate(phase_a(prior_read_by_same_reader=True, washout_days=8))[0].startswith("memory_caveat"))
        self.assertEqual(S.validate(phase_a(prior_read_by_same_reader=True, washout_days=40)), [])

    def test_lock_and_levels(self):
        a = phase_a(); a["record_sha256"] = S.canonical(a)
        S.validate(a)
        t = copy.deepcopy(a); t["hemispheres"]["L"]["grade"] = 1; t["lesions"].append(dict(id=2, hemisphere="L", points=[[0, 0]]))
        with self.assertRaisesRegex(S.RecordError, "changed after locking"):
            S.validate(t)
        b = dict(phase_a(reader="R2", L=1, t0="2027-01-10 10:00", t1="2027-01-10 10:30"), phase="B", phase_a_sha256=a["record_sha256"],
                 candidate_calls=[dict(cand_id=3, call="cSS")])
        b["lesions"].append(dict(id=2, hemisphere="L", points=[[0, 0]])); b["record_sha256"] = S.canonical(b)
        lab = S.reference_label([a, b])
        self.assertEqual((lab["L"]["value"], lab["L"]["level"]), (0, "independent_single_reader"))   # Phase B never overrides Phase A
        self.assertEqual(S.reference_label([b])["L"]["level"], "candidate_assisted")
        mem = phase_a(prior_read_by_same_reader=True, washout_days=8); mem["record_sha256"] = S.canonical(mem)
        self.assertEqual(S.reference_label([mem])["R"]["level"], "independent_memory_caveat")
        c = phase_a(reader="R3"); c["record_sha256"] = S.canonical(c)
        self.assertEqual(S.reference_label([a, c])["R"]["level"], "independent_adjudicated")
        d = phase_a(reader="R3", R=0); d["record_sha256"] = S.canonical(d)
        lab = S.reference_label([a, d])
        self.assertEqual((lab["R"]["value"], lab["R"]["level"]), (None, "missing"))                  # discordant -> adjudication
        adj = dict(schema=S.SCHEMA, phase="ADJ", study="Study-900", adjudicator="R4", input_sha256=[a["record_sha256"], d["record_sha256"]],
                   input_readers=["R2", "R3"], basis="adjudicated", finished_at="2027-02-01",
                   hemispheres=dict(L=dict(state="graded", grade=0), R=dict(state="graded", grade=1)))
        adj["record_sha256"] = S.canonical(adj)
        lab = S.reference_label([a, d, adj])
        self.assertEqual((lab["R"]["value"], lab["R"]["level"]), (1, "independent_adjudicated"))
        with self.assertRaisesRegex(S.RecordError, "adjudicator read"):
            S.validate(dict(adj, adjudicator="R2", record_sha256=None))

    def test_checklist_2_and_r2_rule(self):
        r = phase_a(conditions=dict(HIDDEN, checklist=2))
        with self.assertRaises(S.RecordError):                      # checklist 2 needs the three extra aids recorded hidden
            S.validate(r)
        r["conditions"].update({k: False for k in S.PHASE_A_HIDDEN_V2})
        self.assertEqual(S.validate(r), [])
        r["conditions"]["percival_output_visible"] = True
        with self.assertRaises(S.RecordError):
            S.validate(r)
        self.assertEqual(S.validate(phase_a(requires_reader_without_prior_read=True)), [])
        for kw in (dict(prior_read_by_same_reader=True, washout_days=60), dict(reader_is_threshold_reader=True)):
            with self.assertRaises(S.RecordError):
                S.validate(phase_a(requires_reader_without_prior_read=True, **kw))
            S.validate(phase_a(**kw))                               # allowed on exams outside A1

    def test_sequence(self):
        b = dict(phase_a(), phase="B", started_at="2027-01-09 09:00", finished_at="2027-01-09 09:30")
        a = dict(phase_a(), record_sha256="x")
        errs = S.check_sequence([a, b])
        self.assertTrue(any("Phase A after" in e for e in errs))
        lab = S.reference_label([dict(a, record_sha256=S.canonical(a)), b])
        self.assertEqual(lab["R"]["level"], "candidate_assisted")                                   # contaminated A is not used

    def test_legacy(self):
        fin = dict(reviewer_score=dict(L_score=0, R_score=2, scoring_method="euclidean (approximation)"), ai_visible=False)
        r = S.legacy_from_final("Study-900", "R1", fin)
        self.assertIn("not a direct hemisphere grade", r["grade_origin"])
        lab = S.reference_label([r])
        self.assertEqual((lab["R"]["value"], lab["R"]["level"]), (2, "candidate_assisted"))
        lab = S.reference_label([S.legacy_from_final("Study-900", "R1", dict(reviewer_score=dict(L_score=None, R_score=1)))])
        self.assertEqual(lab["L"]["level"], "missing")


class TestStoreAndWorklist(unittest.TestCase):
    def test_store(self):
        with tempfile.TemporaryDirectory() as B:
            os.makedirs(os.path.join(B, "review"))
            json.dump(dict(reviewer_score=dict(L_score=0, R_score=0)), open(os.path.join(B, "review", "Study-900_final_Some_Name.json"), "w"))
            r, fl = W.submit(B, phase_a())
            self.assertEqual(fl, [])
            with self.assertRaisesRegex(S.RecordError, "already has a locked Phase A"):
                W.submit(B, phase_a(t0="2027-01-11 09:00", t1="2027-01-11 09:10"))
            with self.assertRaisesRegex(S.RecordError, "reason"):
                W.submit(B, phase_a(t0="2027-01-11 09:00", t1="2027-01-11 09:10"), supersede=r["record_sha256"])
            W.submit(B, phase_a(t0="2027-01-11 09:00", t1="2027-01-11 09:10"), supersede=r["record_sha256"], reason="wrong exam opened")
            with self.assertRaises(S.RecordError):
                W.submit(B, S.legacy_from_final("Study-900", "R1", {}))
            self.assertEqual(W.verify_chain(B), [])
            st = W.status(B)
            self.assertEqual(st["Study-900"]["R"], "independent_single_reader")
            out = json.dumps(st)
            self.assertNotIn("Some_Name", out)
            p = W._store(B); lines = open(p).read().splitlines()
            rec = json.loads(lines[0]); rec["hemispheres"]["L"]["grade"] = 2
            lines[0] = json.dumps(rec)
            open(p, "w").write("\n".join(lines) + "\n")
            self.assertTrue(any("changed after locking" in e for e in W.verify_chain(B)))

    def test_worklist(self):
        def e(st, L, R, pre=False, src="available (on this Mac)"):
            return dict(study=st, final_review=dict(L_score=L, R_score=R), mri_source=src, partition="development",
                        missed_lesion_search="possibly incomplete: x" if pre else "no marks recorded")
        man = [e("Study-901", 0, 0), e("Study-902", 1, 0), e("Study-903", 0, 0, pre=True), e("Study-904", 0, 0, src="inaccessible"),
               e("Study-905", None, 0)] + [e(f"Study-{i}", 1, 1) for i in range(910, 940)] + [e(f"Study-{i}", 0, 0) for i in range(940, 970)]
        grades = {m["study"]: dict(L="0", R="0") for m in man}
        grades["Study-902"] = dict(L="0", R="0"); grades["Study-901"] = dict(L="2", R="0"); grades["Study-904"] = dict(L="1", R="0")
        for i in range(910, 940):
            grades[f"Study-{i}"] = dict(L="1", R="2")
        rows = {r["study"]: r for r in W.plan(man, grades)}
        self.assertEqual(rows["Study-901"]["tier"], "A1")
        self.assertEqual(rows["Study-902"]["tier"], "A1")
        self.assertEqual(rows["Study-903"]["tier"], "A2")
        self.assertEqual(rows["Study-904"]["mri_access"], "not accessible on this Mac")
        self.assertEqual(rows["Study-905"]["tier"], "A1")                                         # missing grade is not concordant-negative
        self.assertEqual(sum(1 for r in rows.values() if r["tier"] == "A3"), W.SAMPLE_POS + W.SAMPLE_NEG)
        self.assertEqual(W.plan(man, grades), W.plan(man, grades))                                 # deterministic
        with tempfile.TemporaryDirectory() as t:
            B = os.path.join(t, "proj"); os.makedirs(os.path.join(B, "review"))
            mp = os.path.join(t, "m.json"); json.dump(man, open(mp, "w"))
            with open(os.path.join(B, "review", "radiologist_grades.csv"), "w", newline="") as f:
                w = csv.writer(f); w.writerow(["study_id", "R", "L"]); [w.writerow([k, v["R"], v["L"]]) for k, v in grades.items()]
            with self.assertRaises(SystemExit):
                W.main(["worklist", "--base", B, "--manifest", mp, "--out", os.path.join(B, "plan")])
            W.main(["worklist", "--base", B, "--manifest", mp, "--out", os.path.join(t, "plan")])
            txt = open(os.path.join(t, "plan", "phaseA_plan.csv")).read()
            self.assertNotIn("score", txt.lower().replace("scoring", ""))
            for col in ("L_score", "R_score", ",R,", ",L,"):
                self.assertNotIn(col, txt)
            lst = open(os.path.join(t, "plan", "phaseA_reader_list.txt")).read().split()
            self.assertEqual(set(lst), {s for s, r in rows.items() if r["tier"] != "-"})
            self.assertNotEqual(lst, sorted(lst))
            self.assertFalse(os.path.exists(os.path.join(B, "percival")))


if __name__ == "__main__":
    unittest.main()
