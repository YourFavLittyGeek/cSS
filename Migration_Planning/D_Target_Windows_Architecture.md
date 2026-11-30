# D. Target Windows Architecture Map [R]

```mermaid
flowchart TB
  subgraph WS["Windows 11 workstation (each researcher)"]
    UI[Percival Desktop<br/>pywebview / WebView2 shell + existing HTML/JS GUI]
    LS[Local service: Python, same css_app API surface<br/>+ user context + cache]
    LC[(Local cache: SQLite + scratch<br/>%LOCALAPPDATA%\PercivalExp)]
    CM[Windows Credential Manager / DPAPI]
    UI --> LS --> LC
    LS --> CM
  end
  subgraph INST["University infrastructure (to be approved)"]
    API[Percival Coordination API<br/>FastAPI · authz · locks · job queue]
    PG[(PostgreSQL<br/>studies · reviews · datasets · experiments · audit)]
    Q[Job queue<br/>PostgreSQL SKIP LOCKED → Celery/RQ only if needed]
    WK[Linux processing workers<br/>FreeSurfer 8.x · SynthSeg/SynthStrip · dcm2niix · ALBUS · training]
    V[(PERCIVAL_VAULT on a university share<br/>SMB/DFS, immutable published objects)]
    IDP[University SSO<br/>Entra ID / AD: OIDC or Kerberos]
  end
  LS -- HTTPS + SSO token --> API
  API --> PG
  API --> Q --> WK
  WK -- read originals / publish outputs --> V
  LS -- read-only imaging for the viewer, staged upload --> V
  API --> IDP
```

## Principles
1. **Keep the GUI technology.** The current app is a local Python HTTP server plus HTML/JS in pywebview. pywebview supports WebView2 on Windows [A, to be verified in Phase 4], so the premium GUI can be kept rather than rewritten.
2. **Split the single-process server** into (a) a local workstation service (UI, viewer, cache, staging upload) and (b) a central coordination API that owns all shared state.
3. **The vault holds files and the database holds facts.** Every state transition goes through the API and is recorded in PostgreSQL. Files on the share are written once and published atomically.
4. **Heavy processing runs on Linux workers** (choice C in report H). The workstation never runs FreeSurfer. Optional WSL2 is offered as a single-user/offline development fallback.
5. **The science is byte-for-byte unchanged:** `detect_css.py`, `uengine/percival/*`, `imaging/*`, thresholds and weights. Only the I/O adapters change: `paths`, `storage`, and a `job runner` that replaces `processing_manager` threads.
6. **Pseudonymity:** workers and the vault see only study codes. The identity vault (MRN ↔ code) is kept apart (report K).

## Layers and the code that maps to them
| Layer | New | Reuses from the baseline |
|---|---|---|
| Path abstraction | `uengine/platform/paths.py` (pathlib, UNC, long paths) | `storage/storage_paths.py` logic |
| Storage backend | `VaultBackend` interface: `LocalFolderBackend` (tests), `SmbShareBackend` (later) | `transfer/journal.py`, `checked_copy.py`, hashing |
| Coordination API | FastAPI + SQLAlchemy + Alembic | `pensieve_index` schema ideas, `governance.py`, `registry.py` |
| Jobs | `jobs` table + worker loop | `processing_manager.py` step logic, `pathway_rules.py` |
| Identity / keys | `keystore_windows.py` (DPAPI), central secrets for workers | `keystore.py` interface |
| GUI | Vault Manager, Users, Queues, Datasets screens | All existing `*_view.js`, design tokens |
