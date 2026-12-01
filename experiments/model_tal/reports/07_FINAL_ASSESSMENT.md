# Report 7: Final scientific assessment of Model TAL

**Scope.** These are synthetic, candidate-level experiments only (Stage A). No real MRI was used. In this synthetic
world, labels are perfect and the mimic classes are known, which is the best case for every model. No claim of
diagnostic accuracy is made.

## Answers

| # | Question | Answer | Classification |
|---|---|---|---|
| 1 | Is Model TAL mathematically sound? | Yes. eta is a well-posed penalised logistic model. The sigmoid is numerically stable and bounded. f_i are bounded. Missing values are explicit. QC withholding works. Results are reproducible (11/11 TAL-01 tests). It is mathematically ordinary: a logistic regression with engineered features. | **Demonstrated** |
| 2 | Does the unified formulation beat additive or single-group models? | It beats every single group: +0.037 AUC over morphology alone [0.021, 0.057] on test, false positives per exam 0.14 vs 0.67, and every group contributes in ablation. It does **not** beat the additive model: +0.0003 [−0.001, 0.002]. | Beats single groups: **Supported but preliminary** (synthetic). Beats additive: **Not supported** |
| 3 | Do feature interactions add meaningful value? | The five pre-specified interactions add nothing. Some have unstable or reversed signs. Data-driven interactions add about +0.012 and are not noise (permutation AUC 0.49), but they are not interpretable and match a generic nonlinear model. | Pre-specified: **Not supported**. Nonlinearity matters: **Supported but preliminary** |
| 4 | Which evidence groups are useful? | Morphology (planarity), anatomy (surface alignment and conformity) and appearance are strong. Signal is weak alone but contributes. Context is weakest, but it is the best group against partial-volume mimics. | **Supported but preliminary** |
| 5 | Which features are redundant or unreliable? | Redundant: p_hess_sheet ≡ 1 − p_hess_tube; a_csurf ↔ a_abs_dist; the brief's E = elongation × planarity. Unreliable: thickness (+2–3 mm bias); Hessian sheet/tube across slice thickness (ICC −0.66); a_align (test–retest 0.76); the z-threshold mask at high SNR. | **Demonstrated** (synthetic) |
| 6 | Can it separate cSS-like patterns from mimics? | Mostly. AUC vs vessel_deep, microbleed, artifact and noise is ≥ 0.99. Surface vessels (0.97, FPR 4%) and partial-volume sheets (0.94, FPR 12%) remain the failure modes. | **Supported but preliminary** |
| 7 | Can it produce a reliable calibrated probability? | In-distribution yes: ECE 0.013, slope 1.03, no recalibration needed (Platt recommended). Under acquisition shift, no: slope 0.27–0.60. Under prevalence shift, the intercept is off by 1.1. | In-distribution: **Demonstrated (synthetic)**. Transportable: **Not supported** |
| 8 | Is one visible Percival Score defensible? | As a design, yes. It must be one number whose *label* depends on calibration and domain status, and it must be withheld on critical QC failure. A domain gate is required, and the gate here missed calibration-in-the-large. | **Supported but preliminary** |
| 9 | Major limitations? | See below. | — |
| 10 | Evidence needed before real MRI? | See below. | — |
| 11 | Should TAL be considered for integration? | Not in its current form. See the decision. | — |

## Major limitations

1. All results are synthetic, and the generator and the features were written by the same author. Simple features
   recover structure the generator put there, so absolute AUCs (around 0.98) are optimistic and say nothing about
   real cSS.
2. The candidate detector is a stand-in. Real candidate populations, mimic mixes and prevalence will differ, and P
   depends on all three.
3. Learned appearance was tested with a PCA surrogate, not a CNN, so the value of the CNN is **not yet testable**.
4. Results are candidate-level only. A study-level probability or score was not modelled.
5. The production Percival score was not reproduced as a comparator.
6. The linear-in-f_i form is the fragile part under acquisition shift.

## Evidence needed before real MRI evaluation (not yet testable)

- Candidate-level expert labels with provenance, including explicit mimic categories, and inter-rater agreement.
- The cohort manifest enforced (M-only, patient separation, held-out set locked), and institutional authorization.
- Per-site and per-protocol calibration plans. Site-held-out validation once more than one site exists.
- Reproducibility on real test–retest or multi-protocol scans for thickness, Hessian and alignment features.
- A study-level model developed and validated as a separate problem.

## Decision: **B. Revise**

The core idea is supported in synthetic data: combine evidence groups in one penalised probabilistic model, calibrate
it, show one score with a status-dependent label, and govern updates with gates. That combination clearly beats any
single domain and the fixed hand-weighted rule.

The specific TAL claim is not supported. That claim is that the unified evidence is best captured by hand-specified
products f_i f_j. The pre-specified interactions add nothing, and the linear form breaks under acquisition shift.

Required revisions before continuing:

1. **Interactions.** Drop the five pre-specified interactions. Replace them with smooth f_i, as a GAM with spline
   main effects, compared against a monotone-constrained boosting model.
2. **Features.** Remove the redundant ones (E, p_hess_tube, a_abs_dist). Replace thickness with a resolution-aware
   measure, or mark it unmeasurable below about 1 mm voxels. Make the mask threshold SNR-invariant.
3. **Calibration gate.** Add acquisition-domain and calibration-in-the-large checks to the presentation gate.
4. **Real-data readiness.** Then run the real-data readiness checklist above. Do not move to real MRI before it.

**Model TAL is not integrated into Percival.** Any future integration needs a separate review and explicit
authorization.

## Reproduction

```bash
cd experiments
python3 -m model_tal.synthetic_data.build        # data (fixed seeds; provenance JSON with SHA-256)
python3 -m pytest -q model_tal/tests             # TAL-01: 11 passed
python3 -m model_tal.benchmarks.run_benchmarks   # TAL-02..09: about 25 min on 4 cores
```

Environment: Python 3.11, numpy 2.5.3, scipy 1.18.1, scikit-learn 1.9.1, Linux container, 4 cores. The full run's
step timings are in `results/run_log.txt`, which is not committed.
