# Candidate-level validation report

Point estimates are given with patient-cluster bootstrap 95% CIs (300 resamples). Thresholds were fixed on dev OOF.

| model | set | AUC [CI] | PR-AUC | sens | spec | PPV | NPV | FP/exam | slope | CITL | Brier |
|---|---|---|---|---|---|---|---|---|---|---|---|
| A0 Rev 0 TAL | v1_test | 0.981 [0.966, 0.990] | 0.961 | 0.90 | 0.98 | 0.93 | 0.97 | 0.16 | 1.08 | −0.02 | 0.033 |
| A0 Rev 0 TAL | v3_test | 0.837 [0.794, 0.877] | 0.63 | 0.39 | 0.95 | 0.66 | 0.85 | 0.21 | — | 1.64 | 0.137 |
| Rev 1 GAM | v1_test | 0.989 [0.982, 0.995] | 0.975 | 0.87 | 0.98 | 0.95 | 0.96 | 0.10 | 1.00 | 0.02 | 0.027 |
| Rev 1 GAM | v3_test | 0.897 [0.857, 0.932] | 0.81 | 0.29 | 1.00 | 0.97 | 0.84 | 0.01 | — | 3.46 | 0.110 |
| A_gam_validated | v1_test | 0.993 [0.987, 0.998] | 0.985 | 0.88 | 1.00 | 0.99 | 0.96 | 0.02 | 0.93 | 0.25 | 0.020 |
| A_gam_validated | v3_test | 0.909 [0.874, 0.939] | 0.83 | 0.36 | 1.00 | 1.00 | 0.85 | 0.00 | — | **5.01** | 0.116 |
| C1_harmonise | v1_test | 0.991 [0.985, 0.996] | 0.977 | 0.90 | 0.99 | 0.95 | 0.97 | 0.09 | 1.05 | 0.11 | 0.028 |
| C1_harmonise | v3_test | 0.930 [0.895, 0.957] | 0.87 | 0.50 | 0.99 | 0.95 | 0.88 | 0.03 | — | 3.26 | 0.087 |
| C1_harmonise | v1_lowsnr | 0.959 [0.931, 0.980] | 0.91 | 0.86 | 0.92 | 0.80 | 0.95 | 0.34 | — | −0.98 | 0.077 |
| E_constrained_boost | v3_test | 0.899 [0.854, 0.935] | 0.83 | 0.41 | 1.00 | 0.98 | 0.86 | 0.01 | — | 1.84 | 0.105 |

The complete per-set table is in `results/r2_05_models.json`, and per-run provenance is in `results/experiments/`.

## Reading

**Ranking.** In-domain, all GAM-type models are about 0.99. On the independent generator (v3), the ranking is:
C1 0.930 > A 0.909 > E 0.899 ≈ Rev 1 GAM 0.897 ≫ Rev 0 TAL 0.837.

**Weak point: sensitivity at the fixed threshold.** It collapses on v3 (0.29–0.50) because the probability scale shifts
(CITL +2 to +5).

**Repeatability.** Repeatability of the score is measured indirectly through feature ICC. Direct score test–retest on
paired phantoms was not run in R2-05. This is a gap.
