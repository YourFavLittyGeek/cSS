# Scientific claims register (includes Task G: architecture)

Status codes:

- **S**: supported.
- **SQ**: supported with the stated qualification.
- **N**: not supported.
- **ND**: requires new data or a new run.

Source abbreviations:

| Abbreviation | File |
|---|---|
| FU | `audit/free_read_results/followup_sensitivity.json` |
| FM | `cSS_pipeline_v4.13/audit/final_results/final_m_summary.json` |
| ROC | `…/final_roc_points.json` |
| L6 | `…/final_l6_pair.json` |
| BA | `cSS_pipeline_v4.13/docs/training/BENCH_STEP_A_RESULTS.md` |
| MF | `reference_audit/117_review_recovery/manifest_117.csv` |
| D | `research/manuscript_stage1_5/analysis/stage15_derived.json` |

## Claims

| # | Proposed claim | Status | Qualification or reason | Source |
|---|---|---|---|---|
| 1 | Under the current default (BASE), 71 of 139 R2 free-read lesions were shown (0.51); 64 of 96 without Study-027 (0.67) | SQ | Unweighted; no valid CI; one reader; development data | FM |
| 2 | BASE weighted lesion sensitivity is X [CI] | ND | Strata and per-exam fates are not committed (Task A) | — |
| 3 | P1 weighted lesion sensitivity was 0.47 [0.30, 0.68] (0.61 [0.51, 0.71] without Study-027) | SQ | Historical configuration, no longer the default; detector c2add886 is not rebuildable from this clone | FU |
| 4 | BASE shows more R2 lesions than P1 (+19 of 139; +14 of 96 without Study-027) | SQ | Paired on identical lesions; descriptive, with no test | FU, FM |
| 5 | Failure of candidate generation is the largest cause of missed lesions | S | Without Study-027 still 20 of 32 (BASE) and 27 of 46 (P1) | D |
| 6 | Study-027 dominates the misses | S | 32 of 52 never-generated (BASE); 37 of 64 (P1) | D |
| 7 | Study-027's misses are reader errors | N | Only a fast owner tag screen (27 real, 10 misplaced, 1 not cSS); no independent adjudication | tags |
| 8 | NOX ranks candidates with AUROC 0.89 [0.85, 0.92] (seed 0; 5-seed mean 0.90-0.91) | SQ | Internal patient-grouped CV; same cohort used for development; one reader; registry grouping unverified | ROC, BA |
| 9 | NOX outperforms ALBUS's own ranking (0.89 vs 0.70) | SQ | Non-overlapping seed-0 CIs. No paired difference CI committed, but the gap is large. | ROC |
| 10 | The integrated stack improves on NOX | **N** | +0.001 (frozen-v1); no CI; identical top-30. ALBUS+NOX < NOX in 5 of 5 seeds. | BA, L6, D |
| 11 | LUMOS adds information to NOX | N (as a claim) / SQ (as "a small, inconsistent gain") | Δ +0.005 mean; CI excludes 0 in 1 of 5 seeds; leakage-affected; failed its pre-registered rule; inactive in frozen-v1 | L6 |
| 12 | Percival is a "hybrid AI system" | SQ at best | Evaluated pipeline = rule-based detector (ALBUS) + one penalised logistic model (NOX) [+ logistic combiner]. "Hybrid rule-based and statistical-learning pipeline" is accurate. LUMOS (the only neural component) is off. | code |
| 13 | Cross-validation was patient-independent | SQ | "Grouped by the application's pseudonymous patient id" only. Not verified against the vault; conflicts with the recovery keys (≥ 10 exams). | C |
| 14 | Results were obtained on a held-out test set | **N** | The 14 test-labelled exams are inside the CV | MF, C.3 |
| 15 | Performance generalises across protocols | SQ (weak) | NOX protocol hold-out 0.83 (1.5T 3 mm), 0.89 (3T); one site | BA |
| 16 | The Percival score is a calibrated probability of cSS | SQ / ND | Candidate-level Platt-calibrated score within the app's nested procedure. **Not a patient-level probability.** Calibration of the reported (benchmark) scores is not evaluated in committed outputs. | `nested.py` |
| 17 | Patient-level detection (any lesion shown) in 32 of 33 R2-positive patients (BASE) | SQ | Any-lesion, unweighted, no CI; not the P1 grade-based patient metric | FM |
| 18 | Hemisphere / patient grades agree with radiologist grades | ND / U | `radiologist_grades.csv` provenance unknown; the L/R scores are algorithm-derived | E1 |
| 19 | Acquisition features are not a shortcut | SQ | Acquisition-only patient-level AUROC 0.45; removing them gives NOX 0.917 | FINAL_JOB, BA |
| 20 | Clinical utility or diagnostic accuracy | **N** | No independent reader study, no external cohort, no clinical endpoint | — |

## Task G: Components

| Component | Active in evaluated config? | Exact role | Contribution to reported results | Independently evaluated? | Paper placement |
|---|---|---|---|---|---|
| ALBUS | Yes (BASE and all benchmark rows) | Rule-based candidate generator plus `score_v4` ordering | Determines which lesions can be found at all (the sensitivity ceiling); its ranking AUROC is 0.70 | No (internal only) | Main |
| NOX | Yes (benchmark; app recipe frozen-v1) | Penalised logistic on quantitative candidate measurements; ranking | Carries essentially all ranking performance | No (internal CV) | Main, as **the** ranking model |
| LUMOS | **No** in frozen-v1 (`image_kinds = []`); experimental in L6 only | Image-appearance CNN | None in the evaluated system | No | Supplement (negative or experimental result) |
| Percival (integration) | frozen-v1 = ALBUS-recal + NOX + `stack_reg` | Combiner and candidate score | No measurable gain over NOX | No | Main: describe as the pipeline, not as a superior model |
| Pensieve | Infrastructure | Study, candidate, review and provenance history | No performance contribution. It enables audit trails (for example, benchmark "0 copied from Pensieve"). | n/a | Supplement (software / provenance) |
| Shadow | Not in the evaluated path | Exploratory feature environment | None | n/a | Omit, or a one-line supplement mention |

**Recommended architecture description for the paper:**

> "A two-stage pipeline: a rule-based candidate generator (ALBUS) applied to SWI with anatomical labels, followed by a penalised logistic regression model (NOX) that ranks candidates from quantitative measurements; candidates are presented to a reader in ranked order. An image-based neural model (LUMOS) was evaluated experimentally and not included."

Avoid "hybrid AI system", "integrated intelligence" and "multi-model ensemble" as performance-bearing terms.
