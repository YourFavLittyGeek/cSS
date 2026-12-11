# Task B: Study-027 influence analysis

All numbers below come from committed outputs. The Study-027 rows are **subtraction** (all exams minus the exams without Study-027); no new run was made. Study-020 is excluded throughout (owner decision of 2026-12-07, a processing problem). Script: `analysis/stage15_derive.py`; output: `analysis/stage15_derived.json`.

**Correction to the brief.** Under P1, Study-027 contributes **37 of 64** never-generated lesions (Study-020 excluded), not 37 of 65. The figure of 65 includes Study-020's lesion, from the 55-exam run.

## B.1 Lesion fates (R2 free-read reference)

| Config | Subset | Lesions | Shown | Never generated | Outline incomplete | Gate | Rule | Other/unknown | Unweighted |
|---|---|---|---|---|---|---|---|---|---|
| P1 | All | 139 | 52 | 64 | 10 | 10 | 3 | 0 | 0.374 |
| P1 | Without Study-027 | 96 | 50 | 27 | 10 | 6 | 3 | 0 | 0.521 |
| P1 | Study-027 only | 43 | 2 | 37 | 0 | 4 | 0 | 0 | 0.047 |
| BASE | All | 139 | 71 | 52 | 8 | 8 | 0 | 0 | 0.511 |
| BASE | Without Study-027 | 96 | 64 | 20 | 8 | 4 | 0 | 0 | 0.667 |
| BASE | Study-027 only | 43 | 7 | 32 | 0 | 4 | 0 | 0 | 0.163 |

Sources: P1 from `audit/free_read_results/followup_sensitivity.json` (arm b); BASE from `cSS_pipeline_v4.13/audit/final_results/final_m_summary.json` (tables.BASE.free_read).

BASE has no "removed by rule" class. Under soft rules, rule-hit objects are shown and flagged instead of removed: 24 of the 71 shown lesions are "shown, flagged".

## B.2 Study-027's share of each failure

| Failure | P1: Study-027 / all | BASE: Study-027 / all |
|---|---|---|
| Not shown (total) | 41 / 87 (47 %) | 36 / 68 (53 %) |
| Never generated | 37 / 64 (58 %) | 32 / 52 (62 %) |
| Removed by gate | 4 / 10 | 4 / 8 |
| Outline incomplete | 0 / 10 | 0 / 8 |
| Removed by rule | 0 / 3 | — |

**BASE never-generated lesions, by first failing stage** (lesions; patients in brackets):

| Stage | All | Without Study-027 | Study-027 |
|---|---|---|---|
| Zone: WM / deep label beyond +4 mm | 12 (5) | 5 (4) | 7 |
| Zone: beyond pial band | 2 (2) | 2 (2) | 0 |
| Darkness | 28 (6) | 7 (5) | 21 |
| Ridge | 2 (2) | 2 (2) | 0 |
| Seed | 8 (4) | 4 (3) | 4 |

The P1 stage split without Study-027 is not in the committed follow-up file. Only the 55-exam P1 stage split exists: zone 29, darkness 26, ridge 5, seed 5.

## B.3 Is candidate generation still the largest failure class without Study-027?

**Yes, under both configurations.** Without Study-027, never-generated lesions are 27 of 46 not shown (59 %) under P1 and 20 of 32 (63 %) under BASE. The next class is outline incomplete: 10 under P1 and 8 under BASE.

The *absolute* burden is, however, small and spread thin. Under BASE without Study-027 there are 20 lesions; the per-stage patient counts are 4, 2, 5, 2 and 3. **The number of distinct patients across all stages is not recorded** (the patient counts per bucket cannot be summed, because a patient may appear in several buckets). Per-exam distribution is not available (see Task F), so I make no claim that the misses are spread evenly.

## B.4 Effect on the headline estimate

- **P1, weighted:** 0.467 with Study-027 versus 0.614 without. Study-027 alone moves the weighted estimate by 0.15.
- **BASE, unweighted:** 0.511 versus 0.667 (a difference of 0.156). No BASE weighted value exists (Task A).

**Primary analysis vs exclusion analysis.** No pre-specified rule excludes Study-027, so the all-exam figure must be the primary analysis. The figure without Study-027 is a post hoc sensitivity analysis, and it was chosen *after* seeing that this exam drives the misses. It must be labelled that way.

## B.5 Independent adjudication: is there enough material?

**What exists:**

- `final_tags_summary.json`: owner tags for Study-027, covering 38 "lost" lesions (27 real, 10 mark misplaced, 1 not cSS). The 82 tags were assigned between 11:01 and 11:09 on 2026-12-09, about 6 s per lesion, on gallery pictures with a 40 mm field. The tagger is not named. This is a **screen, not an adjudication**.
- `final_s027_labels.json`: anatomical labels and depths for 23 Study-027 lesions. For example, lesion 1 sits in left cerebral white matter, 12 mm deep in the labels and 3.3 mm from the nearest cortex.
- R2's marks, in the project's review data (Mac-local, not in Git).

**Discrepancy not resolved.** The tags count **38** lost Study-027 lesions, whereas BASE leaves **36** not shown (43 − 7). The tag set was probably made on a different arm or lesion grouping; the record does not say which.

**What is missing for an independent adjudication:**

1. The SWI volume, the R2 mark footprints and the BASE candidate list, all for Study-027 only, viewed in the Percival reviewer on the owner's machine (no export outside it).
2. A second reader with cSS expertise who is blinded to R2's identity, to the detector output and to the owner tags. Ideally a third reader resolves disagreements.
3. A written protocol fixed *before* reading:
   - per lesion, classify as cortical superficial siderosis / deep or juxtacortical WM hypointensity (not cSS) / vessel / artefact / mark misplaced;
   - use a pre-stated depth criterion (for example, the 5 mm rule used in `final_s027.py`);
   - record the reader's confidence.
4. Pre-specified use of the result: lesions judged not cSS are removed from the reference **in both P1 and BASE**, and both analyses are reported.

**This adjudication was not performed and no lesion was relabelled.**
