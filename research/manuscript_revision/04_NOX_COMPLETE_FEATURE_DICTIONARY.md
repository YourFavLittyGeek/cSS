# 04 — NOX: complete feature dictionary and learner

**What NOX is.** NOX is a quantitative description of each ALBUS candidate (a feature vector f(c)) together with a penalised logistic classifier, ℓ_char(c) = β0 + βᵀf̃(c), where f̃ is the imputed and standardised f. The production recipe "frozen-v1" uses `char_kind = "logistic"`.

**Sources:**
- `unified_engine/uengine/percival/meta.py:47–66` (feature lists);
- `scripts/detect_css.py` (ALBUS measures);
- `scripts/css_features.py`;
- `scripts/css_vessel.py`;
- `unified_score/uscore/features.py`.

Masks used:
- c = the candidate voxel set;
- C_x = cortex;
- CSF = label 24 or unlabelled inside B;
- B = brain.

All z values are from Eq. 4.4.

**Acquisition sensitivity key:**
- **H**: strongly dependent on TE / B0 / slice thickness, through blooming (Eq. 3.4) and partial volume (Eq. 3.5);
- **M**: moderate;
- **L**: geometric, weakly dependent.

These ratings are reasoned from physics. **They were not measured.**

## Domain A — Darkness (signal)

| Feature | Equation | Unit | Mask | Interpretation | Acq. |
|---|---|---|---|---|---|
| darkness_z | −mean_{x∈c} z(x) (= ALBUS depth) | SD | c | how much darker than the local cortex | H |
| darkness_z_p10 | −P_10{z(x) : x∈c} | SD | c | darkness of the darkest tenth (core) | H |
| dark_frac_z3 | \|{x∈c : z < −3}\| / \|c\| | fraction | c | share that is very dark | H |
| edge_contrast | med z(ring₂(c) ∩ B) − med z(c) | SD | 2-voxel ring | contrast against the immediate neighbourhood | H |
| region_z | (med_c I − med_ℓ I)/(1.4826·MAD_ℓ) for the label ℓ of c | SD | label ℓ | darkness against the same anatomical region | H |
| dark_cv | SD/\|mean\| of 1.5 mm-bin medians of z along the long axis | ratio | c | uniformity along the line (vessels taper, artefacts fluctuate) | M |

## Domain B — Position relative to the surface

| Feature | Equation | Unit | Mask | Interpretation | Acq. |
|---|---|---|---|---|---|
| pial_dist_mm | med_{x∈c} d_p(x) | mm | c | > 0: in CSF; < 0: in tissue | M |
| bank_frac | share of c with −2.5 < d_p < 1.0 | fraction | c | lies on a sulcal bank | M |
| surface_contact_frac_1mm | share with \|d_p\| ≤ 1 | fraction | c | touches the pial surface | M |
| csf_adjacent_frac | share within 1.5 mm of CSF | fraction | c | CSF neighbour | M |
| sulcal_depth_mm | med EDT below a hull from a 5 mm closing of T | mm | c | deep in a sulcus vs on the convexity | L |
| cortex_frac | mean 𝟙_{C_x} over c | fraction | c | lies on cortex labels | L |
| dual_contact_frac | share with L and R cortex both within 3 mm | fraction | c | interhemispheric fissure | L |
| skull_frac | see `03` 4.6.3 | fraction | c | near skull or air | M |
| rel_height | (z_centroid − z_lo)/(z_hi − z_lo), cerebrum | fraction | cerebrum | craniocaudal position | L |
| tram_frac | see `03` 4.6.3 | fraction | bank voxels | bilateral sulcal lining | H |

## Domain C — Local shape (Hessian)

| Feature | Equation | Unit | Interpretation | Acq. |
|---|---|---|---|---|
| tube_ratio | nanmedian \|λ2\|/\|λ3\| | ratio | 0: sheet, 1: tube | M |

## Domain D — Global shape and size

| Feature | Equation | Unit | Interpretation | Acq. |
|---|---|---|---|---|
| log_volume_mm3 | log(max(V, 1)) | log mm³ | size; blooming inflates it | H |
| elongation_3d | a1/max(a3, v_min/√12) (Eq. 10.1) | ratio | line-likeness | M |
| flatness_3d | a2/max(a3, v_min/√12) | ratio | sheet-likeness | M |
| sphericity | (min(1, 36πV²/A³))^{1/3} | [0,1] | blob-likeness (microbleed) | M |
| tortuosity | L_geo/‖end₁ − end₂‖ (when the Euclidean distance > 1 mm) | ratio | curving along gyri | L |
| struct_thick_mm | 2·P_90(EDT inside the regrown dark support) | mm | thickness of the dark layer | H |
| cand_radius_med_mm | median(EDT on the 2-D skeleton) − v/2 | mm | half-width of the line | H |

L_geo is the two-sweep Dijkstra geodesic over the 26-neighbour graph of c, with metric edge weights ‖Δx∘v‖. The first sweep from an arbitrary voxel finds the farthest voxel u. The second sweep from u finds the diameter.

## Domain E — Vessel context

| Feature | Equation | Unit | Interpretation | Acq. |
|---|---|---|---|---|
| local_cont_max_mm | longest forward continuation from an end of c, inside a 30° cone around its end tangent, through (vessel ∪ dark) voxels within the pial band, capped at 20 mm | mm | the line continues as a vessel | M |
| local_branch_points | number of skeleton junctions of the connected vessel network within reach | count | branching = vascular | M |
| vessel_wm_mm | length of WM-vessel pieces connected to c inside a 30° cone | mm | medullary vein continuity | M |
| x1_vessel_continuity_mm | reach of vessel centreline pieces touching a ≤ 1.5 mm zone around c | mm | as above (unified_score) | M |
| x5_extracranial_mm | maximum EDT outside B of a connected dark region (≥ 3 SD, not void) | mm | continuation outside the brain = artefact | M |

x2 was **dropped**: its test–retest ICC was 0.19.

## Domain F — Acquisition descriptors (CHAR_NEW)

acq_te_ms, acq_field_t, acq_slice_mm, acq_seq_swi (1 for SWI, 0 for GRE), acq_te_missing, acq_field_missing.

These are *not* lesion properties. They are included so that the classifier can condition on protocol. Their effect was tested directly: AUC with them 0.910, without them 0.917. Using them alone (shortcut test) gave AUC 0.45 [0.34, 0.56], which is no better than chance (`09` §19.2).

## Feature sets

- NOX_V000 (9 features): darkness_z, edge_contrast, pial_dist_mm, cortex_frac, tram_frac, tube_ratio, elongation_3d, log_volume_mm3, local_cont_max_mm.
- NOX_ADDED (18 features): bank_frac, dual_contact_frac, surface_contact_frac_1mm, csf_adjacent_frac, sulcal_depth_mm, flatness_3d, sphericity, tortuosity, struct_thick_mm, cand_radius_med_mm, dark_frac_z3, darkness_z_p10, region_z, dark_cv, vessel_wm_mm, local_branch_points, rel_height, skull_frac.
- PREDICTORS: x1, x5 (x2 removed).
- Acquisition: the 6 features above. Version tag "v000-p22".

## Learner

1. **Imputation.** Missing values are replaced by the *training-fold* median (Preprocessor). Test-fold values are never used.
2. **Standardisation.** f̃_j = (f_j − m_j)/s_j, using training-fold statistics.
3. **Patient weights.** w_i = min(1, 20/n_{g(i)}), where n_g is the number of candidates of patient g. A patient with 43 candidates contributes the weight of about 20, so no single exam dominates.
4. **Fitting.** Minimise Eq. 11.1 by IRLS (Eq. 11.2). λ is chosen from a grid by inner patient-grouped cross-validation.
5. **Output.** ℓ_char(c) = β0 + βᵀf̃(c), out of fold.

## Reliability (ICC)

The ICC(2,1) is (MS_R − MS_E)/(MS_R + (k−1)MS_E + k(MS_C − MS_E)/n).   **(4.20)** [T]

**Declared gap.** A committed test–retest ICC exists only for x2 (0.19, which is why it was dropped). Per-feature ICCs for the other features are **not available** and must be measured on repeat or rescan data before any feature is interpreted as a biomarker.

## Mask dependence

Every position feature depends on T, C_x and d_p, so on the quality of the label registration. On the SWI-only route (23/117 exams), labels come from an SWI-native segmentation. These features are then less reliable, and the T1-only rules (E2, E3, E7, E8) do not fire.

## Multicollinearity

Expected highly correlated groups, by construction:
- {darkness_z, darkness_z_p10, dark_frac_z3};
- {pial_dist_mm, bank_frac, surface_contact_frac_1mm, csf_adjacent_frac};
- {elongation_3d, flatness_3d, sphericity};
- {struct_thick_mm, cand_radius_med_mm, log_volume_mm3};
- {local_cont_max_mm, x1, vessel_wm_mm}.

The L2 penalty stabilises the coefficients under collinearity, but individual β_j are **not interpretable** as independent effects. Interpretation should use grouped or permutation importance by domain. That analysis is proposed, not performed.
