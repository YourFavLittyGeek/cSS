# 14 — Publication readiness

## Verdict

**The methodology is ready to circulate internally. The manuscript is not ready for journal submission as a validation study.** It could be submitted as a *methods / technical development* paper only if the limitations in §21 stay prominent and references are verified.

## Acceptance-criteria checklist (rewrite brief)

| Criterion | Status |
|---|---|
| Critical review of the first draft, by section and by failure type | Met (01) |
| Notation table, with every symbol defined before use | Met (02, Table 1) |
| ALBUS fully specified with equations and a worked example | Met, except E8/E22, which are operational only (declared) |
| NOX dictionary with equation, unit, mask, interpretation, acquisition sensitivity | Met. Acquisition sensitivity is *reasoned*, not measured. ICC is available only for x2 (declared) |
| LUMOS architecture, parameter derivation, loss, optimiser, augmentation, early stopping, re-admission test | Met |
| Percival score derivation (OOF, stack, missing indicators, disagreement, calibration, display, double counting) | Met; possible meta-level optimism declared |
| Segmentation and grading equations | Met |
| 22-stage workflow | Met |
| Main text contains equations | Met (Eqs. 1–29) |
| Every metric defined with formula, numerator, denominator, unit, interpretation | Met (§18) |
| 99 vs 106 investigated | Investigated; **not reconciled** (declared) |
| R1 vs R2, verification bias | Met |
| No empty supplementary references | Met (12 §4) |
| Equations traceable (exact / equivalent / theoretical) | Met (13) |
| Figures 1–15, original, vector | Met (SVG + PNG, synthetic) |
| Clinical MRI figures | **Not met by design**: placeholders only; needs ethics and de-identification |
| References verified | **Not met**: not verified online in this session |
| Three formal reviews | Met (12) |
| Formatted DOCX matching the Markdown | Met (built by pandoc from 09 + 10 + 13) |
| Numerical results re-run | **Not done**: all numbers quoted from committed reports |

## Before submission

1. Independent external test, multi-reader, with free reads.
2. Reconcile the patient counts. Record the reason for the Study-020 exclusion.
3. Verify every reference and DOI.
4. Report the calibration slope, intercept and Brier score of frozen-v1. Report AUPRC.
5. Run the Destrieux grading route on all exams, or limit the grading claims accordingly.
6. Fill in the TRIPOD+AI, CLAIM and STARD checklists.
7. Ethics statement, data-availability statement and author contributions.
