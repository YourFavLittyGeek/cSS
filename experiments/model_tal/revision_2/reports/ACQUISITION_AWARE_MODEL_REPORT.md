# Acquisition-aware model report (TAL-R2-05, H2, H3, H5)

## Setup

- Training: v1_dev (patient-grouped nested CV for C).
- Testing: frozen sets v1_test, v2_test and v3_test, plus 16 shift and challenge sets.

## Selection table

The pre-registered statistics are defined as follows:
- **T:** mean AUC on v2 and v3.
- **W:** worst challenge-set AUC.
- **K:** v1 calibration.
- **P:** post-audit median |CITL|.

| model | admissible | T | W (worst set) | v1 slope | v1 CITL | P | FP/exam v1 |
|---|---|---|---|---|---|---|---|
| C1_harmonise | yes | **0.946** | 0.771 (t_combo3) | 1.05 | 0.11 | 0.29 | 0.09 |
| C2_varying_coef | yes | 0.942 | 0.673 | 0.96 | 0.21 | 0.39 | 0.06 |
| A0 Rev 1 GAM (R0v) | reference | 0.940 | 0.693 | 1.00 | 0.02 | 0.33 | 0.10 |
| A_gam_validated | yes | 0.939 | 0.569 | 0.93 | 0.25 | 0.41 | 0.02 |
| B2_regression_calibration | yes | 0.938 | 0.536 | 0.91 | 0.22 | 0.34 | 0.03 |
| E_constrained_boost | yes | 0.935 | **0.819** (t_blur_gain) | 1.43 | −0.02 | 0.33 | 0.16 |
| D_mc_integration | yes | 0.933 | 0.582 | 1.38 | −0.09 | 0.35 | 0.04 |
| A0 Rev 1 boosted fallback | reference | 0.928 | 0.699 | 1.15 | 0.01 | 0.35 | 0.13 |
| B1_naive_weight | yes | 0.927 | 0.660 | 0.85 | 0.15 | 0.33 | 0.07 |
| A0 Rev 0 TAL additive | reference | 0.898 | 0.480 | 1.08 | −0.02 | 0.26 | 0.16 |
| B3_reliability_mask | yes | 0.847 | 0.549 | 0.94 | 0.01 | 0.26 | 0.40 |

**F_hybrid was not implemented.** It was declared in the plan as conditional on R2-04, and no component was jointly
best, so there was nothing to combine. This is recorded as a deviation (an architecture was not tested).

## Selection outcome: **NO WINNER**

No model reaches P < 0.2: even after a 200-candidate site audit, the median |CITL| is ≥ 0.26 for every model.
Separately, no model is within 0.01 of the best on both T and W: C1 is best on T but 0.05 below E on W, and E is best on
W but 0.011 below C1 on T. As pre-registered, no fallback was applied.

## Hypotheses

- **H2 (reliability-aware models improve robustness):**
  - B2 is neutral (T 0.938 vs A 0.939).
  - B3 (masking) is **harmful**: T 0.847, and FP/exam is four times higher. Neutrality (H5) fails: the masking shifts
    the mean η of non-cSS by +1.16.
  - **Rejected.**
- **H3 (acquisition conditioning helps):**
  - C1 harmonisation gives the best T (+0.007 vs A) and a much better W (0.771 vs 0.569).
  - **Weakly supported**, and the difference is within the CIs.
- **H5 (uncertainty handling neutral on clean data):** B2 is neutral (Δη css −3.80, non +0.37). B3 is not neutral.
- **Measurement error (D):** MC integration does not help discrimination and makes calibration worse (slope 1.38).

## Caveat on W

t_combo3 has 24 examinations and only about 6 cSS candidates, so its AUC CIs span roughly 0.4–0.96. W is therefore
dominated by a very small, noisy set. This was a pre-registration weakness and is recorded, not repaired.
