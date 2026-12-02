# Isolated 3-D lesion shape learning — audit, architecture, compute, validation plan

Status: design approved by the user 2026-12-02; **step 1 (NOX-3D descriptors) implemented, RECORDED ONLY** (section 8). Nothing is adopted. The accepted NOX 30, the active LUMOS model
(v002, pixel-logistic), ALBUS and the 5 mm extent stay unchanged until a new representation passes section 6 on independent real MRI.

## 1. Audit of what exists today (read-only, file:line)

### NOX (30 accepted measurements, `uengine/percival/meta.py:51-58`)
| Requested descriptor | In NOX now | Computed elsewhere, not used by NOX | Missing |
|---|---|---|---|
| Volume | log_volume_mm3 | extent_extent_mm3 (SHADOW); css_morph3d mesh volume | – |
| Surface area | – | css_morph3d.mesh surface_mm2, sa_to_vol (viewer only); score_css surface_mm2 (patient level) | per-candidate column |
| Length / width / thickness | cand_radius_med_mm, struct_thick_mm | extent_mm, ext_major_mm, path_length_mm, struct_s1..s3_mm; extent_thickness_mm, cc_mm (SHADOW) | – |
| Elongation / flatness | elongation_3d, flatness_3d | morph3d pca_ratio | – |
| Orientation | – | axis_normal, struct_surf_cos, surface_alignment, cos_plane | (unused, not missing) |
| Curvature | – | css_shape.bend (not exported); surf_curv (cortex, recon-all only) | lesion curvature |
| Tortuosity | tortuosity | track3d trajectory geodesic | – |
| Surface irregularity | – | morph3d smoothing change, xsection_cv; cand_radius_cv | roughness index |
| Compactness | sphericity | compactness_3d, equivalent sphere diameter | – |
| Shape complexity | – | morph3d local tube/sheet/blob shares, struct_cls | formal index |
| Branching | local_branch_points | terminal_ends, local_branch_per10mm, skeleton n_branch | – |
| Discontinuity | – | n_pieces, dark_gap_frac, morph3d components, track3d narrow_neck | – |
| Centreline / skeleton | – | morph3d skeleton (line-like only), track3d trajectory | medial surface for sheets |
| Spatial distribution | rel_height, pial_dist_mm, sulcal_depth_mm, bank / CSF fractions | region, hemi, sulci (score_css) | within-lesion distribution |
| Asymmetry | – | mirror_dark_frac, cand_mirror_z (darkness, not shape) | shape asymmetry |

Most of the requested morphology **already exists** as recorded columns or in the viewer-only `css_morph3d`; what is missing is
lesion curvature, irregularity / complexity indices, a medial-surface skeleton for sheet-like lesions, and shape asymmetry.

### LUMOS (`uengine/percival/cnn.py`, `learners.py`, `patches.py`)
- One sample per candidate (not slices as independent samples): a surface-aligned 24 x 12 x 8 mm patch at 0.5 mm (`patches.py:26`)
  collapsed along the surface normal into three 2-D maps (minIP, mean, **AI-mask footprint**) (`cnn.py:37-56`).
- Pure numpy SmallCNN + 3-seed ensemble, and PixelLogistic; the active v002 chose **pixel-logistic** (the CNN did not beat it).
- Patient-grouped, stratified folds; nested cross-fitting in `nested.py`. v002 out-of-fold AUC: LUMOS 0.70 [0.58-0.79], NOX 0.86.
- The 24 mm long axis truncates most cSS (extent p50 22 mm, p90 46 mm).

### Labels and masks
- Calls: one reviewer, through the call ledger and eligibility rules. 1,770 candidates in 117 studies; 117 cSS calls in 37 studies;
  75 missed-cSS marks. Realistic positive pool: ~100-150 lesions from ~30-40 patients.
- **Every mask is AI-generated** (ridge core, 5 mm extent). Reviewer-corrected outlines are anchored to the extent (geometry audit:
  15/20 edited from it) — not an independent segmentation reference. The blinded outline study is built but has no readings yet.

### Data geometry
SWI in-plane median 0.88 mm, slice median **3.0 mm** (57/112 studies at 3 mm, 16 at 1.2 mm); median anisotropy 3.3:1. A 1-2 mm thick
cSS spans 1-2 slices: z-thickness, curvature and skeletons are often below resolution (`css_morph3d` already marks those
"acquisition_limited").

## 2. The central scientific problem
Every shape value is a property of **a mask**, and every mask today is produced by ALBUS. A model trained on these shapes can learn
how ALBUS segments (cap hits, vessel leakage, slice thickness) rather than what a cSS looks like. The design therefore separates:
- **lesion shape** — measured on independent expert outlines (outline study) and on the AI mask, compared;
- **segmentation quality** — QC indicators (cap_frac, flags, acquisition_limited) used as strata, never as evidence of cSS.

## 3. Proposed architecture

```
ALBUS  candidate + core + extent (+ research 3-D tracker)  ->  one 3-D object per candidate (patient-space crop)
  |                                                                |
  |                         +--------------------------------------+------------------------------+
  |                         v                                      v                              v
  |            NOX-3D (quantitative)                    LUMOS-3D (learned)                 QC / provenance
  |   voxel: volume, PCA lengths, thickness map     input: isotropic crop, 3 channels       mask source, version,
  |   mesh:  area, SA/V, curvature, roughness       (SWI, mask, distance-to-pial),          resolution class,
  |   skeleton / medial surface: length, branches,  scale-normalised to the lesion           cap / leak flags
  |          tortuosity, gaps                       (fixed physical context ring)
  |   position: pial / sulcal / region, asymmetry   encoder -> embedding -> probability
  v                         v                                      v
PERCIVAL meta-model: independent evidence, each with reliability state (reliable / acquisition_limited / unavailable)
```

**NOX-3D** (interpretable, cheap): promote existing columns first (orientation, compactness, n_pieces, struct_*, morph3d surface
area), add four new descriptors: mean / Gaussian curvature of the marching-cubes surface (smoothed, mm-scaled), surface roughness
(area ratio raw vs smoothed), medial-surface area for sheets (skeletonize_3d on the isotropic crop), shape asymmetry (mirror of the
second-moment tensor across the lesion's own principal plane). Every descriptor carries a resolution flag: undefined if the dimension
it depends on is < 2 voxels (reuses `css_morph3d` K_RESOLVED).

**LUMOS-3D** (learned) — three candidates, compared, not assumed:
1. *Voxel 3-D CNN* on a 32^3 isotropic crop (1 mm), channels SWI (median-normalised), AI mask, signed pial distance; scale policy:
   crop = max(32 mm, 1.3 x lesion extent) resampled to 32^3 with the scale as an extra input — no truncation.
2. *Point-cloud / mesh* encoder (PointNet-style on the mesh vertices with normals and local SWI) — resolution-independent.
3. *Skeleton graph* (nodes = centreline / medial points with thickness and SWI) — only for lesions resolved in 3-D.
Augmentations: rotations about the pial normal, flips, mild boundary perturbation (dilate / erode 1 voxel) — the last one is the
explicit test that the model is not reading the segmentation boundary. Axial / coronal / sagittal are never separate samples.

Representations are complementary by design: voxels carry signal + context, the mesh carries surface geometry independent of voxel
grid, the skeleton carries topology. Which ones add value is decided by section 6 ablations, not assumed.

## 4. Safeguards (from the brief, made concrete)
- Labels = calls through the call ledger only; masks are an INPUT, never a target. LUMOS-3D is never trained to reproduce AI masks.
- Expert outlines from the outline study stay in their own store; used for shape validation and as an alternative mask input in
  evaluation only — never in training folds of the same patients.
- Patient-grouped folds, one crop per candidate, crops of the same patient never split; missed marks only in training folds
  (as today); duplicate / follow-up studies grouped by patient.
- Strata reported for every result: lesion size (tertiles), orientation to B0 / pial normal, morphology class, slice thickness
  (1.2 / 2 / 3 mm), field strength, mask source.
- Baseline always reported side by side: current LUMOS v002 and NOX 30 on the same folds.

## 5. Computational requirements (measured on this Mac, synthetic data; environment has numpy / scipy / skimage, no torch)
| Step | Cost |
|---|---|
| NOX-3D descriptors (mesh + skeleton + measures), all 1,770 candidates native | ~3-9 min; + excluded objects ~15-30 min; isotropic 0.5 mm ~1-2.5 h |
| 3-D CNN pure numpy, 32^3, per sample fwd+bwd | 19-22 ms, 0.5-1.0 GB |
| 3-D CNN pure numpy, 48^3 | 70-80 ms, 1.8-3.5 GB |
| One 32^3 model (~1,000 patches x 40 epochs) | ~13 min |
| Full nested validation, 32^3, 3-seed ensemble | ~15-40 h (overnight x 2) |
| 48^3 | ~4x that — not proposed |
Recommendation: NOX-3D first (minutes). LUMOS-3D at 32^3 in pure numpy as an overnight Shadow-Lab job, one study at a time, below
the memory scheduler's budget. An optional torch-MPS backend would cut this ~20-50x but adds a dependency — a separate decision.

## 6. Validation plan (reuses `nox_extent_validation.py`, `nested.py`, component registry)
1. **Measurement validity (needs the outline study):** for each NOX-3D descriptor, ICC between the two blinded readers, ICC AI mask
   vs expert, Bland-Altman; descriptors with reader ICC < 0.5 are not used for learning. Resolution: descriptor vs slice thickness.
2. **Boundary sensitivity:** recompute every descriptor and LUMOS-3D score after ±1 voxel boundary perturbation and after swapping
   AI mask -> expert outline; report change. A model whose score moves more than the between-reader difference is reading the
   segmentation, not the lesion.
3. **Predictive incremental value** (same framework as NOX 37): models A = NOX 30 (+ current LUMOS); B = A + NOX-3D; C = A + LUMOS-3D
   (each representation alone, then combined); identical nested patient-grouped CV; sensitivity at the prespecified FP / study,
   PR-AUC, calibration, patient-level; paired patient bootstrap + Holm. Acceptance: reproducible gain with CI excluding 0 on the
   development folds, no subgroup deterioration (size, orientation, slice thickness, field), no FP increase — then once on the
   reserved test cohort. Synthetic phantoms test mechanisms only.
4. **Minimum data before any claim:** the framework's floor (>= 20 patients, >= 10 cSS patients, >= 50 per class) and, for the shape
   validity step, the outline study's own target (~114 lesions per class). Today: ~30-40 positive patients — enough to run the
   experiment as research, not enough to adopt a 3-D CNN; expect NOX-3D to be the realistic first gain.

## 7. Order of work (each step stops for approval)
1. NOX-3D descriptor module + phantom tests (curvature on spheres / cylinders of known radius, roughness, medial surface, asymmetry,
   resolution gates) — recorded only, SHADOW hypotheses.
2. Outline-study readings (two readers) -> measurement validity.
3. LUMOS-3D 32^3 voxel encoder in Shadow Lab, with the boundary-sensitivity test built in; mesh / skeleton encoders only if 3 shows
   the voxel encoder is limited by resolution.
4. Incremental-value runs; Pensieve records; adoption only through Model Center with a named approval.

## 8. Step 1 done (2026-12-02): `uengine/imaging/shape3d.py` (nox3d-shape/1.0), recorded only
What it does: for every candidate's current albus extent, the four missing descriptor families, each with a state reliable /
acquisition_limited / unavailable and a reason -> review/ID_shape3d.json (stale when the extent changes). Made in the background when the
reviewer opens a study and when Percival gathers a study; never a NOX column, a rule or a model input (tests/test_shape3d.py checks that
meta.py does not name them).
- kind: line / sheet / compact (blob, or a band folded into a U - both banks of a sulcus - which is not one surface in any frame)
- curvature: bend_k1/k2/mean_inv_mm, bend_gauss - quadric (sheet) or quadratic curve (line) in the lesion's PCA frame
- surface irregularity: roughness_mm - quartic-surface residual along the normal, minus thickness and grid sampling
- medial surface: medial_area_mm2 (footprint on the fitted surface), medial_hole_frac (fenestration); folded -> unavailable
- asymmetry: asym_skew - largest |skewness| along the axes spanning the lesion (a dome is bent, not asymmetric)
Changed from the design while testing on phantoms: the skimage 3-D skeleton gave curve skeletons, not medial surfaces (ratio 0.02-0.1 on a
flat band) -> footprint on the fitted surface instead; mesh-smoothing roughness only measured voxel staircasing (smooth ball 1.08 vs bumpy
1.10) -> surface-fit residual; a medial / surface-area ratio depended on resolution (0.47-0.94 for one flat band) -> dropped.

Phantoms (tests/test_shape3d.py, 7 tests; 0.5 iso, 0.9 x 0.9 x 1.2, 0.9 x 0.9 x 3 mm): sphere patches R 20 / 40 mm read 1/R within 35 %
(0.060 / 0.026 at 0.5 mm), cylinder 1/R and 0, flat 0, curved tube 1/R; 1 mm waves 0.61 mm vs smooth bent bands <= 0.21 mm; flat band
footprint within 8 % of truth, a 4 mm hole 0.09 (truth 0.087); half-ellipsoid asymmetry 0.38-0.50 vs 0 for symmetric shapes.

Real data (read only, in memory, albus-extent 1.1 of 1,356 called candidates in 81 studies; scratchpad nox3d/):
| | cSS | Vessel | Normal | Artifact |
|---|---|---|---|---|
| kind compact / line / sheet | 69 / 1 / 29 | 229 / 49 / 114 | 248 / 35 / 235 | 160 / 22 / 164 |
| curvature reliable: n, median 1/mm | 25, 0.032 | 146, 0.026 | 262, 0.025 | 178, 0.027 |
| roughness reliable: n, median mm | 10, 0.96 | 27, 0.72 | 127, 0.98 | 29, 0.85 |
| asymmetry (reliable ~100 %) median | 0.44 | 0.50 | 0.41 | 0.39 |
Share reliable by slice thickness (<= 1.3 / <= 2.1 / > 2.1 mm): curvature 0.39 / 0.51 / 0.24, roughness 0.08 / 0.17 / 0.08, medial
surface 0.05 / 0.16 / 0.07. Reading: on this cohort's resolution most extents (70 % of cSS) are compact, so the sheet descriptors are rarely
measurable; asymmetry is always measurable and does not separate the classes by eye. None of this is evidence for or against a descriptor -
step 2 (outline-study readings: reader ICC, AI vs expert) decides which are measured well enough to become SHADOW hypotheses.
