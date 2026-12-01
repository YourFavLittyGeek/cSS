# Examination-level model report (TAL-R2-07)

The candidate model is trained on v1_dev. The examination models are fitted on v3_dev (200 exams) and tested on v3_test
(100 exams, prevalence 0.41), on t_lowprev_exams (40 exams, prevalence 0.175) and on the shift sets.

Max and independence (noisy-OR) aggregation are reported only as **comparators**, as required.

## Results: candidate model A_gam_validated

| set | aggregation | AUC | slope | CITL | sens | spec |
|---|---|---|---|---|---|---|
| v3_test | max p | 0.890 | 0.35 | **3.48** | 0.71 | 0.98 |
| v3_test | noisy-OR | 0.894 | 0.34 | 3.34 | 0.71 | 0.98 |
| v3_test | calibrated max | 0.904 | 0.73 | 0.39 | 0.80 | 0.93 |
| v3_test | latent-class | 0.884 | **0.93** | −0.28 | 0.80 | 0.95 |
| v3_test | **exam GAM** | **0.904** [0.81, 0.96] | 1.21 | **0.10** | 0.80 | 0.97 |
| t_lowprev_exams | exam GAM | 0.965 | 1.76 | −0.64 | 0.57 | 0.97 |
| t_lowprev_exams | calibrated max | 0.944 | 0.83 | −1.03 | 0.86 | 0.91 |
| t_noise_slice | exam GAM | 0.755 | 0.68 | 0.57 | 0.55 | 0.85 |
| t_combo3 | exam GAM | 0.617 | 0.64 | 0.53 | 0.25 | 0.94 |

**Paired comparison, exam GAM minus calibrated max:**
- v3_test: Δ AUC 0.000 [−0.027, 0.027].
- With the Rev 0 TAL candidate model: Δ +0.043 [−0.002, 0.085] (p 0.04, one-sided).

## Findings

1. **Raw max and noisy-OR are badly calibrated** under generator shift (CITL ≈ +3.4), even though their ranking is
   acceptable. This confirms that they must not be the final answer.
2. **Exam GAM and latent-class give usable calibration on the in-distribution exam test.** Neither adds discrimination
   over a calibrated max when the candidate model is good. The examination model mainly fixes the probability scale.
3. **Exam models do not transfer across prevalence.** At prevalence 0.175, the exam GAM slope is 1.76 and CITL −0.64.
   Latent-class collapses (AUC 0.82, slope 0.36). Prevalence change needs a site prior update.
4. **Exam-level performance under combined shift is poor** (AUC 0.62 on t_combo3, n = 24). No aggregation rescues a
   candidate model that is failing.
5. **Patient-level misses:** 2 of 100 v3_test exams had no detected candidate, so their score is undefined and is
   reported as State 3.
