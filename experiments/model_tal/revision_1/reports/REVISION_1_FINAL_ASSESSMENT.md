# Model TAL Revision 1: final scientific assessment (TAL-R10)

**Scope.** All evidence is synthetic: two independently written generators, about 18,000 rendered candidates, and
patient-grouped validation. No real MRI was used, and no clinical claim is made.

**Labels:** **[D]** derived, **[E]** empirical (one generator), **[S]** supported across both generators, **[H]**
hypothesised, **[N]** not yet testable.

## Summary of discoveries

1. **Measurement science decides robustness more than model form does.**
   - The rev-0 threshold features failed for identifiable reasons. Thickness is not identifiable below the PSF
     **[D]**. The Hessian sign flips with slice thickness **[E]**. An absolute z-threshold leaks at high SNR **[E]**.
   - A conservation-law reformulation (laminar deficit field, mass, PSF-corrected moments) fixes the leakage and the
     sheet/tube sign flip. It is provably invariant for mass **[D]**.
   - It introduces a new noise fragility **[E]**.
2. **Smooth additive main effects beat linear ones, reproducibly.** A penalised spline GAM on measurement-validated
   features beats the original TAL additive model on the independent generator, under thick slices and under SNR
   shift **[S]**.
3. **Explicit product interactions are harmful under transport.** Stability selection picked 26 product terms. They
   were neutral in-generator and cost **−0.24 AUC** on the independent generator **[S]**. Bounded tree interactions
   add only 0.01–0.04 **[E]**.
4. **Calibration does not transport, and unsupervised gating cannot certify it.** A calibrated probability must be
   earned per site and protocol by a labelled local audit **[E]**, consistent with theory **[D]**.
5. **Candidate-level gains do not imply examination-level gains.** On v2 the ranking of models reversed at
   examination level **[E]**.

## Direct answers

| # | Question | Answer | Status |
|---|---|---|---|
| 1 | Better formulation than the original TAL equation? | **Yes, but it is simpler, not more elaborate:** η = b0 + Σ_{i∈V} s_i(z_i) + Σ m_i·1[unmeasured], with spline s_i, the measurement-validated set V, **no products**, and site-level recalibration σ(a_site + c_site η). Against the TAL additive model: +0.025 AUC [0.008, 0.046] on the independent generator, +0.061 on its 2.4 mm-slice variant, +0.083 at low SNR. | Supported but preliminary **[S]** |
| 2 | Which new features are genuinely useful? | `r_normal_compact` (a measurement-valid replacement for the Hessian and planarity features); `r_mass_log` (PSF-invariant); `r_csf_frac` and `r_depth_mean` (laminar position, reliable). R1 features are **decisive at high SNR** (AUC 0.982 vs 0.83–0.89 for rev-0 feature models). They do **not** beat the rev-0 validated features overall. | Supported, restricted domain **[E]** |
| 3 | Which features are unreliable? | Thickness (rev 0 and rev 1, not identifiable); Hessian sheet/tube; rev-0 a_align and c_noise / c_neighbor_dark; R1 A = δ·t estimator, iso_cross, align_n, β0 topology, branch, ring roughness, ring mass ratio. **All R1 shape features at noise ≥ 0.12.** | Demonstrated (synthetic) |
| 4 | Gains reproducible across independent synthetic data? | GAM over linear: yes (both directions). Product interactions: **no** (reversed). R1 features alone: no (−0.038 on v2). | **[S]** |
| 5 | Does the best model beat the additive baseline? | Yes: R0v:GAM and R0v:boost_d3 beat R0:linear on v1_test, v2_test, v2_thick and both SNR shifts. They tie on v1_thick. | **[S]** |
| 6 | Does it beat simpler alternatives? | The GAM *is* the simple alternative. Boosting (depth 3) and mimic-softmax are not robustly better than it. The pre-registered rule could not separate the top models. | Supported but preliminary |
| 7 | Are predictions calibrated? | In-domain: yes (slope 0.98, CITL 0.02 for GAM). Under shift: **no**. CITL is +1 to +2 at low or high SNR, under blur and on generator v2, and Platt or isotonic do not fix it. | In-domain **[E]**; transportable: **Not supported** |
| 8 | Does it handle acquisition changes? | **Discrimination: partly.** AUC stays at 0.90–0.99, except at low SNR. **Operating point: no.** At a fixed threshold, sensitivity falls to 0.25–0.54 under SNR shift. **Measurement:** RESTRICT features are invalid above 2 mm slices, so State 3. | Partially supported |
| 9 | Remaining failure cases | Partial-volume sheets on the CSF side (FPR 0.07–0.10); surface vessels lying in the surface (0.03–0.04); low SNR (all feature families); cSS missed at the transported threshold (v2 sensitivity 0.62–0.70); examination-level miscalibration. | **[E]** |
| 10 | Is one visible Percival Score defensible? | **Yes, as a three-state single number.** State 3 (withheld) is decidable from the R3 measurement domain and QC. State 1 (calibrated probability) is defensible **only after a labelled local calibration audit per site and protocol**. Unlabelled OOD and uncertainty signals failed to protect calibration in 5 of 8 shifted sets. The default at a new site is State 2. | Supported but preliminary |
| 11 | Required before real MRI | Expert candidate-level labels with explicit mimic categories and inter-rater agreement; real test–retest and multi-protocol scans to repeat R3 on real data; a site-level calibration audit design with a Riley-type sample size; a separate examination-level model; the cohort manifest and authorization rules from `unified_score`; a noise-robust R1 variant (Wiener-weighted moments) tested first on synthetic data. | **[N]** |
| 12 | Consider for future Percival integration? | **The principles yes, the model not yet.** Worth carrying forward: (i) the measurement-validation gate (R3 + G8); (ii) the laminar deficit field and mass and normal-compactness features as candidate replacements for the Hessian features; (iii) smooth additive models without products; (iv) the three-state gate with a local calibration audit. All of it needs separate review and explicit authorization. Nothing is integrated. | — |

## Comparison with revision 0

| Aspect | Rev 0 | Rev 1 |
|---|---|---|
| Equation | linear f_i + 5 products | spline s_i, no products, site recalibration |
| Product interactions | +0.0003 (useless) | data-driven products: −0.24 on the independent generator (harmful) |
| Thickness | +2–3 mm bias, kept | shown not identifiable **[D]**, excluded |
| Sheet/tube | Hessian, sign flip | normal compactness, ICC 0.80 at 3 mm |
| High-SNR leakage | present | fixed by the laminar deficit field |
| Independent generator | none | v2, both transport directions |
| Calibration gate | ECE and slope check (missed CITL) | measurement-domain State 3, plus a local-audit requirement for State 1 |
| Adaptive gates | G1–G6 | G1–G8 (transport, measurement validity) |

## Deviations from the plan (all recorded in the reports and code)

1. **Validity criterion** added to R3 after the first run, before any modelling. Its effect is to exclude both
   thickness features.
2. **Fallback model selection,** because the pre-registered rule produced no winner. The studied model
   (R0v:boost_d3) was chosen by a declared post-hoc rule. My scientific preference is R0v:GAM.
3. **Container restart** during R4. R4 was re-run from scratch. The partial records before the restart were committed
   and then superseded.

## Decision: **B. Revise**

- **Why not Advance:** The best formulation is a validated-feature GAM. It is reproducible, and it beats the TAL
  baseline on independent synthetic data. But its probability is not transportable, its operating point is not
  transportable, low SNR defeats every feature family, and the examination-level problem is unsolved. "Advance"
  requires a model ready for independent validation, and these gaps would show up as calibration failure on the first
  real site.
- **Why not Stop:** The measurement-science and model-structure findings are robust across two generators. They
  directly correct the original theory.

Revisions required before revision 2:
1. A noise-robust deficit-moment estimator, then re-run R3 at noise 0.12.
2. Temperature-scaled mimic-softmax versus GAM, under the same pre-registered rule.
3. Implement the local-calibration-audit gate and simulate site audits of realistic size.
4. An examination-level model, developed and validated as its own problem.
5. A plan for real-data R3: test–retest or multi-protocol scans.

## Reproduction

```bash
cd experiments
python3 -m model_tal.revision_1.build_r1           # all v1/v2 datasets (~15 min, 4 cores); provenance + sha256
python3 -m pytest -q model_tal/tests model_tal/revision_1/tests     # 11 + 9 tests
python3 -m model_tal.revision_1.run_r1             # measure, models, interactions, reverse, calibration, adaptive (~20 min)
```

Environment: Python 3.13, numpy 2.5.3, scipy 1.18.1, scikit-learn 1.9.1, Linux, 4 cores. This is also recorded in
every `results/experiments/*.json`.
