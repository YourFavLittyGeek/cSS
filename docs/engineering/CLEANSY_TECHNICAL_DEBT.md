# Cleansy - technical debt

| ID | Severity | Location | Explanation | Risk | Suggested remediation |
|---|---|---|---|---|---|
| TD1 | Closed | `uengine/storage_service.py` | **FIXED (a3118de).** `get_vault` / `detect_external_volumes` imported; a failed Vault lookup or volume scan is reported as WARNING/FAIL. Test test_cleansy_storage_diagnostics. | - | - |
| TD2 | Medium | silent `except ...: pass` sites | css_app.py (31) and scientific paths (12) reviewed; 5 now logged. Still unreviewed: percival_gui.py (10), study_admin.py (6), review_web.py (4), safe_json.py (4) and ~25 single sites. | A failed step could look like a clean result. | Continue site by site. |
| TD3 | Closed | `uengine/storage_service.py` | **FIXED (cbc102d).** Unreadable disk usage -> tier UNKNOWN, measured False, "could not be measured"; UI shows it amber. | - | - |
| TD4 | Closed | `uengine/vault.py`, `storage/eject_manager.py` | **FIXED (96f3f98, ca12d11).** Eject checkpoints the Pensieve database and refuses while it is busy or unreadable (unless forced). Test test_cleansy_eject_checkpoint. | - | - |
| TD5 | Closed | `app/percival_gui.py` eligibility persist | Not a bug: `eligibility_record` takes candidates from `candidates_of`, which applies `learner_exclude`. | - | - |
| TD6 | Closed | `app/import_wizard.py` | Unused `dest_dev` removed (checked_copy chooses clone vs copy itself). | - | - |
| TD7 | Info | `app/css_app.py` (3.8k lines), `app/percival_gui.py` (3.1k) | Very large modules mixing API, UI and logic. | Hard to review. | Split by route group in a dedicated refactor with UI tests. |
| TD8 | Info | repository | No CI, no lint/type configuration. | Checks are manual. | Add advisory ruff config (planned), later a CI job running the isolated suite on macOS. |
| TD9 | Info | test suite | ~115 tests fail and 10 modules exceed 300 s in a Linux/root container. | Cannot verify here. | Run on the Mac; mark platform-specific tests explicitly. |
| TD10 | Closed | `uengine/pensieve.py` | **FIXED (6f0ebc6).** Scratch location only with PERCIVAL_TEST_ISOLATION=1 or a real temp directory. Test test_cleansy_pensieve_location. | - | - |
| TD11 | Info | bandit scan (`-ll`) | 19 f-string SQL (`B608`): table/column names come from internal constants, values bound with `?` - no injection path found. `eval`/`exec` in `imaging/geometry.py` and `provenance.py` run the detector's own pinned source text. `pickle.load` in `scripts/bench_run.py` reads its own work folder. `urlopen` in `review_web.py` calls 127.0.0.1 only. SHA-1 (5 sites) fingerprints files, not used for security. | Low | Mark the SHA-1 calls `usedforsecurity=False`; no other action. |
| TD12 | Closed | `app/percival_gui.py`, `scripts/review_web.py` | **FIXED (a63b4e8, 33451bd)** - S3-S5. | - | - |
