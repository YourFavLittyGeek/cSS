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
