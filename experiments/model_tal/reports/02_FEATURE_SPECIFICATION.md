# Report 2: Feature specification and measurement (TAL-02, TAL-03)

Sources: `feature_engineering/features.py`, `results/tal03_features.json`, `results/tal02_measurement.json`,
`results/feature_spearman.csv`.

## General rules

**Input.** One SWI/T2*-like magnitude volume, as a 3-D patch of about 32 mm around the candidate. Geometry uses voxel
index × spacing in mm, so anisotropic voxels are handled explicitly. Gaussian scales are given in mm and converted per
axis.

**Candidate mask.** This step stands in for the upstream detector.
1. Local darkness is z = (I − G_5mm(I)) / robust high-pass noise.
2. Seed voxels have z < −3.0. The region grows into voxels with z < −1.8.
3. The candidate is the component closest to the patch centre, provided that distance is ≤ 5 mm.

**Status of each value.** Every value is one of: `measured`, `missing` (for example, no far shell),
`unreliable` (the mask touches the patch edge, which makes length unreliable; or thickness is ≤ 1.5 × the smallest
voxel), or `failed_qc` (no surface or segmentation). NaN is never replaced by 0 without a status.

**QC policy.** `failed_qc` in the anatomy group withholds the score. On the test set this was 33 of 880 candidates,
and every one of them was a simulated segmentation failure.

## Features

| Group | Feature | Definition | Units | Univariate AUC (dev) |
|---|---|---|---|---|
| Signal | s_contrast | (I_b − I_c)/\|I_b\|; I_b = mean of the 2–5 mm shell | – | 0.60 |
| | s_min_z | 5th percentile of z in the mask | z | low |
| | s_hetero | sd(I_c)/\|I_b\| | – | |
| | s_multiscale | contrast vs the 8–12 mm shell ÷ s_contrast | – | |
| Morphology | m_log_volume | log(n_vox × voxel volume) | log mm³ | |
| | m_length, m_width, m_thickness | extents along PCA axes (mm) + one voxel | mm | width 0.68 |
| | m_log_elong | log λ1/λ2 | – | |
| | m_log_planarity | log λ2/λ3 (sheet ≫ 0, tube ≈ 0) | – | **0.84** |
| | m_log_E | log λmax/λmin (the brief's E) | – | |
| Anatomy | a_abs_dist | \|median signed distance to the pial surface\| | mm | |
| | a_csurf | exp(−d²/2σ²), σ = 1.5 mm | – | |
| | a_conform | fraction of voxels within 1.5 mm of the surface | – | **0.81** |
| | a_align | \|n_surface · e_thinnest\|: 1 means the sheet lies in the surface | – | **0.90** |
| | a_signed_depth | median signed distance (+ CSF side) | mm | |
| Appearance | p_grad | mean gradient on the 0–1.5 mm boundary / I_b | 1/mm | |
| | p_texture | sd of the 2–5 mm shell / I_b | – | |
| | p_hess_sheet, p_hess_tube | Hessian (σ = 1 mm) eigenvalue ratios at the dark core | – | 0.82 / 0.18 |
| | p_emb_0..2 | PCA (fitted on training data only) of the rotation-invariant radial profile: a **surrogate** for learned / CNN features | – | |
| Context | c_bg_hetero | sd/mean of the 5–12 mm ring | – | 0.50 |
| | c_neighbor_dark | fraction of the ring with z < −2 | – | |
| | c_noise | noise / I_b | – | |
| | c_bg_gradient | gradient of G_4mm(I) in the ring / I_b | 1/mm | |

## Redundancy

These pairs have |Spearman| ≥ 0.7:

| Pair | ρ | Meaning |
|---|---|---|
| p_hess_sheet, p_hess_tube | −1.00 | **Algebraically identical** (sheet = 1 − tube). Drop one. |
| a_abs_dist, a_csurf | −1.00 | Monotone transform of each other. In a linear model they carry the same rank information. |
| a_abs_dist / a_csurf vs a_conform | 0.88 | Strongly overlapping. |
| m_log_elong, m_log_E, m_log_planarity | — | Linearly dependent: log E = log elong + log planarity. VIF 395 / 549 / 154. |
| s_contrast vs p_grad, s_hetero, s_min_z | 0.77–0.88 | Overlapping. |
| p_texture, c_bg_hetero | 0.85 | Overlapping. |
| m_log_volume, m_width | 0.83 | Overlapping. |

So the brief's E feature is redundant once elongation and planarity are both included. The "context" and "appearance"
texture features also measure much the same thing. L2 penalisation keeps the predictions stable despite this, but
**individual coefficients and interaction weights cannot be interpreted** when this much collinearity is present.

## Measurement accuracy, cSS phantoms with known geometry

The table compares measured geometry against the known geometry, n = 40–80 per spacing.

| Spacing (mm) | Length bias | r(length) | Width bias | r(width) | Thickness bias |
|---|---|---|---|---|---|
| 0.5×0.5×1 | +1.5 | 0.996 | +1.6 | 0.98 | +2.3 |
| 1×1×1 | +1.3 | 0.91 | +2.1 | 0.97 | +2.6 |
| 0.5×0.5×2 | +1.2 | 0.94 | +1.6 | 0.98 | +2.5 |
| 1×1×3 | −0.4 | **0.52** | +1.7 | **0.56** | +2.8 |

- **Thickness is not measurable at these resolutions.** True thickness is 0.8–2 mm, and the bias is +2.3 to +2.8 mm
  from blur, partial volume and the region-growing threshold. Any "cSS thickness" claim at 1 mm or coarser is
  unsupported.
- Length and width are accurate up to 2 mm slices. They break down at 3 mm slices.

## Repeatability and reproducibility

- **Test–retest, same geometry with new noise:** ICC ≥ 0.96 for every feature except a_align (0.76) and
  c_neighbor_dark (0.84).
- **Acquisition reproducibility, 1 mm isotropic vs 1×1×3 mm:**
  - Anatomy features (ICC 0.88–0.93) and c_bg_hetero (0.97) are robust.
  - Morphology features drop to 0.5–0.77.
  - p_hess_sheet / p_hess_tube **reverse sign (ICC −0.66)**: the Hessian sheet/tube signature depends on slice
    thickness.
  - c_noise and c_neighbor_dark are also not reproducible.

## Findings

| ID | Finding | Status |
|---|---|---|
| F-02-1 | Thickness is biased by +2–3 mm at clinical resolutions. | Demonstrated (synthetic) |
| F-02-2 | Hessian sheet/tube features are not reproducible across slice thickness. | Demonstrated (synthetic) |
| F-02-3 | At SNR above the training range (noise 0.02), deep-vessel masks leak along the cortex/WM interface and become sheet-like (planarity ~1.8 vs ~0.15). The z-threshold segmentation is SNR-dependent. | Demonstrated (synthetic) |
| F-02-4 | E, elongation and planarity are linearly dependent; a_csurf and a_abs_dist carry the same rank information. | Demonstrated |
| F-02-5 | Signal contrast alone is weak (AUC 0.60) because darkness is shared by almost all mimics. | Supported, preliminary |
