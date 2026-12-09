# PERCIVAL training: code audit and new training architecture (2026-12-09)

- Scope: how PERCIVAL learns today, read from the CODE (not the reports) on `claude/percival-p2.2c` (`2e0f5ca`).
- Files read: `uengine/percival/meta.py`, `nested.py`, `validation.py`, `learners.py`, `cnn.py`, `split.py`, `eligibility.py`,
  `lockbox.py`, `lockbox_seal.py`, `app/percival_gui.py` (training cycle, gathering, acceptance), `scripts/review_web.py` (training-review mode).
- Two findings were checked with a small synthetic simulation (section 3, items 1 and 2). The rest are read from the code; items
  marked **to check** need the live data or a test to confirm.
- Nothing was changed in the code. This is a plan for Claude Mac and for the owner.

---

## 1. Plain-language summary (for the owner)

**What is good and should stay:** patients are never split across learning and testing; folds are balanced; the honest
"nested" estimate exists; the leakage audit and the lockbox are strong; nothing becomes active by itself.

**What is wrong (the important ones):**
1. **The top-30 comparison only ranks candidates you have read.** In training-review mode you read the top 30 + 5 + 5. Unread
   candidates are left out of the ranking, so a model that pushes unread candidates into the top 30 is never caught, and lesions
   you never saw are invisible. In a simulation this made PERCIVAL look perfect (100 %) when it truly found 79 %.
2. **The saved model's probabilities are too high.** Calibration is fitted with "patient weights". In a simulation the average
   predicted chance was 37 % above the real rate. The honest check (nested) is calibrated without weights, so it does not describe
   the saved model.
3. **"Improved" compares numbers from different data.** A new NOX / LUMOS is called "improved" when its error is lower than the
   previous version's error - but that error was measured on a different set of patients. It is not a fair comparison, and
   freezing a component depends on it.
4. **Scanner settings are used as clues.** NOX now receives field strength, echo time, slice thickness and sequence. If one scanner
   was used more for cSS patients, NOX can learn "this scanner = cSS" instead of the lesion.
5. **The recipe changes every cycle.** Each cycle re-chooses the NOX model type, the LUMOS model type, the outline, whether to use
   your marks, and the combiner. With few patients these choices flip by chance, so two versions differ for random reasons.
6. **LUMOS at 0.50 may be broken, not useless.** Exactly 0.50 is what a model that gives every candidate the same number scores.
   The simple image model is allowed a penalty so strong that it can become constant. This must be diagnosed before more training.
7. **Your training reads may show the AI.** Outside blind mode the reviewer loads PERCIVAL scores when they exist. Reads with the AI
   visible are recorded as "not blind", and the ground-truth rules may then refuse them. **To check.**
8. Three held-out groups (test group, fresh 30+30, lockbox) and a setting that silently sends new patients to test (see the
   previous plan). Decided: lockbox only, everything else trains.

**The new way to train (section 5):** one fixed recipe; each cycle compares the new version with the old one and ALBUS on the
SAME patients; the top 30 is judged on the whole list (you complete the few unread candidates that either ordering puts in its
top 30); LUMOS is repaired before it is used; scanner settings are not clues; reads are blind to the AI; one final test.

---

## 2. How training works today (code map)

```
your reads (calls + drawn missed cSS)
   -> gather (percival_gui._gather / _examples): candidates.csv + measurements + MRI patches + labels; eligibility rules
   -> leakage audit + dataset manifest (split.leakage_audit, datasets.build)            -> refuses on any leak
   -> train_cycle (meta.py:798)
        component_oof: 5 patient folds (stratified)
           LUMOS: pixel_logistic vs cnn  (+ with / without your marks, core vs extent outline)   -> chosen by paired bootstrap
           NOX:   logistic vs gbt vs forest (+ with / without confirmed re-detections)            -> chosen by paired bootstrap
           ALBUS: Platt recalibration of score_v4 (order never changes)
        discover: 6 combiners (ALBUS only ... boosted stumps) on the same folds -> simplest within one paired SE
        calibrate (within-fold Platt) -> thresholds (red / green) -> uncertainty ensemble (20 bootstraps)
        final refit on all development patients
        nested_crossfit: the whole procedure inside 5 outer folds -> honest development estimate + ablations
   -> registered as experimental (D2 on: acceptance always says "needs the lockbox") -> owner decides
```

---

## 3. Findings (most important first)

| # | Finding | Where | Evidence | Effect |
|---|---|---|---|---|
| 1 | **Top-30 is computed on labelled candidates only.** `evaluate_test` / the v1 evaluation rank `rows`, and `rows` are only candidates with an eligible label. With training-review mode (top 30 + 5 of ranks 31-60 + 5 of the tail, `review_web.py:139`) most low-ranked candidates are never labelled. | `meta.py:1068`, `percival_gui.py:_gather (labelled=True)` | Simulation (60 exams, 40-140 candidates): true PERCIVAL top-30 lesion sensitivity 0.79, ALBUS 0.65; computed on labelled only: 1.00 and 0.85. 5 of 24 cSS patients and 8 of 34 cSS lesions invisible. | The per-cycle comparison and any future top-30 claim are optimistic and can hide a lost patient. The v1 figure (36 of 37) is probably optimistic for the same reason when its exams were not read in full. |
| 2 | **Calibration of the saved model uses patient-capped weights; the nested estimate does not.** Weighted calibration targets the weighted base rate, not the real candidate rate. Also the nested folds use `thresholds()` while the saved model uses `stable_thresholds()`. | `meta.py:834, 836`; `nested.py:125-126` | Simulation (92 patients, skewed candidate counts): mean predicted 0.046 vs observed 0.034 (ratio 1.37) with weights; 1.00 without. | Scores / bands of the saved model are shifted upward; the honest check describes a different model. |
| 3 | **Module "improved" compares log loss across different datasets.** `module_report` subtracts the previous model's log loss (its own patients) from this one's. `component_freeze` refuses or allows adoption on that verdict. | `meta.py:741`; `percival_gui.py:614` | Read from code. Log loss depends on prevalence and case mix. | Components adopted / refused at random. |
| 4 | **Acquisition settings are NOX inputs** (`acq_te_ms`, `acq_field_t`, `acq_slice_mm`, `acq_seq_swi` + indicators). | `meta.py:63`; `percival_gui.py:693` | Read from code. **To check:** do field strength / sequence differ between the cSS and CAA source folders? | Shortcut learning: high internal AUC that will not transfer. |
| 5 | **The recipe is re-selected every cycle** (NOX family, LUMOS family, outline, marks on/off, combiner, penalty). Single seed (0). | `meta.py:406-564, 653` | Read from code. | Version-to-version differences are partly chance; comparisons between cycles are noisy. |
| 6 | **LUMOS may be collapsing to a constant.** Pixel-logistic penalty grid goes to 10^4 (`learners.py:252`); the simplest-within-1-SE rule prefers it; AUC exactly 0.50 is the signature of constant output. Footprint channel blanked since P2.2 (`cnn.py:18`), leaving 2 maps. When no LUMOS kind can be evaluated, the code falls back to the CNN (the most complex), not the simplest (`meta.py:441`). | as listed | Read from code; **to check** on the live cache (spread of LUMOS out-of-fold scores, chosen penalty). | LUMOS adds nothing and the reason is unknown. |
| 7 | **AI scores are loaded in non-blind reads.** `_meta_full` loads `percival/scores/<ID>.json` unless blind (`review_web.py:1208`). The ground-truth class is "verified blind" only for initial reads with `ai_visible` False (`call_ledger.py:308`). | as listed | Read from code; **to check** what training-review reads record. | Training labels may be AI-influenced, or refused as ground truth. |
| 8 | **Three held-out mechanisms + a hidden new-patient policy.** Locked test group (unused under D2), fresh 30+30 cohort, lockbox; `partition_of` assigns new patients by the current policy (random 20 % to test by default). | `split.py:78-92, 154-226`; `meta.py:802-807` | Read from code. | New patients can silently leave training. Already decided: lockbox only, development_only, release the old test group. |
| 9 | **The nested estimate inherits the outer "use the marks" decision**, which was made on all development patients (including each outer fold's held-out patients). | `meta.py:825`; `nested.py:119` (`compare_marks=False`) | Read from code. | Small optimism in the honest estimate. |
| 10 | **A missing ALBUS score becomes 0.0** (a real value) instead of missing. | `percival_gui.py:675` | Read from code. | Rare; wrong input when it happens. |
| 11 | **Acceptance can never pass in a cycle** (D2). Every model is "experimental". | `meta.py:1079` | Read from code. | Not a bug, but the screen must say so (decided). |

---

## 4. Principles for the new training

1. **One recipe, frozen during the cycles.** Learn the weights each cycle; do not re-choose the model types. Re-choose the recipe
   only at a planned review point, once, with the nested procedure.
2. **Every comparison is paired.** New version vs previous version vs ALBUS, trained and tested on the SAME patients and folds.
3. **The reader's view is the measure.** Top 30 per exam, ranked over ALL candidates of the exam, never only the labelled ones.
4. **Labels are AI-blind** and their sampling is recorded (inclusion probability per candidate).
5. **No scanner shortcuts.** Acquisition is for checking subgroups, not for predicting.
6. **One final test** (lockbox, 120 patients), opened once with a frozen model.

---

## 5. New training architecture

### 5.1 Data
- **Development:** every non-lockbox patient. Split policy `development_only`; the old internal-validation group released into
  development (owner decision 2026-12-09).
- **Lockbox:** 120 patients, sealed before detection; blind free read done gradually.
- **Labels per candidate:** call (cSS / not cSS), reader, AI-visible flag, read mode, and **inclusion probability** from the
  sample plan (top 30: 1; ranks 31-60: 5 / 30; tail: 5 / n_tail). Unsure / out of scope / conflicts: excluded as now.
- **Missed cSS marks:** kept as today (LUMOS examples after the origin check; NOX after confirmed re-detection).

### 5.2 The recipe (fixed for cycles 1-2, reviewed once after cycle 2)
| Part | Fixed choice | Why |
|---|---|---|
| ALBUS | score_v4, monotone recalibration (unchanged) | the detector is pinned |
| NOX | penalised logistic on the NOX measurements **without acquisition features**; one coefficient per measurement | strongest component (AUC 0.91); interpretable; stable with few patients |
| LUMOS | **off in the combiner until it passes the diagnostic (5.4)**; then one fixed kind | at 0.50 it only adds noise |
| PERCIVAL combiner | `stack_reg` (regularised logistic on the component log-odds + missing indicators + disagreement) | middle complexity; no per-cycle re-choice |
| Calibration | within-fold Platt, **the same weighting in the saved model and in the nested check** (no patient-cap weights; inverse inclusion weights when training-review labels are used) | probabilities that mean what they say |
| Seeds | 5 seeds, averaged | removes single-run luck |

### 5.3 One cycle
1. Process the next ~60 development patients (seeded order). Read them in training-review mode, **AI hidden**.
2. **Top-30 completion read (small):** before training, the app lists any candidate that the current model OR ALBUS puts in an
   exam's top 30 and that you have not called; you call those few. Then the top-30 comparison is exact for both orderings.
3. Train the frozen recipe on all development patients so far.
4. **Paired report** (same patients, same folds, nested): new version vs previous version vs ALBUS:
   - patients with cSS found in the top 30 (and which patients are lost vs ALBUS);
   - cSS lesions in the top 30 (lesions you drew as missed count in the denominator);
   - AUC with its interval; calibration (observed vs predicted).
5. Decision rule (written before the cycle): keep training while the new version is not worse than the previous one on
   patients found; stop the cycles when two cycles in a row add nothing beyond the interval, or when the 260 are read.

### 5.4 LUMOS repair (before LUMOS returns to the combiner)
1. Check for constant output: spread of the out-of-fold LUMOS scores, the chosen penalty, per-fold AUC.
2. Sanity tests on synthetic and on real patches: the model must over-fit a small training set (it can learn at all); with shuffled
   labels it must fall to 0.5 (no leak); a one-number baseline (darkness inside the patch) gives the floor it must beat.
3. Cap the pixel-logistic penalty so it cannot become constant; fix the fallback to the simplest kind (`meta.py:441`).
4. LUMOS returns only when, on the paired nested comparison, NOX + LUMOS is better than NOX alone.

### 5.5 Final evaluation (once)
Freeze the recipe and the model (hash) -> pre-registered plan (already the seal's plan file) -> open the lockbox once -> process
the 120, score with the frozen model and ALBUS -> top 30 per exam over all candidates, against your blind free read.

---

## 6. Work list for Claude Mac (on top of the P2.3 items already sent)

1. Top-30 over ALL candidates of each exam in every evaluation (cycle report, nested, lockbox); report unread candidates in each
   ordering's top 30; add the **top-30 completion read** list to the reviewer.
2. Record inclusion probabilities from `sample_plan` on every label; use inverse-inclusion weights in training, calibration and
   lesion metrics; drop the patient-cap weights from calibration; use the same calibration and threshold function in the nested
   check and the saved model.
3. Replace the cross-dataset "improved" verdict: compare the module with and without the change on the same patients and folds
   (paired); `component_freeze` uses that.
4. Remove acquisition features from the NOX inputs (keep them for subgroup calibration / drift); add a shortcut check: a model on
   acquisition alone predicting the patient's cSS status (should be near 0.5).
5. Frozen recipe mode for cycles (NOX logistic, `stack_reg`, LUMOS off until repaired), 5 seeds; recipe review only by an explicit
   owner action.
6. LUMOS diagnostic and repair (5.4).
7. Training-review reads never load PERCIVAL scores; record `read_phase=initial`, `ai_visible=False`; confirm the labels are
   accepted as primary ground truth; add a test.
8. Paired per-cycle report (5.3 step 4) in Model Center, with the written stop rule.
9. Small fixes: missing score_v4 -> missing (not 0.0); nested must re-decide the marks inside each outer fold.
10. Tests for every item; synthetic data only; no real-data training by the build.
