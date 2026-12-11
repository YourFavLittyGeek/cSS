# 05 — LUMOS: mathematical and architectural specification

**What LUMOS is.** LUMOS is a small convolutional network that reads image *pixels* around a candidate, rather than a feature table. It outputs a logit ℓ_image(c).

**Status: LUMOS is not part of the production score.** The frozen-v1 recipe has `image_kinds = []`. The paired re-admission test (§9) did not show a gain.

**Source:**
- `unified_engine/uengine/percival/cnn.py` (pure NumPy, CPU, deterministic seeds);
- `percival/lumos_depth.py`.

## 1. Input: the surface-aligned patch

For each candidate, a patch is resampled at 0.5 mm in a local frame:
- u: along the candidate;
- v: across the candidate, in the surface plane;
- n: outward normal.

The grid is U × V × N.

### Input version lumos-swi3 / swi2 (`patch_maps`)

Ratio image ρ = I / med(I | valid). Three maps of size U × V:

M₀(u,v) = clip(min_n ρ, 0, 2) − 1   (minimum-intensity projection along n)   **(5.1)**
M₁(u,v) = clip(mean_n ρ, 0, 2) − 1   **(5.2)**
M₂(u,v) = mean_n 𝟙_c   (object footprint)   **(5.3)**

The maps are centre-cropped or padded to **3 × 49 × 25** (24.5 × 12.5 mm). In lumos-swi2 (new training), M₂ is set to 0: the footprint of a hand-drawn mark differs from a detector object's footprint, which would create a shortcut ("drawn outline = cSS").

**Known deficiency (why depth1 was built).** Projecting along n throws away *where* along the normal the dark signal lies. That depth position is exactly what separates cSS on the cortex from a vein in the CSF. Normalising each patch to its own median also discards absolute darkness.

### Input version lumos-depth1 (`depth_maps`)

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

## 2. Architecture (SmallCNN; Table 6)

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

## 3. Loss

Class-balanced weighted binary cross-entropy. With π the training prevalence:
- w_i = 0.5/π if y_i = 1;
- w_i = 0.5/(1−π) otherwise.

𝓛 = −Σ w_i[y_i log p_i + (1−y_i) log(1−p_i)] / Σ w_i + (λ/2)Σ_W ‖W‖², with λ = 10⁻⁴ (applied as a gradient term).   **(5.8)**

When balanced sampling is used (the ensemble), each epoch oversamples the minority class to equal counts and all w_i = 1.

## 4. Optimiser (Adam, as implemented)

m ← 0.9 m + 0.1 g; v ← 0.999 v + 0.001 g²;
θ ← θ − η·(m/(1−0.9ᵗ)) / (√(v/(1−0.999ᵗ)) + 10⁻⁸), with η = 3·10⁻³.   **(5.9)**

Batch size 64, at most 40 epochs.

## 5. Early stopping

- 20 % of *patients* are held out as validation (no patient is in both sets).
- After each epoch, the weighted validation BCE is computed.
- Training stops after 6 epochs without an improvement greater than 10⁻⁴.
- The best parameters are restored.

## 6. Augmentation (training batches only)

| Step | Operation |
|---|---|
| Flip | u-flip, p = 0.5 |
| Rotation | in-plane rotation, uniform in [−15°, 15°], linear interpolation |
| Intensity | for the SWI channels: X ← (X+1)·k·(1 + g_u·ũ + g_v·ṽ) − 1, with k ~ U[0.9, 1.1], g ~ U[−0.1, 0.1], ũ, ṽ ∈ [−1, 1] |
| Resolution | with p = 0.3, average pairs of v-columns (simulating coarser sampling) |

## 7. Ensemble and test-time augmentation

- SeedEnsemble: K = 3 members with seeds s + 17j.
- ℓ = mean over the members and their u-flips; uncertainty = the SD over those 2K logits.

## 8. Pixel baseline

PixelLogistic: a logistic regression on 3 × 7 × 5 block means. It is a deliberately weak baseline that checks whether convolution adds anything.

## 9. Results and the paired re-admission test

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
