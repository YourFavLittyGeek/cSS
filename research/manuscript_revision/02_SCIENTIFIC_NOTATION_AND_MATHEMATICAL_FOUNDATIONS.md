# 02 — Scientific notation and mathematical foundations

This document fixes every symbol before it is used anywhere in the revision. Equations are tagged:

- **[T]**: textbook definition;
- **[I]**: as implemented, with a code pointer in `13`;
- **[E]**: equivalent to the implementation up to discretisation.

## 1. Notation table (Table 1)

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

## 2. Image model

An examination is a scalar field I: Ω → ℝ₊ sampled on an anisotropic grid with physical position r(x) = (i·v_x, j·v_y, k·v_z). A typical 1.5 T protocol has v_z = 3 mm and in-plane 0.9 mm, so every operator that is isotropic in millimetres has to be converted to voxels anisotropically:

σ_vox,a = σ_mm / v_a,  a ∈ {x, y, z}.   **(2.1)** [I]

A candidate is a finite voxel set c ⊂ Ω. The set of candidates for one exam is 𝒞 = {c_1, …, c_N}, with c_i ∩ c_j = ∅.

## 3. Physical quantity, apparent measurement, engineered feature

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

Consequence: apparent cSS width and darkness grow with B0 and TE. None of the Percival features is a physical quantity. This is why acquisition variables (TE, B0, slice thickness, SWI vs GRE) are recorded and examined as possible shortcuts (`09` §19.2).

Partial volume: a voxel's measured intensity is a volume-weighted mixture, I = Σ_t α_t·I_t with Σ α_t = 1.   **(3.5)** [T]

A 0.5 mm haemosiderin layer in a 3 mm slice is therefore strongly diluted. This is the main reason for the lower 1.5 T / 3 mm performance.

## 4. Robust statistics

Median μ = med(A). MAD = med|a − μ|. The robust scale is s = 1.4826·MAD, which equals σ for Gaussian data.   **(4.1)** [T]
Robust z: z = (I − μ)/s.   **(4.2)** [T]

## 5. Gaussian filtering and derivatives

(G_σ ∗ I)(r) = ∫ I(r − u)·(2πσ²)^{−3/2}·exp(−‖u‖²/(2σ²)) du.   **(5.1)** [T]

The derivative of the smoothed image equals the image convolved with the derivative of the Gaussian:

∂_a(G_σ∗I) = (∂_a G_σ) ∗ I.   **(5.2)** [T]

Gradient ∇I_σ = (∂_x, ∂_y, ∂_z)(G_σ∗I). Scale-normalised Hessian:

H_σ = σ²·[∂_a∂_b(G_σ∗I)]_{a,b}.   **(5.3)** [T; implemented with σ in mm and derivatives per mm, see `03` §4.4]

## 6. Hessian eigen-analysis

H is symmetric, so H = Σ λ_i e_i e_iᵀ with real λ_i and orthonormal e_i. Order the eigenvalues as |λ1| ≤ |λ2| ≤ |λ3|. For a **dark** structure (an intensity minimum), the curvature across the structure is positive. Idealised shapes:

| Structure | Eigenvalue pattern (dark) | Example |
|---|---|---|
| Plate / sheet | λ1 ≈ λ2 ≈ 0, λ3 ≫ 0 | cSS lying on the cortex |
| Tube / line | λ1 ≈ 0, λ2 ≈ λ3 ≫ 0 | vein |
| Blob | λ1 ≈ λ2 ≈ λ3 ≫ 0 | microbleed |

The **tube ratio** τ = |λ2|/|λ3| ∈ [0, 1] is near 0 for a sheet and near 1 for a tube.   **(6.1)** [I]
Surface alignment: a = |e3·n|, the cosine between the direction of strongest curvature and the pial normal. A sheet lying on the cortex has a ≈ 1.   **(6.2)** [I]

## 7. Sato ridge filter (2-D, per slice)

For each scale σ, compute the 2-D Hessian eigenvalues of the slice, μ1 ≤ μ2. With `black_ridges=True` the image is negated, so dark lines give a large positive response:

R_σ(x) = σ²·max(0, μ2′(x)) for the negated image, and R = max_σ R_σ.   **(7.1)** [E — skimage `sato`; see `13`]

## 8. Connected components and morphology

Two voxels are 26-connected if ‖x − x′‖_∞ = 1, and 6-connected if ‖x − x′‖₁ = 1. Connected-component labelling partitions a binary set into maximal connected subsets. Dilation: A ⊕ S = {x + s : x ∈ A, s ∈ S}. Erosion A ⊖ S. Closing (A ⊕ S) ⊖ S. fill_holes fills the background components that do not touch the border.   [T]

## 9. Euclidean distance transform and signed distance

EDT(x; A) = min_{y∈A} ‖(x − y)∘v‖₂, where ∘ is the elementwise product with the spacing.   **(9.1)** [T]
d_p(x) = EDT(x; T) − EDT(x; ¬T).   **(9.2)** [I]

d_p > 0 outside tissue (in CSF or outside the brain) and d_p < 0 inside. Note: the code computes `EDT(~tissue) − EDT(tissue)` with scipy's convention, where EDT measures the distance *to the nearest zero*. That is the same as Eq. 9.2.
Surface normal: n = ∇(G_1mm ∗ d_p) / (‖∇(G_1mm ∗ d_p)‖ + 10⁻⁶).   **(9.3)** [I]

## 10. Shape descriptors

Coordinate covariance Σ_c = cov{r(x) : x ∈ c}, with eigenvalues γ1 ≥ γ2 ≥ γ3 and semi-axes a_i = √γ_i (mm).

Elongation_3d = a1 / max(a3, v_min/√12). Flatness_3d = a2 / max(a3, v_min/√12).   **(10.1)** [I]

The v_min/√12 floor is the SD of a uniform distribution over one voxel. It stops one-voxel-thick objects from giving infinite ratios.

Compactness = min(1, 36π·V²/A³). Sphericity = compactness^{1/3}.   **(10.2)** [I]

Equivalent sheet thickness (refine.py): t = 2V/A.   **(10.3)** [I]

For a thin slab of area a and thickness t, V = a·t and A ≈ 2a, so 2V/A = t exactly in the thin-slab limit.

## 11. Classifiers

Logistic model: p = σ(β0 + βᵀf). With patient weights w and an L2 penalty, the negative log-likelihood is

𝓛(β) = −Σ_i w_i [y_i log p_i + (1−y_i) log(1−p_i)] + (λ/2)‖β‖².   **(11.1)** [T/I]

This is minimised by iteratively re-weighted least squares (Newton's method):

β ← β + (Xᵀ W X + Λ)^{-1}(Xᵀ w∘(y − p) − Λβ), with W = diag(w_i p_i(1−p_i)).   **(11.2)** [I]

Convolutional layer (cross-correlation): z_{o}(u, v) = b_o + Σ_c Σ_{i,j=−1}^{1} W_{o,c,i,j}·X_c(u+i, v+j).   **(11.3)** [T/I]
ReLU(t) = max(0, t).

## 12. Order statistics (rationale for using percentiles)

For a random sample of size n with a continuous distribution F, the q-quantile estimator P_q is consistent, and its asymptotic variance is q(1−q)/(n·f(F⁻¹(q))²).   **(12.1)** [T]

The ridge thresholds r_hi = P_85(R | shell) and r_lo = P_80(R | shell) therefore adapt to each scan's own distribution of ridge responses. They do not require an absolute R scale, which differs with field strength and reconstruction. The price is that **roughly 15 % of shell voxels always exceed r_hi**, whether or not the scan contains cSS. Detection therefore relies on the darkness and morphology constraints to suppress false positives (`03` §4.7).

## 13. Discrimination and calibration (defined fully in `09` §18)

AUROC = P(score(c⁺) > score(c⁻)) + ½·P(=).   **(13.1)** [T]
Calibration model: logit P(y = 1 | ℓ) = a + b·ℓ. Perfect calibration has a = 0, b = 1.   **(13.2)** [T]
