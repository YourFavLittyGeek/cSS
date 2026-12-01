# NOX 37-measurement incremental value validation (2026-12-01)

**User's framework (2026-12-01).** Establish whether the seven full-extent measurements give reproducible, independent and
generalisable information beyond NOX's 30 ridge-core measurements. Nothing assumes that they help, and nothing assumes that they harm.
The aim is not more measurements; it is reliable additional information that improves Percival.

Code: `unified_engine/uengine/percival/nox_extent_validation.py`. App: Percival › Nox › "Do the full-extent measures add value?".
Tests: `tests/test_nox37_validation.py` (16).

## The measurements
- **Core (30, always kept):** NOX's built-in set, measured on the ridge core by ALBUS and the unified-score step.
- **Extent (7):**
  - extent_mm3, extent_slices, extent_mm (group *size*);
  - growth_ratio, thickness_mm (group *shape*);
  - contrast_in_out (group *contrast*);
  - cap_frac (group *leak*).

  They come from `refine.py`'s full extent. Every gathered training row carries them (`extent` field; gather cache v9).

## Experimental models
All models use the **same** patient-grouped outer folds (5, stratified by patient cSS status) and an inner patient-grouped CV.

| Name | Model | Compared with |
|---|---|---|
| A | logistic, 30 core (penalty chosen by inner CV = nested) | — |
| B | logistic, 30 + 7 | A |
| A_nl | gradient-boosted trees, 30 | — |
| C | trees, 30 + 7. The inner CV chooses depth 1 (additive) or depth 2 (pairwise interactions), so an interaction is used only when it is validated on inner folds | A_nl, and B (gain from interactions) |
| D_add_* | 30 + each extent measure alone | A |
| D_group_* | 30 + each multi-measure group (size, shape) | A |
| D_drop_* | B minus each extent measure | B |

## Measured
- **Per model, out of fold:**
  - AUC, PR-AUC, log loss, Brier;
  - calibration slope / intercept, ECE;
  - lesion sensitivity at 0.5 / **1 (prespecified)** / 2 FP per study;
  - precision, recall and FP per study at the 1 FP operating point;
  - patient-level AUC;
  - AUC per subgroup (field strength, sequence, anatomy, QC; at least 3 patients and both classes).
- **Per comparison:**
  - patient bootstrap of every difference: log loss, AUC, PR-AUC, Brier, sensitivity at 1 FP per study, and FP per study at the
    reference's own sensitivity;
  - percentile CIs, with p-values from the bootstrap SE;
  - **Holm correction** over all comparisons;
  - the log-loss difference in each outer fold (fold stability);
  - subgroup AUC differences with CIs.
- **Feature analysis (descriptive only, never evidence):**
  - Spearman redundancy with the core measurements;
  - correlations among the extent measurements;
  - VIF (multicollinearity);
  - coefficient size and sign consistency across folds;
  - stability selection on patients;
  - the interaction depth chosen.
- **Measurement validation (images, read only), on up to 20 development studies:**
  - invariants (mathematical correctness: extent ≥ core, volume = voxels × voxel volume, growth ratio, slices, leak share in [0, 1]);
  - exact repeat (reproducibility);
  - whole-image translation (spatial stability: must not change anything);
  - dark map shifted ±1 voxel on each axis against the cores (registration sensitivity);
  - every second slice (resolution sensitivity);
  - leak-warning share, and the growth ratio's correlation with the vessel measurements (susceptibility to adjacent structures).

## Acceptance (a configuration "passes" only when all hold)
1. Enough real data: ≥ 20 development patients, ≥ 10 with cSS, ≥ 50 cSS and ≥ 50 non-cSS candidates. Synthetic data give
   "implementation check only" and can never pass.
2. **Reproducible improvement:**
   - log loss better, Holm p < 0.05, and better in ≥ 80 % of the outer folds;
   - **or complementary value:** sensitivity at 1 FP per study better with Holm p < 0.05 and log loss not worse (upper CI ≤ +0.01).
3. **No unacceptable FP increase:** at the reference's sensitivity, FP per study rises by at most 0.25 (upper CI).
4. **No subgroup deterioration:** no subgroup with an AUC-difference CI entirely below 0.
5. **Calibration intact:** slope within 0.8–1.25, or no further from 1 than the reference's.

Verdicts: pass / no reproducible improvement / rejected (improved, but failed 3–5) / insufficient data / implementation check only.

## What a pass does
Nothing by itself. **Adopt…** (shown only for a pass on real data) asks for your name, a reason and the typed phrase. It then creates a
new NOX version in the component registry with that configuration's measurements (trees: char_kind gbt). The run, the configuration
and the verdict are stored as evidence, and rollback is always available. The 30 core measurements are never removed.

## Records (Pensieve)
- Every run is written once to `<project>/percival/experiments/nox37_runNNN.json`, which is immutable.
- A run records the data hash, the settings, the folds, the metrics, the comparisons, the Holm-adjusted p-values, the verdicts, the
  feature analysis, the measurement validation, and the accepted **and** rejected configurations with their reasons.
- Pensieve indexes them in the `experiments` table (one row per run and configuration). The index is rebuilt from the records; older
  indexes without the table still open.

## Locked test
Rows of locked-test patients are refused. Only development patients from the latest dataset manifest are used, so the final
independent test stays untouched until every feature-selection and model decision is made.

## Shadow Lab
- SHADOW may investigate transformations, combinations and interactions involving all 37 measurements, as before.
- New: before a NOX hypothesis can be approved, it must **pass this framework**. The **Validate** button runs it with the hypothesis
  as an extra configuration (30 + its variables, or the product for an interaction).
- Approving a real-data NOX hypothesis without a passing framework result is refused.

## Status
- Implementation verified on synthetic data: a real signal in one extent measure is found, while noise and leaving the informative
  measure out are not accepted. Synthetic runs are marked and cannot be adopted.
- **No claim of benefit is made.** That needs a run on enough real, independently expert-labelled studies.

## Experimental specification 2.0 (2026-12-01, after the segmentation geometry audit)
New runs use spec **2.0**. The frozen 1.0 set (tag `nox37-experimental-baseline`) stays reproducible with `spec="1.0"`.

| Measure | 2.0 role |
|---|---|
| extent_mm3 (volume), thickness_mm | retained |
| contrast_in_out, extent_mm (length) | retained **provisionally** (marked in the record) |
| extent_slices | **replaced** by `extent_cc_mm` = slices × slice thickness (craniocaudal length in mm, protocol-independent; it does not change when the slice thickness doubles) |
| growth_ratio | **removed** (a ratio to the core volume: core-erosion ICC 0.01, validity 0.29) |
| cap_frac | **segmentation-quality indicator**, never a predictor. It defines the stratum image-bounded (≤ 0.2) / cap-bounded / unknown, used in the subgroup-deterioration rule and in `segmentation_qc` (share per stratum, AUC of A and B per stratum) |

- Groups: size (mm³, length, craniocaudal mm), shape (thickness), contrast.
- Records carry `spec` (version, predictors, provisional, removed, replaced, QC) and schema nox37-validation/1.1.
- The seven-measurement experiment stays separate from the accepted NOX configuration: runs never change NOX, and adoption is a separate
  named step after a pass.
- Shadow Lab proposals follow 2.0: growth_ratio and cap_frac are never proposed as predictors. Rows carry every measure (gather cache v10)
  so 1.0 stays reproducible.
