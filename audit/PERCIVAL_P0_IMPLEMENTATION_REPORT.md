# Percival P0: implementation report

| Item | Value |
|---|---|
| Branch | `claude/percival-p0-implementation` (worktree `~/Projects/cSS-p0`, local only, not pushed, not merged) |
| Base | production `0722a2c` (`claude/phase0-safety`) |
| Plan | `audit/PERCIVAL_P0_IMPLEMENTATION_PLAN.md` |
| How to run everything | `audit/PERCIVAL_P0_MAC_HANDOVER.md` |
| Date | 2026-12-03 |

Status labels used below:
- **Completed and verified**: done and checked on this Mac.
- **Completed but awaiting Mac execution**: built, but needs a step that cannot run yet (for example, the drive must be mounted).
- **Pending project-owner review**
- **Blocked by missing data**
- **Not implemented**

## 1. What was built

| WP | Deliverable | Status | Evidence |
|---|---|---|---|
| P0.1 | `scripts/audit_provenance.py`: read-only provenance of E30, E12–E25 thresholds and the test group | **Completed and verified** (Q1, Q2, Q4, Q5, Q6). **Q3 completed but awaiting Mac execution** (drive) | `audit/p0_results/provenance_report.json`: 248 files read, 0 changed |
| P0.2 | Recovery of the 117 exams: manifest, missed-mark and outline tables, eligibility, inventory, free-read requirement | **Completed and verified**. 18 patient links **blocked by missing data** (vault); 6 MRI **awaiting Mac execution** (drive) | `reference_audit/117_review_recovery/`: 1,229 files read, 0 changed |
| P0.3 | `scripts/albus_rules.py`: independent ALBUS exclusion-rule module | **Completed and verified**: 100 % parity. `detect_css.py` unchanged (sha c15b29f69af7af29) | `audit/p0_results/rule_parity_summary.json`; 16 tests |
| P0.4 | `reference_audit/tools/rule_counterfactual.py`, recorded and clone modes | **Completed and verified**. Recorded: 117 exams. Clone: 24 of 26 marked exams; 2 **awaiting Mac execution** (drive) | `counterfactual_recorded.json`, `counterfactual_clone_marked.json`, `clone_mark_fates.csv`; 3 tests |
| P0.5 | Lockbox (`uengine/percival/lockbox.py`, `tools/lockbox_evaluate.py`) plus inert guards in `meta.train_cycle` and NOX-37 `check_rows` | **Completed and verified**. Sealing a real lockbox is **pending project-owner review** (needs a new cohort and a plan) | 6 tests; 62 existing tests still pass |
| P0.6 | Reference-standard records, validators, hash-chained store, Phase A worklist, protocol | **Completed and verified** (structures). Reading **pending project-owner review** (D4) | `reference_audit/reference_standard/`; 8 tests |
| P0.7 | `audit/PERCIVAL_MODEL_READINESS_117.md` | **Completed and verified** | |
| — | Reviewer switch for a Phase A view (all ALBUS layers hidden) | **Not implemented** (P1) | |
| — | Recording E12 `_band` (D5), E30 off (D1), removing `evaluate_test` from `train_cycle` (D2) | **Not implemented**: production changes, **pending project-owner review** | Plan section D |

**Tests:** 99 tests across 10 files, all pass. Every file reports `ISOLATION RESULT: PASS - no live file changed`. They cover the 5 new files plus the existing architecture, validation-M1, NOX-37, adversarial and LUMOS missed-mark suites.

**Production code changed:** 4 lines in two files (`meta.py`, `nox_extent_validation.py`). These are the lockbox guard calls, and they do nothing unless `percival/lockbox/sealed.json` exists; none exists. Production behaviour is unchanged. `detect_css.py`, the thresholds, the app, the models and all data are untouched. No model was trained. No MRI processing was run on the cohort; only disposable clones were used, and they were deleted.

## 2. Corrections to the Phase 2 blueprint (verified in code and data)

1. **E9 is active.** It fires on the SWI-only route, where V53 is off (`detect_css.py:273`): 23 exclusions in SWI-only exams. It is not dead code.
2. **E2 fires only with T1 anatomy** (191 exclusions). It is a location-based mimic rule, not a definitional one. This resolves the E2 inconsistency.
3. **E30 was inert for all 117 exams.** It runs only if `confidence_model.json` exists AND `CSS_CONF=1` AND `cut_method == lopo_min` (`detect_css.py:1141, 1242–1247`). No model file exists anywhere on the Mac, and all 117 manifests say `confidence.model=false`.
4. **E12's input `_band` is not recorded** in any CSV. Its 34 recorded exclusions can be checked for order consistency only. In clone mode those objects appear under the next rule that fires (usually E20).
5. **The hemisphere grades of the 117 were computed, not graded.** `score_css` derived them from the accepted candidates (Euclidean approximation in 116 exams). The reader never graded a hemisphere directly.

## 3. Answers to Part 17

**1. Did you successfully read both scientific audits?**
Yes, completely:
- `audit/PERCIVAL_MASTER_SCIENTIFIC_AUDIT.md`
- `audit/PERCIVAL_PHASE2_IMPLEMENTATION_BLUEPRINT.md`

Both came from `origin/claude/percival-scientific-audit-p4b8js` at `d99d85c` and are carried unchanged onto the P0 branch (commit `ad13dad`). Where the code disagreed with them, the code was taken as truth (section 2).

**2. What was the actual production baseline?**
`claude/phase0-safety` at `0722a2c`, working folder `~/percival_code_only`. It runs ALBUS `detect_css.py` v4.18 (sha `c15b29f69af7af29`) with `CSS_V53=1 CSS_ZONE2=1 CSS_CONF=1` (`app/css_app.py:103`).

`~/Projects/cSS` (main) is at an old commit, `7936c16`. `~/Projects/cSS-unified-score-ml` shares the worktree metadata but has stale files; it was not touched.

**3. Did you preserve the production branch?**
Yes.
- `~/percival_code_only` is still at `0722a2c` with no tracked change. Its only untracked entries are the three never-commit files from 23 November.
- Nothing was pushed, merged, reset, rebased or force-pushed.
- All work is on a new branch in a separate worktree.

**4. Did you recover all 117 MRI examinations?**
All 117 expert reviews were recovered, with their calls, marks, outlines, histories, ALBUS outputs and read conditions.
- MRI: 111 are on this Mac. 6 are in the Pensieve store on `/Volumes/Percival`, which is not mounted; that part is awaiting Mac execution.
- Patients: 99 exams resolve to patients. 18 do not, because the link is only in the identity vault (blocked by missing data).

**5. How many have accepted/rejected candidate labels?**
- 107 exams have candidate labels.
- 10 exams showed 0 candidates and are fully reviewed.
- 1,770 calls in total, 0 unreviewed:
  - 139 accepted cSS, in 45 exams;
  - 1,627 rejected: Normal 637, Vessel 475, Artifact 417, Microbleed 98;
  - 4 Near ICH.

**6. How many have missed-candidate labels?**
- 26 exams (25 patients), with 88 active marks and 2 deleted ones.
- Note: 36 exams were saved before marks could be stored (fix `01e95bc`, 2026-11-25 20:49). For those exams, "no marks" is not evidence of "no misses".

**7. How many have expert-corrected outlines?**
71 outlines in 27 exams. Calls on them: cSS 39, Vessel 19, Microbleed 5, Normal 4, Artifact 4.

**8. What is the format and quality of those outlines?**
- Format: voxel NIfTI masks on the SWI grid, with an append-only JSONL edit log. All span several slices (quartiles 5 / 9 / 12).
- Starting point: 64 started from the ALBUS extent, 7 from an earlier saved outline.
- Agreement with ALBUS: Dice against the extent 0.82 / 0.91 / 0.97; against the core 0.23 / 0.35 / 0.46.
- Voxels: anisotropic, mostly 0.86×0.86×2.0 or 0.9×0.9×3.0 mm.
- What they are: **expert-corrected AI segmentations**, close to ALBUS's extent proposal. They are not independent outlines, and no test-partition exam has one.

**9. Which examinations are eligible for ALBUS development?**
- Candidate classification: 85 exams (development partition).
- Missed-candidate development: 19 exams.
- 14 test exams are internal validation only. 18 exams are pending patient resolution.
- The per-exam list is in `manifest_117.csv`, columns `elig_*`.

**10. Which are eligible for NOX?**
- 25 exams with expert-corrected outlines (development).
- 60 more at candidate level only. 14 are internal validation only. 10 have no candidates. 8 are pending.

**11. Which are eligible for LUMOS?**
- 85 exams (development), with candidate labels and missed marks.
- 14 internal validation only; 10 not eligible (no candidates); 8 pending.

**12. Can the existing 117 examinations support independent whole-scan sensitivity assessment?**
**No.**
- Every read was a candidate-assisted validation read by one reader. None was a free read.
- The grades were computed from the accepted candidates.
- The exams were trained on (v001–v003) or consulted as test.

The missed marks give a **floor** (lesions known to be missed), not a sensitivity. The P0.6 plan names the exams where extra reading is needed:
- 35 required;
- 20 sampled;
- 26 only for whole-scan use.

An independent claim also needs the sealed lockbox.

**13. Is there evidence of patient overlap with E30 or threshold training?**
- **E30: no.** It was never applied (no model, no E30 rows), so there was nothing to overlap with (Q1 and Q2: no overlap detected).
- **Thresholds E12–E25 (fitted on M02–M11): cannot be determined yet** (Q3: incomplete provenance). The M-series DICOM is not on the Mac, and the repo's cohort manifest has no join keys. The tool is ready to compare hashed StudyInstanceUID and PatientID once the drive is mounted.
- **Dev/test overlap within ds001–ds003: none** (Q4). **Test-patient marks used in training: none** (Q6).

**14. Are historical test results contaminated, potentially contaminated or provenance-cleared?**
**Potentially contaminated (provenance incomplete).**

Confirmed reuse: the test group was consulted 3 times:
- v001 at M1 (10 patients);
- v002 at M3 and v003 at M4, on the same 14-patient set.

Its composition changed with outcome-dependent balancing. The threshold overlap (Q3) is still open.

The group is now classified as **internal validation**. Nothing on disk was relabelled.

**15. Did the exclusion-rule module achieve 100% parity?**
**Yes.**
- 1,770 kept and 6,740 excluded objects across 117 exams.
- 100 % same rule, 100 % same reason text, 0 frozen-threshold mismatches.
- Rule order and constants are read from the production source in the tests.
- The one limit is E12's unrecorded `_band` (order checked only).

**16. What did the counterfactual experiment establish?**

*Recorded data (117 exams):*
- 34 expert marks point at excluded objects; that is 23 distinct objects.
- No single rule is responsible. Shapley shares: vascular 7.3, extracerebral 7.2, midline 4.3, faint 1.8, the rest ≤ 1.
- 4,854 of the 6,740 exclusions are hit by two or more rule groups, so removing one rule alone recovers almost nothing.
- Removing the midline group recovers 4 marks and adds 2.6 unread objects per study.
- Turning every rule off adds 57.6 unread objects per study.

*Disposable clones* (24 marked exams, pinned detector, `CSS_KEEP_ALL=1 CSS_SOFT_GATES=1`, live files unchanged in 24/24). Of 81 marks:

| Fate | Marks | Meaning |
|---|---|---|
| No object at all, even with every rule off and every gate soft | **35 (43 %)** | Missed at candidate generation (search zone, darkness, ridge or seed) |
| Overlaps an object production already showed | 24 | Extent or split problem, or the reader marked beyond a shown candidate |
| Touches only gate-dropped objects | 10 | Generation gates (volume, slices, shape) |
| Touches only rule-excluded objects | 12 | Exclusion rules |

Cost of turning rules and gates off: **+114 unread objects per study** (1,428 soft-gate objects).

**Conclusion: the exclusion rules are not the main reason lesions are missed. Candidate generation is.** Loosening rules would buy few recovered lesions at a large reading cost. This is a floor-level, single-reader finding, not a sensitivity.

**17. Are lockbox safeguards implemented and tested?**
**Yes** (6 tests, plus 62 existing tests unchanged).
- Sealing needs a pre-registered plan (its sha256 is sealed), a named person, a reason and the typed phrase.
- Development patients are refused, and so is a second seal.
- Patients are stored only as salted hashes.
- `train_cycle` (including the image and character extras) and NOX-37 runs refuse lockbox patients and log it.
- Evaluation needs a frozen model hash and the matching plan, and can be authorised **once**.
- All events are append-only.
- Without a seal, everything is inert (backward compatible).
- **No lockbox is sealed yet. This needs a new cohort and your plan.**

**18. Is the P0 build complete?**
**Yes, for everything P0 can do without your decisions or the drive.**

Remaining:
- Q3 provenance and the 2 + 6 inaccessible exams (drive);
- the 18 patient links (vault);
- the radiologist-grade provenance (you);
- D1–D5 (your approval);
- Phase A reads (D4);
- the Phase A reviewer switch (P1).

**19. What requires my direct involvement?**
1. Mount `/Volumes/Percival` and run handover section 2. This gives Q3, and covers the 6 MRI and the 2 clone exams.
2. Resolve the 18 unlinked exams in the identity vault.
3. Tell us who produced `radiologist_grades.csv`, when, and whether blinded to ALBUS.
4. Decide D4: who reads Phase A. A second reader is preferred. R1 only after a 28-day washout per exam; all exams qualify from 2026-12-30.
5. Approve or decline D1 (E30 off in production), D2 (stop re-consulting the test group), D5 (record E12 `_band`). D3 (any rule change) should wait for Phase A evidence.
6. When a new cohort exists: write the evaluation plan and seal the lockbox.
7. Review this branch and decide whether to push it. Nothing is pushed or merged.

**20. What should we implement next?**
In order:
1. **Reviewer Phase A mode (P1).** Hide every ALBUS, AI, outline and earlier-call layer. Write a `percival-refstd/1.0` record directly, with per-hemisphere grade, non-assessable and attestation. This makes D4 practical.
2. **Candidate-generation miss analysis.** 35 of 81 marks were never generated. Using the 35 marks and the existing `work/ID_gen.nii.gz` generation-stage bits (read-only, on clones), find which stage loses them (zone, darkness, ridge, seed). This is the scientifically justified next lever, ahead of any rule change.
3. **Additive logging (after D5).** Record `_band` (E12) and the per-stage generation fate for every object, so future counterfactuals need no re-run.
4. **Phase A reads → first reference-standard estimate.** Measure how often candidate-assisted reading differs from free reading (A3 sample) and resolve the A1 discordances.
5. **Lockbox cohort** (new patients, pre-registered plan). Only then make an independent evaluation of a frozen model.

**21. Exact terminal commands for all remaining steps**
See `audit/PERCIVAL_P0_MAC_HANDOVER.md`:
- section 1: re-run every tool and the tests;
- section 2: the drive steps;
- section 4: Phase A records;
- section 5: lockbox;
- section 6: git.

## 4. Privacy and safety record

- No MRI, vault file, identifier or clinical record was sent to any external service.
- Committed outputs contain study codes, salted hashes and counts only. Each was grepped for names, UIDs, UUIDs and patient keys before commit: 0 hits.
- The per-exam free-read plan and `manifest_full.json` stay local (`~/PERCIVAL_P0_RUNS/`).
- The identity vault was not opened. No port was killed.
- Every test ran through the isolated runner.
- Disposable clones lived under `~/PERCIVAL_P0_RUNS/cf_clones` and were removed after each study.

## 5. Commits on the branch

`git log --oneline 0722a2c..HEAD`:

| Commit | Content |
|---|---|
| `ad13dad` | P0 plan plus both audits |
| `033912f` | P0.3 rules module and parity |
| `ba9a39e` | P0.1 provenance and P0.2 recovery |
| `31ed3ca` | P0.4 counterfactual (recorded) |
| `b189c11` | P0.5 lockbox |
| `ec439c3` | P0.6 reference standard |
| `ec04de4` | Inventory, free-read and readiness documents |
| `3c5a207` | P0.4 clone run |
| (this commit) | Report and Mac handover |

---

## Addendum A (2026-12-03): the clone counterfactual reconciled. Earlier conclusions withdrawn and restated.

An independent review found that the first clone run (commit `3c5a207`) disagreed with the recorded mark fates. This addendum gives the reconciled result.

Superseded files (kept for the record, **do not quote**):
- `audit/p0_results/counterfactual_clone_marked.json`
- `audit/p0_results/clone_mark_fates.csv`

Replacements, all in `audit/p0_results/`:

| File | Content |
|---|---|
| `clone_parity_armA.json` / `.csv` | Arm-A parity with production, per study (T1) |
| `clone_mark_reconciliation.csv` | One row per mark (T3) |
| `clone_mark_level_v2.json` | Five-class result and costs (T4, T5) |

Tool: `reference_audit/tools/clone_reconcile.py`. Tests: `tests/test_clone_reconcile.py` (9 tests).

**Status: Completed and verified.** All 26 marked exams and 88 active marks were run. Study-121 and Study-122 were cloned from the sha256-verified Pensieve copy on `/Volumes/Percival`. The live `review/` and `work/` folders were fingerprinted with sha256 before and after: 5,349 files, 0 changed.

### A1. Why the first clone run was wrong (cause found and proven)

The expert's marks are stored in the reviewer's **canonical** voxel grid: 3-D points from nibabel `as_closest_canonical`.

The first run's matcher (`rule_counterfactual.mark_hits_mask`) read them as **native 2-D** coordinates on the native array. On LPS-oriented scans (for example Study-041) the canonical grid is flipped in both in-plane axes, so the matcher looked at the wrong place. It also ignored the reviewer's 1-voxel margin and filled pen areas, and it did not read the G0/G4 hard drops.

Proof: the first run disagreed with the recorded fate on 17 marks.
- For 15 of them, running the first matcher again on the new arm-B output reproduces its old wrong answer.
- 1 (Study-082 #2) touches a G0 hard drop, which the old run never read.
- 1 (Study-048 #2) is the reverse case. The first run's fate equals the unified rule; the recorded fate differs only because the reviewer subsampled the footprint.

**These were not the cause:**
- **Detector version.** `detect_css.py`, `css_common.py`, `css_qc.py` and `css_shape.py` are identical (git) between all six production builds and the pinned detector.
- **Inputs.** For every study, the sha256 values of the SWI, labels, T1 labels, FLAIR and registration recorded in the manifest equal the files the clone used.
- **Extent vs core.** The recorded fate used the **core** masks (shown, excluded and gate-dropped), each with a 1-voxel margin. The refinement extents only arrived on 2026-11-28.

### A2. T1: production parity of the clone (arm A)

Arm A ran with the production flags only (`CSS_V53=1 CSS_ZONE2=1 CSS_CONF=1`, every other `CSS_*` switch removed) and the pinned detector (sha256 `c15b29f69af7af29`).

**Result: 26 of 26 studies PASS. 0 fail, 0 blocked.**

Pass rule:
- the same number of shown, excluded and gate-dropped objects;
- every production object matched one-to-one;
- core Dice exactly 1.0 for every object;
- the same rule and reason for every excluded object, and the same gate for every dropped one.

Also recorded:
- The refined extents of arm A equal production's (union Dice 1.0).
- Environment versions and detect parameters are identical to each production manifest.
- The `clone_build` string comes from the worktree's stale `scripts/BUILD` stamp. The detector's identity is the sha256 above.
- Many production `work/` files have modification times later than their detection. Their content is unchanged: input sha256 values equal the manifest, and parity is exact. This is a note only.

### A3. T2: the one matching rule

Applied identically to the production cores, production extents, arm-A cores, arm-A extents and arm-B cores (`MATCH_RULE` in the tool):

- **Grid:** the reviewer's canonical grid.
- **Footprint F:**
  - rectangle: every voxel of the box spanned by the two corners;
  - pen with ≥ 3 points: the closed polyline rasterised at ½-voxel steps, plus its hole-filled inside on the drawn slice;
  - anything else: the drawn points.
- **Margin:** F is dilated once with the 6-connected element; call the result D.
- **Match:** an object matches if it shares ≥ 1 voxel with D, **or** its world-mm centroid lies ≤ 5 mm from the centroid of F.
- No subsampling.

The centroid clause decided no match (0 of 88).

The reviewer's own save-time rule is also replicated: rectangle and pen footprints subsampled to about 4,000 points, and pen fill only from commit `53e106b` (2026-11-28 02:21) on. Under it, **85 of 88 recorded fates reproduce exactly**. The other 3 (Study-027 #7, Study-048 #1, #2) differ only because the unified rule uses the full footprint where the reviewer subsampled it (class `matching_rule`).

### A4. T3: reconciliation of every mark

`clone_mark_reconciliation.csv` has one row per mark. Its columns cover:
- the recorded fate, the reviewer replica, the production core and extent, the arm-A core and extent, and arm B;
- whether they agree, and the explanation;
- the first run's fate and why it differed.

Results:
- **85 agree.**
- **3 are `matching_rule`.**
- **0 are `detector_version`, `input_difference` or `unexplained`.**

The marks the review named are now reconciled:
- Study-041 #1–3, Study-042 #1 and Study-027 #8 are all **shown_core**.
- Study-029 #1 and #4 are **shown_core** (#18; they also touch E12-excluded #20).
- Study-058 #1 is **not_generated**, as recorded.
- Study-030 #4 and Study-059 #1 are **gate_only** (G1_volume), as recorded.

### A5. T4: corrected mark-level classification

Scope: 88 marks in 26 exams. CIs are 95 % study-clustered percentile bootstrap intervals (2,000 resamples, seed 20261203).

| Class | Marks | Share | 95 % CI |
|---|---|---|---|
| shown_core: overlaps a candidate production showed | 34 | 38.6 % | 23.1–54.9 % |
| generated_extent_incomplete: inside a shown candidate's extent, not its core | 6 | 6.8 % | 2.0–11.5 % |
| rule_only: on rule-excluded objects (first-match rules: E15 10, E17 4, E6 3, E3 2, E25 2, E1 1, E5 1; one mark can name several) | 15 | 17.0 % | 7.1–29.8 % |
| gate_only: on gate-dropped objects only (G1–G3, or the hard G0/G4) | 10 | 11.4 % | 3.4–20.5 % |
| not_generated: no object at any stage | 23 | 26.1 % | 15.8–38.4 % |

- **Priority:** shown_core > extent > rule > gate > not generated.
- **Clustering is strong:** Study-027 has 11 marks, Study-075 11, Study-066 10 and Study-122 6. The per-study table is in the JSON.

### A6. T5: cost of rules and gates, kept separate

Source: arm-B rows (`CSS_KEEP_ALL=1 CSS_SOFT_GATES=1`) plus the `albus_rules` predicates. Scope: 26 PASS studies, for the marks that are not shown_core and not extent.

| Arm | Marks recovered | Extra unread objects per study (95 % CI) | Marks per 100 extra objects (95 % CI) |
|---|---|---|---|
| All rules off, gates on | 15 | 55.9 (46.9–64.8) | 1.03 (0.40–1.75) |
| Gates soft, rules on | 6 | 13.2 (7.8–18.9) | 1.75 (0.00–4.18) |
| All rules and gates off | 24 | 114.3 (100.3–130.8) | 0.81 (0.37–1.32) |
| Group vascular (E5–E7) | 4 | 3.5 (1.7–5.5) | 4.4 (0.0–15.8) |
| Group midline (E13, E22, E25) | 2 | 2.6 (1.7–3.6) | 3.0 (0.0–6.7) |
| Group definitional (E1, E2, E16) | 1 | 2.6 (1.2–4.3) | 1.5 (0.0–4.1) |

**Top 3 single rules by marks recovered when only that rule is off:**

| Rule | Marks recovered | Extra objects in total | Marks per 100 extra objects (95 % CI) |
|---|---|---|---|
| E6 | 3 | 5 | 60 (0–200) |
| E1 | 1 | 63 | 1.6 (0–4.3) |
| E5 | 1 | 77 | 1.3 (0–4.5) |

Every other single rule recovers 0 marks. E15, named first on 10 marks, recovers none alone, because other rules also fire on those objects.

Limits of these numbers:
- E6's rate rests on 3 marks in a few exams. The CI is uninformative, and the result must not be acted on without Phase A evidence.
- G0 and G4 stay hard drops even in arm B, so they cannot be costed.
- E12 cannot be costed: objects whose `_band` is unknown count as E12-not-firing (an upper bound for E12-only returns).

**Marks are an incidental, candidate-anchored floor. They were drawn by one reader during candidate review, and they are not a reference standard. No sensitivity can be derived from them.**

### A7. T6: how E12 was treated in the rule-parity check

E12 tests the in-memory flag `_band`, which no CSV records. In `rule_parity.py`:
- kept rows got `_band=False`;
- the 34 rows recorded as E12 got `_band=True`;
- every other excluded row got `_band=False`.

So the **34 E12 objects are included in the 6,740 excluded objects** (8,510 objects in total). For them, parity was checked on two things: first-match order (no earlier rule, E1–E4 or E15, fires) and the E12 reason text, which is a constant. The E12 predicate itself was **not recomputed**, because its input is not observable.

For every other row, `_band=False` follows from production's first match, except for objects excluded by rules that come before E12. There the band is unknown but cannot change the first match.

### A8. Conclusions restated

| Earlier statement | Status |
|---|---|
| "35 marks had no candidate object; most missed lesions are lost at candidate generation" | **Withdrawn.** 23 / 88 (26 %, CI 16–38 %) are not generated. The largest class is shown_core, 34 / 88 (39 %): the reader drew the miss on or next to a candidate production already showed (extent beyond the candidate, an adjacent lesion, or a call on part of it). 6 more lie inside a shown extent. |
| "Loosening rules would recover little" | **Restated.** 15 / 88 marks (17 %, CI 7–30 %) sit on rule-excluded objects; that share is not small. Recovering them costs about 1 mark per 100 extra unread objects (all rules off: +56 objects per study). Single rules recover almost nothing because rules co-fire; the exception is E6, which is too imprecise to act on. Gates: 10 marks; softening them returns 6 at +13 objects per study. |
| "+114 extra objects per study for rules off" | **Corrected.** That figure mixed rules and gates. Rules alone: +56 per study. Gates alone: +13. Both: +114. |
| Rule parity "for all 8,510 objects" | **Qualified.** See A7: E12 is order- and text-checked only. |

These proportions describe where an incidental, candidate-anchored set of misses sits. They are not a sensitivity, and they cannot rank pipeline stages for the whole disease burden until Phase A free reads exist.

**The recommendation is revised.** The earlier "candidate generation first" is no longer supported as the single next lever. The next analysis should cover three things together:
1. The shown_core and extent marks (40): why the reader marked a miss next to a shown candidate. This is an extent or splitting question for NOX and the candidate outline.
2. The not_generated marks (23).
3. The vascular / E6 rule-only marks.

All three on clones, read-only.
