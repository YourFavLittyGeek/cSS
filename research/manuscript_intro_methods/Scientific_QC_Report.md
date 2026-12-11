# Scientific QC report: Introduction and Methods draft (2026-12-11)

**Scope.** This report covers `Percival_Introduction_Methods_Draft.md` and `Methods_Supplement.md`. Each section below lists a reviewer's findings followed by what was done about them.

## Pass 1: Neuroradiology
- cSS is defined as convexity-restricted, sparing the brainstem, cerebellum and cord (refs 1–2). It is distinguished from the classic infratentorial form, and acute convexity SAH is mentioned as a manifestation.
- Mimics are named: veins (tram-track versus vessel), microbleeds, calcification, artifact near skull base/sinuses, and near-ICH siderosis. Phase is described only as a reading aid. No QSM is used.
- Multifocality scale: the definition is attributed to ref. 2; full-text confirmation was requested (AQ-22).
- Exclusions by design (E1 infratentorial, skull-base zones) are stated as a scope limitation for inferior temporal/occipital cSS. No claim of whole-brain sensitivity is made.
- Reader qualifications are unknown, and no adjudication was done. Both are stated, and the reference standard is called a "reference", not a "gold standard".
- **Open:** scanner/sequence heterogeneity (1.5 T and 3 T, SWI versus GRE) is mentioned but cannot be quantified until AQ-8 is answered.

## Pass 2: Machine learning
- **Generation versus ranking.** The two are separated explicitly, and candidate-level scores are not presented as examination-level diagnosis.
- **Leakage.** Five known pathways are disclosed. Single-level stacking is attributed explicitly to the experimental final_l L6 comparisons only, not to frozen-v1 (corrected in the final review). NOX tuning is nested within the outer training rows (verified in bench_run make_frozen_v1).
- **LUMOS.** It is described as implemented but inactive in frozen-v1 (image_kinds = []). No CNN result is implied.
- **Preprocessing.** Imputation and scaling are fitted within each fold. The patient grouping uses the registry, with its ≥10-conflict caveat against the identity audit disclosed.
- **Performance values.** None are given in the Methods. Thresholds are described as procedures, not values.
- **Open:** the primary configuration (AQ-16) and the per-seed reporting choice (AQ-18).

## Pass 3: Biostatistics
- Estimands are tabulated with their unit (candidate / lesion / examination / patient) and denominator.
- **Sampling.** The R2 two-phase design and weights are reported. The ratio estimator (Eq. 11) is given with a stated critique: the A1 census is resampled, no finite-population correction is applied (sampling fractions 0.40 and 0.32 equal 1 − FPC values of 0.60 and 0.68), and there are few clusters. The decision is deferred to the authors (AQ-17), not resolved silently.
- **Missing labels.** Unread candidates are never negatives; "Unsure" is excluded (AQ-13).
- **Intervals.** Patient-clustered bootstraps are used; seeds are recorded. No confidence interval is reported in the Methods.
- **Reporting.** Follows TRIPOD+AI, CLAIM 2024 and Metrics Reloaded; STARD applies only if a diagnostic-accuracy study is later designed.

## Claim-word scan (draft)
| Word | Count | Context | Verdict |
|---|---|---|---|
| validated | 2 | "none is presented here as a validated … biomarker"; "apparent, not a validated, estimate" | negated; acceptable |
| accurate / accuracy | 2 / 4 | "Accurate recognition … bear on CAA diagnosis" (Introduction, general); "not designed to establish diagnostic accuracy"; reference titles | acceptable |
| diagnostic | 6 | negated statements, CAA diagnostic status, reference titles | acceptable |
| robust | 6 | technical sense only (robust z-score, SynthSeg flag, robust rigid fit) | acceptable |
| first | 3 | procedural ("first pass", "first failing criterion", "dealt first") | acceptable; no priority claim |
| superior / novel / outperform / state-of-the-art / reliable | 0 | — | — |

## Other checks
- **Citations.** 31 references, numbered in order of first citation (checked by script). Each PMID/DOI was verified against PubMed or Crossref (Reference_Register.md). No invented citations.
- **Content.** No results, demographics, scanner parameters or provisional performance values appear in the Methods. The supplement's LUMOS section was filtered for AUC lines.
- **Privacy.** No PHI, MRNs, accession numbers, credentials or local user paths appear; study codes only.
- **Regulatory claims.** None are made. The draft states that Percival is research software and not clinically validated.

## Verdict
See the final independent review below.

## Final independent review (2026-12-11, second pass)

### Critical scientific errors found and corrected
1. **AUROC interval procedure overstated.** The draft said "1,000 or more replicates; single-class replicates discarded and counted". The code uses 200 (`meta.metrics`) and 300 (`validation.N_BOOT`) replicates and drops single-class replicates without counting them. Corrected to describe the implementation, with the final replicate number made an author decision (AQ-25).
2. **Free-response bootstrap presented as the method.** It is now labelled "Interval procedure: unresolved", and its intervals are declared provisional until the decision in AQ-17.
3. **Unsupported novelty claim in the Introduction.** The sentence "we found no openly described, fully automated method…" and two absolute "there is no…" gap statements were removed. They were replaced by neutral statements of need and an explicit statement that the search was not systematic.

### Other corrections
- **Nandigam (ref. 10).** Removed "at higher field". Field strength is not in the supporting statement recorded in the register.
- **Leakage pathway 1.** Restricted explicitly to the final_l L6 and related LUMOS comparisons. Pathway 2 (calibration and thresholds) is marked as applying to frozen-v1.
- **Commit reconciliation.** A paragraph was added to *Candidate generation*. The described implementation is 7077663dffb1 (code from 71c4b16, unchanged at 43f4578) with the app-default switches. d631e66 is the production merge carrying pin c2add886, used for an earlier free-read analysis, and is not in this repository. Recommendation: make the current detector primary and recompute detection on it.
- **Component status table.** Added at the start of the Methods: implemented and in use / implemented and disabled / experimental / implemented but not run / planned.
- **Eq. 7 penalties.** The FLAIR ×0.5 penalty is applied only with CSS_USE_MIMIC=1, which is off in the described configuration. The line reference was corrected to 1067–1078.
- **Supplement.**
  - Leftover equation numbers from the source document (4.14, 10.1, 4.2) were removed or remapped to main-text Eq. 1.
  - LUMOS equations were renumbered S5.1–S5.9.
  - "production" was replaced by "described configuration".

### Equation verification (against code at 43f4578)
| Eq. | Checked against | Result |
|---|---|---|
| 1 | detect_css.py L326–330 (P99.5 over brain; median, 1.4826·MAD + 1e-6 over cortex with I > 0) | matches |
| 2–3 | local_ref (Gaussian 10 mm, w > 0.05 else μ); two passes, second R = cortex ∩ {z > −2} (Z_LOW = −2.0); ICH 4 mm margin | matches |
| 4 | L395–397: zone ∪ (brain ∩ ¬rim ∩ (WM ∪ deep) ∩ EDT(¬zone) ≤ 4 mm); W is defined as WM ∪ deep | matches |
| 5–6 | L424 percentiles over the shell (85/80); thresholds −2.5/−2.0 | matches |
| 7 | L1067–1078; NaN defaults sheet 0.5, α 0.5, tram 0; penalties 0.5/0.7/0.5/0.3 | matches after the FLAIR correction |
| 8–9 | ml_component.irls: Σw[yη − log(1 + e^η)] − (λ/2)‖β‖², intercept unpenalized, step halving; balanced 0.5/π | matches (offset term omitted; unused for NOX) |
| 10 | meta.meta_inputs stack_reg: [L(math, char, image), miss[:,1:], nanstd, max − min]; INDEP = math, char, image | matches; the population SD makes max − min = 2·SD for two components, as stated |
| 11 | ratio estimator, p1_free_read_analysis.py | verified in Stage 1.5 and not re-run here (the script is outside this repository copy) |

### Introduction references
- Each Introduction statement was rechecked against the supporting statement recorded in Reference_Register.md.
- Only the Nandigam wording needed a change.
- The scale definition (ref. 2) and the blooming/mimic statements (ref. 11) still need full-text confirmation (AQ-22).
- No "first", "novel" or priority claim remains.

### Consistency between main text and supplement
- Rule actions match: E1 removes at ≥ 50 % core; E16 removes; all other rules flag.
- Thresholds (200 bootstraps, sensitivity 0.95 / specificity 0.90), λ grid and LUMOS status match.
- No contradictions remain.

### Invented information
- None found.
- Demographics, scanner parameters, institution, IRB, reader qualifications and route counts are all left as author questions.
- The route counts 94/23 are cited only as figures from earlier records, pending confirmation.

### Verdict
- **Introduction:** ready for author review.
- **Methods:** ready for author review as a provisional draft. Before submission, 25 author questions remain, 14 of which block submission.
- **Commit:** safe as an explicitly provisional manuscript draft. It contains no PHI, no results and no invented values.
