# Model TAL Revision 2: research plan (written before any Revision 2 data or results)

**Baseline:** commit `57b3fad` (end of Revision 1), on branch `claude/percival-model-tal-research-f9foke`. The local
`experimental/percival-model-tal` points to the same commit.

**Scope:** `experiments/model_tal/revision_2/` only. Rev-0 and rev-1 code is imported and never edited, and their
results are frozen. Revision 2 has no connection to Percival.

## 1. Central idea: evidence and reliability are different things

Each measurement i of candidate c is treated as a pair:

    (x_ic , u_ic)      x = observed value,  u = estimated measurement uncertainty of that value in THIS image

**The measurement model (hypothesis H-M):**

    x_ic = g_i(xi_ic ; A_c) + e_ic,    e_ic ~ D_i(0, s_i(xi_ic, A_c))

| Symbol | Meaning |
|---|---|
| xi | the latent acquisition-free quantity |
| A_c | the acquisition at the candidate: voxel size v, slice thickness, blur sigma_b, noise sigma_n |
| g_i | systematic acquisition distortion (bias) |
| s_i | heteroscedastic dispersion |

- Gaussian e is **not** assumed. Dispersion is estimated empirically: by noise re-sampling of the candidate's own image
  (per candidate), and by paired phantoms (per acquisition).
- Unreliable is **not** negative evidence. When u is large, the model must move towards the prediction it would make
  *without* that feature, not towards "not cSS".

## 2. Hypotheses and falsification criteria

| ID | Hypothesis | Falsified if |
|---|---|---|
| H1 | Per-candidate noise re-sampling (K re-extractions at the measured noise level) estimates the true test–retest SD of each feature. | The coverage of ±1.96 û intervals for a fresh re-acquisition lies outside [0.85, 0.99], or the Spearman correlation between û and the true SD is < 0.5. |
| H2 | **Physical harmonisation:** a label-free map x_ref ≈ h_i(x, Â), learned from *unlabelled geometric primitives* rendered under paired acquisitions, makes features comparable across acquisitions. | Cross-acquisition ICC of harmonised features is no better than of raw features, or transport AUC is not improved. |
| H3 | **Wiener-weighted deficit moments** (weights d²/(d² + σ²)) remove the R1 low-SNR failure. | ICC(ref vs noise 0.12) is no better than plain moments. |
| H4 | The laminar (depth-only) background is valid under varying cortical thickness. | Generator v3 (spatially varying cortex) produces spurious deficit mass in "noise" patches, or the local-window laminar variant is clearly better. |
| H5 | **Masking-trained missing pathways** (random feature masking during training, plus indicators) make "unreliable → missing" neutral rather than negative. | The mean predicted logit shifts by more than 0.3 when reliable features are masked at random (cSS and non-cSS separately). |
| H6 | An **acquisition-support gate** (distance of estimated acquisition descriptors to the calibration-verified acquisition set) detects calibration failure better than the R1 feature-space Mahalanobis gate. | Its sensitivity to miscalibrated conditions is not higher at equal specificity, on the independent gate-test challenge set. |
| H7 | A **dedicated examination-level model** beats max and noisy-OR aggregation on the independent generator. | No AUC or Brier advantage on v3_test exams. |
| H8 | Some model with acquisition reliability beats the R1 GAM under combined shifts. | None does under the selection rule (§5). |

## 3. Data (new and independent)

**Generator v3.** Written from scratch with no shared code. Contents:
- **Anatomy:** a Gaussian-random-field folded surface with **spatially varying cortical thickness** (1.5–4 mm).
- **cSS:** multifocal **beaded** deposits along sulci; patient-level status with spatial clustering of foci across the
  hemisphere.
- **Vessels:** beaded and tortuous.
- **New mimics:**
  - Gibbs ringing bands at the pial interface (a *sheet-like* artifact);
  - sulcal-fundus dark anatomy ("normal structure");
  - microbleed clusters;
  - venous-sinus edge.
- **Acquisition effects:**
  - k-space truncation (Gibbs);
  - motion ghosting;
  - anisotropic PSF;
  - voxel grids **not seen before** (0.6, 0.9 and 2.7 mm);
  - Rician + ghost noise.
- **Examinations:** 40% of examinations are cSS-positive with 1–5 spatially clustered foci. Mimic burden is
  independent of status. Low SNR adds spurious candidates, a deliberate confounder.

**Sets.**
- `v3_dev` (training for reverse transport and the examination model).
- `v3_test` (independent test).
- `v3_gate_dev`: acquisition combinations used to *develop* the gate.
- `v3_gate_test`: **different** combinations and an unseen generator setting. It is used **only** once the gate is
  frozen.
- v1 and v2 sets are rebuilt with rev-2 features. The v1 seeds are the same as rev 0 and rev 1, so rev-0 columns must
  reproduce exactly.

**Primitive phantoms (unlabelled)** for reliability and harmonisation: random slabs, tubes and blobs, each geometry
rendered under multiple acquisitions. **No cSS / mimic labels are used.**

## 4. Model architectures (all GAM-based unless stated; candidate level)

| ID | Formulation |
|---|---|
| A | R1 GAM on validated features (`COMBv` plus the validated R2 features): eta = b0 + Σ s_i(z_i) + Σ m_i 1[miss_i] |
| A0 | R1 reference models, unchanged: R0:linear (TAL additive), R0v:GAM, R0v:boost_d3 |
| B1 | Reliability-weighted inputs (naive, the baseline to beat): z_i ← r_i z_i, with r_i = 1/(1 + û_i²/σ²_pop,i) |
| B2 | **Regression calibration** (measurement-error correction): z_i ← E[ξ\|x] = μ_i + λ_ic (x_ic − μ_i), with λ_ic = σ²_ξ,i / (σ²_ξ,i + û²_ic) |
| B3 | **Reliability-gated with masking training:** features with û_ic/σ_pop,i > τ are set to missing. Training randomly masks features (p = 0.15). τ = 0.5, fixed a priori (noise SD half of the population SD, i.e. reliability ≈ 0.8). |
| C1 | **Physical harmonisation:** GAM on h_i(x_i, Â), with h learned from unlabelled primitive phantoms |
| C2 | Varying-coefficient GAM: s_i(z_i) + Σ_k s_ik(z_i)·a_k with acquisition descriptors a (the shortcut-risk comparator) |
| D | **Uncertainty-integrated prediction:** P = E_{x̃ ~ N(x, û²)}[σ(η_A(x̃))], by Monte Carlo (32 draws) |
| E | Constrained boosting: depth 2, strong L2, min leaf 40 |
| F | Hybrid of whichever of B and C components pass individually (defined after R2-04, before R2-11) |

## 5. Pre-registered selection rule (candidate level)

1. **Admissible:** uses only features that passed R2-01 measurement validation (§6). Models trained on v1_dev.
2. **Endpoints:**

   | Endpoint | Definition |
   |---|---|
   | T (transport) | mean AUC on v2_test and v3_test |
   | W (worst-case robustness) | **minimum** AUC over all acquisition-challenge sets (v1 shifts, v2 shifts, v3_gate_test conditions) |
   | K (in-domain calibration) | v1_test: \|slope − 1\| < 0.15 and \|CITL\| < 0.2 |
   | P (post-audit calibration) | after a simulated site audit of n = 200 labelled candidates per condition, median \|CITL\| < 0.2 across conditions |

3. **Eligible:** within 0.01 of the best admissible model on T **and** on W, and meeting K and P.
4. **Winner:** the simplest eligible model. Complexity order: A < B1 < B2 < B3 < C1 < C2 < D < E < F.
5. **No eligible model → no winner.** No fallback rule will be introduced. Any later analysis will be labelled
   exploratory.

## 6. Pre-registered measurement admission (R2-01)

The rule is inherited from R1, with the validity amendment:
- **KEEP:** test–retest ICC ≥ 0.90 and ICC(1 mm iso vs 1×1×3) ≥ 0.75, with |bias| < 1 mm against truth where ground
  truth exists.
- **RESTRICT:** passes at ≤ 2 mm slices only.
- **EXCLUDE:** otherwise.

New tag: **NOISE-ROBUST** if ICC(ref vs noise 0.12) ≥ 0.5. It is informative only and does not change admission.

## 7. Pre-registered gate (R2-08)

The thresholds are fixed here, from their meaning.

| State | Rule |
|---|---|
| **State 3 (withheld)** | Critical QC failure, or estimated slice thickness > 2 mm while any RESTRICT feature is used, or > 50% of the model's features unreliable or missing. |
| **State 2 (evidence score)** | Any of: (a) acquisition-support distance > the 99th percentile of the distance within the calibration-verified acquisition set (1% false alarm by construction); (b) any feature with û_ic/σ_pop > 0.5 (reliability < 0.8); (c) no site audit on record. |
| **State 1 (calibrated probability)** | Otherwise. |

**Gate detection metrics** (for each challenge condition):
- *miscalibrated* (truth) = |CITL| > 0.2 or slope outside [0.8, 1.25] on that condition without audit;
- **sensitivity** = fraction of candidates in miscalibrated conditions that are not shown in State 1;
- **specificity** = fraction of candidates in well-calibrated conditions shown in State 1 (before the audit requirement).

## 8. Examination-level (R2-07)

Compared models, with truth = "the examination contains ≥ 1 cSS lesion":
- (i) max p;
- (ii) noisy-OR;
- (iii) **latent-class mixture:** Z ∈ {0, 1}; given Z = 0 every candidate logit ~ f0; given Z = 1 each candidate is cSS
  with probability π1 (logit ~ g1), else ~ f0. Densities are KDEs fitted on cross-fitted dev logits, and π1 and the
  prior come from EM;
- (iv) a **dedicated examination GAM** on:
  - the count of candidates;
  - the top-3 cross-fitted logits;
  - the expected count Σp;
  - spatial clustering of the top candidates (mean pairwise distance);
  - examination noise level;
  - mean candidate uncertainty.

Candidate logits fed to (iii) and (iv) are **cross-fitted**, so no candidate model ever sees its own examination.
Examination-level and candidate-level results are reported separately.
