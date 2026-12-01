# Revision 3: physics-first research plan (PRE-REGISTERED, written before any Revision 3 data)

**Status.** Experimental and synthetic only.
- Isolated in `experiments/model_tal/revision_3/`.
- No real patient data.
- No production Percival code touched.
- No integration or promotion of any model.

## 0. Rationale

Revisions 0–2 searched over image features and then asked statistics to find the formula. Revision 2 ended in **B
(Revise)** for three reasons:

1. Features drifted with the acquisition.
2. Cortical thickness confounded the deficit (H4).
3. The uncertainty estimate û was miscalibrated, and the score gate failed.

Revision 3 changes the direction of reasoning. The forward chain **tissue → χ, R2\* → field → complex multi-echo
signal → voxel** is known physics. We therefore:

1. simulate it explicitly;
2. *prove* which parameters can be estimated at all (identifiability and the Cramér–Rao bound) before modelling anything;
3. only then build features and models from identifiable physical quantities.

## 1. Work packages

| WP | Content | Part of this first step? |
|---|---|---|
| WP1 | Susceptibility forward model: χ map → dipole field (k-space kernel 1/3 − k_z²/k²) → intravoxel dephasing on a fine grid → complex multi-echo voxel signal → complex Gaussian noise | **yes** |
| WP2 | Fisher information and Cramér–Rao identifiability analysis for the cSS sheet parameters | **yes** |
| WP3 | Physical features (multi-echo R2\* fit, local field / χ estimate, dipole-pattern fit) on generator v4 = v3 anatomy + χ | later |
| WP4 | Causal graph (acquisition, cortical thickness → features; cSS → χ) with an adjustment set derived *from the graph*, not from data | later |
| WP5 | Sparse model; interaction weights measured by functional ANOVA (Sobol indices), not guessed | later |
| WP6 | Split-conformal prediction sets as the score gate (guaranteed marginal coverage), evaluated on independent challenge sets with ≥ 30 positives each | later |

## 2. WP1: forward model (fixed before data)

**Fine grid:** 0.2 mm isotropic, 96³ voxels (19.2 mm FOV). B0 lies along z.

**Tissue:** M0 = 1. Baseline R2\* = 20 s⁻¹ (3 T cortex). χ is relative to tissue.

**Lesion classes:**
- **cSS sheet:** a planar subpial layer of thickness t and length L, with Δχ, at normal angle θ to B0.
- **Vessel:** a cylinder of radius r, with Δχ, at angle θ.
- **Microbleed:** a sphere of radius r, with Δχ.

**Field:** δB/B0 = F⁻¹[(1/3 − k_z²/|k|²)·F[χ]], with the k = 0 term set to 0.

**Signal at the fine voxel:**
s = M0·exp(−TE·R2\*)·exp(−i·γ·B0·δB·TE), with γ/2π = 42.58 MHz/T and B0 = 3 T.

**Acquisition:**
- Boxcar average of the complex fine signal into the acquisition voxel. This is the origin of intravoxel dephasing and
  "blooming".
- Complex Gaussian noise σ = 1/SNR, with SNR defined on tissue at TE = 0.

**Analytic check.** For a sphere, the exterior field must equal Δχ/3·(R/r)³·(3cos²α − 1) to within 5% at r ≥ 2R
(discretisation tolerance), and the field must be zero at the far boundary within periodic-wrap error.

## 3. WP2: identifiability (fixed before data)

**Parameters for the cSS sheet:** θ = (Δχ [ppm], t [mm], L [mm], depth offset z0 [mm]).
- Δχ is relative to tissue.
- The nominal point is Δχ = 0.5 ppm, t = 0.6 mm, L = 8 mm, z0 = 0.

**Fisher information** for complex Gaussian noise: I = (2/σ²)·Re(Jᴴ J), where J = ∂μ/∂θ over all voxels and echoes.
J uses central finite differences (h = 2% of the value, or 0.05 mm for positions).

**Magnitude-only Fisher information** uses the high-SNR Gaussian approximation on |μ|: I_mag = (1/σ²)·J_mᵀ J_m.

**CRLB** = diag(I⁻¹). Results are reported as relative CRLB (√CRLB / |θ|) and as the correlation matrix of I⁻¹.

**Design grid:**
- voxel ∈ {0.5, 1.0, 2.0 mm isotropic} plus (0.6, 0.6, 1.8)
- SNR ∈ {10, 20, 50}
- echoes ∈ {single TE = 20 ms; 4 echoes TE = 5, 12, 20, 30 ms}
- signal ∈ {complex, magnitude}
- sheet normal angle to B0 ∈ {0°, 45°, 90°}

### Pre-registered hypotheses

| ID | Hypothesis | Pass criterion |
|---|---|---|
| **P1** | Below the voxel size, Δχ and t are not separately identifiable. | At voxel ≥ 1 mm, complex, 4 echoes, SNR 20, θ = 45°: **|corr(Δχ, t)| ≥ 0.95** in I⁻¹ |
| **P2** | The product m = Δχ·t (susceptibility moment per area) *is* identifiable there. | Reparametrise θ' = (m, t, L, z0). **Relative CRLB of m ≤ 0.20** at the same setting. |
| **P3** | Multi-echo helps. | CRLB of m with 4 echoes ≤ **0.5×** the CRLB with a single echo (same total SNR per echo, 1 mm, SNR 20, θ = 45°) |
| **P4** | Phase carries most of the information. | CRLB of m from complex data ≤ **0.5×** the CRLB from magnitude only (1 mm, SNR 20, 4 echoes, θ = 45°) |
| **P5** | The field from a sheet depends on its orientation to B0. | The relative CRLB of m differs by a factor **≥ 2** between the best and worst of θ ∈ {0°, 45°, 90°} (1 mm, SNR 20, 4 echoes). If it passes, every χ feature must be orientation-normalised. |
| **P6** | L is identifiable when L ≫ voxel size. | Relative CRLB of L ≤ 0.10 at 1 mm, SNR 20, 4 echoes. |

**Rules:**
- Each hypothesis is reported as pass or fail with the numbers.
- **No hypothesis, threshold or design point may be changed after the results are seen.** Any additional analysis is
  labelled *exploratory*.
- If a numerical problem forces a change to the method (for example the step size h), the change is recorded as a
  deviation, together with the results before and after.

**Consequence rule:**
- A parameter whose relative CRLB exceeds 0.5 at the reference acquisition (1 mm, SNR 20, 4 echoes) is declared
  **non-identifiable** and may not be used as a feature in WP3–WP5.
- If P1 passes, thickness and Δχ may only enter as their product m.

## 4. Later work packages: pre-registered selection

These rules are fixed now, so that WP3–WP6 cannot shift them.

**Selection.** Selection follows the same structure as Revision 2 (T, W, K, P, simplest eligible model, no fallback),
with two changes:
- every challenge set must contain **≥ 30 positive candidates**;
- the post-audit criterion P uses the Revision 2 audit size of 200.

**Primary comparison.** The physics-feature model is compared with the Revision 2 exploratory best (C1_harmonise) on
v4. **Success** means T is not worse by more than 0.01, *and* the acquisition-drift ICC of every used feature is
≥ 0.75 *without* harmonisation.

**Gate.** Split-conformal coverage must lie within ±3% of the nominal level on every independent challenge set. If it
does not, the gate fails.

## 5. Real-MRI caveat

Physics fixes measurement, not ground truth. The link from tissue to cSS still requires the expert-read real data
described in `revision_2/reports/REAL_MRI_READINESS_REPORT.md`.

---

## Addendum A: WP3 estimator study (PRE-REGISTERED, written before any WP3 data; WP1/WP2 results already known)

**Question:** do practical estimators reach the WP2 bounds, and what is their **bias** under realistic misspecification?

### Generator v4 (WP3 data)

**Grid:** the same 0.2 mm, 18 mm field of view.

**Cortex:**
- The pial surface follows d = n·x − h(u, v), where the frame is rotated by θ ~ U(0°, 90°) to B0 and h is a smooth
  Gaussian random field (SD 1.5 mm, correlation length 4 mm).
- The cortical thickness th(u, v) is a smooth field ranging from 1.5 to 4 mm.

**Tissue properties:**

| tissue | χ (ppm, relative to grey matter) | M0 | R2\* (s⁻¹) |
|---|---|---|---|
| CSF | +0.01 | 1.2 | 5 |
| grey matter | 0 | 1.0 | 20 |
| white matter | −0.03 | 0.85 | 25 |

**cSS lesion:**
- A subpial layer −t(u) < d < 0 over an L × W patch, with Δχ ~ U(0.3, 0.8).
- Thickness t(u) = t0·(1 + 0.3 sin(2πu/L)), with t0 ~ U(0.4, 1.2) mm. L ~ U(5, 10) mm, W ~ U(2, 4) mm.
- **Truth:** m = Δχ·mean(t); t_true = mean(t).

**Confounders:**
- A residual background field: a random quadratic plus cubic polynomial, RMS 0.01 ppm over the field of view.
- In half the cases, a pial vein: a cylinder of radius 0.4 mm and Δχ 0.3 ppm, in the CSF at d ≈ +0.5 mm, 3–5 mm from
  the lesion centre.

**Acquisition:** 1 mm isotropic, 4 echoes (5, 12, 20, 30 ms), SNR 20, complex.

### Estimators

Both are fitted by nonlinear least squares on the real and imaginary residuals.

- **E_flat (naive physics):** a flat sheet in uniform tissue. Orientation is initialised from the local surface normal
  and then fitted. Parameters: Δχ, t, L, W, the in-plane centre (2), z0, θ, global M0 and R2\*, and a linear background
  gradient (3).
- **E_anat (anatomy-informed physics):**
  - The lesion follows the *segmented* surface: the true surface plus a smooth segmentation error of SD 0.2 mm.
  - It uses known tissue classes. Tissue χ (2), per-class M0 and R2\* (6) and a linear background gradient (3) are
    fitted as nuisances.
  - The lesion parameters are Δχ, t, L, W and the in-plane centre (2).

### Pre-registered criteria

| ID | experiment | criterion |
|---|---|---|
| **Q1** | Well-specified efficiency: data from the WP2 flat-sheet model, reference point, n = 20 noise draws, E_flat | SD(m̂) ≤ 1.5·√CRLB(m) **and** \|mean bias(m̂)\| ≤ 2·SD/√n + 0.02·m |
| **Q2** | Realistic anatomy, n = 24 lesions | **E_anat:** median \|relative bias of m̂\| ≤ 0.20 **and** median \|t̂ − t_true\| ≤ 0.3 mm |
| **Q3** | Same data as Q2 | E_flat fails at least one of the Q2 criteria (anatomy information is necessary) |
| **Q4** | Lesion-free control: v4 anatomy with no lesion (vein in half), n = 24 | **E_anat:** m̂ < 0.25 × 0.3 ppm·mm (= 0.075) in ≥ 90% of cases. This is the χ analogue of the failed Revision 2 H4. |
| **Q5** | Same data as Q4 | Reported for E_flat with the same criterion (no prediction) |

**Exploratory only:**
- discrimination by m̂ between cSS, vein-only and lesion-free cases;
- the relation of estimator bias to θ and to the cortical-thickness range.

---

## Addendum B: WP3b–WP6 (PRE-REGISTERED, written before any WP3b–WP6 data; WP3 results known)

### WP3b: lower the lesion-free floor

**Estimator E_anat2:** E_anat plus six quadratic background terms.

| ID | criterion |
|---|---|
| **R1** | On the Q4 seeds (40000–40023), the median m̂ for E_anat2 is ≤ 0.049 (≥ 30% below E_anat's 0.0705). Also report the fraction below 0.075. |

### Dataset v4b

**Classes** (label y = 1 for cSS only):
- **cSS:** as in v4.
- **Pial vein only.**
- **Microbleed:** a subpial sphere with r ~ U(0.5, 1.5) mm and Δχ ~ U(0.5, 1.0).
- **Lesion-free cortex.**

All cases have a residual background field. A vein is present in half of the non-vein cases.

**Acquisitions:**

| code | voxel | SNR |
|---|---|---|
| A_ref | 1 mm isotropic | 20 |
| A_aniso | 0.6 × 0.6 × 1.8 mm | 20 |
| A_2mm | 2 mm isotropic | 20 |
| A_lowsnr | 1 mm isotropic | 10 |

All use 4 echoes. Noise draws use a separate random stream, so the **same anatomy** is rendered under each acquisition.

**Splits** (patient = seed):

| split | composition | acquisition |
|---|---|---|
| dev | 40 per class = 160 | A_ref |
| cal | 20 per class = 80 (conformal calibration) | A_ref |
| test | 30 cSS + 10 per mimic class = 60 | A_ref |
| challenge | the *same 60 test seeds*, 30 positives each | A_aniso, A_2mm, A_lowsnr |

### Features

- **Physics** (from E_anat2): log m̂, t̂, L̂, Ŵ, and the normalised improvement in fit over the null model (m = 0).
- **Magnitude:** the Revision 2 validated features (the 34-feature admission list), computed on the TE = 20 ms magnitude
  image.

### Models (WP5), in order of complexity

1. **P_phys:** L1-penalised logistic on the physics features.
2. **P_phys_gam:** GAM on the physics features.
3. **M_mag:** Revision 2-style GAM on the magnitude features. This is the comparator.
4. **H_hybrid:** GAM on the physics and magnitude features together.

The penalty C is chosen by grouped CV on dev only.

### Selection (no fallback)

| statistic | definition |
|---|---|
| T | mean AUC over the 3 challenge sets |
| W | minimum AUC over the 3 challenge sets |
| K | on test (A_ref): \|slope − 1\| < 0.15 and \|CITL\| < 0.2 |

- **Eligible:** within 0.01 of the best on both T and W, and K is met.
- **Winner:** the simplest eligible model.

### Primary success (from the plan)

P_phys or P_phys_gam must satisfy both:
- **(a)** T ≥ T(M_mag) − 0.01;
- **(b)** every physics feature it uses has ICC ≥ 0.75 between A_ref and each challenge acquisition, on the matched
  test seeds, **without harmonisation**.

### WP4 confounding check (from the causal graph)

| ID | criterion |
|---|---|
| **C2** | \|Spearman(m̂, cortical-thickness range)\| < 0.3 on lesion-free dev cases |

### WP5 interactions

| ID | criterion |
|---|---|
| **S1** | Fit a depth-2 gradient boosting model on the physics features (dev). Sobol pick-freeze on the logit over the dev marginals gives the interaction share = 1 − Σ first-order / Σ total. **Additivity is supported if the share is < 0.10.** |

### WP6 conformal gate

**Method:**
- Label-conditional (Mondrian) split-conformal at α = 0.1 on the cal set, using P_phys scores.
- The gate maps the prediction set to a state:

| prediction set | state |
|---|---|
| {1} or {0} | State 1 |
| {0, 1} | State 2 (ambiguous) |
| ∅ | State 3 (atypical) |

| ID | criterion |
|---|---|
| **G1** | Per-class coverage within 0.90 ± 0.03 on test **and on every challenge set**. If not met, the gate fails. |

The binomial SE at n = 30 is about 0.055, so this criterion is deliberately strict.

### Deviations recorded now

- **D2:** the plan's comparator C1_harmonise is replaced by M_mag retrained on v4b. The harmonisation maps of C1 were
  fitted on Revision 2 v1 primitives and are not defined for this renderer.
- **D3:** criterion P (a 200-candidate post-audit) is dropped. The challenge sets have 60 cases, so the conformal gate
  G1 replaces it.
