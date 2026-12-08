# PERCIVAL P2.2: start training quickly (report)

- **Branch:** `claude/percival-p2.2`, from production `71c4b16` (P2.1 merge).
- **Date:** 2026-12-08.
- **Merge:** waits for the owner's "MERGE P2.2".
- **Item 11** (PERCIVAL v1 on the 117) runs only after the merge and the app rebuild.
- **Tests:** synthetic only (`tests/test_p22.py`, 27 tests, temporary folders).
- **Live project:** read-only.
  - Its only use was the registry read for section 4: study codes and counts. The vault was never opened.
  - Fingerprinted before and after: unchanged.

## 1. Verification first: verdict per item (file:line at `71c4b16`)

| # | Claim | Verdict | Where (71c4b16) |
|---|---|---|---|
| 1 | Calibration ignored the patient weights | CONFIRMED | `meta.py:780` `V.calibrate(meta_oof, y, MFID, None, …)` |
| 1 | The meta-ensemble bootstrap fit was unweighted | CONFIRMED | `meta.py:805` `Meta(chosen).fit({…}, y[idx], g[idx])` |
| 1 | The fit_nested validation logloss was unweighted | CONFIRMED | `ml_component.py:124` |
| 2 | LUMOS had no origin check on the marks | CONFIRMED | `meta.py:190` `_with_marks` (called at :293, :388) |
| 2 | LUMOS input includes the object footprint | CONFIRMED | `cnn.py:13` `CHANNELS[2] = "object_footprint"` |
| 3 | NOX includes x2_core_contrast_nu and has no acquisition features | CONFIRMED | `meta.py:57-58` |
| 4 | acceptance() had no patient- or lesion-level gate | CONFIRMED | `meta.py:1010` |
| 5 | No code hashes in models or manifests; submit appends without checking the chain | CONFIRMED | `datasets.py` manifest; `workflow.py:129` |
| 6 | A batch import runs with the vault locked | NOT CONFIRMED | already refused at `import_wizard.py:317-321` (Standard / Incognito), and the vault is open whenever the app lock is off. A general check was added anyway (now :316). |
| 6 | Several MRN matches mint a new patient | CONFIRMED | `import_wizard.py:624-625` (`existing[0] if len(existing) == 1 else ID.add_patient(…)`) |
| 7 | No seal tool (seal() took a ready-made list) | CONFIRMED | `lockbox.py:102` |
| 8 | No lockbox guards in the app, reviewer or export | CONFIRMED | no call to `lockbox` in `percival_gui.py`, `review_web.py` or `study_export.py` |
| 9 | No training-review sample | CONFIRMED | `review_web.py`: REVIEW_BUDGET covers soft-rule lists only |
| 10 | The blind gate compared counts with the whole list | CONFIRMED | `review_web.py:1659-1660` `len(c) >= len(s.df)` |
| 12 | Series choice sorts by the finest voxel only | CONFIRMED | `series_detect.py:116-122` |
| 12 | Series choice explains Study-020 | NOT CONFIRMED | only one SWI series was imported for Study-020 (magnitude, 0.17 × 0.17 × 1.2 mm, 1072 × 1272 × 120 = 164 M voxels); no other SWI was available to choose |
| 13 | css_qc and score_css take the first non-phase JSON alphabetically | CONFIRMED | `css_qc.py:24-38`; `score_css.py:337-349` |
| 13 | NIfTI sidecars: EchoTime and MagneticFieldStrength not parsed | CONFIRMED | `series_detect.py:92-97` (SeriesDescription and ImageType only) |

## 2. Changes (current file:line)

**1. Patient weights**
- Calibration: `meta.py:834`.
- Ensemble bootstrap: `meta.py:859`.
- Validation logloss: `ml_component.py:124`.

**2. LUMOS**
- New training blanks the footprint map. Defined in `cnn.py:14-27`: `FOOTPRINT_NEW = False` and `LUMOS_INPUT_NEW = "lumos-swi2"`.
- The input stays 3 × 49 × 25, so the patch caches are unchanged.
- Models without the `use_footprint` key load with the footprint (`from_json` default True), and the pretrained baseline is unchanged.
- The image origin check `image_origin_auc` (`meta.py:273`) uses the same rule as NOX: if AUC > 0.75 the marks are not used, and the reason is recorded (`meta.py:~460-472`).

**3. NOX `v000-p22`** (`meta.py:59-90`)
- `CHAR_NEW` = CHAR without x2_core_contrast_nu, plus TE, field, slice, SWI-sequence and two missing indicators (item 13).
- Missing values are imputed inside each fold.
- This is the default for new training. Old models keep their stored feature list.

**4. Gates**
- `validation.top_k` / `top_k_gates` (`validation.py:182-215`); `evaluate_test` reports them; `acceptance` (`meta.py:1076-1123`) applies them.
- Without data the result is "not evaluable", reported as a warning.
- Models stay experimental unless activated by hand (unchanged).

**5. Provenance**
- `provenance.code_hashes()` covers the 3 named files plus `percival/*.py` (22 files and a digest). It is recorded in every model (`meta.py:890`) and dataset manifest.
- `workflow.submit` verifies the chain first and writes nothing if it is broken (`workflow.py:134`).

**6. Import**
- A general locked-vault refusal (`import_wizard.py:316`).
- Several MRN matches now reuse the earliest-created record and record a conflict: uuids and file key, never an MRN (`:602`).
- Read-only reports: `duplicate_patient_report` (`:620`) and `unlinked_report` (`:651`).

**7. Seal tool** (`percival/lockbox_seal.py`, new)
- Seed "percival-lockbox-v1".
- Development patients = every patient of the given codes.
- All exams of a lockbox patient are sealed. The analysis exam is the earliest DICOM study date.
- sealed.json records the selection and its counts as salted hashes only.
- It refuses when there are:
  - unlinked exams;
  - duplicate conflicts;
  - development codes without a record;
  - lockbox exams that already have detector output.

**8. Lockbox guards**
- `percival_gui.lockbox_blocked` (`:523`, fails closed) is used in `_maps` (:538), `_maps_ext` (:562), `_gather` (:638), `score_study` (:1594) and the `_train` selection.
- Reviewer: `review_web.lockbox_blocked` (study() refuses; preload skips).
- Export: `study_export._lockbox` (`:95`).
- The free-read server is the exception: it logs every access (`free_read_web.py:150, 166, 263`) as `free_read_access`, with a salted exam hash, in the lockbox events log.

**9. Training-review mode** (`review_web.py:135-165`; `--train-review` or `CSS_TRAIN_REVIEW=1`)
- Shows the top 30 by rank, plus a seeded 5 of ranks 31–60 and 5 of ranks > 60.
- Seed = sha256("percival-train-sample-v1|" + study code).
- Saved to `review/<ID>_sample_plan.json`. It is reused for the same list; a changed list keeps the old plan as `.prev.json`.
- Free marks work as before.

**10. Completion**
- `finished` = every SHOWN candidate called, compared as a set (`review_web.py:1707, 1725`).
- Active seconds per exam come from the page (visible and input within 60 s) and are stored in the final record.
- An uncalled candidate is never a label (`percival_gui.label_summary`: rows without a call history are skipped).

**12. Series choice** (`series_detect.py:131-185`, `choose_detail`; `choose()` keeps its signature)
- Series with fewer than 10 slices are skipped.
- DERIVED / SECONDARY / MPR / REFORMAT series sort last.
- An SWI over 40 M voxels is refused when a native SWI within the limit exists.
- When only an oversized SWI exists, `scripts/swi_resample.py` resamples it in-plane to 0.5 mm:
  - it runs from `run_css.sh:62-65`, for new imports only;
  - the SWI is resampled trilinearly; the phase and work/raw by nearest neighbour or trilinearly on the same grid;
  - the field of view is kept;
  - the original is kept in work/;
  - the step is recorded in the manifest as "swi_resample".

**13. Acquisition**
- `run_css.sh` records the imported NIfTI and its own sidecar in the manifest (`swi_source`).
- `css_common.swi_sidecar` (`:261`) is used by `css_qc.read_acq` (`:24`) and `score_css` (`:338`).
- Sequence = SWI if ImageType OR SeriesDescription / ProtocolName names SWI / SWAN / SWIp.
- Slice thickness falls back to the NIfTI voxel when the JSON has none.
- `series_detect` parses TE (ms) and field from NIfTI sidecars. A missing value is None, never 0.
- **Existing outputs do not change:** an exam without a `swi_source` record (every exam processed before P2.2) keeps the exact pre-P2.2 rule, which is tested (same keys, same values).

## 3. What this does not do (stated plainly)

- **Item 11 is not run yet.** It waits for "MERGE P2.2" and the app rebuild.
- **How item 11 will be run** (with the owner's correction):
  1. calls are transferred with `scripts/candidate_lineage.py` (IoU ≥ 0.5, one-to-one "confident" only); split, merged and unmatched candidates stay NOT_REVIEWED;
  2. results come from nested CV (`nested.py`), not from train_cycle's in-sample calibration;
  3. the claim is "development only, single expert reader, internal nested CV".
- **Study-020 stays excluded.** With the resample rule it can be re-imported later as a new processing, if the owner decides.
- **The reviewer's lockbox check is by exam hash only.** An exam imported for a lockbox patient after the seal is blocked in the app and the export (patient check) but not in the reviewer until it is added to the seal.
- **The resample step has been tested on synthetic volumes only.** No real oversized exam has been processed with it.

## 4. Lockbox readiness (live registry, read-only)

- **Registry:** 117 exams; 117 patient records; every exam linked by `import:mrn`.
- **Unlinked:** 0.
- **Duplicates:** 0 image duplicate groups and 0 recorded MRN conflicts.
- **MRN-level duplicates:** not evaluated, because the vault was not opened.
- **Consequence:** all 117 patients are development patients, so a seal now would select 0 patients. The lockbox can be sealed only after new exams are imported, with the vault unlocked by the owner, and before their detection.

## 5. Test suite

`python tests/run_isolated_suite.py` (`tests/run_isolated_suite.py`; the full suite, isolated):
- **Run 1:** 880 tests, 1 failure, 2 errors. Live fingerprints changed: 0. Both causes were in this branch's own tests:
  - `test_p22.T7Seal` left `CSS_BASE` pointing at a deleted temporary folder, which broke the two `test_pathway_rules` tests that ran after it. It now restores the variable.
  - `test_review_priority.test_meta_wiring` anchors the exact reviewer lines that item 9 changed. The anchors were updated, and the test now also checks that training-review mode is off for blind and validation reads.
- **Run 2:** 880 tests, 0 failures, 0 errors, 3 skipped. Live fingerprints changed: 0. Writes refused by the guard: 0. **ISOLATION RESULT: PASS.**

## 6. Privacy

Every committed file is checked for:
- no MRN, names, accession numbers or dates of birth;
- no `/Users/` paths;
- study codes only.

The test registry uses synthetic codes and uuids.
