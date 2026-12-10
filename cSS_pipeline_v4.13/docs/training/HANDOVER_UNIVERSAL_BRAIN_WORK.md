# Handover: Universal Brain ideas → PERCIVAL benchmark work (2026-12-10)

For the next Claude session (Mac terminal). Read this whole file before doing anything. Then read, in this order:
1. `CLAUDE.md` (repository root);
2. `cSS_pipeline_v4.13/HANDOVER.md` (the owner's hard rules, section 2);
3. `cSS_pipeline_v4.13/docs/training/IDEAS_FROM_UNIVERSAL_BRAIN.md` (the full reasoning, sections 1-11);
4. `cSS_pipeline_v4.13/docs/training/FINAL_JOB_REPORT.md` (part M lost lesions, part L LUMOS).

---

## 1. Where things stand

- **Branch:** `claude/universal-brain-percival-ideas-ijdqqp`. Tip `e5c4d62` at the time of writing; check with `git log`.
- **Built from:** `claude/percival-final` (`b0376c5`, the last working version). Not merged, no pull request.
- **Main / default branch:** `claude/css-detection-audit-2esnbb` (= `claude/phase0-safety`). Do **not** merge into it without the owner's explicit OK.
- **Ignore:** `release/v5.14`, `main`, `experimental/*` and `claude/universal-brain-percival-ideas-4auvws` (the old pipeline).
- **Nothing in this branch is connected to the app or the training cycle.** All new code is evaluation-only and was tested on synthetic data only. No real data was read or trained on.

### Commits on this branch (oldest first)
| commit | what |
|---|---|
| 7323cdf | `IDEAS_FROM_UNIVERSAL_BRAIN.md` sections 1-7 (ideas, ranking, plans) |
| 5672996 | section 8: owner answers |
| 537293c | `percival/benchmark.py` (scorecard, frozen folds, processor hash) + `analysis.component_learning_curve` + `tests/test_benchmark.py` |
| fc6e9b9 | section 10: 8 more ideas |
| e5c4d62 | `tests/test_patch_parity.py`, `benchmark.protocol_holdout`, `benchmark.ablation_rows` |

### Owner answers (2026-12-10)
1. **GPU:** none, Mac only (M3 Pro, 36 GB). → Self-supervised pretraining is dropped.
2. **Unlabelled exams:** count unknown. → Not needed now.
3. **Lockbox patients with other exams under other codes:** none.
4. **More reads:** the owner will read whatever is needed.
5. **Per-hemisphere radiologist grades:** exist for about 500 cases, and more can be brought. → The biggest new opportunity (ideas 10.1 / 10.2).
6. **External pretrained model:** acceptable only if it runs fully locally (no data leaves the Mac). The owner prefers ideas that can be implemented.

---

## 2. What the new code does (plain explanation)

### `unified_engine/uengine/percival/benchmark.py` (`percival-bench/1.0`)
The data contract is **one dict per candidate, covering ALL candidates of every exam, read or not**:
`patient`, `study`, `cand_id`, `y` (1 cSS / 0 not / None unread), `score_albus` (= score_v4), optional `protocol`, plus any model inputs.
A model is a function `fit_predict(train_rows, test_rows, seed) -> scores for test_rows`.

| function | what it does |
|---|---|
| `make_folds(rows, k=5, seeds=(0..4), lockbox_base)` | Patient → fold for 5 seeds, stratified by cSS (reuses `validation.folds`). **Refuses lockbox patients.** |
| `save_folds` / `load_folds` | Writes the frozen fold file once. It is never overwritten, and an edited file is refused (sha check). |
| `processor_constants` / `processor_hash` | One fingerprint over patch schema, depth-map settings, z-clip, NOX feature list, eligibility version and detector version. If any of them changes, the hash changes. |
| `score_row(name, rows, F, fit_predict, ..., missed=, grades=, albus_not_shown=)` | One scorecard row, made of: AUC per seed; top-30 for the model and ALBUS over **all** candidates (drawn missed marks count in the denominator, via `meta.top30_all`); patients lost vs ALBUS; false positives per exam in the top 30; per-protocol subgroups; optional per-hemisphere grade kappa. |
| `append_row` / `read_rows` | Append-only scorecard (`.jsonl`). |
| `weighted_kappa`, `grade_agreement` | Patient-level L / R grade agreement (0-2, quadratic weights). |
| `protocol_holdout(rows, fit_predict, key="protocol")` | Train on all protocols but one, test on the left-out one. It refuses patients with exams on two protocols, and refuses lockbox patients. |
| `FEATURE_ABLATIONS`, `ablation_rows(rows, F, make_fit, columns)` | One row each for "without acquisition", "without pial depth" and "without score_v4", on the same frozen folds. |

### `analysis.component_learning_curve(rows, F, fit_predict, fractions, reps)`
Re-fits a **component** (NOX or LUMOS) on 25 / 50 / 75 / 100 % of each fold's training patients, stratified by cSS. It always
scores the same full test fold and ends with the verdict "still rising" (AUC gain > 0.01 on the last step) or "flat". The older
`analysis.learning_curve` (combiner only) is unchanged.

### Tests (all passing in the cloud)
- `tests/test_benchmark.py` (10 tests): repeatability, lockbox refusal, altered fold file refused, hash sensitivity, missed marks in the denominator, grade kappa, learning curve rising vs shuffled-flat, identical test patients at every fraction, protocol hold-out (transfer vs protocol-only shortcut), ablation rows.
- `tests/test_patch_parity.py` (3 tests): the whole-study and per-object patch routes give identical LUMOS input; the app `_maps` equals the extractor output; a repeat extraction is byte-identical. **No mismatch found.**
- Both use the project's isolation harness (`tests/_isolation.py`). The "refused write(s)" notice printed at the end comes from the shared cleanup (the existing tests print it too) and is harmless.

---

## 3. Hard rules (from HANDOVER section 2 + this job)

- Isolated tests only. Tests never read the owner's real project.
- **Never kill or bind ports 8765-8773, 8800, 8830, 8831.** The owner's reviewer sessions may be on them.
- `git add` by explicit file name only. Never commit patient data, images, `~/PERCIVAL_FINAL/`, `audit/final_results` content that holds names, or `.env` / settings files.
- No force-push. No model promotion. No change to `scripts/detect_css.py` (ALBUS is pinned).
- Study codes only (Study-NNN), never names or MRNs.
- **Real data is used only on fresh CLONES** of the project (the way FINAL_JOB did; see the clone tooling it used), never the live project. Check the live project's fingerprint before and after every run.
- The lockbox is never opened. The ~500 graded cases must be split dev / lockbox once, with the owner's typed confirmation, **before** any code reads a grade.
- Memory: 36 GB Mac. Run one heavy job at a time, and never run FreeSurfer tools by hand while a batch runs.

---

## 4. Work list, in order (each step: build → synthetic test → stop and report to the owner)

### Step A: run what exists on clones (no new science)
1. Write `scripts/bench_run.py` (research CLI). It must:
   - refuse the live project path and require a clone path;
   - print a one-line summary first.
2. Its adapter must build benchmark rows from what the training cycle already gathers:
   - reuse `percival_gui.gather` / `meta.exams_for_top30`;
   - include the unread candidates;
   - `protocol` from `review/<ID>_qc.json` (field strength + slice thickness → e.g. `1.5T3mm`, `3T`);
   - missed marks per study.
3. Models to score:
   - `albus` (score_v4 order);
   - `nox` (`learners.fit_tabular("logistic", ...)` on `meta.CHAR_NEW`);
   - `frozen-v1` (`meta.RECIPES["frozen-v1"]`).
4. Outputs, all written to `<clone>/percival/benchmark/`:
   - `folds_v1.json`;
   - `scorecard.jsonl` rows;
   - the `component_learning_curve` for NOX and for LUMOS-depth1 (`cnn.DepthEnsemble`; CPU 1-3 h);
   - `protocol_holdout` for NOX;
   - `ablation_rows` for NOX.
5. Acceptance: the ALBUS-only row reproduces FINAL_JOB_REPORT top-30 (45 / 46 cSS patients, same denominator). If it does not, stop and explain the difference.
6. Report to the owner in plain language: the learning-curve verdict (more reads vs better models), the scanner hold-out drop, and which input groups matter.

### Step B: split the graded cases once (prerequisite for 10.1 / 10.2)
1. Import the radiologist sheet. Reuse `scripts/compare_grades.py` reading (columns: Patient ID / R css / L css / cSS score).
2. Map patients to study codes. The patients already in the lockbox stay lockbox. Split the rest dev / lockbox with a salted
   rule (the same style as `split.rule`), stratified by grade.
3. Store the split with the lockbox machinery. Extend `lockbox.seal` usage or add a `grades` section, with a typed
   confirmation (e.g. `SEAL GRADE SPLIT`). Lockbox grades are never readable except through `authorize_evaluation`.
4. Tests: a lockbox grade read is refused; the split is deterministic; nothing changes without the confirmation.

### Step C: idea 10.2, patient-level grade head (evaluation-first)
1. From candidate probabilities (frozen-v1 out-of-fold) plus hemisphere, produce an L / R grade 0-2 with ≤ 5 parameters, e.g. thresholds on the expected count of cSS sulci, or the existing `score_css.py` rule applied to accepted top candidates.
2. Score it against the dev grades with `benchmark.grade_agreement` on the frozen folds.
3. Keep only if the weighted kappa beats the baseline "top-30 accepted → score_css".

### Step D: idea 10.1, grades as weak labels for NOX (multiple-instance)
1. Loss: candidate-level log loss on the read candidates + λ × a hemisphere-level term (a noisy-OR of the hemisphere's candidate probabilities vs grade > 0; optionally an ordinal term for grade 2), on dev graded patients only.
2. Pure numpy, extending `learners.PenalizedLogistic`. Choose λ inside the inner folds.
3. Keep rule: paired nested NOX + weak term vs NOX, lower bound of the AUC difference > 0 AND grade kappa not worse.

### Step E: smaller items
- **10.4** protocol-balanced weights in NOX training (cap each weight at 3×). Keep only if the minority-protocol subgroup improves with no overall loss.
- **10.6** a scorecard row recorded after each training cycle. The trained model must be **byte-identical** with and without the row (test).
- **Idea 3** thick-slice simulation (`imaging/synthetic_images.py`): ICC of each NOX measurement at 1 mm vs 3 mm; optional depth augmentation, kept only if the 1.5 T 3 mm paired delta has a lower bound > 0.
- **Idea 4** LUMOS trained on the middle band of NOX probability (band chosen inside folds).
- **Last / low prior:** idea 5, a local frozen 3-D encoder probe (torch, offline after a one-time weight download, licence check); 10.8, a LUMOS auxiliary NOX-measurement target.

### Not to do
Self-supervised pretraining (no GPU), per-scanner input layers, MNI / Destrieux as model inputs, bigger models.

---

## 5. How to run the tests (Mac, conda env `css`)
```
cd cSS_pipeline_v4.13
python tests/test_benchmark.py
python tests/test_patch_parity.py
bash tests/run_uscore_tests.sh      # the full PERCIVAL suite, before any commit that touches shared code
```

## 6. After each commit
Commit by file name, then push this branch only: `git push origin claude/universal-brain-percival-ideas-ijdqqp`.
Do **not** fast-forward the main branch (the root CLAUDE.md step) for this branch unless the owner says so.

## 7. Status after the 2026-12-09 session

- **Step A accepted.** `scripts/bench_run.py`; results in `BENCH_STEP_A_RESULTS.md`. The pass mark in section 4 step A.5 was a slip: in
  FINAL_JOB (`audit/final_results/final_l6_pair.json`) ALBUS is **44 / 46** and NOX is **45 / 46**. The run reproduced both, so no action is needed.
- **Step B accepted (code).** `uengine/percival/grade_split.py`, the lockbox guards, the import guard and the app button "Split graded cases…".
  Plan: `GRADE_LOCKBOX_PLAN.md`. The real split has NOT been done yet. Owner order: approve the plan -> merge into the main branch, build
  and install the app -> split in the live project on a day the owner chooses. Do not start step C before the owner says so.

## 8. Known issues (unrelated to this work)

- `tests/test_pensieve_move.py::test_move_verifies_then_deletes_and_restore_brings_back` can fail inside the full isolated suite: macOS
  writes AppleDouble `._*` files onto the test's exFAT disk image, so the folder listing has extra entries. It passes when run alone. Neither
  `app/pensieve_move.py` nor the test was changed on this branch. Known and unrelated: treat this one failure as not caused by a change
  unless it also fails alone.
