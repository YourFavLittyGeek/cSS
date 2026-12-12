# Detector comparison: core vs 5 mm extent vs full extent vs nnU-Net

Research only. Nothing here changes `scripts/detect_css.py`, the reader's calls, outlines or marks, or anything the app shows.

## What is compared

| Method | What it is |
|---|---|
| `core` | Production candidates: the pinned detector's ridge core (`review/ID_candidates.nii.gz`). |
| `extent` | Production display outline: the same candidates grown through the dark map, stopped 5 mm from the core (`refine.py`). |
| `full` | `scripts/detect_css_fullextent.py`: the same growth rule with the 5 mm limit raised to 20 mm. `--rescue-dropped` also grows objects the detector dropped at the size or slice gate. Those never passed the vein / microbleed / artifact rules. |
| `nnunet` | nnU-Net v2 trained on your corrected outlines (`scripts/nnunet_css.py`), out-of-fold predictions only. |

Every method is scored by `scripts/compare_detectors.py` on the same studies against the same marks:

- **Lesions found:** your cSS calls (found when the mask covers 30 % of your outline, or touches the core when there is no outline) plus your missed marks (found when the mask is within 1 voxel of the mark).
- **Volume covered:** share of your corrected-outline volume inside the mask, mean Dice with your outlines, and spill (volume outside your outlines).
- **False positives per exam:** objects that touch no lesion and sit on a candidate you called not cSS. Objects that touch nothing you marked are counted apart as unmarked, because they are unknown, not proven false.

Locked test / held-out studies (test partition in `labels/study_meta.csv` or Percival's latest dataset manifest, and M27 to M36) are skipped before any of their marks are opened. There is no switch to include them.

Caveat: your corrected outlines were drawn starting from the 5 mm extent (median Dice 0.91 with it). A gain of the full extent over it is conservative; a loss does not prove the 5 mm limit right.

## On your Mac

Use a separate folder for this branch, so your normal checkout and the app are untouched:

```
cd ~/path/to/cSS
git fetch origin
git worktree add ~/percival-detector-test origin/claude/detector-extent-test
cd ~/percival-detector-test/cSS_pipeline_v4.13
conda activate percival
export CSS_BASE="$HOME/css_project"     # the project folder that holds your reviewed exams
ls "$CSS_BASE"/review/*_calls_*.csv | head -3     # shows the reader name after _calls_
```

### 1. Paired detector test

```
python scripts/compare_detectors.py --reader "YOUR_READER_NAME"
python scripts/compare_detectors.py --reader "YOUR_READER_NAME" --rescue-dropped --out "$CSS_BASE/results/detector_comparison_rescue"
```

Results: `$CSS_BASE/results/detector_comparison_summary.csv` and `_per_study.csv`.

### 2. nnU-Net baseline (separate Python environment)

```
python3 -m venv ~/nnunet-env && source ~/nnunet-env/bin/activate && pip install nnunetv2
export nnUNet_raw=~/nnunet/raw nnUNet_preprocessed=~/nnunet/preprocessed nnUNet_results=~/nnunet/results
conda activate percival
python scripts/nnunet_css.py export --reader "YOUR_READER_NAME" --raw "$nnUNet_raw"
source ~/nnunet-env/bin/activate
nnUNetv2_plan_and_preprocess -d 501 -c 3d_fullres --verify_dataset_integrity
cp "$nnUNet_raw/Dataset501_cSS/splits_final.json" "$nnUNet_preprocessed/Dataset501_cSS/"
for f in 0 1 2 3 4; do nnUNetv2_train 501 3d_fullres $f -tr nnUNetTrainer_250epochs -device mps; done
conda activate percival
python scripts/nnunet_css.py objects --pred ~/nnunet/results/Dataset501_cSS/nnUNetTrainer_250epochs__nnUNetPlans__3d_fullres/fold_*/validation \
    --out "$CSS_BASE/variants/nnunet"
python scripts/compare_detectors.py --reader "YOUR_READER_NAME" --variant nnunet="$CSS_BASE/variants/nnunet"
```

Training five folds on Apple silicon (`-device mps`) takes hours to days. `nnUNetTrainer_250epochs` is a shorter run than the default 1000 epochs. The folds are grouped by patient, so two exams of one patient are never split between training and validation.

Note on `--pred`: the shell expands `fold_*`; pass each folder after its own `--pred` if your shell does not (`--pred .../fold_0/validation --pred .../fold_1/validation ...`).

## What counts as better

- **Full extent beats the 5 mm extent** when, on the same studies: volume covered rises clearly (5 points or more), mean Dice does not drop, missed marks found rises, and false positives per exam stay the same. If coverage rises but Dice falls and spill grows faster than coverage, the growth is leaking into veins: not better.
- **nnU-Net beats the detector** when, out of fold: lesions found is at least the detector's, mean Dice is higher than the 5 mm extent, and false positives plus unmarked objects per exam are no higher. With about 25 exams and 71 outlines this is internal cross-validation only, on outlines anchored to ALBUS's own extent: a lead, not a validation claim.

## Not done here

- **One command from an SWI folder to a scores spreadsheet.** Scores are computed from the candidates you accept; a one-step command would produce unreviewed scores, which the pipeline is built to avoid. `scripts/run_all.sh` already runs SWI to candidates in batch.
- **One held-out set replacing the lockboxes.** Choosing or opening a new held-out set spends it, and the project rule is never to open the lockbox. That needs your decision on which patients form it.
