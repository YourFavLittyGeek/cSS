# New feature discovery report (Revision 2 features)

Each feature was assessed on the 14 items requested.

**Common items:**
- **Leakage:** none. Features are computed per candidate from the image and the surface only. No labels are used, and
  harmonisation is fitted on unlabelled primitives.
- **Implementation:** `features_r2.py`.
- **Tests:** `tests/test_r2.py`.

## Summary table

| feature | definition | physical rationale | expected direction (cSS) | v1 ICC verdict | v3 verdict | noise-robust | harm. R² raw | status |
|---|---|---|---|---|---|---|---|---|
| wr_mass_log | log Σ w·d·voxel volume | total hemosiderin deficit; PSF-conserved | ↑ | KEEP | RESTRICT | yes | 0.94 | admitted; **confounded by thickness (H4)** |
| wr_len_mm | Wiener-weighted 2nd moment along the surface | cSS is tangentially extended | ↑ | KEEP | KEEP | yes | 0.93 | admitted |
| wr_wid_mm | Wiener-weighted minor tangential extent | | ↑ (vs vessel) | KEEP | RESTRICT | yes | 0.94 | admitted |
| wr_normal_compact | normal extent relative to tangential extent | sheet-like layer | ↑ | KEEP | EXCLUDE | yes | 0.94 | admitted (v1 rule); fails on v3 |
| wr_depth_mean | weighted mean signed surface depth | cSS lies on the pial surface | near 0 | KEEP | KEEP | yes | 0.75 | admitted |
| wr_csf_frac | mass fraction on the CSF side | superficial location | ↑ | KEEP | KEEP | yes | 0.91 | admitted |
| ll_mass_log | mass under a local laminar background | thickness tolerance | ↑ | KEEP | RESTRICT | yes | 0.95 | admitted; **did not remove H4** |
| st_sheet / st_tube / st_align | structure-tensor eigen-ratios (σ 0.7 mm, ρ 2 mm) | sheet vs tube geometry | sheet ↑, tube ↓ | EXCLUDE | RESTRICT / EXCLUDE | yes | 0.64 / 0.37 / 0.70 | **excluded** (test–retest < 0.90 or cross-resolution failure) |

## Remaining items per feature

- **Failure modes:**
  - Thickness-varying cortex (all mass features).
  - Coarse slices for wr_normal_compact. The normal extent is unresolved when slices exceed the cortical depth.
  - Structure tensor: integration scale ρ is comparable to the lesion size, so the result is unstable.
- **Mimics:** see MIMIC_AND_DISTRIBUTION_SHIFT. Sinus-edge and fundus mimics carry superficial deficit mass.
- **Correlation with existing features:** wr_* correlates with the corresponding r_* by construction (same field,
  different weights). The gain is reliability, not new information.
- **Incremental value:** A_gam_validated, which includes wr_*, is not significantly better than the Revision 1 GAM on T
  (0.939 vs 0.940).
- **Recommendation:**
  - Keep wr_len, wr_depth and wr_csf.
  - Keep wr_mass and ll_mass only with RESTRICT, and with a documented thickness confound.
  - Drop the structure tensor.
