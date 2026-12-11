# 07 — Segmentation and spatial methodology

**Sources:**
- `unified_engine/uengine/imaging/refine.py` (albus-extent/1.1: growth, thickness, extent);
- `scripts/score_css.py` (sulcal assignment, adjacency, grading, surface involvement).

## 1. Why segmentation is separate from detection

ALBUS objects are *cores*. They are the hysteresis-thresholded, ridge-filtered voxels (z < −2, R > P80), so they are thinner and shorter than the visible dark band. Outlines drawn by the reader agree with the grown extent (Dice 0.91) much better than with the core (Dice 0.35), based on 71 outlines in 27 exams. Growth is therefore needed for any measurement of size or extent.

## 2. Constrained watershed growth

**Inputs:**
- cores K = ⋃ c_i, with labels i;
- dark support D = Z ∩ {z < −1.5} (from ALBUS);
- barrier set Bar (voxels that growth may not enter: other hemisphere, non-zone).

**Distance from the cores.** δ(x) = EDT(x; K) (mm).   **(7.1)**
**Allowed domain.** 𝒜 = (D ∩ ¬Bar ∩ {δ ≤ 5 mm}) ∪ K.   **(7.2)**
**Watershed.** Run skimage `watershed(δ, markers = labels, mask = 𝒜, connectivity = 1)`. Each allowed voxel is flooded from the marker it reaches first in increasing δ, with ties resolved by the priority-flood order. **(7.3)**

**Own-core limit.** For each object i, keep only the voxels x with EDT(x; c_i) ≤ 5 mm that are 6-connected to c_i within its basin. This yields ĉ_i.   **(7.4)**

**Two-pass variant.** Unflagged objects grow first and flagged objects second, so a flagged artefact cannot claim dark voxels that belong to a plausible lesion.

**Why 5 mm.** It is a bound on leakage along continuous dark structures (veins, artefact bands). Its effect is monitored by the cap fraction:

cap_frac(i) = |{edge voxels of ĉ_i that are adjacent to dark voxels blocked by the limit}| / |{edge voxels of ĉ_i}|.   **(7.5)**

A leak warning is raised when cap_frac > CAP_WARN.

## 3. Size and shape of grown objects

| Quantity | Formula | Unit |
|---|---|---|
| Volume | V = \|ĉ\|·v_x v_y v_z | mm³ |
| Surface area | A = area of the marching-cubes isosurface of ĉ at level 0.5, with spacing v | mm² |
| Thickness | t = 2V/A (exact for a thin slab, `02` Eq. 10.3) | mm |
| Extent | ‖(ptp(ĉ) + 1)∘v‖₂ (bounding-box diagonal) | mm |
| Growth ratio | \|ĉ\|/\|c\| | ratio |
| In/out contrast | med I(ĉ) / med I(ring at 1–2 mm outside ĉ) | ratio |

**Thickness bias.** On a staircase voxel surface, marching cubes over-estimates A slightly. For objects one voxel thick in z, t is bounded below by about the resolution. *Thickness is not identifiable below the voxel size.* This is confirmed by the synthetic TAL Rev1, where thickness was not recovered.

## 4. Grading growth (score_css)

Seeds = the accepted candidates. grown = binary_propagation(seeds, mask = D ∩ {EDT(·; seeds) ≤ 5 mm}), with 6-connectivity. This is a simpler, watershed-free equivalent used for grading.

## 5. Surface involvement

Surface voxels: Σ = {x ∈ C_x : x has a 6-neighbour ∉ T}, i.e. cortex facing non-tissue. Covered: Σ_cov = Σ ∩ {EDT(·; grown) ≤ 1.5 mm}.

a_vox = (v_x v_y v_z)^{2/3}; surface_pct(h) = 100·|Σ_cov ∩ h| / |Σ ∩ h|, for each hemisphere h.   **(7.6)**

a_vox is the area of a cube face of equal volume. **The estimate is approximate**: it counts voxel faces, not the true pial area. It is a relative measure within a scan.

## 6. Sulcal assignment (Destrieux)

For a focus F with hemisphere h, a Destrieux *sulcal* label s is assigned to F if, within 4 mm of F (EDT ≤ SULC_MM = 4):

n_s ≥ 3 voxels, and (n_s/n_total ≥ 0.15 or n_s·Πv ≥ 20 mm³).   **(7.7)**

**Foci.** Accepted pieces within MERGE_MM = 3 mm (minimum surface distance) form one focus. Pieces within ADJ_MM = 10 mm form one cluster.

**Adjacency.** Two sulci are adjacent if (a) their label masks touch after a 2-iteration 26-dilation, or (b) both touch a common gyral label.

## 7. Grading

**Hemisphere score (sulcal route):**

G_h = 0 if there are no foci; 1 if |S_h| ≤ 3 and the adjacency graph on S_h has one connected component; 2 otherwise.   **(7.8)**

Here S_h is the set of sulci involved in hemisphere h. The total is G = G_L + G_R ∈ {0, …, 4}.

**Euclidean fallback** (used when Destrieux labels are unavailable, which was the case in **116 of 117** exams in the recovery set): G_h = 1 if there is one 10 mm cluster containing ≤ 3 foci, otherwise 2.   **(7.9)**

**Interpretation.**
- The Euclidean route approximates "≤ 3 adjacent sulci" by spatial clustering.
- It cannot distinguish two foci in adjacent sulci 12 mm apart (true grade 1) from two foci in non-adjacent sulci 12 mm apart (true grade 2). Both give grade 2.
- It therefore biases the grade upward for spread focal cSS.

**Category:**
- absent;
- focal (≤ 3 units);
- disseminated (> 3).

The unit is sulci, following STRIVE-2.

**ICH proximity.** When a haemorrhage is drawn, foci whose sulci are fewer than 2 unaffected sulci away from the ICH sulci (shortest hop count − 1 < 2) are excluded as contiguous with the ICH. Foci exactly 2 away are flagged for checking. This applies the Boston v2.0 rule (≥ 3 sulci) as implemented.

## 8. 2-D vs 3-D

| Operation | Dimensionality | Reason |
|---|---|---|
| Sato ridge | 2-D per axial slice | v_z ≈ 3 mm ≫ ridge scale |
| Hessian measures, EDT, components, growth | 3-D with anisotropic spacing | physical distances |
| Edge band, skeleton radius | 2-D | through-plane undersampling |
| LUMOS patches | resampled 0.5 mm in the local frame | surface-aligned |

All 3-D distances use mm spacing, so they are correct for anisotropic voxels. However, shape descriptors of objects only 1–2 slices thick are dominated by v_z.
