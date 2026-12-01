# Report 4: Mathematical benchmark (TAL-03, TAL-04, TAL-05, TAL-07)

Sources: `results/tal04_benchmark.json` (dev, nested OOF), `tal04_test.json` (independent test), `tal05_mimics.json`,
`tal07_shift.json`. All data is synthetic.

## Discrimination on the independent test set

There are 100 patients and 847 scored candidates, with prevalence 0.24. Sensitivity, specificity, PPV and FP/exam are
at the threshold set on dev for 90% sensitivity.

| Model | ROC-AUC [95% CI] | PR-AUC | Sens | Spec | PPV | FP/exam |
|---|---|---|---|---|---|---|
| signal only | 0.820 [0.788, 0.852] | 0.50 | 0.88 | 0.61 | 0.42 | 2.57 |
| morphology only | 0.944 [0.917, 0.968] | 0.90 | 0.90 | 0.90 | 0.74 | 0.67 |
| anatomy only | 0.918 [0.893, 0.937] | 0.73 | 0.91 | 0.83 | 0.63 | 1.11 |
| appearance only | 0.884 [0.850, 0.916] | 0.75 | 0.88 | 0.70 | 0.48 | 2.01 |
| context only | 0.738 [0.705, 0.769] | 0.42 | 0.89 | 0.45 | 0.34 | 3.63 |
| fixed hand-weighted rule | 0.915 [0.889, 0.938] | 0.83 | 0.87 | 0.75 | 0.53 | 1.64 |
| additive (L2) | 0.981 [0.968, 0.992] | 0.96 | 0.91 | 0.98 | 0.92 | 0.16 |
| **TAL, pre-specified interactions** | 0.982 [0.968, 0.992] | 0.96 | 0.89 | 0.98 | 0.93 | 0.14 |
| TAL, all pairs, L1 | 0.994 [0.988, 0.998] | 0.98 | 0.89 | 0.99 | 0.96 | 0.07 |
| gradient boosting | 0.992 [0.986, 0.997] | 0.98 | 0.90 | 0.99 | 0.97 | 0.06 |

Paired differences (cluster bootstrap):

| Comparison | Test-set ΔAUC [95% CI] | Dev nested OOF ΔAUC [95% CI] |
|---|---|---|
| additive − morphology only | **+0.037 [0.021, 0.057]** | +0.031 [0.023, 0.039] |
| TAL pre-specified − additive | **+0.0003 [−0.0012, 0.0020]** | +0.0009 [−0.0006, 0.0024] |
| TAL pre-specified − hand rule | +0.067 [0.049, 0.087] | |
| gradient boosting − TAL pre-specified | +0.011 [0.002, 0.022] | |
| all-pairs L1 − TAL pre-specified | +0.012 [0.005, 0.022] | |

## Ablation (dev OOF): ΔAUC when each group is removed from TAL

All five are significant.

| Group removed | ΔAUC | 95% CI |
|---|---|---|
| anatomy | −0.009 | [−0.013, −0.005] |
| morphology | −0.006 | [−0.010, −0.002] |
| appearance | −0.004 | [−0.007, −0.002] |
| signal | −0.003 | [−0.005, −0.001] |
| context | −0.001 | [−0.003, −0.0002] |

No single group can be dropped without a measurable loss. The losses are small, though, because the groups are
redundant with each other (Report 2).

## Interactions

**Pre-specified pairs.**
- No improvement on dev or test.
- Sign consistency across 20 patient bootstraps:

| Interaction | Sign consistency (positive) |
|---|---|
| s_contrast × m_log_planarity | 100% |
| a_csurf × p_texture | 100% |
| m_log_planarity × a_conform | 0% (consistently *negative*, against the stated rationale) |
| p_hess_sheet × m_log_elong | 30% (unstable) |
| s_contrast × c_bg_hetero | 5% |

  The negative planarity × conformity term is an artefact of collinearity: the main effects already carry the signal.

**Data-driven L1 pairs.**
- They do improve discrimination, by +0.012 on test.
- The label-permutation control gives AUC 0.487, so the gain is not fitting pure noise.
- 25 pairs were selected in ≥ 80% of bootstraps. The top ones (for example s_multiscale × a_signed_depth,
  m_length × a_align, m_log_volume × p_grad) are not the interactions the theory proposed and have no clear
  biological reading.

They behave like a generic nonlinear correction: gradient boosting, which has no explicit interactions, reaches the
same AUC. The more parsimonious explanation is that the f_i are nonlinear, not that the pairs are specific.

## Robustness under shift (TAL-07): AUC

| Set | morphology only | additive | TAL pre-specified | all-pairs L1 | gradient boosting | hand rule |
|---|---|---|---|---|---|---|
| test | 0.944 | 0.981 | 0.982 | 0.994 | 0.992 | 0.915 |
| thick slices (1×1×3) | 0.922 | 0.969 | 0.974 | 0.966 | 0.970 | 0.912 |
| low SNR | **0.640** | 0.812 | 0.838 | 0.961 | 0.953 | 0.880 |
| blurred | 0.804 | 0.910 | 0.906 | 0.971 | 0.966 | 0.903 |
| artifact-rich | 0.905 | 0.968 | 0.970 | 0.990 | 0.990 | 0.929 |
| low prevalence | 0.961 | 0.985 | 0.990 | 0.996 | 0.997 | 0.933 |

- Linear TAL degrades sharply under low SNR and under blur.
- The nonlinear models degrade much less. Under low SNR they are +0.12 better than TAL [0.06, 0.19].
- Under thick slices, the all-pairs model is slightly *worse* than TAL: −0.008 [−0.017, +0.001].

The linear-in-f_i assumption is the weak point under acquisition shift. Morphology-dominated scoring is the most
fragile, consistent with Report 2 (F-02-2).

## Mimic discrimination (TAL-05, test set)

Each cell is AUC (cSS vs that mimic) / false-positive rate at the dev 90%-sensitivity threshold.

| Mimic | TAL pre-specified | additive | gradient boosting | best single group |
|---|---|---|---|---|
| vessel_surface | 0.972 / 0.04 | 0.975 / 0.05 | 0.986 / 0.01 | morphology 0.946 |
| partial_volume | **0.943 / 0.12** | 0.929 / 0.15 | 0.974 / 0.07 | context 0.886 |
| vessel_deep | 0.992 / 0.00 | 0.991 / 0.00 | 0.998 / 0.00 | anatomy 0.983 |
| microbleed | 0.988 / 0.00 | 0.988 / 0.00 | 0.999 / 0.00 | anatomy 0.973 |
| artifact | 0.992 / 0.00 | 0.990 / 0.00 | 0.996 / 0.01 | anatomy 0.986 |
| noise | 0.997 / 0.00 | 0.999 / 0.00 | 1.000 / 0.00 | morphology 0.991 |

**Failure pattern.**
- **TAL false positives at threshold:** 9 surface vessels (flattened or branched tubes lying in the surface) and
  5 partial-volume sheets (faint cSS-shaped sheets on the CSF side).
- **TAL false negatives:** 23 cSS. They cluster in thick-slice scans (10 of the 23 are at 2 mm slices) and in narrow
  strips that look like tubes.
- **Signal alone** cannot separate cSS from surface vessels (AUC 0.64) or partial volume (0.58).

These are the clinically expected hard cases, and in this synthetic world they are only partly solved.
