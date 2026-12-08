# Percival - free-read follow-up (2026-12-07)

**Development data, not a validation result.** Reference standard: **single reader (R2)**, R2's Phase A free reads. There was no joint consensus session (owner decision).
**Study-020 is left out of every figure** (owner decision, 2026-12-07: **processing problem**). Its Phase A record is unchanged. What failed: its SWI series is 1072 × 1272 × 120 voxels at 0.17 mm in-plane, about 164 million voxels (about 48 times a typical exam), and is most likely an interpolated reconstruction. Nothing crashes, but every detector run takes about 25 min and 7 GB of memory, so it cannot be processed like the other exams. Fix later: resample the SWI to about 0.5 mm in-plane before detection, or choose another SWI series for this exam. In the first analysis it held 2 of the 141 lesions (1 shown). Every count below is therefore out of **54 exams and 139 lesions**. "Without Study-027" means without both Study-020 and Study-027: 53 exams and 96 lesions.

The detector in the repository and in production was **not changed**. The live project was read-only, apart from step 5, and the fingerprint of review/ and work/ was checked around every run. The experiment settings ran on fresh clones only, with a patched **copy** of the detector inside the clone work folder (details at the end).

## In plain words

1. **Sensitivity is a little steadier without Study-027.** Under the new defaults, lesion sensitivity is 0.47 with all exams and **0.61** without Study-027. That exam holds 43 of the 139 lesions, and only 2 of them are shown. Hemisphere (0.84) and patient (0.87) sensitivity barely change.
2. **Softening only G1 (volume) is a poor trade.** 11 of the 13 lesions come back, but they sit at ranks 33-119: none is in the top 30, and 3 are in the top 50 (1 without Study-027). The cost is about 49 extra objects per exam, 2.1 of them inside the top 50.
3. **The best lever is the search zone at +4 mm.** Letting white-matter / deep-nucleus voxels within 4 mm of the current zone count as zone:
   - newly shows **15 lesions** (10 without Study-027), 13 of them inside the top 50 (11 inside the top 30);
   - costs about **3 extra objects per exam** (1.6 inside the top 50);
   - loses no lesion that the new defaults show.
   +2 mm does little: 4 lesions, about 1 extra object per exam. The darkness change on its own (-2.25) does almost nothing: 1 lesion, at rank 55. Combined with +4 mm it adds 4 more lesions (19 in total; 11 without Study-027) for about 3.4 extra objects per exam.
   Of the 29 "outside the zone" lesions, +4 mm generates 7 and shows 3. On the review sheet, +4 mm shows **#6 and #10**, and +4 mm with -2.25 also shows **#3**. #5 is generated but not shown. +2 mm and the darkness change alone recover none of the 29. Most of the other lesions +4 mm gains had been removed by a generation gate: the wider zone lets their component grow (for example above the 25 mm3 volume gate).
4. **Soft E1 with a hard core is prepared, not applied.** It recovers **3 lesions**, at ranks 3, 34 and 55, all shown flagged. It costs about **7.6 extra objects per exam** (4.2 inside the top 50). Only 149 of the 561 E1 objects keep the hard core (>= 50 % of voxels on cerebellum / brainstem labels): most E1 objects lie in CSF beside the tentorium. **This waits for your decision.**
5. **Pensieve return:** see section 5.
6. **The app icon does not run ~/percival_code_only.** It runs a copy, made inside the project folder, of the code bundled in the app, and that bundle is commit **6605a2f**: before the P1 merge, the same code as the rollback point 0722a2c. The merged code (d631e66) is therefore not what you get when you double-click the icon.

## 1. Sensitivity, all exams vs without Study-027

Weighted by tier (A1 = 1, A3-pos = 2.5, A3-neg = 3.1; weights unchanged when exams are left out). The 95 % CI is a study-clustered bootstrap (2000 resamples). "Unweighted" means a plain proportion. Positive hemispheres / patients are those R2 graded >= 1 with at least one mark.

**All exams (54; Study-020 left out)**

| Level | Arm | n | detected | weighted [95 % CI] | unweighted [95 % CI] | top 30 (w) | top 50 (w) |
|---|---|---|---|---|---|---|---|
| Lesion | production | 139 | 35 | 0.35 [0.21, 0.53] | 0.25 [0.15, 0.43] | 0.32 | 0.35 |
| Lesion | new defaults | 139 | 52 | 0.47 [0.30, 0.68] | 0.37 [0.23, 0.59] | 0.36 | 0.43 |
| Hemisphere | production | 45 | 26 | 0.67 [0.55, 0.78] | 0.58 [0.46, 0.70] | 0.67 | 0.67 |
| Hemisphere | new defaults | 45 | 35 | 0.84 [0.76, 0.92] | 0.78 [0.67, 0.88] | 0.74 | 0.77 |
| Patient | production | 33 | 22 | 0.73 [0.58, 0.87] | 0.67 [0.52, 0.82] | 0.73 | 0.73 |
| Patient | new defaults | 33 | 27 | 0.87 [0.78, 0.96] | 0.82 [0.70, 0.94] | 0.80 | 0.80 |

**Without Study-027 (53; Study-020 and Study-027 left out)**

| Level | Arm | n | detected | weighted [95 % CI] | unweighted [95 % CI] | top 30 (w) | top 50 (w) |
|---|---|---|---|---|---|---|---|
| Lesion | production | 96 | 33 | 0.45 [0.33, 0.57] | 0.34 [0.25, 0.46] | 0.41 | 0.45 |
| Lesion | new defaults | 96 | 50 | 0.61 [0.51, 0.71] | 0.52 [0.42, 0.63] | 0.47 | 0.56 |
| Hemisphere | production | 44 | 25 | 0.67 [0.53, 0.77] | 0.57 [0.45, 0.68] | 0.67 | 0.67 |
| Hemisphere | new defaults | 44 | 34 | 0.84 [0.76, 0.91] | 0.77 [0.66, 0.88] | 0.73 | 0.77 |
| Patient | production | 32 | 21 | 0.73 [0.57, 0.86] | 0.66 [0.50, 0.81] | 0.73 | 0.73 |
| Patient | new defaults | 32 | 26 | 0.87 [0.76, 0.96] | 0.81 [0.66, 0.94] | 0.79 | 0.79 |

The new-defaults rerun reproduces the committed result (ebe1c1e): 52 of 139 lesions shown, which is the earlier 53 of 141 minus Study-020's one.

## 2. Soft G1 (volume gate only) + new defaults

These are the 13 lesions arm B recovers through the G1 gate (10 exams, 3 of them lesions in Study-027). With G1 soft and G2 / G3 hard:

| | all exams | without Study-027 |
|---|---|---|
| shown | 11 of 13 | 8 of 10 |
| ranks | 33, 34, 35, 61, 62, 65, 77, 78, 81, 84, 119 | 35, 62, 65, 77, 78, 81, 84, 119 |
| within top 30 | 0 | 0 |
| within top 50 | 3 | 1 |
| shown unflagged / flagged by a soft rule | 5 / 6 (E4 5, E18 1, E27 1) | 5 / 3 |
| extra objects per exam, all (mean / median / max) | 49.3 / 32.5 / 232 | 49.5 / 32 / 232 |
| extra objects per exam within the top 30 | 0.09 | 0.02 |
| extra objects per exam within the top 50 (mean / median / max) | **2.1** / 0 / 24 | 1.7 / 0 / 17 |

The 2 lesions not shown: one is still removed by a generation gate, and one is still only partly outlined. Soft objects go to the end of the list, so they only reach the top 50 in exams with short lists.

## 3. Zone and darkness settings (on top of the new defaults)

"Newly" means compared with the new defaults. Generated = no longer "never generated". Extra objects = shown objects that share no voxel with any shown object of the new defaults. **No setting lost a lesion that the new defaults show.**

| Setting | newly generated | newly shown | ranks of newly shown | within top 30 | within top 50 | extra objects / exam (mean, max) | within top 50 / exam |
|---|---|---|---|---|---|---|---|
| zone +2 mm | 3 | 4 | 1, 5, 5, 54 | 3 | 3 | 1.17, 6 | 0.83 |
| zone +4 mm | 14 | **15** | 1-6 (11), 34, 38, 53, 72 | 11 | 13 | 2.98, 12 | 1.61 |
| darkness -2.25 | 1 | 1 | 55 | 0 | 0 | 0.37, 8 | 0.31 |
| +2 mm and -2.25 | 5 | 7 | 1, 5, 5, 7, 7, 20, 55 | 6 | 6 | 1.57, 15 | 1.15 |
| +4 mm and -2.25 | 15 | **19** | 1-13 (13), 38, 41, 41, 54, 63, 71 | 13 | 16 | 3.37, 20 | 1.93 |

**Without Study-027**

| Setting | newly generated | newly shown | ranks | within top 30 | within top 50 | extra objects / exam (mean, max) | within top 50 / exam |
|---|---|---|---|---|---|---|---|
| zone +2 mm | 2 | 3 | 5, 5, 54 | 2 | 2 | 1.08, 6 | 0.74 |
| zone +4 mm | 7 | 10 | 2-6 (7), 38, 53, 72 | 7 | 8 | 2.83, 12 | 1.43 |
| darkness -2.25 | 0 | 1 | 55 | 0 | 0 | 0.23, 4 | 0.17 |
| +2 mm and -2.25 | 2 | 4 | 5, 5, 20, 55 | 3 | 3 | 1.32, 6 | 0.89 |
| +4 mm and -2.25 | 7 | 11 | 2-6 (7), 38, 54, 63, 71 | 7 | 8 | 3.06, 12 | 1.58 |

Shown objects per exam (mean): 63.4 with the new defaults, 65.0 with +4 mm, 65.3 with +4 mm and -2.25. Repeated low ranks (1-6) mean several of R2's lesions in one exam are covered by the same large object.

Where the 15 newly shown lesions under +4 mm come from (their class under the new defaults): never generated 7, removed by a generation gate 6, outline incomplete 2. By stage, the 14 newly generated were: zone 7, darkness 4, ridge 2, seed 1.

**The 29 outside-the-zone lesions**

| Setting | generated | shown | shown within top 50 | review-sheet numbers generated | review-sheet numbers shown |
|---|---|---|---|---|---|
| zone +2 mm | 0 | 0 | 0 | - | - |
| zone +4 mm | 7 | 3 | 2 | 3, 5, 6, 10 | 6, 10 |
| darkness -2.25 | 0 | 0 | 0 | - | - |
| +2 mm and -2.25 | 0 | 0 | 0 | - | - |
| +4 mm and -2.25 | 7 | 4 | 3 | 3, 5, 6, 10 | 3, 6, 10 |

All 10 sheet lesions were matched. The sheet's distances are from the lesion centre, so #10 (16.8 mm) can still be reached by a 4 mm tolerance at its edge.

## 4. Soft E1 with a hard core - PREPARED, NOT APPLIED

Rule as prepared: an object E1 would exclude stays hard-excluded when >= 50 % of its voxels carry an infratentorial label (cerebellar cortex / WM, brainstem, 4th ventricle). Otherwise E1 becomes soft: the object is shown, demoted and flagged. E16 and the gates are unchanged.

| | all exams | without Study-027 |
|---|---|---|
| lesions recovered (removed by rule E1 under the new defaults -> shown) | 3 (ranks 3, 34, 55; all flagged) | 3 |
| within top 30 / top 50 | 1 / 2 | 1 / 2 |
| extra objects per exam (mean / median / max) | 7.6 / 8 / 14 | 7.7 / 8 / 14 |
| extra objects per exam within the top 50 | 4.2 | 4.2 |
| E1 objects: stay hard / become soft | 149 / 412 (of 561) | - |

**Awaiting your decision.** E1 is in the hard set by your earlier decision. The prepared code exists only as an experiment patch (see the end), not in the detector.

## 5. Pensieve return of Study-112, 117, 121 and 123

**Done on 2026-12-07** (the drive was connected again). The move used the app's own `pensieve_move.move`: a journaled copy, and the SHA-256 of every file compared before any Mac copy was deleted. Then `pensieve_move.check` read every file back from the drive.

| Exam | Files | Freed on the Mac | Check |
|---|---|---|---|
| Study-112 | 39 | 66 MB | 39 identical |
| Study-117 | 17 | 31 MB | 17 identical |
| Study-121 | 32 | 61 MB | 32 identical |
| Study-123 | 32 | 58 MB | 32 identical |

No file was kept back. Each exam's marker reads "in_pensieve". The review files (calls, scores, final records) stay on the Mac as usual. (Earlier, at the time of the follow-up commit, this step was blocked because the drive had disconnected.)

## 6. Which code does the app icon run? (read-only)

- `/Applications/Percival Dev.app/Contents/MacOS/Percival Dev` is a bash launcher. On every start it:
  - copies `Resources/pipeline/scripts/*` into `~/Percival_project/scripts/` when the BUILD stamps differ;
  - rsyncs `Resources/app/` into `~/Percival_project/app/` (always);
  - then starts `python ~/Percival_project/app/css_app.py --port 8830` (launcher lines 90 and 97).
- It never reads `~/percival_code_only`.
- `Resources/pipeline/scripts/BUILD` = `6605a2f63fa182af438a1c30218ae9ac208cd2dc 2026-12-02 claude/phase0-safety`. The project's `scripts/BUILD` is the same.
- File by file, all 268 code files of the bundle (scripts, app, unified_engine) are byte-identical to git commit **6605a2f**. Against d631e66 (deployed, merged P1), 11 differ, including detect_css.py, review_web.py, css_app.py and percival_gui.py.
- The project's css_app.py and detect_css.py have the same SHA-1 as the bundle's.
- 6605a2f is the parent of the rollback point 0722a2c, which changes nothing under scripts/ or app/.
- **So the icon runs pre-P1 code.** To run the merged code from the icon, the app would have to be rebuilt from d631e66 (tools/build_percival_dev_app.sh). Not done; you asked for no rebuild.

## How it was done

- **Clones:** a fresh APFS clone per exam (clone_reconcile.clone_inputs) for all 54 exams. 9 arms each: new defaults, arm B (for the lesion grouping), soft G1, +2 mm, +4 mm, -2.25, +2 mm and -2.25, +4 mm and -2.25, soft E1 with a hard core. Matching: P0 MATCH_RULE (footprint as stored, one 6-connected dilation, overlap >= 1 voxel or centroid <= 5 mm). Lesions: p1_analysis.group_lesions on arm-B objects, as in ebe1c1e.
- **Experiment copy of the detector** (`reference_audit/tools/p1_free_read_followup.py`, PATCHES). It is applied to a copy of scripts/ inside the clone work folder; each setting has its own environment variable and is off by default:
  - `CSS_EXP_ZONE_WM_MM` = WM / deep-nucleus voxels within X mm of the production zone, outside the skull-strip rim, join the zone. Ridge percentiles still come from the unchanged pial band.
  - `CSS_EXP_SOFT_G1_ONLY` = with CSS_SOFT_GATES, G2 and G3 stay hard.
  - `CSS_EXP_E1_CORE` = the hard core above.
  - The darkness change uses the detector's own z_thr argument (no patch).
  - **Parity:** the copy with no experiment variable reproduced the new-defaults lists byte for byte (Study-003).
- **The analysis tool** p1_free_read_analysis.py gained `--exclude` (used for Study-020 and Study-027). Nothing else in it changed.
- **Files:** audit/free_read_results/followup_{sensitivity, soft_g1, zone_darkness, soft_e1_core}.json (counts and study codes only). The per-lesion detail and the review sheet stay on the Mac.
- **Cleanup:** the MRI-derived clone caches were deleted after the commit.
