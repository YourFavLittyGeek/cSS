# Task D: Model performance and uncertainty

All values are **development-stage, internal cross-validation estimates** on one cohort, with labels from one expert reader. They are not independent or clinical validation. **No model was refitted and no prediction was recomputed in this stage.** Per-candidate out-of-fold predictions are not committed (they are MRI-derived and were deleted after each run). Every new statistic requested in D2 therefore depends on a re-run on the owner's Mac.

## D1. Configurations (verified in code and records)

| Model | Role | Inputs | Fit | Evaluation design | Source |
|---|---|---|---|---|---|
| ALBUS | Candidate generator; its `score_v4` ranks | Detector score `score_v4` | **None** (score as stored). In combiners it is fold-recalibrated (`MathRecalibration`). | Scores pooled over all folds | `scripts/bench_run.py` `fit_albus`; `final_l.py` |
| NOX | Quantitative candidate characterisation and ranking | `meta.CHAR_NEW` measurements, including acquisition inputs | Penalised logistic (`learners.fit_tabular('logistic')`) with `training_weights` | Patient-grouped 5-fold CV | `bench_run.py` `make_nox` |
| frozen-v1 | Integrated stack | ALBUS (recalibrated) + NOX logits. **LUMOS off** (`image_kinds = []`). | `stack_reg` combiner on inner out-of-fold logits (5 inner seeds), fitted on **outer-training rows only** | Patient-grouped 5-fold, frozen `folds_v1.json` | `bench_run.py` `make_frozen_v1` |
| LUMOS-depth1 | Image appearance | 7-channel depth patch; CNN ensemble (1,713 parameters per member) | 20 epochs | Patient-grouped 5-fold (L6 design) | `final_l.py`; `final_roc_points.json` |
| NOX+LUMOS, ALBUS+NOX(+LUMOS) | Experimental combiners | Component OOF logits | Combiner **cross-fitted on the OOF table with the same folds** | 5 fold seeds | `final_l.py` pair (L6) |

**Labels.** In both the training and evaluation sets, the labels are the reader's (R1) calls on candidates, under the app's ground-truth rules: 1,761 read candidates, 139 cSS, 106 registry patients, and 45 patients with a cSS candidate.

**Warning on a coincidence.** The **139 cSS *candidates*** (R1 calls, from `manifest_117.csv`) and the **139 R2 free-read *lesions*** are unrelated quantities that happen to share a number.

**Evaluation set consulted before?** Yes. These same development exams and calls were used to choose the thresholds, rules, features and recipes. See also C.3: the "test"-labelled exams are in the CV.

## D2. AUROC with patient-clustered uncertainty (committed; fold seed 0)

The source is `audit/final_results/final_roc_points.json`, written by `final_l.py` `roc_block`:

- **Bootstrap unit:** the patient (registry id).
- **Replicates:** 1,000, with rng seed 0.
- **Resamples:** the same patient resamples for every model, so the intervals are paired by construction.
- **Interval:** percentile 95 %.
- **One-class replicates:** not stated in `roc_block`. In the L6 deltas they are dropped.

The CI below is the statistical (patient) uncertainty for seed 0. "Seed spread" is the min-max range over the 5 fold seeds; it measures fold-assignment variability and is **not a confidence interval**.

| Model | Seed-0 AUROC [95 % patient-bootstrap CI] | 5-seed mean (seed spread) | Without Study-027: seed 0 [CI] |
|---|---|---|---|
| ALBUS (`score_v4`) | 0.705 [0.642, 0.758] | 0.705 (no fit, so no spread) | 0.704 [0.634, 0.751] |
| NOX | 0.892 [0.846, 0.924] | 0.905 (0.892-0.912) | 0.896 [0.850, 0.924] |
| LUMOS-depth1 | 0.807 [0.762, 0.847] | 0.800 (0.779-0.813) | 0.816 [0.770, 0.856] |
| LUMOS-swi2 CNN | 0.724 [0.663, 0.781] | — | 0.730 [0.661, 0.784] |
| ALBUS+NOX | 0.885 [0.841, 0.918] | 0.898 (0.885-0.911) | 0.894 [0.849, 0.922] |
| NOX+LUMOS | 0.907 [0.869, 0.935] | 0.910 (0.900-0.916) | 0.902 [0.863, 0.929] |
| **frozen-v1** (benchmark) | **no clustered CI committed** | 0.911 (0.906-0.916) | not run |
| NOX (benchmark, frozen folds) | no clustered CI committed | 0.910 (0.906-0.914) | not run |
| ALBUS (benchmark) | — | 0.707 (0.694-0.724)* | — |

\* The benchmark's ALBUS row varies across seeds although ALBUS has no fit. The committed L6 ROC file has a constant 0.7046. The likely reason is that the benchmark averages AUROC *within folds*, so fold assignment changes the value; this is not stated in the record. Reconcile before quoting.

**Discrepancy.** The LUMOS-depth1 seed-0 AUROC is 0.807 in `final_roc_points`, but 0.7935 in the committed L1 output that earlier documents quote. The file itself notes "now 0.8071 vs committed_l1 0.7935", reflecting the different designs of L1 and L6. Use 0.807 [0.762, 0.847] for the L6 design and state which design is meant.

### Paired comparisons

**NOX+LUMOS − NOX and ALBUS+NOX+LUMOS − ALBUS+NOX** (`final_l6_pair.json`). These use a paired patient bootstrap: 1,000 replicates, rng seed = fold seed, one-class replicates dropped, percentile 95 %.

| Seed | NOX+LUMOS − NOX [95 % CI] | ALBUS+NOX+LUMOS − ALBUS+NOX [95 % CI] |
|---|---|---|
| 0 | +0.015 [+0.0005, +0.040] | +0.021 [+0.005, +0.047] |
| 1 | +0.004 [−0.006, +0.016] | +0.008 [−0.003, +0.023] |
| 2 | −0.006 [−0.016, +0.007] | +0.005 [−0.006, +0.020] |
| 3 | +0.008 [−0.007, +0.029] | +0.015 [−0.001, +0.041] |
| 4 | +0.005 [−0.005, +0.022] | +0.014 [−0.000, +0.037] |
| Mean Δ (seed spread) | +0.005 (−0.006 to +0.015) | +0.012 (+0.005 to +0.021) |

**What the committed summary reports, and why it is wrong.** It gives "CI [−0.0064, 0.0226]", which is the **mean of the per-seed bounds. That is not a pooled CI and must not be called one.**

**What is defensible:**

- The seed-0 paired CI for NOX+LUMOS − NOX just excludes 0.
- In 4 of 5 seeds the CI includes 0.
- By the pre-registered rule (mean lower bound > 0 and top-30 not fewer), **LUMOS was not re-admitted**.
- Top-30 cSS patients are unchanged: 45 of 46 in every arm.

**ALBUS+NOX vs NOX.** ALBUS+NOX is *below* NOX in **5 of 5 seeds**, both with and without Study-027 (`stage15_derived.json`). No paired CI for this difference is committed.

**frozen-v1 − NOX (benchmark).** The difference of 5-seed means is +0.001 (0.911 vs 0.910), with identical top-30 counts: 45 of 46 patients and 136 of 191 lesions. **No paired, clustered CI exists.** The benchmark outputs (`scorecard.jsonl`, per-row scores) are Mac-local.

### Requested but not computable here

The following are **blocked** because they need per-candidate out-of-fold scores:

- patient-clustered CIs for frozen-v1;
- a paired frozen-v1 − NOX CI;
- a pooled multi-seed interval.

**Recommended procedure (owner's Mac):**

1. Re-run `bench_run.py run` on the frozen folds, saving per-row OOF scores locally.
2. For each seed, run a patient bootstrap of the AUC difference: 2,000 replicates, rng seed 20261211, the same resamples for both models, one-class replicates dropped and counted, percentile CI.
3. Report two things:
   - (a) the seed-0 CI;
   - (b) a pooled interval from the **seed-averaged score** per candidate, bootstrapped by patient.

   Report the seed spread separately.

## D3. Stacking leakage (R7)

**What leaks.** In single-level stacking (`final_l.py` pair: "combiner cross-fitted on the out-of-fold table with the same folds"), the combiner for outer fold *k* is trained on out-of-fold component logits of the *other* patients. Those logits came from component models whose training sets **included fold-*k* patients**. A held-out patient therefore influences the combiner that scores it, indirectly. `nested.py` lines 3-6 describe exactly this mechanism.

**Affected estimates:**

- **All L6 combiner AUROCs:** NOX+LUMOS, ALBUS+NOX and ALBUS+NOX+LUMOS, plus the NOX+LUMOS − NOX and ALBUS+NOX+LUMOS − ALBUS+NOX deltas, and the corresponding rows of `final_roc_points.json`.
- **Not affected by this mechanism:**
  - **NOX alone and LUMOS alone**, which are component OOF scores with no combiner;
  - **ALBUS**, which has no fit;
  - **benchmark frozen-v1.** `make_frozen_v1` builds inner OOF logits from **outer-training rows only** and fits the combiner there ("outer test patients never seen", `bench_run.py` lines 122-150). This is properly nested with respect to the outer fold. One residual caveat: the recipe was chosen on this same cohort, which is selection, not R7 leakage.

**Direction and size.** Usually optimistic for the combiner, but the size is not quantified. FINAL_JOB calls it "mild" without a measurement.

**Can it be removed without changing the dataset?** Yes. `uengine/percival/nested.py` `nested_crossfit` already implements full nested cross-fitting: component choice, meta-model, calibration and thresholds are all inside each outer fold, with 5 outer and 3 inner folds, paired patient-bootstrap ablations, and a patient-leakage assertion. **It has not been run for these comparisons, and FINAL_JOB R1 notes that it does not run the 5-seed averaging.** A fully nested evaluation is feasible on the existing labels. **No leakage has been corrected; no such run exists.**

## D4. Recommendation

- **NOX alone should be the primary ranking model in the paper.** It is the best-supported component: AUROC 0.892 [0.846, 0.924] at seed 0, and a 5-seed mean of 0.905 in L6 (0.910 in the benchmark). Its estimate is free of stacking leakage.
- **The integrated stack must not be described as superior.**
  - frozen-v1 − NOX is +0.001 with no interval and identical top-30 results.
  - ALBUS+NOX is worse than NOX in all seeds.
  - LUMOS's gain is small, inconsistent across seeds, leakage-affected, and failed its pre-registered re-admission rule.
- **ALBUS is a candidate generator.** Its ranking (AUROC about 0.70) is clearly inferior to NOX's.
- **All results come from one development cohort with one reader.** Protocol hold-out (NOX, trained on the other protocols): 1.5T 3 mm 0.828, 3T 0.891. These indicate some acquisition dependence (BENCH_STEP_A).
