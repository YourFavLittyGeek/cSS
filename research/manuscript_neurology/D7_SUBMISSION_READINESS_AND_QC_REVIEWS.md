# Deliverable 7: Submission-readiness assessment and final QC reviews

## Readiness by item

| Item | Classification |
|---|---|
| Method specification (S1–S7) | Ready (except F1/F5/F8: Needs author verification) |
| Candidate-level results | Ready as development estimates; CIs: Needs additional analysis |
| Detection vs R2 | Needs author verification (tier provenance); current-default performance: Needs additional analysis |
| Cohort accounting | Needs author verification (99 vs 106; Study-020) |
| Demographics, clinical characteristics | Needs additional data |
| Ethics, consent, funding, COI | Needs author verification (to be supplied) |
| References | Needs author verification (all unverified) |
| Independent test / external validation | Needs additional data (none exists) |
| Adjudicated multi-reader reference | Needs additional data |
| Calibration claims | Not suitable for the current submission (only description of the method) |
| Patient-level diagnostic performance of the score | Not suitable for the current submission |
| Grading accuracy | Not suitable (Euclidean fallback in 116/117; not evaluated) |
| Clinical example figure | Needs additional data |

## Overall assessment

**The work is not yet suitable for submission to *Neurology* as a Research Article.** The methodology is transparent and well specified. The evidence, however, is:
- internal development cross-validation only;
- against two unadjudicated single-reader references;
- with unreconciled patient accounting;
- with no clinical characterisation of the cohort.

The main detection result (lesion sensitivity 0.47) was measured for a configuration that is no longer the default.

*Neurology* prioritises clinical relevance. Without an independent test and an evaluation of clinical utility (or at least an adjudicated reference), reviewers would probably consider it preliminary. A technical imaging or methods journal would be a better venue for the present evidence.

**Minimum requirements for a credible Neurology submission:**
1. Reconcile patient identities.
2. Supply cohort demographics and ethics.
3. An adjudicated multi-reader free-read reference standard.
4. Evaluation of the current configuration on it.
5. An independent test set never consulted during development (ideally multi-site).
6. Bootstrap CIs and calibration on held-out data.
7. Ideally, a reader study of grading accuracy with and without the tool.

## QC Review A: Neurology and clinical relevance

| Question | Finding | Action |
|---|---|---|
| Is the neurological question clear? | Yes: cSS in CAA leads the Introduction | — |
| Is clinical significance framed accurately? | Mostly. Statements about risk and Boston v2.0 rest on unverified references | verify refs 1–4 |
| Are conclusions proportionate? | Yes after the revision: "research tool, not diagnostic"; feasibility separated from utility | — |
| Residual issue | No demographics, so the population is uninterpretable clinically | author data |
| Residual issue | Grading via Euclidean fallback undermines the focal/disseminated relevance | stated as a limitation |

## QC Review B: MRI physics and computational mathematics

| Question | Finding | Action |
|---|---|---|
| Are the equations correct? | Sato sign error in the source corrected (F1). Percentile "exactly 15 %" corrected (F2). The log-form domain stated (F3). Δ = 2σ confirmed (F7) | done |
| Are symbols and units defined? | Yes (S1 table, S1.8) | — |
| Are the algorithms reproducible? | Yes, except E8, E22 and the artifact zone (operational only) | AV |
| Consistent with the implementation? | Checked against code at the documentation commit. The evaluated detector commit (c2add886) is not in the clone | AV |
| E23 | does not exist (confirmed in code) | documented |
| LUMOS 1,425/1,713 | resolved: 3- vs 7-channel first layer; the 0.79 result is from the 1,713-parameter depth1 ensemble | done |

## QC Review C: Biostatistics and machine learning

| Question | Finding | Action |
|---|---|---|
| Are cohorts and denominators reconciled? | Partly. 1,770 → 1,765 → 1,761 resolved. 99 vs 106 not resolved. Lesion sets 141/189/191 kept separate | AV |
| Is patient separation respected? | Enforced in code under the benchmark identity mapping; correctness depends on the 18 unresolved exams | AV |
| Potential leakage | A mild stacking leak is documented; calibration and thresholds used development labels | disclosed |
| Estimates and CIs | Seed ranges are not CIs (stated). Weighted vs unweighted sensitivity explained (ratio IPW estimator, 91/117 population) | — |
| Calibration claims | none made beyond the method description | — |
| Outcome levels distinguished | Yes: candidate, lesion, hemisphere, patient. Clinical diagnosis not evaluated | — |
| Corrections made versus the source | B1 (65/88 attribution), B3 (rim mechanism), C3 (hold-out labelling), C4 (shortcut unit), C9 (configuration), E1 (architecture) | done |
