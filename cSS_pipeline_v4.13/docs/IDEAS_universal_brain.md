# Ideas from Universal Brain for Percival (reference only)

Source: facebookresearch/universal-brain (README, `processor.py`, `transforms.py`, `neuralbench_holdout.py`,
`launch.py`, configs; the paper PDF was not read). Its weights are for EEG/MEG/iEEG/fMRI/fNIRS and do **not**
apply to structural SWI. Only the ideas are used. No code or rule was changed for this note.

## User answers (2026-12-09)
- Compute: the Mac (M3, 36 GB) only, no GPU cluster.
- Patient grade in the benchmark: compared **per hemisphere** (left 0–2, right 0–2), not only the 0–4 total.
- Whether any rule saw labels of M01 / M12–M15: unknown -> stays an open check in `cohort_audit.py`.
- Content of the ~3000 future cases: unknown.

## Ranked ideas
| # | Idea | Decision | Notes |
|---|---|---|---|
| 1 | Widen the held-out guard | **Now** | Guard exists in `unified_score/uscore/common.py` (`CohortError`, `HeldOutAccessError`) for labelled fitting only. Extend to unlabelled use (normalisation statistics, thresholds, any pretraining), add T/M twin and repeat-scan exclusion (like `SIBLINGS` / `SHARED_PARTICIPANTS`), and make `scripts/fit_confidence.py`, `train_ranker.py`, `feature_report.py` use the same manifest loader. |
| 2 | One-row-per-version benchmark on M02–M11 | **Now** | Candidate AUC (LOPO), reference cSS lost, false positives per patient, grade vs radiologist **per hemisphere** (exact, within 1), run time; patient-bootstrap CIs. Held-out columns filled once, after freezing. Reuse `compare_pipelines.py` and `uscore/report.py`. Keyed on `scripts/VERSION` (fixed to v5.14.0). |
| 3 | Frozen, versioned candidate-patch processor | **Now (spec + hash)** | Fixed isotropic patch, local-cortex z normalisation, pial-normal orientation, core and pial-band masks; version + sha256 recorded next to feature/model/detector versions in `uscore/common.py`. Copies `Processor.from_tokenizer`. Must not change detection. |
| 4 | Position as model input | Test next | Coarse lobe/region, hemisphere, optional MNI coordinate from the existing FreeSurfer registration, with an unreliability flag (`u_reg` pattern). Risk: overfitting and the posterior-CAA shortcut; M25 has no T1, M18/M23 misregistered. |
| 5 | Frozen pretrained 3-D medical encoder + ridge logistic, nested LOPO | Test next (cheap, on the Mac) | Compare 5-predictor model vs PCA of embeddings vs both. Success criterion fixed beforehand (CI-separated log-loss, no extra reference cSS lost). Check the encoder licence. |
| 6 | Masked-patch self-supervised pretraining on ~3000 scans | **Defer** | Only if #5 is positive. Mac-only compute makes it slow; needs #1 and #3 first; risk of learning scanner/site differences. |
| 7 | One input layer per sequence (SWI/GRE/FLAIR/phase) | Defer | Only once a learned encoder exists; record sequence as a variable meanwhile. |
| 8 | Stimulus prediction; model-size scaling grids | Drop | No stimulus; 10 labelled patients cannot support scaling. |

## Background for the user
- **M vs non-M studies:** every scan has a study ID. Only IDs starting with **M** are real, eligible study patients
  (M02–M11 development, M01 and M12–M26 held-out). P (e.g. P006, P010), PH (phantoms), S (synthetic copies) and
  T (T01–T15 = re-exports of the same patients as M01–M15) are excluded from everything. See
  `unified_score/DESIGN_BEFORE_IMPLEMENTATION.md` section 0.
- **"About 3000 cases":** from `PROJECT_HANDOFF.md` (goal "speed and scale, about 3000 cases later", section P2):
  the larger future cohort the pipeline should eventually process. Its scanners, sequences and overlap with M01–M26
  are not yet known; these decide whether idea 6 is possible.
