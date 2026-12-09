# HANDOVER - resume here (Percival / cSS pipeline)

Last updated: 2026-12-09 (FINAL JOB on branch claude/percival-final, section 5f; NOT merged).
Read this first, then CLAUDE.md (project science + history). Do not trust older handover notes over the code
(docs/handover_claude/ and the Gemini handover overstate features - verify in code).

## 1. Where the work lives
- Working folder: `~/percival_code_only` (git worktree; package root `cSS_pipeline_v4.13/`). Work and commit HERE.
- Branches: main/default on GitHub = `claude/css-detection-audit-2esnbb`; working branch here = `claude/phase0-safety`.
  Both point to the same commit after the 2026-11-25 fast-forward. After every commit push BOTH:
  `git push origin claude/phase0-safety && git push origin HEAD:refs/heads/claude/css-detection-audit-2esnbb`
  (fast-forward only - if main moved, stop and ask; never force-push).
- Remote: github.com/YourFavLittyGeek/cSS. Release tag: `percival-v5.25-dev-20261125`.
- `~/Projects/cSS` = another worktree with main checked out at an OLD commit (7936c16) - not touched, the user may
  ask to update it (`git -C ~/Projects/cSS merge --ff-only`). `~/Projects/cSS-unified-score-ml` shares the worktree
  metadata with this folder - NEVER modify that folder.

## 2. Hard rules (from the user, still in force)
- Never kill the user's reviewer sessions (ports 8765-8773) or the app (8800 production, 8830 dev, 8831 demo).
- Tests ONLY isolated: `~/miniforge3/envs/css/bin/python tests/run_isolated_suite.py` (temp HOME / CSS_BASE /
  volumes root, write-refusing guard). Never run app tests against the live project. If the live app is running
  while the suite runs, "live fingerprints changed" can appear from the APP's own writes - rerun with the app closed.
- Stage files by explicit name; never `git add -A`. Never commit `.claude/`, `docs/handover_claude/`,
  `docs/engineering/PHASE1_TRANSFER_ENGINE_PLAN.md`, `docs/engineering/PHASE3A_GROUND_TRUTH_PLAN.md`.
- No reset / clean / rebase / force-push. No real-data training, no manufactured labels, no model promotion.
- Privacy: study codes only, never MRN / names / accession in commits, logs or external requests.
- Confirm before destructive actions; prefer move-to-Trash over delete; check `pgrep -fl "ditto|rsync|css_app"`
  before moving the user's folders (a folder was once moved mid-backup).
- The user writes quickly with typos; answer in plain language, short, with numbered steps; they want permanent
  fixes inside the app (no Terminal steps for them).

## 3. User's machine / data (as of 2026-11-25)
- Mac M3 Pro 36 GB, FreeSurfer 8.2.0 at /Applications/freesurfer/8.2.0, licence ~/Downloads/license.txt,
  conda env `css` (~/miniforge3/envs/css), dcm2niix /opt/homebrew/bin/dcm2niix. ~66 GB free on the Mac.
- External drive `/Volumes/Percival` (exFAT): `PERCIVAL_VAULT` (empty vault, created by the app), source data
  folders `AI Training cSS`, `AI Training CAA`, `Dicom` (never touch), `Percival_Import_Template.xlsx`.
- Dev app project: `~/Percival_project` (fresh, no studies; its setup state is reverted to first launch by the
  0cb269d fix on next start). Demo: `~/Percival_demo` (synthetic SYN001-006, reviewer may run on 8765).
- In the Trash (user may empty): previous session project, `~/Percival_project_old_20261124`, the three drive
  backups (old identifiers purged at the user's request). `~/css_project`, `~/Percival_V1_unused_setup` remain.
- User has 70 unique-patient MRIs to import; plan: test fraction 0.25, finalized studies only, auto-cycles OFF.

## 4. Build / release
- App zip: `bash tools/build_percival_dev_app.sh ~/PERCIVAL_releases` (committed files only) ->
  `Percival_v5.25-dev_<sha>.zip` + `_BUILD_INFO.txt`. Current: `Percival_v5.25-dev_773e08b.zip` (calibration never reverses the order - user's v001 was inverted, test AUC 0.09 vs ALBUS 0.92; progress card stages; split 'mix' chosen by the user 2026-11-26: early-warning test group (current 10 test patients) -> new patients to development (~150) -> ONE fresh consecutive sealed test cohort 30+30 -> opened once; System > Locked test group; sha256 dae483ff7350caa76d0b829a82427cb7ccaf1e86e5685dfe519bdadc069f1326). Not done yet: per-cohort (early vs fresh) test metrics in Model Center. Before: `Percival_v5.25-dev_740cf5a.zip` (no page rebuild while training: card + button update in place; sha256 8a25ae434a5bcc891eaf56b60049d27d0ec538866969feb8bfb9998df02e64de). Also seen, not fixed: launcher.log ai_backfill thread FileNotFoundError on app_data/patients.json.tmp (jsave uses one shared .tmp name; two threads saving at once). Before: `Percival_v5.25-dev_817fefc.zip` (training progress card + locked "Training…" button; LUMOS slice limit 3.0 mm - a new milestone + retrain needed; sha256 99693f4b2aafdd849f650bba95a5e0f7adc685958d1d53a166adbba4cb187bf2). Known pre-existing: tests/check_app_image_ml.py 'existing inputs byte-identical' fails (also at 8714efc): the app writes review/SYN00x_score_ai.json into the synthetic project - not investigated yet. Before: `Percival_v5.25-dev_8714efc.zip` (balanced test group; sha256 72027c747993b9c701a368716cf406db4e98b76f5a06964dccf34b7a3dce3eed). Before: `Percival_v5.25-dev_9e0ae13.zip` (audit fixes: grade-0 repair, bands, one AI opinion; sha256 79b90a138d25d6f81206537cd1b942501271762450cbfffa1fa9c5c44ea9e53b). Before: `Percival_v5.25-dev_b543b6a.zip` (missed-cSS loop steps 1-4 + second look + Save fix; sha256 96a3c829c110e67eeb64774ef05c6101e8457abe4dfbf7eed68b653fb5b36671). Before: `Percival_v5.25-dev_6dda504.zip` (LUMOS learns from missed marks; sha256 8bd20cfe7706871085b7add4b28cfc50827150913ee10ba8f58fe5b1c284d803). Before: `Percival_v5.25-dev_01e95bc.zip`
  (sha256 d3ba09edbb66fd10520bd809c779832c5044bd06cb060696b910290348236e6c).
  NEWER: `Percival_v5.25-dev_1a0bbcc.zip` (sha256 4418b70780927a230cafb0242f87efcb753ba3deb8bffd3f88ede0e58e24f13a; incl. audit items 1-8) -
  not yet installed by the user at the time of writing.
- Install for the user: quit app, unzip, drag "Percival Dev.app" to Applications (Replace), open, "Use Percival_project".
- Launcher: app/mac_percival/launcher.sh (project path in ~/Library/Application Support/Percival Dev/project_path,
  exports CSS_BASE and PERCIVAL_APP_BUNDLE). Server: app/css_app.py (ThreadingHTTPServer, pywebview window).

## 5. What the last sessions changed (commits on top of the Stage 1-9 mission)
- ace3bfc: Data Vault (<drive>/PERCIVAL_VAULT) created automatically (setup save/finish, start-up, every 30 s);
  FreeSurfer found automatically (setup_gui.find_freesurfer, PERCIVAL_FS_SEARCH in tests).
- 88effaf: setup Finish + Import run as background jobs (app/progress_jobs.py, GET /api/job?id=, app/progress_view.js
  window: bar, step k/N, label, elapsed, remaining, "Continue in background" pill, notification centre). Root cause
  of the "frozen after Finish": nav gate used window.SETUP_LIFECYCLE that was never refreshed. Step 6 readiness runs
  missing checks live (_setup_fill_checks); BLOCKED -> 🔒 LOCKED with "Why locked". Failed import removes its copies.
  New project folder chosen in setup -> automatic restart (/api/setup/restart).
- 57c4a58: app/source_cleanup.py - temporary DICOM copies (app_data/import_src/<key>, raw/<key>/<MOD>/_dicom,
  staging) deleted after VERIFIED completion (Settings > Mac storage: after_processing default / keep_days / keep);
  re-runs reuse raw/*.nii.gz. Import space check (15 GB reserve), no new run below 20 GB free (CUR["disk_wait"]).
  "Delete files" for failed/stopped studies (opens Remove/Purge dialog).
- 0cb269d: setup wizard skipped on new projects because the empty vault skeleton / empty pensieve.db counted as an
  existing installation - now only real content counts; wrongly auto-completed empty projects revert once.
- Tests: tests/test_progress_and_setup_finish.py (19), tests/test_setup_autofix.py (9). Isolated suite 461 / 0 fail.

## 5b. Session 2026-11-25 afternoon (user's requests: Transfer Center, Pensieve, viewer timer, retry / methods)
- a882c10 Transfer Center: worker pool kept the Vault path of its start (empty) -> "not connected"; set_vault() now follows
  SET. exFAT (user's drive) archived with a GUARDED commit (locked check-then-rename, never overwrites; CSS_EXFAT_STRICT=1 =
  old refusal). Live copy progress + "On this Mac" card. Sidebar / Transfer Center label "Pensieve" (LABELS ONLY - the user
  asked not to rename internals: the existing PENSIEVE memory index keeps its name).
- dc2e9b6 Reviewer: after the final save -> next patient immediately / after N typed seconds / manual (keys autopt/autosec).
- 829126b app/pensieve_move.py: after the final review (+5 min) the study's processed files (raw/<code>/, data/, synthseg/,
  work/, logs/ <code>_*, subjects/<code>/) go to <Pensieve>/studies/<code>/<version>/ (journaled job, SHA-256 read-back,
  only verified files deleted on the Mac); review/ copied AND kept; marker review/<code>_pensieve.json. Restore on open in
  the reviewer and before a re-run (missing files only, verified). User-approved narrow exception to the Phase 0 raw/data
  protection (RestorePolicy). Settings card "Pensieve · after the review" (move default / copy / off, wait N min).
  Studies reviewed BEFORE the first start of this build never move by themselves (SET pensieve_since; button in Settings).
  Anything that reads images of a moved study other than the reviewer / a re-run (training feature extraction, exports
  of images) needs the study brought back first - not yet automatic.
- 06ad66d app/pathway_rules.py (requirements, ✓/✗/○/🚫 in every method list, Retry with method choice for every failure,
  T1-mismatch rule -> SWI-only), prep_anat.sh honours a chosen method over an old recon, cohort.py skips 1-slice localizers.
  Study-026 was processed on a 1-slice localizer (512x512x1) - its results are invalid: re-import / re-run it after install.
- docs/engineering/PATHWAY_REQUIREMENTS.md (sources). Isolated suite 499 / 0.

- Evening: reviewer 6x faster + next study preloaded; Pensieve move crash-safe (marker 'deleting' before deletes), never
  moves a study in use; drive auto-mount + Mount button (drive_mount.py). Full audit + plan of the remaining file-management
  problems: docs/engineering/FILE_MANAGEMENT_AUDIT_2026-11-25.md (items 1-8 DONE on the user's go; 9-10 open). Since ~12:06 the live app has moved
  Study-039..046 to Pensieve after their final reviews (verified, as designed).

- Late evening: ca4bcc2 role change rebuilds the effective calls (review/ID_calls.csv was empty for every study read before
  the user became expert at 14:04; their own calls files were always complete - audit of 35 studies: calls file = events =
  review log). Audit items 9-10 done (checked_copy.py for import copy + Vault backup; low-space offer + "Free Mac space").
  Reviewer shows name · MRN / accession bottom right under the reviewer name (Standard, vault readable; asked live from the
  app via /api/viewer_ident, CSS_APP_PORT); Incognito / locked = study code; snapshots never carry identifiers (top-left
  uses the code too). Training state for the user: expert role set; local learning switch still off; test group (split v001,
  20 %, 9 patients) can reach at most 4 cSS-positive with the current patients - more import needed (user's decision on a
  25 % split version).
- The user ran an OLD reviewer (port 8767, started 11:04) next to the current one: never kill it; ask them to close the tab.

- Night 2026-11-25 (user decisions): 7291abc Review menu (all not yet reviewed / choose cohorts checklist), viewer identity line
  never shows the previous patient + red bar in reviewer windows started before an update (the user's "MRN does not change" was
  most likely such an old window - 3 were open; app answers were verified correct per study, hashed). 3afe20e ARCHITECTURE:
  ALBUS -> NOX + LUMOS -> PERCIVAL (only combiner); Unified + Fusion components REMOVED; NOX = 30 measurements
  (docs/percival_app/NOX_FEATURES.md); model["modules"] = per-module loop (NOX / LUMOS adopted only when improved);
  learning gather brings Pensieve studies back (ensure_local hook) and caches inputs (percival/cache v5). Hidden prototype
  screens (Training, uScore scorer, Stage-1, Image ML prototype) still use old names - hidden, not part of the architecture.
  Isolated checks: run old check_*.py through a wrapper that calls tests/_isolation.activate() first (they do not isolate
  themselves); check_percival / _learning / image_ml_integration / adversarial_leakage / trace_candidate pass.

- 01e95bc missed-cSS marks: NONE of the user's marks was ever saved (page sent the plane index, server wants the name; plus drafts
  dropped silently). Fixed + regression test. The user must re-mark missed cSS in the studies where they drew them (they are lost).
- LUMOS learns from the missed-cSS marks (user decision): uengine/imaging/patches.extract_marks (same surface-aligned extractor;
  object = dark voxels INSIDE the drawing - detector dark map work/ID_dark.nii.gz first, else < -3 robust SD of the local brain;
  growing beyond the drawing leaked into veins on the phantom); percival_gui _mark_maps / gather_marks / _lumos_marks (eligible
  expert, development partition, not on a shown candidate), cache v6 (missed csv in the key); meta.component_oof compares LUMOS
  with / without the marks on the same folds and uses them only when the candidate log loss is not worse (decision in
  model.data.lumos_missed_marks + modules.LUMOS); training folds only, never held-out / test patients; nested gets the decision.
  docs/percival_app/LUMOS_MISSED_MARKS.md, tests/test_lumos_missed_marks.py.
- LUMOS second look (built, INACTIVE until >= 50 marks / 10 patients / 70 % held-out marks recognised): second_look.py, app
  PG.second_look (background scan, percival/second_look/ID.json+npz), css_app /api/second_look (blind-gated), reviewer card +
  /api/lumos_reject (expert rejects = LUMOS 'not cSS' examples), Model Center line. Also fixed: marks with a plane NAME did not
  draw / 'go to' in the viewer. tests/test_lumos_second_look.py. User started re-marking (026: 2, 027: 1 saved OK).
- Steps 1-4 (2026-11-26): ALBUS re-detection of marks (app/albus_redetect.py + scripts/albus_measure.py: PINNED detector executed with
  forced objects in memory on a disposable APFS-clone copy; detect_css.py NOT changed), reviewer confirms ALBUS's orange outline
  (/api/albus_marks, /api/albus_confirm, review/ID_missed_confirm_by_*.csv), NOX learns from confirmed objects (origin AUC <= 0.75 +
  paired no-harm rule meta.no_harm, also for LUMOS), PERCIVAL scores marks without ALBUS (meta.NoAlbus; test.missed_lesions separate), Model
  Center "Where ALBUS loses cSS" (fate_report). Viewer: Save button fixed (onclick took the event), pen clipped to the image.
  tests/test_albus_redetect.py (phantom end-to-end: project untouched). NOTE: detect_css.py fails on uengine synthetic_images studies
  (NameError _dil at line 647) - pre-existing, not touched; phantom_v4 studies run.
- 2026-11-26 audit (docs/AUDIT_pipeline_2026-11-26.md, from branch claude/pensive-brahmagupta-09dlhu) VERIFIED first
  (docs/AUDIT_pipeline_2026-11-26_VERIFICATION.md). Found + fixed a bigger bug: final save rebuilt the effective calls before the review
  counted as complete -> 13 patients showed grade 0 in Results / cSS_results.xlsx (startup repair rebuilds + re-scores, Pensieve studies
  brought back). Also: grade from the model's bands (total / total_upper, needs_review), one AI opinion (PERCIVAL, rule meter fallback),
  legacy albus.py bugs. vault.py / pensieve.py are LIVE - do not delete (audit A4 was wrong there).
- Balanced locked test group (PERCIVAL > System > Locked test group; split.balance, new split version, hash order, never trained-on
  patients, >= 8 dev per class) + test patients with expert missed marks count 'with cSS' (train_cycle test_css_patients). User's
  project: 9 test = 5 with cSS (incl. 040 via marks) + 4 without -> balance adds 1 without cSS. User trains in batches of 50.

## 5c. Session 2026-11-28: audit (2026-11-27) + post-audit implementation
- Audit (read-only): ~/PERCIVAL_audit_2026-11-27/ (00 summary + 7 documents; outside the repo). Implementation reports (committed):
  docs/implementation_2026-11-28/ (IMPLEMENTATION_REPORT = tracking table of every finding, SCIENTIFIC_VALIDATION_REPORT, ARCHITECTURE_REPORT,
  TRAINING_READINESS_REPORT).
- v001 root cause (reproduced on the cached scores): the meta level re-split the OOF table into new random folds and pooled five fold models
  (per-fold slopes all > 0, pooled AUC 0.508, random predictor 0.42); 773e08b's clamp only hid it. Now uengine/percival/validation.py:
  stratified patient folds SHARED by components and meta level, fold-stratified AUC, paired-bootstrap model choice (simplest only within one
  PAIRED SE) + 'informative' flag, within-fold calibration (one intercept per fold, common slope), like-for-like acceptance (ALBUS on the same
  candidates), patient- and lesion-level test metrics; nested uses the same. Every test consultation uses the milestone (M1 is used by v001).
- Training gate: readiness() stages BLOCK train_async (override CSS_TRAIN_GATE=off only when every study is synthetic - tests).
- app/safe_json.py: jload/jsave never replace an unreadable patients.json/settings.json (backup, preserved original in app_data/corrupt/,
  blocked writes, banner). app/keystore.py + identity.py: vault encrypted at rest (AES-256-GCM, device key in the macOS login Keychain;
  tests use a file store in the temp HOME); the plaintext private/identity_vault.json is migrated at the next app start (round-trip verified,
  moved to the Trash); recovery key via identity vault op recovery_key (typed SHOW RECOVERY KEY).
- Missed marks: pen fate from the enclosed area (reviewer) and recomputed from current detector outputs (patches.mark_fate_now); marks grown
  through the slices inside the drawn footprint (patches.mark_prism, +-12 mm); gather cache v7, albus-redetect 1.1 (rebuilt once).
- ALBUS outline refinement uengine/imaging/refine.py (score_css grading rule for every candidate) -> reviewer dashed cyan extent
  (/api/labels?kind=extent; menu 'Show the full extent'); extent_* measures to SHADOW only; seg_metrics.py (no expert masks yet).
- File Manager buttons wired (delete -> Trash, typed TRASH); Settings placeholders/fake values replaced; SHADOW gets real rows
  (components.shadow); uScore prototype notices only with prototypes on.
- Detector (detect_css.py) NOT changed: its audit items wait for an ALBUS version with a non-inferiority comparison.
- 68dedbe Stage 1a (user approved): reviewer outline = full extent ("one unit"), ridge core dotted inside; outline rating OK / too small /
  too large / wrong -> review/ID_outline_by_<reviewer>.jsonl (never a call); PERCIVAL > ALBUS "Outline quality" card. Zip
  Percival_v5.25-dev_68dedbe.zip (sha256 b66e0d272ad25d43e07532d337fa7c365744c40445b84f87cdf99756dd5b901a). NEXT (not built): Stage 1b
  hand-correction of the outline (reference masks for Dice/HD95); Stage 2 NOX/LUMOS on the extent (paired comparison, after ~20 rated
  studies); Stage 3 grading by extent vs expert grades.
- Stage 1a in 3-D + Stage 1b (user chose "both, 3-D first", 2026-11-28): 3-D card = full extent cyan (struct3d 'extent' layer), core yellow dots
  inside, shape measures unchanged; 3-D analysis (morph3d obj=extent default, obj=core switch, 'Ridge core inside' layer; check_morph3d_api
  pinned to obj=core, PH6 extent readings printed: cSS stay sheet, vein #9 sheet 0.35 -> 0.44). Stage 1b reviewer "✎ Correct the outline"
  (Candidate menu too): brush on the shown slice (drag add, Alt-drag / E erase, , . brush, Enter save, Esc discard, moving on saves), starts
  from the saved reference else the shown outline; POST/GET /api/refmask (write / redacted) -> review/ID_refmask_by_<rev>.nii.gz (native SWI
  grid, value = cand id) + .jsonl log with vs_extent / vs_core (seg_metrics: Dice, HD95 ...); never a call. PERCIVAL > ALBUS outline card:
  "Against your corrected outlines" (reference_agreement: medians/IQR, extent-vs-core paired count). Tests test_stage1b_refmask (5),
  test_stage1a_extent Test3D (3); headless-Chrome CDP check of the editor (no JS errors). Commit 3292459, zip Percival_v5.25-dev_3292459.zip
  (sha256 1c7e9d4d99de14ce0f6e219100c54e6bdb639c0c0a5c49589fd5f1074ab958ad), suite 637 / 0 (7 skipped). b351481: the panel button sat ~1600 px down (user could not find it) -> pen icon in the left tool strip;
  zip Percival_v5.25-dev_b351481.zip (sha256 196b464a9909d6bbab6b9f15d24ed7789c45fb6b9e76a3ea63712282dfe507ca). Not yet built: Stage 2 / 3.
- 0283000 (user requests): CORE fixed-weight baseline + Shadow Lab demo REMOVED (module, routes, setting, GUI); training card
  "Training complete" + finish time + last cycle after restart; red "Emergency eject" button in the sidebar
  (/api/storage/emergency_eject: hold new drive work, pause all transfers at a safe boundary, unmount). Zip
  Percival_v5.25-dev_0283000.zip (sha256 125c3815aea3743e18869e9e74da90161305b4e1782fa69e93498c86d5b0a441). Suite 625 / 0 (Mac restarted,
  drive OK). User's v002 (validation 2.0): informative, dev fold AUC 0.88, nested 0.83, test candidate AUC 0.96 vs ALBUS 0.87; not
  accepted (test calibration slope 2.31); patient-level AUC 0.52 (8 vs 6 patients, unreliable). Pending user decision: extent outline as
  the "one unit" (plan: stage 1 display + 'outline OK' rating keeping the core fingerprint; stage 2 NOX/LUMOS on the extent via paired
  comparison; stage 3 grading by extent vs expert grades). Never overwrite candidates.nii.gz (calls re-attach by core volume).
- Zip: Percival_v5.25-dev_53e106b.zip (sha256 489ff40552891dc84d6ba8c7260b8b1d0f3e8c53ff379d5f3332bd4176370be6), not yet installed.
- 2026-11-28 ~01:00: the external drive's /Volumes/Percival/PERCIVAL_VAULT stopped answering (lstat hangs in the kernel; lsof hung; the
  user's app on 8830 was stuck in it). Drive-bound test files were NOT verified (list in IMPLEMENTATION_REPORT §5) - re-run the isolated
  suite after the drive is reconnected / the Mac restarted.

## 5d. Session 2026-11-29: GUI redesign (Phase 1 approved, Phase 2 started)
- Phase 1 (read-only): ~/PERCIVAL_GUI_REDESIGN_PHASE1/ (outside the repo) - current-state screenshots (sandbox copy of the synthetic demo,
  ports 8857/8858), "Obsidian & Parchment" design system, 16 mockups x 2 themes, navigation, recommendations. User approved the
  "Premium Scientific Workstation Design Standard" (density BALANCED, identity PREMIUM). Phase 2 order: P0 bugs, P1 tokens, P2 MRI workstation
  (Primary Review / Four-Candidate Comparison / Detailed Analysis modes, resizable viewports, independent overlay controls), P3 navigation +
  command palette, P4 Data Vault merge, P5 dashboard, P6-P9 (see 08_FINAL_RECOMMENDATIONS/FINAL_RECOMMENDATIONS.md).
- 4e14e58 P0 + P1: File Manager "undefined GB Free" and PERCIVAL > Data Vault "0 GB" (display field names; storage logic untouched), "clinical"
  wording in setup; Obsidian & Parchment tokens in css_app.html + review_web.html (identity layer at the end of the stylesheet, no rule removed;
  reviewer blue theme unchanged). Suite 637 / 0. Zip Percival_v5.25-dev_4e14e58.zip (sha256 369cdd241fd63eff8c7245a84405a8d3ce34724dd5504e48c37489bcc36a6f98).
- 2026-11-29 night: UI/UX Pro Max audit (analysis only) ~/PERCIVAL_GUI_REDESIGN_PHASE1/10_UIUX_PRO_MAX_AUDIT/ (24 ranked problems, roadmap R0-R7).
  b770f67 R0-R2 (user "go ahead"): Settings shows app build from scripts/BUILD (VERSION = pipeline stamp, unchanged); components "in use" +
  "learned part untrained"; NA() "-"+reason for absent storage measurements; reviewer: "Your call" first, AI outlines dashed / expert solid
  (legend switch), overlay legend = per-layer toggles, missed-cSS marks magenta, 3-D canvas collapsed in blind read, muted corner text;
  score card: "ALBUS rule meter" raw value without a model, "not a probability" line, neutral bands slate/amber/coral. Suite 637/0, isolation
  PASS. Zip Percival_v5.25-dev_b770f67.zip (sha256 288866401be09a1052ea9d80e2a7156972429f8904a018c924b0878c9c0edbfe).
  Open for the user: expert cSS call chips still green (CALLCOL); tracked scripts/BUILD is old (build rewrites it). Next: R3 themed dialogs.
- 2026-11-30: user preferred the Phase 1 mockups -> "Shell, then Workstation" (two builds). d053964 shell (sidebar groups with direct
  PERCIVAL-tab entries, crest/build line, project chip, breadcrumb title, Cmd/Ctrl+K palette, balanced density; every nav button keeps data-v;
  Dashboard nav item waits for the Dashboard step) - zip Percival_v5.25-dev_d053964.zip (sha256 0c5625b2f939428cb74a352c21f207fb2c2707cdcf30d0a05b25f56f6d12f5f0).
  defaab1 workstation (1+2 layout default for readers without a saved layout, menu in a one-row top bar, tabs Candidate/Candidates/Study calls,
  thumbnail film strip, compact text in narrow panes) - zip Percival_v5.25-dev_defaab1.zip (sha256 c66633f5160a381562af2ca13e1f38979c68581cb5c69e3392aab10d9c3a4aa1).
  Suite 637/0 both. Note: in the blind read the page uses blinded candidate ids; the server maps them (events blind_ids) - not a bug.
- 2026-11-30 later: e1ffb1a Settings to mockup; 280aede Dashboard start screen (app/dashboard_view.js, read-only), ONE Percival nav entry with a
  tab bar between separate screens (new Nox / Lumos screens = their architecture card), sidebar v2 (original app icon, no scrolling, footer row with
  icon-only red Emergency eject + Quit icon), reviewer cSS calls coral (CALLCOL), Study Manager facets. Zip Percival_v5.25-dev_280aede.zip
  (sha256 fe9554a5c6f05579ab0b7105369200e3d2fe768f25125ed76fd3b30cc9b7d120). Not yet to mockup: Import stepper, Data Vault merge (File Manager +
  Transfer Center), Setup wizard, Anatomy QC / Processing pages, Study sheet tabs (Activity / Provenance).
- 999844f (user "go ahead with all"): Data Vault screen (app/vault_view.js: Overview / Files = File Manager / Transfers = Transfer Center; old
  files/transfer links redirect; their nav buttons hidden, not removed), Import stepper (from the wizard's step cards), study sheet Activity +
  Provenance (= former Technical), Setup + Processing styling. Zip Percival_v5.25-dev_999844f.zip (sha256 92387192dddc7521c9a707aa5dc62147b77da6ad3d0a80e3abd497069922cb15).
  Every Phase 1 mockup screen is now in the app. Still open from the audit: R3 themed dialogs (107 native confirm/prompt/alert), emoji -> SVG,
  inline-style / font-size clean-up, ARIA labels; candidate-label overlap in narrow reviewer panes.
- ee1bd97 FINAL GUI build (user "finish all"): themed uiConfirm/uiPrompt/uiAlert (101/104 native dialogs converted, parser-guided; 3 sync ones
  native; transfer_view falls back to native confirm for its Node harness), colour emoji -> CSS line icons (<i class=ei-NAME>), 11 px text floor,
  aria-labels on icon-only buttons, short candidate labels in narrow reviewer panes. Suite 637/637 isolation PASS. Zip Percival_v5.25-dev_ee1bd97.zip
  (sha256 62753bd46570f646f86fc82490f15bf91ebc960752d2005defbdccc21fa5d637). Redesign roadmap complete (Phase 1 mockups + UI/UX Pro Max audit items).
- User decisions 2026-11-29: Dashboard = start screen; drive folder labelled "Pensieve store" (labels only).
- User decision: Emergency eject STAYS visible in the sidebar ("easier quick closing"). Still open: Dashboard as start screen; "Pensieve store"
  label for the drive folder.

## 5e. Session 2026-11-30: Stage 2 - LUMOS on the full extent (user: "the newer outline after segmentation is much better, make it the default")
- 623ded8: LUMOS trains on the core and the extent patches (same folds). The extent is used unless the paired log loss is worse by more than 1
  bootstrap SE, or fewer than 20 extent patches exist. The choice is stored in the model and used at scoring (no core fallback). Nested CV
  repeats it. Gather cache v8 (_maps_ext). Lumos card in Percival. docs/percival_app/STAGE2_EXTENT_OUTLINE.md, tests/test_stage2_extent_outline.py.
  Extent availability counts real maps_ext only: the outline_rows fallback once caused extra LUMOS runs in test_lumos_missed_marks.
  Suite 645/645, isolation PASS. Zip Percival_v5.25-dev_623ded8.zip (sha256 bf0022def705a1cef051c5991b1cf91ac3f8f341cc195badc7df405355820d22).
- Still learning on the core: NOX (approved feature set; extent measures only via a SHADOW hypothesis + approval). Not built: Stage 3 grading comparison.
- Cost: LUMOS trains twice per fold, so training cycles take longer.
- 3f88a96 (2026-12-01): Shadow Lab "Propose as NOX hypotheses" for the extent measures (registration only). gather() reads an approved
  extent_* NOX measure from the current extent; before this it would have been all-missing. score_css --outline extent --tag (tagged only).
  Tagged scores no longer overwrite the reader's css_mask. compare_outline_grades.py compares core vs extent grading with the expert grades;
  locked test excluded. Suite 651/651. Zip Percival_v5.25-dev_3f88a96.zip
  (sha256 097cabfc839158a1fc97d2708fa7f058aa598cca47fe9edd3c9ea3e01240f4f8).
  Open: run compare_outline_grades on the expert-graded cohort; the user decides whether grading moves to the extent.
- b8afcd2 (2026-12-01, user's framework): NOX 37-measurement incremental value validation (docs/percival_app/NOX37_VALIDATION.md).
  Models A / B / A_nl / C / D_* on the same nested patient folds, Holm-corrected paired bootstrap, measurement robustness, acceptance rules,
  immutable runs in percival/experiments + Pensieve experiments table, adoption only after a pass on real data + a named approval. A Shadow
  Lab NOX hypothesis needs a framework pass before approval. Gather cache v9. Suite 667/667. Zip Percival_v5.25-dev_b8afcd2.zip
  (sha256 aac26eb6d79ba5940f7bb4412ba5df7a3409e2e350b72389a3abd68c9175069a). No benefit claimed: needs a run on enough real expert-labelled studies.
- 2026-12-01: NOX 37 framework frozen as tag nox37-experimental-baseline (b8afcd2). b2cd6c2: read-only segmentation geometry audit
  (tools/segmentation_geometry_audit.py, docs/percival_app/SEGMENTATION_GEOMETRY_AUDIT.md, raw results ~/PERCIVAL_SEGMENTATION_AUDIT).
  Findings: no documented basis for 5 mm; the cap stops growth in ~half of all candidates; the expert outlines are anchored (15/20 edited
  from the extent); measures: mm3 / thickness reliable, growth_ratio not, cap_frac = QC, slices resolution-dependent. WAITING for the
  user's approval of the decisions listed at the end of the audit; nothing in the pipeline was changed.
- f0081f2 (2026-12-01): independent outline study (docs/percival_app/OUTLINE_STUDY.md): two blinded readers, prespecified sample and repeat
  subset, write-once versions with full provenance, a separate --outline-study reviewer server (only study routes; synchronized 3 planes);
  reference experiment (fixed / geodesic / thickness / knee vs readers); NOX experimental spec 2.0 (cc_mm, growth_ratio removed, cap_frac =
  QC stratum; 1.0 frozen); Pensieve experiments index covers audits (audit preserved in ~/Percival_project/percival/experiments). Sample size:
  ~114 lesions/class (~38 patients) under the audit assumptions, so 60 + 60 is a feasibility target. WAITING for approval:
  docs/percival_app/DESIGN_3D_LESION_TRACKING.md (3 equal planes, synchronized 4-view reviewer). Zip Percival_v5.25-dev_f0081f2.zip
  (sha256 78fc06bcf0e27eeead8b84e72119e254fe1b63c17adff5c66176162ed9df1307). Pitfall: macOS find has no -newermt "-N minutes"; use -mmin.
- 15e4635 FINAL BUILD (2026-12-01, user "go ahead automatically till the final build"): research 3-D tracker albus-track3d/0.1 (three equal
  planes, docs/percival_app/DESIGN_3D_LESION_TRACKING.md section 9) + synchronized four-view reviewer /review4 (button "Synchronized 3-D
  review"). Synthetic: Dice 0.86 vs core 0.65, equivariance 1.00. Real (anchored outlines only): 0.34 vs core 0.23. OPEN calibration (on
  the independent outlines, not the anchored ones): flags fire on 19/20 real candidates, orientation weighting, oblique resampling cost.
  Suite 687 / 0 failures / 4 skipped; isolation flag from other apps (Obsidian socket, .claude.json). Zip Percival_v5.25-dev_15e4635.zip
  (sha256 e5aee49d18a3f4aec6d4895c46a5a546b52c20acc45f27023fec87a50c457e73). Validation outputs: ~/PERCIVAL_TRACK3D_VALIDATION.
- fbe6602 (2026-12-01): memory-aware processing scheduler (measured macOS footprint incl. compressed, learned peaks per pathway in
  app_data/mem_profile.json, admission by predicted peaks; large studies run alone; the reason is shown). Real case: SynthSeg on the axial SE
  T1s of Study-092/093/094 needed 13-21.5 GB each; RSS showed ~12 GB. Zip Percival_v5.25-dev_fbe6602.zip
  (sha256 d52659c26a66758a5b6e3d9bedeea6428f3efdd73a74101de826e06e3eace983). Install only between studies (the app was processing).
- 47bc266 / 01f4b21 (2026-12-02; user: "planes must sync, ALBUS extension/segmentation audit + fix, simpler outlines", then "full control
  till final build"): reviewer click in any plane moves the others (any viewing tool), dashed reference lines on by default in multi-plane
  layouts, only this candidate's outline by default (core / other candidates opt-in, new LS keys core3 / other3 / cross3), four-view page
  extent + expert only by default. albus-extent/1.1 (refine.py; 1.0 kept as refine_v10): reach-order assignment, own-core 5 mm limit,
  excluded objects as barriers, thickness 2V/A, cap_frac = boundary stopped by the limit, extent_mm +1 voxel, C-contiguous inputs (skimage
  watershed mis-read mixed Fortran/C NIfTI arrays - growth collapsed to the core on real data until fixed). Real comparison (82 studies,
  1,431 called): cSS extent volume p10/p50/p90 0.91/1.00/1.01, excluded entry 27 % -> 0, cap median by slice 0.15/0.19/0.48 -> 0.06/0.07/0.10.
  Gather cache v11. Detector findings 1-3, 9 (axial-only Sato, contrast-scaled ridge percentile, thin core, merge gap) documented in
  docs/percival_app/ALBUS_DETECTION_AUDIT.md, NOT changed (need approval + P006 check_known regression). 3-D shape learning: design for
  approval docs/percival_app/DESIGN_3D_SHAPE_LEARNING.md (nothing implemented). Suite 703 / 0 failures, isolation PASS.
  Zip Percival_v5.25-dev_01f4b21.zip (sha256 5af0b7394b1a26a53831c55bf651ef944ec2b1f963bdfaf5e61743c9cd89e475).
- 2026-12-02 later (user: "go ahead with both automatically till final build"):
  (A) Detector finding 1 experiment: scripts/css_ridge3p.py + EXPERIMENT runner scripts/detect_css_ridge3p.py (patches the PINNED
  detect_css.py in memory; detect_css.py itself unchanged, sha c15b29f6...). New objects only beyond a buffer = max merge gap + voxel
  diagonal + 0.5 mm (v1.0 union and a fixed 6 mm buffer both lost reader-called cSS by merging). Real A/B on copies of 56 studies: nothing
  lost, 9 new shown objects, 0 missed marks newly covered -> NOT adopted (ALBUS_DETECTION_AUDIT.md last section). P006 not on this machine.
  (B) NOX-3D step 1: uengine/imaging/shape3d.py (nox3d-shape/1.0): bend k1/k2/mean/Gauss, roughness, medial area + hole fraction, asymmetry,
  each with reliable / acquisition_limited / unavailable. review/ID_shape3d.json written after the extent (app _maps_ext, reviewer
  extent()); stale if the extent changes. RECORDED ONLY - not a NOX predictor (a test checks meta.py). Real-data distribution in
  DESIGN_3D_SHAPE_LEARNING.md section 8 (thick slices: few reliable values). Tests test_ridge3p.py (4), test_shape3d.py (7).
  Commit fe7ce5e. Suite 714 / 0 failures, isolation PASS. Zip Percival_v5.25-dev_fe7ce5e.zip
  (sha256 85dfdcda7aecee13747bac70f3a8d582219a1ded2fc41039fd6649bb622eb177).
- 2026-12-02 evening (user: GUI slow vs older GUI; redesign MRI Workstation): docs/percival_app/GUI_SPEED_AND_WORKSTATION_2026-12-02.md.
  app/ui_cache.py (directory-listing glob installed in the app process, per-file memo keyed by size/mtime/ctime/inode with a 3 s settle rule,
  request coalescing reset by every POST, persisted NIfTI checks app_data/cache/file_checks.json, start-up warm-up). Measured on an APFS
  clone: Anatomy QC 28-35 s -> 0.6 s, Dashboard / Percival 8-9 s -> 0.8-0.9 s, Settings 5 s -> 0.2 s, Study Manager 2 s -> 0.4-1.2 s.
  New MRI Workstation app/workstation_view.js (worklist with review-state chips, Up next, blind-read packets). tests/test_ui_speed.py.
  Commit 6605a2f, suite 723 / 0 failures. Zip Percival_v5.25-dev_6605a2f.zip (sha256 8868e5d0ece8cdddb7b3f865dd84427fb918e5c030b4911b29f8fd441d39b33c).
  Pitfall: kill only YOUR test server by PID (check `ps -o command=`), the user's reviewers listen on 8765-8771.

## 5f. FINAL JOB 2026-12-09 (branch `claude/percival-final`, worktree `~/Projects/cSS-p22b`; NOT merged, NOT installed)
Spec `docs/training/FINAL_JOB_FOR_CLAUDE_MAC_2026-12-09.md`; report `docs/training/FINAL_JOB_REPORT.md` (read it first);
resume file `docs/training/FINAL_JOB_PROGRESS.md`. Results (codes / counts only) in `audit/final_results/`.
- P2.2c merged (2e0f5ca on claude/phase0-safety + main, owner-authorised). Everything after it is on claude/percival-final only.
- T1-T15 training-engine / cohort / Model Center items, L1-L6 LUMOS (depth1 input; L6 not passed -> LUMOS stays OFF),
  M1-M4 lost-lesion analysis + "Lost lesions review" page (/lost_review; gallery local only, ~/PERCIVAL_FINAL/gallery),
  detector experiments in scripts/detect_css_exp.py (CSS_EXP=DLOC/DSCALE/ZRIM2/ZWM6/DSURF, add-only, opt-in; detect_css.py pinned
  7077663d, unchanged). D pass: DLOC and DSURF both NOT accepted.
- D1 soft gates: back to OPT-IN (P24_SOFT_GATES = False; setting "p24_soft_gates": true). Under CSS_SOFT_GATES the G0_tiny gate
  (detect_css.py:893) hard-drops 3-4 voxel objects that pass the mm3 gate on 6 mm slices (Study-058: 62 -> 47 shown).
- Clone harness: reference_audit/tools/final_m.py (run --pass m|d), final_d_table.py, final_m2_groups.py. Clone work folder
  ~/PERCIVAL_FINAL (outside the project; MRI caches deleted). Code copy used for the runs: ~/PERCIVAL_FINAL/code_copy_2026-12-09.
- INCIDENT (my error): ~/percival_code_only was deleted with rm -rf during the job and rebuilt from git (index = HEAD = 2e0f5ca)
  with the same .git link; the 7 untracked docs were restored from session transcripts (byte sizes match); its .claude/ and any
  git-ignored files are lost. Never delete or overwrite that folder; put code copies in a new scratch path.
- 2026-12-09 owner approval: merged (ff) into claude/phase0-safety + main at 2ed2103, rebuilt Percival_v5.25-dev_2ed2103.zip and installed
  (rollback ~/PERCIVAL_releases/rollback_506d408). Lockbox NOT sealed, cycle 1 NOT started (owner: wait for the word).
- After the merge (claude/percival-final, NOT merged): the blind first read of a training review hides sample membership - only the
  sample (+ completion read) gets blinded ids (review_blind.Ctx only=), the other candidates are not listed / painted / callable;
  membership shows in the second look. Test T11 changed accordingly.
- Build: `Percival_v5.25-dev_db1f764.zip` in `~/PERCIVAL_releases` (sha256 5ea8cf24bd32027066bb8385df530379660729cf4591f0c69b6dd30ce3554e7e; from db1f764, 650 files; inside: P24_SOFT_GATES = False, detect_css.py 7077663d) (built, not installed).

## 6. Open items / next steps (ask the user before starting)
1. User reported the app WINDOW froze after "Use Percival_project" (server answered, page idle, no JS error in
   Chrome or JavaScriptCore). Not reproduced; ask what the screen shows on the 0cb269d build. Idea: a page
   heartbeat + "not responding - reload" overlay; log requests per minute server-side.
2. (done late evening 2026-11-25: low-space offer, Settings › Pensieve.)
3. Known baseline test failures in tests/run_uscore_tests.sh: check_app_identity / check_app_import_v518 (headless
   Chrome timeouts), check_app_setup (FileExistsError in its own temp setup), + processing_manager, write_guard,
   local_only, ui_poll, app_review_qc, app_identity, app_training, app_add_layout, study_admin (pre-existing).
4. Setup wizard keys dcm2niix_path / threads are not saved by setup_post save (fallbacks work).
5. Import "same_exam" rows are excluded silently (only a note) - could be surfaced more clearly.
6. Image-model training on the user's 70 studies: follow docs (Training Configuration), never automatic.
