# Free-read requirement for the 117 exams (P0.2 / P0.6)

**Status:** the analysis is *Completed and verified*. Starting the reads is *Pending project-owner review* (decision D4).

**Short answer: not all 117 exams need a new read.**
- **35 exams** need an independent Phase A free read.
- **20 more** are a planned sample.
- **26** need one *only if* they are to be used for whole-scan or missed-candidate evaluation.
- **36** need nothing at this stage.

The existing expert work stays valid for what it is: candidate-level labels, missed-candidate marks and expert-corrected AI segmentations. Nothing is re-done for its own sake.

## 1. What the existing reads can and cannot support

| Use | Supported by the 117 candidate-assisted reads? |
|---|---|
| Per-candidate labels (cSS / Vessel / Normal / Artifact / Microbleed) for ALBUS, LUMOS and NOX development | **Yes.** 1,770 calls, all reviewed. |
| Missed-candidate examples (lesions ALBUS did not show) | **Yes, as found examples**: 88 marks. They do not measure how many were missed. |
| Outline training as *expert-corrected AI segmentations* | **Yes**: 71 outlines. |
| Hemisphere or exam grade as a reference standard | **No.** The grade was computed from accepted candidates. A lesion that never became a candidate and was not marked is invisible to it. |
| Whole-scan sensitivity of ALBUS, or "no missed lesions" in an exam | **No.** No exam had a candidate-free search, and 36 were saved before marks could be stored. |
| Independent final evaluation of any model | **No.** The exams were trained on or consulted as test (P0.1), with one reader. The sealed lockbox (P0.5) is the route to this. |

## 2. Evidence that extra reading is needed for some exams

Hemisphere-level comparison: the expert's computed grade against `radiologist_grades.csv`, presence vs absence.

| | Radiologist positive | Radiologist 0 |
|---|---|---|
| **Expert positive** | 49 | 7 |
| **Expert 0** | 31 | 147 |

38 discordant hemispheres fall in 35 exams. The radiologist grade's provenance is not recorded (who read it, when, and whether blinded to ALBUS), so neither read can be taken as correct. Discordance means **"the reference is uncertain here"**, not "the expert was wrong".

The 31 hemispheres that are radiologist-positive but expert-0 are the pattern a candidate-assisted read would produce if ALBUS never offered the lesion. Of the 35 discordant exams:
- 10 have missed marks;
- 17 have at least one accepted cSS;
- 10 were saved before the mark-save fix.

## 3. Reading tiers

The rules are in `reference_standard/workflow.py`. Counts are in `phaseA_plan_summary.json`; the per-exam plan is kept only on the Mac.

| Tier | Rule | Exams | Required for | Partition (dev / test / unknown) |
|---|---|---|---|---|
| **A1 required** | Hemispheric discordance expert vs radiologist, or a grade missing | **35** | Any exam- or hemisphere-level reference use | 26 / 5 / 4 |
| **A2 conditional** | Saved before the mark-save fix, no marks: the missed-lesion search may be incomplete | 26 | Only for missed-candidate or whole-scan evaluation | 17 / 6 / 3 |
| **A3 sample** | Deterministic sample of concordant exams: 10 positive, 10 negative | 20 | Estimating how often candidate-assisted reading misses or changes a grade. Without it, the A1 result cannot be generalised. | 16 / 0 / 4 |
| none | Concordant, saved after the fix | 36 | Nothing now | 26 / 3 / 7 |

Reading load: **55 exams** for the core plan (A1 + A3), and 81 if A2 is needed. 4 of the selected exams need `/Volumes/Percival` mounted.

## 4. Who should read

*Changed 2026-12-03: R2 is now required for A1, no longer only preferred. The reason is the owner confirmation that R1 also read M02–M11, on whose calls the E12–E25 thresholds were set (implementation report, Addendum D4).*

1. **Required for the 35 A1 exams: a second, independent reader (R2).** R2 has never seen ALBUS output for these exams and reads in Phase A only. R1 does not substitute for R2 on A1. R2's reads plus R1's give two readers, and adjudication then reaches `independent_adjudicated`.
2. **R1 may read the A3 sample (20) and the A2 exams (26)** after a washout of at least 28 days per exam (a project heuristic; from 2026-12-30 every exam qualifies). Before the washout the code labels R1's reads `independent_memory_caveat`; after it, `independent_single_reader`. R1 has already seen these exams with candidates, and R1's M-series calls set the detector thresholds, so true independence is not reached. R2 for these exams too is better, if available.
   - *Not yet enforced in code:* `reference_standard/schema.py` does not check which reader read an A1 exam. Adding that check (A1 needs an R2 Phase A read) is a P1 item.
3. In all cases, read from `phaseA_reader_list.txt`. It contains study codes only, shuffled across tiers. Do not open `phaseA_plan.csv` first, because the tier would tell the reader why an exam was picked.

## 5. What is not asked

- No re-read of the 1,770 candidate calls.
- No redrawing of the 71 outlines.
- No re-marking of the 88 missed marks.
- No reading of the 36 "none" exams.
- No new MRI processing of the cohort. Phase A uses the existing images in the reviewer with ALBUS layers hidden. The reviewer toggle for this is a P1 item and is not built in P0.

## Addendum (2026-12-03, after independent review): verification bias, weights and provisional tiers

1. **Tier selection is outcome-dependent, so record the selection probabilities.**
   - A1 is selected *because* the expert read and the radiologist grade disagree. A sensitivity computed only on Phase-A-read exams would be verification-biased (partial verification).
   - Every exam's tier, and its probability of being Phase-A read, must therefore be recorded before reading starts:

     | Tier | Selection probability |
     |---|---|
     | A1 | 1 |
     | A2 | 1 if A2 is read, else 0 |
     | A3 | 10/n for each concordant stratum (n = stratum size, from the plan) |
     | Not selected | 0 |

   - Store them in the Mac-local `phaseA_plan.csv` (a P1 addition to `workflow.py`). They are not committed.
2. **Any whole-scan sensitivity must use inverse-probability weights.**
   - The *unread* exams must be counted: weight each Phase-A-read exam by 1/selection probability, so that the A3 sample stands for the unread concordant exams.
   - Report the weighted estimate with a study-clustered CI.
   - An unweighted figure from the 55 (or 81) read exams must not be quoted as a sensitivity.
   - Exams with selection probability 0 that are not represented by any sampled stratum make the estimate undefined. Any reported estimate is restricted to the stratified population.
3. **The tiering is provisional until the provenance of `radiologist_grades.csv` is known.**
   - A1 depends entirely on that file: who graded, when, whether blinded to ALBUS, and with which scale. If it was not an independent read, A1 is not a meaningful discordance set and the plan must be redrawn.
   - Until then, the 35 / 26 / 20 / 36 split is a planning proposal, not a requirement.
4. **The 28-day washout is a project heuristic, not a standard.** No reading-study guideline fixes a washout for this task. 28 days was chosen as a conservative project default and is recorded as such in `schema.MIN_WASHOUT_DAYS`. A second reader (R2) avoids the question entirely.
