# New feature catalog (TAL-R2)

Code: `revision_1/features_r1.py`. Measurement evidence: `results/r3_measurement.json`. The verdicts use the rule in
`REVISION_1_RESEARCH_PLAN.md` §5, plus the declared validity criterion (`MEASUREMENT_VALIDATION_REPORT.md` §2).

**Evidence labels:** **[D]** mathematically derived, **[E]** empirically observed (synthetic), **[H]** hypothesised,
**[N]** not yet testable.

## Shared machinery (all R1 features)

**Laminar deficit field** **[D]**
- d(p) = 1 − I(p) / (T(s(p))·b(p)).
- T(s) is the per-depth-bin median of intensity, with s the signed distance to the pial surface (0.5 mm bins, ±12 mm).
- b(p) is a slowly varying bias, estimated by normalised Gaussian convolution (8 mm) of I/T. Dark outliers are excluded
  iteratively.
- **Requires:** the magnitude image and the pial signed-distance map (segmentation).
- **Cost:** O(N log N) for the sort, plus three Gaussian filters.
- If no surface is available, a 5 mm Gaussian background is used instead, and every surface-dependent feature is
  marked `failed_qc`.

**Seed and support**
- The seed is the maximum of the 1 mm-smoothed deficit within 6 mm of the candidate centre. Detection requires a peak
  above max(4 σ_noise, 0.04).
- The support is the connected region where the smoothed deficit exceeds **0.25 × peak**, inside a 12 mm window. This
  relative threshold scales with contrast, so it does not drift with SNR the way an absolute z-threshold does.
- The moments are computed on the support dilated by one voxel.

**Noise:** 1.4826 × MAD of the high-pass deficit.

## Features

Below, M0 is the deficit mass, C is the deficit-weighted covariance, Σ_h is the PSF covariance (Sheppard box term plus
the blur estimated from the laminar edge), C0 = C − Σ_h, n is the surface normal at the centroid, and λ are eigenvalues.

| # | Name | Rationale | Definition | Units | Expected (cSS / mimics) | Verdict | Key evidence |
|---|---|---|---|---|---|---|---|
| 1 | `r_mass_log` | Total iron-related signal loss. | log(Σ max(d,0)·V_vox) | log mm³ | moderate / large (microbleed, artifact), small (PV) | **KEEP** | ICC 0.99 test–retest, 0.95 at 3 mm slices, 0.99 under blur. **[D]** invariant under PSF. **[E]** confirmed. |
| 2 | `r_peak_def` | Peak darkening. | max of the 1 mm-smoothed d | fraction | — | **KEEP** | Test–retest ≥ 0.9. Depends on blur (not mass-conserving). **[E]** |
| 3 | `r_An_mm` | Identifiable "deficit thickness" A = δ·t. | M0 / (12√(λt1·λt2)) | mm | cSS 0.3–1.7; PV 0.07–0.5 | **EXCLUDE** | Numerator invariant **[D]**. Denominator (a ratio of small eigenvalues) unstable: ICC 0.42–0.58. Biased ×1.4. **[E]** |
| 4 | `r_mass_frac_core` | How concentrated the mass is. | mass in core / total | – | — | **EXCLUDE** | Poor reproducibility **[E]** |
| 5 | `r_len_mm` | Extent along the major axis, PSF-corrected. | √(12 λ1(C0)) | mm | cSS 8–26 | **KEEP** | ICC 0.96 at 3 mm slices, r = 0.92–0.94 with truth. Biased −2.3 mm, from the uniform-profile assumption and soft edges. **[E]** |
| 6 | `r_wid_mm` | Second extent. | √(12 λ2(C0)) | mm | cSS 2.5–9; tube ~2r | **KEEP** | ICC 0.81 at 3 mm, r = 0.98 with truth **[E]** |
| 7 | `r_thick_n_mm` | Thickness along the surface normal, deconvolved. | √(12 nᵀC0n); resolvable if > 2 SD and > 0.25 nᵀΣ_h n | mm | cSS 0.8–2 | **EXCLUDE (validity)** | Resolvable in only 17–25% of cSS. Where resolvable, biased +2.6 mm. **[D]** not identifiable at a PSF of ≥ 1 mm (see the discovery report). |
| 8 | `r_iso_cross` | Sheet vs tube cross-section. | λ3/λ2 of C0; unreliable if λ2 < PSF | – | 0 sheet, 1 tube | **EXCLUDE** | ICC 0.15 at 3 mm; 49% unreliable **[E]** |
| 9 | `r_tan_aniso` | Elongation in the surface. | log(λ1/λ2) | – | strip vs line | **RESTRICT (≤ 2 mm)** | ICC 0.69 at 3 mm, 0.88 at 2 mm. |
| 10 | `r_normal_compact` | Is the mass flat *in the surface*? Replaces the rev-0 Hessian sheet/tube feature. | log(max(nᵀC0n, 0.01) / λt2) | – | cSS ≈ −5.8; tube ≥ 0 | **KEEP** | ICC 0.97 test–retest, **0.80 at 3 mm (Hessian: −0.65)**. Stable at high SNR. **[E]** |
| 11 | `r_depth_mean` | Laminar position of the signal loss. | Σ w s / Σ w | mm | cSS ≈ 0; PV > 0.5; microbleed < −1 | **KEEP** | ICC 0.82–0.92 **[E]** |
| 12 | `r_depth_sd` | Laminar spread. | weighted SD of s | mm | — | **KEEP** | **[E]** |
| 13 | `r_csf_frac` | Fraction of the loss on the CSF side. | Σ_{s>0} w / Σ w | – | cSS 0.3–0.6; dural plate 1.0 | **KEEP** | ICC 0.96–0.99 **[E]** |
| 14 | `r_align_n` | Thinnest axis vs normal. | \|n · e3\| | – | — | **EXCLUDE** | ICC 0.72 test–retest **[E]**. It is undefined when λ2 ≈ λ3 (an eigenvector-degeneracy instability, **[D]**). |
| 15 | `r_beta0_mean` | Topology: fragmentation across levels. | mean β0 of {d_s > τ·peak}, τ ∈ {.3, .5, .7} | count | branched / fragmented > 1 | **EXCLUDE** | Not reproducible **[E]** |
| 16 | `r_mass_persist` | Fraction of mass above 0.6 × peak. | – | – | — | **RESTRICT (≤ 2 mm)** | **[E]** |
| 17 | `r_branch` | Branching: components after 1-voxel erosion. | – | count | vessels > 1 | **EXCLUDE** | Depends on resolution **[E]** |
| 18 | `r_ring_rough` | Artifact environment: residual roughness / noise. | SD(d in ring) / σ_noise | – | — | **EXCLUDE** | ICC −0.8 at 3 mm **[E]** |
| 19 | `r_ring_lowfreq` | Low-frequency field in the ring (dipole or bias residue). | SD(G_3mm * d) in ring 4–12 mm | – | artifacts high | **KEEP** | **[E]** |
| 20 | `r_ring_mass_ratio` | Other dark mass nearby. | ring mass above noise / M0 | – | — | **EXCLUDE** | **[E]** |
| q1–q3 | `q_sigma_edge`, `q_noise_d`, `q_vox_max` | **Acquisition descriptors** (not evidence). Used for out-of-distribution (OOD) gating. | laminar edge width; deficit noise; max voxel size | mm, –, mm | — | gating only | σ_edge reacts to blur (1.20 → 1.39 mm for +1 mm blur) but underestimates it **[E]** |

The final admissible R1 set `R1v` is {1, 2, 5, 6, 9, 10, 11, 12, 13, 16, 19}. Features 9 and 16 are RESTRICT (≤ 2 mm slices).

## Notes

- **Sensitivity to slice thickness and voxel size** is summarised by ICC(1 mm iso vs 1×1×3 mm). The table above and
  `r3_measurement.json` give per-condition values. Every R1 feature becomes unreliable at noise 0.12, outside the
  training range (snr_lo ICC ≤ 0.43 except `r_csf_frac`, which is 0.71). **R1 features are noise-fragile.**
- **Redundancy:** `r_mass_log` is correlated with rev-0 `m_log_volume`. `r_depth_mean` and `r_csf_frac` overlap with
  rev-0 `a_signed_depth` / `a_conform`. `r_normal_compact` is the measurement-valid replacement for `m_log_planarity`
  and `p_hess_*`.
- **Not computed:** a biological interpretation of any R1 feature beyond its geometric definition. None is claimed.
- **Falsification tests** were written into the plan: ICC thresholds, validity against truth, and transport AUC
  contribution (`MODEL_COMPARISON_REPORT.md`). Features 3, 4, 7, 8, 9, 14–18 and 20 were falsified as measurements.
