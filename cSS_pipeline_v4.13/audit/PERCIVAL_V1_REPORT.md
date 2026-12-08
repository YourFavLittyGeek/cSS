# PERCIVAL v1 on clones of the 117 exams (item 11 report)

> **Claim:** development only, single expert reader, internal nested cross-validation.
> This is not an independent or clinical validation.

- **Branch:** `claude/percival-v1-eval`. Evaluation tool only; **not for merging**.
- **Date:** 2026-12-08. **Production code:** `506d408` (the P2.2 merge).
- **Data:** clones of the 117 exams in a local work folder. Study-020 is excluded (owner decision 2026-12-07). The live project was not written (the fingerprints were checked around every detector run).
- **Model:** saved as **experimental** in the local work folder only. It was never registered and never activated.
- **Numbers:** the results files, `audit/p22_v1_results/p22_v1_summary.json` and `p22_v1_per_exam.json`, hold study codes and counts only.

## 1. What was done

1. **Detection.** The current detector ran on each of the 116 clones with the P2.1 defaults (`CSS_ZONE_WM_MM=4`, `CSS_SOFT_E1_CORE=1`).
   - 115 ran normally.
   - **Study-033 was refused by the detector's registration check** (shift 2.94 mm, edge bias 0.93 mm). The pipeline does this by design. It was not overridden (`CSS_ALLOW_BAD_REG` was not used). The exam is left out, together with its 63 earlier labels (8 cSS). It can return after re-registration (`prep_anat.sh`).
2. **Label transfer.** Earlier expert calls were moved onto the new candidates with `scripts/candidate_lineage.py`, **confident matches only** (IoU ≥ 0.5, one-to-one). `clone_reconcile.py` was not used.

   | Earlier labelled candidates | 1761 |
   |---|---|
   | Transferred (confident) | 1642 |
   | Possible match, stays NOT_REVIEWED | 36 |
   | No match, stays NOT_REVIEWED | 20 |
   | Left out with Study-033 | 63 |

   Uncalled candidates are not cSS labels and are not negatives either.
3. **Training.** Training used the development partition only, with **D2 on**.
   - Partitions: 101 development exams, 14 internal-validation exams (not read).
   - The training cycle dropped the internal-validation rows itself, so its test block reads `n = 0, not evaluated`.
   - 9 development exams have no labelled candidates, so **92 patients / 1472 candidates (108 cSS)** enter the nested cross-validation.
4. **Evaluation.** Patient-grouped nested cross-validation (`nested.py`), 5 outer × 3 inner folds.
   - Every number below is a held-out prediction: the patient's own fold never influenced it.
   - The one exception is the "final fit" model saved as experimental, which is not evaluated here.

## 2. Main result (nested, held-out)

| | Value (95% CI, patient bootstrap) |
|---|---|
| PERCIVAL AUC (pooled) | **0.912** (0.872–0.935) |
| PERCIVAL AUC (mean within outer folds) | 0.912 |
| Brier / log-loss | 0.044 / 0.162 |
| "Not red" (each fold's own cut) | sensitivity 0.972 (105/108), specificity 0.504, NPV 0.996 |
| "Green" (each fold's own cut) | sensitivity 0.759 (82/108), specificity 0.896, PPV 0.366 |

**Calibration** (10 bins of 147–148 candidates, held-out). The observed rate follows the score in each bin. For example, in the top bin the mean score is 0.448 and the observed rate 0.466 (0.388–0.546). No bin is clearly off.

**Components and ablations** (nested AUC):

| | AUC (95% CI) | vs PERCIVAL* |
|---|---|---|
| ALBUS (math) alone | 0.645 (0.577–0.690) | PERCIVAL +0.237 (0.183–0.314) |
| NOX (measurements) alone | 0.907 (0.856–0.935) | −0.025 (−0.059 to +0.009) |
| LUMOS (image) alone | 0.501 (0.352–0.657) | +0.380 |
| NOX + LUMOS | 0.910 | −0.027 (−0.060 to +0.006) |
| ALBUS + NOX | 0.906 | −0.024 (−0.060 to +0.009) |
| ALBUS + LUMOS | 0.669 | +0.214 |
| All components (stack) | 0.910 | −0.028 (−0.060 to +0.004) |

\* The "vs PERCIVAL" column is computed by `nested.py` from PERCIVAL's **uncalibrated** pooled log-odds, before each fold's own calibration. That is why it does not equal the plain difference of the AUC column.

**Reading:**
- Almost all of the discrimination comes from **NOX**. Nothing adds a measurable amount on top of NOX: every CI crosses 0.
- **LUMOS** is at chance on these data.
- **ALBUS** alone is weak at candidate level (0.645).

**Chosen meta-model:** `equal_mean` on the final fit. Across the outer folds it was `equal_mean` in 3 and `stack_logit` in 2. There were no stability warnings.

**Calibration inside nested:** within each outer fold, the Platt calibration is fitted **without patient weights** (`nested.py:135`, weights `None`). The final model uses patient-capped weights. The nested calibration therefore describes a slightly different procedure from the saved model. This is noted here and not changed.

## 3. PERCIVAL versus ALBUS in the top 30 per exam (requested addition)

`nested.py` does not compute `validation.top_k` / `top_k_gates`. They were computed in the report from the nested held-out predictions, with no change to the engine (`p22_v1.py report`).

### 3a. On the transferred expert calls (development, 92 patients, 37 with cSS)

| Top 30 per exam | ALBUS | PERCIVAL |
|---|---|---|
| cSS patients found | 29 / 37 | **36 / 37** |
| cSS candidates in the top 30 | 81 / 108 (0.750) | **98 / 108 (0.907)** |

- **Gate: FAIL.** One cSS patient found by ALBUS is lost by PERCIVAL: **Study-039**.
  - Its only cSS candidate is 22nd by ALBUS and **32nd** by PERCIVAL (just outside the top 30), with a held-out score of 0.004.
  - That patient is also the only one of the 37 that PERCIVAL misses.
- The gate is a hard rule (no patient may be lost against ALBUS). By that rule, v1 does **not** pass, even though it finds 7 more patients and 17 more cSS candidates than ALBUS.

### 3b. On the free reads (reference standard, `percival/reference_standard/records.jsonl`)

- **Exams evaluated:** 48 free-read exams.
- **Not evaluated:** 6 free-read exams are in the internal-validation partition, which D2 says not to read: Study-040, Study-041, Study-056, Study-068, Study-073, Study-082.
- **Lesions:** 130 free-read lesions. A lesion's marks are grouped as in the P2.1 arm-B check.
- **Ceiling:** only **66 / 130 (51%) of lesions are shown as a candidate at all** by the detector. This caps top-30 sensitivity at about 0.51 for any ordering.

| Free reads, top 30 per exam | ALBUS | PERCIVAL |
|---|---|---|
| Lesion sensitivity | 0.292 (38/130) | **0.423 (55/130)** |
| Difference (PERCIVAL − ALBUS), 95% CI (patient bootstrap) | | **+0.131 (+0.059 to +0.261)** |
| cSS patients found (of 29 with a positive hemisphere) | 21 | **26** |
| Patients found by ALBUS but lost by PERCIVAL | | **0** |

### 3c. Hemisphere agreement with the free reads (96 hemispheres, 48 exams)

| A hemisphere is positive when any of its candidates is… | Agree | κ | TP / FP / FN / TN |
|---|---|---|---|
| green (held-out band) | 56 / 96 | 0.23 | 38 / 37 / 3 / 18 |
| not red | 43 / 96 | 0.03 | 41 / 53 / 0 / 2 |

**At hemisphere level, agreement is poor.** The bands are set per candidate, and almost every hemisphere has some green or yellow candidate. So the bands are **not** a hemisphere-level cSS call.

## 4. Conclusion for the owner

1. **Discrimination is good inside development:** AUC 0.91, almost all from NOX. Calibration in held-out data is good.
2. **The top-30 gate fails** on the expert calls, by one patient (Study-039, rank 32 against 22).
3. **On the free reads, PERCIVAL beats ALBUS:** +13 points of lesion sensitivity, CI excludes 0, no patient lost.
4. **The detector is the main limit:** half of the free-read lesions never become a candidate.
5. **Model status:** the v1 model stays experimental and is **not activated**. Nothing here supports activation:
   - the top-30 gate fails;
   - single reader;
   - internal cross-validation only;
   - no independent test.

## 5. Changes made for this run (branch only, not for merging)

- **`unified_engine/uengine/percival/nested.py`:** an optional `score_extra` argument, which defaults to off. With it, every development candidate (labelled or not) gets a held-out score from the fold in which its patient is held out. This is needed for the per-exam top-30 ordering. Existing behaviour does not change without the argument.
- **`tests/test_v1_nested_score_extra.py`:** 2 tests.
  - With the argument, the reports are equal.
  - Each extra row is scored by its own patient's held-out fold.
  - Run with `tests/run_isolated_suite.py test_v1_nested_score_extra.py`: 2 tests, OK, ISOLATION PASS.
- **`reference_audit/tools/p22_v1.py`:** the item 11 tool (prepare / labels / detect / train / report). It refuses unless the P2.1 defaults are set and D2 is on. It refuses a work folder inside the project or a synced folder. It checks that no live file changed around every detector run.

## 6. Process notes

- **A slip:** earlier in this item, the new test was once run directly with `unittest` instead of through `tests/run_isolated_suite.py`. That run used only synthetic data, and the test was then re-run through the isolated runner (above). From here on, tests run only through the isolated runner.
- **Not used:** `/api/state`, `/api/results` and `/api/health`.
- **Not touched:** the vault (beyond the owner-mounted Pensieve read for clone inputs), the Dicom folder and the live project.
- **Privacy:** the committed files hold study codes and counts only. They contain no patient identifiers and no `/Users/` paths.
- **Clean-up:** after this commit, the clone and the MRI-derived caches in the local work folder are deleted. The experimental model file (weights and metadata, no images) is kept there.
