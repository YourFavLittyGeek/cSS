# Report 5: Calibration and the single Percival Score (TAL-06, TAL-09)

Sources: `results/tal06_calibration.json`, `results/figures/tal06_reliability.png`, `results/tal09_score.json`,
`mathematical_core/score.py`.

## Calibration of TAL (pre-specified, L2)

All calibration maps were fitted on dev OOF eta only.

| Set | Map | Brier | ECE [95% CI] | Slope | Calibration-in-the-large | Mean p / prevalence |
|---|---|---|---|---|---|---|
| test | none | 0.034 | 0.013 [0.009, 0.027] | 1.03 | −0.03 | 0.242 / 0.241 |
| test | Platt | 0.034 | 0.013 [0.009, 0.028] | 1.08 | 0.02 | 0.240 / 0.241 |
| test | isotonic | 0.033 | 0.010 [0.007, 0.024] | 1.03 | 0.05 | 0.239 / 0.241 |
| thick slices | Platt | 0.059 | 0.059 | 1.15 | −0.90 | 0.311 / 0.255 |
| low SNR | Platt | 0.115 | 0.087 | **0.27** | 1.22 | 0.222 / 0.269 |
| blurred | Platt | 0.087 | 0.086 | 0.60 | 1.34 | 0.205 / 0.291 |
| artifact-rich | Platt | 0.049 | 0.023 | 0.90 | −0.19 | 0.270 / 0.261 |
| low prevalence | Platt | 0.017 | 0.025 | 1.11 | **−1.10** | 0.114 / 0.089 |

**In-distribution**
- The penalised logistic output is already well calibrated: slope ≈ 1, intercept ≈ 0, ECE ≈ 0.01.
- Platt adds nothing. Isotonic is marginally better on Brier and ECE, but it is a step function and can overfit at
  small n.
- **Recommendation: Platt (two parameters).** It is monotone, stable and auditable, and it is fitted on cross-fitted
  development predictions.

**Under shift**
- Calibration fails on thick slices, low SNR and blur. The probabilities are both too extreme and wrongly located
  (slope 0.27–0.60, |intercept| 0.9–1.3). No recalibration fitted on the source domain fixes this.
- Under a prevalence shift, discrimination is *better*, but calibration-in-the-large is −1.1. The probability is only
  valid for the prevalence it was calibrated at. This follows from Bayes' rule and is not a defect of the model.
- ECE is binned and biased upward at small n, so slope, intercept and Brier are the primary measures.

## One visible score: decision rules (implemented in `score.py`, tested in TAL-01)

| Condition | What is shown |
|---|---|
| QC ok, calibration validated on independent data, acquisition inside the validated domain | **"Percival Score" = round(100 × P_cal)** |
| Model fitted, but calibration not validated *or* domain unverified or shifted | **"Experimental evidence score (uncalibrated, not a probability)"** = round(100 × sigmoid(eta)) |
| Critical QC failure (anatomy or segmentation) | **No number.** "Score withheld: critical QC failure" |

- There is only ever one number. eta, the contributions, the model and calibration versions, QC, provenance and
  limitations are kept in the audit record.
- **Test set:** 847 candidates were shown as calibrated Percival Scores and 33 were withheld (all of them segmentation
  failures).
- **Score bands vs observed % cSS:**

| Band | n | Mean score | Observed % cSS |
|---|---|---|---|
| 0–20 | 607 | 1.9 | 1.6 |
| 20–40 | 29 | 27.9 | 17.2 |
| 40–60 | 23 | 48.8 | 52.2 |
| 60–80 | 29 | 70.3 | 69.0 |
| 80–100 | 159 | 95.6 | 98.7 |

- The ranking of the displayed score is the same as the ranking of eta. The display AUC is 0.981 against 0.982 for
  eta, a loss that comes only from rounding.
- **Domain validity check** (ECE < 0.05 and |slope − 1| < 0.2): valid for test, artifact-rich and low-prevalence*,
  but invalid for thick slices, low SNR and blur. For those three domains the score must switch to the "experimental
  evidence" label.
  - \*Low prevalence passes the ECE and slope check while the intercept is −1.1. **The check must also include
    calibration-in-the-large.** This is a defect in the gate I wrote, and I'm reporting it rather than tuning it away.

## Conclusion

One visible score is defensible *as a presentation design*, provided it switches label (or is withheld) according to
calibration and domain status. Whether it is a *probability* depends on the acquisition domain and the prevalence. On
real data it cannot be called a probability until it has been calibrated and validated on expert-labelled data from
the same sites and protocols.
