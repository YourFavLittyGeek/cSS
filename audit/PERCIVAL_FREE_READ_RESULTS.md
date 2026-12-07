# PERCIVAL: Phase A free-read results

**Every number in this document is development data, not a validation result.** All 117 exams are development data. The free reads come
from one reader (R2), are the reference used here, and are not ground truth.

Tool: `reference_audit/tools/p1_free_read_analysis.py` (1.0). Results (counts only): `audit/free_read_results/*.json`.
The live project was read only (fingerprinted before and after every detector run and the whole analysis: unchanged). No record was
changed, added or relabelled. No training.

## In plain language

1. **The reads are complete and intact.** 55 of 55 exams have one valid Phase A record by R2. The hash chain verifies. There are no
   validation flags, no non-assessable hemispheres, no earlier reads by R2 and no unsubmitted drafts.
2. **R2 marked 141 lesions in 34 exams** (339 marks; 21 exams had none). One exam alone holds 43 of the 141 lesions, so
   lesion-level figures lean heavily on it. Hemisphere and patient figures do not.
3. **With the new P1 defaults, ALBUS shows about 8 in 10 R2-positive hemispheres and patients, but fewer than half of the lesions.**
   Weighted figures: lesion 47 %, hemisphere 84 %, patient 87 %. Production as reviewed: 35 %, 68 % and 74 %.
4. **The new defaults gained 17 lesions, all previously removed by soft rules.** They now show as flagged objects, and 48 of the 53
   shown lesions fall within the K = 50 budget.
5. **Most remaining misses are never generated** (65 of 88): outside the search zone (29) or not dark enough (26). Rules and gates
   now remove only 13 lesions (3 by E1, 10 by the G1 volume gate).
6. **R2 and R1 disagree a lot at lesion level.** 92 of R2's 141 lesions were never called or marked by R1. 27 of R1's 81 lesion units
   were not marked by R2. Hemisphere agreement R2 vs R1: weighted kappa 0.41. **R2's free reads agree well with RAD's original grades**
   (same person, different time and method): weighted kappa 0.86.
7. **Top fixes the evidence supports** (section 7):
   - a soft G1 volume gate (13 lesions back, measured);
   - checking the search zone at the white-matter label boundary (up to 29 lesions, not simulated);
   - a soft E1 rule (3 lesions back, measured).

## 1. Read checks

| Check | Result |
|---|---|
| Records in `records.jsonl` | 55, all phase A |
| Hash chain (`workflow.verify_chain`) | 0 errors |
| Schema validation | 55 of 55 valid |
| Exams of the 55 with a valid Phase A record | **55** (0 missing, 0 refused, 0 duplicates, 0 superseded) |
| Reader IDs | R2 (55) |
| Validation flags | none |
| Washout | not applicable (no earlier read by R2 in the app) |
| Threshold-reader records | 0 |
| Hemispheres | 110 graded: grade 0 = 63, grade 1 = 18, grade 2 = 29; 0 non-assessable |
| All aids recorded hidden (checklist 2) | 55 of 55 |
| Unsubmitted drafts | 0 |
| Marks / lesions | 339 marks, 141 lesions, in 34 exams |

## 2. Method

- **Matching:** the P0 rule (`clone_reconcile.MATCH_RULE`), unchanged.
  - The footprint is used as stored: a box, a pen polygon filled on its slice, or points.
  - It is dilated once (6-connected).
  - An object matches if they overlap by at least 1 voxel, or if the world centroids are no more than 5 mm apart.
  - Only 1 of 141 lesion fates under (a) depends on the centroid clause alone, 0 under (b) and 1 under (c).
- **Lesions, not marks:** R2's marks are grouped with `p1_analysis.group_lesions`: the same arm-B object, or touching footprints in the
  same sulcal territory (DK labels).
  - Sensitivity check: grouping by footprint and territory only gives 221 lesions instead of 141.
  - Hemisphere and patient figures do not depend on grouping.
- **A lesion's fate** is the best class any of its marks reaches: shown > outline incomplete > removed by rule > removed by gate >
  never generated. A never-generated lesion gets the furthest generation stage any of its marks reached.
- **Arms:**
  - **(a)** the production list as reviewed (live `review/` and `work/`, read only);
  - **(b)** the P1 new defaults (`CSS_CONF=0`, `CSS_E12_INPUTS=1`, `CSS_SOFT_RULES=1`, `CSS_SOFT_RULES_ORDER=1`), run on fresh
    clones of all 55 exams with the deployed detector (c2add886…, merge d631e66);
  - **(c)** arm B: every exclusion rule off and gates G1–G3 softened (`CSS_KEEP_ALL=1`, `CSS_SOFT_GATES=1`, plus the rule flags
    recorded), same clones.
- **Sensitivity:**
  - a lesion counts as detected when it is shown;
  - a hemisphere counts as detected when R2 graded it at least 1 and at least one R2 lesion in it is shown;
  - a patient counts as detected when R2 graded either hemisphere at least 1 and at least one R2 lesion is shown;
  - 1 positive hemisphere with no mark is excluded (counted in the JSON).
- **Weights** (inverse probability by tier, from the Mac-local plan, re-derived in memory and identical to it):
  - A1 = 1 (all were read);
  - the A3 sample: concordant-positive pool 25 / 10 sampled = **2.5**; concordant-negative pool 31 / 10 sampled = **3.1**;
  - ratio estimator.
  - **Population represented:** A1 plus the concordant exams (91 of 117). The 26 A2 exams were not free-read and are not represented.
- **CIs:** study-clustered bootstrap, resampling studies within each design stratum, 2,000 resamples, 95 % percentile intervals.

## 3. Lesion fates (141 R2 lesions)

| Class | (a) production as reviewed | (b) P1 new defaults | (c) arm B |
|---|---|---|---|
| Shown | 36 | **53** (36 unflagged, 17 flagged only) | 69 |
| Outline incomplete (touches an outline, not a core) | 2 | 10 | 7 |
| Removed by rule | 20 | 3 | 0 |
| Removed by gate | 14 | 10 | 2 |
| Never generated | 69 | 65 | 63 |

**Removed by rule:**
- (a): E15 8, E12 4, E1 4, E25 3, E18 2, E5 2, E3 1, E17 1 (a lesion can name several rules).
- (b): E1 3 (the only rule still in the hard set that removes an R2 lesion).

**Removed by gate:** (a) G1 volume 14; (b) G1 volume 10; (c) G0 tiny 2.

**Shown but flagged in (b):** 17 lesions, by first soft rule E15 8, E12 4, E25 3, E18 2, E5 2, E3 1, E17 1. These are exactly the 17
lesions that production removed by a rule.

**Arm B, what production would have done to the shown lesions:**
- 36 have no rule and no soft gate;
- 5 fail only a soft gate (G1);
- the rest have rules firing: E17 11, E7 11, E21 10, E4 8, E12 8, E15 8, E18 8, E19 7, E20 6, E5 6, others ≤ 4.

**Never generated, by the furthest generation stage:**

| Stage | (a) | (b) | (c) |
|---|---|---|---|
| Zone (outside the search zone) | 29 | 29 | 29 |
| Darkness (no zone voxel with z < −2) | 26 | 26 | 25 |
| Ridge (no dark zone voxel above the weak ridge percentile) | 6 | 5 | 5 |
| Seed (weak component without a strong seed) | 8 | 5 | 4 |

**Concentration:** 37 of the 65 never-generated lesions under (b) come from the one exam with 43 lesions. Without it: zone 13,
darkness 7, ridge 5, seed 3.

**Outside-zone marks** (mark level, (b)), 50 marks in 9 exams:
- 37 in voxels the anatomy labels as white matter or deep nuclei;
- 13 just beyond the pial band;
- 0 at the skull-strip rim;
- median distance to the zone 3.6 mm and 3.3 mm respectively; none within 1 mm.

**Transitions (a) → (b):**
- rule → shown 17; gate → outline incomplete 4; never generated → outline incomplete 4;
- every other lesion keeps its class;
- **no lesion shown in (a) is lost in (b).**

## 4. Sensitivity of ALBUS (development data, not a validation result)

**Weighted (IPW by tier) [95 % CI], with the unweighted figure labelled separately:**

| Level | (a) production, weighted | (a) unweighted | (b) P1 new defaults, weighted | (b) unweighted |
|---|---|---|---|---|
| Lesion (n = 141, 34 exams) | 0.35 [0.22, 0.54] | 0.26 (36/141) [0.15, 0.43] | **0.47 [0.29, 0.69]** | 0.38 (53/141) [0.22, 0.60] |
| Hemisphere (n = 46 positive) | 0.68 [0.55, 0.78] | 0.59 (27/46) [0.47, 0.70] | **0.84 [0.76, 0.92]** | 0.78 (36/46) [0.67, 0.88] |
| Patient (n = 34 positive) | 0.74 [0.58, 0.87] | 0.68 (23/34) [0.50, 0.82] | **0.87 [0.79, 0.96]** | 0.82 (28/34) [0.71, 0.94] |

**Within the top K (shown by an object with rank ≤ K), weighted:**

| K | (a) lesion | (a) hemisphere | (a) patient | (b) lesion | (b) hemisphere | (b) patient |
|---|---|---|---|---|---|---|
| 10 | 0.28 | 0.64 | 0.68 | 0.29 | 0.64 | 0.68 |
| 20 | 0.30 | 0.68 | 0.74 | 0.33 | 0.71 | 0.76 |
| 30 | 0.32 | 0.68 | 0.74 | 0.36 | 0.74 | 0.80 |
| 50 | 0.35 | 0.68 | 0.74 | 0.43 | 0.77 | 0.80 |

CIs and unweighted top-K figures are in `free_read_sensitivity.json`.

- Under (b), 5 shown lesions rank above 50, behind the "Show N below budget" button. Two positive patients are detected only through
  those objects.
- The weighted figures are higher than the unweighted ones because the concordant-positive sample (weight 2.5) is detected more often
  than the A1 exams, which by construction hold the disagreements.

## 5. Agreement

**R2 (free read) vs R1 (candidate-based reads)**
- **R2 lesions that R1 never called or marked: 92 of 141.**
  - By their production fate: never generated 52, removed by rule 18, removed by gate 11, shown 9, outline incomplete 2.
  - R1 called 27 of R2's lesions and marked 28.
- **R1 lesion units that R2 did not mark: 27 of 81.**
  - A unit is an R1 cSS call on a production object, or an R1 missed-lesion mark; marks matching a called object or each other form
    one unit.
  - Of the 27: 17 called objects only, 7 marks only, 3 both.
- **Hemisphere grades, R2 vs R1** (110 hemispheres, 55 exams):
  - R1's grades are `score_css` values from R1's accepted candidates (legacy final records), not graded directly;
  - linear weighted kappa **0.41 [0.27, 0.54]**; quadratic 0.49 [0.34, 0.63]; unweighted 0.32 [0.19, 0.46];
  - exact agreement 64 %; presence agreement 73 %.

| R2 \ R1 | 0 | 1 | 2 |
|---|---|---|---|
| 0 | 56 | 7 | 0 |
| 1 | 13 | 5 | 0 |
| 2 | 10 | 10 | 9 |

R2 graded higher than R1 in 33 hemispheres and lower in 7.

**R2 free read vs RAD's original grades** (same person, different time and method; 110 hemispheres):
- linear weighted kappa **0.86 [0.77, 0.93]**; quadratic 0.90 [0.83, 0.96]; unweighted 0.80 [0.69, 0.90];
- exact agreement 88 %; presence agreement 91 %.

| R2 \ RAD | 0 | 1 | 2 |
|---|---|---|---|
| 0 | 54 | 8 | 1 |
| 1 | 1 | 14 | 3 |
| 2 | 0 | 0 | 29 |

## 6. Limits

- One free reader. Lesion counts lean on one exam (43 of 141 lesions).
- R2 marked many lesions that R1 never saw. Some may not be cSS. Nothing here adjudicates them.
- The A2 exams (26) are not represented. The weighted figures describe A1 plus the concordant exams only.
- Lesion grouping is a rule, not a reading: 141 lesions, or 221 with footprint-only grouping. Hemisphere and patient levels are unaffected.
- The outside-zone and darkness findings come from the generation record. They tell where generation stopped, not whether the marked
  tissue is cSS.
- Production (a) is the list as reviewed. Some of those lists come from earlier detector runs, so 8 lesion fates differ between (a)
  and the fresh (b) clones without a rule change (4 never generated → outline incomplete, 4 gate → outline incomplete).

## 7. Top 3 detection fixes the evidence supports

1. **Make the G1 volume gate soft** (keep the object, flag it, list it last), like the soft rules.
   - **Recovers 13 R2 lesions in 10 exams** (measured: arm B shows them, their objects fail only G1, and no hard-set rule fires).
   - Cost: about 60 extra objects per exam (median 37, max 283) on top of a list of about 63. Most would sit below the K = 50 budget,
     so the gain within the budget is smaller and needs its own ordering test.
2. **Check the search zone at the white-matter / deep-nucleus label boundary** before changing anything.
   - **Up to 29 lesions** (9 exams; 13 outside the largest exam) are never generated because they fall outside the zone: 37 of 50
     marks lie in voxels labelled white matter or deep nuclei, a median 3.6 mm from the zone.
   - This could be label or registration error at those sites, or tissue that is not cSS. It was not simulated.
   - Next step: look at these marks on the images (adjudication), then test a zone change on clones.
3. **Make E1 soft** (move it out of the hard set).
   - **Recovers 3 R2 lesions** (measured: E1 is the only hard rule that removes an R2 lesion under the new defaults).
   - Cost: about 10 extra objects per exam (median 10, max 29).
   - E1 is in the hard set by owner decision, so this needs the owner.

**Not chosen:** the darkness threshold (26 lesions). 19 of them are in one exam, and their neighbourhood is mostly outside the zone.
That makes it the same zone question as fix 2, not a separate threshold problem.
