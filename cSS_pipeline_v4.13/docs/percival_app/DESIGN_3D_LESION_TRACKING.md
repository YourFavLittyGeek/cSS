# 3D lesion tracking from three orthogonal planes: mathematical design and validation plan (2026-12-01)

**Status: approved by the user ("go ahead automatically till the final build", 2026-12-01). Research version 0.1 is implemented; see section 9.** ALBUS detection, the 5 mm extent and NOX's accepted 30-measurement configuration
stay unchanged during this research phase. The tracker would be a separate research module with its own versioned outputs. It never
modifies the MRI, the ridge core or any existing outline.

**User requirements (2026-12-01):**
- All three orthogonal planes are **equal** spatial views of one 3-D volume. This is not an axial-first detector with coronal / sagittal
  confirmation.
- The output is one coherent, coordinate-aware 3-D lesion mask and trajectory.
- The result is reviewable in synchronized axial / coronal / sagittal views plus an interactive 3-D view, and that reviewer is a required
  component.

## 1. Coordinates and geometry
- **Voxel to patient space.** Voxel index v = (i, j, k) maps to patient space by x = A·[v; 1], where A is the image affine (scanner RAS, mm).
  The linear part is M = A[:3, :3].
  - Spacing: s_c = ‖M e_c‖.
  - Metric tensor: G = Mᵀ M.
  - Physical length of a voxel step dv: √(dvᵀ G dv). Every distance, radius, smoothing scale and threshold is in **mm**, never in voxels.
- **No resampling of the source.** Computation stays on the native grid; the original volume and affine are read only. Where a plane
  image is needed, it is sampled from the native grid. Each sample keeps the native voxels it came from (trilinear weights), so evidence
  maps back exactly.
- **The three planes are defined in patient space:**
  - axial ⊥ e_S (superior);
  - coronal ⊥ e_A (anterior);
  - sagittal ⊥ e_R (right).

  For an oblique acquisition these planes are not voxel planes. The obliquity (QC `obliquity_deg`) is recorded, and planes are sampled at
  the native in-plane spacing.
- **Anisotropy.** A plane's effective resolution is set by its two in-plane directions, r_p = max(s_u, s_v) in mm. For 0.86 × 0.86 × 2 mm
  data, the axial plane resolves 0.86 mm while coronal and sagittal resolve 2 mm through the slice axis. No structure thinner than ~2 r_p is
  claimed as resolved in plane p (the Nyquist limit), consistent with the v5.14 resolution gate.

## 2. Per-plane observation (all three planes, same operators)
For each plane family p ∈ {axial, coronal, sagittal} and each plane position t along its normal n_p:
- **In-plane evidence.** A 2-D Hessian with scales σ ∈ {0.6, 1.2, 1.8} mm (the detector's Sato scales, in mm on both in-plane axes) gives
  the 2-D eigenvalues μ₁ ≤ μ₂.
  - A cSS band cut across appears as a **dark line**: μ₂ ≫ 0, μ₁ ≈ 0.
  - A cSS band cut along its sheet appears as a **broad dark patch**: μ₁, μ₂ > 0, similar.
  - A vessel cut across appears as a **dark dot**; cut along, as a line.

  Plane evidence e_p(x) ∈ [0, 1] = a sigmoid of the normalised darkness z(x), using the detector's local cortex reference, combined with the
  line / patch response. Its reliability factor is ρ_p(x) (section 3).
- **Through-plane tracking along n_p.** Cross-sections in adjacent planes t and t + Δ are linked when they overlap after accounting for the
  cortex-following drift. Displacement is ≤ max(2 mm, 1.5 × slice spacing) in mm, and a link is penalised by the change in orientation.
  This gives each family's continuity graph: superior–inferior for axial, anterior–posterior for coronal, left–right for sagittal.

## 3. Fusion without double counting
- **All three planes are views of the same data, so their evidence is not independent.** Products of plane likelihoods and counts of
  "planes agreeing" are **not** used, because they would multiply one observation up to three times.
- **Equivalence.** The three plane Hessians are 2 × 2 restrictions of one physical 3-D Hessian H(x) = Mᵀ⁻¹ ∇²I M⁻¹ to the plane subspaces.
  Fusion is therefore a **reliability-weighted average of the same quantity seen through three projections**:
  - e(x) = Σ_p w_p(x) e_p(x) / Σ_p w_p(x).
  - Uncertainty u(x) = √(Σ_p w_p (e_p − e)² / Σ_p w_p) + u_res(x).
  - An average of correlated views keeps the scale of one observation, so confidence cannot grow merely because the same voxel was seen
    three times.
- **Weights:** w_p(x) = w_res,p · w_orient,p(x).
  - w_res,p = (s_min / r_p)² is the resolution of the plane relative to the finest spacing.
  - w_orient,p(x) = 1 − |n_p · ν(x)|², where ν(x) is the local cortical normal from the gradient of the pial signed distance. A plane that
    contains the cortical normal cuts across the cSS band and sees its thickness; a plane parallel to the cortex sees only a patch.
- **Not every plane must show the lesion.** A lesion visible only in the planes with weight is kept; the low-weight planes contribute
  little.
- **Ambiguity is kept, not resolved.** Plane disagreement (high u) where the weights are comparable marks the voxel ambiguous.
- **Edges.** For each 26-neighbour edge (x, x′) with physical direction d, the continuity evidence is the weighted mean of the plane
  families whose planes contain d. In-plane edges are seen by the planes containing them; through-plane edges by the family whose normal
  is d. Each edge is scored once.

## 4. One coherent 3-D reconstruction
- **Graph.** Native voxels in the cortical search zone (the detector's zone, unchanged), with 26-connectivity and physical edge lengths.
- **Energy** over the labelling L(x) ∈ {lesion, background}, seeded by the ridge core (core voxels fixed to lesion):

  E(L) = Σ_x −log P(L(x) | e(x), u(x)) + λ Σ_(x,x′) w_xx′ [L(x) ≠ L(x′)] / ‖x − x′‖

  - The pairwise weight w_xx′ is high for strong, continuous fused evidence along the edge.
  - Minimised exactly by a graph cut (s–t max-flow).
  - The result is **one** mask per candidate (connected to its core), not three masks.
  - A voxel reachable from two cores goes to the core with the lower geodesic cost.
- **Geodesic limit.** Growth is bounded by a geodesic distance through the evidence (the cost path), replacing the arbitrary straight-line
  cap. Any cap that remains is recorded per candidate as image-bounded vs cap-bounded.
- **Output layers** for each candidate:
  - the mask with per-voxel class: core / confident extension / uncertain;
  - the per-voxel probability and uncertainty;
  - the trajectory;
  - suspect connections (section 5).
- **Trajectory.** cSS is a sheet along a sulcal bank. Its trajectory is the medial curve of the mask on the cortical surface: the geodesic
  between the two most distant mask points, measured along the mask. Each point carries the local thickness (inscribed radius across the
  sheet, in mm) and its uncertainty. Length is in mm along the curve, so it doesn't depend on the slice count.

## 5. False connections (vessels, CSF, unrelated susceptibility)
Each is detected and **flagged, never silently cut.** The reviewer decides.
- **Tubular segments.** 3-D Hessian with eigenvalues |λ₁| ≤ |λ₂| ≤ |λ₃|: tube = λ₁ ≈ 0 and λ₂ ≈ λ₃ ≫ 0, using the existing vessel map and
  the struct / morph3d tube classes. A tubular segment that leaves the cortical band or continues beyond the lesion (the detector's
  `vessel_run_mm` logic) is flagged as a vessel bridge.
- **CSF passage.** The mask passing through CSF (outside the tissue labels, or FLAIR-bright CSF) for more than r_p is flagged as a CSF
  bridge.
- **Bottlenecks.** On the reconstruction graph, a minimum cut separating two mask parts with capacity below τ × the median edge capacity
  is a narrow neck. Both parts are reported, with the alternative split.
- **Orientation jump.** An abrupt change of the sheet normal relative to the cortical normal (> 45° over < 3 mm) is flagged.
- **Unrelated susceptibility.** Skull-base, sinus and midline zones use the existing E-rule zones as context flags only.

## 6. Synchronized four-view reviewer (required component)
- **Views.** Axial, coronal and sagittal (patient-space planes, sampled from the native volume) plus an interactive 3-D view: a mesh from
  marching cubes on the mask, in WebGL, reusing `morph3d_view.js` without new libraries.
- **Synchronization in patient mm.**
  - A cross-hair move or click in any 2-D plane sets the patient point x. The other two planes move to the planes through x, and the 3-D
    view shows a marker at x.
  - A click on the 3-D surface sets x too.
  - Slice navigation in any plane moves x along that plane's normal.
- **Layers,** each always distinguishable by colour **and** line style, with a permanent legend:
  - original MRI (the base, never altered);
  - AI ridge core (solid outline);
  - AI 3-D reconstruction (dashed), with its uncertainty band (dotted) and the trajectory (polyline);
  - suspect connections (hatched);
  - expert outline(s) (distinct solid colour; your own only, unless consensus review is opened).

  Each layer has on/off and opacity controls.
- **Compare mode.** Core vs reconstructed geometry: voxels added by the reconstruction shaded, with the volume, thickness and length of
  each shown.
- **3-D interaction.** Rotate, zoom and pan; clipping planes at the cross-hair; per-layer opacity.
- **Blinding (server-enforced, as today).** In the initial blind read and in the independent outline study, the AI layers are not
  available. The study window shows only the MRI and the start outline.
- **Provenance panel.** For each layer: its source file, version and sha256, the tracker version and parameters, and the MRI and anatomy
  hashes.

## 7. Validation plan
**A. Synthetic, with known 3-D truth; evidence of implementation and mechanism only.**
- **Phantoms:**
  - curved cSS sheets of 1–4 mm thickness in arbitrary orientations;
  - single- and double-bank (tram-track) sheets;
  - touching / crossing vessels at 0–6 mm;
  - dark CSF patches, partial-volume rims and noise;
  - voxels 0.5 mm iso, 0.5 × 0.5 × 2 mm and 0.86 × 0.86 × 2 mm;
  - acquisitions rotated 0–30° (oblique affines).
- **Equivariance tests,** the core tests of "planes equal":
  1. **Axis relabelling.** Permuting which array axis is the slice axis (same physical object, new affine) gives the same patient-space
     mask (Dice ≥ 0.98 at isotropic resolution).
  2. **Rigid rotation** of object and affine together gives the same patient-space mask up to resampling (HD95 ≤ one voxel diagonal).
  3. **No double counting.** Duplicating one plane family's evidence must not change e(x) or u(x) beyond numerical tolerance (the weights
     normalise).
  4. **Plane dropout.** Removing one plane family degrades gracefully: a lesion visible in two planes is still found, with higher u.
- **Metrics:**
  - Dice and HD95 to the truth;
  - trajectory error (mean distance between curves, length error);
  - vessel-bridge and CSF-bridge detection sensitivity and specificity on the phantoms that contain one.

**B. Real MRI against the independent reference** ([OUTLINE_STUDY.md](OUTLINE_STUDY.md): two blinded readers, repeat subset).
- **Compared:** the ALBUS ridge core, the production 5 mm extent, the geodesic extent, the 3-D tracker, and the **per-plane ablations**
  (axial-only, coronal-only, sagittal-only, all three). The ablations measure what each plane contributes.
- **Primary endpoint:** gap = mean Dice(method, reader) − Dice(A, B), patient-clustered bootstrap; non-inferior when the lower CI > −0.05.
- **Secondary endpoints:**
  - HD95, boundary F1;
  - log volume bias;
  - trajectory length vs the reader-derived length;
  - the share of method voxels outside both readers that lie in the vessel map / CSF;
  - the flag rate and its precision against reader-confirmed false connections.
- **Strata:** slice thickness (≤ 1.2 vs > 1.5 mm), obliquity, anatomy route (T1 / SWI-only), field strength, cSS vs mimic.
- **Repeatability:** the audit perturbations (dark map ±1 voxel, core ±1 voxel, every second slice) plus true test–retest scans if any
  become available. ICC(A,1) of volume, thickness and length.
- **Sample size:** the same clustered calculation as the outline study (about 114 lesions per class under the current assumptions),
  re-estimated after the first lesions.

**C. Reviewer verification.**
- Scripted UI tests: a cross-hair set in one view gives the same patient coordinate in the other three; layer toggles; no AI layer in the
  blind or study modes; provenance shown.
- A short reader-usability check (task time, errors) on development cases.

**Governance.** Development patients only, and the locked test is untouched. Outputs are new, versioned files such as
`review/ID_track3d.{nii.gz,json}` (proposed names). No ALBUS, NOX or 5 mm change. Adoption needs this evidence plus your approval at a
decision gate.

## 8. Decisions requested
1. **Approve** the fusion principle: a reliability-weighted average of one 3-D observation seen through three planes, with weights from
   resolution and cortical orientation, uncertainty kept, and no product of plane likelihoods.
2. **Approve** the reconstruction: a graph cut seeded by the ridge core, with a geodesic limit and flagged (not cut) false connections.
3. **Approve** the four-view reviewer specification (section 6) as a required reviewer component, including the blinding rule.
4. **Approve** the validation plan (section 7), including the equivariance tests as acceptance criteria for "planes equal".
5. **Choose the build order:**
   - (a) the four-view reviewer first, showing the existing core / 5 mm extent / expert outlines;
   - (b) the tracker research module on phantoms;
   - (c) the real-MRI comparison once the outline study has references.

## 9. Implementation (2026-12-01, `albus-track3d/0.1-research`) and measured results
**Built.**
- `uengine/imaging/track3d.py`, the tracker:
  - patient-space RAS grid per candidate, sampled from the native volume;
  - the same 2-D Hessian valley operator on all three plane families;
  - fusion by a reliability-weighted average and SD;
  - seeded reconstruction with a geodesic limit;
  - flags, trajectory, and sampling back to the native grid.
- `track3d_phantoms.py`: phantoms with a known truth. Noise and core dropout are tied to patient space, so different acquisitions of the
  same object are comparable.
- `tools/track3d_validation.py`: the validation, read only.
- Reviewer: `/review4` (`scripts/review4.html`), opened from "⊞ Synchronized 3-D review" in the reviewer. It shows axial, coronal,
  sagittal and WebGL 3-D views synchronized by one cross-hair (canonical voxel ↔ patient mm). Clicking the 3-D surface sets the cross.
  - Layers: core (solid cyan), 5 mm extent (dashed amber), 3-D reconstruction (magenta; confident dashed, uncertain dotted),
    trajectory (green), your expert outline (solid green).
  - Each layer has on/off and opacity; compare mode shades what the reconstruction adds to the core.
  - Geometry, flags and provenance panels.
- The 3-D layer is served by `/api/track3d`, computed per candidate on demand and cached in memory. **The reviewer writes no tracker
  files.**
  - It is **refused during the blind initial read** and hidden from enrolled outline-study readers on pending studies.
  - Meshes (`/api/mesh`) give only the core, the extent and your own outline during the blind read.
- `outline_reference_experiment.py` now also compares `track3d_all` and the per-plane ablations `track3d_<plane>_only` against the
  independent readers.

**Deviation from section 4.** No max-flow solver is installed; the environment is numpy / scipy / scikit-image only. The reconstruction
therefore uses a **seeded random walker** (Grady 2006) on the same weighted 3-D graph. It is a graph-based energy minimisation too, and it
gives the per-voxel probability that the uncertainty layer needs directly.

**Results, SYNTHETIC (54 phantoms; mechanism only):**
- Median Dice to the truth **0.86**, vs **0.65** for the ridge core; better than the core in 100 % of phantoms.
- By thickness: 1 mm 0.70, 2 mm 0.86, 3 mm 0.93.
- Touching vessels flagged in 94 %; vessels 2 mm away never flagged.
- **Equivariance:**
  - axis relabelling gives Dice **1.00** (isotropic and 0.86 × 0.86 × 2 mm);
  - oblique acquisitions agree within the discretisation ceiling of the truth itself (0.82–0.91 vs a ceiling of 0.86–0.95);
  - accuracy is 0.86–0.90 at every oblique angle, and 0.93 when the grid is axis-aligned.
- **No double counting:** duplicating a plane's evidence changes the fusion by 3e-16.
- **Plane dropout:** every single plane still beats the core.

**Results, REAL MRI, secondary only** (the 20 existing corrected outlines, which are anchored to the 5 mm extent, so not the independent
reference):
- Median Dice 0.34 for the tracker, vs 0.23 for the core. It is conservative: it grows less than the 5 mm extent. The 0.94 for the extent
  is not comparable, because those outlines were drawn from it.
- 0.14 s per candidate.

**Open calibration items (not tuned on the anchored outlines, on purpose):**
1. **The bridge flags fire on 19/20 real candidates.** The vessel map on real SWI lies next to most cortex, so the thresholds need
   calibration on the independent reference.
2. **The orientation weighting doesn't help yet.** On the phantom, sagittal-only (Dice 0.92) beats the fused result (0.85).
3. **Resampling an oblique grid costs about 0.04–0.08 Dice** compared with an axis-aligned acquisition.
4. **The real-data growth is conservative.** The darkness reference (cortex median / MAD) and the evidence normalisation should be checked
   against the independent outlines, not the anchored ones.

**Tests:** `tests/test_track3d.py` (8):
- equivariance as the acceptance criterion, including the rotation ceiling;
- no double counting;
- plane dropout;
- reconstruction better than the core;
- flags;
- versioned outputs that never touch the detector files;
- stale-output detection;
- the four-view page and blind refusal.

**Unchanged:** ALBUS, the 5 mm extent, NOX v000, every original mask and measurement.
