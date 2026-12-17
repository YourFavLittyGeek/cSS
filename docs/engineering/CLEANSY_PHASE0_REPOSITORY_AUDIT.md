# Cleansy - Phase 0 repository audit

Date: 2026-12-17. Read-only survey; no code was changed for this document.

## 1. Baseline

| Item | Value |
|---|---|
| Repository | github.com/YourFavLittyGeek/cSS |
| Main line (newest complete Percival) | `ce3ed20` - shared by `claude/phase0-safety`, `claude/css-detection-audit-2esnbb` (GitHub default) |
| Already contained in the main line | `claude/percival-final`, `claude/lumos-fix`, `claude/universal-brain-percival-ideas-ijdqqp` |
| Cleansy start | `17a2a3e` = `ce3ed20` + merge of `claude/simplify-core` (clean merge, no conflicts) |
| Working tree at start | clean, no untracked files |
| Pushed to | `claude/jolly-lovelace-or78os` (this session's branch). No remote branch named `cleansy` yet. |

### Unmerged branches and the decision taken

All three split from `fec77fd` and were never merged back. No note in HANDOVER.md, CLAUDE.md or any other file explains why.

| Branch | Content | Decision |
|---|---|---|
| `claude/simplify-core` (15 commits) | earlier cleanup: legacy ALBUS/NOX/LUMOS engines, old storage system and uncalled code removed; 49 stale reports moved to `docs/archive`; one environment-settings list; training cycle split into prepare/train/check/save ("trained models and hashes identical"); unreadable files now stop with an error instead of being treated as missing | **Merged into cleansy.** Same scope as this task; leaving it out would duplicate or conflict with it. |
| `claude/detector-extent-test` | first 10 commits of `simplify-core` + a paired detector comparison, an nnU-Net baseline and a read-only inventory of code checkouts | Not merged. Code part already included; the rest is a research study. |
| `claude/figures-v4.22` | manuscript drafts and figures only | Not merged. No code. |
| `claude/inspiring-rubin-bcw8ef` | manuscript line that `figures-v4.22` continues | Not merged. |

Behaviour change to note for review: `035e028` ("Stop on unreadable files instead of treating them as missing") changes error behaviour. It moves the code toward the rule *missing is not negative*; it is listed as a behaviour change in the changelog, not as formatting.

## 2. Directory map

| Path | Files | Role |
|---|---|---|
| `cSS_pipeline_v4.13/app/` | 63 | Desktop app: `css_app.py` (HTTP server + API, 3.8k lines, entry point), `percival_gui.py` (3.1k), import wizard, processing manager, identity vault, Pensieve move, JS views |
| `cSS_pipeline_v4.13/scripts/` | 97 | Detector pipeline and reviewer: `detect_css.py` (production detector, ALBUS), `albus_rules.py`, `albus_measure.py`, `css_*.py` feature modules, `review_web.py` (reviewer server), shell runners |
| `cSS_pipeline_v4.13/unified_engine/uengine/` | 130 | Percival engine: components, Pensieve, vault, transfer, setup, storage, imaging, `percival/` (meta-model, split, lockbox, nested CV, LUMOS-3D) |
| `cSS_pipeline_v4.13/unified_score/` | 13 | `uscore` helpers still imported by `uengine` (`detectors.py`, `common.py`) |
| `cSS_pipeline_v4.13/tests/` | 212 | 116 `test_*.py` modules + fixtures; `run_isolated_suite.py` |
| `cSS_pipeline_v4.13/reference_audit/` | 65 | Research analysis scripts and results (provenance - do not clean) |
| `cSS_pipeline_v4.13/morph_v513/` | 23 | Frozen pre-registered morphology study (FREEZE.json - do not touch) |
| `cSS_pipeline_v4.13/audit/`, `/audit/` | 28 + 31 | Audit results (provenance) |
| `cSS_pipeline_v4.13/docs/`, `/docs/` | 126 + 67 | Method, changelogs, engineering docs, archive |
| `cSS_pipeline_v4.13/tools/` | 15 | Build (`build_percival_dev_app.sh`) and audit tools |

Totals: 510 Python, 188 Markdown, 25 JS, 24 shell files.

## 3. Components: intended architecture vs code

| Component | Where it lives | Notes |
|---|---|---|
| **ALBUS** (mathematical detector) | `scripts/detect_css.py`, `scripts/albus_rules.py`, `scripts/albus_measure.py`; `uengine/albus_detection.py` measures a pinned detector version; `uengine/math_component.py` extracts the detector's code verbatim from a pinned snapshot | Formula, rules E1-E30 and `score_v4` are in `scripts/`. Scientific lock: no edits. |
| **NOX** (candidate characteristics) | `uengine/characteristics_component.py`, `css_features.py`, `css_shape.py`, `percival/nox_extent_validation.py`, `percival/learners.py` | Measurement definitions and units must stay as they are. |
| **LUMOS** (image appearance) | `percival/lumos_depth.py`, `percival/cnn.py`, `percival/lumos3d/` | LUMOS-3D is OFF for the re-test (failed re-admission, commit `992ffcb`). |
| **PERCIVAL** (final decision) | `percival/meta.py` (1.4k lines), `percival/validation.py`, `split.py`, `nested.py`, `lockbox*.py`, `eligibility.py` | Meta-model, patient split, lockbox. Highest scientific risk. |
| **PENSIEVE** (history, provenance) | `uengine/pensieve.py`, `pensieve_index.py`, `provenance.py`, `event_log.py`, `app/pensieve_move.py` | UI label "Pensieve" also used for the archive move (labels only, per HANDOVER 5b). |
| **SHADOW** (experimental sandbox) | `uengine/shadow_governed.py`; legacy Shadow Lab removed by `simplify-core` | Guard: `uengine/legacy_guard.py`. |

Discrepancy with the prompt's architecture: ALBUS lives mainly in `scripts/` (installed into the user's project folder), not in `uengine`. Moving it is out of scope: the app and `math_component` read it from there.

## 4. Execution paths

1. App: `app/mac_percival/launcher.sh` -> `app/css_app.py` (`ThreadingHTTPServer` on 127.0.0.1, pywebview window). Ports 8800 / 8830 / 8831 are the user's - never used here.
2. Detection: `scripts/run_css.sh` -> `prep_anat.sh` -> `detect_css.py` -> `review/<ID>_*.json`.
3. Review: `scripts/review_web.py` (ports 8765-8773 on the user's Mac).
4. Percival training: `percival/meta.py` `train_cycle` (prepare / train / check / save after `simplify-core`), lockbox gate inside.
5. Build: `tools/build_percival_dev_app.sh` (committed files only).

## 5. Tooling baseline

- No CI workflow, no `pyproject.toml`, no lint or type-check configuration.
- Environment: `environment.yml` (conda `css`, Python 3.11; HANDOVER says tested with 3.13).
- Ruff 0.16.9, `F401,F841,E722,F811,F821,F403` on the whole package: **79 unused imports, 31 unused variables, 1 undefined name**.
- Broad exception handlers in `app`, `unified_engine`, `scripts`, `unified_score`: 224 bare `except:` / `except Exception:` lines, 97 that are followed directly by `pass`.

## 6. Test baseline

Run here in a Linux container as root (the suite is written for macOS); details in `CLEANSY_TEST_REPORT.md`.

- Whole suite in one process does not finish within 30 minutes here (some tests train models).
- Per module (90 s, then 300 s for the 71 that failed or timed out), merged tree vs `ce3ed20`:
  - 45 + 6 modules pass on both; 55 fail on both; 10 time out on both.
  - Individual failing tests: 119 at `ce3ed20`, 115 on cleansy; **0 failures exist only on cleansy**; 4 baseline-only failures belong to code that `simplify-core` replaced.
  - 29 fewer tests run on cleansy: they tested code `simplify-core` removed.
- The shared failures look environmental (root user, Linux temp folders, `/Volumes`); they must be re-checked on the user's Mac before they are called bugs.

## 7. Findings and risks

| # | Severity | Location | Finding |
|---|---|---|---|
| F1 | Medium | `uengine/storage_service.py:316` | `get_vault` is never imported; the `"get_vault" in globals()` guard makes the "external drive" check always use the fallback. Present at `ce3ed20` (not caused by the merge). Fix is a behaviour change of a health check - propose, do not hide in a formatting commit. |
| F2 | Medium | 97 `except ...: pass` sites | Possible places where failure becomes silence or a default. Need a site-by-site review against *missing is not negative*. |
| F3 | Low | 31 unused variables | Some may signal unfinished logic (e.g. `pensieve.py:646 min_dist`, `vault.py:462 lock_pattern`). Review each; do not delete blindly. |
| F4 | Low | 79 unused imports | `simplify-core` already removed most; its own fix-up commit `6efde11` shows two were needed. Any further removal needs a test run. |
| F5 | Info | `app/css_app.py`, `app/percival_gui.py` | 3-4k-line modules; splitting them is a large refactor with UI risk. Not planned for this pass. |
| F6 | Info | no CI | Every check is manual today. |
| F7 | Info | `percival/split.py:244` | malformed `# noqa` comment. |

## 8. Files that must not be modified

- Scientific logic: `scripts/detect_css.py`, `albus_rules.py`, `albus_measure.py`, `css_features.py`, `css_shape.py`, `css_missing.py`, `label_schema.py`, `percival/meta.py` (scoring, calibration, thresholds), `split.py`, `nested.py`, `grade_split.py`, `lockbox*.py`, `eligibility.py`, `lumos3d/*`, `nox_extent_validation.py` - only comment/typo fixes after review, never formulas, thresholds or order of operations.
- Frozen or provenance material: `morph_v513/` (FREEZE.json), `reference_audit/`, `audit/`, `reports/`, `docs/archive/`, `percival/audit_used_codes.txt`, `scripts/VERSION`, `scripts/BUILD`.
- Never committed (HANDOVER 2): `.claude/`, `docs/handover_claude/`, `docs/engineering/PHASE1_TRANSFER_ENGINE_PLAN.md`, `docs/engineering/PHASE3A_GROUND_TRUTH_PLAN.md`.
- No MRI images are in the repository; test fixtures are synthetic (SYN001-006). Pseudonymised research records
  (study codes, hashed patient keys) are tracked under `reference_audit/`, `audit/`, `docs/`, `unified_score/` - provenance, do not edit.

## 9. Cleanup plan (in order, small commits)

1. **A - safe:** fix the malformed `noqa`; remove unused local variables that are plainly dead (each checked by reading the code); remove unused imports in non-package, non-test modules; typo fixes in comments. Test run after each group.
2. **A - tooling:** add a minimal `ruff` configuration (advisory, `F` rules only) so the same checks can be repeated.
3. **B - error handling:** review the 97 `except ...: pass` sites; classify each as harmless (best-effort cleanup, UI refresh) or risky (a result path). Fix only harmless-category clarity issues; report risky ones for approval.
4. **C/D proposals only:** F1 and anything found in step 3 that changes a result path.
5. Documentation: changelog, test report, scientific-integrity report, technical debt, architecture, final review.
