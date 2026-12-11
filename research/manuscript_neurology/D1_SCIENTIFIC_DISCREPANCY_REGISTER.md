# Deliverable 1: Scientific discrepancy register

**Source audited:** the 56-page revised manuscript (`research/manuscript_revision/Percival_Methodology_Manuscript_Revised.docx`, built from files 09 and 10, with 13 appended). It was checked against the primary records it was drawn from. All of these were read only and none was changed:

| Code | Primary record |
|---|---|
| [REC] | `cSS_pipeline_v4.13/reference_audit/117_review_recovery/` (`summary.json`, `manifest_117.csv`, `RECOVERY_INVENTORY.md`, `FREE_READ_REQUIREMENT.md`) |
| [FR] | `audit/PERCIVAL_FREE_READ_RESULTS.md` |
| [BENCH] | `cSS_pipeline_v4.13/docs/training/BENCH_STEP_A_RESULTS.md` |
| [FJ] | `cSS_pipeline_v4.13/docs/training/FINAL_JOB_REPORT.md` |
| [CODE] | source files at the commit checked out in this session (`fec77fd` lineage; branch `claude/inspiring-rubin-bcw8ef`) |

**Journal instructions:** the Neurology author center (neurology.org) returned HTTP 403 to automated access. Journal limits are taken from the commissioning brief and are marked **AUTHOR VERIFICATION REQUIRED** wherever the live instructions matter.

Status codes:
- **R**: resolved from a primary record;
- **U**: unresolved;
- **AV**: AUTHOR VERIFICATION REQUIRED;
- **AD**: author decision required.

Impact codes:
- **M**: main manuscript;
- **S**: supplement;
- **B**: both.

## A. Cohort accounting

| ID | Location (56-p source) | Problem | Evidence | Required action | Status | Impact |
|---|---|---|---|---|---|---|
| A1 | §16.1, §16.4 X1 | 117 vs 116 examinations | [REC] 117 exams with a final R1 review. [BENCH] 116 = 117 minus Study-020 ("Study-020 excluded"). Study-020: 5 R1 calls, 0 cSS, development partition, T1 route | Report both counts with the exclusion step | R (count); reason **AV** | B |
| A2 | §16.4 X1 | Reason for excluding Study-020 is not recorded | [BENCH] states the exclusion without a reason; no other record gives one | State "excluded by the data owner; reason not recorded" | AV | M |
| A3 | §16.4 X2 | 99 resolved patients vs 106 benchmark patients | [REC] 99 exams map 1:1 to 99 hashed patient keys; 18 exams have a blank key (mapping only in the identity vault, "Blocked by missing data"). [BENCH]/[FJ] use 106 patients. 99 + 18 = 117 ≠ 106, so the benchmark must group some of the 18 unresolved exams, or use a different identity source. Neither record documents how | **Do not reconcile.** Report both counts with their sources. Patient-level CIs depend on the grouping | **U / AV** | B |
| A4 | §16.1 | 18 unresolved exams | [REC] lists the codes: Study-008, 038, 050, 061, 065, 073, 079, 103, 112, 116, 117, 120–126; partition "unknown" | List them in the supplement cohort table | R | S |
| A5 | §16.2 vs §19.1 | 1,770 R1 calls vs 1,765 benchmark candidates vs 1,761 read candidates | 1,770 − 5 (Study-020) = 1,765 [REC, BENCH]. The benchmark re-gathered candidates on clones, and 4 of the 1,765 had no matching call ("4 unread") → 1,761 labelled. [REC] reports 0 unreviewed on the original lists | Report all three in a flow table. **The reason the 4 clone candidates did not match remains AV** | R (arithmetic) / AV (cause) | B |
| A6 | §16.2 | cSS counts | 139 accepted cSS in 45 exams [REC]. All 139 are in the 116 benchmark exams (Study-020 had 0). Benchmark: 46 cSS *patients*, which includes expert-marked missed cSS in the denominator [FJ] | Keep the exam count (45, R1 calls) separate from the patient count (46, calls + marks, benchmark identity) | R | B |
| A7 | §19.1 | Lesion denominators: 191 (top-30) vs 141 (R2) vs 189 (M pass) | [BENCH] 191 cSS lesions in the top-30 denominator (R1 calls + marks, grouped). [FR] 141 R2 lesions. [FJ] 83 of 189 lesions not shown (M pass). These are three different lesion sets | Never pool them. Name each denominator explicitly | R (each defined) / AV (grouping rule for 191 and 189) | B |
| A8 | §16.2 | 88 R1 missed marks vs 52 "drawn marks" in the benchmark | [REC] 88 active (+2 deleted) marks in 26 exams. [BENCH]/[FJ] "52 drawn missed marks" | Report both. The selection from 88 to 52 is not documented | **AV** | B |
| A9 | §16.4 X6 | Mark completeness | [REC] `missed_lesion_search`: 36 exams "possibly incomplete" (review saved before the mark-save fix); 55 exams "no marks recorded (absence of marks is NOT absence of missed lesions)"; 26 exams with marks, "not a systematic whole-scan search" | State that the R1 marks are not a sensitivity reference | R | B |
| A10 | §16.1 | MRI availability | 111 local, 6 inaccessible (moved to the Pensieve store; drive not mounted) [REC] | Report | R | S |

## B. Readers and reference standards

| ID | Location | Problem | Evidence | Required action | Status | Impact |
|---|---|---|---|---|---|---|
| B1 | Abstract, §19.4, Fig. 12 | **Critical misattribution.** The source presents "65 of 88 missed lesions never generated (zone 29, darkness 26, ridge 5, seed 5)" as an analysis of **R1's 88 missed-lesion marks**. That is wrong | [FR] §3: under arm (b), of **141 R2 free-read lesions**, 53 were shown and **88 were not shown**: 10 outline incomplete + 3 removed by rule + 10 removed by gate + **65 never generated** (zone 29, darkness 26, ridge 5, seed 5). The equal count of 88 R1 marks is a coincidence. [REC] also has 65 "active marks in LUMOS-listed studies", a third, unrelated 65 | Correct it: 65/88 refers to **R2 lesions not shown**. R1's 88 marks have their own fate classes (B2) | **R: correction applied** | B |
| B2 | §19.4 | Fate classes of the R1 marks are inconsistent | Source: "shown_core 34, extent_incomplete 6, rule_only 15, gate_only 10, not_generated 23" (clone reconciliation). [REC] `miss_class` uses other categories (candidate_generation_failure 24, excluded_by_rule 17, extent_beyond_shown 14, generation_gate 13, mixed classes …) | Report R1 mark fates only with their named classification. Do not merge the two schemes | AV (which scheme is canonical) | S |
| B3 | §10.2, §19.4, §20 | **Mechanism wrongly stated.** The source says misses are due to "lesions inside the 3 mm mask rim" | [FR] "Outside-zone marks … 37 in voxels the anatomy labels as white matter or deep nuclei; 13 just beyond the pial band; **0 at the skull-strip rim**." 37 of the 65 never-generated lesions come from one exam (Study-027) | Correct to: outside the zone because of white-matter/deep-nucleus labelling or beyond the pial band, concentrated in one exam | **R: correction applied** | B |
| B4 | §16.2 | Who read, blinding, assistance | R1: one designated expert; read mode "validation", phase "initial", candidate-assisted; `ai_visible = False` recorded for 117 [REC] (interpreted as the score being hidden while ALBUS candidates were shown: **AV**). R2: free read of 55 exams, "all aids recorded hidden" 55/55, no earlier R2 read [FR]. RAD grades: provenance "pending project-owner review" [REC]; [FR] states R2 and RAD are the same person | Describe as recorded; flag the interpretation of `ai_visible` and the RAD provenance | AV | M |
| B5 | §16.2 | Adjudication | [FR] "Nothing here adjudicates them" (R2 lesions that R1 never saw). No adjudication of any reference | State "no adjudication" | R | M |
| B6 | §16.2 | Definition of a positive lesion (R2) | [FR]: marks grouped into lesions (same arm-B object, or touching footprints in the same DK territory); 339 marks → 141 lesions; footprint-only grouping gives 221. Detection = shown object overlapping the dilated footprint by ≥ 1 voxel or with centroid ≤ 5 mm | Report in Methods, with the 221 sensitivity analysis | R | B |
| B7 | §16.2 | Uncertain or missing labels | R1: 0 uncertain, 0 unreviewed [REC]. 4 unread candidates on clones [BENCH], never used as labels [FJ]. R2: 1 positive hemisphere without a mark was excluded [FR] | Report | R | S |
| B8 | §16.3 | Lesions R2 found that R1 did not | [FR] 92 of 141 R2 lesions were never called or marked by R1; 27 of 81 R1 lesion units were not marked by R2 | Include: both references are imperfect | R | M |
| B9 | §21 | Whether R2's extra lesions are true cSS | [FJ] tagging of 139 lesions not shown: "real", "misplaced mark" (e.g. Study-027: 27 real, 10 misplaced, 1 not cSS) | Mention only as reader self-review, not adjudication | AV | S |

## C. Performance metrics

| ID | Location | Problem | Evidence | Required action | Status | Impact |
|---|---|---|---|---|---|---|
| C1 | §19.1 | ALBUS 0.707, NOX 0.910, stack 0.911 | [BENCH]: albus 0.707 [0.694, 0.724]; nox 0.910 [0.906, 0.914]; frozen-v1 0.911 [0.906, 0.916]; brackets = min–max over 5 seeds, **not CIs** | Report the ranges as seed ranges. **No bootstrap CI for these AUROCs is in the records** | R / gap | M |
| C2 | §19.1, §20 | The stack is said to "add almost nothing" (acceptable), but the source table invites a comparison of 0.911 > 0.910 | Ranges overlap almost completely; no paired test of stack vs NOX in [BENCH] | State "no evidence of improvement over NOX" | R | M |
| C3 | §19.2 | **Protocol hold-out mislabelled.** The source table gives "ALBUS 0.828 / NOX 0.891" | [BENCH]: both values are **NOX**: hold-out 1.5T/3 mm = 0.828 (vs 0.834 within-cohort); hold-out 3T = 0.891 (vs 0.931). 1.5T and 3T/3 mm have 1 patient each | Correct | **R: correction applied** | B |
| C4 | §19.2 | **The acquisition shortcut unit is mis-stated.** It is presented as a candidate-level model | [FJ]: "Acquisition settings alone predicting the **patient's** cSS status: AUC 0.45 [0.34, 0.56]" (without Study-027: 0.38 [0.28, 0.49]) | Correct the unit. A CI spanning 0.5 does not exclude shortcuts; an AUC below 0.5 with an upper bound of 0.56 shows no *detectable* patient-level association | **R: correction applied** | B |
| C5 | §19.2 | 1.5T/3 mm vs 3T | Field strength and slice thickness are confounded in this subgroup (candidates: 3T 1,364; 1.5T/3 mm 328; 3T/3 mm 39 with no cSS; 1.5T 30) [BENCH]. Per-protocol AUROC used seed 0 only | State the confounding; the effect cannot be attributed to B0 or slice thickness alone | R | B |
| C6 | §19.3 | LUMOS 0.79 | [FJ] lumos-depth1 CNN ensemble 0.793 (0.811 without Study-027); training AUC 1.0; shuffled labels 0.45; swi2 CNN 0.724; swi2 pixel model 0.565 → 0.524 | Report with the architecture (E1). Training AUC 1.0 indicates overfitting | R | B |
| C7 | §19.3 | Re-admission | [FJ] NOX + LUMOS − NOX = +0.005 [−0.006, +0.023]; ALBUS + NOX + LUMOS − ALBUS + NOX = +0.012 [−0.001, +0.034]. Top-30 45/46 in both arms. CI method: paired, 5 seeds (bootstrap type **AV**) | Report both | R / AV | B |
| C8 | Abstract, §19.4 | Weighted lesion sensitivity 0.47 vs 53/141 = 0.376 | [FR]: IPW **ratio estimator** by design tier. Weights: A1 = 1; concordant-positive 25/10 = 2.5; concordant-negative 31/10 = 3.1. Represents A1 + concordant exams (**91 of 117**); the 26 A2 exams are not represented. CI: study-clustered bootstrap within strata, 2,000 resamples. Unweighted 0.38 (53/141) [0.22, 0.60]. [FR] notes weighting raises the estimate because the concordant-positive sample is detected more often | Report both, with population and strata. **Tier A1 depends on `radiologist_grades.csv`, whose provenance is pending** ([REC], [FREE_READ_REQUIREMENT] addendum point 3), so the stratification itself is provisional | R (estimator) / **AV (tiering validity)** | B |
| C9 | §19.4 | **Configuration mismatch.** 0.47 is attributed to the "current default" | [FR] arm (b) = `CSS_CONF=0, CSS_E12_INPUTS=1, CSS_SOFT_RULES=1, CSS_SOFT_RULES_ORDER=1` on deployed detector c2add886. The current app environment [CODE `app/css_app.py:103–126`] also sets `CSS_ZONE_WM_MM=4` and `CSS_SOFT_E1_CORE=1`, which arm (b) did not include ([FR] lists the WM zone change as "not simulated") | Describe 0.47 as the "P1 soft-rule configuration", not the current app configuration. The detection performance of the current configuration is **not measured** | **R: correction applied / gap** | B |
| C10 | §19.4 | Hemisphere and patient sensitivity | [FR] weighted 0.84 [0.76, 0.92] (36/46 unweighted 0.78); 0.87 [0.79, 0.96] (28/34 unweighted 0.82). Production as reviewed (arm a): 0.68 and 0.74 | Report | R | M |
| C11 | §19.5 | κ_w 0.41 | [FR] linear weighted κ 0.41 [0.27, 0.54]; quadratic 0.49; unweighted 0.32 | Report linear with CI | R | M |
| C12 | §19.5 | Dice 0.91 / 0.35 | [REC] summary-level only; the per-outline distribution and the Dice definition are in `corrected_outlines.csv`. Outlines **started from the ALBUS extent** in 64/71 cases, so agreement with the extent is inflated by construction (anchoring) | Qualify. Not a segmentation validation | R / AV | B |
| C13 | §19.1 | Top-30 metric | [BENCH] "top-30 cSS patients 44/46; top-30 cSS lesions 132/191; FP/exam in top 30 10.44" (counts unread candidates per FJ T5) | Define the metric in Methods | R | M |

## D. Model evaluation and leakage

| ID | Location | Problem | Evidence | Required action | Status | Impact |
|---|---|---|---|---|---|---|
| D1 | §17 | Patient separation | [CODE] `validation.check_partitions` refuses rows without a patient identity and requires each patient's exams in one partition; frozen folds sha 782050580c83b99d. **But** 18 exams have no resolved identity in [REC], while the benchmark uses 106 patients (A3) | Patient separation is enforced *under the benchmark's identity mapping*. Whether that mapping is correct for the 18 exams is **AV** | AV | B |
| D2 | §13, S7 §1 | Nested meta-level evaluation | [FJ] §7.4 "R1: nested does not run the 5-seed averaging; a seed-averaged Z mixes fold models"; "**R7: mild stacking leakage**" (not fixed) | State that a mild stacking leak is documented; the stacked AUROC is not a fully nested estimate | R | B |
| D3 | §11, §17 | Preprocessing inside folds | [CODE] fold-median imputation and standardisation (PenalizedLogistic.pre); λ by `fit_nested` with patient groups | Confined to training folds (code-level) | R | S |
| D4 | §13 | Calibration data | [CODE] `calibrate()` uses the pooled OOF meta-logits **with labels from all folds** (fold intercepts + common slope, then a global intercept refit). The calibration map is therefore fitted on the evaluation labels | State this. Calibration metrics on the same data would be optimistic; none are reported | R | B |
| D5 | §13 | Thresholds | [CODE] `meta.thresholds` selects red/green from development OOF probabilities and labels; [FJ] R5 "thresholds are unweighted" | Report as development operating points; no threshold-based performance is claimed | R | B |
| D6 | §17 | Historical test partition | Source: consulted three times (v002: slope 2.31, patient AUROC 0.52) | Keep. No independent test exists | R (as recorded) | M |
| D7 | terms | "Validation" wording | The source sometimes uses "validation" for the R1 read mode ([REC] read_mode = validation) | Use "development cross-validation" for all estimates; reserve "independent test"/"external validation" (none performed) | R | M |
| D8 | §17 | Calibration weights | [FJ] test change: calibration uses 1/incl_p weights (inverse inclusion), no cap | Add to the supplement | R | S |

## E. LUMOS

| ID | Location | Problem | Evidence | Required action | Status | Impact |
|---|---|---|---|---|---|---|
| E1 | §12, S6 | 1,425 vs 1,713 parameters | [CODE] SmallCNN with C = 3 input channels (swi3/swi2, 3×49×25): 224 + 1,168 + 33 = **1,425**. DepthCNN with C = 7 (depth1, 7×49×17): (7·9·8 + 8) + 1,168 + 33 = **1,713**. Same layer design; only the first layer differs | The 0.79 result is from the **depth1 ensemble (3 × 1,713-parameter members)**. The swi2 CNN (0.724) is the 1,425-parameter design. The main text said "1,425 parameters" while reporting the depth1 result | **R: correction applied** | B |
| E2 | §12 | Learning-curve LUMOS | [BENCH] LUMOS-depth1 trained 20 epochs reached 0.816 at 100 %; [FJ] L1 0.793 (epochs per member ≤ 40, early stopping) | Different runs; report separately | R | S |
| E3 | §8 | Active status | [CODE] RECIPES frozen-v1 `image_kinds=[]` | LUMOS contributes nothing to any reported stack result | R | M |

## F. Mathematics

| ID | Location | Problem | Evidence | Required action | Status | Impact |
|---|---|---|---|---|---|---|
| F1 | Eq. 12 vs S2 | Sato definitions inconsistent | Main text: "larger 2-D eigenvalue of the inverted slice". S2: "eigenvalues of −I, response −μ1". For a dark ridge the curvature of I across the ridge is positive: λ_max(H(I)) = −λ_min(H(−I)) ≥ 0. **S2 is consistent with this; the main text is wrong** (λ_max of H(−I) is ≈ 0 across a dark ridge) | Correct to R_σ = σ²·max(0, λ_max(H_σ I)). The exact skimage combination of eigenvalues and normalisation depends on the installed version (skimage is not installed in this audit environment): **AV** | R (sign) / AV (version form) | B |
| F2 | Eq. 13, S3 | "Exactly 15 % exceed P85" | numpy percentile (linear interpolation). For continuous data, about 15 % exceed it, not exactly. **Sato responses contain many exact zeros** (max(0,·)). If more than 85 % of shell voxels are 0, then P85 = 0 and R > 0 selects fewer than 15 %; ties at any value reduce the strict exceedance | Replace "exactly 15 %" with "at most about 15 %, fewer with ties" | R | S |
| F3 | Eq. 4.19 | log s4 contains ½·log depth, undefined at depth ≤ 0 | [CODE] s4 uses √max(depth, 0), so s4 = 0 when depth ≤ 0. Recalibration uses log(s4 + 0.05), which is defined everywhere | State that the additive form holds only for depth > 0 and s4 > 0; at depth ≤ 0, s4 = 0 and ℓ_math = a + b·log 0.05 | R | S |
| F4 | §10.5 / S4 | E23 missing | [CODE] `detect_css.py` defines no E23 (grep: E20–E22, E24–E29) | Report that rule identifiers are not contiguous; E23 does not exist in v4.18/4.19 | R | S |
| F5 | S4 | E8, E22 incomplete | E8 "artefact zone" and the E22 plane fit are procedural | AV: author to supply closed-form definitions or accept operational definitions | AV | S |
| F6 | S4 | "Complete specification E1–E30" | E10/E11 (mimic, off), E26 (inert at 0), E28/E29 (STRUCT off), E30 (CONF off) are inactive; E23 absent | Call it the "rule catalogue of v4.18/4.19 with activity status", not complete | R | S |
| F7 | §13 | Δ = 2σ | With two finite components, nanstd (population, ddof 0) = \|ℓ1 − ℓ2\|/2, so gap = 2·spread exactly | Keep; identifiability discussed | R | S |
| F8 | §10.6 | score_v4 multipliers | [CODE] confirmed. Main-text listing of the artefact-zone condition is incomplete | AV for the exact artefact-zone definition | AV | S |
| F9 | Ref. list | References unverified | No online verification possible (403 for the journal; references not checked) | Mark every reference AV | AV | B |

## G. Score and aggregation

| ID | Location | Problem | Evidence | Required action | Status | Impact |
|---|---|---|---|---|---|---|
| G1 | §13 | Calibration stages | [CODE] (1) per-fold slopes (diagnostic); (2) joint fit of fold intercepts + common slope, ridge λ = 1 on the slope; (3) slope fixed, single intercept refitted on all candidates; (4) weights 1/incl_p. All on development OOF meta-logits with development labels | Describe stage by stage | R | B |
| G2 | §13 | Meaning of 0–100 | S = 100·σ(a + bz): candidate-level, development-set frequency of R1 "cSS" calls among similar meta-logits | Never call it a patient probability | R | M |
| G3 | §19.6 | TAL synthetic | Synthetic only | Keep confined to the supplement, labelled synthetic | R | S |
| G4 | S7 §9 | Patient max aggregation | [CODE] `patient_level`: patient score = highest candidate score; a patient whose cSS was never generated is scored by the highest non-cSS candidate | Discuss: false positives drive patient scores; a patient with ungenerated cSS can score high for the wrong reason (right patient, wrong candidate) | R | B |

## H. Other

| ID | Problem | Action | Status |
|---|---|---|---|
| H1 | Pensieve / Shadow | Pensieve is the study/record store ([CODE] `app/pensieve_move.py`, `study_admin.py`). "Shadow" appears only as "shadow components" in the eligibility engine (v5.24); it played no part in any reported result | Describe briefly; Shadow: AD whether to mention |
| H2 | Ethics/IRB, consent, funding, COI | Not in any record | AV (placeholders only) |
| H3 | Per-protocol TE, voxel size distributions | Not tabulated in committed records | AV / needs analysis |
| H4 | Grading uses the Euclidean fallback in 116/117 | Grading results cannot be presented as sulcal grading | R |
| H5 | Software commit of the evaluated runs | [BENCH] `bench_run.py` at 342ddbe: **present in this clone (verified as a commit object)**. [FR] detector c2add886 and merge d631e66: **not present in this clone**, so they cannot be verified | R (342ddbe) / AV (c2add886, d631e66) |
