# WP3: model-based estimators vs the Cramér–Rao bound, under realistic misspecification

**Pre-registration:** plan Addendum A, commit 0820ece, before any data.
**Code:** `wp3_estimators.py`.
**Results:** `results/r3_03_wp3_fits.json` and `results/r3_03_wp3_hypotheses.json`.
**Run time:** 33 min, 116 fits. Everything is synthetic.

## Results against the pre-registered criteria

| ID | criterion | result | verdict |
|---|---|---|---|
| Q1 | Well-specified: SD(m̂) ≤ 1.5·√CRLB; bias within tolerance | SD 0.0046 vs CRLB SD 0.0043 (**efficiency ratio 1.07**). Bias −0.001 (tolerance 0.008). | **PASS** |
| Q2 | Realistic anatomy, E_anat: median \|relative bias m\| ≤ 0.20 and median \|t error\| ≤ 0.3 mm | **6.7%** (signed median −0.9%); **0.08 mm** | **PASS** |
| Q3 | E_flat fails Q2 (anatomy is necessary) | E_flat: 15.4%, 0.15 mm, so it also passes Q2 | **FAIL** |
| Q4 | Lesion-free, E_anat: m̂ < 0.075 in ≥ 90% of cases | 54% (median m̂ 0.071, max 0.164) | **FAIL** |
| Q5 | Lesion-free, E_flat (no prediction) | 38% (median 0.089, max 0.256) | reported |

## Exploratory (not pre-registered)

| | E_anat | E_flat |
|---|---|---|
| AUC of m̂, cSS vs lesion-free (24 + 24) | **0.993** | 0.958 |
| m̂ for cSS: 10th percentile / median | 0.236 / 0.427 | 0.150 / 0.353 |
| m̂ lesion-free: 90th percentile / max | 0.149 / 0.164 | 0.154 / 0.256 |
| corr(relative bias, θ) | 0.12 | 0.11 |
| corr(relative bias, cortical-thickness range) | **0.03** | 0.15 |

## Interpretation

1. **The bound is attainable.** Under the correct model, least squares is essentially efficient (ratio 1.07). The WP2
   precision is real, not only theoretical.

2. **Robust under realistic misspecification.** The misspecification here was:
   - folded cortex with thickness from 1.5 to 4 mm;
   - lesion thickness varying by ±30%;
   - a residual quadratic and cubic background field;
   - pial veins;
   - a 0.2 mm segmentation error.

   Under all of this, the anatomy-informed estimator recovers the moment with a median 6.7% error and thickness with an
   error of 0.08 mm.

3. **The Revision 2 thickness confound is gone.** The bias does not correlate with the cortical-thickness range
   (r = 0.03). In Revision 2 the magnitude deficit correlated 0.73 with thickness range, and lesion-free cortex scored
   almost as high as cSS. The χ estimator is anatomy-aware and so is not confounded by cortical thickness.

4. **Q3 failed. Anatomy helps, but is not *necessary* at the 20% bar.** E_flat also met it. E_anat halves the error
   (6.7% vs 15.4%, and 0.08 vs 0.15 mm) and raises the AUC from 0.958 to 0.993.

5. **Q4 failed. There is a positive floor in lesion-free tissue.**
   - **Mechanism:** the fit is constrained to Δχ ≥ 0 and t ≥ 0.15 mm. A thin, weak sheet (median Δχ 0.09 ppm,
     t 0.35 mm) then absorbs whatever the nuisance model leaves unexplained: higher-order background, vein dipoles and
     segmentation error.
   - **Consequence:** m̂ on lesion-free cortex is not 0. Its median is 0.07, **about 16% of the median for cSS**, against
     roughly 87% in Revision 2.
   - The pre-registered threshold of 0.075 was set below this floor, so Q4 fails as written.
   - The separation from cSS is nevertheless wide: the lesion-free maximum is 0.164, against a cSS 10th percentile of
     0.236.

## Implications for the next steps

- **Use m̂ as a candidate feature:** physically defined, acquisition-independent in units (ppm·mm), and not confounded
  by thickness.
- **Do not threshold m̂ at zero.** Its null distribution must be *calibrated*: from lesion-free fits, or by a likelihood
  ratio against an m = 0 model (a boundary-corrected χ̄² test). That is a natural input for the conformal gate (WP6).
- **Model the background better.** Higher-order background terms, or explicit vein dipoles, should lower the floor.

## Limitations

- The sample is small: n = 24 per arm.
- Only one acquisition setting was used: 1 mm, SNR 20, 4 echoes.
- Synthetic tissue χ values.
- Lesions sit at a known candidate centre (±0.5 mm), so detection itself is not tested.
- Real data adds motion, flow, imperfect background-field removal and non-sheet lesion shapes.
