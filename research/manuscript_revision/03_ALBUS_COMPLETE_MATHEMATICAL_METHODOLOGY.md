# 03 — ALBUS: complete mathematical methodology of the rule-based candidate generator

**What ALBUS is.** ALBUS is a deterministic sequence of image operations. It takes one SWI or T2*-GRE volume, together with the anatomical labels registered to it, and returns a set of candidate objects 𝒞. For each candidate it also returns a measurement vector, a set of rule flags and a rank score s4.

ALBUS does not learn anything. Every number below is a fixed constant of the ruleset (`scripts/detect_css.py`, ruleset v4.18/v4.19).

**Production configuration (`app/css_app.py:103–126`):** CSS_V53 = 1, CSS_ZONE2 = 1, CSS_CONF = 0, CSS_E12_INPUTS = 1, CSS_SOFT_RULES = 1, CSS_SOFT_RULES_ORDER = 1, CSS_ZONE_WM_MM = 4, CSS_SOFT_E1_CORE = 1; P24_SOFT_GATES = False.

Notation: `02` Table 1. The equation tags follow `02`.

---

## 4.1 Darkness normalisation

**Purpose.** cSS is darker than the adjacent cortex. Absolute SWI intensity is not comparable between scanners, coils or slices (there are bias fields), so darkness is measured as a robust z-score *relative to the local cortex*.

**Step 1 — clip bright outliers.** h = P_99.5(I | B); I_c = min(I, h).   **(4.1)**
**Step 2 — global cortical statistics.** Over the cortex voxels with signal, c = {I_c(x) : x ∈ C_x, I(x) > 0}:
μ = med(c), s = 1.4826·med|c − μ| + 10⁻⁶.   **(4.2)**

**Step 3 — local reference by normalised convolution.** For a reference mask Rm and G = G_{σ=10 mm} (anisotropic in voxels, Eq. 2.1):

ref(x) = [G ∗ (I_c·𝟙_Rm)](x) / [G ∗ 𝟙_Rm](x)  if [G ∗ 𝟙_Rm](x) > 0.05, otherwise μ.   **(4.3)**

This is a Gaussian-weighted mean of the reference voxels only, so CSF and white matter do not bias it.

**Step 4 — two passes.**
- Pass 1: Rm₁ = C_x, minus a 4 mm rim around any drawn intracerebral haemorrhage. z₁ = (I_c − ref₁)/s.
- Pass 2: Rm₂ = C_x ∩ {z₁ > −2}, which removes dark cortex (including cSS itself) from its own reference. z = (I_c − ref₂)/s.   **(4.4)**

The robust scale s is global; only the centre is local. The global z_glob = (I_c − μ)/s is also kept.

**Why two passes.** In pass 1, extensive cSS lowers ref₁, so cSS appears *less* dark relative to it (self-masking). Pass 2 removes voxels with z₁ ≤ −2 from the reference, which approximately removes the lesion from its own reference.

**Worked example (synthetic).** Cortex intensities near a lesion: 100 ± 8 (s ≈ 8 after scaling). Lesion voxels: 60. 30 % of the reference neighbourhood is lesion.
- Pass 1: ref₁ ≈ 0.7·100 + 0.3·60 = 88, so z₁ = (60 − 88)/8 = −3.5.
- Pass 2: the lesion is excluded, ref₂ ≈ 100, so z = (60 − 100)/8 = −5.0.

The lesion passes z_thr = −2.5 in both passes, but pass 2 restores its true contrast.

**Regional reference.** For each label with ≥ 200 voxels, the module keeps the sorted values, the median and 1.4826·MAD. The feature region_z = (med_c − med_label)/MAD_label.   **(4.5)**

## 4.2 Geometry and the search zone

- Tissue T = fill_holes(B ∩ {L > 0} ∩ ¬CSF).
- Signed pial distance d_p (Eq. 9.2).
- Normal n (Eq. 9.3).

**Pial shell.** Z_s = B ∩ {−3.5 ≤ d_p ≤ 4.0 mm} ∩ ¬W. Then, to cover the mask edge, Z_s ← Z_s ∪ (E ∩ ¬W), where E is the brain minus its 2 mm in-plane erosion.   **(4.6)**

**Mask rim exclusion.** Rim = B ∩ {EDT(x; ¬B) < 3 mm}. Zone Z = Z_s ∩ ¬Rim.   **(4.7)**
**Generation zone.** Z_g = Z ∪ (B ∩ ¬Rim ∩ W ∩ {EDT(x; Z) ≤ 4 mm}) when ZONE_WM_MM = 4. This is the production setting; it admits lesions that dip up to 4 mm into the white-matter labels.   **(4.8)**

**Interpretation.** cSS lies on the pial surface, so the zone is a band 3.5 mm into tissue and 4 mm into the CSF. The rim exclusion removes the brain-mask boundary, where susceptibility artefacts from air and bone dominate. *Consequence:* a lesion lying entirely within 3 mm of the mask edge cannot be generated. "Zone" accounts for 29 of the 65 marked lesions that were never generated (`09` §19.4).

## 4.3 Ridge response

For each axial slice k, Sato (Eq. 7.1) is applied to I_f[:, :, k] (I_c after optional smoothing). The scales in pixels are

σ_px = max(0.5, σ_mm / √(v_x v_y)), with σ_mm ∈ {0.6, 1.2, 1.8}.   **(4.9)**

The filter is 2-D because v_z ≫ v_x in most of the cohort (3 mm slices): through-plane derivatives at sub-voxel scales are not meaningful.

## 4.4 Seed definition and hysteresis

Thresholds are taken over the shell (Eq. 4.6):
r_hi = P_{r_pct}(R | Z_s), with r_pct = 85; r_lo = P_80(R | Z_s).   **(4.10)**

Strong = Z_g ∩ {z < z_thr} ∩ {R > r_hi}, with z_thr = −2.5.
Weak = Z_g ∩ {z < −2.0} ∩ {R > r_lo}.   **(4.11)**

**Hemisphere split.** x ∈ left if EDT(x; ¬L_mask) ≤ EDT(x; ¬R_mask).

**Hysteresis.** Within each hemisphere, label Weak with 26-connectivity into components {w_j}. The seed set is

S = ⋃ { w_j : w_j ∩ Strong ≠ ∅ }.   **(4.12)**

**Why hysteresis.** A cSS line has a dark, ridge-like core (strong) and fainter extensions (weak). Hysteresis keeps the extensions only when they are connected to a convincing core, so isolated faint noise is discarded. See Figure 5.

Each voxel also stores a GEN bit-code of its generation status:

| Bit | Meaning |
|---|---|
| 1 | in zone |
| 2 | in rim |
| 4 | WM/deep |
| 8 | z < −2 |
| 16 | z < z_thr |
| 32 | R > r_lo |
| 64 | R > r_hi |
| 128 | kept |

This code is used to explain why a marked lesion was not generated.

## 4.5 Components and merging

**Gap merge.** Let lab be the component label map of S. Voxels within g/2 of any component are joined:

N = {x : EDT(x; lab ≠ 0) ≤ g/2}, with g = min(max(3, 2·v_z), 4) mm,   **(4.13)**

and N is relabelled per hemisphere. A merged group whose bounding-box diagonal

D = ( Σ_a ((max_a − min_a)·v_a)² )^{1/2}   **(4.14)**

exceeds 40 mm is *undone*: the original pieces are kept separate.

**E12 band.** After the first pass, any object with V > 3000 mm³ is flagged as a "band" object (rule E12).

**V53 anatomical second merge.** Two objects are joined when all of the following hold:
1. they have the same majority aparc code (≥ 1000), within a 2-voxel dilation;
2. their gap is ≤ 5 mm (EDT ≤ 2.5 from each side);
3. no path between them crosses W;
4. the merged extent stays ≤ 80 mm.

**Outputs written for downstream modules.**
- Dark support D = Z ∩ {z < −1.5}. This is the growth domain for segmentation (`07`).
- d_p.

## 4.6 Gates, 3-D Hessian measures and the rule catalogue

### 4.6.1 3-D Hessian (for measurement, not for generation)

At the voxels with B ∩ {z < −2} ∩ {d_p > −3.5}, plus all object voxels:

H_ab(σ) = σ²·∂_a∂_b(G_σ ∗ I_f) / (v_a v_b)  (derivatives per mm), σ ∈ {0.8, 1.6} mm.   **(4.15)**

The eigenvalues are ordered by |λ|. Of the two scales, the one with the larger λ3 is kept. For λ3 > 0:
- TUBE = |λ2|/|λ3|;
- ALIGN = |e3·n|.

Vessel network: vnet = {z < −2} ∩ {TUBE > 0.5} ∩ {d_p > −1.5}.

White-matter vessels:
- voxels with (I_c − μ_WM)/s < −3 within 18.5 mm of the surface;
- they are tubular when |λ1|/λ3 < 0.5;
- pieces count if they are ≥ 3 mm long.

### 4.6.2 Hard gates (always removing)

| Gate | Condition (object removed if) | Meaning |
|---|---|---|
| G1 | V < 25 mm³ | too small to grade |
| G2 | not (n_slices ≥ 2 or n_slices·v_z ≥ 2.4 mm) | single thin slice: likely noise |
| G3 | elongation (major/minor axis) < 2, single-piece objects only | blob, not a line |
| G4 | no cortex label within a 2-voxel dilation (unless infratentorial) | not cortical |

G0 (< 5 voxels) applies only when soft gates are on; it is off in production.

### 4.6.3 Per-object measurements used by the rules and the score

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
| extent | bounding-box diagonal (Eq. 4.14) | mm |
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

**Interpretation.** Tram-tracking means bilateral dark lining of a sulcus with brighter CSF between: a classic cSS pattern (`09` §5). A vein inside a sulcus fills the midline and fails condition (ii).

### 4.6.4 Full rule catalogue (Table 4)

Rules are evaluated in this order. In **production (soft rules)**, only E1 (when ≥ 50 % of the core is infratentorial), E16 and the hard gates remove objects. All other rules only *flag* an object; flagged objects are ranked after unflagged ones.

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

**Declared gap.** E8's "artefact zone" and E22's plane fit are defined procedurally over many lines of code. They are given here operationally with code pointers (`13`), not in closed form.

## 4.7 The rank score score_v4

**Purpose.** score_v4 orders the candidates of one exam. It is *not* a probability.

on_surf = exp(−((pdist + 0.5)/1.5)²)   (peaks when the median lies 0.5 mm inside the tissue)   **(4.16)**
sheet = 1 − τ  (τ := 0.5 if undefined)   **(4.17)**

s4 = √max(depth, 0) · (0.25 + on_surf) · (0.25 + sheet) · (0.5 + α) · (1 + tram)   **(4.18)**

Here α := 0.5 if undefined and tram := 0 if undefined. The score is then multiplied by penalties:

| Condition | Factor |
|---|---|
| artefact zone | × 0.5 |
| median distance to the midline < 5 mm | × 0.7 |
| n_slices·v_z > 40 mm (long through-plane object) | × 0.5 |
| infratentorial | × 0.3 |
| optional FLAIR check | × 0.5 |

**Design of the factors.**
1. **√depth** gives diminishing returns to darkness, because very dark objects are often artefacts or haematomas.
2. **The 0.25 floors** stop a single absent property (for example τ = 1) from zeroing the score. The score is a soft AND.
3. **(0.5 + α)** ranges over [0.5, 1.5]: surface-aligned curvature can triple the factor relative to perpendicular curvature.
4. **(1 + tram)** can double the score for perfect tram-tracking.

**Order-statistic view.** Only the *ranks* of s4 within and across exams are used downstream: the learned recalibration logit = a + b·log(s4 + 0.05) with b ≥ b_min is monotone. So any monotone transform of Eq. 4.18 would give identical ALBUS AUCs. The multiplicative form is equivalent to an additive log-score:

log s4 = ½·log depth + log(0.25 + on_surf) + log(0.25 + sheet) + log(0.5 + α) + log(1 + tram) + Σ log penalties.   **(4.19)**

That is a hand-weighted linear model in transformed features with all weights fixed at 1 (½ for depth). This explains why a learned linear model over the same and more features (NOX) gains discrimination: AUC 0.707 → 0.910 (`09` §19.1).

**Worked synthetic example.** Candidate A:
- depth = 4.0, pdist = −0.5 mm, so on_surf = 1;
- τ = 0.2, so sheet = 0.8;
- α = 0.9;
- tram = 0.5;
- no penalties.

s4 = 2 · 1.25 · 1.05 · 1.4 · 1.5 = **5.51**.

Candidate B (vein-like):
- depth = 4.0, pdist = 2.0, so on_surf = exp(−(2.5/1.5)²) = 0.062;
- τ = 0.8, so sheet = 0.2;
- α = 0.3;
- tram undefined (0);
- midline penalty ×0.7.

s4 = 2 · 0.312 · 0.45 · 0.8 · 1 · 0.7 = **0.157**.

The ratio is about 35. All six factors contribute, and none alone decides.

Second score s3 = depth · (0.25 + contact) · log1p(V), with penalties. It is recorded but not used by the Percival score.

## 4.8 What ALBUS outputs (per candidate)

- the voxel set;
- the measurements in 4.6.3;
- rule flags;
- s4, s3;
- hemisphere;
- GEN codes;
- the work maps D and d_p (consumed by refine / score_css).

**Exit codes:**
- 5: registration failed on the T1 route;
- 3: QC strict failure.
