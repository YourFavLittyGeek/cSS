# Model comparison (TAL-R4, TAL-R5)

Sources:
- `results/r4_models.json` (all metrics);
- `results/r4_selection_table.csv`, `results/r4_selection.json`;
- `results/r4_paired_vs_rev0_additive.json`, `results/r5_interactions.json`;
- `results/experiments/R4-*.json`, `R5-interactions.json` (one provenance record per experiment).

**Protocol.**
- **Training:** v1_dev (300 patients), 5-fold patient-grouped outer CV with a 3-fold inner CV.
- **Operating threshold:** set at 90% sensitivity on dev OOF.
- **Evaluation:** v1_test, six v1 shifts, and three sets from **independent generator v2**.
- The candidates are identical to rev 0.

## 1. Selection table (validated feature sets; AUC unless stated)

| Model | dev OOF | v1_test | Transport (v2, mean of 3) | Shift (v1, mean of 6) | Slope | CITL | FP/exam v1 |
|---|---|---|---|---|---|---|---|
| R0v:mimic_softmax | 0.994 | 0.993 | **0.977** | 0.956 | 1.20 ✗ | −0.05 | 0.08 |
| R0v:boost_d3 | 0.991 | 0.991 | 0.966 | 0.942 | 1.14 | −0.04 | 0.12 |
| **R0v:gam** | 0.992 | 0.989 | 0.964 | 0.946 | **0.98** | 0.02 | 0.10 |
| COMBv:boost_d3 | 0.993 | 0.992 | 0.962 | 0.964 | 1.19 ✗ | 0.09 | 0.13 |
| COMBv:linear | 0.984 | 0.983 | 0.956 | 0.927 | 1.03 | −0.00 | 0.11 |
| COMBv:mimic_softmax | 0.996 | 0.995 | 0.949 | **0.969** | 1.10 | 0.02 | 0.05 |
| COMBv:gam | 0.994 | 0.992 | 0.945 | 0.946 | 0.92 | 0.12 | 0.05 |
| R0v:linear | 0.976 | 0.977 | 0.895 | 0.899 | 1.00 | 0.04 | 0.18 |
| R1v:gam | 0.974 | 0.976 | 0.886 | 0.901 | 1.08 | −0.05 | 0.45 |
| R1v:linear | 0.939 | 0.942 | 0.936 | 0.870 | 1.00 | 0.06 | 0.63 |
| *Rev-0 TAL additive (R0:linear, unvalidated)* | 0.978 | 0.981 | 0.916 | 0.913 | 1.08 | −0.02 | 0.15 |

The full table, with forests, depth-1 boosting and unvalidated sets, is in `r4_selection_table.csv`.

**Pre-registered rule → no winner.** The best-transporting model (mimic-softmax) fails the calibration criterion
(slope 1.20). Every calibrated model is more than 0.01 below it on transport: R0v:GAM is 0.0135 below.

**Declared fallback** (post hoc, for choosing the model studied in R5, R7, R8 and R9): the calibrated validated model
with the best transport. That is **R0v:boost_d3**.

- R0v:GAM is within 0.002 of it on transport. It is simpler, better calibrated (slope 0.98) and better on shift.
- **My scientific preference is R0v:GAM**, by the principle of preferring the simpler model when a complex one is not
  robustly better.
- The pre-registered machinery could not separate the two.

## 2. Against the original TAL additive model

ΔAUC versus the rev-0 linear additive model on the same candidates (paired patient-cluster bootstrap, 95% CI):

| Model | v1_test | v2_test | v2_thick | v1_lowsnr | v1_thick | v1_highsnr |
|---|---|---|---|---|---|---|
| R0v:GAM | **+0.008** [.001, .016] | **+0.025** [.008, .046] | **+0.061** [.033, .099] | **+0.083** [.030, .147] | −0.005 [−.014, .002] | **+0.059** [.008, .113] |
| R0v:boost_d3 | +0.010 [.002, .019] | +0.013 [.001, .027] | +0.052 [.023, .091] | +0.100 [.048, .161] | +0.000 | +0.008 [−.048, .056] |
| COMBv:GAM | +0.011 [.004, .020] | +0.010 [−.008, .031] | +0.058 [.029, .096] | +0.006 [−.050, .065] | +0.004 | **+0.121** [.072, .171] |
| R1v:GAM | −0.005 | **−0.038** [−.071, −.003] | +0.009 | **−0.151** [−.250, −.053] | +0.002 | **+0.154** [.104, .211] |

The difference in **mean** discrimination is not the whole story. At the dev-derived threshold, sensitivity under
shift collapses for every model; this is in `MIMIC_AND_ROBUSTNESS_REPORT.md`.

## 3. Interactions (TAL-R5)

| Test | Result |
|---|---|
| The rev-0 five pre-specified pairs | Rejected in rev 0 (+0.0003). |
| Stability-selected products on R0v: 26 of 171 pairs, fold Jaccard 0.74 | dev OOF −0.000; v1_test +0.003 [−.000, .006]; v1_lowsnr +0.058; **v2_test −0.240 [−.304, −.185]; v2_thick −0.147** |
| Tree interactions (boosting depth 3 − depth 1) | +0.012 v1_test, +0.008 v2_test, +0.037 v1_lowsnr, +0.011 v1_thick, +0.019 v2_thick |
| Hybrid GAM (no products) vs R0v GAM | Gain in high SNR, loss in low SNR (§2) |

**Conclusion.**
- **Explicit pairwise products are not reproducible.** They fit generator-specific structure. Brier on v2_test is 0.160
  with pairs, against 0.055 for the GAM.
- **Local, bounded interactions** (tree depth ≤ 3) add 0.01–0.04, consistently but modestly.
- Interactions are therefore secondary to smooth main effects and to measurement validity.

## 4. Reverse transport (TAL-R8): train on v2_dev, test on v1

| Model | v2_test | v1_test | v1_lowsnr | v1_thick |
|---|---|---|---|---|
| R0:linear | 0.996 | 0.902 | 0.838 | 0.899 |
| R0v:linear | 0.995 | 0.885 | 0.793 | 0.889 |
| R0v:boost_d3 | 0.997 | 0.899 | 0.887 | 0.915 |
| **COMBv:GAM** | 0.997 | **0.918** | **0.888** | **0.917** |

- Transport is **asymmetric**. v2 negatives (tortuous vessels, dural plates, calcifications) are easier than v1
  negatives (surface vessels, partial-volume sheets).
- A model trained on the easier world under-performs on the harder one by 0.08–0.10. Training data must contain the
  hard mimics.
- The nonlinear models with validated features transport better in this direction as well.

## 5. Cost

| Model | Fit time (5×3 nested CV, 4 cores) |
|---|---|
| Linear | ~13 s |
| GAM | ~15 s |
| Boosting | ~20 s |
| Mimic-softmax | ~140 s |

R1 features add about 0.2 s per candidate for extraction, because of the parametric bootstrap.
