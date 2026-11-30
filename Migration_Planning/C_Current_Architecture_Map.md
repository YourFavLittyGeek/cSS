# C. Current Application Architecture Map (baseline `3466ecb`)

Paths are relative to `cSS_pipeline_v4.13/`. Win = Windows compatibility, MU = multi-user compatibility. Disposition codes follow report I.

```mermaid
flowchart LR
  subgraph Mac["macOS workstation (single user)"]
    L[app/mac_percival/launcher.sh] --> S[app/css_app.py<br/>ThreadingHTTPServer :8800]
    S --> W[pywebview window<br/>css_app.html + *_view.js]
    S --> RV[scripts/review_web.py reviewer :8765+]
    S --> PM[app/processing_manager.py]
    PM --> SH[scripts/run_css.sh → prep_anat.sh<br/>dcm2niix · SynthSeg/recon-all · FreeSurfer 8.2]
    SH --> AL[scripts/detect_css.py ALBUS pinned]
    S --> PG[app/percival_gui.py<br/>uengine/percival/* NOX·LUMOS·CORE]
    S --> J[(JSON state: app_data/patients.json,<br/>settings.json - safe_json.py)]
    S --> PDB[(pensieve.db SQLite<br/>pensieve_index.py)]
    S --> KC[keystore.py → macOS Keychain<br/>identity.py AES-256-GCM vault]
  end
  S --> TX[uengine/transfer/* journaled copy, SHA-256]
  TX --> D[(External exFAT drive /Volumes/Percival<br/>PERCIVAL_VAULT · Pensieve store)]
  S --> DM[app/drive_mount.py · storage/eject_manager.py<br/>diskutil mount/eject]
  DM --> D
```

## Components

| Component | Source | Function / IO | Storage | Mac assumptions | Win | MU | Sci. importance | Disposition |
|---|---|---|---|---|---|---|---|---|
| Entry / launcher | `app/mac_percival/launcher.sh`, `first_run_setup.sh`, `app/mac_experimental/` | Starts the server and sets `CSS_BASE` | `~/Library/Application Support/Percival Dev/` | bash, .app bundle, .icns | ✗ | n/a | low | REPLACE |
| App server | `app/css_app.py` (258 KB), `gui_protocol.py` | HTTP API with in-process job threads (`CUR` globals) | project folder | `/Volumes`, `osascript`, `ditto` in places | partly | ✗ (single process, single user) | medium | REDESIGN |
| GUI | `app/css_app.html` + about 20 `*_view.js` files (percival 132 KB, settings 80 KB) | Shell, Dashboard, Studies, Data Vault, Settings, PERCIVAL tabs | n/a | pywebview Cocoa | ✓ (pywebview has an EdgeChromium backend) [A] | needs a user context | medium | KEEP the look, REDESIGN the data bindings |
| Reviewer | `scripts/review_web.py`, `review_web.html`, `review_calls_gui.py` | Blind read, calls, missed marks, refmask (Stage 1b) | `review/<ID>_*.csv/jsonl/nii.gz` files | none major | ✓ | ✗ (files, no locks) | **high** (ground truth) | REDESIGN storage, KEEP the UI |
| DICOM import | `app/import_wizard.py`, `scripts/cohort.py`, `series_detect.py`, `study_meta.py` | Series detection, pydicom repair, dcmdjpeg | `app_data/import_src`, `raw/` | `ditto`/APFS clone copies | partly | ✗ | high | REDESIGN |
| Preprocessing | `scripts/run_css.sh`, `prep_anat.sh`, `mp2rage_robust.py`, `app/pathway_rules.py` | dcm2niix → NIfTI, SynthStrip/SynthSeg or recon-all, rigid SWI→T1 | `raw/ data/ synthseg/ work/ subjects/` | bash, FreeSurfer path `/Applications/freesurfer` | ✗ (FreeSurfer has no native Windows build) | ✗ | **critical** | KEEP the logic, run on a Linux worker |
| ALBUS | `scripts/detect_css.py` (1413 lines, pinned), `uengine/imaging/refine.py`, `app/albus_redetect.py`, `scripts/albus_measure.py` | Candidates, dark map, extent | `work/`, `review/` | APFS clone in redetect | numpy-pure ✓; redetect clone ✗ | ✓ once the worker owns the files | **critical** | KEEP (scientifically frozen) |
| NOX | `uengine/percival/component_api.py`, meta CHAR set (30 measurements, `docs/percival_app/NOX_FEATURES.md`) | Quantitative features | `percival/cache` | none | ✓ | ✓ | critical | KEEP |
| LUMOS | `uengine/percival/cnn.py`, `learners.py`, `imaging/patches.py`, `second_look.py` | Patch model (inactive second look) | `percival/` | none | ✓ (CPU) [A] | ✓ | high | KEEP |
| PERCIVAL CORE | `uengine/percival/meta.py`, `nested.py`, `validation.py`, `split` | The only combiner, validation 2.0, locked test group | model JSON in the project | none | ✓ | needs coordination | **critical** | KEEP |
| Legacy engines | `uengine/{albus,nox,lumos,percival_core,unified_fusion}.py`, `math_component.py`, `ml_component.py` | Off-by-default baseline | n/a | n/a | n/a | n/a | historical | ARCHIVE |
| Pensieve index | `uengine/pensieve_index.py`, `pensieve.py`, `pensieve_backup.py` | Expert-versus-prediction tables, provenance | SQLite `pensieve.db` per project | none | ✓ | ✗ (SQLite on a share) | **high** | REDESIGN → PostgreSQL |
| Pensieve move | `app/pensieve_move.py` | Moves processed files to the drive after review | `<drive>/studies/<code>/<ver>/` | external drive | ✗ concept | ✗ | medium | REPLACE (the vault is primary) |
| SHADOW | `uengine/shadow_governed.py`, `shadow.py` | Governed candidate variables | project | none | ✓ | needs owners | medium | KEEP the governed version, ARCHIVE `shadow.py` |
| Transfer engine | `uengine/transfer/` (copier, checked_copy, journal, guards; 12 files) | Journaled copy, SHA-256 read-back, crash recovery | SQLite journal | exFAT guarded rename, `cp -c` | mostly ✓ | ✗ | high (integrity) | REDESIGN (reuse the journal and hashing) |
| Old transfer | `uengine/transfer_manager.py`, `unified_transfer_engine.py` | Still read by Settings › Transfer and the quit check | | | | | | REMOVE after its callers move |
| Drive handling | `app/drive_mount.py`, `storage/eject_manager.py`, `storage_intelligence.py`, `storage_paths.py`, `vault_check.py`, Emergency eject API | Mount, eject, free space | `/Volumes/*` | diskutil | ✗ | ✗ | none | REMOVE (experimental only) |
| Data Vault | `uengine/vault.py`, `app/vault_view.js`, `app/file_manager_view.js`, `transfer_view.js` | Vault skeleton, file manager | `<drive>/PERCIVAL_VAULT` | `/Volumes` | ✗ | ✗ | high | REDESIGN |
| Identity | `app/identity.py`, `keystore.py`, `uengine/identity_service.py` | MRN ↔ study-code vault, encrypted | `private/` | Keychain | ✗ (needs DPAPI/Credential Manager) | ✗ | high (privacy) | REDESIGN |
| Setup wizard | `app/setup_gui.py`, `setup_view.js`, `uengine/setup/*`, `wizard.py` | First run, finds FreeSurfer | settings | `/Applications`, drive picker | ✗ | ✗ | low | REPLACE |
| Source cleanup | `app/source_cleanup.py` | Deletes temporary DICOM after VERIFIED completion | | | ✓ | ✓ | medium | KEEP the policy |
| Safe JSON | `app/safe_json.py` | Atomic state files | | `os.replace` | ✓ (watch for Windows file locks) | ✗ | medium | KEEP for the local cache only |
| Reporting / exports | `uengine/reporting.py`, `export_view.js`, `tools/build_workbook.py` | xlsx/csv | | | ✓ | ✓ | medium | KEEP |
| Build / packaging | `tools/build_percival_dev_app.sh`, `install.sh` | Zip of the .app | | bash, .app | ✗ | | low | REPLACE |
| Tests | `tests/` (637 according to the HANDOVER), `tests/_isolation.py` | Isolated suite | temp HOME | `/Volumes` root emulation | partly | | high | KEEP and extend |

**Logging:** `launcher.log` plus per-study `logs/<code>_*`, all plain files. Not centralised [V partly].
**Configuration:** `settings.json` (project) and env vars `CSS_BASE`, `PERCIVAL_APP_BUNDLE` and `CSS_APP_PORT` [V].
