# Mathematical reliability report (TAL-R2-01, R2-02, H1)

The sources are `results/r2_01_measure_v1.json`, `r2_02_measure_v3.json` and `harmonisation_report.json`. Everything is synthetic.

## 1. Reliability is not evidence

A feature can be perfectly repeatable and still carry no information about cSS. It can also be informative and still be
unrepeatable. Revision 2 therefore handles the two separately:

- **Reliability** comes from the phantom ICCs (R2-01 and R2-02). It decides admission only (KEEP, RESTRICT or EXCLUDE).
- **Evidence** comes from candidate-level discrimination and calibration (R2-05). It is never used to admit a feature.

## 2. Low-SNR mechanism

**Mechanism.** At noise 0.12, the Revision 1 laminar background had a fixed exclusion threshold of 0.08. That threshold
lies inside the noise distribution, so it censors low voxels asymmetrically. The background is then biased upward and
produces a *positive deficit in lesion-free tissue*.

**Fix.** Noise-scaled exclusion, max(0.08, 3σ_R), followed by re-centring d on its median beyond 10 mm.

**Proof.** The unit test `test_r2_background_unbiased_at_low_snr` passes. The phantom median shift between noise 0.05 and
0.12 is as follows:

| feature | median shift (snr_lo − ref) |
|---|---|
| r_mass_log (Rev 1) | **+0.74** |
| wr_mass_log (Rev 2) | −0.12 |
| ll_mass_log (Rev 2) | +0.09 |
| m_log_volume (Rev 0) | −0.85 |

## 3. Per-candidate uncertainty û (H1)

û comes from K = 3 noise re-samplings. Across 110 candidates per feature, û *ranks* test–retest error moderately:

- Spearman ρ is 0.4–0.64 for the deficit features (wr_mass 0.51, wr_depth 0.64) and about 0.1 for the intensity features.
- û is generally **too large**: median |Δ|/(√2·û·1.48) ≈ 0.6–0.9 rather than 1.
- 95% coverage is 0.84–0.96.

**H1 verdict: partially supported.** û is usable as a *rank* of reliability. It is not a calibrated SD with K = 3.

## 4. Acquisition invariance after harmonisation (R2-03)

The harmonisation maps h_i were fitted on 360 **unlabelled** primitive geometries, with no class labels. Cross-acquisition
R² against the reference acquisition (median over features):

| | raw | harmonised |
|---|---|---|
| median over all features | 0.13 | 0.52 |
| r_mass_log | 0.40 | 0.91 |
| wr_mass_log | **0.94** | 0.97 |

The Revision 2 deficit features are *already* close to acquisition-invariant without harmonisation. Harmonisation helps
mainly the Revision 0 intensity and morphology features.
