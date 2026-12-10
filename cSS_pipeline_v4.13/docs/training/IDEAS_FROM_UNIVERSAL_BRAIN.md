# Ideas from Universal Brain to improve PERCIVAL (2026-12-10)

- Branch `claude/universal-brain-percival-ideas-ijdqqp`, from `claude/percival-final` (`b0376c5`). Document only: no code
  that changes behaviour, no training, no change to the live project or to `detect_css.py`.
- External source: `facebookresearch/universal-brain` (README, `processor.py`, `transforms.py`, `checkpoints.py`,
  `neuralbench_holdout.py`, `launch.py`, `configs/`, tests), shallow clone, read-only. The paper PDF was not read in full.
  Statements about it come from the README and the code.
- PERCIVAL facts come from the code at `b0376c5` and from `FINAL_JOB_REPORT.md` (part M, part L).
- After this document, Universal Brain is reference only.

---

## 1. What Universal Brain does that matters here (10 lines)

1. **A fixed, versioned processor** (`processor.py`): one function from recording to model input, rebuilt from the checkpoint's own config, so training and use cannot drift apart.
2. **Robust, clipped scaling** per channel (median / IQR style, clipped at ±20 or ±5) instead of raw values, so one scanner's range cannot dominate.
3. **One input layer per device and a shared encoder.** Worth it only because each device has thousands of hours of data.
4. **Each channel carries its position in standard space** (MNI305), so the model knows *where*, not only *what*.
5. **Self-supervised pretraining on 113k unlabelled hours** (masked reconstruction plus stimulus prediction), then labels are used only lightly.
6. **Frozen embeddings plus a small probe first,** and light fine-tuning only after that: a cheap, honest baseline before costly training.
7. **A strict held-out rule** (`neuralbench_holdout.py`, `transforms.DropSharedSubjects`, `MarkSiblingTest`): benchmark test subjects are removed from pretraining, including the *same person recorded in another study or on another device*.
8. **One fixed benchmark** (74 tasks, fixed splits). Every model gets one comparable row.
9. **Scaling curves** over model size and compute, used to decide whether to grow.
10. **Tests guard the processor and the hold-out** (`test_processor.py`, `test_transforms.py`), not only the model.

For a project with about 100 labelled patients, the transferable lessons are 1, 2, 6, 7, 8 and 9. Ideas 3 and 5 need data on
a scale PERCIVAL does not have.

---

## 2. PERCIVAL today, idea by idea (what already exists)

| Universal Brain idea | Nearest PERCIVAL part (file:line) | What PERCIVAL already does | Gap |
|---|---|---|---|
| Fixed versioned processor | `imaging/patches.py:25` `PATCH_SCHEMA = "css-patch/2.0"`, `:27` `NATIVE`, `:40` `_sha_arrays`, manifest `patch_sha` / `frame_hash` (`:30-31`); `percival/lumos_depth.py:26` `LUMOS_INPUT_DEPTH = "lumos-depth1"`, `cnn.py:17` `LUMOS_INPUT_NEW` | Patch extraction is versioned and each patch is hashed. The input kind is recorded in every model. The detector is pinned. | Nothing gives **one** combined hash (detector version + patch schema + depth-map version + scaling constants + NOX feature list) in the model record. |
| Robust clipped scaling | `lumos_depth.py:38` `scan_scale`: cortex median, 1.4826·MAD, clip at the 99.5th percentile; `:31` `Z_CLIP = (-8, 4)` | Already present, and it matches the detector's own cortical normalisation. | None worth building. |
| Per-device input layers | `meta.py:62` `ACQ_FEATURES` (TE, field, slice thickness, sequence, missing-value indicators) as NOX inputs | Acquisition is passed as features. The shortcut check gives AUC 0.45 [0.34, 0.56] (FINAL_JOB_REPORT §4), so these features carry no shortcut today. | See §4.3: not worth building. |
| Position in standard space | NOX `pial_dist_mm`, `cortex_frac` (`meta.py:51`); LUMOS-depth channels `cortex_share`, `csf_share`, `wm_share`, `pial_dist_div4` (`lumos_depth.py:28`) | Local position (depth from the pial surface, tissue mix) is already an input to both models. | Global position (hemisphere, Destrieux label, MNI) is not an input. See §4.4. |
| Self-supervised pretraining | none. `cnn.py:90` `SmallCNN` and `:219` `DepthCNN` are pure-numpy CNNs (im2col), trained from scratch with seed ensembles (`:187`, `:243`) | None. | See §4.1. |
| Frozen embeddings + probe | `learners.py:244` `PixelLogistic` (a probe on pooled pixels, not on embeddings) | A linear probe exists, but on raw pooled pixels. It carries no signal (L1: AUC 0.52). | See §4.2. |
| Held-out test data | `percival/lockbox.py` (`seal :102`, `is_lockbox :281`, `assert_no_lockbox :288`, `filter_out_lockbox :302`, `exam_blocked :188`, `blocked_names :215`, `authorize_evaluation :312`); `split.py:324` `leakage_audit` | A strong lockbox: sealed, salted patient hashes, exam and name blocking, audit log, opened once. | It guards **labelled** training paths. No unlabelled-image pool exists yet, so nothing guards one. This matters only if §4.1 is ever built. |
| Fixed benchmark | `validation.py:185` `top_k`, `:216` `lesion_level`; `meta.py:920` `top30_all` (over all candidates), `:964` `nested_top30`; `nested.py:100` `nested_crossfit`, `:72` `_paired_auc_delta`; L6 paired re-admission test | All the metrics exist, and the paired nested comparison exists. | Folds are re-drawn from a seed in each run (`validation.py:40`). There is no stored fold file and no one-row-per-version table. "Lesions not shown by ALBUS" (part M) lives in a separate report. |
| Scaling curves | `analysis.py:58` `learning_curve`, called at `meta.py:1098` | A learning curve exists, but only for the **combiner**, on the fixed out-of-fold table: NOX and LUMOS are *not* re-trained on the smaller patient sets. | It cannot tell whether NOX or LUMOS would improve with more patients. |
| Model size | `cnn.py` `SmallCNN` / `DepthCNN` (tiny, CPU) | A tiny model is already the default. | None. |
| Augmentation | `cnn.py:30` `AUGMENT_DOC` (u-flip, ±15° in-plane, intensity ±10 %, bias field, 1.5 T resolution simulation); `lumos_depth.py:131` (u-flip, intensity, ±0.5 mm shift along the normal) | Anatomically safe augmentation exists. The u-flip is within the patch, so it never swaps hemispheres. | The depth input has **no slice-thickness simulation**, and nothing measures NOX's stability under thicker slices. |

---

## 3. What PERCIVAL's real problems are, and what Universal Brain can and cannot fix

- **LUMOS adds nothing over NOX.** LUMOS-depth1 is not broken: alone it reaches AUC 0.79 (0.81 without Study-027), with
  shuffled labels at 0.45. Its gain on top of NOX is +0.005 [-0.006, +0.023]. Top-30 is 45 / 46 cSS patients in both arms.
  **The problem is redundancy and a ceiling, not a weak representation.** Better image features (pretraining, bigger models)
  attack the wrong problem unless they see something NOX cannot measure.
- **Lost lesions (M1-M4)** are mostly lesions ALBUS never *generates* or removes before ranking: 45 lesions in 21 patients
  without Study-027, with G8 (dark and ridge-like, lost later) the largest group. NOX, LUMOS and the combiner only *re-rank*
  candidates, so **no Universal Brain idea recovers a lesion that was never a candidate.** These ideas can only make the
  loss visible in every comparison.
- **Few labels:** about 1,761 labelled candidates, 139 cSS, 106 patients. Every extra learned parameter costs variance.
- **Thick slices / mixed scanners:** the 1.5 T 3 mm protocol carries most of G6 / G8. Robustness to slice thickness is a
  real, testable question.
- **Scanner shortcuts:** the current check is clean (0.45). Anything that adds per-scanner capacity re-opens the risk.

---

## 4. Candidate themes, checked

### 4.1 Self-supervised pretraining for LUMOS (masked 3-D patch reconstruction)
- **Does it address why LUMOS fails?** Mostly no. LUMOS already learns signal (0.79). It fails because that signal overlaps
  with NOX's and top-30 is at its ceiling. Pretraining could help only if it picks up patterns NOX does not measure
  (texture, shape across slices). With 3 mm slices and a depth-1 input, there is little 3-D structure to learn.
- **Cost:** high. No torch on the Mac path today (the CNNs are numpy), so this needs a new deep-learning stack. Masked
  reconstruction on a few hundred exams is feasible on CPU / MPS at tiny size but slow. A GPU is strongly preferable.
- **Risk:** the unlabelled pool must exclude lockbox patients at **patient** level, including their other exams
  (Universal Brain's `DropSharedSubjects` lesson). Such a filter does not exist for an unlabelled pool.
- **Verdict: big bet. Do not start** unless idea 2 (learning curve) shows LUMOS still climbing at 100 % AND idea 5
  (frozen probe) shows that image embeddings add something over NOX.

### 4.2 Frozen pretrained 3-D medical encoder + logistic probe
- **Idea:** take an existing, openly licensed 3-D medical-image encoder, freeze it, embed each LUMOS patch, and fit a
  penalised logistic probe. Compare NOX vs NOX + probe in the same nested folds. This is the cheapest way to learn whether
  "better image features" could ever help.
- **Caveat:** public encoders are trained on CT / T1 / T2 at near-isotropic resolution, not on thick-slice SWI. Transfer is
  uncertain. The embedding must be computed with the encoder frozen and without labels, so it adds no fitted parameters
  except the probe.
- **Cost:** 2-3 days. One-off CPU embedding of about 2,000 patches (minutes to an hour). Needs torch plus a weights download
  and a licence check. No GPU needed.
- **Verdict: test next**, after idea 2, with a low prior.

### 4.3 Per-sequence / per-scanner input layers
- With about 100 patients spread over several protocols, a separate layer per protocol has a handful of cSS patients each.
  It splits scarce data, and it gives the model a direct route to a scanner shortcut. The acquisition shortcut check is
  already clean.
- **Verdict: drop.** Keep acquisition for subgroup rows in the benchmark (idea 1) instead.

### 4.4 Position in standard space (hemisphere, Destrieux, MNI) as input
- Local depth and tissue mix are already inputs. Global location as a feature would let about 46 cSS patients teach the
  model *where cSS tends to be in this cohort*, which is overfitting and a site / cohort shortcut. Study-027's deep marks
  show how location can mislead.
- **Verdict: drop as a model input.** Keep hemisphere and lobe for **reporting** (per-hemisphere grade in the benchmark).

### 4.5 Processor contract
- Mostly exists: patch schema, patch and frame hashes, input-kind constants, robust scaling (§2).
- **Gap:** one combined `processor_hash` in the model record and a test that recomputes it.
- **Verdict: do now, as part of idea 1** (small).

### 4.6 Benchmark harness with frozen folds
- **Verdict: do now (idea 1).** It makes every later idea cheap to judge, and it is the direct lesson of NeuralBench plus
  the hold-out rule.

### 4.7 Scaling check (learning curve)
- **Verdict: do now (idea 2).** This is the single most decision-relevant number for the owner: import more cases, or
  stop building models.

### 4.8 Model sizes
- A tiny model is already the default. **Drop** as a separate idea. Bigger models only if idea 2 says so.

### 4.9 Augmentation and transforms
- Universal Brain's `transforms.py` is mostly hold-out bookkeeping, not image augmentation. PERCIVAL already has safe flips,
  intensity and bias-field augmentation, and no hemisphere swap.
- **Real gap:** slice-thickness simulation for the depth input, plus a **stability test** of NOX measurements under
  simulated thick slices (the 1.5 T 3 mm protocol is where lesions are lost).
- **Verdict: test next (idea 3).**

---

## 5. Ranked list (best value for cost first)

| # | Idea | Touches | Benefit vs real problems | Cost (Mac, no GPU) | Risk | Test and keep rule | Verdict |
|---|---|---|---|---|---|---|---|
| 1 | **Benchmark scorecard with frozen folds + processor hash** | evaluation, app (Model Center); `percival/validation.py`, `meta.py` (`top30_all`, `nested_top30`), `nested.py`, new `percival/benchmark.py` | Every version judged on the same patients and folds. "Lesions not shown by ALBUS" and per-protocol rows sit beside AUC, so a model cannot look good while lost lesions or thick-slice exams get worse. | 3-4 days; seconds to minutes per row | Low. The lockbox must be absent from the fold file (asserted). | Synthetic cohort: same model twice gives an identical row; changed processor gives a changed hash. Keep: it replaces ad-hoc reports. | **do now** |
| 2 | **Component-level learning curve** (NOX and LUMOS-depth1 re-trained on 25 / 50 / 75 / 100 % of development patients, inside nested folds, 5 repeats) | evaluation; `analysis.py` (new function beside `learning_curve`), `nested.py` | Answers "more cases or better models?" for each component, and whether LUMOS's gap to NOX is closing with data. | 2-3 days; NOX minutes, LUMOS-depth CNN about 1-3 h on CPU | Low: no new model. Small-fraction points are noisy (report intervals). | Synthetic data with a planted signal must show a rising curve; shuffled labels a flat one. Keep: always (it is a measurement). | **do now** |
| 3 | **Thick-slice simulation:** NOX stability test plus a depth-input augmentation | NOX, LUMOS; `imaging/synthetic_images.py`, `lumos_depth.py:135` `augment_depth` (new optional step), tests | Targets the 1.5 T 3 mm protocol, where G6 / G8 concentrate. Shows which NOX measurements are protocol-fragile. | 2 days; CPU minutes on synthetic data | Low. The augmentation stays off unless it passes the keep rule. | Synthetic volumes resampled 1 mm → 3 mm: report the ICC per NOX measurement. Augmentation is kept only if the nested NOX + LUMOS paired delta on the 3 mm subgroup has a lower bound > 0. | **test next** |
| 4 | **LUMOS aimed at NOX's blind spots:** train or evaluate LUMOS on the candidates where NOX is unsure (middle band of NOX probability), or on the NOX residual | LUMOS, combiner; `meta.py` (`_fit_image`, stack features), `nested.py` ablation | Attacks redundancy directly, instead of asking LUMOS to relearn what NOX knows. | 2 days; CPU hours | Overfitting: fewer training candidates. The band must be chosen inside folds. | Paired nested: NOX vs NOX + banded LUMOS, 5 seeds. Keep only if the lower bound > 0 **and** top-30 patients or lesions improve. | **test next** |
| 5 | **Frozen pretrained 3-D encoder + probe** | LUMOS; new `percival/frozen_probe.py` (research only) | Cheap test of whether richer image features add anything over NOX. Gates idea 7. | 2-3 days; one-off CPU embedding; needs torch and a weights licence check | Domain mismatch (CT / T1 vs SWI). Probe overfitting (keep it strongly penalised). | Same nested folds as L6. Keep only if NOX + probe minus NOX has a lower bound > 0. | **test next** (after 2) |
| 6 | **Unlabelled-pool firewall** (patient-level, covers a patient's other exams) | evaluation; `percival/lockbox.py` (reuse `filter_out_lockbox`, `exam_blocked`), test only | Prerequisite for any use of unlabelled exams (idea 7), learned from `DropSharedSubjects`. | ½ day; test plus one helper | None (it only removes data). | Synthetic: a lockbox patient's second exam under another code must be refused. | **do now (only if idea 7 is ever planned)** |
| 7 | **Self-supervised masked pretraining of a tiny 3-D LUMOS encoder** on all non-lockbox exams | LUMOS; new training stack | Only if 2 and 5 say image features are the bottleneck. | 2-3 weeks; GPU strongly preferred | Lockbox leak (needs idea 6); scanner shortcut in the embedding. | Same as 5, plus the shortcut check on the embedding (acquisition from embedding, patient-level AUC ≈ 0.5). | **big bet** |
| - | Per-scanner input layers; MNI / Destrieux / hemisphere as inputs; bigger models | | Split scarce data or add shortcut routes. | | | | **drop** |

---

## 6. Implementation plans for the top 2

### 6.1 Idea 1: benchmark scorecard with frozen folds

**Files**
- New `unified_engine/uengine/percival/benchmark.py`:
  - `BENCH_VERSION = "percival-bench/1.0"`.
  - `make_folds(dev_patients, k=5, seeds=(0..4), y_patient)`: uses `validation.folds`. It writes `benchmark/folds_v1.json`
    (patient → fold per seed, plus a sha256) and refuses if any patient is in the lockbox (`lockbox.assert_no_lockbox`).
  - `processor_hash(model)`: sha256 of detector version, `PATCH_SCHEMA`, `NATIVE`, `LUMOS_INPUT_DEPTH`, `DEPTH_SHAPE`,
    `Z_CLIP`, the NOX feature list and `RULES_VERSION`.
  - `score_row(model_or_recipe, dev, folds)`: one row with:
    - candidate AUC (fold-stratified, with interval);
    - top-30 cSS patients and lesions over all candidates (`top30_all`), including drawn missed marks;
    - patients lost vs ALBUS (the list);
    - lesions not shown by ALBUS (constant per detector version, from the part-M runner, carried as context);
    - false positives per exam at the red threshold;
    - per-hemisphere grade agreement with the radiologist (when grades exist);
    - subgroup rows for 1.5 T 3 mm vs the rest, and with / without Study-027;
    - `processor_hash`, folds sha, code commit.
  - It appends the row to `benchmark/scorecard.jsonl` and never edits earlier rows.
- `meta.py` / `nested.py`: an optional `folds=` argument, so `nested_crossfit` can consume the frozen fold file. The default
  behaviour is unchanged.
- App: a read-only table in Model Center (later step, separate approval).

**Steps:** (1) the module plus synthetic tests; (2) the `folds=` pass-through, with a test that default runs are
byte-identical; (3) rows for ALBUS-only, NOX, frozen-v1, recorded on clones (no real-data training in this job; the owner runs
them later); (4) the app table.

**Tests** (`tests/test_benchmark.py`, synthetic cohort from `imaging/synthetic_cohort.py`):
- identical row on a repeat run;
- a lockbox patient in the dev list → refused;
- a changed `Z_CLIP` → changed hash;
- the fold file is stable across processes;
- a default `nested_crossfit` is byte-identical with and without the module imported.

**Acceptance rule:** all tests pass, the existing suite is unchanged, and the ALBUS-only row reproduces the FINAL_JOB_REPORT
top-30 numbers (45 / 46) on clones.

### 6.2 Idea 2: component-level learning curve

**Files**
- `analysis.py`: new `component_learning_curve(dev, arrays, component, fractions=(.25,.5,.75,1), reps=5, folds=None)`.
  For each fraction and repeat, sample patients **stratified by cSS status**, re-fit the component (NOX logistic via
  `learners.fit_tabular`; LUMOS-depth1 via `cnn.DepthEnsemble`) inside each outer fold, and score the held-out patients of
  the **full** fold, so the test set is the same at every fraction.
- It outputs AUC and top-30 patients per fraction, with an interval over repeats, plus a fitted slope over the last two
  points and a plain verdict: "still rising" / "flat".

**Steps:** (1) the function plus synthetic tests; (2) the CLI entry in `scripts/` (research only, writes to a chosen output
folder, refuses the live project path); (3) the owner runs it on clones.

**Tests:**
- a synthetic planted signal gives a curve rising with fraction;
- shuffled labels give a flat curve near 0.5;
- the held-out patients are the same set at every fraction;
- no lockbox patient ever appears;
- the default `learning_curve` is unchanged.

**Acceptance rule:** the tests pass. **Decision rule for the owner (written now):** if NOX's 75 → 100 % gain is above +0.01
AUC or more than one top-30 patient, importing more labelled cases is the best next step. If LUMOS is still rising while NOX
is flat, ideas 4 / 5 become worth doing. If both are flat, stop model work and put effort into the detector's lost lesions
(part M, G8).

---

## 7. Open questions for the owner

1. **GPU access:** is there any (a university cluster, a cloud credit)? Without one, idea 7 stays off the table.
2. **Unlabelled exams:** how many SWI exams exist beyond the about 150 development patients, unread but usable as images?
3. **Lockbox images:** do any lockbox patients have *other* exams (follow-up, another scanner) stored elsewhere under a
   different code? If yes, the firewall (idea 6) must catch them before any unlabelled use.
4. **More labelled cases:** if idea 2 says NOX is still rising, how many more cases could you read, and from which protocols
   (especially 1.5 T 3 mm)?
5. **Per-hemisphere grades:** are radiologist grades per hemisphere recorded for the development patients, so the
   benchmark can include them?
6. **Licences:** are you willing to add torch and an external pretrained encoder (research only) for idea 5?

---

## 8. Owner answers (2026-12-10) and what they change

| # | Answer | Consequence |
|---|---|---|
| 1 GPU | Mac only (M3 Pro, no GPU) | Idea 7 (self-supervised pretraining) is **dropped**. Everything else runs on the Mac CPU. |
| 2 Unlabelled exams | unknown | Not needed now: no remaining idea depends on unlabelled images. |
| 3 Lockbox patients with other exams | none | Idea 6 (firewall) is no longer urgent. Keep it as one cheap test, written only if unlabelled images are ever used. |
| 4 More reads | as many as needed | If idea 2 shows NOX still rising, the next step is more reads, weighted toward the 1.5 T 3 mm protocol. |
| 5 Per-hemisphere grades | yes, for about 500 cases, more possible | **New, important.** Add a patient-level row to the scorecard (idea 1): PERCIVAL-assisted grade vs radiologist, per hemisphere (weighted kappa, existing `compare_grades.py` logic). These grades are a second, much larger label source. They cannot train candidate-level models directly, but they can test patient-level performance on far more patients than the about 100 read candidate by candidate. The ~500 graded cases must be split once into development vs lockbox **before** any use, and lockbox patients' grades stay sealed. |
| 6 External pretrained model | acceptable only if it runs locally (no data leaves the Mac); owner prefers ideas that can be implemented | Idea 5 stays possible: a frozen encoder runs fully offline after a one-time weights download, and no patient data is sent anywhere. It moves **after** ideas 1-4. |

**Revised order:** 1 scorecard (now with the per-hemisphere grade row) → 2 learning curve → 3 thick-slice check → 4 LUMOS on NOX's unsure cases → 5 local frozen-encoder probe. 6 only if needed; 7 dropped.

---

## 9. Built (2026-12-10): ideas 1 and 2, synthetic tests only

- `unified_engine/uengine/percival/benchmark.py` (new, `percival-bench/1.0`):
  - frozen folds (`make_folds` / `save_folds` / `load_folds`: never overwritten, sha-checked, lockbox patients refused);
  - `processor_hash` over the patch / depth / NOX / eligibility constants plus the detector version;
  - `score_row`: AUC per seed, top-30 for the model and ALBUS over all candidates (missed marks in the denominator), patients lost vs ALBUS, false positives per exam in the top 30, subgroups by protocol, optional per-hemisphere grade agreement (weighted kappa);
  - `append_row` / `read_rows` (append-only scorecard).
- `analysis.component_learning_curve` (added; the existing `learning_curve` is unchanged): the component is re-fitted on 25-100 % of each fold's training patients and scored on the same full test fold.
- `tests/test_benchmark.py`: 8 tests, all passing:
  - repeat runs give an identical row;
  - a sealed lockbox patient is refused;
  - an altered fold file is refused;
  - the hash changes when a constant changes;
  - missed marks count in the lesion denominator;
  - the grade kappa is right;
  - a planted signal makes the curve rise, and shuffled labels stay near 0.5;
  - the test patients are identical at every fraction.
- Not done, by the rules of this job: no run on real data, no app screen, nothing wired into the training cycle. Next step for
  the owner: run the scorecard rows (ALBUS-only, NOX, frozen-v1) and the learning curve on clones, on the Mac.

---

## 10. More ideas from the repository (second reading, 2026-12-10)

Sources: `launch.py` (grids, `balance_datasets`, `queue_evaluations`), `configs/grids/ablations.yaml`, `test_launch.py`
(`test_hcp_family_groups`, `test_cross_device_holdouts`, `test_neuralbench_yamls_preprocess_as_the_pretraining`), the
NeuralBench probe workflow (`frozen_no-agg_attentive`) and the stimulus-prediction pretraining target.

| # | Idea | Universal Brain source | PERCIVAL part / files | Benefit | Cost (Mac) | Risk | Keep rule | Verdict |
|---|---|---|---|---|---|---|---|---|
| 10.1 | **Weak labels from the ~500 per-hemisphere grades.** Train with "the top candidates of this hemisphere must agree with its grade" (multiple-instance learning on NOX scores) | learning mostly from data without detailed labels | NOX / combiner; new `percival/weak_grades.py`; `benchmark.grade_agreement` | About 5x more patients than the candidate-level reads; directly addresses "few expert labels" | 1 week; CPU minutes (NOX-sized) | Grades must be split dev / lockbox **once, before use**; the grade conventions (adjacent sulci) are noisier than calls | Paired nested: NOX + weak-grade term vs NOX on the candidate benchmark, lower bound > 0, AND the grade kappa is not worse | **test next (top)** |
| 10.2 | **Patient-level grade head:** candidate scores + position → L / R grade 0-2 | attentive probe pooling many tokens into one answer | combiner / app; `score_css.py` logic stays the reference; new head in `percival/` | Ties the detector to the reported score; measurable on 500 patients | 3-4 days | Overfitting the head (keep it to a few parameters) | Weighted kappa vs radiologist on frozen folds is better than "accepted top-30 → score_css" | **test next** |
| 10.3 | **Leave-one-protocol-out test:** train on 3 T, test on 1.5 T 3 mm, and the reverse | studies / families / devices held out whole | evaluation; `benchmark.py` (protocol-grouped folds) | Direct scanner-dependence measure (thick slices, mixed scanners, shortcuts) | 1 day | None (evaluation only) | Report only; a large drop flags a scanner dependence | **do now** |
| 10.4 | **Balance protocols in training** (equal total weight per protocol) | `balance_datasets` | NOX / LUMOS training weights; `meta.py` weight construction | Stops the majority scanner from dominating | 1 day | Small protocols get high weight (noise); cap the weights | Scorecard: subgroup AUC on the minority protocol improves with no overall loss | **test next** |
| 10.5 | **App-vs-training preparation parity test** | test that evaluation preprocesses exactly like pretraining | `imaging/patches.py`, `lumos_depth.py`, app scoring path; new test | Catches silent mismatches after updates | ½-1 day; synthetic | None | Byte-identical patches / measurements by both routes on a phantom | **do now** |
| 10.6 | **Automatic scorecard row after every training run** (stored, not acted on) | `queue_evaluations` after each checkpoint | `meta.train_cycle` (call `benchmark.score_row`, record only) | A visible trend; no hand comparisons | 1 day | Must not change what a cycle trains or promotes | The cycle's model is byte-identical with and without the row | **test next** |
| 10.7 | **Fixed ablation list:** without acquisition, without pial depth, without score_v4, LUMOS on / off | `configs/grids/ablations.yaml` | evaluation; `nested.py` `ABLATIONS` (exists) → run on frozen folds via the benchmark | Shows which parts matter, comparably over versions | 1 day | None | Report only | **do now** (extends the existing `ABLATIONS`) |
| 10.8 | **LUMOS auxiliary target:** predict NOX measurements from the patch (no labels), then cSS | stimulus prediction as a second training target | LUMOS; `cnn.py` `DepthCNN` | Uses unlabelled candidates | 3-4 days; CPU hours | May make LUMOS **more** like NOX (the current problem) | Paired NOX + LUMOS vs NOX, lower bound > 0 | **last / low prior** |

**Suggested order:** 10.5 and 10.3 (cheap, safe) → 10.7 → 10.1 + 10.2 (the big gain, after the grades are split once) →
10.4, 10.6 → 10.8 only if the rest leave room.

---

## 11. Built (2026-12-10): ideas 10.5, 10.3, 10.7 (synthetic tests only; nothing wired in)

- **10.5 parity**, `tests/test_patch_parity.py` (3 tests, pass), on the synthetic study from `synthetic_images.write_study`:
  - the whole-study route (`patches.extract_study`, used by gather and scoring) gives the same SWI patch, valid mask, object mask and LUMOS input as the per-object route (`extract_objects`: marks, extents, second look);
  - the app's `_maps` equals the extractor output;
  - a repeat extraction gives byte-identical patch hashes.
  - **Result: no mismatch found.**
  - The "refused write(s)" notice printed at the end comes from the shared temp-folder cleanup. The existing `test_stage2_extent_outline.py` prints it too.
- **10.3 leave-one-protocol-out**, `benchmark.protocol_holdout`:
  - trains on all protocols but one and tests on the left-out one;
  - refuses lockbox patients, and refuses patients with exams on two protocols;
  - test: a signal shared across protocols transfers (AUC > 0.7), while a signal present only in 3 T falls to chance on 1.5 T 3 mm.
- **10.7 fixed ablation list**, `benchmark.FEATURE_ABLATIONS` + `ablation_rows`:
  - removes, one at a time: acquisition, pial depth, score_v4;
  - one scorecard row each, on the frozen folds; the component ablations stay in `nested.ABLATIONS`;
  - test: removing the signal column drops AUC to chance, and a group that matches nothing is reported as skipped.
- `tests/test_benchmark.py`: now 10 tests, all passing on two consecutive runs.
- **Still to do:**
  - 10.1 / 10.2 need the ~500 grades split once (dev / lockbox) before any code reads them;
  - 10.4, 10.6 and 10.8 are not started.
