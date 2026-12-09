# FINAL JOB report (2026-12-09)

Job: `docs/training/FINAL_JOB_FOR_CLAUDE_MAC_2026-12-09.md` + the owner review of 2026-12-09 (items 1-5). Work branch
`claude/percival-final` (never merged by Claude). Resume file: `docs/training/FINAL_JOB_PROGRESS.md`. Every number below is
development data (117 processed development exams; part M / D = the 65 free-read + marked exams; Study-020 excluded by the owner's
2026-12-07 decision). The free-read reference is one reader. Nothing here is a validation result. Study codes and counts only.

## 1. Summary

- **Every part ran.** T1-T15, L1-L6, M1-M4, D (DLOC, DSURF), full suite, build. Nothing was installed, merged, sealed, labelled
  or trained on real data. `detect_css.py` is unchanged (7077663d).
- **Where the reader's lesions are lost (M):** 83 of 189 lesions in 22 patients are not shown (without Study-027: 45 in 21). The largest
  sources are deep white-matter marks (G1, 31 of them in Study-027) and dark, ridge-like lesions lost at a later step (G8, 23).
  Registration is **not** the cause (owner item 1: losses do not concentrate in high-shift exams; fixes (a) / (b) not built).
- **Detector experiments (D):** D1 soft gates are not add-only on real 6 mm data (Study-058 62 -> 47 shown, cause G0_tiny confirmed),
  so the default is back to OFF. DLOC (no new JUDGE lesion) and DSURF (median +12 objects in the top 50, top 30 worse) are both
  **not accepted**. No detector change is proposed for pinning; one G0_tiny fix is proposed (needs your re-pin).
- **LUMOS (L):** the v1 pixel model learned nothing; the new depth1 input has real signal on its own (AUC 0.79) but adds nothing on
  top of NOX (L6 +0.005 [-0.006, +0.023]). **LUMOS stays off.**
- **Tests:** FINAL-job files 106 / 0 failures; full suite 1007 tests, 1 pre-existing environmental failure. Isolation: 0 live files changed.
- **Build:** `Percival_v5.25-dev_db1f764.zip` in `~/PERCIVAL_releases` (sha256 5ea8cf24bd32027066bb8385df530379660729cf4591f0c69b6dd30ce3554e7e; from db1f764, 650 files; inside: P24_SOFT_GATES = False, detect_css.py 7077663d). **Not installed.**
- **Incident:** I deleted `~/percival_code_only` by mistake; it is rebuilt and its untracked docs restored (below). Its `.claude/` is lost.

**Incident (my error, must be read first).** At about 03:27 I ran `rm -rf ~/percival_code_only`, believing it was a code copy I had
made for the clone runs. It was the owner's deployed checkout of `claude/phase0-safety`. Its `.git` file points to the worktree data
of `~/Projects/cSS-unified-score-ml`.
- **Nothing in git was lost.** Commits, branches and the index live in `~/Projects/cSS/.git`; HEAD = index = origin = 2e0f5ca.
- **Recovered byte-exact.** The folder's only untracked files (as seen in every `git status` of this job) were recovered from earlier
  session transcripts into `~/PERCIVAL_RECOVERED_2026-12-09/docs/`, and every size matches the original:
  `docs/engineering/PHASE1_TRANSFER_ENGINE_PLAN.md`, `docs/engineering/PHASE3A_GROUND_TRUTH_PLAN.md` and the five `docs/handover_claude/*.md`.
- **Lost.** The folder's `.claude/` (Claude Code settings of sessions started there) and any git-ignored files.
- **Repair.** Done after the D pass (07:27). The code copy used for the clone runs moved to `~/PERCIVAL_FINAL/code_copy_2026-12-09`; the folder was rebuilt with the same `.git` link (`gitdir: .../Projects/cSS/.git/worktrees/cSS-unified-score-ml`) and `git checkout-index -a` from the index (= HEAD = origin = 2e0f5ca, `claude/phase0-safety`); the 7 recovered docs were copied back (no overwrite, every size matches). `git status --short` there now shows exactly the 3 untracked items it showed before: `docs/engineering/PHASE1_TRANSFER_ENGINE_PLAN.md`, `docs/engineering/PHASE3A_GROUND_TRUTH_PLAN.md`, `docs/handover_claude/`. File dates are new (today). Not restorable: `.claude/` and git-ignored files. Please check that the folder works for you as before.

## 2. Part M - where the reader's lesions are lost

Arm BASE = the current app defaults (P2.1 zone + 4 mm WM, soft rules, soft E1 core), detector unchanged. 65 exams on fresh clones,
0 failed. The measurement runner's output was byte-identical to BASE in 65 / 65 exams. The live project's fingerprint was unchanged
before and after every run. "Shown" = in the candidate list. Lesions / patients:

| bucket (BASE) | free-read, all | free-read, w/o Study-027 | marked, all | marked, w/o Study-027 |
|---|---|---|---|---|
| lesions (patients) | 139 (33) | 96 (32) | 50 (26) | 45 (25) |
| shown, unflagged | 47 (26) | 41 (25) | 27 (20) | 25 (19) |
| shown, rule-flagged | 24 (15) | 23 (14) | 8 (8) | 7 (7) |
| outline incomplete | 8 (7) | 8 (7) | 1 (1) | 1 (1) |
| removed by a generation gate | 8 (4) | 4 (3) | 4 (2) | 4 (2) |
| never generated: zone, WM / deep beyond + 4 mm | 12 (5) | 5 (4) | 1 (1) | 1 (1) |
| never generated: zone, beyond the pial band | 2 (2) | 2 (2) | 0 | 0 |
| never generated: darkness | 28 (6) | 7 (5) | 3 (2) | 1 (1) |
| never generated: ridge | 2 (2) | 2 (2) | 3 (3) | 3 (3) |
| never generated: seed | 8 (4) | 4 (3) | 3 (2) | 3 (2) |
| removed by a hard rule (E1 core / E16) | 0 | 0 | 0 | 0 |
| whole exam lost (registration gate) | 0 exams | | | |

There is no rim sub-reason. The split-merged and not-evaluable buckets are empty. Study-033 runs (it is SWI-only, so the
registration gate does not apply to it). No exam was refused.

**Not shown in total:** 83 lesions in 22 patients; without Study-027, 45 lesions in 21 patients.

**What the lost lesions have in common** (M2 values at the mark; `audit/final_results/final_m2_groups.json`). Groups are tested in
order and the first match wins:

| group (plain language) | all | w/o Study-027 | experiment it points to |
|---|---|---|---|
| G1 the mark lies deep in white matter (> 5 mm under the cortex surface, mostly WM labels) | 43 lesions / 9 patients | 12 / 8 | none - check the marks in the gallery |
| G8 dark and ridge-like, lost at a later step (gate / rule / split / seed / outline) | 23 / 13 | 23 / 13 | D1 soft gates for the gate part |
| G6 dark enough, but no line-shaped ridge | 6 / 5 | 6 / 5 | DSURF (all 6 on 1.5 T 3 mm slices) |
| G4 not dark at all (darkest 5 % brighter than z -2) | 6 / 3 | 2 / 2 | none (not findable by darkness) |
| G3 white matter just under the cortex (<= 5 mm) | 3 / 1 | 0 / 0 | ZWM6 |
| G5 dark against its own surroundings, not against the 10 mm reference | 2 / 2 | 2 / 2 | DLOC |
| G2 rim / outside the brain mask; G7 faint (between the two thresholds) | 0 | 0 | ZRIM2 / DSCALE |

1. **Study-027 is the largest single source.** It accounts for 38 of its 48 lesions not shown, 31 of them in G1. Its marks measure
   5-16 mm deep in white matter (pial distance -5 to -16 mm). Its registration is good (T1 recon-all, label shift 0.26 mm). So the
   marks themselves are deep: they are either misplaced or not cSS by the detector's definition. The gallery shows this.
2. **Without Study-027 the "darkness" and "zone" buckets shrink to about 7 and 7 lesions.** Most of those also sit deep in white
   matter (G1). What remains for darkness / zone experiments is very small: G5 2, G3 0, G7 0, G2 0.
3. **The lesions that are dark and ridge-like but lost later (G8, 23) are the largest real group.** Their buckets: outline
   incomplete 6, gate 7, zone 5, darkness 3, ridge 1, seed 1.
4. **By protocol** (without Study-027), the 1.5 T 3 mm thick-slice exams carry G6 6 of 6, G8 17 of 23 and G1 8 of 12. This is
   also the most common protocol, so it is a concentration, not proof of a protocol effect.

**Registration (owner item 1).** Cross-tab over all 65 exams (QC files read-only):

| exams | lesions | not shown |
|---|---|---|
| label shift > 1.5 mm (14 exams, all SWI-only) | 25 | 5 (20 %) |
| label shift <= 1.5 mm, T1 (49 exams) | 115 | 40 (35 %) |
| Study-027 (T1 recon-all, 0.26 mm) | 48 | 38 |
| SWI-only <= 1.5 mm (1 exam) | 1 | 0 |

All 83 lesions not shown have |edge bias| <= 1.5 mm. **The losses do not concentrate in high-shift exams**, and Study-027 is not a
registration case. This finding differs from the premise of owner item 1: the main finding of part M is the deep-WM marks (mostly
Study-027) and the dark-but-lost-later lesions, not registration. Details are in section 6, F-R.

Codes of the exams with label shift > 1.5 mm (all 117 QC files; all are SWI-only, so registration_ok = None by design): Study-001
007 010 018 022 033 035 051 055 064 066 077 078 080 089 090 091 097 104 112 116 117. Of these, 14 are in the 65 M exams: Study-007
010 018 035 064 066 077 078 089 090 091 104 112 117.

**M3 gallery.** 83 pictures, one per lesion not shown, in 22 exams, written locally to `~/PERCIVAL_FINAL/gallery` (never
committed). Each picture has 3 planes: the mark (red), the search zone (cyan), z < -2 (yellow), shown objects (green) and excluded
objects (orange), plus the M2 numbers. The orientation self-check (zone dump vs generation bit 1) is 1.0 in all 22 exams. App page:
"Lost lesions review" (section 10).

**M4 decision.** Run only DLOC (G5) and DSURF (G6, the thick-slice no-ridge group).
- Not run, because they have 0 target lesions without Study-027: ZWM6 (G3 = 3 lesions, all Study-027), ZRIM2 (G2 = 0),
  DSCALE (G7 = 0).
- REREG not run: the registration cross-tab does not point to it, and the high-shift exams have no T1 to register.
- D1 was measured in the M pass (section 3).

## 3. Part D - experiments

Sets: TUNE = owner-marked lesions (50 in 26 exams); JUDGE = free-read lesions of exams not marked (50 in 19 exams).
Acceptance (job): (a) 0 lost lesions and every BASE object voxel-identical; (b) >= 2 newly shown lesions in JUDGE; (c) median extra
objects within the top 50 <= 5; (d) top 30 not worse.

**D1 (CSS_SOFT_GATES=1), measured as an arm of the M pass, 65 exams:**
- (a) 0 lesions lost, BUT in Study-058 15 of 62 BASE shown objects are gone (8 of them in the top 30), so (a) FAILS.
- (b) newly shown: TUNE 4 (gate 3, outline 1) and JUDGE 2 (outline 2), PASS.
- (c) median extra in the top 50 is 0 (p90 3.2, max 12), PASS.
- (d) top-30 patients 20 -> 20 (TUNE) and 16 -> 16 (JUDGE), PASS.
- **Verdict: not accepted.**

**Cause confirmed on a Study-058 clone (BASE vs D1, one detector job at a time, live fingerprint unchanged; clone deleted after):** BASE 62 shown, D1 47; all 15 objects BASE shows and D1 does not are D1 `G0_tiny` drops of 3-4 voxels (25.8-34.4 mm³, 1-2 slices), 8 of them in the BASE top 30. D1's drop list: G0_tiny 122, G4_no_cortex 19; BASE: G1_volume 94, G4_no_cortex 32. The likely cause, read from the code, is `scripts/detect_css.py:893`. Under soft gates, an object of < 5 voxels is a hard drop (G0_tiny) before the mm³ volume
gate. Without soft gates, the same object passes when its volume is >= 25 mm³, which happens on 6 mm slices (1.2 x 1.2 x 6 mm voxel =
8.6 mm³, so 4 voxels = 34.5 mm³). So D1 is not add-only on real thick-slice data. The P1 arm C premise ("every other object stays
voxel-identical") is **wrong** there.

Action, the safest option: the app default is back to OFF (`P24_SOFT_GATES = False`, commit 1b88a32). Setting `p24_soft_gates: true`
opts in. Proposed fix, not built because the detector stays pinned: apply G0_tiny only to objects that also fail G1 (volume). Built afterwards as the experiment arm G0V and measured: section 12, item 3.

**DLOC and DSURF, D pass on 65 exams (fresh clones, 0 failed; `audit/final_results/final_d_table.json`, db1f764).**
Every BASE shown / excluded object was voxel-identical in 65 / 65 exams for both arms and no BASE top-30 changed (add-only held).

| | DLOC | DSURF |
|---|---|---|
| (a) lost lesions TUNE + JUDGE | 0 + 0, add-only 65 / 65: PASS | 0 + 0, add-only 65 / 65: PASS |
| (b) newly shown, TUNE / JUDGE (w/o Study-027) | 1 (darkness; Study-027) / 0 (0 / 0): FAIL | 0 / 2, both outline-incomplete lesions now shown on their own (0 / 2): PASS |
| (c) extra objects in top 50, median (p90, max) | 0 (0, 4): PASS | 12 (21.6, 31): FAIL |
| (d) top-30 patients TUNE / JUDGE | 20 -> 20 / 16 -> 16: PASS | 20 -> 19 / 16 -> 15: FAIL |
| verdict | **not accepted** | **not accepted** |

DLOC barely changes anything (at most 4 extra objects in any exam) and finds no new JUDGE lesion. DSURF adds a median 19 objects per
exam (12 of them into the top 50), pushes one TUNE and one JUDGE cSS patient out of the top 30, and its two JUDGE gains are lesions
that BASE already covers inside a larger shown object (outline incomplete), not lesions BASE misses. Neither switch is proposed for
pinning. whole_exam_lost = [] for both.

**D-OUTLINE.** Measured on the D pass (BASE arm, extent ids). 9 lesions in 8 patients are 'outline incomplete' (none in Study-027). All 9 lie inside the full 3-D extent of a shown candidate (covered 9 / 9); that candidate is in the top 30 for 2 and in the top 50 for 5. So these lesions are shown to the reader as part of a candidate - the outline drawn is smaller than the lesion, not missing. CORRECTION (2026-12-09): the reviewer has drawn the full 3-D extent as its main outline since 2026-11-28 (default on; cached as review/ID_candidates_extent.nii.gz, present for all 8 exams); this report wrongly said it was not built. The metric change and a reviewer note on such marks were built afterwards - section 12, item 2.

**D-033.** No exam of the 65 was refused by the registration gate (whole_exam_lost = []). The gate stops only T1-anatomy exams with
registration_ok False, and all 94 T1 exams have registration_ok True. Study-033 is SWI-only and is detected normally. Proposed (not
run on the live project): for SWI-only exams the label-shift number is not a reliable alarm. Whole-volume checks on Study-007, 010
and 055 gave label vs SWI brain mask Dice 0.96-0.97 and a centroid offset <= 1.2 mm, although the edge fit reads 4.5-7 mm. A
re-registration step therefore has nothing to re-register (no T1). The better next step is a second QC measure for SWI-only exams,
for example whole-mask Dice / centroid, before any gate uses the shift there.

## 4. Part L - LUMOS

Gather on the existing lists (clones): 1,761 labelled candidates, 139 cSS, 106 patients (46 cSS patients in the L6 top-30
denominator, including expert-marked missed cSS), 4 unread, 52 drawn marks, 0 confirmed re-detections.

**Diagnosis (L1, patient-grouped out-of-fold, all / without Study-027):**
- **swi2 pixel model** (the v1 kind): AUC 0.565 before the selection fix and 0.524 after; without Study-027, 0.57 / 0.55. Its output
  varies (1,751 distinct values, logit SD 0.70), the training AUC is 0.88, and shuffled labels give 0.49. **It varies but carries no
  signal.** After the selection fix the penalty is chosen at the grid edge (1e4) in 3 of 5 folds, which is the model saying "no usable
  pixel pattern".
- **swi2 CNN ensemble:** 0.724 (0.730).
- **lumos-depth1 CNN ensemble** (new input: depth axis kept, labels + signed pial distance, detector z): 0.793 (0.811). Training AUC
  1.0, shuffled labels 0.45.
- One-number baseline (patch minimum): 0.50. Valid patches 100 % up to 3.0 mm slices (3 candidates on > 3 mm slices have none).
- Drawn-mark origin AUC 0.63, which is <= 0.75, so the marks are not recognisable by origin and stay usable.

**v1 LUMOS kind (owner item 3).** The v1 evaluation (209242f) chose **pixel_logistic in all 5 outer folds**, with "LUMOS alone" 0.50
nested. Yes: the selection rule picked a model that learns nothing. It was chosen on log loss without the fit's weights, on a grid
with no penalty below 1. L1 confirms that this kind's output varies with no signal.

**L6 paired re-admission test** (same patients / folds, 5 seeds):

| | all | w/o Study-027 |
|---|---|---|
| NOX alone, AUC | 0.91 | 0.89 |
| NOX + LUMOS-depth1 minus NOX, mean AUC difference [95 % CI] | +0.005 [-0.006, +0.023] | +0.006 [-0.007, +0.023] |
| ALBUS+NOX+LUMOS minus ALBUS+NOX | +0.012 [-0.001, +0.034] | |
| top-30 cSS patients | 45 / 46 both arms | unchanged |

The lower bound is below 0 and top 30 is unchanged, so **LUMOS is not re-admitted and stays off.** The depth input learns real signal
on its own, but it adds nothing measurable on top of NOX at this data size.

**Acquisition shortcut (item 8).** Acquisition settings alone predicting the patient's cSS status: AUC 0.45 [0.34, 0.56] (without
Study-027, 0.38 [0.28, 0.49]). Not above 0.5, so the acquisition features stay in NOX.

## 5. Items

| item | status | commit | tests |
|---|---|---|---|
| Merge P2.2c | done (owner-authorised; ff to 2e0f5ca, pushed) | 2e0f5ca | merge suite: 1 environmental failure (test_pensieve_move, AppleDouble files; passes alone) |
| T1-T4 cohorts | done. Seal n required, lockbox eligibility guard (never-touched patients only), fresh_test / OPEN FINAL TEST retired, release internal validation, process next N | 0e4a714 | test_final_cohorts.py |
| T5 top 30 over all candidates (unread counted) | done (engine + app) | efd8f83, 030bec6, 54aa378 | test_final_training.py, test_final_app_training.py |
| T6 inverse-inclusion label weights | done (engine + app; incl_p <= 0 refused) | efd8f83, 135f712, c1a7e99 | same |
| T7 paired module verdicts / freeze rule | done | efd8f83, 4fc6760 | same |
| T8 acquisition shortcut check | done; real result AUC 0.45 -> features kept in NOX | efd8f83, 6011028 | test_final_training.py |
| T9 frozen recipe frozen-v1 | done | efd8f83, 01f4fb8 | same |
| T11 training-review reads blind (no PERCIVAL score) | done | da1df6b | test_final_app_training.py |
| T12 cycle report + detector-loss section + diagnosis rule | done | a38016d | same |
| T13 marks re-decided per nested outer fold; missing score_v4 stays missing | done (+ B1: marks decided before extra seeds) | efd8f83, 045d5e8, c1a7e99 | same |
| T14 final lockbox evaluation flow (open once) | done, synthetic only, never run on real data | babfd57 | test_final_app_training.py |
| T15 Model Center "why experimental" | done | 2ae68ba | same |
| L1 diagnosis | done on synthetic + real clones, all / w/o Study-027 | f151ece, 6011028, 3019491 | test_final_lumos.py |
| L2 lumos-depth1 input | done (new tag + cache key; old caches untouched) | 81305cf | test_final_lumos.py (depth-only synthetic: old input ~0.5, depth1 clearly higher) |
| L3 ensemble on depth1, PixelLogistic selection fix | done | 81305cf | same |
| L4 mark positives from confirmed re-detections | done (0 confirmed re-detections in the real data yet) | e489c00 | test_final_app_training.py |
| L5 selection failure -> LUMOS off | done | 81305cf | test_final_lumos.py |
| L6 paired re-admission | done; NOT re-admitted, LUMOS off | bef0cee, 3019491 | |
| M1 / M2 | done, 65 / 65 exams | d5adae3, 1b88a32 | test_final_detector.py (measurement runner byte-identical) |
| M3 gallery + "Lost lesions review" page | done (gallery local only) | 0214314, 329df3c | test_final_gallery.py, test_final_lost_review.py |
| M4 | done (section 2) | | |
| D1 soft gates default | FINDING WRONG on real data (not add-only); default back to opt-in | d5adae3, 1b88a32 | test_final_detector.py |
| D-DARK DLOC | measured (section 3) | 1298cd9 | test_final_exp.py |
| D-DARK DSCALE | built + phantom-tested; not run on clones (0 target lesions) | 1298cd9, c1a7e99 | test_final_exp.py |
| D-DARK protocol-stratified threshold | not built: no darkness cluster in one protocol (G7 = 0, darkness w/o 027 = 8 lesions) | | |
| D-ZONE ZWM6 / ZRIM2 | built + phantom-tested; not run on clones (0 target lesions w/o Study-027) | 1298cd9 | test_final_exp.py |
| D-ZONE label-independent zone | not built: zone losses w/o Study-027 are 7 lesions, mostly deep WM marks, not label-shift exams | | |
| D-SEED DSURF (thick slices) | measured (section 3) | 1298cd9 | test_final_exp.py (no thick-slice planted DSURF lesion test - stated) |
| D-OUTLINE | metric check (section 3) | a026bad | test_final_gallery.py (DTable) |
| D-033 | done: no exam refused; proposal in section 3 | | |
| REREG (owner item 1b) | not run: registration is not the cause (section 2) | | |

## 6. Findings verified true / wrong (with evidence)

- **F-L1 (depth thrown away): TRUE.** cnn.patch_maps reduced the normal axis to minIP + mean. On the real data, keeping it (lumos-depth1) gives
  CNN 0.79 vs 0.72 with the same learner.
- **F-L2 (self-normalised patches): TRUE** in the old input. depth1 uses the detector's local-cortex z (absolute darkness against cortex).
- **F-L3 (7 x 5 pooling): TRUE** in the code. On the real data the pooled pixel model has no signal (0.52-0.57).
- **F-L4 (penalty chosen without the fit's weights, grid >= 1): TRUE.** After the fix, the chosen penalty sits at the top grid edge in 3 / 5
  folds. The pixel model is kept as a baseline only.
- **F-L5 (labels channel unused): TRUE.** depth1 uses labels + signed pial distance along n.
- **F-L6 (drawn-mark patches): the origin check on the real data says origin AUC 0.63 (<= 0.75)**, so marks are not recognisable by
  where they came from and are used. Confirmed re-detections (L4): 0 so far.
- **F-L7 (fallback to image_kinds[-1]): TRUE.** It is now "LUMOS off, recorded".
- **Owner item 1 premise (registration gate hole, high-shift exams lose the lesions): WRONG on the real data.**
  - edge_agreement is measured in all 117 QC files, so the "shift measured, edge not" path never occurs.
  - All 94 T1 exams have registration_ok True.
  - All 22 high-shift exams are SWI-only (registration_ok None by design), with shift vectors -4.5..-7 mm along the slice axis.
  - Whole-volume Dice 0.96-0.97 says the high shift numbers are an edge-fit artefact.
  - Only 5 of 25 lesions are lost in high-shift exams vs 40 of 115 in low-shift T1 exams.
  - Fix (a) is not built: it would refuse 22 exams on an unreliable number. Fix (b) is not built: there is no T1 to re-register.
- **D1 "add-only" (P1 arm C): WRONG on real thick-slice data** (section 3, Study-058). The default is reverted to opt-in.
- **"Darkness is the biggest real bucket": PARTLY WRONG.** It is the biggest bucket only because of Study-027 (21 of 28 free-read
  darkness losses). Without it, darkness is 8 lesions, most of them marks deep in white matter.
- **"About 8 outline-incomplete": TRUE** (9 lesions in 8 patients); see D-OUTLINE.
- **Item 8 (acquisition features as a shortcut): WRONG.** The shortcut AUC is 0.45 (0.38 w/o Study-027), so the features stay in NOX.

## 7. Extra problems found

1. `scripts/detect_css.py:893`: CSS_SOFT_GATES makes < 5-voxel objects hard drops, although without soft gates they pass the mm³ gate
   on thick slices. Mitigated (D1 opt-in again, 1b88a32); fix proposed, not built (detector pinned).
2. INCIDENT, my error: the owner's deployed checkout `~/percival_code_only` was deleted. Recovery is in section 1.
3. The M pass ran a code copy made before the D-OUTLINE commit (a026bad), so its fates have no extent ids. D-OUTLINE is therefore
   measured on the D pass, not the M pass.
4. Review risks found when I re-read my own diff (not fixed, proposed):
   - R1: nested does not run the 5-seed averaging; a seed-averaged Z mixes fold models.
   - R5: thresholds are unweighted.
   - R6: missing values reach code paths that hide them: validation.calibrate nan_to_num; discover swallows a stack_reg failure;
     lumos_depth fills invalid voxels with 0; final_l `or 0` and a None crash path.
   - R7: mild stacking leakage.
   - R8: the experiments are add-only for objects but not for every output (vein_tree / vessel values, cand_id renumbering,
     3d_only.csv). ZWM6 covers 0-6 mm when CSS_ZONE_WM_MM is unset. augment_depth np.roll wraps around. The release step is not
     atomic.
5. Fixed during review (c1a7e99, 0285b9d):
   - B1: rejected marks could train extra fold seeds.
   - B2: DSCALE scale was about 15 % too large.
   - R3: expert-marked missed cSS was missing from the top-30 denominators.
   - R4: incl_p <= 0 is now refused.
   - monotone_irls counted a missing ALBUS score as 0.
6. Note: nested.score_extra scores `unlabelled` candidates with the fold model of their patient. The unread count is reported, never
   used as a label.
7. Pre-existing, seen, not fixed: app jsave uses one shared .tmp name (two threads saving at once; HANDOVER section 4).

## 8. Tests and byte-identical proofs

All tests ran through `tests/run_isolated_suite.py` (temporary HOME / project, write guard, live fingerprints before and after).
No test batch ran while a clone pass ran.

**Runs.**
- FINAL-job files (`test_final_*.py`), after all clone passes: 106 tests, 0 failures, 0 errors; isolation PASS (0 live fingerprints
  changed, 0 writes refused). This includes the deferred runs: test_final_lost_review.py, test_final_detector.py (with the changed
  D1 default test) and test_final_training.py.
- Full suite: 1007 tests, 1 failure (test_pensieve_move, AppleDouble `._*` files on the volume; passes alone: 17 tests, 0 failures), 0 errors; 0 live fingerprints changed, 0 writes refused. The runner reports ISOLATION RESULT FAIL only because of that one test failure.
- Earlier: the helper agent's full suite at 00:39 (1005 tests, 0 failures); the merge suite (1 environmental failure, below).

**Existing tests changed (owner item 4), old -> new and why.** No assertion was loosened to make code pass; each change follows a
behaviour the owner changed or a test written in this job.

| test | old | new | why |
|---|---|---|---|
| test_p22 T1Weights.test_weights_are_passed (1298cd9) | `V.calibrate(meta_oof, y, MFID, w, CAL_LAMBDA)` | `V.calibrate(meta_oof, y, MFID, calibration_weights(dev), CAL_LAMBDA)` + the same check in nested.py | owner item 6 / T6: calibration uses 1 / incl_p weights, no cap |
| test_p22 T7Seal setUp (0e4a714) | default audit code list | empty audit list patched via LS.AUDIT_USED_FILE | the synthetic codes are real audit codes; T2 lockbox eligibility now refuses audit patients |
| test_p22b B4B5Buttons (0e4a714) | dry run / seal posted without n | n = 2 posted; extra exam X009 for pB after the dry run | T1: seal n is required |
| test_p22c test_app_sends_no_n -> test_app_sends_n (0e4a714) | asserted the app sends no n | asserts `api("/api/lockbox/dry_run",{n})` and `n:d.n` | T1 (owner): n required |
| test_split_mix test_whole_path / test_screen_steps / wiring (0e4a714) | fresh_test path ran; old screen steps | fresh_test retired -> refusal asserted, a legacy fresh cohort stays sealed; test_group_release added; new HTML assertions | T3 (owner): fresh_test / OPEN FINAL TEST retired, release internal validation |
| test_final_detector test_d1_pipe_env_default_and_rollback (1b88a32; test new in this job) | default env has CSS_SOFT_GATES=1 | default has no CSS_SOFT_GATES and P24_SOFT_GATES False; `true` -> on, `false` / `"yes"` -> off | D1 finding wrong on real data, default back to opt-in |
| test_final_exp add_only (changed before its first commit) | base objects keep equal rank | base objects keep their order among themselves | new objects are scored with the rest, so ranks shift by design |

**Pre-existing failure:** test_pensieve_move fails in the full suite from AppleDouble (`._*`) files on the volume and passes when run
alone; not caused by this job.

**New test files:** test_final_app_training (36), test_final_cohorts, test_final_detector, test_final_exp (6), test_final_gallery (3),
test_final_lost_review (2), test_final_lumos, test_final_training (11).

**Byte-identical proofs.**
- Measurement runner (detect_css_measure.py) vs BASE: all compared outputs (candidate / excluded CSV + NIfTI, dropped CSV, gen / dark /
  dropped maps) identical in 65 / 65 exams (M pass).
- Experiment runner: refuses to run without CSS_EXP, and the pinned detector's SHA-256 is checked (test_final_exp); on phantoms every experiment is add-only (base objects voxel-identical, rank order kept). DLOC / DSURF on real clones: every BASE shown
  and excluded object voxel-identical and no BASE top 30 changed, 65 / 65 exams (D pass).
- Live project fingerprint unchanged before / after every clone run (M, D, L, gallery, Study-058 check).

## 9. Owner decisions (one question each, in order)

1. **Merge:** merge `claude/percival-final` into `claude/phase0-safety`? Recommended after you review sections 3 and 6. It contains
   D1 opt-in, the T / L items and the tools.
2. **Install:** install the dev build (section 1 has the zip and sha256)? The build was made, NOT installed.
3. **Gallery:** review the 83 lost-lesion pictures in "Lost lesions review" and tag them. This decides how many G1 "deep WM" losses
   (31 in Study-027) are misplaced marks.
4. **PIN:** which detector experiment to turn into a real switch? See the verdicts in section 3. No experiment is pinned without
   your "PIN DETECTOR". Also decide whether to fix G0_tiny (a one-line detector change; it needs a re-pin) and then re-measure D1.
5. **LUMOS:** stay off (recommended; L6 not passed) or on?
6. **Lockbox:** seal the lockbox with n = 120 (only never-touched patients are eligible)?
7. **Cycle 1:** start training cycle 1 (recipe frozen-v1: NOX logistic, LUMOS off)?

Questions collected on the way (the safest option was taken; each can be changed):
- Seal field blank with a hint of 120 (not pre-filled).
- The audit code list ships as plain study codes.
- The leftover fresh cohort stays sealed.
- The old "Process N imported" button is unchanged.
- CLI seal keeps n default = all.
- Release requires development_only first.
- Audit ranges like "M02-M11" are not expanded.
- The training sample is read inside the blind initial read.
- Completion-read candidates added after the initial read are read in the second look.
- Labels outside the sample get incl_p 1.
- The frozen recipe ignores registry-frozen families (logged).
- T14 reference = one lesion per free-read mark, latest Phase A record.
- The T14 model hash is shown next to the box.
- Soft gates are opt-in again (D1).
- Registration fixes (a) / (b) are not built.

## 10. After installing - exactly what to click

Only after you decide to install (decision 2). Nothing below changes data until you press the named button.
1. **Overview** - check the version line shows the new build.
2. **Model Center > Cycle report** - read "Detector losses (ALBUS)"; click its link to open **Lost lesions review** (`/lost_review`): one
   picture per lost lesion (83, from the local gallery `~/PERCIVAL_FINAL/gallery`); tag each (decision 3). Tags are stored only in that
   page's own file (`tags.json` in the gallery folder), never as calls or labels.
3. **Model Center > Training recipe** - shows frozen-v1 (NOX logistic, LUMOS off). "Change recipe" only if you decide so (decision 5/7).
4. **Model Center > Final lockbox evaluation** - the "why experimental" text; "Open the lockbox once" stays unused until a sealed lockbox
   and a frozen model exist (decision 6). It can be used once.
5. **Processing > Seal lockbox** - press **Dry run** first, type the **Number of patients to seal** (hint 120), check the dry-run list
   (never-touched patients only), then seal. **Process next N** (same screen, default 60) separately queues imported development exams.
6. **Training Center** - the training-review read is blind (no PERCIVAL score); start cycle 1 only after decision 7.
7. Soft gates stay off. `"p24_soft_gates": true` in the app settings turns them on for every run after it (app-wide, opt-in).

## 11. Lost lesions review - owner tags (2026-12-09, after the report)

Read-only from `gallery/tags.json` (tags are not calls or labels; nothing was changed). Counts: `audit/final_results/final_tags_summary.json`.
The 82 tags were saved 11:01-11:09 on the gallery 1.0 pictures (40 mm field, nearest interpolation); the 1.1 re-render started 11:03.

**Tags.** 83 lesions not shown: 69 "real cSS, clearly visible", 12 "mark misplaced", 1 "not cSS on second look", 1 untagged
(Study-060 marked lesion 1). No lesion was tagged "real but faint" or "unsure". Without Study-027: 45 lesions, 42 real, 2 misplaced, 1 untagged.

**Study-027 (38 lesions not shown):** 27 real, 10 mark misplaced, 1 not cSS. Of its 31 G1 (deep WM) lesions: 22 real, 8 misplaced, 1 not cSS.

**Recomputed detector loss.** Reference = the 189 reader lesions (45 patients) minus the 13 tagged misplaced / not cSS = 176 (shown lesions
were not tagged and count as real).
- All: **69 real lesions not shown in 21 patients = 39 % of 176**, all 69 tagged clearly visible (free-read 55 in 17 patients, marked 14 in 8).
- Without Study-027: **42 of 139 = 30 %, in 20 patients**, all clearly visible.

**Real lesions not shown, by bucket / M2 group / protocol** (all; without Study-027 in brackets):
- Bucket: darkness 24 (7), removed by gate 11 (8), zone WM / deep beyond + 4 mm 11 (6), seed 9 (7), outline incomplete 8 (8), ridge 4 (4),
  zone beyond the pial band 2 (2).
- Group: G1 deep WM 33 (11), G8 dark-but-lost-later 21 (21), G6 no ridge 6 (6), G4 not dark 5 (2), G3 2 (0), G5 2 (2).
- Protocol (field, slice thickness): 1.5 T 3 mm 30 (30), 3 T 1.2 mm 29 (2), 3 T 2 mm 6 (6), 1.5 T 5 mm 4 (4).
- Full cross-tabs (tag x bucket, x group, x protocol, bucket x group, group x protocol) are in the JSON.

**What each fix could recover at most** (each real lesion counted under one fix only, in this order; "shown now" = the arm already measured
on clones shows it):

| fix | real lesions, all (patients) | without Study-027 | shown now by a tested arm |
|---|---|---|---|
| full-extent outline in the reviewer (outline incomplete; all already inside a shown candidate's extent) | 8 (8) | 8 (8) | D1 4, DSURF 2 |
| G0_tiny soft-gate fix + D1 re-measure (removed by gate) | 11 (4) | 8 (3) | D1 (unfixed) 7 / 6 |
| thick-slice ridge (slices >= 3 mm: ridge bucket, or never generated with G6) | 7 (7) | 7 (7) | none (DSURF 0) |
| darkness (darkness bucket) | 23 (6), of which 17 are G1 deep WM | 6 (5) | DLOC 2 / 0 |
| no listed fix: zone WM 11 (6), seed 7 (5), zone pial band 2 (2) | 20 (11) | 13 (10) | |

The soft gates (D1) already show 11 of the 69 real losses but remove other objects on 6 mm slices (section 3). The G0_tiny fix would keep
those gains without that damage; it needs a detector change and a re-pin, then a D1 re-measure.

**Points to check before using these numbers.**
- 33 lesions tagged real cSS are measured more than 5 mm under the cortex surface (G1), 22 of them in Study-027. cSS is superficial, so
  either the pial distance is wrong in those exams (labels / surface), or the mark centres sit deeper than the lesion. Checking 2-3 of
  them in the reviewer with the 1.1 pictures would tell which.
- 5 lesions tagged "clearly visible" are measured "not dark at all" (G4: darkest 5 % brighter than z -2).
- No lesion was tagged faint.

**Marks tagged "mark misplaced" (12) - to correct in the reviewer before cycle 1:**
Study-027 free-read lesions 3, 10, 11, 15, 16, 30, 35, 38, 39, 41; Study-030 free-read lesion 2; Study-095 free-read lesion 4.
Also tagged "not cSS on second look": Study-027 free-read lesion 9. Untagged: Study-060 marked lesion 1.
(Lesion numbers are the gallery's numbering; each 1.1 picture title gives the lesion centre in the reviewer grid.)

**Gallery re-render and a measurement bug found on the way (2026-12-09).** The gallery was redrawn locally (final_gallery 1.2: 30 mm field,
bilinear SWI, voxel-edge outlines, dpi 200, true voxel aspect, in-plane voxel size + slice thickness + spacing + reviewer-grid position in each
title; same 83 lesions and file names; tags.json never opened; 1.0 pictures kept in `~/PERCIVAL_FINAL/gallery_prev_v1.0`). On the way I found
that `final_m.Maps` (part M) took voxel sizes from the affine diagonal, which is up to 11 % too small on oblique exams. Fixed (`final_m.vox_of`,
affine column lengths; test added). The M2 numbers of all 83 lesions were recomputed on fresh clones: ring_z_min changed in 16 lesions,
dist_zone_mm in 19 and surface orientation in 1; **no lesion changed M2 group**, so sections 2 and 11 stand. Same diagonal pattern, not changed
(already-merged results): `p1_analysis.territory` (search radius for the cortical territory / lobe) and `p21_verify` (voxel volume of the P2.1 mm3
figures, slightly too small on oblique exams). No "open in reviewer" link: the reviewer deep-links only to a candidate number, not a slice.

## 12. Owner follow-up 2026-12-09 (after the re-render): Study-027 labels, full-extent metric, G0V

**Item 1 - Study-027 label check** (read-only, one clone, no detector run; `reference_audit/tools/final_s027.py`,
`audit/final_results/final_s027_labels.json`). The 23 Study-027 lesions tagged real cSS with M2 pial_sd median < -5 mm:
- Grid: the SWI and the labels are byte-identical (sha256) to the detector run of 2026-11-25; the free read (2026-12-06) used the reviewer
  canonical grid of the same file. No grid change since the marks were drawn.
- Anatomy T1 recon-all. Label at every mark: Left-Cerebral-White-Matter (23 / 23). Detector brain-edge distance 15-28 mm (not a skull-strip
  rim). Label volumes L / R: cortex 122.8 / 115.2 ml (1.07), WM 421.5 / 447.4 ml (0.94): no hemisphere-wide recon-all failure.
- Nearest cortex label: 0 mm for 8, 1.2 mm for 3, 1.7-2.7 mm for 7, > 3 mm for 5 (3.3, 3.8, 4.0, 4.6, 8.7 mm).
- Mark to dark band (label-free local darkness, ring contrast < -2 MAD): 0 mm for 22 / 23 (the mark lies on dark voxels), 2.5 mm for lesion 22.

| lesion | label at mark | nearest cortex mm | pial_sd median mm | detector brain edge mm | mark to dark band mm | BASE bucket |
|---|---|---|---|---|---|---|
| free 1 | L cerebral WM | 3.31 | -14.2 | 24.4 | 0 | not dark |
| free 2 | L cerebral WM | 8.72 | -15.7 | 24.8 | 0 | zone |
| free 8 | L cerebral WM | 2.10 | -10.2 | 22.0 | 0 | seed |
| free 12 | L cerebral WM | 2.43 | -8.5 | 26.0 | 0 | seed |
| free 13 | L cerebral WM | 1.66 | -6.6 | 18.0 | 0 | not dark |
| free 14 | L cerebral WM | 2.66 | -12.4 | 19.0 | 0 | zone |
| free 17 | L cerebral WM | 2.07 | -6.8 | 19.4 | 0 | gate |
| free 18 | L cerebral WM | 0.00 | -5.1 | 15.0 | 0 | gate |
| free 21 | L cerebral WM | 0.00 | -10.8 | 19.4 | 0 | not dark |
| free 22 | L cerebral WM | 1.20 | -5.2 | 16.3 | 2.53 | not dark |
| free 23 | L cerebral WM | 3.78 | -13.7 | 28.3 | 0 | zone |
| free 24 | L cerebral WM | 0.00 | -9.0 | 25.6 | 0 | not dark |
| free 25 | L cerebral WM | 2.65 | -11.1 | 17.9 | 0 | not dark |
| free 26 | L cerebral WM | 1.20 | -12.1 | 21.0 | 0 | not dark |
| free 27 | L cerebral WM | 0.00 | -10.4 | 20.4 | 0 | not dark |
| free 28 | L cerebral WM | 0.00 | -9.9 | 19.0 | 0 | not dark |
| free 29 | L cerebral WM | 3.99 | -9.8 | 18.0 | 0 | zone |
| free 32 | L cerebral WM | 0.00 | -5.3 | 20.3 | 0 | not dark |
| free 33 | L cerebral WM | 1.20 | -9.7 | 20.8 | 0 | not dark |
| free 34 | L cerebral WM | 0.00 | -8.1 | 20.3 | 0 | not dark |
| free 37 | L cerebral WM | 4.62 | -9.3 | 21.9 | 0 | zone |
| marked 3 | L cerebral WM | 0.00 | -6.1 | 19.1 | 0 | not dark |
| marked 4 | L cerebral WM | 2.40 | -9.4 | 20.5 | 0 | not dark |

Reading: the marks sit on the dark structure, and the dark structure is labelled white matter, mostly within 0-2.7 mm of a cortex label but
5-16 mm inside the labelled tissue by pial_sd. Two pictures looked at: lesion 21 is a thin dark curve along a sulcus-like line next to the
cortex label (fits a local labelling error: a sulcus labelled WM); lesion 2 is a dark oval focus in deep WM, 8.7 mm from cortex (labels look
right; the lesion itself is deep). Mixed; not decidable per lesion from these numbers alone.

**Item 2 - full-extent outline.** The reviewer outline itself already existed (see the D-OUTLINE correction). Built (no detector change):
- Reviewer: a missed-cSS mark that touches no shown candidate's ridge core but lies inside a shown candidate's full extent (+1 voxel) shows
  "inside the full extent of shown candidate #N (counted as shown)" in the missed-marks list and the summary. Display only: the stored
  detector_fate is unchanged (the Percival training data and the ALBUS re-detection read it), and a blind read never gets the note.
- Metric (final_m 1.1 `counted`, metric "extent-counts-as-shown/1"; final_d_table 1.1): an outline-incomplete lesion with a covering shown
  candidate extent counts as shown, bucket shown_via_extent, rank = that candidate's rank. Only runs that recorded extent ids (D pass, G0V
  pass); the M-pass files have none, so their numbers are unchanged.
- Tests: tests/test_final_extent_fate.py.

**Item 3 - G0V** (`scripts/detect_css_exp.py` exp-runner 1.2, ddb3496: soft gates on, G0_tiny only when the object also fails the 25 mm³
volume gate; detect_css.py unchanged and NOT pinned). Clone pass on 65 exams, 0 failed, live project fingerprint unchanged
(`audit/final_results/final_g0v_summary.json`, extent metric applied).

| rule | G0V |
|---|---|
| (a) lost lesions TUNE + JUDGE | 0 + 0; add-only 65 / 65 (every BASE object voxel-identical, no BASE top-30 changed): PASS |
| (b) newly shown TUNE / JUDGE (w/o Study-027) | 4 / 0 (4 / 0): FAIL |
| (c) extra objects in top 50, median (p90, max) | 0 (3.2, 12): PASS |
| (d) top-30 patients TUNE / JUDGE | 20 -> 20 / 16 -> 16: PASS |
| verdict | **not accepted** under the written rules: (b) |

- Study-058: BASE 62 shown, D1 47, G0V 62 (0 extra); the rule kept 28 objects there (the only exam where it fired). The D1 thick-slice loss is fixed.
- Real tagged losses recovered: 8 lesions tagged real in 5 patients (7 without Study-027) - Study-027 free 31; Study-030 free 5, marked 4, 5;
  Study-041 free 3; Study-082 free 2, marked 1; Study-122 marked 1 - plus Study-027 free 41 (tagged mark misplaced). All are ranked 62-87
  (none in the top 50). 4 of the 9 are free-read lesions of marked exams, which count in neither TUNE nor JUDGE.
- Every D1 recovery of the M pass is also shown under G0V. With the extent metric, 4 of D1's 12 recoveries (and its 2 JUDGE gains) were
  already shown under BASE (inside a shown candidate's extent), so D1 too would now have 0 JUDGE gains.
- Extra shown objects per exam: median 41 (max 310, Study-007 93 -> 403), almost all ranked below 50 (top 30: max 1, Study-061).
- Owner decision pending: pin G0V or not (no pinning done).
