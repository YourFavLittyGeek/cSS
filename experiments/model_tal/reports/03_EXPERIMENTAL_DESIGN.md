# Report 3: Experimental design

## Data: Stage A synthetic, with ground truth by construction

**Rendering.** Each candidate is rendered on a 0.5 mm grid in a 32 mm patch, then block-averaged to the scanner grid,
which produces true partial volume. After that come Rician noise, PSF blur, a multiplicative bias field, a global gain
and, optionally, a background ripple (an artifact environment).

**Surface.** The surface is s(p) = n·p + A sin(2π t1·p/λ), with A from 0 to 2 mm and λ from 15 to 30 mm. The
orientation is random, which exercises how the features behave under rotation. This is a caricature of anatomy and is
not validated.

**Classes.** Only cSS has Y = 1. The candidate-level mixture is:

| Class | Share | Description |
|---|---|---|
| cSS (Y = 1) | 20% | Sheet in the surface. Size 8–26 × 2.5–9 mm, thickness 0.8–2 mm, depth 0.35–0.85. |
| vessel_surface | 20% | Tube on or near the surface, r 0.4–1.2 mm, 40% branched. This is the hard mimic. |
| vessel_deep | 14% | Oblique tube through the cortex. |
| microbleed | 14% | Blooming sphere, r 1–3 mm, in the cortex. |
| artifact | 10% | Large smooth ellipsoidal darkening plus ripple. |
| partial_volume | 12% | Faint sheet on the CSF side. |
| noise | 10% | No lesion. |

**Scanners.** Voxel sizes are 0.5×0.5×1, 0.5×0.5×1.5, 1×1×1, 0.5×0.5×2 and 1×1×2 mm. Gain ranges 0.6–1.6, noise
0.03–0.08, blur 0–0.5 mm and bias 0–0.15.

**Patients.** Each patient has 8–14 candidates and one scanner. Two patient-level effects are added: a random effect
on lesion depth, and surface-registration error of 0–1.2 mm. 4% of patients have a segmentation failure.

**Datasets.** All are built with fixed seeds, and each has a provenance JSON with a SHA-256 checksum. The independent
test set was opened once, after the models were frozen.

| Dataset | Patients | Candidates detected | Purpose |
|---|---|---|---|
| dev | 300 | 2,710 | all fitting, tuning, OOF calibration and threshold selection |
| test | 100 | 880 | independent; scored once |
| approval_batch2 / approval_eval | 150 / 100 | 1,323 / 883 | adaptive learning only |
| shift_* (five sets) | 60 each | 355–542 | thick slices (1×1×3), low SNR, blur, artifact-rich, prevalence 6% |

**Detection.** Detection rates differ by class. Noise is detected 7% of the time and partial volume 45%, while the
other classes are detected 93–100%. So the candidate population is conditional on the detector, as it would be in
Percival.

## Comparators

1. Single-group models: signal, morphology, anatomy, appearance and context, each on its own (L2 logistic).
2. Additive, unpenalised (C = 10⁴).
3. Additive, L2-penalised (C tuned): the regularised logistic regression comparator.
4. **TAL**: additive plus the five pre-specified interactions, L2.
5. TAL with all 384 cross-group pairs, L1-selected. This tests whether learned interactions are real or noise. It is
   also run with permuted labels as a negative control.
6. Gradient boosting, depth 3: the nonlinear baseline.
7. Fixed hand-weighted rule (in the style of score_v4). The production Percival score could not be reproduced (Report 0).
8. Ablations: TAL with each evidence group removed.

## Validation

- **Development:** 5-fold outer CV grouped by patient. C is chosen by a 3-fold inner CV grouped by patient, on log loss.
  Normalisation, imputation, the PCA embedding, feature selection (L1) and C are all fitted inside the training folds.
- **Uncertainty:** 95% intervals come from a patient-cluster bootstrap (B = 1,000, or 500 for the shift sets).
  Differences between models use a paired cluster bootstrap.
- **Thresholds:** the operating point is 90% sensitivity on dev OOF, and it is carried to test unchanged.
- **Calibration:** maps are fitted on dev OOF eta only.
- **Reporting level:** everything is candidate-level. **Study-level probability was not attempted**; it is a separate
  statistical problem (Report 1, §4).
- **Real-data design, prepared and not executed.** It would follow `unified_score` cohort rules (M-only studies,
  manifest enforced, held-out set locked), use site-held-out evaluation once more than one campus exists, and report
  scanner/protocol subgroups. **It is blocked**: no expert candidate labels with provenance, and no authorization.
