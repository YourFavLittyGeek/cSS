# 12 — Scientific peer review of the revised manuscript

Three independent review perspectives were applied to `09` and `10`. Grades:
- **Critical**: invalidates a claim;
- **Major**: must be fixed or declared;
- **Moderate**;
- **Minor**.

Status:
- **Fixed**: in this revision;
- **Declared**: cannot be fixed by documentation, so it is stated as a limitation;
- **Open**.

## Review A — Mathematical

| ID | Grade | Finding | Status |
|---|---|---|---|
| A-1 | Major | The first draft wrote the score_v4 sheet factor as (0.25 + S). The code uses 0.25 + (1 − τ). | Fixed (Eq. 15) |
| A-2 | Major | The sign convention of d_p must match scipy's EDT semantics. | Fixed: Eq. 5 checked against `EDT(~tissue) − EDT(tissue)` |
| A-3 | Moderate | The Sato closed form differs from skimage's internal scaling. | Fixed: marked [E]; percentile use makes scaling irrelevant (S2) |
| A-4 | Moderate | In stack_reg with two components, spread and gap are collinear (gap = 2·spread). | Fixed: stated in §13 and S7 §4 |
| A-5 | Moderate | t = 2V/A is biased for objects 1–2 voxels thick. | Declared (§14, §21) |
| A-6 | Minor | The ridge percentiles fix the exceedance at 15 % per scan. | Fixed: S3 |
| A-7 | Minor | E8 and E22 are not given in closed form. | Declared: operational definitions + code pointers |
| A-8 | Minor | Feature count: 9 + 18 + 2 + 6 = 35, not 33. | Fixed |

## Review B — Neuroradiology / MRI physics

| ID | Grade | Finding | Status |
|---|---|---|---|
| B-1 | Major | The 3 mm rim exclusion removes the convexity cortex adjacent to the mask edge, where cSS is common. It is the largest cause of misses (29/65). | Declared, discussed (§20) |
| B-2 | Major | Euclidean grading was used in 116/117 exams. It is not equivalent to sulcal counting. | Declared (§14, §21) |
| B-3 | Major | R2 = RAD, so the "inter-reader" agreement of 0.86 is intra-reader. | Fixed (§16.2) |
| B-4 | Moderate | Blooming and orientation dependence are not modelled in the features. | Declared (§6) |
| B-5 | Moderate | SWI vs GRE are pooled. | Declared; the shortcut test is reassuring but not decisive |
| B-6 | Minor | "Tram-track" terminology should be defined. | Fixed (§5, S4) |

## Review C — AI / statistics

| ID | Grade | Finding | Status |
|---|---|---|---|
| C-1 | Critical | There is no independent test: the historical test set was consulted three times. Any claim of generalisation is invalid. | Declared in the abstract, §17, §21; no generalisation claimed |
| C-2 | Major | The candidate reference is conditional on generation (verification bias). | Fixed: §16.3, Eq. 29 |
| C-3 | Major | Possible optimism at the meta level: the stack and calibration are fitted on OOF logits, and a second-level nested CV is not documented. | Declared (S7 §1) |
| C-4 | Major | The 99 vs 106 patient count affects the patient bootstrap. | Declared (X2), not reconciled |
| C-5 | Moderate | No multiplicity correction. | Declared (S9) |
| C-6 | Moderate | Calibration is not transportable (TAL, synthetic). | Declared; local recalibration recommended |
| C-7 | Moderate | No FROC/JAFROC. | Declared, proposed |
| C-8 | Minor | The ALBUS AUC is a range over seeds while the others are point values. | Kept as reported; noted |
| C-9 | Minor | The calibration slope and Brier score of frozen-v1 are not reported in committed numbers. | Open: needs a re-run (not done; no model runs allowed in this task) |

## 4. Supplement-reference audit

Every reference in `09` of the form S1–S10 points to a section that exists in `10`. The main text cites "S4.3" for the tram-track definition; the corresponding section is S4 §4.6.3. This was corrected in the text.
