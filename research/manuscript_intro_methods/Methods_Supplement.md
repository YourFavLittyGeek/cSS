# Supplementary Methods: Percival Introduction and Methods draft

These supplementary methods accompany `Percival_Introduction_Methods_Draft.md` (commit 43f4578). Equations and constants were checked against the source files named in each section.

**No performance results are included.** The tables below are reproduced from the corrected supplement of the earlier Neurology package (`research/manuscript_neurology/D3_SUPPLEMENTARY_METHODS.md`), with result statements removed.

## S1. Preprocessing summary

| Step | Implementation | Mandatory? | Consumer |
|---|---|---|---|
| DICOM → NIfTI | FreeSurfer `mri_convert`; cohort import with pydicom / DCMTK | yes | all |
| Skull strip / brain mask | T1 labels + 5 mm (T1 route); SynthStrip (susceptibility-only route) | yes | all |
| Labels | SynthSeg `--parc --robust` on T1 (or recon-all), or on the SWI | yes (one route) | zone, rules, features |
| Registration | `mri_coreg` 6 DOF (default); `bbregister` with recon-all; `mri_synthmorph` optional | T1 route | labels on the SWI grid |
| Label resampling | nearest neighbour to the native SWI grid (`align_seg.py`) | yes | all |
| QC | `css_qc.py`: orientation, obliquity, coverage, label-edge shift / bias / scatter, registration cost | yes | status, exit 5 gate |
| Signed pial distance and normal | EDT difference; gradient of the 1 mm-smoothed distance | yes | zone, features, patches |
| Darkness z | Eqs. 1-3 of the main text | yes | generation, features |

## S2. Per-object measurements used by the rules and the rank score (`detect_css.py`)


| Symbol / code name | Definition | Unit |
|---|---|---|
| depth | −mean_{x∈c} z(x) | SD |
| contact | mean of the near-surface indicator | fraction |
| cortex_frac | mean 𝟙_{C_x} | fraction |
| pdist | median d_p over c | mm |
| bank_frac | share with −2.5 < d_p < 1.0 | fraction |
| τ (tube) | nanmedian TUBE | ratio |
| α (aln) | nanmedian ALIGN | cosine |
| tram | tram-track fraction (below) | fraction |
| axis_normal | median \|u_a·n\|, where u_a = first SVD axis of the centred coordinates | cosine |
| edge_contrast | med z(2-voxel ring within B) − med z(c) | SD |
| extent | bounding-box diagonal | mm |
| midline_frac | share < 3 mm from the hemisphere boundary | fraction |
| skull_frac | share whose outward samples at 3, 4, 5, 6 mm along n are dark (z < −2) or outside B in ≥ 3 of 4 | fraction |
| vent_frac, out_frac | share near the ventricles; share with d_p > 1 | fraction |
| dual_contact_frac | share with both L and R cortex within 3 mm | fraction |
| rel_height | (z_world(centroid) − z_lo)/(z_hi − z_lo) over the cerebrum | fraction |
| dark_cv | SD/\|mean\| of 1.5 mm-bin medians of z along the long axis | ratio |

**Tram-track test.**
- From each bank voxel, walk along n in 0.4 mm steps up to 10 mm.
- A *hit* is a walk that leaves tissue (d_p > 0.3) and re-enters it (d_p ≤ 0).
- A hit is a tram if (i) the minimum z on the opposite bank is < −2, and (ii) the median z at the sulcal midline is > max(z_self, z_opposite) + 1.
- tram = #tram / #hits. It is NaN if there are fewer than 5 hits.

**Interpretation.** Tram-tracking means bilateral dark lining of a sulcus with brighter CSF between: a classic cSS pattern (main text). A vein inside a sulcus fills the midline and fails condition (ii).


## S3. Rule catalogue (ruleset v4.18/v4.19; effect in the described configuration)


Rules are evaluated in this order. In the **described configuration (soft rules on)**, only E1 (when ≥ 50 % of the core is infratentorial), E16 and the hard gates remove objects. All other rules only *flag* an object; flagged objects are ranked after unflagged ones.

| Rule | Fires when | Rationale | Production effect |
|---|---|---|---|
| E1 | infratentorial; infra_frac ≥ 0.3 (T1 route) / 0.5 | cSS is supratentorial by definition | remove if core ≥ 50 % |
| E2 | T1 route & basal_frac ≥ 0.3 | skull-base susceptibility | flag |
| E3 | T1 route & touches the bottom of the volume & rel_height < 0.2 | inferior artefact | flag |
| E4 | extent < 6 mm | too short for a line | flag |
| E15 | skull_frac ≥ 0.70 & pdist > 0 | skull or air-interface artefact | flag |
| E12 | band object (first-pass V > 3000 mm³) | broad artefact band | flag |
| E16 | vent_frac ≥ 0.3 | ventricular / choroid | **remove** |
| E17 | out_frac ≥ 0.6 & cortex_frac < 0.4 & not tram ≥ 0.2 | lies in CSF, not on cortex | flag |
| E20 | V > 1000 mm³ & skull_frac ≥ 0.3 | large skull artefact | flag |
| E19 | depth > 4.5 & skull_frac ≥ 0.3 | very dark near the skull | flag |
| E21 | cortex_frac < 0.33 & skull_frac ≥ 0.3 | | flag |
| E18 | edge_contrast < 1.5 | not darker than its surroundings | flag |
| E26 | (ZONE2) zone2_frac < ZONE2_FRAC (= 0) | inert at the production value | — |
| E27 | (ZONE2) sylvian_frac ≥ 0.2 | Sylvian vessels | flag |
| E28 / E29 | (STRUCT mode) ball / tube shape | structural mode off in production | — |
| E25 | dual_contact ≥ 0.3 | interhemispheric | flag |
| E13 | midline_frac ≥ 0.5 | falx / midline | flag |
| E22 | midline sheet: planar ≤ 8 mm, cos ≥ 0.9, extent ≥ 25 mm | falx | flag |
| E24 | skullbase labels share ≥ 0.2 (orbitofrontal, frontal/temporal pole, entorhinal, pars orbitalis) | skull-base artefact | flag |
| E14 | orbitofrontal & distance to mask edge < 8 mm | orbit air | flag |
| E5 | pdist > 0.5 & τ > 0.45 & not tram ≥ 0.2 | tubular structure in CSF = vein | flag |
| E6 | vessel_wm ≥ 4 mm & axis_normal ≥ 0.5 & not tram ≥ 0.4 | continuous with a medullary vein | flag |
| E7 | T1 route & cortex_frac < 0.30 & pdist > 0.30 & not tram ≥ 0.2 | off cortex | flag |
| E8 | T1 route & bottom & artefact zone & rel_height < 0.4 | inferior artefact | flag |
| E9 | edge_contrast < 0.75 | no contrast | flag |
| E10/E11 | mimic classifier (opt-in, off) | — | — |
| E30 | confidence < cut (CONF mode only; CONF = 0) | inert in production | — |
| (E23) | **no rule E23 exists in v4.18/v4.19**; identifiers are not contiguous | — | — |

**Declared gap.** E8's "artefact zone" and E22's plane fit are defined procedurally over many lines of code. They are given here operationally with code pointers (S10), not in closed form.


**Not described in closed form.** E8's "artefact zone" and E22's plane fit are defined procedurally in the code. [AUTHOR CONFIRMATION REQUIRED: whether a closed-form description is needed for the target journal.]

## S4. NOX feature dictionary (feature set v000-p22; `meta.py` lines 47-66)

Masks: c = candidate voxels; C_x = cortex; B = brain. z values are from main-text Eq. 3.

Acquisition sensitivity ratings (H = high, M = moderate, L = low) are reasoned from physics, **not measured**.

### Domain A — Darkness (signal)

| Feature | Equation | Unit | Mask | Interpretation | Acq. |
|---|---|---|---|---|---|
| darkness_z | −mean_{x∈c} z(x) (= ALBUS depth) | SD | c | how much darker than the local cortex | H |
| darkness_z_p10 | −P_10{z(x) : x∈c} | SD | c | darkness of the darkest tenth (core) | H |
| dark_frac_z3 | \|{x∈c : z < −3}\| / \|c\| | fraction | c | share that is very dark | H |
| edge_contrast | med z(ring₂(c) ∩ B) − med z(c) | SD | 2-voxel ring | contrast against the immediate neighbourhood | H |
| region_z | (med_c I − med_ℓ I)/(1.4826·MAD_ℓ) for the label ℓ of c | SD | label ℓ | darkness against the same anatomical region | H |
| dark_cv | SD/\|mean\| of 1.5 mm-bin medians of z along the long axis | ratio | c | uniformity along the line (vessels taper, artefacts fluctuate) | M |

### Domain B — Position relative to the surface

| Feature | Equation | Unit | Mask | Interpretation | Acq. |
|---|---|---|---|---|---|
| pial_dist_mm | med_{x∈c} d_p(x) | mm | c | > 0: in CSF; < 0: in tissue | M |
| bank_frac | share of c with −2.5 < d_p < 1.0 | fraction | c | lies on a sulcal bank | M |
| surface_contact_frac_1mm | share with \|d_p\| ≤ 1 | fraction | c | touches the pial surface | M |
| csf_adjacent_frac | share within 1.5 mm of CSF | fraction | c | CSF neighbour | M |
| sulcal_depth_mm | med EDT below a hull from a 5 mm closing of T | mm | c | deep in a sulcus vs on the convexity | L |
| cortex_frac | mean 𝟙_{C_x} over c | fraction | c | lies on cortex labels | L |
| dual_contact_frac | share with L and R cortex both within 3 mm | fraction | c | interhemispheric fissure | L |
| skull_frac | see S3 §4.6.3 | fraction | c | near skull or air | M |
| rel_height | (z_centroid − z_lo)/(z_hi − z_lo), cerebrum | fraction | cerebrum | craniocaudal position | L |
| tram_frac | see S3 §4.6.3 | fraction | bank voxels | bilateral sulcal lining | H |

### Domain C — Local shape (Hessian)

| Feature | Equation | Unit | Interpretation | Acq. |
|---|---|---|---|---|
| tube_ratio | nanmedian \|λ2\|/\|λ3\| | ratio | 0: sheet, 1: tube | M |

### Domain D — Global shape and size

| Feature | Equation | Unit | Interpretation | Acq. |
|---|---|---|---|---|
| log_volume_mm3 | log(max(V, 1)) | log mm³ | size; blooming inflates it | H |
| elongation_3d | a1/max(a3, v_min/√12) | ratio | line-likeness | M |
| flatness_3d | a2/max(a3, v_min/√12) | ratio | sheet-likeness | M |
| sphericity | (min(1, 36πV²/A³))^{1/3} | [0,1] | blob-likeness (microbleed) | M |
| tortuosity | L_geo/‖end₁ − end₂‖ (when the Euclidean distance > 1 mm) | ratio | curving along gyri | L |
| struct_thick_mm | 2·P_90(EDT inside the regrown dark support) | mm | thickness of the dark layer | H |
| cand_radius_med_mm | median(EDT on the 2-D skeleton) − v/2 | mm | half-width of the line | H |

L_geo is the two-sweep Dijkstra geodesic over the 26-neighbour graph of c, with metric edge weights ‖Δx∘v‖. The first sweep from an arbitrary voxel finds the farthest voxel u. The second sweep from u finds the diameter.

### Domain E — Vessel context

| Feature | Equation | Unit | Interpretation | Acq. |
|---|---|---|---|---|
| local_cont_max_mm | longest forward continuation from an end of c, inside a 30° cone around its end tangent, through (vessel ∪ dark) voxels within the pial band, capped at 20 mm | mm | the line continues as a vessel | M |
| local_branch_points | number of skeleton junctions of the connected vessel network within reach | count | branching = vascular | M |
| vessel_wm_mm | length of WM-vessel pieces connected to c inside a 30° cone | mm | medullary vein continuity | M |
| x1_vessel_continuity_mm | reach of vessel centreline pieces touching a ≤ 1.5 mm zone around c | mm | as above (unified_score) | M |
| x5_extracranial_mm | maximum EDT outside B of a connected dark region (≥ 3 SD, not void) | mm | continuation outside the brain = artefact | M |

x2 was **dropped**: its test–retest ICC was 0.19.


### Acquisition descriptors

- acq_te_ms;
- acq_field_t;
- acq_slice_mm (falls back to the NIfTI voxel size);
- acq_seq_swi (1 = SWI; 0 = other T2*-weighted);
- acq_te_missing and acq_field_missing (indicators; a missing value is imputed inside the training fold, never set to 0).

### Use in the model

All 35 inputs are used, with no feature selection. x2_core_contrast_nu is excluded because its perturbation ICC was 0.19.

Expected collinear groups:
- {darkness_z, darkness_z_p10, dark_frac_z3};
- {pial_dist_mm, bank_frac, surface_contact_frac_1mm, csf_adjacent_frac};
- {elongation_3d, flatness_3d, sphericity};
- {struct_thick_mm, cand_radius_med_mm, log_volume_mm3};
- {local_cont_max_mm, x1, vessel_wm_mm}.

Because of this collinearity, individual coefficients are not interpretable as independent effects.

## S5. LUMOS (implemented; inactive in recipe frozen-v1)

### 1. Input: the surface-aligned patch

For each candidate, a patch is resampled at 0.5 mm in a local frame:
- u: along the candidate;
- v: across the candidate, in the surface plane;
- n: outward normal.

The grid is U × V × N.

#### Input version lumos-swi3 / swi2 (`patch_maps`)

Ratio image ρ = I / med(I | valid). Three maps of size U × V:

M₀(u,v) = clip(min_n ρ, 0, 2) − 1   (minimum-intensity projection along n)   **(S5.1)**
M₁(u,v) = clip(mean_n ρ, 0, 2) − 1   **(S5.2)**
M₂(u,v) = mean_n 𝟙_c   (object footprint)   **(S5.3)**

The maps are centre-cropped or padded to **3 × 49 × 25** (24.5 × 12.5 mm). In lumos-swi2 (new training), M₂ is set to 0: the footprint of a hand-drawn mark differs from a detector object's footprint, which would create a shortcut ("drawn outline = cSS").

**Known deficiency (why depth1 was built).** Projecting along n throws away *where* along the normal the dark signal lies. That depth position is exactly what separates cSS on the cortex from a vein in the CSF. Normalising each patch to its own median also discards absolute darkness.

#### Input version lumos-depth1 (`depth_maps`)

z = clip((I − ref)/s, −8, 4). ref is the median of the patch's cortex-label voxels outside the object; s is the scan's cortical scale (main-text Eq. 1). Seven maps on the u × n plane, **7 × 49 × 17**:

| # | Map |
|---|---|
| 0 | min_v z over the central band \|v\| ≤ 1.5 mm, ÷ 4 |
| 1 | mean over the same band, ÷ 4 |
| 2 | min over the central u band (\|u\| ≤ 4 mm) on the v × n plane, centred, ÷ 4 |
| 3 | cortex-label share in the central band |
| 4 | CSF share |
| 5 | WM/deep share |
| 6 | signed tissue-boundary distance along n, ÷ 4 |

### 2. Architecture (SmallCNN; Table 6)

| Layer | Operation | Output shape (swi, 3×49×25) | Parameters |
|---|---|---|---|
| Input | — | 3 × 49 × 25 | 0 |
| Conv1 | 3×3, 8 filters, padding "same", stride 1 | 8 × 49 × 25 | 3·9·8 + 8 = **224** |
| ReLU | max(0, ·) | 8 × 49 × 25 | 0 |
| MaxPool | 2×2, stride 2 (floor) | 8 × 24 × 12 | 0 |
| Conv2 | 3×3, 16 filters, same | 16 × 24 × 12 | 8·9·16 + 16 = **1,168** |
| ReLU | | 16 × 24 × 12 | 0 |
| GAP ‖ GMP | spatial mean and max per channel, concatenated | 32 | 0 |
| Dense | 32 → 1 | 1 (logit) | 32 + 1 = **33** |
| **Total** | | | **1,425** |

For depth1 (C = 7): Conv1 has 7·9·8 + 8 = 512 parameters, so the total is 512 + 1,168 + 33 = **1,713**.

**Forward equations.**

Z¹_o = b¹_o + Σ_{c,i,j} W¹_{o,c,i,j} X_c(u+i, v+j); A¹ = ReLU(Z¹).   **(S5.4)**
P_o(u,v) = max_{δu,δv∈{0,1}} A¹_o(2u+δu, 2v+δv).   **(S5.5)**
Z², A² analogously. Then f_o = mean_{u,v} A²_o and f_{16+o} = max_{u,v} A²_o.   **(S5.6)**
ℓ = W³ᵀ f + b³.   **(S5.7)**

Initialisation is He: W ~ 𝒩(0, 2/fan_in), with biases 0.

**Receptive field.** Conv1 sees 3×3 px (1.5 mm). After the pool and conv2 it sees 8×8 px (4 mm). GMP then lets the network respond to the *most cSS-like* 4 mm sub-window anywhere in the patch.

### 3. Loss

Class-balanced weighted binary cross-entropy. With π the training prevalence:
- w_i = 0.5/π if y_i = 1;
- w_i = 0.5/(1−π) otherwise.

𝓛 = −Σ w_i[y_i log p_i + (1−y_i) log(1−p_i)] / Σ w_i + (λ/2)Σ_W ‖W‖², with λ = 10⁻⁴ (applied as a gradient term).   **(S5.8)**

When balanced sampling is used (the ensemble), each epoch oversamples the minority class to equal counts and all w_i = 1.

### 4. Optimiser (Adam, as implemented)

m ← 0.9 m + 0.1 g; v ← 0.999 v + 0.001 g²;
θ ← θ − η·(m/(1−0.9ᵗ)) / (√(v/(1−0.999ᵗ)) + 10⁻⁸), with η = 3·10⁻³.   **(S5.9)**

Batch size 64, at most 40 epochs.

### 5. Early stopping

- 20 % of *patients* are held out as validation (no patient is in both sets).
- After each epoch, the weighted validation BCE is computed.
- Training stops after 6 epochs without an improvement greater than 10⁻⁴.
- The best parameters are restored.

### 6. Augmentation (training batches only)

| Step | Operation |
|---|---|
| Flip | u-flip, p = 0.5 |
| Rotation | in-plane rotation, uniform in [−15°, 15°], linear interpolation |
| Intensity | for the SWI channels: X ← (X+1)·k·(1 + g_u·ũ + g_v·ṽ) − 1, with k ~ U[0.9, 1.1], g ~ U[−0.1, 0.1], ũ, ṽ ∈ [−1, 1] |
| Resolution | with p = 0.3, average pairs of v-columns (simulating coarser sampling) |

### 7. Ensemble and test-time augmentation

- SeedEnsemble: K = 3 members with seeds s + 17j.
- ℓ = mean over the members and their u-flips; uncertainty = the SD over those 2K logits.

### 8. Pixel baseline

PixelLogistic: a logistic regression on 3 × 7 × 5 block means. It is a deliberately weak baseline that checks whether convolution adds anything.


## S6. Integration details

- **ALBUS recalibration.**
  - ℓ_math = a + b·log(s4 + 0.05), fitted by monotone IRLS with b ≥ 10⁻³ (`ml_component.MathRecalibration`).
  - Candidates with a non-finite s4 are excluded from the fit.
  - A negative unconstrained slope is clamped to the minimum and flagged.
- **Stack inputs (`meta.meta_inputs`, kind `stack_reg`).**
  - x = [ℓ_math, ℓ_char, ℓ_image, m_char, m_image, nanstd(ℓ), nanmax(ℓ) − nanmin(ℓ)].
  - Undefined disagreement terms are set to 0.
- **Learner for NOX and the stack.**
  - PenalizedLogistic with `class_weight = "balanced"`.
  - Penalty grid λ ∈ logspace(−2, 3, 9).
  - λ chosen by minimum mean weighted log loss over 5 patient-grouped inner folds (`ml_component.PenalizedLogistic.fit_nested`), then refitted on all training rows.
- **Calibration (`validation.calibrate`).**
  - Common slope estimated with one intercept per fold, ridge λ = 1 on the slope.
  - Slope floor 10⁻³ (flagged when applied).
  - Intercept refitted with the slope as an offset.
  - Per-fold slopes recorded, with a sign-consistency flag.
- **Thresholds (`intelligence.stable_thresholds`).**
  - Lower cut: min(point estimate, 10th bootstrap percentile) of the highest threshold with sensitivity ≥ 0.95.
  - Upper cut: max(point estimate, 90th percentile) of the lowest threshold with specificity ≥ 0.90.
  - 200 patient-bootstrap replicates.

## S7. Free-read sampling design (`reference_audit/reference_standard/workflow.py`; `phaseA_plan_summary.json`)

| Tier | Definition | Pool | Read | Weight |
|---|---|---|---|---|
| A1 | R1 assessment discordant with the earlier radiologist grade | 35 | 35 (census) | 1 |
| A2 | conditional tier (not read) | 26 | 0 | not represented |
| A3-pos | concordant positive | 25 | 10 (random) | 2.5 |
| A3-neg | concordant negative | 31 | 10 (random) | 3.1 |
| "-" | not eligible for the plan | 36 | — | — |

- Sampling seed string: `percival-p0-phaseA-sample-v1`.
- The per-examination tier assignments are held in a local plan file (`phaseA_plan.csv`). They are needed to recompute weighted estimates for any new detector configuration. [AUTHOR CONFIRMATION REQUIRED: authorization to export a de-identified study-code → tier table.]

## S8. Planned privacy-preserving verification of patient grouping

To be run locally, with owner authorization, on the machine holding the identity store:

1. Generate a fresh salt, kept in memory only.
2. For each examination, compute H(salt‖vault patient identifier), H(salt‖registry identifier) and H(salt‖recovery key).
3. Write the crosswalk outside the repository and delete it after use.
4. Return aggregates only:
   - numbers of distinct identifiers per source;
   - disagreements;
   - for every fold file and fold seed, the number of vault identities whose examinations fall in more than one test fold.
5. Never print names, record numbers, accession numbers or dates.

## S9. Literature search for the Introduction

- **Source:** PubMed, via NCBI E-utilities, on 2026-12-11.
- **Queries:**
  - "superficial siderosis automated detection";
  - "superficial siderosis deep learning";
  - "superficial siderosis machine learning";
  - "cortical superficial siderosis segmentation";
  - "cerebral microbleed detection convolutional neural network susceptibility weighted".
- **Candidate methods found:**
  - a semi-automated cSS quantification method (ref. 15);
  - ARIA assistive software that includes superficial siderosis within ARIA-H (ref. 18);
  - reviews of AI in small vessel disease;
  - microbleed detectors (refs. 16, 17).
- **Not searched:** conference proceedings, preprint servers and IEEE/ACM venues. A systematic search is required before any priority claim.
