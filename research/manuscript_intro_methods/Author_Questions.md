# Author questions: Introduction and Methods draft

- Every item below corresponds to an [AUTHOR CONFIRMATION REQUIRED] marker in the draft or the supplement.
- Nothing has been filled in by assumption.
- Items marked **B** block submission. Items marked **R** are needed before the draft is circulated to co-authors.

## A. Study setting and governance
1. **B** Institution and department. Project documentation names Mayo Clinic, Jacksonville; please confirm.
2. **B** Study period and examination dates.
3. **B** Source population, referral indications and the criteria used to select examinations.
4. **B** Clinical exclusion criteria, if any (for example acute haemorrhage, prior neurosurgery or motion).
5. **B** Age and sex distribution, and CAA status (for example Boston v2.0 category). These must come from source records and will not be estimated.
6. **B** Approving IRB, reference number, consent waiver basis and applicable data-protection framework.
7. **R** Confirm the de-identification and vault procedure (Supplement S8), including the 18 examinations whose keys are held only in the identity store.

## B. MRI data
8. **B** Number of scanners; manufacturer and model; field strength; per-examination TE, in-plane resolution and slice thickness; SWI versus T2*-GRE counts. These can be tabulated from the per-examination `review/<ID>_manifest.json`.
9. **R** The DICOM-to-NIfTI converter and version (`mri_convert` or dcm2niix; project notes mention both).
10. **R** Route counts at the analysis commit: T1-assisted versus susceptibility-only. Earlier records give 94 and 23; please confirm or recount.

## C. Readers and reference standard
11. **B** R1: qualifications, years of experience, display settings, and whether R1 contributed to setting detector thresholds. Records indicate R1 reviewed with ai_visible = false.
12. **B** R2: qualifications, and the provenance of `radiologist_grades.csv` (who graded, when, on what images, blinded or not).
13. **R** The label rule: cSS = positive; Vessel, Normal, Artifact, Microbleed and Near ICH = negative; Unsure excluded. Please confirm this, and confirm that unread candidates stay unlabeled and are never treated as negative.
14. **R** The influential-examination rule (fixed before the final evaluation), and whether the marks of the Study-027 examination will be independently re-read.
15. **R** Authorization to export a de-identified study-code → sampling-tier table (Supplement S7).

## D. Configuration and statistics
16. **B** The primary detector version. The draft describes detector file 7077663dffb1 (last changed in 71c4b16, unchanged at 43f4578) with the app-default switches, and recommends it as primary. The earlier free-read analysis used pin c2add886 (commit d631e66), which is not in this repository. Please confirm the recommendation, and say whether d631e66 can be pushed or should be recorded as lost.
17. **B** The inferential target for free-response estimates (this sample versus a super-population) and therefore the bootstrap: census tier A1 fixed or resampled, the finite-population correction (sampling fractions 0.40 and 0.32), and the small-cluster caveat.
18. **R** How multi-seed variability is reported (per-seed range versus pooled interval).
25. **R** The number of patient-bootstrap replicates for final AUROC intervals (implemented defaults are 200 and 300), and whether to report the number of dropped single-class replicates.
19. **R** Whether the E8/E22 rules need a closed-form description for the target journal (Supplement S3).
20. **R** Exact package versions (scikit-image especially, because Sato eigenvalue handling changed across versions) taken from the manifests of the analysed runs.

## E. Literature and publication
21. **B** A systematic literature search (including conference proceedings and the engineering literature) before any priority claim. The draft makes none.
22. **R** Confirm the cSS multifocality scale definition (ref. 2) and the blooming/mimic statements (ref. 11) against the full texts.
23. **R** Target journal and reference style.
24. **B** Code- and data-availability statements.
