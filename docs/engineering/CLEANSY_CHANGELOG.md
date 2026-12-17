# Cleansy - changelog

Every change on top of `ce3ed20`, grouped by commit. Category per the cleansy prompt:
A safe cleanup, B engineering refactor, C scientific change (none made), D data/provenance change (none made).

## 17a2a3e - merge of `claude/simplify-core` (taken in as-is)

Work done on 2026-12-12 on a side branch and never merged; reviewed by commit message and test comparison only.
- Legacy ALBUS / NOX / LUMOS / CORE engines, old Shadow Lab, `governance.py`, older storage system, uScore scorer,
  old label tools, retired prototypes and uncalled code removed (B).
- 49 stale reports and how-to guides moved to `docs/archive` (A).
- One shared SHA-256 helper in storage modules; one environment-settings list and one version number (B).
- Training cycle split into prepare / train / check / save; D2, partition and lockbox gate kept at the top of
  `train_cycle`; commit states trained models and hashes are identical (B - **not re-verified here**, needs the Mac).
- `035e028` unreadable files stop with an error instead of being treated as missing (B, error semantics - toward
  "missing is not negative"; listed for scientific review).
- Unused imports and empty f-strings removed (A).

## Group 1 - dead local variables and a malformed lint comment (A)

| File | Change |
|---|---|
| `app/percival_gui.py` `_examples` | removed unused `S = CTX["SET"]` |
| `app/percival_gui.py` (eligibility persist, ~line 1206) | removed unused `S` and `ex` (the learner-exclude set was read but never applied - see technical debt TD5) |
| `uengine/wizard.py:322`, `uengine/storage_service.py:121` | `except Exception as e:` -> `except Exception:` (name unused) |
| `uengine/percival/split.py:244` | `# noqa: unreachable` -> `# unreachable` (comment only; ruff rejected the directive) |

Not changed on purpose: unused variables in scientific modules (`percival/cnn.py`, `pensieve.py`), frozen studies
(`morph_v513/`), research scripts (`reference_audit/`) and the two that point at missing logic (TD3, TD4).
Tests: 61 modules, no change against the baseline (CLEANSY_TEST_REPORT.md).

## Group 2 - advisory lint configuration (A)

- New `cSS_pipeline_v4.13/ruff.toml`: pyflakes rules only (`F`), advisory, frozen and research folders excluded,
  `__init__.py` re-exports and test files exempt from unused-import/variable checks. No formatter enforced.
  With it: 25 findings remain (14 unused variables, 6 empty f-strings in tests, 4 unused imports, 1 undefined name).
- `scripts/css_qc.py`: unused `glob` import removed. Test `test_p22` (the only one that imports css_qc): same
  9 errors as at `ce3ed20`.
- Left on purpose: unused imports in `percival/lumos3d/selection.py`, `lumos3d/trace.py` (scientific modules) and
  `unified_score/uscore/common.py:150` (import inside a function, may serve as an availability check).

## Group 3 - silent failures in the app now leave a trace (B, error handling)

`app/css_app.py`: new helper `_log_ignored(step, e)` writes one line to stderr (launcher.log): step and exception
type only - no patient name, no path. Used at five places that used to be `except Exception: pass`:

| Step | Why it matters |
|---|---|
| writing the results file after a detection run | a stale results file looked current |
| `detection_run` event (Pensieve / provenance) | a gap in the run history was invisible |
| patient name given at import | the name could be lost without notice |
| saving the project path / the vault path in setup | the app could reopen on the wrong folder without a reason in the log |

Behaviour otherwise unchanged (the app still carries on). The other 26 silent handlers in `css_app.py` were reviewed
and left: notifications, memory readings, size estimates, optional imports, shutdown.
Tests: 77 modules, no change against the baseline.

## Group 4 - label and review reads leave a trace on failure (B, error handling)

Same pattern as group 3 (`_log_ignored`: step + exception type, no name or path), behaviour otherwise unchanged:
- `app/percival_gui.py`: missed-cSS marks of a study; review calls; rejected and accepted LUMOS suggestions.
- `scripts/review_web.py`: unreadable final review record; unreadable `reviewers.json`.
Reviewed and left: resource readings, size sums, best-effort `rmdir`, `safe_json.py` backup/fsync handling (already
reports problems through `PROBLEMS`), per-row parse skips in `percival_gui.py:2706`.
Concerns S3-S5 recorded in the scientific integrity report. Tests: 66 modules, no change against the baseline.

## Security scan (no code change)

bandit 1.x on `app`, `uengine`, `scripts`, `unified_score` (medium and high): findings reviewed one by one,
recorded as TD10 (high, Pensieve database location heuristic) and TD11 (no action needed). A pattern search for hard-coded API keys,
secret keys and passwords in tracked .py/.js/.sh files found none (personal identifiers were not searched for).

## Later fixes (f36bcd5, 5fe5b94)
- f36bcd5: atomic writes in css_app (results file, cohort table, /api/vset), processing_manager, identity, ui_cache used a fixed
  `<file>.tmp`. When two threads saved the same file at once, one rename failed and that save was lost. They now use a
  per-process, per-thread temp name. Test: tests/test_cleansy_concurrent_writes.py (fails on the old code).
- 5fe5b94: legacy_migration lost the whole migration history when one line was damaged; bad lines are now skipped one by one and
  logged. recovery: a failed cleanup of partial outputs is now logged. Test: tests/test_cleansy_migration_history.py.
- test_grade_split `test_seal_once_no_mrn_on_disk` failed once; 5 reruns passed. Treated as an intermittent false match on
  random digits; not caused by these changes.

## Silent-failure audit, round 2
- cleaning_manager quarantine: restore record (.meta) is now written BEFORE the move; previously a failed write left the file
  quarantined and unrestorable while the clean reported success. Failed items are returned (failed / failed_count, ok False) and
  the Settings toast shows them. Test: tests/test_cleansy_quarantine.py (fails on the old code).
- pensieve backup_to_vault: an unreadable backup_history.json was silently replaced by the newest entry only (history erased);
  it is now kept as backup_history.json.unreadable_<time> and logged.
- health checks 9/11/12/18: a check that crashed fell through to HEALTHY; it now returns HEALTHY_WITH_WARNINGS "Could not be
  checked: <error>". Test: tests/test_cleansy_health_failed_checks.py (fails on the old code).
- validators.validate_pensieve: a failed count is None ("unknown number of studies"), not 0.
- percival_gui: unreadable earlier-version review files, missed-mark confirmations, LUMOS reject files and candidate lists are
  logged when skipped (expert labels no longer drop out of training without notice). call_ledger: an unreadable final record is
  listed as "final save (record unreadable)" instead of disappearing.
- SHA-1 fingerprints marked usedforsecurity=False (identical digests). Docs: TD1/3/4/10/12 and S2 marked fixed.

## Source pins re-approved (owner approval 2026-12-17)
- provenance.PINNED / imaging.PINNED: css_common.py had failed its pin since 2026-11-24 (label matching, mm tolerances) and css_qc.py since
  2026-12-08 (acquisition from the imported sidecar; unused import removed in 80d6774). Both re-pinned to the current files; old/new hashes
  and reasons recorded in provenance.SOURCE_PIN_HISTORY. The detector pin is unchanged.
- Why it was missed: the provenance tests live in unified_engine/tests, which the main runner does not run. tests/test_cleansy_source_pins.py
  now checks every pin in the main suite (fails on the old pins).
