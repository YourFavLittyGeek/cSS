# Deliverable 3: Supplementary methods and technical documentation

*Supplement to: "A Reproducible Computational Method for Identifying Candidate Cortical Superficial Siderosis on Susceptibility-Sensitive MRI."*

Corrections from the audit (Deliverable 1) have been applied. Items marked AUTHOR VERIFICATION REQUIRED are unresolved. Equation tags: [T] textbook; [I] implementation; [E] equivalent.


# S1. MRI physics of susceptibility-sensitive imaging

**Symbols and units:**

| Symbol | Meaning | Unit |
|---|---|---|
| S | gradient-echo magnitude signal | a.u. |
| S0 | signal at TE = 0 | a.u. |
| TE | echo time | s or ms |
| T2*, R2* = 1/T2* | effective transverse relaxation time and rate | s, s⁻¹ |
| R2′ | contribution of mesoscopic field inhomogeneity | s⁻¹ |
| χ, Δχ | volume magnetic susceptibility (SI) and its difference from the surroundings | ppm, dimensionless |
| B0 | main field | T |
| ΔB | local field perturbation | T |
| γ | gyromagnetic ratio, 2.675·10⁸ rad s⁻¹ T⁻¹ | rad s⁻¹ T⁻¹ |
| φ | phase | rad |
| a | source radius | mm |
| r, θ | distance and angle relative to B0 | mm, rad |

1. **Signal decay.** For a gradient echo, S(TE) = S0·exp(−TE·R2*), with R2* = R2 + R2′.  (S1.1) [textbook]
2. **Susceptibility perturbation.**
   - Hemosiderin and ferritin iron are paramagnetic (Δχ > 0 relative to tissue).
   - For a sphere, the field outside is ΔB(r, θ) = (Δχ/3)·B0·(a/r)³·(3cos²θ − 1).  (S1.2) [textbook dipole field; a thin sheet or a cylinder has a different geometry factor]
   - For an infinitely long cylinder at angle θ to B0, the field inside is ΔB_in = (Δχ/6)·B0·(3cos²θ − 1).  (S1.3) [textbook]
3. **Dephasing.** The phase accumulated at TE is φ(r) = γ·ΔB(r)·TE.  (S1.4) The magnitude of a voxel is |∫_voxel ρ(r)e^{iφ(r)}dr| / ∫ρ. It falls when φ varies by about π or more within the voxel.
4. **Blooming.** Setting γ·ΔB(r_b)·TE ≈ π in (S1.2) gives r_b ≈ a·(γ·Δχ·B0·TE/(3π))^{1/3}·|3cos²θ − 1|^{1/3}.  (S1.5) [order-of-magnitude derivation] The apparent size therefore grows with the cube root of Δχ·B0·TE: doubling B0 enlarges r_b by 2^{1/3} ≈ 1.26.
5. **Partial volume.** A voxel of volume V_vox containing tissue fractions α_t gives I = Σ α_t I_t.  (S1.6) A sheet of thickness d in a slice of thickness h has α ≈ d/h. For d = 0.5 mm and h = 3 mm, α ≈ 0.17, so the contrast falls about six-fold unless blooming enlarges the effective thickness.
6. **SWI vs GRE.**
   - SWI multiplies the magnitude by a phase mask derived from high-pass-filtered phase (typically raised to the power 4). This darkens paramagnetic structures further, and SWI usually uses 3-D acquisitions with thinner partitions.
   - T2*-GRE is often 2-D with thicker slices.
   - Both appear in this cohort. The sequence type was recorded as an acquisition descriptor (acq_seq_swi).
   - The exact SWI processing of each scanner was not recorded [AUTHOR VERIFICATION REQUIRED].
7. **Consequences for measurement.** Every Percival feature is an apparent measurement or an engineered transform of one, not a physical quantity (χ, R2*). Darkness, apparent width, volume and tram-tracking depend on B0, TE, voxel size, orientation (S1.2–S1.3) and reconstruction. In this cohort field strength and slice thickness are confounded (1.5 T examinations mostly have 3 mm slices), so their effects cannot be separated.


## S1.8 Notation and mathematical foundations


This document fixes every symbol before it is used anywhere in the revision. Equations are tagged:

- **[T]**: textbook definition;
- **[I]**: as implemented, with a code pointer in S10;
- **[E]**: equivalent to the implementation up to discretisation.

### 1. Notation table (Table 1)

| Symbol | Meaning | Unit / type |
|---|---|---|
| Ω ⊂ ℤ³ | voxel grid of one examination | index set |
| x = (i, j, k) | voxel index; k = axial slice | — |
| v = (v_x, v_y, v_z) | voxel spacing | mm |
| I(x) | SWI (or T2*-GRE) magnitude intensity | arbitrary units (a.u.) |
| B ⊂ Ω | brain mask | set |
| L(x) | anatomical label (SynthSeg / FreeSurfer aparc codes) | integer |
| T | tissue mask = fill_holes(B ∩ {L>0} ∩ ¬CSF) | set |
| C_x | cortex mask = {L ≥ 1000} ∪ {L ∈ {3, 42}} | set |
| W | white-matter and deep-nucleus mask | set |
| EDT(x; A) | Euclidean distance (mm) from x to the nearest voxel of A, using spacing v | mm |
| d_p(x) | signed pial distance: positive outside tissue (CSF side), negative inside | mm |
| n(x) | outward unit surface normal | unit vector |
| G_σ | 3-D Gaussian kernel of standard deviation σ (mm) | — |
| μ, s | cortical median and robust scale (1.4826·MAD) | a.u. |
| z(x) | normalised darkness (robust z relative to the local cortex) | dimensionless (SD units) |
| H(x) | Hessian matrix of the smoothed image | a.u./mm² |
| λ1, λ2, λ3 | Hessian eigenvalues, ordered by \|λ1\| ≤ \|λ2\| ≤ \|λ3\| | a.u./mm² |
| e1, e2, e3 | the corresponding eigenvectors | unit vectors |
| R(x) | Sato ridge response (2-D, per slice) | a.u. |
| P_q(·\|A) | q-th percentile of a map over set A | same as the map |
| 𝒞 = {c_1 … c_N} | candidates (connected voxel sets) of one exam | sets |
| V(c) | volume = \|c\|·v_x v_y v_z | mm³ |
| A(c) | surface area (marching cubes) | mm² |
| f(c) ∈ ℝ^p | NOX feature vector of candidate c | mixed |
| s4(c) | ALBUS score_v4 | dimensionless, ≥ 0 |
| ℓ_k(c) | log-odds output of component k ∈ {math, char, image} | logit |
| m_k(c) ∈ {0,1} | missing indicator of component k | binary |
| p(c) | calibrated probability that c is cSS | [0, 1] |
| S(c) = 100·p(c) | displayed Percival score | 0–100 |
| y(c) ∈ {0,1} | reference label (R1 call = cSS) | binary |
| g(c) | patient identifier (grouping unit) | categorical |
| F(c) | outer cross-validation fold of the patient g(c) | integer |
| w(c) | patient weight min(1, 20/n_{g(c)}) | [0, 1] |
| σ(t) = 1/(1+e^{−t}) | logistic function | — |

### 2. Image model

An examination is a scalar field I: Ω → ℝ₊ sampled on an anisotropic grid with physical position r(x) = (i·v_x, j·v_y, k·v_z). A typical 1.5 T protocol has v_z = 3 mm and in-plane 0.9 mm, so every operator that is isotropic in millimetres has to be converted to voxels anisotropically:

σ_vox,a = σ_mm / v_a,  a ∈ {x, y, z}.   **(2.1)** [I]

A candidate is a finite voxel set c ⊂ Ω. The set of candidates for one exam is 𝒞 = {c_1, …, c_N}, with c_i ∩ c_j = ∅.

### 3. Physical quantity, apparent measurement, engineered feature

| Level | Example | Depends on |
|---|---|---|
| Physical quantity | magnetic susceptibility χ (ppm); transverse relaxation rate R2* = 1/T2* (s⁻¹) | tissue |
| Apparent measurement | SWI magnitude I(x); apparent lesion width | tissue, plus TE, B0, voxel size, orientation, reconstruction |
| Engineered feature | z(x), R(x), s4, NOX features | apparent measurement, plus the algorithm and its parameters |

Gradient-echo signal: S(TE) = S0·exp(−TE·R2*).   **(3.1)** [T]

The field perturbation around a susceptibility source scales with Δχ·B0. For a sphere of radius a, the dipole field outside is

ΔB(r, θ) = (Δχ/3)·B0·(a/r)³·(3cos²θ − 1).   **(3.2)** [T]

The phase accrued at echo time TE is φ = γ·ΔB·TE.   **(3.3)** [T]

Intra-voxel dephasing reduces |S| wherever φ varies by about π within a voxel. That defines an apparent ("blooming") radius r_b with

r_b ∝ a·(Δχ·B0·TE)^{1/3}.   **(3.4)** [T]

Consequence: apparent cSS width and darkness grow with B0 and TE. None of the Percival features is a physical quantity. This is why acquisition variables (TE, B0, slice thickness, SWI vs GRE) are recorded and examined as possible shortcuts (main text).

Partial volume: a voxel's measured intensity is a volume-weighted mixture, I = Σ_t α_t·I_t with Σ α_t = 1.   **(3.5)** [T]

A 0.5 mm haemosiderin layer in a 3 mm slice is therefore strongly diluted. This is the main reason for the lower 1.5 T / 3 mm performance.

### 4. Robust statistics

Median μ = med(A). MAD = med|a − μ|. The robust scale is s = 1.4826·MAD, which equals σ for Gaussian data.   **(4.1)** [T]
Robust z: z = (I − μ)/s.   **(4.2)** [T]

### 5. Gaussian filtering and derivatives

(G_σ ∗ I)(r) = ∫ I(r − u)·(2πσ²)^{−3/2}·exp(−‖u‖²/(2σ²)) du.   **(5.1)** [T]

The derivative of the smoothed image equals the image convolved with the derivative of the Gaussian:

∂_a(G_σ∗I) = (∂_a G_σ) ∗ I.   **(5.2)** [T]

Gradient ∇I_σ = (∂_x, ∂_y, ∂_z)(G_σ∗I). Scale-normalised Hessian:

H_σ = σ²·[∂_a∂_b(G_σ∗I)]_{a,b}.   **(5.3)** [T; implemented with σ in mm and derivatives per mm, see the main text]

### 6. Hessian eigen-analysis

H is symmetric, so H = Σ λ_i e_i e_iᵀ with real λ_i and orthonormal e_i. Order the eigenvalues as |λ1| ≤ |λ2| ≤ |λ3|. For a **dark** structure (an intensity minimum), the curvature across the structure is positive. Idealised shapes:

| Structure | Eigenvalue pattern (dark) | Example |
|---|---|---|
| Plate / sheet | λ1 ≈ λ2 ≈ 0, λ3 ≫ 0 | cSS lying on the cortex |
| Tube / line | λ1 ≈ 0, λ2 ≈ λ3 ≫ 0 | vein |
| Blob | λ1 ≈ λ2 ≈ λ3 ≫ 0 | microbleed |

The **tube ratio** τ = |λ2|/|λ3| ∈ [0, 1] is near 0 for a sheet and near 1 for a tube.   **(6.1)** [I]
Surface alignment: a = |e3·n|, the cosine between the direction of strongest curvature and the pial normal. A sheet lying on the cortex has a ≈ 1.   **(6.2)** [I]

### 7. Sato ridge filter (2-D, per slice)

For each scale σ, compute the 2-D Hessian eigenvalues of the slice, μ1 ≤ μ2. With `black_ridges=True` the image is negated, so dark lines give a large positive response:

R_σ(x) = σ²·max(0, λ_max(H_σ I)(x)) = σ²·max(0, −λ_min(H_σ(−I))(x)), and R = max_σ R_σ.   **(7.1)** [E — skimage `sato`; see S10]

### 8. Connected components and morphology

Two voxels are 26-connected if ‖x − x′‖_∞ = 1, and 6-connected if ‖x − x′‖₁ = 1. Connected-component labelling partitions a binary set into maximal connected subsets. Dilation: A ⊕ S = {x + s : x ∈ A, s ∈ S}. Erosion A ⊖ S. Closing (A ⊕ S) ⊖ S. fill_holes fills the background components that do not touch the border.   [T]

### 9. Euclidean distance transform and signed distance

EDT(x; A) = min_{y∈A} ‖(x − y)∘v‖₂, where ∘ is the elementwise product with the spacing.   **(9.1)** [T]
d_p(x) = EDT(x; T) − EDT(x; ¬T).   **(9.2)** [I]

d_p > 0 outside tissue (in CSF or outside the brain) and d_p < 0 inside. Note: the code computes `EDT(~tissue) − EDT(tissue)` with scipy's convention, where EDT measures the distance *to the nearest zero*. That is the same as Eq. 9.2.
Surface normal: n = ∇(G_1mm ∗ d_p) / (‖∇(G_1mm ∗ d_p)‖ + 10⁻⁶).   **(9.3)** [I]

### 10. Shape descriptors

Coordinate covariance Σ_c = cov{r(x) : x ∈ c}, with eigenvalues γ1 ≥ γ2 ≥ γ3 and semi-axes a_i = √γ_i (mm).

Elongation_3d = a1 / max(a3, v_min/√12). Flatness_3d = a2 / max(a3, v_min/√12).   **(10.1)** [I]

The v_min/√12 floor is the SD of a uniform distribution over one voxel. It stops one-voxel-thick objects from giving infinite ratios.

Compactness = min(1, 36π·V²/A³). Sphericity = compactness^{1/3}.   **(10.2)** [I]

Equivalent sheet thickness (refine.py): t = 2V/A.   **(10.3)** [I]

For a thin slab of area a and thickness t, V = a·t and A ≈ 2a, so 2V/A = t exactly in the thin-slab limit.

### 11. Classifiers

Logistic model: p = σ(β0 + βᵀf). With patient weights w and an L2 penalty, the negative log-likelihood is

𝓛(β) = −Σ_i w_i [y_i log p_i + (1−y_i) log(1−p_i)] + (λ/2)‖β‖².   **(11.1)** [T/I]

This is minimised by iteratively re-weighted least squares (Newton's method):

β ← β + (Xᵀ W X + Λ)^{-1}(Xᵀ w∘(y − p) − Λβ), with W = diag(w_i p_i(1−p_i)).   **(11.2)** [I]

Convolutional layer (cross-correlation): z_{o}(u, v) = b_o + Σ_c Σ_{i,j=−1}^{1} W_{o,c,i,j}·X_c(u+i, v+j).   **(11.3)** [T/I]
ReLU(t) = max(0, t).

### 12. Order statistics (rationale for using percentiles)

For a random sample of size n with a continuous distribution F, the q-quantile estimator P_q is consistent, and its asymptotic variance is q(1−q)/(n·f(F⁻¹(q))²).   **(12.1)** [T]

The ridge thresholds r_hi = P_85(R | shell) and r_lo = P_80(R | shell) therefore adapt to each scan's own distribution of ridge responses. They do not require an absolute R scale, which differs with field strength and reconstruction. The price is that **at most about 15 % of shell voxels exceed r_hi**. Fewer exceed it when there are ties: Sato responses contain many exact zeros, and if more than 85 % of shell voxels are 0, then P85 = 0 and only the voxels with R > 0 are selected. numpy uses linear-interpolation percentiles, whether or not the scan contains cSS. Detection therefore relies on the darkness and morphology constraints to suppress false positives (main text).

### 13. Discrimination and calibration (defined fully in the main text)

AUROC = P(score(c⁺) > score(c⁻)) + ½·P(=).   **(13.1)** [T]
Calibration model: logit P(y = 1 | ℓ) = a + b·ℓ. Perfect calibration has a = 0, b = 1.   **(13.2)** [T]


# S2. Image preprocessing (in order)

| Step | Purpose | Definition | Input → output | Parameters | Assumptions | Failure modes |
|---|---|---|---|---|---|---|
| 1. Series selection | identify the susceptibility magnitude series | DICOM ImageType / series description | DICOM → NIfTI I, spacing v | — | correct header tags | wrong series (phase, minIP) |
| 2. Header capture | record acquisition | sequence, TE, TR, B0, manufacturer, slice thickness | header → acquisition record | — | complete headers | missing TE/B0 (acq_*_missing = 1) |
| 3. Anatomy | labels L | T1 route: SynthSeg on T1, registered to I; or SWI-only route | T1/I → L on the I grid | — | registration adequate | registration failure → exit 5 (T1 route) |
| 4. Brain mask | B | from labels / skull strip | L → B | — | — | mask errors at the vertex / skull base |
| 5. Tissue, cortex, WM | T, C_x, W | T = fill_holes(B ∩ L>0 ∩ ¬CSF); C_x = L≥1000 ∪ {3, 42}; W = WM + deep-nucleus labels | L → masks | label sets in the code | aparc conventions | label shift across the cortex/WM boundary (main cause of outside-band misses) |
| 6. Signed distance | d_p | EDT(x; T) − EDT(x; ¬T), in mm | T → d_p | spacing v | T is the tissue boundary | sulcal CSF not resolved on thick slices |
| 7. Normal | n | ∇(G_1mm ∗ d_p)/‖·‖ | d_p → n | σ = 1 mm, ε = 10⁻⁶ | smooth surface | unstable at thin gyri |
| 8. Intensity clip | remove outliers | I_c = min(I, P_99.5(I \| B)) | I → I_c | 99.5 | — | — |
| 9. Robust scale | s | 1.4826·MAD over the cortex | I_c, C_x → μ, s | — | cortex mostly normal | extensive cSS inflates the MAD |
| 10. Local reference (2 passes) | ref | normalised Gaussian convolution, σ = 10 mm; pass 2 excludes z₁ ≤ −2 | I_c, C_x → z | 10 mm, 0.05 support, −2 | slowly varying bias | REF_OK false where the support is < 0.05 (falls back to μ) |


# S3. ALBUS rule-based detector (production configuration v4.18/4.19 with soft rules)

**Production versus experimental.** Production environment: V53, ZONE2, E12_INPUTS, SOFT_RULES (+ORDER), ZONE_WM_MM = 4, SOFT_E1_CORE; CONF = 0. Experimental (off): CONF/E30, STRUCT (E28/E29), mimic classifier (E10/E11), soft gates (G0). **E8 and E22 are given operationally only: AUTHOR VERIFICATION REQUIRED.** The catalogue is not a complete closed-form specification.

**What ALBUS is.** ALBUS is a deterministic sequence of image operations. It takes one SWI or T2*-GRE volume, together with the anatomical labels registered to it, and returns a set of candidate objects 𝒞. For each candidate it also returns a measurement vector, a set of rule flags and a rank score s4.

ALBUS does not learn anything. Every number below is a fixed constant of the ruleset (`scripts/detect_css.py`, ruleset v4.18/v4.19).

**Production configuration (`app/css_app.py:103–126`):** CSS_V53 = 1, CSS_ZONE2 = 1, CSS_CONF = 0, CSS_E12_INPUTS = 1, CSS_SOFT_RULES = 1, CSS_SOFT_RULES_ORDER = 1, CSS_ZONE_WM_MM = 4, CSS_SOFT_E1_CORE = 1; P24_SOFT_GATES = False.

Notation: S1.8 Table 1. The equation tags follow S1.8.

---

### 4.1 Darkness normalisation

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

### 4.2 Geometry and the search zone

- Tissue T = fill_holes(B ∩ {L > 0} ∩ ¬CSF).
- Signed pial distance d_p (Eq. 9.2).
- Normal n (Eq. 9.3).

**Pial shell.** Z_s = B ∩ {−3.5 ≤ d_p ≤ 4.0 mm} ∩ ¬W. Then, to cover the mask edge, Z_s ← Z_s ∪ (E ∩ ¬W), where E is the brain minus its 2 mm in-plane erosion.   **(4.6)**

**Mask rim exclusion.** Rim = B ∩ {EDT(x; ¬B) < 3 mm}. Zone Z = Z_s ∩ ¬Rim.   **(4.7)**
**Generation zone.** Z_g = Z ∪ (B ∩ ¬Rim ∩ W ∩ {EDT(x; Z) ≤ 4 mm}) when ZONE_WM_MM = 4. This is the production setting; it admits lesions that dip up to 4 mm into the white-matter labels.   **(4.8)**

**Interpretation.** cSS lies on the pial surface, so the zone is a band 3.5 mm into tissue and 4 mm into the CSF. The rim exclusion removes the brain-mask boundary, where susceptibility artefacts from air and bone dominate. *Consequence:* a lesion outside the band cannot be generated. In the free-read analysis, 29 of the 65 never-generated **R2** lesions were outside the zone. Their marks lay in white-matter/deep-nucleus labelled voxels (37 of 50 marks) or just beyond the pial band (13). **None lay at the mask rim** (S9.2).

### 4.3 Ridge response

For each axial slice k, the Sato filter is applied. For a dark ridge, the curvature of I across the ridge is positive, so the per-scale response is R_σ = σ²·max(0, λ_max(H_σ I)) = σ²·max(0, −λ_min(H_σ(−I))). Both forms are identical. (A statement that uses "the larger eigenvalue of the Hessian of the negated image" is incorrect.) The exact eigenvalue combination and normalisation of the installed scikit-image version must be confirmed by the authors. It is applied to I_f[:, :, k] (I_c after optional smoothing). The scales in pixels are

σ_px = max(0.5, σ_mm / √(v_x v_y)), with σ_mm ∈ {0.6, 1.2, 1.8}.   **(4.9)**

The filter is 2-D because v_z ≫ v_x in most of the cohort (3 mm slices): through-plane derivatives at sub-voxel scales are not meaningful.

### 4.4 Seed definition and hysteresis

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

### 4.5 Components and merging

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
- Dark support D = Z ∩ {z < −1.5}. This is the growth domain for segmentation .
- d_p.

### 4.6 Gates, 3-D Hessian measures and the rule catalogue

#### 4.6.1 3-D Hessian (for measurement, not for generation)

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

#### 4.6.2 Hard gates (always removing)

| Gate | Condition (object removed if) | Meaning |
|---|---|---|
| G1 | V < 25 mm³ | too small to grade |
| G2 | not (n_slices ≥ 2 or n_slices·v_z ≥ 2.4 mm) | single thin slice: likely noise |
| G3 | elongation (major/minor axis) < 2, single-piece objects only | blob, not a line |
| G4 | no cortex label within a 2-voxel dilation (unless infratentorial) | not cortical |

G0 (< 5 voxels) applies only when soft gates are on; it is off in production.

#### 4.6.3 Per-object measurements used by the rules and the score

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

**Interpretation.** Tram-tracking means bilateral dark lining of a sulcus with brighter CSF between: a classic cSS pattern (main text). A vein inside a sulcus fills the midline and fails condition (ii).

#### 4.6.4 Full rule catalogue (Table 4)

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
| (E23) | **no rule E23 exists in v4.18/v4.19**; identifiers are not contiguous | — | — |

**Declared gap.** E8's "artefact zone" and E22's plane fit are defined procedurally over many lines of code. They are given here operationally with code pointers (S10), not in closed form.

### 4.7 The rank score score_v4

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

This holds only on the domain depth > 0 (and therefore s4 > 0). If depth ≤ 0, then √max(depth, 0) = 0 and s4 = 0; the recalibration uses log(s4 + 0.05), which is finite everywhere. On that domain the form is a hand-weighted linear model in transformed features with all weights fixed at 1 (½ for depth). This explains why a learned linear model over the same and more features (NOX) gains discrimination: AUC 0.707 → 0.910 (main text).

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

### 4.8 What ALBUS outputs (per candidate)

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


# S4. NOX quantitative feature engine

**Inclusion in the evaluated model.** All features listed (NOX_V000 + NOX_ADDED + x1, x5 + 6 acquisition descriptors = 35) were inputs to the evaluated NOX (version v000-p22). The ablation without acquisition descriptors gave 0.917. x2 was excluded (ICC 0.19). Missing values: training-fold median.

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
| elongation_3d | a1/max(a3, v_min/√12) (Eq. 10.1) | ratio | line-likeness | M |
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

### Domain F — Acquisition descriptors (CHAR_NEW)

acq_te_ms, acq_field_t, acq_slice_mm, acq_seq_swi (1 for SWI, 0 for GRE), acq_te_missing, acq_field_missing.

These are *not* lesion properties. They are included so that the classifier can condition on protocol. Their effect was tested directly: AUC with them 0.910, without them 0.917. Acquisition descriptors alone predicting **patient** cSS status gave AUC 0.45 [0.34, 0.56]. That shows no detectable patient-level association, but it does not exclude a candidate-level shortcut (main text, Results).

### Feature sets

- NOX_V000 (9 features): darkness_z, edge_contrast, pial_dist_mm, cortex_frac, tram_frac, tube_ratio, elongation_3d, log_volume_mm3, local_cont_max_mm.
- NOX_ADDED (18 features): bank_frac, dual_contact_frac, surface_contact_frac_1mm, csf_adjacent_frac, sulcal_depth_mm, flatness_3d, sphericity, tortuosity, struct_thick_mm, cand_radius_med_mm, dark_frac_z3, darkness_z_p10, region_z, dark_cv, vessel_wm_mm, local_branch_points, rel_height, skull_frac.
- PREDICTORS: x1, x5 (x2 removed).
- Acquisition: the 6 features above. Version tag "v000-p22".

### Learner

1. **Imputation.** Missing values are replaced by the *training-fold* median (Preprocessor). Test-fold values are never used.
2. **Standardisation.** f̃_j = (f_j − m_j)/s_j, using training-fold statistics.
3. **Patient weights.** w_i = min(1, 20/n_{g(i)}), where n_g is the number of candidates of patient g. A patient with 43 candidates contributes the weight of about 20, so no single exam dominates.
4. **Fitting.** Minimise Eq. 11.1 by IRLS (Eq. 11.2). λ is chosen from a grid by inner patient-grouped cross-validation.
5. **Output.** ℓ_char(c) = β0 + βᵀf̃(c), out of fold.

### Reliability (ICC)

The ICC(2,1) is (MS_R − MS_E)/(MS_R + (k−1)MS_E + k(MS_C − MS_E)/n).   **(4.20)** [T]

**Declared gap.** A committed test–retest ICC exists only for x2 (0.19, which is why it was dropped). Per-feature ICCs for the other features are **not available** and must be measured on repeat or rescan data before any feature is interpreted as a biomarker.

### Mask dependence

Every position feature depends on T, C_x and d_p, so on the quality of the label registration. On the SWI-only route (23/117 exams), labels come from an SWI-native segmentation. These features are then less reliable, and the T1-only rules (E2, E3, E7, E8) do not fire.

### Multicollinearity

Expected highly correlated groups, by construction:
- {darkness_z, darkness_z_p10, dark_frac_z3};
- {pial_dist_mm, bank_frac, surface_contact_frac_1mm, csf_adjacent_frac};
- {elongation_3d, flatness_3d, sphericity};
- {struct_thick_mm, cand_radius_med_mm, log_volume_mm3};
- {local_cont_max_mm, x1, vessel_wm_mm}.

The L2 penalty stabilises the coefficients under collinearity, but individual β_j are **not interpretable** as independent effects. Interpretation should use grouped or permutation importance by domain. That analysis is proposed, not performed.


# S5. LUMOS architecture and training

**What LUMOS is.** LUMOS is a small convolutional network that reads image *pixels* around a candidate, rather than a feature table. It outputs a logit ℓ_image(c).

**Status: LUMOS is not part of the production score.** **Architecture-to-result map:** 3-channel SmallCNN, 1,425 parameters, swi2 input → ensemble AUROC 0.724. 7-channel DepthCNN, 1,713 parameters per member, depth1 input, 3-member ensemble → 0.793 (0.811 without Study-027); training AUROC 1.0; shuffled labels 0.45. The re-admission tests (+0.005 vs NOX; +0.012 [−0.001, +0.034] vs ALBUS + NOX) used depth1. Hardware: CPU. Software: pure NumPy. The frozen-v1 recipe has `image_kinds = []`. The paired re-admission test (§9) did not show a gain.

**Source:**
- `unified_engine/uengine/percival/cnn.py` (pure NumPy, CPU, deterministic seeds);
- `percival/lumos_depth.py`.

### 1. Input: the surface-aligned patch

For each candidate, a patch is resampled at 0.5 mm in a local frame:
- u: along the candidate;
- v: across the candidate, in the surface plane;
- n: outward normal.

The grid is U × V × N.

#### Input version lumos-swi3 / swi2 (`patch_maps`)

Ratio image ρ = I / med(I | valid). Three maps of size U × V:

M₀(u,v) = clip(min_n ρ, 0, 2) − 1   (minimum-intensity projection along n)   **(5.1)**
M₁(u,v) = clip(mean_n ρ, 0, 2) − 1   **(5.2)**
M₂(u,v) = mean_n 𝟙_c   (object footprint)   **(5.3)**

The maps are centre-cropped or padded to **3 × 49 × 25** (24.5 × 12.5 mm). In lumos-swi2 (new training), M₂ is set to 0: the footprint of a hand-drawn mark differs from a detector object's footprint, which would create a shortcut ("drawn outline = cSS").

**Known deficiency (why depth1 was built).** Projecting along n throws away *where* along the normal the dark signal lies. That depth position is exactly what separates cSS on the cortex from a vein in the CSF. Normalising each patch to its own median also discards absolute darkness.

#### Input version lumos-depth1 (`depth_maps`)

z = clip((I − ref)/s, −8, 4). ref is the median of the patch's cortex-label voxels outside the object; s is the scan's cortical scale (Eq. 4.2). Seven maps on the u × n plane, **7 × 49 × 17**:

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

Z¹_o = b¹_o + Σ_{c,i,j} W¹_{o,c,i,j} X_c(u+i, v+j); A¹ = ReLU(Z¹).   **(5.4)**
P_o(u,v) = max_{δu,δv∈{0,1}} A¹_o(2u+δu, 2v+δv).   **(5.5)**
Z², A² analogously. Then f_o = mean_{u,v} A²_o and f_{16+o} = max_{u,v} A²_o.   **(5.6)**
ℓ = W³ᵀ f + b³.   **(5.7)**

Initialisation is He: W ~ 𝒩(0, 2/fan_in), with biases 0.

**Receptive field.** Conv1 sees 3×3 px (1.5 mm). After the pool and conv2 it sees 8×8 px (4 mm). GMP then lets the network respond to the *most cSS-like* 4 mm sub-window anywhere in the patch.

### 3. Loss

Class-balanced weighted binary cross-entropy. With π the training prevalence:
- w_i = 0.5/π if y_i = 1;
- w_i = 0.5/(1−π) otherwise.

𝓛 = −Σ w_i[y_i log p_i + (1−y_i) log(1−p_i)] / Σ w_i + (λ/2)Σ_W ‖W‖², with λ = 10⁻⁴ (applied as a gradient term).   **(5.8)**

When balanced sampling is used (the ensemble), each epoch oversamples the minority class to equal counts and all w_i = 1.

### 4. Optimiser (Adam, as implemented)

m ← 0.9 m + 0.1 g; v ← 0.999 v + 0.001 g²;
θ ← θ − η·(m/(1−0.9ᵗ)) / (√(v/(1−0.999ᵗ)) + 10⁻⁸), with η = 3·10⁻³.   **(5.9)**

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

### 9. Results and the paired re-admission test

| Model | Candidate AUC |
|---|---|
| depth1 alone | 0.79 (0.81 without Study-027) |
| pixel model | 0.52–0.57 |

**Paired re-admission test L6.** The question: does adding ℓ_image to the frozen score improve candidate AUC?
- Statistic: Δ = AUC(with) − AUC(without), on the same out-of-fold candidates.
- 95 % CI from a patient-cluster bootstrap.
- Result: Δ = **+0.005 [−0.006, +0.023]**. The interval includes 0, so LUMOS stays off.

**Interpretation.** The image network learns something (0.79 alone), but what it learns is largely redundant with NOX. The likely reason is that NOX already measures darkness, position along n and shape explicitly. With about 139 positive candidates, a 1,425-parameter network cannot exceed a 30-feature regularised logistic model.

This is a **negative finding**, not a missing result.


# S6. Percival integration

**LUMOS was inactive in the frozen evaluated stack.** The image logit is missing for all candidates and its missing indicator is constant, so the evaluated stack contains **no image information**.

**What the Percival score is.** For each candidate c it is a number S(c) ∈ [0, 100]. S(c) = 100·p(c), where p(c) is a *development-set-calibrated* estimate of P(the reference reader calls c cSS | c, features). It is built in four layers:

| Layer | Operation |
|---|---|
| (i) | component log-odds (ALBUS, NOX, optionally LUMOS) |
| (ii) | stacked meta-model |
| (iii) | Platt calibration |
| (iv) | display |

**Source:**
- `unified_engine/uengine/percival/meta.py` (meta_inputs :619, Meta :668, RECIPES :860, thresholds :742, display :1190, :1221);
- `percival/validation.py` (calibrate, `_newton_fold_slope` :121);
- `ml_component.py` (MathRecalibration :154, SLOPE_MIN = 10⁻³ :135).

Production recipe **frozen-v1**: char_kind = logistic, image_kinds = [] (LUMOS off), meta = stack_reg, seeds = 5.

### 1. Out-of-fold predictions (why they are needed)

A meta-model trained on component outputs that were fitted on the *same* candidates learns over-confident weights. Those in-sample outputs are optimistically separated (stacked generalisation, Wolpert 1992 [15]). Therefore:

1. Patients are partitioned into K outer folds. The fold assignment is frozen (sha 782050580c83b99d). Every exam of a patient is in the same fold (`check_partitions`).
2. For each fold k, each component is fitted on the other folds and predicts fold k. This gives the out-of-fold (OOF) logits ℓ_math, ℓ_char and ℓ_image.
3. The meta-model and the calibration are fitted on the OOF logits.
4. The whole procedure is repeated for 5 seeds, and the reported metrics are averaged or ranged over the seeds.

**Declared limitation.** The meta-model's λ is chosen by nested patient-grouped CV *inside the training data*. However, the final reported AUC of the stacked model is computed on OOF component logits that the meta-model itself was evaluated on through the outer folds. A fully nested second-level CV was not separately documented in the committed reports, so slight optimism at the meta level cannot be excluded (S10 C-3).

### 2. ALBUS recalibration (component "math")

ℓ_math(c) = a + b·log(s4(c) + 0.05), with b ≥ b_min = 10⁻³.   **(6.1)**

- The model is fitted by monotone IRLS on the training folds.
- Candidates with a non-finite s4 are excluded from the fit.
- If the unconstrained slope is negative, b is clamped to b_min and the model is flagged "clamped".

**Why the log and the 0.05 offset.** s4 is a product of factors (Eq. 4.18), so log s4 is additive in them (Eq. 4.19). The 0.05 offset keeps s4 = 0 finite (log 0.05 ≈ −3.0).

**Why monotone.** The order of the ALBUS ranks is never reversed, so ALBUS alone has the same AUC before and after recalibration.

### 3. NOX component ("char")

ℓ_char(c) = β0 + βᵀ f̃(c): penalised logistic regression (Eq. 11.1) with:
- `class_weight = "balanced"`;
- patient weights w;
- λ chosen from LAMBDAS = logspace(−2, 3, 9) by nested patient-grouped CV (`learners.fit_tabular`);
- fold-median imputation and standardisation.

### 4. The stack_reg meta-model

**Design matrix.** For the components k ∈ INDEP = (math, char, image), let L = (ℓ_math, ℓ_char, ℓ_image), with NaN where a component is absent. For each candidate:

x_meta = [ ℓ_math, ℓ_char, ℓ_image,  m_char, m_image,  σ_L,  Δ_L ]   **(6.2)**

where:
- m_k = 𝟙[ℓ_k missing];
- σ_L = nanstd(L), the population SD over the available components;
- Δ_L = nanmax(L) − nanmin(L).

Both disagreement terms are set to 0 when undefined.

**Model.** logit p_meta = γ0 + Σ_j γ_j·x̃_meta,j: penalised logistic regression on the standardised inputs, NaN replaced by the training median, λ from LAMBDAS by nested patient-grouped CV.   **(6.3)**

#### Purpose of each term

| Term | Purpose |
|---|---|
| ℓ_k | the evidence from each component |
| m_k | lets the model shift its intercept when a component could not be computed (for example, no valid patch for LUMOS) instead of treating imputed values as real evidence. **A missing component is not a negative finding** |
| σ_L, Δ_L | allow the model to discount candidates on which the components disagree. This is a crude uncertainty signal |

#### What actually happens in frozen-v1 (no image component)

- ℓ_image is NaN for all candidates. After median imputation it becomes a constant, which standardisation turns into 0: it has no effect.
- m_image = 1 for all candidates, also a constant, also no effect.
- m_char ≈ 0, except for candidates whose NOX logit could not be computed.
- With two components, σ_L = |ℓ_math − ℓ_char|/2 and Δ_L = |ℓ_math − ℓ_char|. **The two are perfectly collinear** (Δ = 2σ). The L2 penalty spreads their weight between them, so their *combined* effect is identified but the individual coefficients are not.

The effective model is therefore

logit p_meta ≈ γ0 + γ1 ℓ_math + γ2 ℓ_char + γ_d |ℓ_math − ℓ_char|.   **(6.4)**

#### Double counting

ALBUS measures (depth, pdist, τ, α, tram) are also NOX features (darkness_z, pial_dist_mm, tube_ratio, tram_frac). So ℓ_math and ℓ_char are correlated by construction. A stacked *regression* estimates their joint weights. Unlike naive averaging of two probabilities, this does not double count shared evidence: the shared component is apportioned between γ1 and γ2.

Empirically, frozen-v1 (0.911) ≈ NOX alone (0.910). The stack adds almost nothing beyond NOX, which is consistent with ALBUS's information being largely contained in NOX.

### 5. Platt calibration with fold intercepts and a common slope (fitted with development labels: not held out)

**Problem.** The OOF logits come from K different fold models. Each has its own intercept offset, because the fold prevalences differ. A single Platt fit over the pooled logits would confound between-fold shifts with the slope.

**Model.** For a candidate in fold f with meta-logit z:

logit P(y = 1) = α_f + b·z.   **(6.5)**

This is fitted by penalised Newton iterations on A = [one-hot(fold), z], with a ridge penalty λ = 1 **on the slope only**:

max_{α,b} Σ_i w_i [y_i log σ(α_{f_i} + b z_i) + (1 − y_i) log(1 − σ(·))] − (λ/2) b².   **(6.6)**

1. **Within-fold slope.** b is estimated from within-fold variation only. That is the scale relationship between logit and outcome that holds inside each model.
2. **Clamp.** If b < 10⁻³ (or is not finite), it is set to 10⁻³ and flagged as clamped: the model is not calibratable on these data.
3. **Base-rate intercept.** With b fixed, a single intercept a is refitted on all candidates (an offset fit): logit p = a + b·z.   **(6.7)**
4. **Diagnostics.** Per-fold slopes are fitted separately. `sign_consistent` = all per-fold slopes > 0.

### 6. From probability to the 0–100 display

S(c) = round(100·σ(a + b·z(c)), 1), clipped to [0, 100].   **(6.8)**

It is set to *None* (no score) when the exam status is "insufficient", or "review" for reasons other than image quality.

### 7. Thresholds (traffic-light display)

On development OOF probabilities:

t_red = max{ t : Sens(t) ≥ 0.95 }; t_green = max(t_red, min{ t : Spec(t) ≥ 0.90 }).   **(6.9)**

- below t_red: red;
- t_red to t_green: amber;
- t_green and above: green.

These thresholds are *development* operating points. They carry no guarantee on new data.

### 8. Ranking vs calibration vs probability

| Property | Which layer controls it | Measured by |
|---|---|---|
| Ranking (which candidate first) | meta-logit z; unchanged by Platt because b > 0 | AUROC, top-k recall |
| Calibration (does 70 mean 70 %?) | (a, b) in Eq. 6.7 | calibration slope and intercept, Brier, ECE |
| Probability meaning | the reference standard (one reader, R1, candidate-assisted) and the development case-mix | — |

**Interpretation.** A score of 80 means: among development candidates with similar meta-logits, about 80 % were called cSS by R1. It is *not* a patient's probability of having cSS, and it is not transportable. The synthetic TAL experiments show that the calibration intercept shifts by +1 to +2 logits under acquisition shift (CITL), and the slope falls to 0.27–0.60. Recalibration on site data is therefore required before any probabilistic reading (S6 §11).

### 9. Exam- and patient-level aggregation

Patient score = max_c S(c) over the patient's candidates. A patient with expert-marked missed cSS still receives its highest non-cSS candidate score. This max-aggregation makes patient AUC sensitive to the single highest false positive.

### 10. Worked synthetic example

All values are illustrative, not fitted.
- Fitted values: γ0 = −2.0, γ1 = 0.3, γ2 = 0.9, γ_d = −0.2.
- Calibration: a = −0.1, b = 1.1.
- Candidate: ℓ_math = 0.5, ℓ_char = 2.0.

Then:
- z = −2.0 + 0.15 + 1.8 − 0.2·1.5 = −0.35;
- p = σ(−0.1 + 1.1·(−0.35)) = σ(−0.485) = 0.381;
- **S = 38.1**.

(In practice the coefficients apply to *standardised* inputs. The unstandardised form is shown for readability.)


## 11. Synthetic acquisition-shift experiments (TAL): not clinical evidence

Simulated lesions under controlled acquisition shift gave the following:
- in-domain ECE 0.013;
- calibration slope 0.27–0.60 under shift;
- calibration-in-the-large +1 to +2 logits;
- feature interactions +0.0003 AUROC;
- thickness not identifiable at clinical voxel sizes.

The experiments are synthetic and do not estimate clinical performance. They motivate local recalibration.


# S7. Segmentation and morphology (development; not validated)

**Sources:**
- `unified_engine/uengine/imaging/refine.py` (albus-extent/1.1: growth, thickness, extent);
- `scripts/score_css.py` (sulcal assignment, adjacency, grading, surface involvement).

### 1. Why segmentation is separate from detection

ALBUS objects are *cores*. They are the hysteresis-thresholded, ridge-filtered voxels (z < −2, R > P80), so they are thinner and shorter than the visible dark band. Outlines drawn by the reader agree with the grown extent (Dice 0.91) much better than with the core (Dice 0.35), based on 71 outlines in 27 exams. Growth is therefore needed for any measurement of size or extent.

### 2. Constrained watershed growth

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

### 3. Size and shape of grown objects

| Quantity | Formula | Unit |
|---|---|---|
| Volume | V = \|ĉ\|·v_x v_y v_z | mm³ |
| Surface area | A = area of the marching-cubes isosurface of ĉ at level 0.5, with spacing v | mm² |
| Thickness | t = 2V/A (exact for a thin slab, S1.8 Eq. 10.3) | mm |
| Extent | ‖(ptp(ĉ) + 1)∘v‖₂ (bounding-box diagonal) | mm |
| Growth ratio | \|ĉ\|/\|c\| | ratio |
| In/out contrast | med I(ĉ) / med I(ring at 1–2 mm outside ĉ) | ratio |

**Thickness bias.** On a staircase voxel surface, marching cubes over-estimates A slightly. For objects one voxel thick in z, t is bounded below by about the resolution. *Thickness is not identifiable below the voxel size.* This is confirmed by the synthetic TAL Rev1, where thickness was not recovered.

### 4. Grading growth (score_css)

Seeds = the accepted candidates. grown = binary_propagation(seeds, mask = D ∩ {EDT(·; seeds) ≤ 5 mm}), with 6-connectivity. This is a simpler, watershed-free equivalent used for grading.

### 5. Surface involvement

Surface voxels: Σ = {x ∈ C_x : x has a 6-neighbour ∉ T}, i.e. cortex facing non-tissue. Covered: Σ_cov = Σ ∩ {EDT(·; grown) ≤ 1.5 mm}.

a_vox = (v_x v_y v_z)^{2/3}; surface_pct(h) = 100·|Σ_cov ∩ h| / |Σ ∩ h|, for each hemisphere h.   **(7.6)**

a_vox is the area of a cube face of equal volume. **The estimate is approximate**: it counts voxel faces, not the true pial area. It is a relative measure within a scan.

### 6. Sulcal assignment (Destrieux)

For a focus F with hemisphere h, a Destrieux *sulcal* label s is assigned to F if, within 4 mm of F (EDT ≤ SULC_MM = 4):

n_s ≥ 3 voxels, and (n_s/n_total ≥ 0.15 or n_s·Πv ≥ 20 mm³).   **(7.7)**

**Foci.** Accepted pieces within MERGE_MM = 3 mm (minimum surface distance) form one focus. Pieces within ADJ_MM = 10 mm form one cluster.

**Adjacency.** Two sulci are adjacent if (a) their label masks touch after a 2-iteration 26-dilation, or (b) both touch a common gyral label.

### 7. Grading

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

### 8. 2-D vs 3-D

| Operation | Dimensionality | Reason |
|---|---|---|
| Sato ridge | 2-D per axial slice | v_z ≈ 3 mm ≫ ridge scale |
| Hessian measures, EDT, components, growth | 3-D with anisotropic spacing | physical distances |
| Edge band, skeleton radius | 2-D | through-plane undersampling |
| LUMOS patches | resampled 0.5 mm in the local frame | surface-aligned |

All 3-D distances use mm spacing, so they are correct for anisotropic voxels. However, shape descriptors of objects only 1–2 slices thick are dominated by v_z.


# S8. Statistical methodology

## S8.1 Units of analysis and denominators

| Analysis | Unit | Numerator | Denominator | Reference |
|---|---|---|---|---|
| Candidate AUROC | candidate | concordant (cSS, non-cSS) pairs | 139 × 1,622 pairs | R1 |
| Top-30 patients | patient | cSS patients with ≥ 1 cSS candidate in their exam's top 30 | 46 | R1 calls + marks |
| Top-30 lesions | lesion | cSS lesions in the top 30 | 191 | R1 calls + marks (grouped) |
| FP per exam (top 30) | examination | non-cSS candidates in the top 30 (unread counted) | 116 | R1 |
| Lesion sensitivity | R2 lesion | Σ w·detected | Σ w over 141 lesions | R2 |
| Hemisphere sensitivity | R2-positive hemisphere | Σ w·detected | Σ w over 46 | R2 |
| Patient sensitivity | R2-positive patient | Σ w·detected | Σ w over 34 | R2 |
| κ_w | hemisphere | — | 110 | R1 vs R2 |
| Acquisition-only AUROC | patient | — | patients | R1 patient status |

## S8.2 Validation design (terminology)

All estimates are **development cross-validation**: patient-grouped, frozen folds (sha 782050580c83b99d), 5 seeds.
- No independent test and no external validation exist.
- The historical 14-exam test partition was consulted three times and is part of development.

## S8.3 Nesting

| Element | Within training folds? | Evidence |
|---|---|---|
| Imputation, standardisation | yes | code (PenalizedLogistic preprocessor) |
| Penalty λ (NOX, stack) | yes, nested patient-grouped | code (`fit_nested`, LAMBDAS = logspace(−2, 3, 9)) |
| Feature selection | none performed (fixed feature lists) | code |
| ALBUS recalibration | yes | code |
| Stack | on OOF component logits; a documented "mild stacking leakage" (R7) and the lack of 5-seed averaging in the nested path (R1) | FINAL_JOB_REPORT §7.4 |
| Calibration | **no**: fitted on the pooled OOF meta-logits **with the development labels** of all folds | code (`validation.calibrate`) |
| Thresholds | **no**: development OOF probabilities and labels; unweighted | code (`meta.thresholds`), FJ R5 |

## S8.4 Calibration stages

1. Per-fold slopes by IRLS (diagnostic; sign consistency).
2. Joint fit of logit P = α_f + b·z, with ridge λ = 1 on b only (Newton iterations).
3. b is clamped at 10⁻³ if not positive.
4. With b fixed, a single intercept is refitted on all candidates.
5. Weights 1/incl_p (inverse inclusion probability).

No calibration-in-the-large, slope or Brier score on held-out data is available.

## S8.5 Confidence intervals

- **Candidate AUROC.** Seed ranges only.
- **Paired ΔAUROC (LUMOS).** Same patients and folds, 5 seeds; 95 % CI as reported [resampling type: AUTHOR VERIFICATION REQUIRED].
- **Detection.** Study-clustered bootstrap within design strata, 2,000 resamples, percentile.
- **κ.** Bootstrap, as reported.

## S8.6 Weighted detection estimator

The R2 sample was drawn by tier:
- A1: all 35 examinations where the R1 read and the earlier radiologist grade disagreed (selection probability 1);
- A3: 10 of 25 concordant-positive examinations (probability 0.4, weight 2.5) and 10 of 31 concordant-negative examinations (probability 0.32, weight 3.1);
- A2 (26 examinations): not read (probability 0). The population represented is therefore 91/117.

Ratio estimator: Ŝ = Σ_i w_i d_i / Σ_i w_i over the positive units of the read examinations.

**Validity condition.** The tier definition must not depend on the outcome in a way that the weights do not capture. The A1 tier depends on radiologist grades whose provenance is unverified and which were produced by R2: AUTHOR VERIFICATION REQUIRED.

## S8.7 Detector configuration for the detection analysis

- **Arm (b):** CSS_CONF=0, CSS_E12_INPUTS=1, CSS_SOFT_RULES=1, CSS_SOFT_RULES_ORDER=1 (deployed detector c2add886, merge d631e66: not verifiable in this repository clone).
- **Current application default** additionally sets CSS_ZONE_WM_MM=4 and CSS_SOFT_E1_CORE=1 (`app/css_app.py`). Its detection performance against R2 has not been measured.

## S8.8 Subgroups and multiplicity

- Protocol subgroups are confounded (field strength and slice thickness).
- Per-protocol AUROC used seed 0 only.
- No multiplicity correction: all analyses are descriptive.

## S8.9 Missing data

| Item | Handling |
|---|---|
| NOX features | training-fold median |
| Missing score_v4 | excluded from the recalibration fit and kept missing (not zero) |
| Missing components | indicator variables (the image component was constant-missing in frozen-v1) |
| 4 unread candidates | counted in the top-30 FP, never used as labels |


# S9. Error analysis

Candidate-level and lesion-level errors are reported separately.

## S9.1 Candidate-level errors (reference: R1; unit: candidate)

- Non-cSS classes among 1,627 rejected R1 calls (117 exams; recovery audit): Normal 637, Vessel 475, Artifact 417, Microbleed 98.
- About 10.4 non-cSS candidates per examination remain in the top 30 for every model.
- **Per-class false-positive rates of the score are not available.** AUTHOR: needs analysis.

## S9.2 Lesion-level errors (reference: R2; unit: R2 lesion)

### Fates of the 141 R2 lesions

| Fate | Production as reviewed (a) | Soft-rule configuration (b) | All rules off, gates softened (c) |
|---|---|---|---|
| Shown | 36 | 53 | 69 |
| Outline incomplete | 2 | 10 | 7 |
| Removed by rule | 20 | 3 (E1) | 0 |
| Removed by gate | 14 (G1) | 10 (G1) | 2 (G0) |
| Never generated | 69 | 65 | 63 |

### Never-generated lesions by stage

| Stage | (a) | (b) | (c) |
|---|---|---|---|
| Outside the search zone | 29 | 29 | 29 |
| Darkness (no zone voxel with z < −2) | 26 | 26 | 25 |
| Ridge | 6 | 5 | 5 |
| Seed | 8 | 5 | 4 |

### Concentration

- 37 of the 65 never-generated lesions come from one examination (Study-027).
- Without it: zone 13, darkness 7, ridge 5, seed 3.

### Outside-zone marks (mark level)

- 50 marks in 9 exams.
- 37 lie in white-matter or deep-nucleus labelled voxels.
- 13 lie just beyond the pial band.
- **0 lie at the brain-mask rim.**

## S9.3 R1 missed-lesion marks (unit: mark; not a sensitivity reference)

- 88 active marks in 26 exams.
- Two classification schemes exist and are not reconciled:
  - **recovery audit:** candidate_generation_failure 24, excluded_by_rule 17, extent_beyond_shown 14, generation_gate 13, and mixed classes;
  - **clone reconciliation:** shown_core 34, extent_incomplete 6, rule_only 15, gate_only 10, not_generated 23.
- Rules named in the recovery audit: E15 18, E25 8, E17 6, E12 4, E6 3, and others.

## S9.4 Reader disagreement

- 92 of 141 R2 lesions were never called or marked by R1.
- 27 of 81 R1 lesion units were not marked by R2.
- Hemisphere κ_w = 0.41. R2 graded higher than R1 in 33 hemispheres and lower in 7.
- **No adjudication.**

## S9.5 Segmentation

- 71 corrected outlines: Dice 0.91 against the ALBUS extent and 0.35 against the core.
- 64/71 outlines started from the ALBUS extent, so the agreement with the extent is anchored.
- This is not segmentation validation.

## S9.6 Candidate–lesion correspondence

A lesion is detected when a shown object overlaps its once-dilated footprint (6-connected) by ≥ 1 voxel, or when the world centroids are ≤ 5 mm apart.
- The centroid clause alone decides 0 of the 141 fates in configuration (b).
- Grouping marks by footprint only gives 221 lesions instead of 141.


# S10. Reproducibility and code traceability

## Evaluated versions

| Item | Value | Verifiable in this repository clone |
|---|---|---|
| Benchmark script | `scripts/bench_run.py` at commit 342ddbe | yes, the commit object is present |
| Detector for the free-read analysis | c2add886, merge d631e66 | **no**, not present |
| Detector ruleset | detect_css v4.18 (rules v4.18) in the recovery manifest; v4.19 with CSS_E12_INPUTS | code present |
| Score recipe | frozen-v1 (`meta.py` RECIPES: char_kind = logistic, image_kinds = [], meta = stack_reg, seeds = 5) | yes |
| Folds | folds_v1.json, sha 782050580c83b99d | hash quoted from the reports; file not in the repository |

**Documentation commit.** These manuscript documents were written at a commit descending from fec77fd. The equation-to-code mapping in S10.2 refers to that code state. Line numbers are indicative and must be re-checked at the evaluated commits.

**Environment.** Pure NumPy/SciPy/scikit-image implementation; the CNN runs on CPU with deterministic seeds. Package versions are not recorded in the reports: AUTHOR VERIFICATION REQUIRED. scikit-image was **not installed** in the audit environment, so the Sato implementation could not be executed here.

**Random seeds.** Model seeds 0–4. LUMOS ensemble members use seeds s + 17j. Free-read sample seed "percival-p0-phaseA-sample-v1".

**Data provenance.**
- 117 exams were recovered read-only (fingerprint check: before = after).
- Patient keys are salted hashes.
- No identifiers are in the committed files.

**Reproducibility limitations.**
- The data cannot be shared.
- Two of the evaluation commits are absent from this clone.
- The fold file is not committed.
- The identity mapping for 18 exams is not accessible.

## S10.2 Equation-to-code mapping

Paths are relative to `cSS_pipeline_v4.13/`. Line numbers are approximate as of commit fec77fd.

Status:
- **X**: exact transcription of the code;
- **E**: equivalent up to discretisation or monotone scaling;
- **T**: textbook theory, *not* the implementation, given for explanation only.

### Equations (main-text numbering of 09)

| Eq. | Content | File / function | Parameters | Status |
|---|---|---|---|---|
| 1–3 | signal decay, dipole field, blooming | — | — | T |
| 4 | robust scale | scripts/detect_css.py, normalisation block (~326–348) | 1.4826, +1e−6 | X |
| 5 | d_p, n | detect_css.py geometry block | G 1 mm, 1e−6 | X |
| 6–7 | Hessian, τ, α | detect_css.py 3-D Hessian (~548–575) | σ 0.8, 1.6 mm | X (per-mm derivatives) |
| 8 | penalised weighted logistic | ml_component.py PenalizedLogistic / irls; percival/learners.py fit_tabular | LAMBDAS logspace(−2, 3, 9) | X |
| 9–10 | local reference, two-pass z | detect_css.py ~326–348 | σ 10 mm, 0.05, −2 | X |
| 11 | zone | detect_css.py zone block | −3.5, 4, rim 3, ZONE_WM 4 | X |
| 12 | Sato | detect_css.py ~417 (skimage.filters.sato) | σ 0.6/1.2/1.8 mm | E |
| 13–14 | thresholds, hysteresis | detect_css.py ridge/hysteresis | 85, 80, −2.5, −2.0 | X |
| 15 | score_v4 | detect_css.py score_v4 (~1071) | 0.25, 0.5, 1.5, penalties | X |
| 16–17 | NOX examples | detect_css.py measures; scripts/css_features.py | v/√12 | X |
| 18 | parameter count | percival/cnn.py SmallCNN.__init__ | f1 8, f2 16 | X |
| 19 | ΔAUROC | LUMOS L6 report | — | X (as reported) |
| 20 | ALBUS recalibration | ml_component.py MathRecalibration (:154) | eps 0.05, SLOPE_MIN 1e−3 (:135) | X |
| 21 | stack_reg | percival/meta.py meta_inputs (:619), Meta (:668) | — | X |
| 22 | fold-intercept calibration | percival/validation.py calibrate, `_newton_fold_slope` (:121) | λ 1 | X |
| 23 | display | percival/meta.py (:1190, :1221) | 100 | X |
| 24 | thresholds | percival/meta.py thresholds (:742) | 0.95, 0.90 | X |
| 25 | growth | unified_engine/uengine/imaging/refine.py `_grow` | 5 mm | X |
| 26 | t, extent, surface % | refine.py; scripts/score_css.py | 1.5 mm, (Πv)^{2/3} | X |
| 27 | grading | scripts/score_css.py | 4 mm, 3 vox, 15 %, 20 mm³, 10 mm | X |
| 28 | IPW sensitivity | free-read report | weights 1/2.5/3.1 | X (as reported) |
| 29 | sensitivity decomposition | — | — | T (conceptual) |

### Claims

| Claim | Evidence | Strength |
|---|---|---|
| NOX AUROC 0.910, frozen-v1 0.911, ALBUS 0.707 | BENCH_STEP_A report | development CV |
| Lesion/hemisphere/patient sensitivity 0.47/0.84/0.87 | free-read report (R2, 55 exams) | single reader |
| 65/88 never generated | missed-mark analysis | single reader, 36 exams pre-fix |
| LUMOS Δ +0.005 | L6 report | development CV |
| Shortcut AUC 0.45 | BENCH_STEP_A | development CV |
| Dice 0.91 / 0.35 | outline analysis (71 outlines) | single reader |
| TAL results | TAL branch reports Rev0–3 | **synthetic only** |
| LUMOS off in production | meta.py RECIPES frozen-v1 `image_kinds=[]` | code |
| Soft-rule production configuration | app/css_app.py:103–126 | code |


## S10.3 Computational workflow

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
| 14 | Per-object measures | 𝒞, maps | S3 §4.6.3 | measurement table | NaN where undefined |
| 15 | Rules | measures | Table 4 (soft) | flags; E1/E16 removal | QC strict → exit 3 |
| 16 | score_v4 | measures | Eq. 4.18 | s4, order | — |
| 17 | NOX features | 𝒞, maps | S4 | f(c) | fold-median imputation |
| 18 | Component logits | s4, f | Eq. 6.1, NOX logistic (LUMOS off) | ℓ_math, ℓ_char | missing indicators |
| 19 | Meta + calibration | ℓ | Eqs. 6.2–6.7 | p(c) | slope clamp flag |
| 20 | Display | p | Eq. 6.8, thresholds 6.9 | S, colour | None when insufficient |
| 21 | Extent & grading | accepted 𝒞, D | S7 Eqs. 7.1–7.9 | ĉ, t, extent, surface %, G_h, category | cap_frac leak warning; Euclidean fallback flagged |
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
