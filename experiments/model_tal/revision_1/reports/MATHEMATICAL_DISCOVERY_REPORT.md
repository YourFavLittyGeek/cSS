# Mathematical discovery report (TAL-R1)

**Evidence labels:** **[D]** derived, **[E]** empirically observed (synthetic), **[S]** supported by synthetic
experiments across generators, **[H]** hypothesised, **[N]** not yet testable.

## 1. The original equation, re-examined

    eta(x) = b0 + sum_i b_i f_i(x_i) + sum_{i<j} g_ij f_i(x_i) f_j(x_j)

The equation has three components. This revision tested each one separately.

| Component | Finding |
|---|---|
| (a) the f_i are **fixed** (robust z-scores) | Replacing them with **learned smooth functions s_i** reproducibly improves discrimination, both in-generator and on the independent generator. **[S]** |
| (b) the **product** interactions f_i f_j | Stability-selected products were neutral in-generator and **catastrophic on the independent generator** (ΔAUC −0.24 on v2_test). **[S]** Bounded interactions, as tree splits, were mildly positive everywhere (+0.008 to +0.037). **[E]** |
| (c) the **features** themselves | Several were invalid as measurements (thickness, Hessian, alignment). Removing them is required for scientific validity. On one generator it costs some discrimination: the transport AUC of the GAM with all R0 features was 0.976, versus 0.964 with only validated features. **[E]** |

## 2. Formulations investigated

### F1: Conservation-law measurement model (new). Status: [D] derivations hold, [E] mixed in classification.

The background model is

    I(p) = T(s(p)) b(p) [1 - d0 * h (p)] + noise

Each symbol means:
- s(p) is the signed distance to the pial surface (mm);
- T(s) is the laminar tissue profile, estimated as the per-depth median;
- b(p) is the slowly varying bias;
- d0(p) ≥ 0 is the true fractional signal loss;
- h is the scanner PSF, a normalised kernel equal to the blur convolved with the voxel box.

The observable deficit is d = 1 − I/(T b) ≈ h * d0.

| Quantity | Result | Status |
|---|---|---|
| Mass M0 = ∫ d dV = ∫ d0 dV | Invariant to PSF and voxel size | **[D]**, exact (tested to 1e-6) |
| Covariance under blur | C(d) = C(d0) + C(h) | **[D]**, exact for continuous blur |
| Covariance under voxelisation | Sheppard term Δ²/12, valid only in the resolved regime; otherwise depends on phase | **[D]** + test |
| Deconvolved geometry C0 = C − Σ_h | Length r = 0.92–0.94 with truth; width r = 0.98 | **[E]** |
| Identifiability | When t ≪ PSF width, only A = δ·t is identifiable. Thickness (and the old E ratio built on it) is not measurable from magnitude images at ≥ 1 mm. | **[D]** |

**Why this suits MRI.** Partial volume and blur are linear operators. Conserved functionals of the deficit field are
the only geometry descriptors that are provably independent of them.

**Falsification test.** Do the moment features reproduce better across acquisitions than threshold features?

- Yes for mass (ICC 0.95–0.99) and normal compactness (0.80 at 3 mm slices, versus −0.65 for the Hessian).
- No at low SNR: noise enters the second moments weighted by the squared distance.

### F2: Smooth additive model (GAM). Status: [S] reproducible improvement.

    eta(x) = b0 + sum_i s_i(z_i) + sum_i m_i 1[x_i not measured]

Each symbol means:
- z_i = clip((x_i − median_i) / IQR_i, ±5), fitted on training data;
- s_i(z) = Σ_k β_ik B_k(z), a cubic B-spline with 5 quantile-placed interior knots and linear extrapolation;
- L2 penalty λ Σ β², with λ = 1/C chosen by inner patient-grouped CV;
- m_i is the missing or unreliable indicator coefficient.

Versus the rev-0 linear additive model (same candidates, paired cluster bootstrap):

| Model | v1_test | v2_test | v2_thick | v1_lowsnr | v1_highsnr |
|---|---|---|---|---|---|
| R0v:GAM | +0.008 [0.001, 0.016] | **+0.025 [0.008, 0.046]** | **+0.061 [0.033, 0.099]** | +0.083 [0.030, 0.147] | +0.059 [0.008, 0.113] |

**Why this suits MRI.** Signal and shape features have optima and saturation: a vessel can be "too dark", and a
lesion "too large" for cSS. A linear term cannot represent a bounded optimum.

**Falsification test.** No improvement on the independent generator. That test passed.

### F3: Additive versus interacting trees. Status: [E]

- Boosting depth 1 (additive step functions) against depth 3: depth 3 − depth 1 = +0.012 (v1_test), +0.008 (v2_test),
  +0.037 (v1_lowsnr), +0.011 (v1_thick), +0.019 (v2_thick).
- Bounded, local interactions add a small, consistent amount.
- Depth-1 boosting was worse than the spline GAM (transport 0.943 vs 0.964). Step functions extrapolate flatly but
  coarsely.

### F4: Stability-selected product interactions. Status: [S] **falsified**

    eta = GAM(x) + sum_{(i,j) in S} g_ij z_i z_j

S is chosen by L1 stability selection: 12 patient bootstraps, selection frequency ≥ 0.8, inside training folds only.
- 26 of 171 pairs were selected. Fold-to-fold Jaccard was 0.74, so the selection is fairly stable within the
  generator.
- dev OOF: +0.000. v1_test: +0.003.
- **v2_test: −0.240 [−0.304, −0.185]; v2_thick: −0.147.**

**Mechanism [H].** Products of standardised features are unbounded. When a covariate moves outside the training
range, a product term extrapolates quadratically. Stability within one generator does not imply transport.

**Conclusion.** Explicit product interactions should not be used. The original TAL γ_ij term is rejected a second
time, and this time on stronger grounds.

### F5: Mixture-of-negatives softmax (new). Status: [E] best discrimination, **poor calibration**.

    P(class = k | x) = exp(eta_k) / sum_j exp(eta_j),   eta_k = a_k + sum_i s_ik(z_i)
    P(cSS | x) = P(class = cSS | x)

- The mimic labels the binary model discards are used as K separate negative populations.
- Results: best transport AUC (0.977) and best v1_lowsnr AUC (0.938).
- But it is over-confident (v1_test slope 1.20) and slow (about 9× the GAM's fit time).
- **Interpretation [H]:** separating the negative populations sharpens the decision boundary, but the softmax
  normalisation pushes P(cSS) towards 0 or 1.
- **Not selected** under the pre-registered calibration criterion. It is worth testing with post-hoc temperature
  scaling: that is one parameter, fitted on OOF data.

### F6: Probabilistic uncertainty. Status: [E] weak

- **Patient-bootstrap ensemble** (15 refits): the per-candidate logit SD correlates only weakly with absolute error
  (Spearman 0.14–0.36).
- **Mahalanobis OOD distance** at the 99th percentile of training: it flags 69% of high-SNR, 36% of low-SNR, 34% of
  v2 and 27% of v2_thick candidates, but only 2% of blurred candidates. The blurred set is miscalibrated
  (calibration-in-the-large +1.35), so OOD distance misses blur.
- **Measurement statuses** (unreliable → indicator) are implemented. Their benefit is not separable from the feature
  changes.

### F7: Prior-shift correction. Status: [D] exact; [E] partial

    logit P' = logit P + logit(pi') - logit(pi)

- On v1_lowprev, calibration-in-the-large improves from −0.88 to +0.36. It does not reach 0, because the
  low-prevalence set also changes the mimic mix, so P(x|y = 0) shifts too.
- The correction needs the deployment prevalence, which is unknown at a new site.

### F8: Hybrid (rev-0 + rev-1 features). Status: [E]

- COMBv:GAM has the best v1_test AUC (0.992) and the best reverse transport. Trained on v2 and tested on v1 it reaches
  0.918, against 0.899 for R0v:boost_d3 and 0.902 for R0:linear.
- Forward transport is lower than R0v GAM (0.945 vs 0.964).
- It trades high-SNR robustness (0.949 vs 0.887) against low-SNR robustness (0.820 vs 0.897).
- The two feature families fail in opposite SNR regimes. **[E]**

## 3. Approaches considered and not run

| Approach | Reason |
|---|---|
| Persistent homology beyond multi-level β0 | β0 was already not reproducible (ICC < 0.75). Higher-dimensional persistence on 3 mm grids is dominated by voxelisation. **[N]** |
| Graph models of candidate networks (vessel trees, sulcal adjacency) | Need whole-hemisphere candidate sets and parcellation, not 32 mm patches. This is the right formulation for the *examination-level* problem. **[N]** |
| Bayesian hierarchical (patient/site random effects) | For a new patient, the random intercept integrates out to the marginal model. The value is at site level and needs multi-site data. **[N]** |
| Constrained neural networks on patches | Synthetic patches would teach generator artefacts. This needs real expert-labelled data. **[N]** |
| Wiener-weighted moments (noise-robust F1) | Hypothesised remedy for the low-SNR failure of F1. Not run. **[H]** |

## 4. Proposed formulation (the "R1 equation")

    eta(x) = b0 + sum_{i in V} s_i(z_i) + sum_{i in V} m_i 1[x_i not measured]
    P(Y=1 | x, site) = sigma(a_site + c_site * eta(x))          (site-level recalibration, see calibration report)

- V is the measurement-validated feature set, the output of R3.
- s_i are penalised cubic splines.
- There are no product interactions.
- (a_site, c_site) are estimated from an expert-labelled local calibration sample, and are required before the output
  may be called a probability.

This is not a new learning algorithm. It is a GAM. The discovery is negative and structural:
- the relationship is smooth and additive to first order;
- explicit products are harmful under transport;
- measurement validity, not model complexity, decides robustness;
- calibration does not transport without local data.
