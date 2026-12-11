# OVERNIGHT JOB FOR HYDROGEN - LUMOS-3D and full lesion extent (2026-12-09)

From the owner. Autonomous overnight job. Work alone; do not wait for answers; take the safest option for every open question and
list it in the report. Be creative inside the rules below.

Claude Mac is running the FINAL JOB on `claude/percival-final` at the same time (detector Part M / D, end suite, build). You do NOT
touch that branch and you do NOT touch the detector. Your job is LUMOS and lesion extent only.

---------------------------------------------------------------------------------------------------------------------------------

## 0. Why this job exists (read this first)

What we know (all measured, development data, single expert reader, patient-grouped cross-validation on clones):

| Model | Held-out AUC |
|---|---|
| NOX (30 measurements) | 0.91 (0.89 without Study-027) |
| LUMOS v1 as shipped (pixel_logistic picked by the selection rule) | 0.50 - learns nothing |
| LUMOS "swi2" CNN | 0.72 |
| LUMOS "depth1" CNN (Claude Mac, `uengine/percival/lumos_depth.py`) | 0.79 (0.81) |
| NOX + LUMOS-depth1 minus NOX | +0.005 [-0.006, +0.023] -> not re-admitted, LUMOS is OFF |

Results: `audit/final_results/final_l1_diagnosis*.json`, `final_l6_pair*.json` on `origin/claude/percival-final`.

The owner's two observations, and what the code says about them:

1. **The detector does not get the full extent of a lesion.** The ALBUS object reaches up and down about 2 slices and still
   misses chunks of the lesion the reader sees.
   - `scripts/detect_css.py`: the ridge is a 2-D Sato filter per axial slice (sigmas 0.6/1.2/1.8 mm). Seeds and hysteresis need
     z < -2.0 AND ridge response > 80th percentile of the shell **on each slice**. Where the dark band turns in-plane or runs
     obliquely, its per-slice ridge response falls and the object stops there, although the band is still dark (z < -1.5).
   - `GROW_Z = -1.5` and `DARKG = zone & (z < GROW_Z)` exist (line ~703) but are used only for measurements
     (`css_shape.struct_measures`), never to extend the object.
   - So the outline that NOX measures and that the reader sees is a partial lesion. The measurements describe part of it.
2. **LUMOS may not see in 3-D or learn from the MRI.** True, by construction:
   - `uengine/imaging/patches.py`: the surface patch is 24 x 12 x 8 mm (u along, v across, n along the pial normal). The "native
     2.5D stack" is the centre slice **+-2 slices**, 32 x 32 mm, no through-plane interpolation. A long cSS (often 20-60 mm,
     several gyri) is cut to a 24 mm window or 5 slices.
   - `cnn.patch_maps` (swi2/3) collapses n into a minIP + mean. `lumos_depth.depth_maps` (depth1) keeps n but collapses v (the
     across-direction) into a min / mean over a 3 mm band. Both feed **2-D** convolutions (numpy CNN). No model ever sees a
     3-D volume.
   - The object footprint is blanked, so LUMOS does not know which part of the patch is the candidate or how far it reaches.
   - Channels `phase` and `flair` exist in the patch schema (`INTENSITY = ("swi", "phase", "flair")`) but no LUMOS input reads them.
   - It learns from about 191 cSS lesions in 46 patients (134 candidates with a patch). That is small for any image model, so the
     design has to be data-efficient.

**Goal of this job:** (A) measure and fix the extent problem without touching the detector; (B) build and test a real 3-D LUMOS
("LUMOS-3D") that sees the whole lesion along the cortex, knows what it is looking at, uses every channel that exists, and is
judged on whether it adds to NOX. Evaluation only: no model is registered, promoted, or switched on in the app.

---------------------------------------------------------------------------------------------------------------------------------

## 1. Rules (hard; from `HANDOVER.md`)

- Read `HANDOVER.md` and `CLAUDE.md` (package root) first. Their rules win over this document.
- **Branch:** create `claude/lumos-fix` from `origin/claude/percival-final` at commit `48f0707` (or the latest commit there when you
  start - write the base commit into the progress file). Push only to `claude/lumos-fix`. Never merge anything. No force-push, no
  reset / clean / rebase. Explicit `git add <file>`, never `git add -A` / `git add .`.
- Never commit `.claude/`, `docs/handover_claude/`, `docs/engineering/PHASE1_TRANSFER_ENGINE_PLAN.md`,
  `docs/engineering/PHASE3A_GROUND_TRUTH_PLAN.md`.
- **Do not edit** `scripts/detect_css.py` (pinned sha256), `scripts/surface_aligned_patch.py` (pinned),
  `uengine/percival/cnn.py`, `uengine/percival/lumos_depth.py`, `uengine/percival/meta.py`, `app/css_app.py`, or anything Claude Mac is
  changing. Put your work in NEW files:
  `unified_engine/uengine/percival/lumos3d/` (package), `reference_audit/tools/lumos3d_*.py`, `tests/test_lumos3d_*.py`,
  `docs/training/LUMOS3D_*.md`, `audit/lumos3d_results/`. If one small hook in an existing file is unavoidable, do not make it:
  write the exact proposed diff into the report instead.
- **Isolated tests only** (`tests/_isolation.py` first in every test file). Never kill or touch ports 8765-8773, 8800, 8830, 8831.
- **No real-data training that produces a model the app can use.** Allowed: patient-grouped cross-validation on CLONES of the
  development exams for evaluation, as Claude Mac did for L1 / L6. Nothing registered, nothing written into the live project, LUMOS
  stays off in the app.
- **No manufactured labels.** Labels come only from the reader's calls and the reader's free-read marks. Synthetic lesions are
  allowed ONLY in phantom tests of the code, never as training or evaluation labels. Augmentations that keep the label as the reader
  gave it (rotation, flip, intensity, thick-slice simulation) are allowed.
- **Lockbox:** the 120 sealed patients are never read, cloned, or listed. Use the app's lockbox guard / audit list to exclude them.
  The fresh / test cohort is not used either.
- **Privacy:** study codes only (Study-NNN). Never MRN, names, accession numbers, dates of birth, or user paths in commits, logs,
  results, or pictures. Check every result file with a grep before committing (as Claude Mac does: `grep -c "Users\|MRN"`).
- Clone work folder outside the project; delete MRI-derived files after each exam / pass; keep only numbers and study codes.
- One heavy job at a time on this Mac, counting Claude Mac's jobs (section below). Do not run the test suite while any clone pass runs.

### Machine, data and sharing it with Claude Mac (UPDATED: Hydrogen runs on the owner's Mac)
You run on the SAME Mac as Claude Mac (Apple M3, 36 GB RAM, FreeSurfer 8.2, conda env `css`). Claude Mac's FINAL JOB is running there
now (M pass on clones in `~/PERCIVAL_FINAL/`, then the D pass, then tests and the build). Two agents on one laptop must not get in each
other's way. In past runs, two heavy jobs at once froze this Mac (about 90 GB swap). So:

1. **Own git worktree.** Never switch branches or edit files in `~/percival_code_only` or `~/Projects/cSS-p22b` (Claude Mac's), and
   never in the live project. Make your own: `git worktree add ~/Projects/cSS-lumos-fix claude/lumos-fix` (from any existing clone of the
   repository; fetch `origin claude/lumos-fix` first) and work only there.
2. **Own clone folder:** `~/PERCIVAL_LUMOS/` (outside every project). Never write into `~/PERCIVAL_FINAL/` or `~/Percival_project`.
3. **Data source:** the live project `~/Percival_project` is READ-ONLY for you. Fingerprint what you read at start and end (file list +
   sha256 of the review / label tables you use) and prove it did not change. Copy the development exams you need into
   `~/PERCIVAL_LUMOS/` (APFS clone `cp -c` where possible), work only on the copies, delete MRI-derived copies after each pass. The
   lockbox (120 sealed patients) and the fresh / test cohort are never copied or read: use the app's lockbox guard / audit list. Claude
   Mac's tool `reference_audit/tools/final_l.py` already gathers the development candidates on clones: reuse its gather step.
4. **Do not compete for the CPU.** Before every heavy step (cloning, patch / ribbon building, training, a clone pass, the test suite)
   check whether Claude Mac is running one: look at `docs/training/FINAL_JOB_PROGRESS.md` on `origin/claude/percival-final` and at the
   processes (`pgrep -fl "final_m.py|final_l.py|detect_css|recon-all|mri_synthseg|run_tests"`). Read only; never stop, kill or renice
   Claude Mac's processes or any app / reviewer process.
   - While Claude Mac runs a clone pass: do only light work (reading code, writing code, phantom unit tests of your own new files that
     take seconds, the A1 measurement script on small batches), under `nice -n 15` with at most 2 threads
     (`OMP_NUM_THREADS=2 MKL_NUM_THREADS=2 VECLIB_MAXIMUM_THREADS=2`, torch `set_num_threads(2)`).
   - Heavy steps (training, full clone passes): when Claude Mac is not running a heavy job, still `nice -n 10`, at most 6 threads, and
     check free memory first (`vm_stat` / `memory_pressure`): do not start if free + inactive memory is under 8 GB; stop your own job
     cleanly (checkpoint) if memory pressure turns critical.
   - Never two heavy jobs of your own at once. No FreeSurfer runs at all.
   - If Claude Mac's job is still busy late in the night, finish all code + phantoms first, then run the real-data parts in the gaps;
     what does not fit, leave as one command (`reference_audit/tools/lumos3d_run_all.py`) and say so in the report.
5. Never touch ports 8765-8773, 8800, 8830, 8831 or the running app.

Python: work in a SEPARATE research conda env (e.g. `lumos3d`), never install into `css`. PyTorch is allowed there; on this Mac the
`mps` device (Apple GPU) may be used for training if it works for 3-D convs, else CPU. Record versions and device. The app's numpy CNN
stays as it is. If LUMOS-3D wins, the report must say what it would cost to bring it into the app (torch dependency, ONNX export, or a
numpy port) - do not do that port tonight.

---------------------------------------------------------------------------------------------------------------------------------

## 2. Part A - Full lesion extent ("LUMOS-trace"), detector untouched

### A1. Measure the extent gap (first, before building anything)
For every free-read mark (and every reader-drawn outline) that matches a SHOWN ALBUS object (use MATCH_RULE from
`clone_reconcile.py`; reuse `p1_free_read_analysis.py` / `p21_verify.py` / `label_missed.py` helpers, do not rewrite them):
- reader voxels inside the object / outside it; Dice; volume ratio object / reader;
- slices covered by the reader mark vs by the object; slices missed above and below; in-plane length missed (mm);
- for the voxels the reader has and ALBUS does not: share with z < -1.5, z < -2.0; share inside the zone; share on cortex / CSF / WM
  labels; median per-slice ridge percentile; share that is connected to the object through dark (z < -1.5) zone voxels;
- by slice thickness (<= 1.5, <= 2.5, <= 3.0, > 3.0 mm) and by orientation of the lesion to the axial plane (the detector's
  `sheet_angle_deg` / long-axis angle).
Output `audit/lumos3d_results/a1_extent_gap.json` and a table in the report. This is the evidence for the owner's observation:
confirm it or show it is wrong, with numbers.

### A2. LUMOS-trace: complete the outline in 3-D
New module `lumos3d/trace.py`. Start from the ALBUS object (never from the reader mark). Grow in 3-D, without the per-slice ridge
requirement:
- allowed voxels: inside the detector's zone (or the pial band -1..+4 mm if the zone excludes it - try both, report both), dark
  (z < GROW_Z = -1.5; also try -1.0 and -2.0), connected to the object with 26-connectivity;
- the growth follows the cortical surface: a step is allowed only if the voxel's signed pial distance stays in the band (from the
  labels / `pial_sd`), so growth cannot cross into a deep vein in the white matter or jump a sulcus through CSF only;
- geodesic limit along the surface (try 10, 20, 40 mm) and a stop rule for tubes: if the grown part becomes a tube (one dominant
  axis, small cross-section, crossing the sulcus instead of lining it - reuse `css_shape.struct_measures` and `cont_feats` ideas), stop
  and record "vein-like continuation";
- thick slices: allow growth to the next slice only through overlap of the in-plane footprints (no interpolation invented).
Output per object: the grown mask, the added volume, added slices, and a flag for each stop reason.

Metrics vs the reader (A1 set): Dice before / after, reader voxels recovered, voxels added that the reader did NOT mark (leak), per
setting. Pick the setting on half the patients (patient-grouped split, fixed seed) and report it on the other half. Also run it on
reader-called NOT-cSS candidates: how much do veins / artifacts grow? (They should grow more, and in tube shape - that itself is
signal.)

### A3. Does the full extent help NOX?
Recompute the extent-dependent NOX measurements (length, volume, number of gyri / slices, continuity, shape) on the A2 masks.
Paired comparison, same design as Claude Mac's L6 (`reference_audit/tools/final_l.py`; reuse it): NOX vs NOX-with-trace-features,
5 patient folds x 5 seeds, all exams and without Study-027. Report AUC difference with 95 % CI, lesion-level top-30 (patient-level
top-30 is saturated at 45/46 and cannot show a gain), and calibration.

### A4. Owner-visible pictures
For 20 lesions (10 with the largest recovered extent, 10 with the largest leak), write a 3-plane picture: reader mark, ALBUS object,
LUMOS-trace mask, z < -1.5 map. Same format and folder rules as Claude Mac's gallery (`reference_audit/tools/final_gallery.py`;
local folder outside the project, study codes only, not committed).

---------------------------------------------------------------------------------------------------------------------------------

## 3. Part B - LUMOS-3D: an image model that really sees the lesion

### How LUMOS should work (design intent)
NOX measures the outline ALBUS gives it. LUMOS must answer what NOX cannot: **looking at the image itself in 3-D, along the cortex,
is this a dark band lining the cortical surface (cSS), or a vein, a sulcal flow void, a calcification, an artifact, or normal
cortex?** It must see the whole lesion, know where the candidate is, see the anatomy around it, and be built to learn from few
lesions. Each idea below is an arm; build them in this order and stop adding arms when time runs short.

### B1. Inputs (new, in `lumos3d/inputs.py`; existing patches untouched)
1. **Cortical ribbon volume (main input).** Unfold the cortex around the candidate: a sheet 48 x 48 mm along the surface (u, v),
   sampled along the pial normal from -4 mm (into the cortex / WM) to +4 mm (into CSF), 0.75 mm steps -> about 64 x 64 x 11.
   Build the normal field from `pial_sd` / the labels, smooth it, and step along the surface so the sheet follows the gyrus
   (reuse `scripts/surface_aligned_patch.py` by calling it, not editing it, where it fits; extend the size by calling it on a grid
   of centres if needed). This is a real 3-D tensor: the network can follow the band across gyri and see depth.
2. **Native 3-D cube.** 40 mm cube in scanner space centred on the candidate, resampled to 1.0 mm isotropic (trilinear for the
   image, nearest for labels), PLUS a channel giving the true slice thickness and a mask of real (acquired) vs interpolated planes,
   so the network knows where it is guessing. Covers +-20 mm, not +-2 slices.
3. **Channels in each:** z (the detector's darkness scale, scan cortical MAD as in `lumos_depth.scan_scale`), phase and FLAIR when
   present (with a present / absent flag; never drop an exam because a channel is missing), cortex / CSF / WM shares or one-hot
   labels, signed pial distance, and the **candidate mask** (ALBUS object) and the **LUMOS-trace mask** from A2 as separate
   channels. Ablation required: with and without the mask channels (the mask tells the model what is being asked; check it does
   not just learn ALBUS's shape - see B5).
4. **Context (small vectors, not images):** the mirror location in the other hemisphere (same ribbon input, flipped; veins are
   often symmetric, cSS usually not), the number and spread of other dark candidates in the same patient, the lobe. Patient-level
   context must use only that patient's own image, never other patients' labels.

### B2. Models (CPU-sized; `lumos3d/models.py`)
- **3-D CNN, two heads:** (1) cSS vs not; (2) a segmentation head that predicts the lesion's full 3-D extent in the ribbon, trained
  where a reader mark or reader outline exists (real reader voxels only). The segmentation task forces the model to look at the
  lesion's shape and gives many more training signals per lesion than one label. Anisotropic kernels (3x3x1 then 1x1x3) so thick
  slices are not blurred. Small: 50-200 k parameters, group norm, dropout, weight decay.
- **Ribbon-only 2.5-D variant:** the ribbon volume with depth as channels (cheap baseline; shows whether the 3-D convs matter).
- **Self-supervised pretraining (inside each fold, training patients only):** masked-patch reconstruction of ribbon volumes from
  ALL candidates and random cortex locations of the training patients (no labels used), then fine-tune. This uses thousands of
  cortex patches the reader never had to label. Never pretrain on the test fold's patients.
- **Hard negatives:** reader-called veins / not-cSS candidates; weight them as the reader called them (no invented labels).
- **Augmentation:** rotation about the normal, flip along u, intensity / contrast jitter, noise, and **thick-slice simulation**
  (resample a thin-slice exam to 2.5-3 mm and back) so the model learns to work on the thick-slice exams where the detector loses
  most. Labels never change.
- **Ensemble:** 5 seeds averaged.

### B3. Selection rule (fix the bug that made LUMOS 0.50)
Inside nested CV, choose among LUMOS-3D variants by held-out AUC AND require the chosen variant to beat a floor (AUC lower bound >
0.60 on the inner folds); if none passes, LUMOS outputs "no signal" and the combiner gets nothing from it - never fall back to a
model that learns nothing (`meta.py` falls back to `image_kinds[-1]`; describe the fix as a proposed diff, do not edit `meta.py`).

### B4. Evaluation (same design as `final_l.py`, reuse it)
- Patient-grouped 5-fold x 5 seeds; all exams and without Study-027; lockbox excluded.
- LUMOS-3D alone AUC (with CI), by slice thickness, by lobe, and on thin vs thick.
- Paired NOX vs NOX + LUMOS-3D (the L6 rule is unchanged: re-admit only if the mean lower 95 % bound of the AUC difference > 0
  AND top-30 cSS patients not fewer). Also report lesion-level top-30 and the error-overlap check: on NOX's top-ranked false
  positives and lowest-ranked true cSS, how many does NOX + LUMOS-3D fix and how many does it break.
- Also NOX(with A2 trace features) + LUMOS-3D: the best combined arm.
- Compare against depth1 (0.79) and swi2 (0.72) on the same folds.

### B5. Is it really learning from the MRI? (controls, required)
- **Shuffled-image control:** permute images across candidates (labels fixed) -> AUC must fall to about 0.5.
- **Image-only vs labels/mask-only ablations:** z / phase / FLAIR channels only; anatomy + mask channels only. If anatomy / mask
  alone does as well as the full model, it is not reading the image.
- **Acquisition shortcut:** AUC of predicting cSS from LUMOS-3D's score within one scanner / protocol group vs across groups; slice
  thickness alone as a predictor.
- **Occlusion maps** for 20 lesions: which depth and which part of the sheet drives the score (should be the dark band on the
  surface, not the patch edge or the WM). Save as pictures in the local gallery folder (not committed).
- **Segmentation head quality:** Dice of predicted extent vs reader marks on held-out patients, compared with ALBUS and LUMOS-trace.

### B6. If there is time: creative arms (each must report alone + paired result)
- Two-scale input: ribbon at 0.75 mm (fine) + 1.5 mm over 96 mm (gyral context).
- Graph / set model over all of a patient's candidates (attention across candidates of ONE patient: cSS is often multifocal and
  in neighbouring sulci).
- Phase-informed channel: local phase sign / filtered phase where phase exists (report n exams with phase; skip if too few).
- Uncertainty: ensemble variance as a "LUMOS not sure" flag; check that high-uncertainty candidates are where NOX also errs.

---------------------------------------------------------------------------------------------------------------------------------

## 4. Order and time

1. Rules, branch, progress file `docs/training/LUMOS3D_PROGRESS.md` (update after EVERY item, push).
2. Phantoms + unit tests for trace, ribbon unfolding (a synthetic curved cortex with a known dark band: the unfolded sheet must
   show it straight), 3-D cube, model forward / backward, selection floor, shuffled control.
3. Data check (section 1). If data: A1 -> A2 -> A3 -> B1 caches -> B2/B4 main arm (3-D CNN two heads, with pretraining) -> B5
   controls -> other B arms -> A4 / B5 pictures -> B6.
   If no data: all code + phantoms + `lumos3d_run_all.py` + dry-run on phantoms end to end.
4. Measure time per exam / per fold on the first exams and write the estimate into the progress file; drop B6 and lower seeds
   to 3 if the full plan does not fit, and say so.
5. Isolated test suite at the end (not during clone passes): the whole suite, report every failure, change no existing test.

---------------------------------------------------------------------------------------------------------------------------------

## 5. End of job: `docs/training/LUMOS3D_REPORT.md`

Sections:
1. What was run, on which data (n exams / patients / candidates / cSS, lockbox excluded, fingerprints unchanged), base commit.
2. A1 extent gap: the owner's observation confirmed or not, with the table.
3. A2 LUMOS-trace: chosen setting, Dice before / after, recovered vs leaked voxels, veins vs cSS growth.
4. A3 NOX with full extent: paired result.
5. B LUMOS-3D: every arm alone, paired with NOX, error-overlap, by slice thickness; vs depth1 / swi2.
6. B5 controls: shuffled, ablations, shortcut, occlusion summary, segmentation Dice. Plain verdict: does it learn from the MRI?
7. Verdict per item: **adopt / promising, needs more data / does not help**, using the re-admit rule. No softening.
8. What it would take to ship (app hook diffs as text, dependency cost, run time per exam on this CPU), and the proposed
   `meta.py` selection-floor diff.
9. Owner questions (with the safe option you took).
10. Every file added, every commit, test suite result.

Then a 10-line plain-language summary at the top of the report for the owner: what LUMOS-3D is, whether it helps, whether the full
extent helps, what to do next.

Nothing is merged, nothing is switched on, no model is registered. The owner decides.
