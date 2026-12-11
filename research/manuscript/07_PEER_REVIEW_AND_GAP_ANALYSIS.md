# 07 — Hostile-but-Fair Peer Review and Gap Analysis

Reviewer stance: a combined neuroradiology and machine-learning referee for a journal such as *Radiology: AI* or *NeuroImage: Clinical*, reading `04_MANUSCRIPT_DRAFT.md`.

## Summary judgement

The manuscript is unusually honest and well instrumented. In its current form it is a **methods/development paper without a validation**. Its main quantitative result, candidate AUC 0.91, is conditional on the candidate generator and on one reader. The clinically relevant whole-scan sensitivity is low (lesion level 0.47). Publishable as a methodology/technical-development report **after** the critical items below are fixed. Not publishable as a detection or diagnostic-accuracy paper.

## Answers to the 16 questions

| # | Question | Answer |
|---|---|---|
| 1 | Novel contribution? | Moderately. Rule-based candidate detection on SWI is not new in kind. What is new is the per-voxel loss accounting, the free-read design with inverse-probability weighting, and the paired re-admission governance. These must be framed as the contribution. |
| 2 | Mathematics reproducible? | Yes for ALBUS (equations and constants in 02). Exact reproduction needs the rule catalogue (S3, not yet exported) and pinned software versions. |
| 3 | Variables defined? | Mostly. Several of the ~200 recorded measurements are defined only in code. The 35 model features are defined in 02 §3. |
| 4 | Acquisition assumptions justified? | No. Fixed z thresholds across 1.5 T and 3 T, and across SWI and GRE, are not justified. The protocol-stratified results (ALBUS 0.57 at 1.5 T/3 mm) show the dependence. |
| 5 | Independent morphology? | No. NOX measures the ALBUS mask. |
| 6 | Defensible score interpretation? | Only as a development candidate score. Not a probability of disease. |
| 7 | Appropriate reference? | Partly. R1 is candidate-assisted and threshold-entangled. R2 is a single free reader, there is no adjudication, and R2 is the same person as the RAD grader. |
| 8 | Reliable patient splits? | Not fully demonstrated. The 99-patient vs 106-patient discrepancy must be resolved. |
| 9 | Leakage? | Yes, threshold leakage: E12–E25 were set on R1 calls of patients now in the cohort. Test-set reuse is disclosed. No calibration or feature-scaling leakage was found. |
| 10 | Synthetic over-interpretation? | Avoided in the draft. TAL is kept in the supplement. |
| 11 | Claims supported? | Yes, with the qualifiers in 10. |
| 12 | Proposed vs implemented confused? | Handled explicitly. The legacy dead modules named after the components should be stated in the paper, or removed from the code. |
| 13 | Reproducible by another group? | Code yes; data no (single-site, not shareable). Phantom-based reproduction of ALBUS is possible and should be offered. |
| 14 | Neuroradiology critique | Euclidean grading in 116/117 exams; reference not adjudicated; the deep-WM marks in one exam question either the label or the definition; no acquisition table; κ 0.41 between readers makes "missed lesion" ambiguous. |
| 15 | ML critique | n of about 46 positive patients; non-nested headline numbers; candidate AUC inflated by easy negatives; stacked components collinear; LUMOS negative result underpowered (CI upper bound +0.023 does not exclude a useful gain). |
| 16 | Essential experiments before submission | See "Required experiments". |

## Issues

### Critical (prevent publication in current form)

| ID | Issue | Recommendation |
|---|---|---|
| C1 | Patient identity count inconsistent (99 vs 106) and 18 exams unresolved at one audit | Reconcile on the owner's machine. Report patient counts with the method used to resolve them. Rerun the patient-clustered CIs if the mapping changes. |
| C2 | Reader identity: R2 and the RAD grade sheet are the same person, and R1 set rule thresholds | State the reader roles exactly. Do not call R2–RAD agreement inter-reader. Remove E12–E25 from any sensitivity claim, or report the result with the entanglement stated. |
| C3 | No adjudicated reference for the free-read lesions (92 R2 lesions never seen by R1) | Adjudicate the discordant lesions (a third reader or a consensus) **before** reporting lesion-level sensitivity as more than "against one free reader". |
| C4 | Headline AUCs are not nested estimates | Report nested-CV estimates (`nested.py`) as primary. Report the frozen-fold estimates as secondary. |

### Major

| ID | Issue | Recommendation |
|---|---|---|
| M1 | Candidate AUC is presented next to detection sensitivity | Lead with lesion-, hemisphere- and patient-level free-read results. Put candidate AUC second, with the conditionality stated. |
| M2 | No calibration results | Report calibration intercept and slope with CIs on nested OOF predictions. Otherwise drop the 0–100 presentation from the paper. |
| M3 | Missing acquisition table | Add vendor, B0, TE and voxel size counts. Stratify all metrics by protocol. |
| M4 | One exam dominates the lesion counts | Report every lesion-level figure with and without it. Use patient-clustered intervals throughout. |
| M5 | Double counting between ALBUS and NOX in the stack | Add the ablation "NOX alone vs stack". It already shows ≈ 0 gain, which supports simplifying the stack. |
| M6 | Grading validity | Compare the algorithmic grade computed from R2's free-read lesions with R2's direct grade (κ). This separates the counting rule from detection. |
| M7 | Specificity not estimable | Add per-hemisphere completeness attestation, and patient-level false positives in R2-negative exams. |

### Moderate

- Feature redundancy. Report grouped (domain) ablations instead of coefficients.
- The augmentation is described as field-strength simulation. Rename it "resolution augmentation".
- The 5 mm extent limit and σ_ref = 10 mm have no documented basis. Give a sensitivity analysis or state them as fixed design choices.
- Report the order-statistic loss bound with its assumptions, as an illustration, not an estimate.
- Disclose the LUMOS power: with 46 positive patients, the detectable effect is about ±0.02 AUC.

### Minor

- Use terminology consistently ("cortical" vs "cerebral" superficial siderosis). Choose "cortical superficial siderosis", as in [2,3].
- Remove internal app/GUI vocabulary (bands, cycles, owner decisions) from the methods.
- Dates and version identifiers belong in the supplement.

## Required experiments (ordered)

1. Reconcile the patient mapping (C1).
2. Adjudicate the free-read lesions on the 55 exams (C3).
3. Run nested CV with calibration slope and intercept on the frozen-v1 recipe (C4, M2).
4. Compare algorithmic grade vs direct grade on the free reads (M6).
5. Add per-protocol and with/without-outlier reporting tables (M3, M4).
6. For a validation paper (later): a sealed consecutive cohort of about 30+30 patients, two free readers and one opening.

## TAL — placement

TAL is a pre-registered, synthetic-only line. Rev 0 found that the pre-specified interactions add +0.0003 AUC. Rev 1 found that a GAM on validated features (R0v) beats linear models across generators, that calibration does not transport, and that thickness is not identifiable from magnitude. Rev 2 produced no pre-registered winner. Rev 3 gave Cramér–Rao identifiability of the susceptibility moment from complex multi-echo data. Every revision's decision was "B — Revise". **Placement:** a short supplementary section in this paper for the design implications only. The physics results (Rev 3) suit a **separate MRM-type paper**, once a real phase/multi-echo subset exists. TAL results must never appear in the abstract.
