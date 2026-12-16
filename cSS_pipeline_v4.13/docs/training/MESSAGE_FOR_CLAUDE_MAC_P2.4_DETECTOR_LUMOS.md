# Message for Claude Mac: P2.4 detector (ALBUS) and LUMOS repair (saved 2026-12-09, not sent yet)

> **SUPERSEDED 2026-12-09 by `FINAL_JOB_FOR_CLAUDE_MAC_2026-12-09.md`. Do not send this one.** A second check found real free-read loss
> data and the ridge3p experiment (0 marks recovered), which change the detector part.

Send this AFTER P2.3 (`MESSAGE_FOR_CLAUDE_MAC_P2.3.md`). It replaces P2.3 item 10 (LUMOS): if P2.3 is not finished yet, tell
Claude Mac to skip item 10 there and do part L here instead.

Background: the planning session's code reading of `origin/claude/percival-p2.2c` (line numbers below are from that branch; check
them against the current code first).

```text
P2.4 - ALBUS detector sensitivity and LUMOS repair. Owner decisions 2026-12-09, from a code reading of P2.2c in the planning
session. Start a new branch from the merged P2.3 commit. Read this whole message first, then VERIFY every finding below against the
current code and tell me which ones are true, which are wrong, and why, BEFORE you change anything. Stop after each part (0, D, L)
and report in plain language; wait for my approval.

WHY
- Only about 51% of the lesions I mark in a free read ever become ALBUS candidates. Nothing later (NOX, LUMOS, PERCIVAL) can rank a
  lesion that was never generated, so this is the ceiling of the whole system.
- LUMOS (image model) has an out-of-fold AUC of about 0.50: it learns nothing useful.

HARD RULES (in addition to CLAUDE.md / HANDOVER.md)
- scripts/detect_css.py is pinned by sha256. Every detector change is a NEW opt-in environment switch: with the switch OFF the
  output must be byte-identical to today (prove it with a test on the synthetic phantom). Each switch adds a suffix to
  DETECTOR_VERSION (like "+zonewm4") and is written to review/ID_manifest.json. Updating the pinned sha256 is a separate step that
  needs my explicit approval ("PIN DETECTOR P2.4"); do not do it on your own.
- Follow the FROZEN RULE SET comment in detect_css.py: no existing threshold is changed; new behaviour only behind switches.
- Detector switches may only ADD candidates (add-only). No switch may remove or change an object that the current detector shows.
- Do NOT run anything on real patient data yourself. Build the tools and the app buttons; I run the real-data measurements from the
  app, on disposable copies (the existing shadow / ALBUS re-detection machinery). No real-data training, no model promotion.
- Isolated tests only, synthetic data only. Never kill ports 8765-8773 / 8800 / 8830 / 8831. Explicit git add only. No reset /
  clean / rebase / force-push. Study codes only in logs and commits.

======================================================================================================================
PART 0 - Measure first (read-only tools; I run them)
======================================================================================================================
0.1 "Where ALBUS loses cSS" (percival_gui.albus_miss_report -> albus_redetect.fate_report) must report, over every study with marks
    AND over my free reads (free-read server marks), the counts per fate and per reason exactly as label_missed.why_not_generated
    gives them:
      shown / excluded (rule id) / dropped (gate id) /
      not generated: outside zone - skull-strip rim | outside zone - WM/deep label | outside zone - beyond pial band |
                     not dark enough | dark but no ridge response | no strong seed | generated but split/merged away.
    Show it as one table (counts and % of all marked lesions, patients and lesions), plus the same table split by the detector
    version / settings each exam was processed with (old production lists vs the current app defaults), because exams processed
    before P1/P2.1 used hard exclusion rules.
0.2 "Re-run on copies with current defaults": an owner button that re-detects the selected marked exams on disposable copies with the
    CURRENT app defaults (pipe_env()) and fills the same table, so old-list losses and current-detector losses are separated. The
    project's own lists are never overwritten.
0.3 Add to the table: for every not-generated mark, the measured values at the mark (min z, max ridge response, ridge percentile in
    that scan, distance to the brain-mask edge in mm, pial_sd range, and the in-plane vs through-plane extent of the mark), so we can
    see HOW far each lost lesion is from each threshold.
Tests on synthetic phantoms with planted lesions of each kind. STOP and report.

======================================================================================================================
PART D - Detector (ALBUS) opt-in add-only switches
======================================================================================================================
Findings from the code reading (verify each):
F-D1  The ridge (line) filter is 2-D, run slice by slice on axial slices (detect_css.py ~line 423: sato(If[:, :, k], ...)). cSS on
      surfaces roughly parallel to the axial plane (vertex / high convexity, orbital surface, tentorial surface) appears as a flat
      patch, not a line, in axial slices -> weak ridge response -> "dark but no ridge response". The 3-D seed source CSS_3D_SEEDS
      (line ~166) exists but is RECORD-ONLY; the union with the 2-D seeds was never implemented.
F-D2  The seed threshold is RELATIVE to each scan: strong seed needs ridge > 85th percentile of R over the search shell (line ~424,
      r_pct = 85 from run_css.sh), weak needs > 80th. Scans with many veins or much cSS raise the bar, so faint lesions in the most
      affected patients are lost ("no strong seed").
F-D3  The search zone excludes a 3 mm rim inside the brain-mask edge (RIM_MM = 3 from run_css.sh, line 82; zone = shell & ~rim,
      line ~393). The mask is the T1 labels + 5 mm (swi_mask_from_t1.py), so only ~2 mm of CSF beyond the label boundary is searched,
      while registration may be off by up to 1.5 mm. Convexity cSS blooming outward can fall into the rim
      ("outside zone - skull-strip rim").
F-D4  Generation gates G1 volume < 25 mm3, G2 slices, G3 elongation < 2.0 delete objects (lines ~893-919). CSS_SOFT_GATES=1
      (line ~161) already keeps them as the last candidates (tier 4) instead, but the app defaults (css_app.py PIPE_ENV, ~line 116)
      do not set it.
F-D5  CSS_ZONE_WM_MM=4 (search into WM) is already a default for new exams; exclusion rules other than E1-core / E16 are already
      soft (flag + rank lower) for new exams. So "excluded" losses should be small for newly processed exams.

Build (each its own switch, default OFF, add-only, byte-identical when OFF):
D1  CSS_SOFT_GATES=1 as a NEW APP DEFAULT for newly processed exams (it already exists in the detector). Rollback setting like the
    other P2.1 switches ("p24_soft_gates": false). Existing lists are never re-run.
D2  CSS_SEEDS_3D_UNION=1: candidates also start from the 3-D (orientation-free) seeds of CSS_3D_SEEDS. Implementation: 3-D seed
    components that touch NO existing object become NEW objects appended after the current ones (same zone, same darkness thresholds,
    same hysteresis); existing objects are untouched. They go through the same gates, features, rules and score_v4. Record
    seed_source = "2d" | "3d_only" on every row.
D3  CSS_SEED_ABS=1: a spot may also seed when its ridge response is above a FIXED floor (not only above the scan's percentile).
    Derive the floor from the synthetic phantom + the recorded R distribution so that on scans with few dark structures nothing
    changes; record the floor and how many seeds it added (manifest). Objects seeded only by the floor: seed_source = "abs_floor".
D4  CSS_RIM_MM=X (default unset = 3 mm as today): an add-only search of the band between X and 3 mm from the mask edge. Objects
    found only in that band are appended (seed_source = "rim_band"). The skull rules E15 / E17 stay soft, so skull-edge objects are
    flagged and ranked low, not shown first. Propose X = 1.5-2 mm and justify it with the phantom.
D5  Every new object carries its switch in seed_source and in the manifest; label_missed / fate report show "found by D2/D3/D4".

Evaluation harness (owner button "Compare detector switches on copies"):
- For a chosen set of development exams with my marks / free reads: run the current defaults and each switch alone and all together,
  on disposable copies, and report per switch:
    (a) known cSS lost: every candidate I called cSS, every protected cSS (check_known) and every currently shown object must still be
        shown - must be 0, otherwise the switch fails;
    (b) marked / free-read lesions now generated: lesion-level and patient-level, with the count per fate reason they came from;
    (c) extra candidates per exam (median, 90th percentile, max) and how many of them land in the top 30 of score_v4 and of the
        current PERCIVAL model;
    (d) cSS in the top 30 (patients and lesions, missed marks in the denominator) before vs after.
- Acceptance rule (written on screen before the run): (a) = 0, (b) up, (c) median extra candidates per exam <= 5 (I can change this
  limit before the run), (d) not worse. Development exams only, never lockbox exams.
Tests: synthetic phantom with planted (1) a flat vertex lesion parallel to the slices, (2) a faint line in a vein-rich slab,
(3) a lesion in the 2-3 mm rim band, (4) a small 1-slice focus; show which switch recovers each and that OFF = byte-identical.
STOP and report, with the table and the decision I need to make (which switches to make default).

======================================================================================================================
PART L - LUMOS (image model) diagnosis and repair  (replaces P2.3 item 10)
======================================================================================================================
Findings from the code reading (verify each):
F-L1  The input discards depth. surface_aligned_patch.py samples 24 x 12 x 8 mm (u along the object, v across, n = outward pial
      normal); cnn.patch_maps collapses the 8 mm along n into a minIP and a mean. Depth (on the cortex surface vs in the CSF vs diving
      into WM) is what separates cSS from veins, so LUMOS cannot see it.
F-L2  Every patch is centred on and aligned with its own candidate and normalised to the patch's own median, so every patch is "a
      dark line in the middle" and absolute darkness relative to normal cortex is lost.
F-L3  PixelLogistic block-averages to 7 x 5 (about 3.4 x 2.4 mm blocks, learners.py pool_maps ~line 234): a ~1 mm line is washed out.
F-L4  Penalty selection is inconsistent: PixelLogistic fits with class_weight="balanced" but fit_nested (ml_component.py ~112-131)
      chooses the penalty by UNWEIGHTED log loss on ~7% prevalence, and the grid is logspace(0, 4) (learners.py ~251) with nothing
      below 1. This rewards "predict low for everyone", not ranking.
F-L5  The labels channel (tissue / CSF along n) that surface_aligned_patch.py already stores is never used by LUMOS.
F-L6  Missed-mark positives (_lumos_marks / gather_marks -> _with_marks) use patches built from the drawn mark, not from a detector
      object: different centring and u-axis than candidate patches - a possible "drawn = cSS" shortcut even with the footprint blanked.
F-L7  meta.py ~441 falls back to image_kinds[-1] when selection fails (verify what this does in practice).

L1  Diagnosis first (no model change), on synthetic data in tests and as an owner button for real development data:
    - distribution of out-of-fold LUMOS logits (is it constant?), the chosen penalty per fold and whether it is at the grid edge,
      per-fold AUC, share of candidates with a valid patch, number of positives from candidates vs from marks;
    - sanity tests: over-fit a small set (train AUC near 1); shuffled labels -> ~0.5; one-number baselines (min z of the patch,
      darkness vs normal cortex) - if a one-number baseline beats LUMOS, the input / training is broken;
    - "marks-only" check: can LUMOS tell mark patches from candidate patches when both are labelled cSS? (shortcut test, F-L6).
    Report the diagnosis in plain language before changing anything.
L2  New input version "lumos-depth1" (new LUMOS_INPUT tag; old models keep their input; patch caches get a new key, old caches kept):
    keep the n axis - e.g. the v x n cross-section averaged along u and the u x n section averaged along v, plus the labels
    (tissue / CSF) and the signed distance to the pial surface along n; intensities normalised to the detector's local cortex
    reference (the same z as detect_css.py), not to the patch median. Footprint stays blanked. Document the shape.
L3  No 7 x 5 pooling for the new input: use the existing augmented seed ensemble (cnn_ensemble, cnn.augment). Keep PixelLogistic only
    as a baseline, and fix its selection: choose the penalty by patient-grouped AUC (or by log loss with the SAME weights as the fit),
    grid extended down to 1e-2; record when the choice is at the grid edge.
L4  Missed-mark positives: use the patch of the ALBUS re-detected object (albus_redetect, confirmed by me) instead of the drawn mark;
    unconfirmed marks do not enter LUMOS.
L5  Fix the fallback (F-L7): when selection fails, LUMOS is OFF for that model (recorded), never silently the last kind.
L6  Re-admission rule: LUMOS goes back into PERCIVAL only if NOX + LUMOS beats NOX alone on the paired nested comparison (same
    patients, same folds, 5 seeds) on top-30 cSS patients and AUC, beyond the interval. Otherwise it stays off and the report says so.
    The Model Center shows this comparison.
Tests: synthetic patches where cSS and vein differ ONLY in depth (cSS on the surface, vein 2-3 mm out in the CSF): the old input must
fail (~0.5) and lumos-depth1 must succeed - this proves F-L1 and the fix. Plus the shuffled-label and over-fit tests.
STOP and report.

REPORT FORMAT at each stop: what you verified (true / wrong per finding), what you built, test results, and the exact decisions you
need from me. Plain language.
```
