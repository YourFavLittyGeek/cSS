# Deliverable 5: Reporting checklist

## Framework selection

- **Primary: TRIPOD+AI.** This is the development of a prediction model (candidate-level score) using AI methods.
- **CLAIM:** applicable to the imaging-AI aspects. Used as a supplementary check.
- **STARD 2015:** applies only to the detection-sensitivity analysis against R2. The study is **not** presented as a diagnostic-accuracy study of cSS diagnosis, so STARD is partially applicable.
- **Not applicable:** CONSORT-AI and SPIRIT-AI (no trial); DECIDE-AI (no live clinical evaluation).

Items were completed only where the source supports them. "Partial" or "No" items go to the missing list.

## TRIPOD+AI (condensed item groups)

| Item | Topic | Status | Where / note |
|---|---|---|---|
| 1 | Title identifies development + AI + outcome | Yes | Title |
| 2 | Structured abstract | Yes | Abstract (333 words) |
| 3 | Background, rationale | Yes | Introduction |
| 4 | Objectives | Yes | Introduction (5 tasks) |
| 5 | Data source, dates | **Partial** | dates and setting missing |
| 6 | Participants, eligibility | **No** | inclusion/exclusion criteria and demographics missing |
| 7 | Data preparation | Yes | S2 |
| 8 | Outcome definition | Yes | R1 call; R2 lesion definition |
| 9 | Predictors | Yes | S4 |
| 10 | Sample size | **Partial** | learning curve only; no formal calculation |
| 11 | Missing data | Yes | S8.9 |
| 12 | Analytical methods (model, tuning, internal validation) | Yes | Methods, S5–S6, S8.3 |
| 12e | Calibration | Partial | method described; no held-out calibration |
| 13 | Class imbalance | Yes | class and patient weights |
| 14 | Fairness / subgroups | **No** | no demographic subgroup analysis possible |
| 15 | Model output | Yes | 0–100 candidate-level score |
| 16 | Training vs evaluation differences | Yes | protocol hold-out |
| 17 | Ethics | **No** | missing |
| 18 | Funding, COI | **No** | missing |
| 19 | Protocol / registration | **No** | none known |
| 20 | Data and code availability | **Partial** | placeholders |
| 21 | Patient and public involvement | **No** | not reported |
| 22 | Participant flow | Yes (with unresolved counts) | Table 1 |
| 23 | Characteristics | **No** | demographics missing |
| 24 | Model performance with CIs | Partial | CIs for detection; seed ranges only for AUROC |
| 25 | Model updating | N/A | |
| 26 | Interpretation, limitations | Yes | Discussion |
| 27 | Usability / implementation | Partial | not evaluated (stated) |

## CLAIM (key imaging items)

| Topic | Status |
|---|---|
| Image acquisition protocols | Partial (distributions missing) |
| De-identification | Yes |
| Reference standard: rationale, readers, qualifications | Partial (reader qualifications missing) |
| Annotation tools and inter-reader variability | Yes (κ) |
| Data partitions at patient level | Yes, with an identity caveat |
| Model architecture and training details | Yes (S3–S6) |
| External testing | **No** (stated as a limitation) |
| Failure analysis | Yes (S9) |

## STARD (for the R2 detection analysis)

| Topic | Status |
|---|---|
| Sampling (design tiers) | Yes |
| Reference standard and blinding | Partial |
| Flow diagram | Table 1 |
| Indeterminate results | Yes (1 unmarked hemisphere) |
| Estimates with CIs | Yes |
| Reader-index blinding | Partial (R2 = earlier radiologist grader) |

## Missing items for the authors

1. Ethics approval and consent / waiver.
2. Setting, dates, inclusion and exclusion criteria.
3. Demographics (age, sex) and clinical characteristics (CAA diagnosis, ICH history).
4. Reader qualifications and experience (R1, R2).
5. Acquisition parameter distributions.
6. Funding, conflicts of interest, author contributions.
7. Data and code access policy.
8. Registration or protocol, if any.
9. Patient and public involvement statement.
10. Confirmation of the R1 display conditions.
