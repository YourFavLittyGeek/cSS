# Calibration and score-gate report (TAL-R2-06, R2-08)

## Gate (pre-registered)

| state | trigger |
|---|---|
| **State 3 (withhold)** | QC failure; slices > 2 mm with RESTRICT features in use; or > 50% of features unreliable |
| **State 2 (score shown, flagged "uncalibrated for this acquisition")** | kNN acquisition distance > p99 of dev; or any û/σ_pop > 0.5; or no site audit |

- Thresholds were fixed on v1_dev: acquisition p99 0.788, Mahalanobis p99 11.3.
- The gate was evaluated on gate-dev sets (g_*) and on **independent gate-test sets** (t_*) that were never used to set
  anything.

## Calibration under shift (exploratory model A_gam_validated)

| set | slope | CITL | not State 1 | withheld (State 3) |
|---|---|---|---|---|
| v1_test (in-domain) | 0.93 | 0.25 | **46%** | 1% |
| v2_test | 0.48 | 2.05 | 78% | 15% |
| v3_test | 0.41 | 5.01 | 75% | 6% |
| v1_lowsnr | 0.41 | 3.88 | 100% | 0% |
| v1_thick, v2_thick, g_slice27 | — | — | 100% | 100% |
| v1_blurred | 0.50 | 2.54 | **32%** | 1% |
| v1_artifact | 0.70 | 0.94 | 43% | 0% |
| t_combo3 | 0.11 | 2.29 | 100% | 0% |
| t_unseen_fine | 0.35 | 4.20 | 100% | 5% |
| t_ghost_gibbs | 0.55 | 6.88 | 70% | 3% |
| t_blur_gain | 0.33 | 2.64 | 77% | 2% |

On every set, including in-domain v1_test, the State-1 subset is itself miscalibrated. For example, on v3 the State-1
slope is 0.31 and CITL 4.78.

## Detection statistics (candidate-weighted)

- **Gate-test sets:** sensitivity for miscalibrated candidates is 0.83 (any flag); 0.72 from the acquisition flag alone,
  0.32 from the unreliability flag and 0.37 from the Mahalanobis flag.
- **Specificity cannot be estimated.** No evaluated set met the weak-calibration criterion, so every set counts as
  miscalibrated, v1_test included (CITL 0.25 > 0.2).

## Verdict

The three-state gate **does not achieve its purpose**:
1. It does not isolate a calibrated State-1 subset. The State-1 candidates are miscalibrated wherever calibration fails.
2. It flags 46% of in-domain candidates, mainly through the û/σ > 0.5 rule. That rule is too strict given that û is
   inflated (H1).
3. It misses blur and artifact shifts (only 32% and 43% flagged).

The only reliable mechanism is **State 2 by default until a site audit**. After a 200-candidate audit, median |CITL| is
0.20–0.29 on v2 and v3 for the exploratory model. That is close to, but not inside, the 0.2 criterion (see the selection
table, P).

## One visible score

The Percival Score = 100·P is defensible only in State 1, and no condition tested here produces a trustworthy State 1
without a local audit.
