# Deliverable 4: Figure and table plan

**Main manuscript: 6 display items (limit 7, per the brief).**

None of the main display items contains MRI. No synthetic MRI-like image was produced. The earlier synthetic "Hessian/hysteresis" panels are **not used** in the Neurology package, because synthetic textures could be mistaken for data.

| # | Item | Purpose | Source | Units / denominator | Missing assets |
|---|---|---|---|---|---|
| Fig 1 | Method overview and active components | shows which layers produced the results; LUMOS shown as inactive | code (frozen-v1 recipe, app environment) | — | journal-format redraw (vector SVG provided) |
| Tab 1 | Cohort and reference accounting | separate denominators: exam, patient, candidate, call, mark, lesion | recovery audit, benchmark, free-read report | per row | **106 vs 99 patients unreconciled**; reason for the Study-020 exclusion |
| Tab 2 | Candidate classification | AUROC, top-30, protocol and shortcut analyses | benchmark, final-job report | candidate (shortcut: patient) | bootstrap CIs for AUROC (needs analysis) |
| Tab 3 | Detection vs R2 | lesion/hemisphere/patient sensitivity, weighted and unweighted | free-read report | R2 lesion/hemisphere/patient | performance of the current default configuration (needs analysis) |
| Tab 4 | Reference agreement | κ, lesion overlap | free-read report | hemisphere, lesion | — |
| Fig 2 | Fate of R2 lesions | where detection fails | free-read report §3 | R2 lesion (n = 141) | — |
| (optional 7th) | De-identified example SWI with candidate overlay | clinical illustration | **not available**; needs real, consented, de-identified images | — | ethics and de-identification review; author to supply |

## Supplementary items

| Item | Content | Location |
|---|---|---|
| S-Table 1 | notation | D3 S1.8 |
| S-Table 2 | preprocessing operations | D3 S2 |
| S-Table 3 | ALBUS parameters and rule catalogue with activity status (E23 absent) | D3 S3 |
| S-Table 4 | NOX feature dictionary | D3 S4 |
| S-Table 5 | LUMOS architectures (1,425 / 1,713) and result map | D3 S5 |
| S-Table 6 | score components | D3 S6 |
| S-Table 7 | units and denominators | D3 S8.1 |
| S-Table 8 | nesting status | D3 S8.3 |
| S-Table 9 | lesion fates by configuration (a/b/c) | D3 S9.2 |
| S-Table 10 | evaluated versions | D3 S10 |
| S-Fig 1 | 22-stage workflow | revision figure fig14 (schematic) |
| S-Fig 2 | physics curves (synthetic plots, not images) | revision figure fig02 |
| S-Fig 3 | score_v4 worked example (bar chart) | revision figure fig07 |

**Missing data assets:**
- per-exam TE and voxel-size distributions;
- SWI vs GRE counts;
- scanner models;
- patient demographics.
