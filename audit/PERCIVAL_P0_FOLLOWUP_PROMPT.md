# PERCIVAL — P0 follow-up: reconcile the clone counterfactual before any conclusion is quoted

## Context
- Work in the existing P0 worktree `~/Projects/cSS-p0` on branch `claude/percival-p0-implementation` (local only).
- Production is `~/percival_code_only` at `0722a2c`. The live project is `~/Percival_project`.
- Use `~/miniforge3/envs/css/bin/python`.
- The P0 report (`audit/PERCIVAL_P0_IMPLEMENTATION_REPORT.md`, commit `e6e70a3`) claims, from the clone run over 24 marked exams (81 expert marks):
  - 35 marks had no candidate object (generation-stage miss);
  - 24 overlap a shown candidate;
  - 10 were dropped only by the size/shape gates;
  - 12 were removed only by a rule.

  It concludes that "most missed lesions are lost at candidate generation" and that "loosening rules would recover little".
- An independent review found that these conclusions are not yet safe.

## Review findings to resolve
1. **The clone does not reproduce production.** In `audit/p0_results/clone_mark_fates.csv`, `recorded_fate` and the clone result disagree for at least these marks:
   - Study-041 #1–3, Study-042 #1, Study-027 #8: recorded "overlaps shown candidate", clone "no object";
   - Study-029 #1 and #4: recorded "overlaps shown candidate #18", clone E20 only (not shown);
   - Study-058 #1: recorded "not generated", clone E15 object;
   - Study-030 #4, Study-059 #1: recorded gate, clone "no object" even with `CSS_SOFT_GATES=1`.

   So at least 5 of the 35 "never generated" marks were adjacent to a candidate production showed, and at least 2 "rule-only" marks were shown in production.
2. **There are two likely causes, not yet separated:**
   - (a) Different matching. `recorded_fate` probably matched marks to the `refine.py` extent of shown candidates; the clone probably matched them to core object masks.
   - (b) A different detector run or inputs. The detector sha or registration behind the recorded candidates may differ from the pinned clone detector.
3. **The cost figure is overstated.** The ~114 extra objects per study mix gate-dropped objects with rule-excluded objects, so they overstate the cost of the rules alone.
4. **E12 parity is unclear.** Rule parity "for all 8,510 objects" was reported, but E12 depends on the unrecorded `_band` input. It is unclear how E12 objects were counted.
5. **Marks cluster.** Study-027 alone has 11 of the 81. Proportions were reported without study-clustered uncertainty.
6. **The free-read selection is verification-biased.** The 35 required exams were picked by expert/radiologist disagreement. That is verification-biased unless sampling weights are carried into any sensitivity estimate. Also, the provenance of `radiologist_grades.csv` is unknown.

## Tasks (in order)

**T1. Production parity of the clone (arm A).**
- For every one of the 24 studies, run the clone with the production flags only: `CSS_V53=1 CSS_ZONE2=1 CSS_CONF=1`, no `KEEP_ALL`, no `SOFT_GATES`, same pinned detector as the counterfactual run.
- Compare with the production `review/<ID>_candidates.csv` and `excluded.csv`:
  - object count;
  - per-object reason;
  - per-object voxel Dice of the core masks.
- Record, per study, the detector sha and preprocessing versions from `manifest.json`, against the clone's.
- Report any study where the object sets differ, and why.

**T2. One matching rule.**
- Define a single mark-to-object matching rule: a voxel overlap plus a centroid distance, stated exactly.
- Apply it identically to:
  - production core masks;
  - production refine extents;
  - clone core masks;
  - clone extents.

**T3. Reconcile every mark.**
- Produce `audit/p0_results/clone_mark_reconciliation.csv`, one row per mark, with:
  - study code and mark id;
  - production fate (core) and production fate (extent);
  - arm-A clone fate and arm-B clone fate;
  - agree yes/no;
  - an explanation class: `matching_rule` / `detector_version` / `input_difference` / `soft_gate_hard_drop(G0/G4)` / `unexplained`.
- No patient identifiers.

**T4. Corrected mark-level classification, with five classes:**
- `shown_core`;
- `generated_extent_incomplete` (inside a shown extent, not the core);
- `gate_only`;
- `rule_only` (list the rule or rules);
- `not_generated`.

Report counts plus a study-clustered bootstrap 95 % CI (2,000 resamples, seeded) and a per-study table.

**T5. Per-rule and per-group cost.**
- Use the rule predicate module and the arm-B rows. Compute, for each active rule r and for each group (extracerebral, midline, skull-base, vascular, faint, Sylvian, size, definitional, gates):
  - marks recovered only by switching off r;
  - extra objects per study coming only from r.
- Separate rule cost from gate cost.
- Give the exchange rate "marks recovered per 100 extra objects", with study-clustered CIs.
- State clearly that marks are an incidental, candidate-anchored floor, not a reference standard.

**T6. E12 parity.**
- State exactly how E12 objects were treated in the 8,510-object parity check: matched on reason text, matched on a recomputed predicate, or excluded.
- Give the count of E12 objects.

**T7. Correct the documents.**
- Add an addendum to `audit/PERCIVAL_P0_IMPLEMENTATION_REPORT.md` and `audit/PERCIVAL_MODEL_READINESS_117.md`. In it, withdraw or restate the "generation-stage" and "loosening rules would recover little" conclusions, according to T1–T5.
- In `reference_audit/117_review_recovery/FREE_READ_REQUIREMENT.md`, add that:
  - tier selection probabilities must be recorded;
  - any whole-scan sensitivity must use inverse-probability weights, with the unread exams counted;
  - tiering is provisional until the provenance of `radiologist_grades.csv` is known.
- Label the 28-day washout as a project heuristic, not a standard.

## Constraints (unchanged and binding)
- **Read-only for the live project.** Clones only. Fingerprint `review/` and `work/` (sha256) before and after; they must match.
- **Leave production alone.** Do not modify production (`~/percival_code_only`) or `~/Projects/cSS-unified-score-ml`.
- **Git:**
  - no reset, clean, rebase, force-push or merge;
  - `git add` by explicit file name only;
  - do not push unless asked.
- **Ports:** never kill ports 8765–8773, 8800, 8830 or 8831.
- **Tests:** run them only through `tests/run_isolated_suite.py`. Run only the focused tests for files you change, plus one isolated-suite run at the end.
- **No modelling:**
  - do not train, retrain, promote or evaluate any model;
  - do not open the lockbox;
  - do not create reference labels.
- **Privacy:** no MRN, names, accession numbers or dates of birth in any committed file. Run the privacy check before each commit.
- **No invented results.** If `/Volumes/Percival` is not mounted, mark affected studies "blocked: drive not mounted" and continue with the rest.
- **No patching around parity failures.** If T1 shows the clone cannot reproduce production for a study, exclude that study from T4/T5 and say so.

## Deliverables
- `audit/p0_results/clone_parity_armA.json` and `.csv` (T1)
- `audit/p0_results/clone_mark_reconciliation.csv` (T3)
- `audit/p0_results/clone_mark_level_v2.json` (T4, T5)
- The document addenda (T7)
- A short final message with:
  - the commit hash;
  - the parity result per study (pass/fail counts);
  - the corrected five-class counts with CIs;
  - the top 3 rules by marks recovered, with their exchange rates;
  - what is still blocked and why.
