# Model TAL Revision 1: research plan

**Baseline.** Branch `claude/percival-model-tal-research-f9foke`, which is the same as the local
`experimental/percival-model-tal`. Revision 1 starts at commit `ea7582f`, the end of revision 0.

**Scope.** All work is in `experiments/model_tal/revision_1/`. Revision-0 code is imported and never edited. Revision-0
reports, results and the registry are unchanged and are treated as historical evidence. Nothing touches Percival.

**Reproducibility check.** The v1 datasets were rebuilt with the revision-0 seeds. All 3,299 dev candidates, and every
revision-0 feature column, are **bit-identical** to `results/data/dev.csv`.

## 1. Starting point (revision-0 findings this plan responds to)

| Rev-0 finding | Research question |
|---|---|
| The five pre-specified interactions added nothing. | Is a smooth additive response sufficient, or are there reproducible interactions of *some* kind? |
| Thickness was over-estimated by +2–3 mm. | Is thickness *measurable at all* at clinical resolution? |
| The Hessian sheet/tube features flipped sign between 1 mm and 3 mm slices. | Can a sheet/tube description be built that is invariant to the point-spread function (PSF)? |
| Deep-vessel masks leaked along the cortex/WM interface at high SNR. | Can the local background model remove tissue (laminar) contrast? |
| Calibration broke under acquisition shift. | What score gate is defensible? |
| All evidence came from one generator, written by the same author as the features. | Do the gains survive a generator written independently? |

## 2. Lines of mathematical investigation

| ID | Formulation | Why it fits the MRI problem | Falsified if |
|---|---|---|---|
| M-A | **Conservation-law measurement.** A deficit field is defined against a laminar background. Its mass and PSF-corrected moments become the geometry. | Blur and voxel averaging are convolutions. Convolution preserves mass, and second moments add under it. So the geometry is invariant by derivation, not by tuning. | Cross-resolution ICC is no better than for the rev-0 threshold features (R3). |
| M-B | **Smooth additive model (GAM)**, η = b0 + Σ s_i(z_i) | Physical features rarely act linearly. They saturate or have optimal ranges, for example thickness. | GAM is no better than linear, or worse under transport. |
| M-C | **Additive versus interacting trees** (boosting depth 1 vs depth 3) | Isolates interaction value from nonlinearity: depth 1 is still additive. | Depth 3 − depth 1 ≈ 0 on independent data. |
| M-D | **Stability-selected interactions** in a GAM | Interactions are tested from data, without assuming the theory's pairs. | Selected pairs are unstable across folds or don't transport. |
| M-E | **Mixture-of-negatives softmax**: multinomial GAM over the mimic classes, P(cSS) taken from the softmax | Negatives are physically distinct populations. A binary model averages them away. | No calibration or transport gain over the binary GAM. |
| M-F | **Probabilistic uncertainty**: measurement statuses, a bootstrap ensemble for logit SD, OOD distance | A score should know when it does not know. | Ensemble SD or OOD distance does not identify the shifted or miscalibrated cases. |
| M-G | **Prior-shift correction**: logit p′ = logit p + logit π′ − logit π | Prevalence differs between sites. The correction follows exactly from Bayes' rule when P(x\|y) is unchanged. | It fails on the low-prevalence set, which would mean P(x\|y) also changed. |
| M-H | **Hybrid**: rev-0 and rev-1 feature families combined | Different measurement principles may fail in different conditions. | The combined model is not better than the better single family. |

Other approaches were considered but not run, for compute or justification reasons. They are discussed in the
discovery report:
- persistent homology beyond β0 level-sets;
- graph models of candidate networks (need whole-brain candidate sets);
- full Bayesian hierarchical models;
- constrained neural networks (no image-level training data with sufficient variation).

## 3. Datasets

| Dataset | Generator | Patients | Purpose |
|---|---|---|---|
| v1_dev | v1 (rev-0 seeds) | 300 | The **only** training data for the primary comparison |
| v1_test | v1 | 100 | Independent test |
| v1_thick / lowsnr / blurred / artifact / lowprev | v1 | 60 each | Acquisition and prevalence shift (same as rev 0) |
| v1_highsnr | v1 | 60 | New: noise 0.012–0.022, the regime of the rev-0 leakage failure |
| v1_batch2, v1_approval | v1 | 150 / 100 | Adaptive learning only |
| v2_dev | **v2 (independent code)** | 220 | Reverse-transport training, and the transport gate in R9 |
| v2_test / v2_thick (0.8×0.8×2.4) / v2_lowsnr | v2 | 100 / 60 / 60 | **Independent generator** tests |

Generator v2 differs from v1 in surface geometry, the cSS pattern (tram-track along a sulcal cleft), the vessel model
(tortuous), mimic classes (calcification, dural plate, dipole artifact, ambiguous), the noise model (4-coil non-central
chi with a g-factor map), the intensity model, voxel grids and prevalence (12%).

## 4. Validation rules

- **Training:** v1_dev only. Use patient-grouped 5-fold outer CV and 3-fold inner CV for C. Normalisation, imputation,
  pair selection, calibration and operating thresholds are all fitted inside the training partitions.
- **Tests:** no test set influences development. v2 sets are used only for evaluation. The exception is v2_dev, which
  is used only in the reverse experiment and the R9 transport gate.
- **Reporting levels:** candidate-level and examination-level results are reported separately. The examination-level
  aggregators are max p, noisy-OR and Σp.

## 5. Pre-registered measurement admission rule (R3, decided before any modelling)

- **KEEP:** test–retest ICC ≥ 0.90 **and** ICC(1 mm iso vs 1×1×3 mm) ≥ 0.75.
- **RESTRICT:** test–retest ≥ 0.90 and ICC(1 mm iso vs 0.5×0.5×2 mm) ≥ 0.75. Usable only up to 2 mm slices.
- **EXCLUDE:** otherwise. Only KEEP and RESTRICT features may enter a candidate winner.

The ICC bands follow Koo & Li (2016): 0.75 = "good" and 0.90 = "excellent".

## 6. Pre-registered model selection rule (R4)

1. **Admissible models** use only validated features (feature sets `R0v`, `R1v`, `COMBv`).
2. **Primary endpoints:**
   - *transport AUC* = mean AUC over v2_test, v2_thick and v2_lowsnr;
   - *shift AUC* = mean AUC over the six v1 shift sets.
3. **Eligible:** within 0.01 of the best admissible model on both endpoints, and in-domain (v1_test) calibration slope
   with |slope − 1| < 0.15 and |calibration-in-the-large| < 0.2. These are the "weak calibration" criteria of
   Van Calster et al. 2019, with the tolerance set to the bootstrap variability seen in rev 0.
4. **Winner:** the *simplest* eligible model. The complexity order is: linear < GAM < mimic-softmax < boosting
   depth 1 < GAM + pairs < boosting depth 3 < forest.

AUC alone never decides. The 0.01 tolerance is about the half-width of the rev-0 cluster-bootstrap CIs.
