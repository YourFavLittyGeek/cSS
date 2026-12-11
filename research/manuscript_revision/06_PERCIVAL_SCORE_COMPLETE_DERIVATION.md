# 06 — The Percival score: complete derivation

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

## 1. Out-of-fold predictions (why they are needed)

A meta-model trained on component outputs that were fitted on the *same* candidates learns over-confident weights. Those in-sample outputs are optimistically separated (stacked generalisation, Wolpert 1992 [15]). Therefore:

1. Patients are partitioned into K outer folds. The fold assignment is frozen (sha 782050580c83b99d). Every exam of a patient is in the same fold (`check_partitions`).
2. For each fold k, each component is fitted on the other folds and predicts fold k. This gives the out-of-fold (OOF) logits ℓ_math, ℓ_char and ℓ_image.
3. The meta-model and the calibration are fitted on the OOF logits.
4. The whole procedure is repeated for 5 seeds, and the reported metrics are averaged or ranged over the seeds.

**Declared limitation.** The meta-model's λ is chosen by nested patient-grouped CV *inside the training data*. However, the final reported AUC of the stacked model is computed on OOF component logits that the meta-model itself was evaluated on through the outer folds. A fully nested second-level CV was not separately documented in the committed reports, so slight optimism at the meta level cannot be excluded (`12` C-3).

## 2. ALBUS recalibration (component "math")

ℓ_math(c) = a + b·log(s4(c) + 0.05), with b ≥ b_min = 10⁻³.   **(6.1)**

- The model is fitted by monotone IRLS on the training folds.
- Candidates with a non-finite s4 are excluded from the fit.
- If the unconstrained slope is negative, b is clamped to b_min and the model is flagged "clamped".

**Why the log and the 0.05 offset.** s4 is a product of factors (Eq. 4.18), so log s4 is additive in them (Eq. 4.19). The 0.05 offset keeps s4 = 0 finite (log 0.05 ≈ −3.0).

**Why monotone.** The order of the ALBUS ranks is never reversed, so ALBUS alone has the same AUC before and after recalibration.

## 3. NOX component ("char")

ℓ_char(c) = β0 + βᵀ f̃(c): penalised logistic regression (Eq. 11.1) with:
- `class_weight = "balanced"`;
- patient weights w;
- λ chosen from LAMBDAS = logspace(−2, 3, 9) by nested patient-grouped CV (`learners.fit_tabular`);
- fold-median imputation and standardisation.

## 4. The stack_reg meta-model

**Design matrix.** For the components k ∈ INDEP = (math, char, image), let L = (ℓ_math, ℓ_char, ℓ_image), with NaN where a component is absent. For each candidate:

x_meta = [ ℓ_math, ℓ_char, ℓ_image,  m_char, m_image,  σ_L,  Δ_L ]   **(6.2)**

where:
- m_k = 𝟙[ℓ_k missing];
- σ_L = nanstd(L), the population SD over the available components;
- Δ_L = nanmax(L) − nanmin(L).

Both disagreement terms are set to 0 when undefined.

**Model.** logit p_meta = γ0 + Σ_j γ_j·x̃_meta,j: penalised logistic regression on the standardised inputs, NaN replaced by the training median, λ from LAMBDAS by nested patient-grouped CV.   **(6.3)**

### Purpose of each term

| Term | Purpose |
|---|---|
| ℓ_k | the evidence from each component |
| m_k | lets the model shift its intercept when a component could not be computed (for example, no valid patch for LUMOS) instead of treating imputed values as real evidence. **A missing component is not a negative finding** |
| σ_L, Δ_L | allow the model to discount candidates on which the components disagree. This is a crude uncertainty signal |

### What actually happens in frozen-v1 (no image component)

- ℓ_image is NaN for all candidates. After median imputation it becomes a constant, which standardisation turns into 0: it has no effect.
- m_image = 1 for all candidates, also a constant, also no effect.
- m_char ≈ 0, except for candidates whose NOX logit could not be computed.
- With two components, σ_L = |ℓ_math − ℓ_char|/2 and Δ_L = |ℓ_math − ℓ_char|. **The two are perfectly collinear** (Δ = 2σ). The L2 penalty spreads their weight between them, so their *combined* effect is identified but the individual coefficients are not.

The effective model is therefore

logit p_meta ≈ γ0 + γ1 ℓ_math + γ2 ℓ_char + γ_d |ℓ_math − ℓ_char|.   **(6.4)**

### Double counting

ALBUS measures (depth, pdist, τ, α, tram) are also NOX features (darkness_z, pial_dist_mm, tube_ratio, tram_frac). So ℓ_math and ℓ_char are correlated by construction. A stacked *regression* estimates their joint weights. Unlike naive averaging of two probabilities, this does not double count shared evidence: the shared component is apportioned between γ1 and γ2.

Empirically, frozen-v1 (0.911) ≈ NOX alone (0.910). The stack adds almost nothing beyond NOX, which is consistent with ALBUS's information being largely contained in NOX.

## 5. Platt calibration with fold intercepts and a common slope

**Problem.** The OOF logits come from K different fold models. Each has its own intercept offset, because the fold prevalences differ. A single Platt fit over the pooled logits would confound between-fold shifts with the slope.

**Model.** For a candidate in fold f with meta-logit z:

logit P(y = 1) = α_f + b·z.   **(6.5)**

This is fitted by penalised Newton iterations on A = [one-hot(fold), z], with a ridge penalty λ = 1 **on the slope only**:

max_{α,b} Σ_i w_i [y_i log σ(α_{f_i} + b z_i) + (1 − y_i) log(1 − σ(·))] − (λ/2) b².   **(6.6)**

1. **Within-fold slope.** b is estimated from within-fold variation only. That is the scale relationship between logit and outcome that holds inside each model.
2. **Clamp.** If b < 10⁻³ (or is not finite), it is set to 10⁻³ and flagged as clamped: the model is not calibratable on these data.
3. **Base-rate intercept.** With b fixed, a single intercept a is refitted on all candidates (an offset fit): logit p = a + b·z.   **(6.7)**
4. **Diagnostics.** Per-fold slopes are fitted separately. `sign_consistent` = all per-fold slopes > 0.

## 6. From probability to the 0–100 display

S(c) = round(100·σ(a + b·z(c)), 1), clipped to [0, 100].   **(6.8)**

It is set to *None* (no score) when the exam status is "insufficient", or "review" for reasons other than image quality.

## 7. Thresholds (traffic-light display)

On development OOF probabilities:

t_red = max{ t : Sens(t) ≥ 0.95 }; t_green = max(t_red, min{ t : Spec(t) ≥ 0.90 }).   **(6.9)**

- below t_red: red;
- t_red to t_green: amber;
- t_green and above: green.

These thresholds are *development* operating points. They carry no guarantee on new data.

## 8. Ranking vs calibration vs probability

| Property | Which layer controls it | Measured by |
|---|---|---|
| Ranking (which candidate first) | meta-logit z; unchanged by Platt because b > 0 | AUROC, top-k recall |
| Calibration (does 70 mean 70 %?) | (a, b) in Eq. 6.7 | calibration slope and intercept, Brier, ECE |
| Probability meaning | the reference standard (one reader, R1, candidate-assisted) and the development case-mix | — |

**Interpretation.** A score of 80 means: among development candidates with similar meta-logits, about 80 % were called cSS by R1. It is *not* a patient's probability of having cSS, and it is not transportable. The synthetic TAL experiments show that the calibration intercept shifts by +1 to +2 logits under acquisition shift (CITL), and the slope falls to 0.27–0.60. Recalibration on site data is therefore mandatory before any probabilistic reading (`09` §19.6).

## 9. Exam- and patient-level aggregation

Patient score = max_c S(c) over the patient's candidates. A patient with expert-marked missed cSS still receives its highest non-cSS candidate score. This max-aggregation makes patient AUC sensitive to the single highest false positive.

## 10. Worked synthetic example

All values are illustrative, not fitted.
- Fitted values: γ0 = −2.0, γ1 = 0.3, γ2 = 0.9, γ_d = −0.2.
- Calibration: a = −0.1, b = 1.1.
- Candidate: ℓ_math = 0.5, ℓ_char = 2.0.

Then:
- z = −2.0 + 0.15 + 1.8 − 0.2·1.5 = −0.35;
- p = σ(−0.1 + 1.1·(−0.35)) = σ(−0.485) = 0.381;
- **S = 38.1**.

(In practice the coefficients apply to *standardised* inputs. The unstandardised form is shown for readability.)
