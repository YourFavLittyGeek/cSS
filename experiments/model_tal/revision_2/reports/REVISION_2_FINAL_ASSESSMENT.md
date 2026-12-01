# Revision 2 final assessment

## Decision: **B — REVISE** (do not continue toward integration; do not stop)

The pre-registered selection rule produced **no winner**, and no fallback was applied. Model results are therefore
reported as exploratory.

## Comparison with earlier models

| | Rev 0 TAL (original) | Rev 0 additive | Rev 1 GAM | Rev 1 boosted fallback | best Rev 2 (C1 harmonise, exploratory) |
|---|---|---|---|---|---|
| v1_test AUC | 0.981 | 0.981 | 0.989 | 0.991 | 0.991 |
| v3_test AUC (independent) | 0.837 | 0.837 | 0.897 | 0.887 | **0.930** |
| T (v2/v3 mean) | 0.898 | 0.898 | 0.940 | 0.928 | **0.946** |
| W (worst challenge) | 0.480 | 0.480 | 0.693 | 0.699 | **0.771** |
| post-audit median |CITL| | 0.26 | 0.26 | 0.33 | 0.35 | 0.29 |

The original TAL model in Rev 0 *is* the prespecified additive logistic model. Its interactions added +0.0003, so the
two columns coincide.

## Answers to the 13 questions

1. **Is reliability separable from evidence?** Yes, operationally. ICC admission and discrimination are computed
   separately, and features with high evidence but low reliability (structure tensor) were excluded *before* modelling.
2. **Was the low-SNR failure explained?** Yes. It is an upward bias in the background estimator from a fixed exclusion
   threshold. It was fixed by noise-scaled exclusion and re-centring; the median mass shift went from +0.74 to −0.12.
3. **Is the signal-deficit field valid?** Only on laminar tissue of roughly constant thickness. On folded cortex with
   varying thickness it produces cSS-sized spurious mass (H4 failed), and local estimation did not fix it.
4. **Which new features survive?** wr_len, wr_depth and wr_csf are KEEP on both generators. wr_mass, wr_wid and ll_mass
   are RESTRICT. wr_normal_compact and the structure tensor fail.
5. **Do reliability-aware models help?** No. Regression calibration is neutral, and reliability masking is harmful
   (T −0.09, FP/exam four times higher).
6. **Does acquisition awareness help?** Modestly. Label-free harmonisation gives the best T and W and the best transport
   in both directions. The gains are within the CIs on T.
7. **Is there a winner?** **No.** Every model fails P (|CITL| < 0.2 after audit), and none is jointly within 0.01 of the
   best on T and W.
8. **Candidate vs examination level?** They were modelled separately. Exam GAM and latent-class repair the probability
   scale; raw max and noisy-OR have CITL about +3.4. They add no discrimination over a calibrated max, and do not
   transfer across prevalence.
9. **Does the three-state gate work?** No. It flags 46% of in-domain candidates, misses blur and artifact shifts, and its
   State-1 subset is still miscalibrated under shift. Specificity cannot be estimated because no set was calibrated.
10. **Can one visible score be trusted?** Not without a local calibration audit. Even with a 200-candidate audit, the
    residual |CITL| is about 0.2–0.3.
11. **Does adaptive learning behave safely?** Yes. No promotion, all three negative controls blocked, bit-identical
    rollback. It also exposed a per-generator trade-off hidden by aggregate AUC.
12. **What is the strongest remaining risk?** Phantom-derived reliability and harmonisation do not transfer to new
    anatomy. The v3 verdicts downgraded 7 features, and real anatomy will differ more.
13. **Is it ready for real MRI?** Not for any use beyond the governed, retrospective, expert-labelled validation described
    in REAL_MRI_READINESS_REPORT. It is not ready for any patient-facing use.

## Deviations from the pre-registration (all recorded)

- **F_hybrid was not implemented.** The plan made it conditional, and no component combination was jointly best.
- **The gate specificity statistic was undefined**, because no calibrated set was available. This was reported, not
  redefined.
- **W is dominated by t_combo3**, which has 24 exams. This is a design weakness, recorded and not corrected post hoc.
- **The first run crashed** in the audit routine (an empty audit-complement set). The guard was reordered and the
  remaining steps re-run. There were no changes to models or data.

## Next revision should

1. Develop a thickness-aware or anatomy-aware deficit background (H4).
2. Recalibrate or replace û, using more re-samplings or an analytic variance, and re-derive the û/σ gate threshold.
3. Pre-register a minimum challenge-set size of ≥ 30 positives.
4. Treat calibration as site-local by design. State 2 stays the default until an audit is done.
