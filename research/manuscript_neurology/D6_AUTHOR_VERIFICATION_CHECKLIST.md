# Deliverable 6: Author verification checklist

Tick each item before submission. IDs refer to Deliverable 1.

## Numerical discrepancies
- [ ] **A3** 99 resolved patients vs 106 benchmark patients: document the identity mapping used by the benchmark for the 18 unresolved exams.
- [ ] **A2** reason for excluding Study-020.
- [ ] **A5** why 4 of 1,765 clone candidates had no matching R1 call.
- [ ] **A7** grouping rules behind 191 (top-30) and 189 (M-pass) lesion denominators.
- [ ] **A8** how the 88 active R1 marks became 52 "drawn marks" in the benchmark.
- [ ] **B2** which R1 mark-fate scheme is canonical.
- [ ] **C1** whether bootstrap CIs for candidate AUROC exist (otherwise they need computing).
- [ ] **C7** resampling method of the LUMOS ΔAUROC CI.
- [ ] **C8** provenance of `radiologist_grades.csv` (who graded, when, blinding, scale): this determines the validity of the tier weights.
- [ ] **C9** acceptance that 0.47/0.84/0.87 describe the soft-rule configuration, not the current default.

## Methodological details
- [ ] Inclusion and exclusion criteria, setting and dates (A, TRIPOD 5–6).
- [ ] R1 display conditions (`ai_visible = false` interpretation) (B4).
- [ ] Reader qualifications.
- [ ] Acquisition parameter distributions (H3).
- [ ] Mild stacking leakage (D2): accept the disclosure, or re-run a fully nested stack.
- [ ] Evaluated commits c2add886 / d631e66 (H5) and package versions.

## Uncertain equations
- [ ] **F1** the exact scikit-image `sato` form for the installed version.
- [ ] **F5** closed-form definitions of E8 (artifact zone) and E22 (midline plane fit).
- [ ] **F8** the artifact-zone condition in the score_v4 penalty.

## References
- [ ] **F9** verify all 26 references (authors, title, journal, year, DOI/PMID); add a verified citation for prior automated cSS/microbleed detection (refs 8 and Introduction).

## Author decisions
- [ ] Whether to mention the "shadow component" facility (H1).
- [ ] Whether to include a de-identified clinical example figure (7th display item).
- [ ] Whether Classification of Evidence applies.
- [ ] Wording and placement of the AI disclosure under the current journal policy.
- [ ] Confirmation of the journal limits (author center not accessible to automated retrieval).
