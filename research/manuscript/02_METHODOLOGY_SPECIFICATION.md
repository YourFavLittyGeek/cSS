# 02 — Methodology Specification (as implemented at `fec77fd`)

Every equation below is reconstructed from source code. File:line references are to `cSS_pipeline_v4.13/`. Where a parameter is hand-chosen, that is stated; no parameter described here was learned unless explicitly marked *learned*.

---

## 0. Scope of the methodology

Percival addresses five distinct tasks that must not be conflated:

| Task | Unit | Implemented output | Status |
|---|---|---|---|
| Candidate generation (detection) | dark object | list of candidate objects with ranks | Implemented (B) |
| Candidate characterisation | candidate | ~200 recorded measurements; ~35 used by NOX | Implemented (B) |
| Candidate classification | candidate | calibrated candidate score 0–100 (development) | Implemented (B) |
| Segmentation / extent | lesion | core mask + full extent mask | Implemented (B), no independent reference |
| Burden / grade | hemisphere | 0/1/2 multifocality grade, Boston v2.0 count, surface area | Implemented (B) from *accepted* candidates |
| Patient-level classification | patient | **none** (no calibrated patient model) | D |
| Clinical diagnosis | patient | **out of scope** | — |

---

## 1. MRI representation and pre-processing

**Objective.** Place SWI intensities, anatomical labels and pial geometry on one voxel grid in physical units.

- Input: SWI (vendor-processed magnitude × phase mask) or T2\*-GRE magnitude, treated identically; optional T1, FLAIR, phase. minIP series are rejected (`series_detect.py`).
- Grid: native SWI voxel grid; voxel size v = (v_x, v_y, v_z) mm from the NIfTI affine. All distances use `sampling=vox`. Axial array orientation is required (`detect_css.py` stops with exit 2 otherwise).
- Anatomy: recon-all (classic stream) or SynthSeg on T1 (or on SWI when no T1), bbregister SWI→T1, labels resampled to SWI. Destrieux labels only on the recon-all route.
- QC (`css_qc.py`): robust rigid fit of label-boundary to SWI edges; registration_ok = (shift ≤ 1.5 mm and |bias| ≤ 1.5 mm); detection and scoring refuse to run (exit 5) when registration_ok is False (T1 route only).

**Assumptions.** Axial acquisition; registration error ≤ 1.5 mm. **Limitation:** acquisition parameters (B0, TE, sequence) are recorded but do not enter any measurement (they enter NOX only as covariates, `ACQ_FEATURES`).

## 2. ALBUS — deterministic candidate generator (`scripts/detect_css.py`, ruleset v4.18/v4.19)

### 2.1 Geometry
Tissue mask T = filled(brain ∧ labelled non-CSF). Signed pial distance
  d_p(x) = EDT(¬T)(x) − EDT(T)(x)  [mm; < 0 inside tissue, > 0 in CSF] (`:303-304`).
Unit normal n = ∇(G_{1mm} ∗ d_p)/‖·‖ (points tissue → CSF).

### 2.2 Robust darkness z-map (`:310-330`)
I_c = min(I, P99.5(I|brain)); μ = median(I_c|cortex); σ = 1.4826·MAD(I_c|cortex).
Local reference by normalised convolution, σ_ref = 10 mm, two passes (pass 2 excludes cortex with z < −2):
  ref(x) = [G ∗ (I_c·R)](x) / [G ∗ R](x),  z(x) = (I_c(x) − ref(x)) / σ.
*Why:* removes coil bias and gives a scale-free darkness in robust SD units. *Limitation:* σ is global while ref is local; a fixed z threshold has protocol-dependent sensitivity (CNR depends on TE, B0, voxel size). σ_ref = 10 mm is undocumented.

### 2.3 Search zone (`:380-395`)
zone = {x ∈ brain : −3.5 ≤ d_p ≤ 4.0 mm, label ∉ WM ∪ deep nuclei} ∪ (2 mm edge band \ WM/deep), minus a 3 mm skull-strip rim.
New default (P2.1): generation zone additionally includes WM/deep voxels within 4 mm of the zone (`CSS_ZONE_WM_MM=4`).

### 2.4 Ridge and hysteresis (`:420-430`)
R_k = Sato_2D(I_f[:,:,k]; σ ∈ {0.6, 1.2, 1.8} mm in-plane), black ridges, per axial slice.
Strong seeds S = zone ∧ z < −2.5 ∧ R > P85(R|shell); weak W = zone ∧ z < −2.0 ∧ R > P80(R|shell); objects = components of W containing ≥ 1 voxel of S, per hemisphere.
*Known defects:* (i) percentile is within-study → threshold rises with disease burden; (ii) axial-only Sato is blind to bands nearly parallel to the slice plane (vertex). Both documented in `docs/percival_app/ALBUS_DETECTION_AUDIT.md`; a 3-plane variant was tested and not adopted (no missed mark recovered in 56 studies) **[REPORTED]**.

### 2.5 Merging and generation gates
Fragments closer than g = min(max(3 mm, 2·v_z), 4 mm) are merged; undone if bounding-box diagonal > 40 mm; second pass 5 mm within the same aparc region, cap 80 mm (V53). Gates: G0 tiny (< 5 voxels, only under soft gates), G1 volume ≥ 25 mm³, G2 ≥ 2 slices or slices·v_z ≥ 2.4 mm, G3 elongation ≥ 2.0 (single-piece objects), G4 cortex contact.

### 2.6 Exclusion rules
E1–E29 Boolean thresholds on recorded measurements (≈ 45 constants); E30 learned (off). E12–E25 thresholds were chosen "just beyond the most extreme of 61 reader-called cSS" in 10 patients (M02–M11) read by R1. **Order-statistic consequence:** for one rule, P(new cSS beyond the sample extreme) = 1/(n+1) = 1/62; for k quasi-independent one-sided rules, P(loss) ≈ 1 − (61/62)^k (15.0 % at k = 10). Under current defaults all rules except E1 and E16 are *soft*: they set `rule_flags` and move the object below unflagged ones in the reading order (`CSS_SOFT_RULES_ORDER`), but never remove it.

### 2.7 ALBUS ranking score score_v4 (`:1066-1077`)
  s4 = √max(D,0) · (0.25 + O) · (0.25 + S) · (0.5 + A) · (1 + Tr) · Π_j f_j
with
- D = sign-flipped mean darkness of the object (MAD units);
- O = exp(−((p + 0.5)/1.5)²), p = median signed pial distance (mm) — "on the surface" term;
- S = 1 − τ, τ = 3-D Hessian tube ratio (0.5 if missing);
- A = surface alignment (0.5 if missing); Tr = tram-track fraction (0 if missing);
- f_j: 0.5 artefact zone, 0.7 midline (median distance < 5 mm), 0.5 cranio-caudal extent > 40 mm, 0.3 infratentorial; optional 0.5 FLAIR mimic.

Every constant is hand-chosen. √D was introduced because on one patient (P006) veins were darker than cSS (AUC 0.37). In log space this is a fixed-coefficient additive model whose offsets act as weights. **Interpretation:** an untrained ranking heuristic for reading order; it is not a probability. Development benchmark AUC 0.707 (1,761 candidates) **[REPORTED]**.

### 2.8 Extent (albus-extent/1.1, `uengine/imaging/refine.py`)
Watershed by reach order from the candidate cores into the dark map z < −1.5, limited to 5 mm from the object's own core, with excluded objects as barriers. Apparent thickness t = 2V/A (V volume, A surface area of the mask). *Physics caveat:* V, t and extent are blooming-inclusive, TE/B0/voxel-dependent apparent quantities; TAL Rev 1 showed thickness is not identifiable from magnitude **[SYN]**.

### 2.9 Grading (`scripts/score_css.py`)
Accepted foci are grown (5 mm), assigned to Destrieux sulci (≤ 4 mm and ≥ 15 % of voxels or ≥ 20 mm³); sulci adjacent if touching or sharing a gyrus; per hemisphere 0 / 1 (one sulcus or ≤ 3 adjacent) / 2; total 0–4. Without Destrieux, a Euclidean approximation (3 mm foci, 10 mm clusters) is used — the case in 116 of 117 historical exams **[REPORTED]**. Pial surface area (van Harten-style) is recorded.

## 3. NOX — measurement layer and tabular classifier

### 3.1 Feature set for new training (`meta.py:47-66`, `CHAR_NEW`, version `v000-p22`)
| Domain | Features (units) |
|---|---|
| Darkness | darkness_z (MAD units), darkness_z_p10, dark_frac_z3 (fraction), dark_cv, edge_contrast (SD), region_z (label-MAD units) |
| Surface relation | pial_dist_mm (mm), cortex_frac, bank_frac, dual_contact_frac, surface_contact_frac_1mm, csf_adjacent_frac, sulcal_depth_mm, tram_frac |
| Shape (3-D, voxel) | tube_ratio, elongation_3d, flatness_3d, sphericity, tortuosity, struct_thick_mm, cand_radius_med_mm, log_volume_mm3 |
| Vascular behaviour | local_cont_max_mm, vessel_wm_mm, local_branch_points, x1_vessel_continuity_mm |
| Position | rel_height, skull_frac, x5_extracranial_mm |
| Acquisition | acq_te_ms, acq_field_t, acq_slice_mm, acq_seq_swi, acq_te_missing, acq_field_missing |

x2_core_contrast_nu was removed (perturbation ICC 0.19). Missing values: fold-internal median imputation plus indicators only for acquisition fields.

**Independence:** every NOX measurement is computed on the ALBUS object mask (core) — NOX does **not** measure morphology independently of ALBUS segmentation. Four of the five score_v4 inputs (darkness, pial distance, tube ratio, tram) are NOX features.

**Redundancy (algebraic):** darkness_z ↔ darkness_z_p10 ↔ dark_frac_z3 ↔ edge_contrast; cortex_frac ↔ surface_contact_frac_1mm ↔ pial_dist_mm ↔ bank_frac ↔ csf_adjacent_frac; log_volume ↔ radius ↔ thickness ↔ sphericity ↔ flatness; vessel_wm_mm ↔ x1 ↔ local_cont_max_mm. Coefficients are therefore not individually interpretable.

### 3.2 NOX model
frozen-v1: L2-penalised logistic regression, λ by inner CV; patient weights w_i = min(1, 20/n_cand(patient)); fit on eligible expert calls (cSS = 1; Vessel/Normal/Artifact/Microbleed = 0; Unsure/out-of-scope excluded; unread never negative).

## 4. LUMOS — learned image appearance (currently OFF)

- Input v1: 3 × 49 × 25 surface-aligned maps (minIP along the normal, mean along the normal, **candidate footprint**); `cnn.py`.
- Input lumos-depth1: depth axis kept, labels + signed pial distance, detector z (`lumos_depth.py`), no footprint.
- SmallCNN: conv3×3×8 → pool → conv3×3×16 → global avg+max pool → dense; 1,425 parameters; weighted BCE, Adam 3e-3, L2 1e-4, ≤ 40 epochs, patience 6, patient-held-out early stopping; augmentation: in-plane rotation ±15°, ±10 % intensity, linear bias field, 2× block averaging ("1.5 T vs 3 T" — actually resolution only).
- Alternatives: PixelLogistic (3×7×5 block means), 5-seed ensembles.
- Result: depth1 ensemble AUC 0.79 alone; **paired increment over NOX +0.005 [−0.006, +0.023]** → not re-admitted **[REPORTED, development]**.

## 5. PERCIVAL integration

Component log-odds L = (L_ALBUS, L_NOX, L_LUMOS); L_ALBUS = a + b·log(s4 + 0.05), b ≥ b_min (monotone IRLS).
frozen-v1 meta = `stack_reg`: penalised logistic on
  [L, missing indicators (NOX, LUMOS), spread = SD(L), gap = max(L) − min(L)]
(`meta.py:619-639`); λ by nested CV. With LUMOS off, the effective inputs are L_ALBUS, L_NOX and their disagreement terms. Components are trained out-of-fold on **shared** stratified patient folds (fix after v001's pooled-fold failure), averaged over 5 fold seeds.

Calibration: Platt with one intercept per fold and a common slope (ridge λ_slope = 1.0 on the slope), `validation.py:121`. Display: 100·p. Bands: red below the largest t with OOF sensitivity ≥ 0.95, green above the smallest t with specificity ≥ 0.90.

**What the score is:** a development-calibrated **candidate-level** score conditional on (i) the candidate having been generated by ALBUS and (ii) the single-reader label definition. It is *not* a patient-level probability of cSS and not externally calibrated. Benchmark AUC 0.911 vs NOX alone 0.910 **[REPORTED]** — integration adds nothing measurable over NOX.

**Double counting:** L_ALBUS is a fixed function of a subset of NOX inputs; stacking it with NOX yields collinear meta-coefficients and "disagreement" that mostly measures non-linearity mismatch, not independent evidence.

## 6. Model selection and validation machinery (`validation.py`, `nested.py`, `benchmark.py`)

- Patient-level partitions; multiple exams of one patient in one partition; frozen folds (`folds_v1.json`, sha 782050580c83b99d).
- Selection: fold-stratified AUC, simplest family within one paired bootstrap SE ("1-SE"); "informative" if lower 2.5 % bound > 0.5.
- Nested CV estimates exist (`nested.py`) and should be the headline development estimate.
- Module adoption: paired comparison on identical folds; LUMOS/extent/marks adopted only if paired loss not worse.
- Lockbox (`lockbox.py`, `lockbox_seal.py`): seal of never-touched patients, one-time authorisation naming model hash; **implemented, synthetic-tested, never used**.

## 7. Parameters table (hand-set unless stated)

| Parameter | Value | Source |
|---|---|---|
| Robust scale constant | 1.4826 | statistics (MAD→SD) |
| Reference σ | 10 mm | undocumented |
| z strong / weak / grow | −2.5 / −2.0 / −1.5 | v3/v4 design |
| Ridge percentile strong / weak | 85 / 80 | v3 |
| Sato σ | 0.6, 1.2, 1.8 mm | reproduces P006 at 0.573 mm px |
| Pial band | −3.5 … +4.0 mm | design |
| Rim | 3 mm | design |
| Merge gap | 3 mm (2·v_z, ≤ 4) ; cap 40 / 80 mm | P006/M-series |
| Gates | 25 mm³; 2 slices or 2.4 mm; elongation 2.0 | v4 |
| Extent limit | 5 mm | undocumented |
| Sulcal assignment | 4 mm, 15 %, 20 mm³ | design |
| Patient weight cap | 20 candidates | design |
| Calibration slope ridge | 1.0 | chosen after separable-data failure |
| Bands | sens ≥ 0.95 / spec ≥ 0.90 | policy |
| NOX λ, meta λ | nested CV | *learned* |

## 8. Spatial / 3-D status

Detection is 2-D per axial slice (ridge) with 3-D connected components, 3-D Hessian tube ratio (σ 0.8/1.6 mm) and 3-D extent. True 3-D analysis exists only in recorded-only (`shape3d.py`) and research (`track3d.py`) modules. Multi-plane review is a *display* feature (synchronised planes), not 3-D analysis. LUMOS-3D / 3-D shape learning: design document only.
