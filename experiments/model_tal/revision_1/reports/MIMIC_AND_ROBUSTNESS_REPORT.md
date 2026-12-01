# Mimic discrimination and robustness (TAL-R6, TAL-R8)

Sources: `results/r4_models.json` (per_class_fpr, exam, sens) and `results/r8_reverse_transport.json`.

Rates are measured at each model's **dev-OOF threshold for 90% sensitivity**, carried to every set unchanged, which is
what a deployed operating point would do.

## 1. False-positive rate by mimic class

### v1_test and v2_test

| Mimic | R0:linear (rev-0 TAL) | R0v:GAM | R0v:boost_d3 | R1v:GAM | COMBv:GAM |
|---|---|---|---|---|---|
| vessel_surface (v1) | 0.04 | 0.03 | 0.04 | 0.13 | 0.01 |
| partial_volume (v1) | 0.15 | 0.07 | 0.10 | 0.28 | 0.05 |
| vessel_deep / microbleed / artifact / noise (v1) | 0.00 | 0.00 | 0.00 | ≤ 0.03 | 0.00 |
| dural_plate (v2) | **0.18** | 0.00 | 0.00 | 0.00 | 0.00 |
| calcification (v2) | 0.00 | 0.00 | 0.00 | 0.15 | 0.03 |
| partial_volume (v2) | 0.00 | 0.01 | 0.03 | 0.21 | 0.09 |
| microbleed / tortuous vessel / dipole artifact (v2) | 0.00 | 0.00 | 0.00 | ≤ 0.08 | 0.00 |
| **cSS sensitivity**, v1 / v2 | 0.90 / 0.77 | 0.87 / **0.64** | 0.91 / 0.66 | 0.90 / 0.75 | 0.90 / 0.62 |

- **Persistent hard mimics:** partial-volume sheets on the CSF side, and surface vessels lying in the surface. These
  are the same failure modes as in rev 0, now reduced by roughly half.
- **New mimic caught:** the dural or sinus plate (a sheet-like dark structure far in CSF) fools the linear rev-0 model
  (18% false positives). Smooth models reject it through a non-monotone response to depth.
- **R1 features alone** do worse against partial volume and calcification. Deficit mass and laminar position overlap
  for these classes.

## 2. Failure under acquisition shift: the operating point does not transport

### Sensitivity (FP/exam) at the dev threshold

| Set | R0:linear | R0v:GAM | R0v:boost_d3 | R1v:GAM | COMBv:GAM |
|---|---|---|---|---|---|
| v1_lowsnr | 0.73 (0.73) | **0.45** (0.00) | 0.54 (0.02) | **0.18** (0.32) | 0.35 (0.05) |
| v1_highsnr | 0.74 (**2.49**) | 0.48 (0.04) | 0.52 (0.09) | **0.91** (0.51) | 0.71 (0.19) |
| v1_thick | 0.91 (0.57) | 0.87 (0.41) | 0.88 (0.34) | 0.88 (0.34) | 0.86 (0.14) |
| v2_lowsnr | 0.65 (0.38; dural_plate FPR 0.59) | 0.43 (0.00) | 0.25 (0.00) | 0.51 (0.53) | 0.41 (0.08) |

**Finding [E]:**
- Under SNR shift, every model keeps a high AUC (0.84–0.98) but **its score distribution moves**.
- The validated nonlinear models become conservative: sensitivity falls to 0.25–0.54 with almost no false positives.
- The linear rev-0 model becomes permissive at high SNR, with 2.49 FP per exam (the leakage failure).
- **A fixed threshold, or a fixed probability, is not portable across SNR.** This is the strongest argument in this
  revision for site- and protocol-level recalibration.

## 3. Discrimination under shift (AUC)

| Set | R0:linear | R0v:GAM | R0v:boost_d3 | R0v:mimic_softmax | R1v:GAM | COMBv:GAM |
|---|---|---|---|---|---|---|
| v1_test | 0.981 | 0.988 | 0.991 | 0.993 | 0.976 | 0.992 |
| v1_thick (3 mm) | 0.970 | 0.965 | 0.971 | 0.974 | 0.972 | 0.975 |
| v1_lowsnr | 0.814 | 0.897 | 0.914 | **0.938** | 0.664 | 0.820 |
| v1_highsnr | 0.828 | 0.887 | 0.836 | 0.878 | **0.982** | 0.949 |
| v1_blurred | 0.916 | 0.948 | 0.952 | 0.962 | 0.929 | 0.956 |
| v1_artifact | 0.965 | 0.984 | 0.988 | 0.987 | 0.907 | 0.982 |
| v1_lowprev | 0.984 | 0.993 | 0.991 | 0.995 | 0.956 | 0.996 |
| v2_test | 0.960 | 0.985 | 0.973 | 0.988 | 0.922 | 0.970 |
| v2_thick (2.4 mm) | 0.928 | 0.989 | 0.980 | 0.991 | 0.937 | 0.986 |
| v2_lowsnr | 0.861 | 0.917 | 0.946 | 0.953 | 0.798 | 0.879 |

- **Low SNR is the hardest shift** for everything.
- R1 features fail there, but they solve high SNR. R0 features show the reverse pattern.
- No single feature family is robust across the whole SNR range. **[E]**

## 4. Examination-level (reported separately)

Truth for an examination = it has at least one cSS candidate.

| Model | v1_test exam AUC (noisy-OR) | v2_test exam AUC | v2 exam calibration slope / CITL (noisy-OR) |
|---|---|---|---|
| R0:linear | 1.00 | **0.970** | 0.95 / 0.35 |
| R0v:GAM | 1.00 | 0.939 | 0.66 / 0.96 |
| R0v:boost_d3 | 1.00 | 0.950 | 1.22 / 0.80 |
| R1v:GAM | 0.98 | 0.847 | 0.42 / −0.24 |

- v1_test examination prevalence is 0.90, so the v1 examination AUC is not informative.
- **On v2, the candidate-level ranking reverses at examination level.** The rev-0 linear model ranks examinations best.
- **Mechanism [H]:** examination-level accuracy depends on the *highest-scoring* candidate per examination. It is
  sensitive to the upper tail of the score distribution, which differs from the bulk.
- Noisy-OR and max-p examination probabilities are miscalibrated (CITL up to +0.96).
- **Examination-level assessment needs its own model and validation.** Candidate-level gains do not carry over
  automatically.

## 5. Ambiguous candidates (v2, label −1)

Faint, thin cSS-like sheets were almost never detected (0 of about 30 in the spot check) and were excluded from every
metric. Whether ambiguous findings should be scored at all is a protocol decision, not a modelling one. **[N]**
