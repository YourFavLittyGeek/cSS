# 08 — End-to-end computational workflow (22 stages)

Each stage lists its **input → transformation → output → quality control (QC)**. Code is in `cSS_pipeline_v4.13/`. The stages are grouped A (ingest), B (ALBUS), C (characterisation), D (scoring), E (spatial) and F (review/record).

| # | Stage | Input | Transformation | Output | QC / failure handling |
|---|---|---|---|---|---|
| 1 | DICOM ingest | DICOM series | series selection (SWI or T2*-GRE from ImageType), conversion to NIfTI | I, v, header | rejects non-susceptibility series; records sequence, TE, TR, B0, manufacturer, slice thickness |
| 2 | De-identification | headers | study code assigned; MRN, name and accession never written to outputs | study code | privacy check |
| 3 | Anatomy route | T1 (if present) or SWI | SynthSeg labels on T1 + registration to SWI (T1 route, 94/117), or an SWI-native route (23/117) | L | **registration_ok false → exit 5** |
| 4 | Brain mask | I, L | B from the labels/skull strip | B | mask-edge QC (rim) |
| 5 | Tissue & cortex masks | L | T = fill_holes(B ∩ L>0 ∩ ¬CSF); C_x; W | T, C_x, W | — |
| 6 | Signed distance & normal | T | Eqs. 9.2, 9.3 | d_p, n | — |
| 7 | Darkness normalisation | I, C_x | Eqs. 4.1–4.4 (two passes) | z, z_glob, REF_OK | REF_OK marks voxels without a local reference |
| 8 | Zone construction | d_p, B, W | Eqs. 4.6–4.8 | Z, Z_g | — |
| 9 | Ridge filtering | I_f | 2-D Sato, Eq. 4.9 | R | — |
| 10 | Seeds & hysteresis | z, R, Z_g | Eqs. 4.10–4.12 | S, GEN codes | GEN explains non-generation |
| 11 | Merge | S | Eqs. 4.13–4.14, V53 | objects 𝒞₀, D, d_p written | 40/80 mm caps |
| 12 | 3-D Hessian | I_f, 𝒞₀ | Eq. 4.15 | TUBE, ALIGN, vnet, VES | — |
| 13 | Gates | 𝒞₀ | G1–G4 | 𝒞 | counts logged |
| 14 | Per-object measures | 𝒞, maps | `03` 4.6.3 | measurement table | NaN where undefined |
| 15 | Rules | measures | Table 4 (soft) | flags; E1/E16 removal | QC strict → exit 3 |
| 16 | score_v4 | measures | Eq. 4.18 | s4, order | — |
| 17 | NOX features | 𝒞, maps | `04` | f(c) | fold-median imputation |
| 18 | Component logits | s4, f | Eq. 6.1, NOX logistic (LUMOS off) | ℓ_math, ℓ_char | missing indicators |
| 19 | Meta + calibration | ℓ | Eqs. 6.2–6.7 | p(c) | slope clamp flag |
| 20 | Display | p | Eq. 6.8, thresholds 6.9 | S, colour | None when insufficient |
| 21 | Extent & grading | accepted 𝒞, D | `07` Eqs. 7.1–7.9 | ĉ, t, extent, surface %, G_h, category | cap_frac leak warning; Euclidean fallback flagged |
| 22 | Reader review & record | ranked list | reader calls (cSS/Normal/Vessel/Artifact/Microbleed), marks of missed lesions, outlines | labelled records | the mark-save fix (2026-11-25) affected 36 earlier exams |

**Determinism.** Stages 1–17 and 21 are deterministic given the inputs and parameters. Stages 18–19 depend on the frozen folds and seeds (5).

**Training-time workflow** (not run in production):
1. collect the labels from stage 22;
2. use the frozen patient folds;
3. fit the components out of fold;
4. fit the meta-model;
5. calibrate;
6. freeze the recipe.

See Figure 14.
