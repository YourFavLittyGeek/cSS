# Calibration, uncertainty and the score gate (TAL-R7)

Sources: `results/r7_calibration.json` and experiment record `R7-calibration-gate`.

**Model studied:** R0v:boost_d3 (declared fallback). R0v:GAM behaves similarly in R4 (slope 0.98, CITL 0.02
in-domain).

## 1. Calibration across domains

The values are for the uncalibrated output; Platt and isotonic are in the JSON.

| Set | Brier | Slope | CITL | Interpretation |
|---|---|---|---|---|
| v1_test | 0.029 | 1.14 | −0.04 | calibrated (weak criterion) |
| v1_artifact | 0.037 | 1.21 | +0.52 | under-predicts |
| v1_lowprev | 0.017 | 1.19 | **−0.88** | prevalence shift |
| v1_blurred | 0.079 | 0.72 | **+1.35** | |
| v1_lowsnr | 0.109 | 0.74 | **+2.01** | severe under-prediction |
| v1_highsnr | 0.098 | 0.55 | **+2.19** | |
| v1_thick | 0.058 | 0.83 | −0.58 | |
| v2_test | 0.046 | 1.20 | **+1.01** | independent generator |
| v2_thick | 0.058 | 1.36 | +0.99 | |
| v2_lowsnr | 0.120 | 1.26 | +1.91 | |

- Platt and isotonic maps fitted on dev OOF **never fix a shifted domain**. Isotonic is slightly worse out of domain:
  slope 0.66 vs 0.83 on v1_thick.
- **Prior-shift correction** (known prevalence) takes v1_lowprev CITL from −0.88 to +0.36. It helps but does not solve
  it, because the mimic mix also changed.

## 2. Gate tested

**State 3 – withheld** applies when either:
- critical QC fails, in which case the surface-dependent features are `failed_qc`; or
- the acquisition is outside the **measurement-validated domain**: slices thicker than 2 mm while the model uses
  RESTRICT features.

**State 2 – experimental evidence score** applies when any of these holds:
- Mahalanobis distance > p99 of training, so a 1% false-alarm rate by construction;
- no rev-1 support was found (only for models using R1 features);
- ensemble logit SD > 1.0.

**State 1 – calibrated probability** applies otherwise.

| Set | State 1 / 2 / 3 | Calibration within State 1 (slope / CITL) | Gate verdict |
|---|---|---|---|
| v1_test | 0.90 / 0.10 / 0 | 1.20 / −0.02 | correct |
| v1_thick | 0 / 0 / **1.00** | — | correct (measurement domain) |
| v2_thick | 0 / 0 / **1.00** | — | correct |
| v1_highsnr | 0.22 / 0.78 / 0 | 0.86 / **0.02** | **correct**: OOD catches the shifted cases, and the rest are calibrated |
| v1_lowsnr | 0.60 / 0.40 / 0 | 1.27 / **+1.09** | **fails** |
| v1_blurred | 0.85 / 0.15 / 0 | 0.85 / **+1.34** | **fails**: blur is invisible to the OOD test |
| v1_artifact | 0.88 / 0.12 / 0 | 1.34 / +0.34 | marginal |
| v1_lowprev | 0.90 / 0.10 / 0 | 1.31 / **−0.99** | **fails**, and cannot succeed without the prevalence |
| v2_test | 0.53 / 0.47 / 0 | 1.10 / **+0.83** | **fails** |
| v2_lowsnr | 0.45 / 0.55 / 0 | 1.64 / +1.18 | **fails** |

**Uncertainty signals.**
- The ensemble logit SD is nearly uninformative about error (Spearman 0.14–0.36).
- OOD distance detects some shifts (SNR, generator) and misses others (blur, prevalence, mimic mix).

## 3. What this establishes

1. **State 3 can be decided from data.** The measurement-validated acquisition domain is a property of the features,
   established in R3. Outside it the measurements are not trustworthy, so no score is shown. This is defensible, and
   the thresholds come from R3, not from choice.
2. **State 1 cannot be guaranteed by unlabelled signals.** In 5 of 8 in-scope shifted sets the cases the gate accepted
   as State 1 were miscalibrated (|CITL| 0.8–1.3). Covariate-shift detectors cannot see shifts in P(y), and cannot see
   shifts in P(x|y) that keep x on the training manifold. **[E]**, consistent with known theory **[D]**.
3. **Proposed gate (revision 1)**, replacing the purely unsupervised version:

   | State | Conditions |
   |---|---|
   | **State 1 – Calibrated probability** | (i) site and protocol registered; (ii) a **local calibration audit** passed: an expert-labelled sample from that site and protocol, intercept and slope re-estimated, with slope 95% CI containing 1 and \|CITL\| < 0.2 (Van Calster 2019 "weak calibration"); (iii) acquisition inside the R3 measurement domain; (iv) QC passed; (v) OOD distance ≤ p99. Display 100 × P_site, where P_site = σ(a_site + c_site η). |
   | **State 2 – Experimental evidence score** | The model can produce η, but any of (i), (ii) or (v) is unmet. Display 100 × σ(η) labelled "evidence score, not a probability", with a rank-percentile against the training distribution in the audit record. |
   | **State 3 – Withheld** | Critical QC failure, acquisition outside the R3 measurement domain, or no measurable candidate support. |

   **Additional condition proposed:** a State 2 sub-flag, "OOD", when (v) fails, telling the reader that the
   candidate is unlike the training data.

   **No arbitrary thresholds:**
   - p99 is a stated false-alarm rate;
   - the slice limit comes from R3;
   - the calibration criteria are the published weak-calibration definition;
   - the audit sample size should follow Riley et al. (2021) for calibration-slope precision. That is
     **[N]** for real data.
4. **Is one visible score defensible?** Yes, as a single number whose *label* changes with state. **Calibrated
   probability is only earned per site and protocol, through labelled local audit.** By default, at a new site, the
   output is State 2.

## 4. Supporting tests

- TAL-01 tests from rev 0 still pass (11).
- The revision-1 derivation tests pass (9).
- The presentation function from rev 0 (`mathematical_core/score.py`) already implements the three labels. The new
  local-audit condition belongs to a future revision of that function. It is **not** implemented in production code.
