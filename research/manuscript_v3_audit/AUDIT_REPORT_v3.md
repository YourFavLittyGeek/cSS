# Percival manuscript: scientific audit and revision report (version 3.0)

Prepared 2026-12-12. Scope: Introduction and Methods. Results and Discussion are not written; Percival is still in development.

**What was checked, and how.**
- **Re-verified in source code this session:** detector constants, the Percival Score definition, the model recipe, the LUMOS training settings and the Shadow and Pensieve modules. File and line references are in §4.
- **Taken from earlier verified audits in the repository, not re-derived:** dataset counts and performance figures, from `research/stage1_independent_audit/STAGE1_INDEPENDENT_AUDIT_REPORT.md` and `audit/PERCIVAL_MASTER_SCIENTIFIC_AUDIT.md`.
- **Not done:** no detector or model was run, and no data, labels, code or configuration were changed.

---

## 1. Source of truth (Phase 1)

| Item | Value |
|---|---|
| Repository / working branch | YourFavLittyGeek/cSS, `claude/inspiring-rubin-bcw8ef` |
| Commit at audit | c284d14855fb7fcd0a82656a550c57b53fcd6997. Working tree: one modified manuscript DOCX (plain-language Methods), three LaTeX build files, and this new folder |
| Other branches | `claude/percival-final`, `claude/phase0-safety`, `claude/percival-scientific-audit-p4b8js`, `claude/percival-model-tal-research-f9foke` |
| Detector | `cSS_pipeline_v4.13/scripts/detect_css.py`, SHA-256 prefix 7077663dffb1 |
| Scoring engine | `unified_engine/uengine/percival/meta.py` (recipe `frozen-v1`, lines 858–862) |
| Expanded working draft (~56 pages) | `research/manuscript_revision/Percival_Methodology_Manuscript_Revised.docx` (14,851 words) with supporting files 01–14 |
| Other manuscript versions | `research/manuscript/` (first draft), `research/manuscript_neurology/` (Documents A/B and D1–D7), `research/manuscript_intro_methods/`, `research/manuscript_methodology/` (title, plain-language Methods) |
| Prior audits | Stage 1 independent audit, Stage 1.5 package, master scientific audit, D1 discrepancy register |
| Preserved | All earlier files are untouched. The revision is in `research/manuscript_v3_audit/` |

**Evidence hierarchy used:**
1. Code.
2. Committed result JSON files.
3. Specifications.
4. Cohort records.
5. Earlier audits.
6. Manuscript text.

Where sources conflict, the conflict is listed in §3 rather than resolved by preference.

---

## 2. Architecture implementation audit (Phases 2C–2H)

| Name | What it actually is in the code | Status | How the revision describes it |
|---|---|---|---|
| **ALBUS** | Deterministic rule-based detector (`detect_css.py`): fixed thresholds, a fixed score formula, no trained parameters. It adapts to each image only through a local intensity reference, percentile thresholds within the examination, and millimetre-to-voxel scale conversion. There is **no feedback or learning loop**. | Implemented, operational | "Deterministic rule-based detector"; the word "adaptive" is avoided. Candidate generation is kept separate from classification |
| **NOX** | Penalized logistic regression on 35 inputs (29 image measurements + 6 acquisition descriptors). Tree and forest families exist and can be selected by cross-validation, but frozen-v1 fixes logistic | Implemented, in the score | As implemented |
| **LUMOS** | Small CNN candidate classifier on surface-aligned patches. Two variants exist: `SmallCNN` (3 channels, 1,425 parameters) and `DepthCNN` "depth1" (7 channels, 1,713 parameters). Ensemble of 3 plus a mirror-flip test. **frozen-v1 has `image_kinds=[]`: LUMOS is not an input to the Percival Score** "until it passes the diagnostic and the paired re-admission" (meta.py:860–861) | Implemented and evaluated; **not in the current score** | Stated explicitly; Figure 1 redrawn with LUMOS dashed |
| **Percival (integration)** | Regularized stacking (`stack_reg`) on out-of-fold component log-odds, missingness indicators and disagreement terms. Calibration with a shared slope; Score = 100 × calibrated probability (meta.py:28, 1190). Low/intermediate/high bands. 20-member bootstrap uncertainty. Status "insufficient" when there is no learned evidence. A wider M0–M5 meta-model discovery with a 1-SE rule is implemented, but frozen-v1 fixes stack_reg | Implemented | As implemented; calibration stated as development-only |
| **Pensieve** | Archive move (`app/pensieve_move.py`): after final review, a study's processed files are copied to an external drive with SHA-256 verification and restored on demand. It is **not** a shared candidate/annotation information layer used by the models | Implemented (data management) | Mentioned only as an archive module |
| **Shadow** | An "EXPERIMENTAL, research only" engine run in a subprocess in shadow mode (`app/shadow_engine_gui.py`). It never changes clinical outputs | Implemented, experimental | Mentioned only as an experimental environment |
| **Segmentation** | Core outline (hysteresis voxels); extent outline (growth into z < −1.5 within 5 mm, `refine.py`, albus-extent/1.1); multifocality grading; research 3-D tracker `imaging/track3d.py` | Core and extent implemented; **not validated**; 3-D tracker research only | Four outputs explicitly separated; "no segmentation validated" |

**Data flow.**
- Image + T1 → preprocessing (labels, signed pial distance, registration QC) → ALBUS candidates with s4.
- For each candidate: NOX log-odds (and LUMOS log-odds, computed but not used by frozen-v1) → integration on out-of-fold inputs → calibration → Percival Score and band → reader.
- Lesions that ALBUS does not generate cannot be recovered at any later step.

---

## 3. Dataset and validation integrity (Phase 3)

| Item | Primary evidence | Finding |
|---|---|---|
| Examinations | REC 117-review recovery; FU/FJM | 117 reviewed; Study-020 excluded (processing: 0.17 mm SWI, about 164 M voxels); 116 analysed |
| Candidates | REC manifest; BENCH; L6 | 1,770 → 1,765 after Study-020; 1,761 labelled; 4 unread (cause unverified, U-3) |
| Patients | REC summary vs `final_l.py` line 6 | **Unresolved: 99 vs 106** (18 examinations have no resolved key). At least 10 examinations share an ID in the registry |
| Reference R1 | Review records | Candidate-level calls plus missed-cSS marks. Scores hidden but **outlines shown**, so R1 is not independent of the detector. Reader identity not recorded (U-7) |
| Reference R2 | FR, FRJ | Radiologist free read on 55 stratified examinations (strata A1 35, w = 1; A3-pos 10 of 25, w = 2.5; A3-neg 10 of 31, w = 3.1). Provenance of `radiologist_grades.csv` is "pending" |
| Missing labels | Code and records | Unread candidates are excluded, not counted as negatives. Compliant |
| Partitions | meta.py; master audit L1 | Patient-grouped 5-fold CV × 5 seeds. The "locked test group" (hash split plus later balancing) **was consulted at least twice** (the 56-page draft says three times), so it is validation data, not a lockbox |
| Leakage risks | FJ §7; master audit | (a) Mild stacking leakage (R7), not quantified. (b) Nested CV does not run the 5-seed averaging. (c) Penalty, family, outline type and meta choice were selected on the same OOF predictions that are reported. (d) R1 saw AI outlines. (e) Expert outlines are anchored to the extent outline (15 of 20 edited from it), so agreement with extent is partly circular |
| External validation | none | **None.** Must not be claimed |
| Duplicates | REC | No multi-examination patient among the 99 resolved; the 18 unresolved are unknown |

**Results-relevant facts for future writing.** These are development cross-validation figures only; do not present them as performance.
- **Candidate AUROC:**
  - ALBUS alone 0.707 (seed range 0.694–0.724);
  - NOX 0.910;
  - frozen-v1 stack 0.911.
  - In the L6 run, ALBUS+NOX was **below NOX in 5 of 5 seeds** (mean 0.898 vs 0.904). The integration has not yet shown added value over NOX alone, and the Discussion must say so.
- **LUMOS:**
  - depth1 alone AUROC 0.793;
  - NOX+LUMOS − NOX = +0.005, an interval crossing 0 (and that interval is a mean of per-seed bounds, not a pooled CI).
- **Acquisition descriptors:**
  - AUC 0.910 with them and 0.917 without (56-page draft, line 1236);
  - acquisition-only AUROC 0.45.
  - They do not appear to help discrimination, so their role is adjustment, not prediction.
- **Lesion detection (R2):**
  - 0.47 [0.29, 0.69] weighted, for a superseded detector pin;
  - current defaults 71/139 unweighted, and 64/96 without Study-027.
  - Never-generated lesions are the largest loss category (59–76 %), dominated by Study-027.

---

## 4. Equation-to-code verification

Paths: D = `cSS_pipeline_v4.13/scripts/detect_css.py` (7077663dffb1); M = `unified_engine/uengine/percival/meta.py`; C = `unified_engine/uengine/ml_component.py`; N = `unified_engine/uengine/percival/cnn.py`.

| Eq (main / S1) | Quantity | Code | Units / dimensional check | Edge cases | Verdict |
|---|---|---|---|---|---|
| 1 / S1 | GRE decay $e^{-TE/T_2^*}$ | Physics, not code | TE and T2* in ms; exponent dimensionless | Approximation: ignores T1, flip angle and phase weighting | Correct as an approximation; labelled "approximately" |
| 2 / S6 | μ, s = 1.4826·MAD + 1e-6 | D:327 (P99.5 clip), D:330 | Intensity units; z dimensionless | 1e-6 prevents division by zero when MAD = 0 | Verified |
| 2 / S7 | Normalized-convolution reference, support > 0.05, else μ | D:335, D:350 | — | Low support falls back to μ | Verified |
| 2 / S8 | Two-pass z, reference restricted to z1 > −2 | D:345–350 (second pass) | dimensionless | Extensive cSS is excluded from its own reference | Verified (earlier session) |
| — / S9–S10 | Sato line filter, σ = 0.6/1.2/1.8 mm, σpx = max(0.5, σ/√(vx·vy)) | D:123 | σ in mm, converted to voxels | Large voxels: floor at 0.5 px | Verified. Derivation σ* = √2·w is analytic (Gaussian profile assumption) |
| — / S11 | Band −3.5…+4 mm minus WM/deep, minus 3 mm rim; WM within 4 mm admitted | D:45 (doc), D:723 | mm | — | Verified |
| — / S12 | Hysteresis strong z < −2.5 & R > P85; weak z < −2.0 & R > P80; 26-connectivity per hemisphere | D:80–81, D:112 | dimensionless; percentiles within the band | Percentiles depend on band composition | Verified |
| — | Gates: 25 mm³, 2 slices / 2.4 mm, elongation 2 | D:114, D:191 | mm³, mm | — | Verified |
| 3 / S13–S14 | s4 formula; surf = exp(−((d̃p + 0.5)/1.5)²) | D:1068, D:1071–1078 | dimensionless (depth is a z) | Neutral NaN defaults (sheet = α = 0.5, tram = 0); √max(depth, 0) | Verified. The constants are design choices without published derivation: flag as heuristic |
| 4 / S15–S18 | NOX penalized logistic; class weights 0.5/π; λ grid | C:92 (weights); M:91 `logspace(-2,3,9)`; **C:22 `logspace(-2,3,11)`** | — | Strict concavity needs both classes and full rank | Formula verified. **Grid discrepancy (9 vs 11 values): which grid NOX uses in frozen-v1 is not confirmed (U-9)** |
| — / S19–S21 | LUMOS CNN; epochs 40, lr 3e-3, l2 1e-4, batch 64, patience 6, val 0.2; ensemble k | N:90, N:140, N:194, N:248 | — | Training AUROC 1.0 means over-fitting risk | Verified. Parameter count depends on the variant (1,425 vs 1,713) |
| 5 / S22–S24 | OOF stacking, disagreement terms, missingness | M:6–24, M:451 | log-odds | Disagreement terms depend on g(s4), so monotonicity is not guaranteed | Verified. Leakage caveats in §3 |
| — / S23 | g(s4) = α + β·log(s4 + 0.05), β ≥ 1e-3 | C:135 `SLOPE_MIN` | log-odds | 0.05 avoids log 0 | Verified |
| 6 / S25 | Calibration; Score = 100 × σ(·), clipped 0–100 | M:28, M:1190 | 0–100 | No score when evidence is insufficient | Verified. Calibration shown only in development OOF |
| — / S26 | Thresholds: sensitivity ≥ 0.95 → min(point, P10); specificity ≥ 0.90 → max(point, P90); 200 bootstraps | M (thresholds) | score units | — | Verified earlier. No independent support |

No mathematical errors were found in the equations retained. The corrections are about **status and scope**, not formulas (§8).

---

## 5. Clinical rationale and Introduction (Phase 2A)

- The logic chain is now explicit: clinical importance → MRI visibility → reading difficulty → limits of visual scales → rationale for inspectable computation → objective.
- **Novelty.** The "first" claim was already removed. The sentence about a non-systematic search is kept as a hedged statement. A systematic search before submission is recommended (U-12).
- **Overstatement removed.** The Introduction no longer promises "progression monitoring" or "extent measurement" as contributions, because segmentation is not validated.
- **Specific numbers from the literature need full-text confirmation:** 60.5 % (ref 3), 1,239 / HR 2.14 (ref 5), 26/6,049 (ref 6) (§6).

---

## 6. Reference verification

- **What was checked.** All 21 retained references were taken from the project's verified register (`research/manuscript_intro_methods/Reference_Register.md`), where authors, journal, year, volume, pages and DOI or PMID were checked earlier. Ref 16 (SynthStrip; previously ref 22) was checked by PMID 35842095.
- **What was not re-checked.** No reference was re-checked online in this session.
- **Renumbering.** Earlier refs 12–14 (cSS evolution, cSS progression, MARS) are no longer cited and were removed. The list is renumbered in order of first citation.

| New # | Reference | Supports | Status / action |
|---|---|---|---|
| 1 | Kumar 2006, Neurology | Definition of superficial siderosis | Register-verified; appropriate |
| 2 | Charidimou 2015, Brain | cSS definition, appearance, multifocality scale, mimics | Register-verified; primary review |
| 3 | Linn 2010, Neurology | 60.5 % in histopathological CAA | **Confirm the 60.5 % figure in the full text** |
| 4 | Charidimou 2022, Lancet Neurol | Boston criteria v2.0 | Register-verified |
| 5 | Charidimou 2019, Neurology | 1,239 patients; HR 2.14 | **Confirm the numbers and "particularly when disseminated" in the full text** |
| 6 | Shoamanesh 2021, Int J Stroke | 26/6,049 | **Confirm in the full text** |
| 7–8 | Wardlaw 2013; Duering 2023 | Consensus standards | Register-verified |
| 9 | Haacke 2004, MRM | SWI principle | Register-verified; primary |
| 10 | Nandigam 2009, AJNR | Acquisition dependence (microbleeds) | Register-verified. Used only for acquisition dependence |
| 11 | Greenberg 2009, Lancet Neurol | Blooming and mimics | Register-verified |
| 12 | van Harten 2023, NeuroImage Clin | Semi-automated cSS quantification | Register-verified; the closest prior work, to be discussed |
| 13–14 | Dou 2016; Koschmieder 2022 | Microbleed detection | Register-verified |
| 15 | Sima 2024, JAMA Netw Open | ARIA software | Register-verified |
| 16–19 | Billot 2023; Fischl 2012; Destrieux 2010; Hoopes 2022 | Tools | Register-verified |
| 20 | Sato 1998, Med Image Anal | Line filter | Register-verified |
| 21 | Wolpert 1992, Neural Netw | Stacking | Register-verified |

**Recommended additions, to be verified before citing:**
- Platt scaling, for calibration.
- Robust statistics, for the MAD.
- A TRIPOD+AI or CLAIM reporting guideline.
- A FROC methodology reference.
- Any published automated cSS detection work found by the systematic search.

None was added, because none has been verified in this session.

---

## 7. Unresolved scientific questions

| ID | Question | Needed from |
|---|---|---|
| U-1 | Number of distinct patients (99 vs 106) | Identity registry export |
| U-2 | Provenance of `radiologist_grades.csv` (R2) | Author |
| U-3 | Cause of the 4 unread candidates | Run log |
| U-4 | Selection rule for 52 of 88 R1 marks used in BENCH/L6 | Code/author |
| U-5 | Weighted R2 sensitivity under the current defaults | Re-run of the existing analysis tool |
| U-7 | Identity and qualification of R1 and of the "owner" tagger | Author |
| U-8 | Pooled CI for ΔAUROC (LUMOS re-admission) | Re-analysis |
| U-9 | λ grid used by NOX in frozen-v1 (9 vs 11 values) | Code trace |
| U-10 | Which LUMOS variant (1,425 vs 1,713 parameters) the reported 0.793 refers to | FINAL_JOB_REPORT / run config |
| U-11 | Number of consultations of the historical test group (2 vs 3) | Run log |
| U-12 | Systematic literature search for prior automated cSS detection | Authors |
| U-13 | Whether multifocality grading uses all candidates or only reader-accepted ones | Code trace |
| U-14 | Centre, dates, ethics, scanners, sequence parameters, demographics | Author (must not be invented) |
| U-15 | Does integration add value over NOX alone (stack 0.911 vs NOX 0.910; ALBUS+NOX < NOX in 5/5 seeds)? | Pre-specified analysis |
| U-16 | Origin of the s4 constants (0.25, 0.5, 1.5, penalties) | Author: design rationale, or an empirical sensitivity analysis |

---

## 8. Change log

| Location | Original problem | Correction | Evidence | Confidence |
|---|---|---|---|---|
| Methods: LUMOS; Figure 1 | Earlier drafts (at the user's earlier request) presented LUMOS as a functioning input to the score | LUMOS described as implemented and evaluated but not admitted in frozen-v1; Figure 1 redrawn (dashed) | meta.py:860–861 | High |
| Methods: score | The score was called "a calibrated probability" | Percival Score = 100 × calibrated probability, candidate-level; calibration assessed only in development; not examination-level | meta.py:28, 1190; §3 | High |
| Methods: ALBUS | The word "adaptive" was implied by its definition | "Deterministic; adapts only through normalization; fixed thresholds and weights" | detect_css.py constants | High |
| Methods: integration | No mention of fixed recipe or model selection | frozen-v1 fixes stack_reg and logistic NOX; alternatives exist but are not used | meta.py:858–862 | High |
| Methods: integration | Insufficient-evidence and quality statuses missing | Added | meta.py:1185–1190 | High |
| Methods: segmentation | Not separated | Four spatial outputs distinguished; no validation; anchored outlines; 3-D tracker research only | Master audit M13, track3d | High |
| Methods: population | Absent | Counts from records; the 99/106 conflict stated; placeholders for demographics | REC, BENCH, L6 | High (counts) |
| Methods: references | R1/R2 not described | R1 non-independent (outlines shown); R2 weighted free read; unread ≠ negative | FR, FRJ, G3 | High |
| Methods: validation | Earlier drafts implied a locked test set | Test group treated as validation; no external validation; planned work listed | Master audit L1 | High |
| Methods: Pensieve/Shadow | Brief proposed them as information/exploration components | Described only as archive and experimental environment | pensieve_move.py, shadow_engine_gui.py | High |
| Methods: structure | Formal math in the main text exceeded the word budget | Main text keeps 6 equations; full math with worked examples in Supplement S1 | Neurology limits | — |
| Introduction | 832 words; refs 12–14 not essential | 541 words; logical chain; objective stated; refs renumbered (21) | — | — |
| Supplement S1 | Described LUMOS as entering the score | Status note added | meta.py:860 | High |
| 56-page draft, line 1622 | "Dice 0.91" between reader outlines and extent presented as agreement | Must be reported as anchored (readers edited the extent), not as validation | Master audit (15/20 anchored) | High |
| 56-page draft, line 15 | LUMOS "1,425 parameters" vs depth1 at 1,713 | Report the variant explicitly (U-10) | cnn.py | Medium |

---

## 9. Results readiness checklist

Before Results can be written, the following are needed:
1. Resolve the patient count (U-1) and write a STARD/TRIPOD-style flow diagram: examinations → exclusions → candidates → labelled / unread.
2. Freeze the model version and detector pin used for reporting.
3. Candidate-level discrimination (AUROC with patient-bootstrap CI) for ALBUS, NOX, the frozen-v1 score and, separately, LUMOS. Each figure labelled as development CV.
4. Calibration slope, intercept, Brier score and a reliability plot (OOF).
5. A pre-specified paired comparison of integration vs NOX alone (U-15) and LUMOS re-admission with a pooled CI (U-8).
6. Lesion-level detection vs R2 for the **current** detector, weighted (U-5): sensitivity per lesion, hemisphere and patient; false positives per examination; FROC.
7. Loss attribution by stage (never generated / rule / gate / outline), with and without Study-027, as a pre-declared sensitivity analysis.
8. Acquisition-dependence analysis (protocol hold-out 0.828/0.891; acquisition-only 0.45).
9. Reader agreement R1 vs R2 (κ), if overlapping reads exist.
10. Segmentation: report only as anchored agreement unless the independent outline study is complete.
11. Independent test: a sealed consecutive cohort opened once. Until then, state that no independent test exists.
12. Keep the historical results (0.47 for the superseded pin) separate from current-configuration results.

---

## 10. Word-count assessment (Neurology Research Article)

| Part | Words | Limit |
|---|---|---|
| Introduction | 541 | — |
| Methods | 2,309 | — |
| Subtotal | 2,850 | 4,500 (main text) |
| Remaining for Results + Discussion | about 1,650 | — |
| Figures/tables used | 2 | 7 |
| References | 21 | 50 |
| Abstract | Not yet rewritten (needs Results) | 350 |

The main-text limits were not re-verified online in this session; check the current Neurology author instructions before submission.

---

## 11. Technical supplement outline

- **S1** Mathematical methods with worked examples (delivered: `Percival_Supplement_S1_Mathematical_Methods_v3.0.docx`, equations S1–S26).
- **S2** Preprocessing and registration QC details.
- **S3** ALBUS rule table (E1–E22: which rules remove and which flag), gates and merge rules (Table S3).
- **S4** NOX feature dictionary: 29 image measurements and 6 acquisition descriptors, each with definition, rationale, missingness and correlation (Table S4; source `docs/percival_app/NOX_FEATURES.md`, `research/manuscript_revision/04_NOX_COMPLETE_FEATURE_DICTIONARY.md`).
- **S5** LUMOS input channels, both variants, training curves and the re-admission protocol.
- **S6** Integration: OOF scheme, calibration, thresholds and uncertainty ensemble.
- **S7** Reference-standard design: R1 workflow, R2 sampling strata and weights.
- **S8** Validation and leakage controls, including the known limitations in §3.
- **S9** Software versions, run manifest and reproducibility instructions.
- **S10** TRIPOD+AI / CLAIM checklist.

---

## 12. Final quality-control answers

| Question | Answer |
|---|---|
| 1. Is every statement defensible? | Yes for the methods as described. Numbers from the literature need a full-text check (§6) |
| 2. Is every equation correct? | Yes; no errors found. Heuristic constants are flagged (U-16) |
| 3. Do all described methods exist? | Yes. Non-current or planned procedures are labelled |
| 4. Is the architecture accurate? | Yes after the LUMOS correction |
| 5. Leakage / overclaiming? | Disclosed: non-independent R1, consulted test group, unquantified stacking leakage, no external validation |
| 6. Is it reproducible? | Partially. Acquisition parameters, cohort definition and code availability are missing (U-14) |
| 7. Are limitations honest? | Yes in Methods. The Discussion must carry U-15 and the Study-027 influence |
| 8. Is the writing suitable for Neurology? | Yes for structure and length. Final style edit after Results |
| 9. Are the references genuine? | Yes from the verified register. Three numeric claims need a full-text check |
| 10. Current vs future clearly separated? | Yes: planned validation is listed separately |
