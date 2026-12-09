# FINAL JOB for Claude Mac (saved 2026-12-09) - supersedes the P2.4 and OVERNIGHT messages

This is the ONE job to send. It replaces `MESSAGE_FOR_CLAUDE_MAC_P2.4_DETECTOR_LUMOS.md` and
`MESSAGE_FOR_CLAUDE_MAC_OVERNIGHT_P2.3_P2.4.md` (kept for the record only). It still uses `MESSAGE_FOR_CLAUDE_MAC_P2.3.md` as the
spec for the training items.

Why it was rewritten (second, deeper check of the repository on 2026-12-09):
- Real free-read loss data already existed (`audit/free_read_results/free_read_lesion_fates.json`, P1, 141 lesions): even with every
  rule off and the gates soft (arm C), 63 of 141 lesions are never generated: zone 29, darkness 25, ridge 5, seed 4. P2.1 (zone + 4 mm
  WM, soft E1) recovered 19 lesions (8 of them never-generated, all zone), so after P2.1 about 21 zone, about 26 darkness, 5 ridge,
  5 seed, about 4 gate and about 8 outline-incomplete remain (71 / 139 shown; v1 evaluation 66 / 130 = 51 %).
- The orientation-fair ridge experiment (`scripts/detect_css_ridge3p.py`, `docs/percival_app/ALBUS_DETECTION_AUDIT.md`, 2026-12-02) was
  already run on clones of 56 exams: nothing lost, 9 new objects, **0 of 71 missed marks recovered**. So the axial-slice ridge is NOT
  the main cause on the owner's data; the earlier P2.4 D2 / D3 would have repeated it. The audit also says reader-added voxels are 93 %
  outside the dark map (z < -1.5) and 65 % on WM labels.
- Study-027 holds 43 of the 139 free-read lesions: every lesion-level number must also be shown per patient and without Study-027.
- Study-033 (8 cSS) is refused by the registration gate: a whole exam lost, not counted in the lesion losses.
- P2.2 already added: patient weights in fit_nested, LUMOS without footprint + an image-origin check, acquisition features INTO NOX,
  the sample plan. P2.3 item 8 reverses the acquisition decision - it must be backed by the shortcut check.

```text
FINAL JOB (owner-authorised 2026-12-09). One long autonomous run (overnight and longer if needed). Go deep: verify everything against
the code AND against the results already in the repository, reuse the existing tools, and leave me a finished build, real numbers and
one morning report. I am not available for questions: where a spec says "stop and wait", do not stop - write the question into the
report, take the SAFEST option (opt-in, default unchanged) and continue.

=====================================================================================================================================
0. READ FIRST - all of it, before any change
=====================================================================================================================================
From branch claude/magical-curie-t1mth5 (git fetch it):
  cSS_pipeline_v4.13/docs/training/FINAL_JOB_FOR_CLAUDE_MAC_2026-12-09.md   (this job, with the "why it was rewritten" notes)
  cSS_pipeline_v4.13/docs/training/PERCIVAL_TRAINING_AUDIT_AND_PLAN_2026-12-09.md
  cSS_pipeline_v4.13/docs/training/MESSAGE_FOR_CLAUDE_MAC_P2.3.md             (spec for part T, items 1-15; item 10 is replaced by part L)
Copy these three into your work branch under docs/training/.
From your own branches - the results that already exist (read them, do not redo what they answer):
  audit/free_read_results/free_read_lesion_fates.json and free_read_fixes.json (P1 free-read fates, arms a/b/c)
  audit/PERCIVAL_P1_REPORT.md section WP5 (why marks were never generated, by slice thickness / orientation / lobe)
  audit/PERCIVAL_P2_GENERATION_EXPERIMENTS_PLAN.md (E1 zone tolerance -> became CSS_ZONE_WM_MM; E2 surface seed -> never run)
  audit/PERCIVAL_P21_REPORT.md and audit/p21_results/ (what P2.1 recovered, 71/139)
  cSS_pipeline_v4.13/docs/percival_app/ALBUS_DETECTION_AUDIT.md (ridge3p experiment: 0 marks recovered)
  audit/PERCIVAL_P22_BACKLOG.md, audit/PERCIVAL_P22_REPORT.md, and on claude/percival-v1-eval: audit/PERCIVAL_V1_REPORT.md
Tools to REUSE (do not rewrite): reference_audit/tools/p1_free_read_analysis.py, p21_verify.py, clone_reconcile.py (MATCH_RULE),
p22_v1.py, scripts/label_missed.py, app/albus_redetect.py, scripts/detect_css_ridge3p.py (the in-memory patch RUNNER pattern).
Your HANDOVER.md / CLAUDE.md rules apply in full.

=====================================================================================================================================
1. AUTHORISATIONS (only these)
=====================================================================================================================================
- MERGE P2.2c: authorised (fast-forward 2e0f5ca, push both branches as in CLAUDE.md, full isolated suite). If not possible, build on
  P2.2c anyway and report.
- Work branch claude/percival-final from the result. Small commits per item; push after every part (nothing lost if the Mac sleeps).
  Do NOT merge the work branch into claude/phase0-safety / main / release. I merge after reading.
- CLONE MEASUREMENTS ON REAL DATA ARE AUTHORISED, exactly as in P2.1 / item 11 (p21_verify / p22_v1 practice): fresh APFS clones in a
  local work folder outside the project and outside any synced folder; live project fingerprinted before and after every run (any
  change = stop that run and report); only exams that are ALREADY in the development set (the 117 processed exams: the 54 free-read
  exams and the 26 marked exams), never an unprocessed / not-yet-imported exam (those are the future lockbox), never Study-020;
  Pensieve exams only sha256-verified as before; clones deleted after each exam; committed results = study codes and counts only.
  NOT authorised: training or promoting a model on real data, writing labels, changing live lists, re-processing the live project,
  sealing or opening the lockbox, overriding the registration gate.
- Detector: scripts/detect_css.py and its pinned sha256 stay UNCHANGED tonight. Every detector experiment runs through a RUNNER that
  patches it in memory (the detect_css_ridge3p.py pattern: refuses any other detector version, each anchor matches once, manifest
  records the switch). Moving an accepted experiment into detect_css.py as a real switch + re-pin needs my "PIN DETECTOR" later.
  Exception: D1 below (CSS_SOFT_GATES already exists) becomes an app default for newly processed exams, with a rollback setting.
- Never kill ports 8765-8773 / 8800 / 8830 / 8831; never quit / restart my running Percival app or reviewer; explicit git add only; no
  reset / clean / rebase / force-push; never commit .claude/, docs/handover_claude/, the never-commit files, images, snapshots or paths.
- Memory: one detector run at a time (the Mac has 36 GB); run the long clone measurements in the background and do the code parts
  meanwhile. Keep a PROGRESS file (docs/training/FINAL_JOB_PROGRESS.md: item, status, commit, next step) updated after every item, so
  you or a new session can resume after a context reset or a restart.

=====================================================================================================================================
2. PART M - MEASURE WHERE THE LESIONS ARE LOST (real clones, read-only) - start this first, in the background
=====================================================================================================================================
M1 Baseline = the CURRENT app defaults (pipe_env(): P2.1 zone + 4 mm, soft rules, soft E1 core), detector unchanged, on clones of the
   54 free-read exams + the 26 marked exams (65 exams). Free-read lesions grouped exactly as P1 / P2.1 (group_lesions), matched with
   MATCH_RULE. One table, with per-lesion AND per-patient counts, and each also WITHOUT Study-027:
     shown (unflagged / flagged; within top 30 / top 50 of score_v4) | outline incomplete | removed by gate (gate) | removed by hard
     rule (E1 core / E16) | never generated, first failing stage: zone (sub-reason: rim / WM-deep label beyond +4 mm / beyond the pial
     band) | darkness | ridge | seed | split-merged | whole exam lost (registration gate, e.g. Study-033) | lesion not evaluable.
M2 For every lesion that is not shown, the measured values at the mark: min z and the 5th percentile of z inside the footprint (and in
   a 2 mm ring around it), local raw intensity vs the local cortex reference and vs local CSF, the scan's cortical MAD (sd), max Sato
   response and its percentile in that scan, distance to the zone and to the brain-mask edge (mm), pial_sd range, share of the
   footprint on WM / cortex / CSF labels, the T1-to-SWI label shift from the QC file, field strength, TE, slice thickness, in-plane
   size, lobe, surface orientation vs the slices, and mark type (rectangle / pen) with its area. Then group the "darkness" and "zone"
   lesions by these values and say in plain language what they have in common (for example: all 1.5 T 3 mm TE 40; all with label
   shift > 1 mm; dark vs CSF but not vs cortex; the mark rectangle much larger than the dark line; ...).
M3 A morning gallery for me (local only, never committed): for every never-generated / not-shown lesion one image panel (axial +
   coronal + sagittal through the mark centre) with my mark outline, the detector's search zone outline, the z < -2 map and the
   nearest objects, plus the M2 numbers in the caption. Open it as a page in the app ("Lost lesions review") where I can tag each one:
   real cSS & clearly visible / real but faint / mark misplaced / not cSS on second look / unsure. My tags are stored as a separate
   file (never as calls). This tells us how many "losses" are real detector misses and how many are mark problems.
M4 Decide from M1-M3 which experiments in part D are worth running (target the biggest real buckets first) and write the reasoning.

=====================================================================================================================================
3. PART D - DETECTOR EXPERIMENTS (runner, add-only, on the same clones), chosen by part M
=====================================================================================================================================
Rules for every experiment: add-only (every object of the baseline stays voxel-identical; new objects are appended with
seed_source = the experiment id), off = byte-identical to today (phantom test), judged on the SAME 65 clones as M1 with the P2.1
harness (p21_verify-style), the thresholds are NOT tuned on the same exams they are judged on (use a split: tune on the 26 marked
exams, judge on the free-read exams that are not among them, then report both), and per experiment the table:
  (a) baseline lesions / reader-called cSS / protected cSS (check_known) lost: must be 0;
  (b) lesions newly shown (lesion and patient level, with and without Study-027), by the M1 bucket they came from;
  (c) extra objects per exam (median / 90th pct / max; within top 30 and top 50 of score_v4);
  (d) top-30 cSS patients and lesions before / after.
Acceptance (written on screen first): (a) = 0, (b) >= 2 more lesions in the judging set, (c) median <= 5 extra objects per exam within
the top 50, (d) not worse. Report ALL experiments, including the failed ones.
D1 CSS_SOFT_GATES=1 as the app default for newly processed exams (exists; P1 arm C: gate losses 10 -> 2). Rollback "p24_soft_gates".
   Measure it as its own arm too.
D-DARK (if M confirms darkness is the biggest real bucket) - candidate mechanisms, test the one(s) M2 points to:
   - local-contrast seed: darkness against a 2-4 mm neighbourhood ring (lesion vs its own surroundings, including CSF) instead of
     only against the 10 mm cortex reference; seeds only where today's z test fails;
   - scan-level scale: z uses one cortical MAD per scan; test a local (regional) scale where M2 shows the scan sd is unusually large;
   - field / TE stratified threshold only if M2 shows the misses cluster in one protocol (e.g. 1.5 T 3 mm TE 40).
D-ZONE (if M confirms zone losses remain after + 4 mm):
   - label-independent zone: distance to the SWI-derived brain / CSF boundary in addition to the T1-label pial band, where the T1-to-SWI
     label shift is large (pial distance ICC 0.52 in P1);
   - narrower skull-strip rim (3 -> 2 mm) only for the rim sub-reason;
   - wider WM tolerance only for the "WM beyond + 4 mm" sub-reason, with E5 / E25 tube checks measured.
D-SEED / D-RIDGE (small buckets, ~5 + ~5 lesions): the P2 plan's E2 surface seed for THICK-slice exams (all P1 "no ridge" marks were
   on > 2.5 mm slices); ridge3p is already measured (0 gained) - do not repeat it.
D-OUTLINE (~8 outline-incomplete): check whether these count as found (the mark is partly covered) or are a matching artefact; fix
   the metric if it is a metric problem, do not change the detector for it.
D-033: list every exam refused by the registration gate and propose (do not run on the live project) the re-registration step.
Phantom tests for each mechanism (a planted lesion of each kind), and off = byte-identical. Then the decision table for me: which
experiment to turn into a real detector switch (needs "PIN DETECTOR" from me later).

=====================================================================================================================================
4. PART L - LUMOS (replaces P2.3 item 10)
=====================================================================================================================================
Verify first; some of this may already be partly fixed by P2.2:
F-L1 cnn.patch_maps collapses the 8 mm along the pial normal n into a minIP and a mean: depth (on the surface / in the CSF / into WM),
     the thing that separates cSS from veins, is thrown away.
F-L2 every patch is centred on and aligned with its own candidate and normalised to its own median: absolute darkness vs normal
     cortex is lost and every patch is "a dark line in the middle".
F-L3 PixelLogistic block-averages to 7 x 5 (~3.4 x 2.4 mm blocks): a ~1 mm line is washed out.
F-L4 PixelLogistic fits class_weight="balanced" but its penalty is chosen by fit_nested log loss without those weights, on a grid
     logspace(0, 4) with nothing below 1 (check what P2.2's "patient weights in fit_nested" changed here).
F-L5 the labels channel (tissue / CSF along n) stored in the patch is never used.
F-L6 missed-mark positives use patches from the drawn mark, not from a detector object (P2.2 added an origin check, AUC > 0.75 -> marks
     not used: report what it says on the real data).
F-L7 meta.py fallback to image_kinds[-1] when selection fails.
L1 Diagnosis, on synthetic tests AND on the real development data through the existing nested evaluation on clones (p22_v1-style,
   evaluation only, model never registered): spread of out-of-fold LUMOS logits, chosen penalty per fold and grid-edge flag, per-fold
   AUC, valid-patch share by slice thickness (MAX_SLICE_MM 3.0), positives from candidates vs marks, over-fit test, shuffled labels,
   one-number baselines (patch min z; darkness vs cortex). Plain-language diagnosis first.
L2 New input "lumos-depth1" (new LUMOS_INPUT tag; new patch-cache key; old models / caches untouched): keep the n axis (v x n and u x n
   sections), add labels and signed pial distance along n, intensities as the detector's local-cortex z. Footprint stays blanked.
L3 Use the augmented seed ensemble (cnn_ensemble) on it, no 7 x 5 pooling; fix PixelLogistic selection (patient-grouped AUC or the same
   weights as the fit; grid down to 1e-2; record grid-edge choices) and keep it only as a baseline.
L4 Mark positives from the ALBUS re-detected object patch (confirmed outlines only), not the drawn mark.
L5 Fallback: selection failure -> LUMOS OFF for that model (recorded), never silently the last kind.
L6 Re-admission: NOX + LUMOS must beat NOX alone on the paired nested comparison (same patients / folds, 5 seeds) on top-30 cSS patients
   and AUC beyond the interval; otherwise LUMOS stays off. Run this comparison on the real clones (evaluation only) and report it.
Test: synthetic patches where cSS and vein differ ONLY in depth: the old input ~0.5, lumos-depth1 clearly higher.

=====================================================================================================================================
5. PART T - TRAINING AND COHORT ITEMS (spec: MESSAGE_FOR_CLAUDE_MAC_P2.3.md items 1-9, 11-15)
=====================================================================================================================================
Build them as specified, with these corrections from the second check:
- item 2 / lockbox: the lockbox (n = 120) may only be drawn from patients that have never been processed, labelled or used in ANY
  experiment (every exam touched by parts M / D / L, the 117 processed exams, all free-read and marked exams are development).
  Add a guard + test: the seal refuses a patient with any processed exam, any call, any mark, or any appearance in an audit result.
- item 8 reverses the P2.2 decision that put TE / field / slice / sequence into NOX: run the shortcut check first (acquisition alone
  predicting the patient's cSS status, patient-grouped AUC) and report it; remove them from NOX only if it is clearly above 0.5, else
  keep them and say so.
- item 12 (cycle report) must ALSO show the detector-loss table of part M1 for the exams of the cycle (by bucket, per lesion and per
  patient), so detector losses are visible every cycle, next to the model results.
- new rule in Model Center: a component may not be reported as "needs more data" unless its diagnosis (part L1-style checks: constant
  output, shuffled labels, over-fit, one-number baseline) has passed; otherwise it is reported as "not working - see diagnosis".
- everything else exactly as the P2.3 spec, with synthetic tests.

=====================================================================================================================================
6. ORDER
=====================================================================================================================================
1 merge P2.2c -> 2 start M1/M2 in the background on clones -> 3 part T items 1-4 (cohorts) -> 4 part T items 5-9, 11-13 -> 5 part L
code + synthetic tests -> 6 M3 gallery page + M4 -> 7 part D experiments on clones (background) -> 8 L1 + L6 on clones -> 9 part T
items 14-15 -> 10 full suite, build, report. If something blocks, commit what is safe behind an OFF switch, mark it BLOCKED with the
reason, continue. Never leave a failing suite: revert your own last change (new commit) instead.

=====================================================================================================================================
7. QUALITY BAR
=====================================================================================================================================
- Tests for every item (synthetic); off = byte-identical for every switch / runner; never skip or weaken a failing test; list
  pre-existing failures.
- After parts T, D and L: re-read your diff as a reviewer (leakage train / test / lockbox, weights, patient grouping, missing values,
  silent fallbacks) and fix what you find; record it.
- Any number you report says what it is computed on (exams, patients, lesions, which arm), with and without Study-027.
- If a finding in this job turns out wrong on the real data, say so plainly and do not build the fix for it.

=====================================================================================================================================
8. END
=====================================================================================================================================
- Full isolated suite (all runners) with pass / fail counts.
- Build from committed files: bash tools/build_percival_dev_app.sh ~/PERCIVAL_releases -> zip + _BUILD_INFO.txt + sha256. Do NOT install.
- Update HANDOVER.md; push the work branch.
- docs/training/FINAL_JOB_REPORT.md (pushed; study codes and counts only), plain language:
  1 summary (done / blocked / build ready?); 2 the part M loss table and what the lost lesions have in common; 3 part D results per
  experiment with the acceptance verdict; 4 part L diagnosis and the NOX vs NOX + LUMOS result; 5 every item of parts T / L / D -> done /
  partly / blocked / finding wrong, commit, tests; 6 findings verified true / wrong with evidence; 7 extra problems found (file:line,
  fixed or proposed); 8 tests and byte-identical proofs; 9 my decisions, one question each, in order: merge; install; review the lost-
  lesions gallery; which detector experiment to PIN; LUMOS on / off; seal the lockbox (n = 120); start cycle 1; 10 exactly what to click
  after installing.
- Then stop.
```
