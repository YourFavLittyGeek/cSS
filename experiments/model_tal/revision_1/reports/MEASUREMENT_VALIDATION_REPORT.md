# Measurement validation (TAL-R3)

Code: `revision_1/measure_r1.py` and `revision_1/tests/test_r1_math.py` (9 tests passing). Results:
`results/r3_measurement.{json,csv}` and experiment record `R3-measurement`.

## 1. Framework

**Phantoms.** Five classes (cSS, surface vessel, deep vessel, microbleed, partial-volume sheet), 36 items each. Each
item is rendered with **identical geometry** under 8 acquisitions:

| Condition | Voxels (mm) | Extra blur | Noise |
|---|---|---|---|
| ref_a, ref_b (two noise draws = test–retest) | 1×1×1 | 0.2 mm | 0.05 |
| fine | 0.5×0.5×1 | 0.2 mm | 0.05 |
| slice2 | 0.5×0.5×2 | 0.2 mm | 0.05 |
| slice3 | 1×1×3 | 0.2 mm | 0.05 |
| blur1 | 1×1×1 | 1.0 mm | 0.05 |
| snr_hi | 1×1×1 | 0.2 mm | 0.015 |
| snr_lo | 1×1×1 | 0.2 mm | 0.12 |

Surface orientation relative to the slice axis is random and recorded.

**Statistics.** One-way ICC between paired conditions, plus accuracy against the known geometry for cSS.

**Admission rule.** Pre-registered:
- KEEP: test–retest ≥ 0.90 and slice3 ICC ≥ 0.75.
- RESTRICT: slice2 ICC ≥ 0.75 only.
- EXCLUDE: otherwise.

## 2. Declared deviation: a validity criterion

The first R3 run admitted both thickness features as KEEP or RESTRICT on reliability. Their ICCs were high only
because large structures dominate the variance. Against the truth they were invalid:

| Feature | cSS thickness bias | Note |
|---|---|---|
| rev-0 m_thickness | **+3.0 mm** | |
| rev-1 r_thick_n_mm | **+2.6 mm** | in the 17% of cSS judged resolvable |

**Reliability is not validity.** Before any model was fitted, I added this rule: a feature with a physical ground
truth must have |bias| < 1 mm, otherwise EXCLUDE(validity). It is applied identically to both revisions. This is a
post-hoc amendment and is labelled as one.

## 3. Mathematical results (derived and tested)

| Claim | Status |
|---|---|
| Deficit mass M0 is invariant under any normalised blur and under voxel averaging (block integration). | **[D]**, exact. Tested to 1e-6. |
| Under convolution with a PSF h, covariances add: Cov(d) = Cov(d0) + Cov(h). | **[D]**, exact for continuous blur (tested). |
| Voxelisation is not a convolution. The box term diag(Δ²/12) is Sheppard's grouping correction and holds only when the structure is wide relative to Δ. For an unresolved slab (2 mm on 3 mm voxels) the sampled variance falls below the Sheppard prediction and depends on phase. | **[D]** + tested. The PSF correction is only meaningful in the resolved regime. |
| Identifiability: when t ≪ PSF width, δ and t are not separately identifiable; only A = δ·t (from mass) is. | **[D]** + tested: equal-mass slabs with t = 1 and 2 mm are indistinguishable after a 3 mm box. |
| Laminar background removes CSF/GM/WM steps (residual < 0.03). | **[D]** + tested. |

## 4. The three rev-0 failures re-examined

### Thickness (+2–3 mm)

- **Explained, not fixed.** cSS thickness (0.8–2.2 mm) sits below the PSF width at these resolutions: voxel 1–3 mm, and
  a laminar-edge σ of about 1.2 mm. Thickness is **not identifiable** from magnitude images. That is a property of the
  measurement problem, not of the estimator.
- Both thickness features are excluded.
- The identifiable quantity is the mass A = δ·t. Its area-normalised estimator `r_An_mm` was unstable (ICC 0.42–0.58)
  because of its denominator, so it was excluded too. Total mass `r_mass_log` is kept.

### Hessian sheet/tube sign flip

- Confirmed again: p_hess_sheet ICC(1 mm vs 1×1×3) = **−0.65**.
- The replacement, `r_normal_compact` (the PSF-corrected normal variance relative to the in-surface width), gives
  **ICC 0.80** at 3 mm slices and 0.97 test–retest.
- It avoids second derivatives at a fixed scale, which are what cause the flip: their response depends on how the
  scale compares with the slice thickness.

### Leakage at high SNR (deep vessels; medians)

| Condition | rev-0 planarity | rev-0 log volume | rev-1 normal compactness | rev-1 log mass |
|---|---|---|---|---|
| reference | 0.17 | 4.27 | 6.95 | 3.85 |
| high SNR | **3.07** | **8.07** | 6.86 | 3.21 |

- The rev-0 mask (absolute z-threshold) grows along the cortex/WM interface.
- The rev-1 support (relative threshold on a laminar-referenced deficit) does not.
- **Fixed.** In classification, R1-feature models reach AUC 0.982 on `v1_highsnr`, against 0.83–0.89 for rev-0-feature
  models (Model comparison report).

## 5. A new failure introduced by revision 1

- **Noise fragility.** At noise 0.12, every R1 shape feature loses reproducibility: snr_lo ICC is between −0.56 and
  0.71, and only `r_csf_frac` reaches 0.71.
- **Cause:** both the relative support threshold and the moment tensor weight every voxel in the support. Noise inside
  the support enters the second moments with the square of the distance.
- **In classification:** R1v models fall to AUC 0.66 on `v1_lowsnr`.
- **Hypothesised remedy, not tested:** noise-weighted (Wiener-type) moments, or moments of a denoised deficit.

## 6. Other observations

- **Orientation:** A / true δt is 1.49, 1.41 and 1.31 for normal-to-slice angles of 0–30°, 30–60° and 60–90°, at
  1×1×3 mm. There is a mild dependence on orientation **[E]**.
- **Blur estimate:** σ_edge goes from 1.20 to 1.39 mm when blur increases by 1 mm (expected √(1.2² + 1²) ≈ 1.56 mm).
  It moves in the right direction but underestimates. Good enough as an OOD descriptor, not as a deconvolution
  parameter.
- **Length bias:** √(12λ) assumes a uniform profile. Soft-edged lesions give a −2.3 mm bias, but r = 0.92–0.94 with
  truth, so the feature is valid as a monotone predictor and not as an absolute measurement.

## 7. Final admissible sets

| Set | Features |
|---|---|
| **R0v** | s_contrast, s_min_z, s_hetero, s_multiscale, m_log_volume, m_length, m_width, m_log_elong, m_log_planarity, m_log_E, a_abs_dist, a_csurf, a_conform, a_signed_depth, p_grad, p_texture, c_bg_hetero, c_bg_gradient |
| **R1v** | r_mass_log, r_peak_def, r_len_mm, r_wid_mm, r_normal_compact, r_depth_mean, r_depth_sd, r_csf_frac, r_ring_lowfreq, r_tan_aniso, r_mass_persist |

- In R0v, the m_* shape terms are RESTRICT (≤ 2 mm slices) except m_log_volume.
- In R1v, r_tan_aniso and r_mass_persist are RESTRICT.
- The exact lists are in `r3_measurement.json` and `results/experiments/R4-*.json`.
