# Cleansy - technical debt

| ID | Severity | Location | Explanation | Risk | Suggested remediation |
|---|---|---|---|---|---|
| TD1 | Medium | `uengine/storage_service.py:316` | `get_vault` never imported; guard `"get_vault" in globals()` is always false, so the external-drive health check never uses the Vault root unless passed in. Present at `ce3ed20`. | Health check can report the wrong drive. | Import `get_vault` from `uengine.vault` and add a test; behaviour change - needs approval. |
| TD2 | Medium | silent `except ...: pass` sites | css_app.py (31) and scientific paths (12) reviewed; 5 now logged. Still unreviewed: percival_gui.py (10), study_admin.py (6), review_web.py (4), safe_json.py (4) and ~25 single sites. | A failed step could look like a clean result. | Continue site by site. |
| TD3 | Medium | `uengine/storage_service.py:121` | If disk usage cannot be read, all values become 0.0 (free = 0 %). | A measurement failure reads as "disk full". | Represent as unavailable (None) and show "unknown" in the UI. Behaviour change. |
| TD4 | Low | `uengine/vault.py:462` | Comment says active lock files are checked before disconnect; `lock_pattern` is built but never used. | Vault may disconnect while a lock is held. | Implement the check or correct the comment. |
| TD5 | Low | `app/percival_gui.py` eligibility persist | `learner_exclude` was read but not applied when writing `eligibility/current.json`. Other callers apply it. | Possibly intended; the file may list excluded studies as eligible. | Owner to confirm intent. |
| TD6 | Low | `app/import_wizard.py:553` | `dest_dev` (device of the destination) computed, never used - likely a planned same-device check. | None now. | Remove or use. |
| TD7 | Info | `app/css_app.py` (3.8k lines), `app/percival_gui.py` (3.1k) | Very large modules mixing API, UI and logic. | Hard to review. | Split by route group in a dedicated refactor with UI tests. |
| TD8 | Info | repository | No CI, no lint/type configuration. | Checks are manual. | Add advisory ruff config (planned), later a CI job running the isolated suite on macOS. |
| TD9 | Info | test suite | ~115 tests fail and 10 modules exceed 300 s in a Linux/root container. | Cannot verify here. | Run on the Mac; mark platform-specific tests explicitly. |
