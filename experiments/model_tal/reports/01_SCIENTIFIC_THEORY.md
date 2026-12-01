# Report 1: Scientific theory of Model TAL (Unified Adaptive Evidence Model)

## 1. Formulation

A candidate region has a feature vector x = (x_1 … x_n) from five evidence groups: signal, morphology, anatomy,
appearance and context. Model TAL defines:

    eta(x) = b0 + sum_i b_i f_i(x_i) + sum_{(i,j) in I} g_ij f_i(x_i) f_j(x_j)
    P(Y=1 | x) = 1 / (1 + exp(-eta(x)))
    S_Percival = 100 * P_cal(Y=1 | x)        (shown only when calibration is validated, see Report 5)

The terms are:

- **eta** is the internal unified evidence, a log-odds. It is never shown to the user as a score.
- **f_i** is a robust standardisation: (x - training median) / training IQR, winsorised to ±5. Ratio features are
  log-transformed before this step (`m_log_*`).
- **I** is a small set of interactions that is specified in advance and motivated by anatomy (listed below). A
  data-driven variant (`tal_allpairs_l1`) puts all 384 cross-group pairs under an L1 penalty, as a falsification test.
- **Missing values:** median imputation in f-space plus a missing-indicator column for each feature that can be
  missing. A failed QC in a critical group (anatomy) **withholds** the candidate, so no eta and no P is produced.
- **Fitting:** L2-penalised maximum likelihood. C is chosen by inner patient-grouped CV on log loss.
- **Calibration:** none, Platt or isotonic. The calibration map is fitted on the development set's out-of-fold eta
  only and is never fitted on the test set.

The pre-specified interactions are:

| Pair | Rationale |
|---|---|
| s_contrast × m_log_planarity | A dark *sheet* is more specific than darkness alone or shape alone. |
| m_log_planarity × a_conform | A sheet that lies *in* the pial surface (the cSS definition). |
| s_contrast × c_bg_hetero | Darkness means less in an artifact-heavy environment. |
| p_hess_sheet × m_log_elong | Elongation means different things for sheet and tube cross-sections. |
| a_csurf × p_texture | Surface proximity is less informative in textured or noisy neighbourhoods. |

## 2. Hypotheses tested (H1–H6)

- **H1:** The unified model discriminates better than any single evidence group (Reports 4 and 7).
- **H2:** Pre-specified interactions improve on the additive model (I tried to falsify this).
- **H3:** Interactions that are learned, if they help, are stable, interpretable and not fitted noise.
- **H4:** The logistic output can be calibrated into a probability that holds on independent data.
- **H5:** The calibrated probability stays valid under acquisition shift. I expected this to fail.
- **H6:** The adaptive workflow blocks unsafe updates (self-training, test leakage, no human approval) and supports
  bit-exact rollback.

## 3. Assumptions, stated explicitly

1. A candidate generator exists upstream and yields one connected region per candidate. TAL scores candidates and does
   not detect them.
2. Labels are expert ground truth. In Stage A they are true by construction, which is the best case for every model.
3. The log-odds are approximately additive in the f_i plus a few products. This is a strong assumption, and the
   nonlinear baseline tests it.
4. P(Y|x) is conditional on the candidate population, meaning the detector, the mix of mimics and the prevalence.
   Changing any of these changes P, even if the discrimination stays the same.
5. Each candidate is scored independently. Candidates from one patient are correlated, so all inference uses
   patient-cluster bootstrap and patient-grouped CV.

## 4. Known weaknesses of the formulation (before any experiment)

- **"Unified" is not new.** eta is a penalised logistic regression with feature engineering. Its scientific value
  depends on the features and the validation, not on the equation.
- **Products of standardised features are not invariant to centring.** The main effects and interactions trade off.
  Interaction coefficients are hard to interpret when there is collinearity.
- **Pre-specified interactions encode beliefs.** If the beliefs are wrong, an interaction adds variance without signal.
- **A single P mixes populations.** P is only meaningful for the population the calibration came from. Under a
  prevalence shift, a correctly calibrated model *must* be wrong in absolute terms.
- **Candidate-level P is not study-level P.** Taking the maximum candidate P, or assuming independence across
  candidates, does not give a valid patient probability. That is a separate problem and was not attempted here.
- **The learned-representation group is a surrogate.** No CNN was trained. A PCA embedding of the rotation-invariant
  radial intensity profile, fitted on training data only, stands in for "learned appearance". Conclusions about CNNs
  are therefore *not yet testable*.

## 5. Alternative formulations considered

- **Generalised additive model** (spline f_i learned, not fixed). This is the natural next step if nonlinearity matters.
- **Gradient boosting / small tree ensembles.** These were run as the nonlinear comparator.
- **Hierarchical (mixed) logistic model** with patient or site random intercepts. This handles clustering and site
  shift. It is relevant for real data.
- **Two-stage model:** a mimic-type classifier first, then cSS versus the residual. This uses the mimic labels directly.
- **Study-level models** (multiple-instance learning or a hierarchical Bayes count model) for patient-level probability.
