# I. Keep / Redesign / Replace / Remove / Archive Matrix

Applies to the **experimental Windows branch only**. Nothing is deleted at this stage. The stable Mac app keeps everything. Paths are under `cSS_pipeline_v4.13/` at `3466ecb`.

| Component | Files | Class | Reason | Dependencies / data affected | Replacement | Validation before removal |
|---|---|---|---|---|---|---|
| External-drive detection | `uengine/storage/storage_intelligence.py`, `storage_paths.py`, `vault_check.py`, `app/setup_gui.py` (drive picker) | REMOVE | The vault is a governed share | settings keys `vault_root`, drive status UI | `VaultBackend.health()` | No caller remains (grep and tests) |
| Mount / unmount | `app/drive_mount.py` | REMOVE | diskutil is Mac-only | Sidebar Mount button | None (share mapped by IT) | Same |
| Safe eject / Emergency eject | `uengine/storage/eject_manager.py`, `/api/storage/emergency_eject`, sidebar button | REMOVE (the user asked to keep it on Mac; that stays) | Nothing to eject | Transfer pause logic | "Pause all transfers" (keeps the safe-boundary pause code) | Transfer pause tests |
| Mac storage monitoring | `storage_intelligence.py`, Settings › Mac storage, low-space offer (`app/source_cleanup.py` parts) | REDESIGN | Local cache quota only | `CUR["disk_wait"]` | Cache quota plus vault quota from the API | Quota tests |
| Mac-only paths | `start_fresh.sh` (hard-coded `/Users/...`), launchers, `/Applications/freesurfer` lookups | REMOVE / REPLACE | Not portable | | `paths.py`, worker config | Grep for `/Users`, `/Volumes`, `/Applications` = 0 |
| External-drive setup wizard | `app/setup_gui.py`, `setup_view.js`, `uengine/setup/*`, `uengine/wizard.py`, `/api/wizard/*` | REPLACE | New onboarding (SSO, project selection) | setup_state | Onboarding screen | Clean-install test |
| SQLite implementation | `uengine/pensieve*.py`, `transfer/journal.py`, `storage/storage_state.py`, `setup_state_manager.py` | REDESIGN | No shared SQLite | `pensieve.db` | PostgreSQL; local SQLite cache only | Migration reconciliation (report J) |
| JSON state | `app_data/patients.json`, `settings.json`, `app/safe_json.py` | REDESIGN | Single-user files | All screens | API plus local cache | Parity tests on the synthetic project |
| Pensieve | `uengine/pensieve_index.py`, `pensieve.py`, `pensieve_backup.py` | REDESIGN | Becomes the central provenance service; the name and concept are kept | expert/prediction tables | PG schema `pensieve.*` | Counts, separation check |
| Pensieve move | `app/pensieve_move.py`, `RestorePolicy`, `ensure_local` | REPLACE | The vault is primary; the workstation only caches | `<drive>/studies/...` | Vault publish plus local cache eviction | No study is ever only local |
| Data Vault | `uengine/vault.py`, `app/vault_view.js`, `file_manager_view.js` | REDESIGN | New layout (E) | | Vault Manager screen | |
| Transfer engine | `uengine/transfer/*` (copier, checked_copy, journal, guards) | REDESIGN (reuse the hashing and journal) | Proven crash-safety logic | | Staged-upload service | Interrupted-transfer tests |
| Old transfer modules | `uengine/transfer_manager.py`, `unified_transfer_engine.py` | REMOVE after the callers (Settings › Transfer, quit check) move | Duplicate, legacy | | New transfer service | Caller grep |
| Local caches | `percival/cache v7`, `app_data/import_src`, staging | REDESIGN | Cache keyed by vault hashes | | Content-addressed cache | Cache-hit equivalence |
| Training Center / PERCIVAL CORE | `uengine/percival/*`, `app/percival_gui.py` training parts | KEEP the science, REDESIGN the orchestration | Run as worker jobs on dataset versions | model JSON | Experiment service | Scientific equivalence (O) |
| Model Registry | `uengine/registry.py`, `governance.py` | REDESIGN | Multi-user approvals | | PG `models` | Promotion rules test |
| Existing GUI | `app/css_app.html`, `*_view.js` | KEEP the look, REDESIGN the screens (L) | Recently completed redesign | | | UI walkthrough |
| Reviewer | `scripts/review_web.py`, `review_web.html` | KEEP the UI, REDESIGN the persistence | File writes → API | `review/*` files | Annotations API | Annotation round-trip |
| Installation scripts | `install.sh`, `tools/build_percival_dev_app.sh`, `app/mac_*` | REPLACE | Windows installer | | MSIX/MSI | Clean install |
| Processing scripts | `scripts/run_css.sh`, `prep_anat.sh`, `run_all.sh`, `run_lemon.sh` | KEEP inside the Linux worker image; REDESIGN orchestration in Python | FreeSurfer logic must stay | | Worker job runner | Output equivalence |
| ALBUS detector | `scripts/detect_css.py` | KEEP (frozen) | Scientific identity | | – | Bitwise output comparison |
| Legacy engines | `uengine/{albus,nox,lumos,percival_core,unified_fusion,math_component,ml_component}.py`, `uengine/shadow.py`, `uengine/prototype/*`, hidden screens (`training_gui`, `unified_gui`, `shadow_engine_gui`, `image_ml_gui`), `/api/migration/*`, `/api/legacy/*`, `legacy_*.py`, root `/app/` copy | ARCHIVE | Not on the score path (baseline ARCHITECTURE_REPORT) [V] | none | – | Score unchanged without them |
| Historic folders | `audit_3d/`, `morph_v513/`, `reference_audit/`, `unified_score/`, `docs/gui_v514/` | ARCHIVE | Research history | | – | – |
| Identity vault | `app/identity.py`, `keystore.py` | REDESIGN | Keychain → separate governed identity service | `private/` | Report K | Round-trip decrypt test |
