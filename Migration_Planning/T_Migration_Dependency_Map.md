# T. Migration Dependency Map

Shows what **changes**, what stays **frozen**, and what is **blocked on university infrastructure or approval**. Paths are under `cSS_pipeline_v4.13/` at the baseline `3466ecb`.

```mermaid
flowchart TB
  classDef frozen fill:#e5e7eb,stroke:#374151,stroke-width:2px;
  classDef change fill:#dbeafe,stroke:#1d4ed8;
  classDef new fill:#dcfce7,stroke:#15803d;
  classDef gate fill:#fee2e2,stroke:#b91c1c,stroke-dasharray:5 4;
  classDef approval fill:#fef3c7,stroke:#b45309;

  subgraph FROZEN["FROZEN - scientific core (byte-identical)"]
    ALB[ALBUS detect_css.py · imaging/refine.py]:::frozen
    NOX[NOX component_api / 30 measures]:::frozen
    LUM[LUMOS cnn · learners · patches]:::frozen
    PC[PERCIVAL CORE meta · nested · validation · split]:::frozen
    PREP[run_css.sh · prep_anat.sh · pathway_rules thresholds]:::frozen
    GT[(Expert ground truth + existing processed outputs)]:::frozen
    SHAD[SHADOW governed rules]:::frozen
  end

  subgraph CHANGE["CHANGE - adapters & app (experimental branch)"]
    PATH[platform/paths.py]:::new
    VB[VaultBackend local-folder impl]:::new
    JOB[Job runner replaces processing_manager threads]:::change
    KS[keystore: DPAPI impl]:::change
    PENS[Pensieve storage → PostgreSQL schema]:::change
    REV[Reviewer persistence → annotations API]:::change
    TX[transfer/* → staged publish]:::change
    GUI[GUI screens L]:::change
    REG[Registry/governance multi-user]:::change
    DS[Dataset versions + experiment records]:::new
    MIG[Migration tooling: inventory · reconcile]:::new
    BUG[Bug fixes S1-S3]:::change
    WIN[Windows shell + installer]:::new
    RM[Remove drive mount/eject/Mac paths]:::change
  end

  subgraph INFRA["NEEDS UNIVERSITY INFRASTRUCTURE"]
    PG[(PostgreSQL host)]:::gate
    SSO[SSO / AD groups]:::gate
    WK[Linux workers / HPC + FreeSurfer licence]:::gate
    SHARE[(Vault share)]:::gate
    ENC[Identity enclave + key vault]:::gate
  end

  subgraph APPROVAL["NEEDS GOVERNANCE APPROVAL"]
    A1[Share data classification]:::approval
    A2[De-identification profile]:::approval
    A3[Retention / audit / RPO-RTO periods]:::approval
    A4[Real-data migration + identity custody]:::approval
    A5[Bug-fix go-ahead incl. ALBUS no-cortex behaviour]:::approval
  end

  ALB & NOX & LUM & PC & PREP -->|called unchanged by| JOB
  PATH --> VB --> TX
  JOB --> WK
  PENS --> PG
  REV --> PENS
  DS --> PENS
  REG --> PG
  GUI --> SSO
  TX --> SHARE
  KS --> ENC
  GT -->|read-only copy| MIG
  MIG --> SHARE
  A1 --> SHARE
  A2 --> MIG
  A4 --> MIG
  A3 --> SHARE
  A5 --> BUG
  BUG -.->|bitwise check| ALB
```

## Table

| Component | Files | Status | Depends on | Can start on synthetic data before approval? |
|---|---|---|---|---|
| ALBUS detector | `scripts/detect_css.py`, `uengine/imaging/refine.py`, `app/albus_redetect.py` logic | **FROZEN** (only the S1 one-line fix, after approval, with a bitwise check) | – | n/a |
| NOX / LUMOS / PERCIVAL CORE | `uengine/percival/*`, `uengine/imaging/patches.py` | **FROZEN**: no retraining, no threshold or weight changes | – | n/a |
| Preprocessing | `scripts/run_css.sh`, `prep_anat.sh`, `mp2rage_robust.py`, `app/pathway_rules.py` | **FROZEN** (packaged into the worker image unchanged) | Worker infrastructure | Yes (local container) |
| SHADOW, Pensieve responsibilities | `uengine/shadow_governed.py`, `pensieve_index.py` logic | **FROZEN responsibilities**, storage changes | PG | Yes |
| Expert ground truth, processed outputs | `review/*`, `work/`, `data/`, `synthseg/`, … | **FROZEN**: copied with manifests, never regenerated or edited | Approvals A4 | Synthetic only |
| Path / storage adapters | new `uengine/platform/`, `VaultBackend` | CHANGE | – | **Yes** |
| Job runner | replaces `app/processing_manager.py` threads | CHANGE | Workers (local Docker for dev) | **Yes** |
| Coordination API + PG schema | new `percival_server/` | NEW | PG host (dev: local container) | **Yes** |
| Reviewer persistence | `scripts/review_web.py` I/O only | CHANGE | API | **Yes** |
| Keystore | `app/keystore.py` (new DPAPI class) | CHANGE | Identity enclave for production | Yes (dev key store) |
| Transfer / publish | `uengine/transfer/*` | CHANGE (reuse) | Share | Yes (local folder) |
| Datasets / experiments / registry | new + `uengine/registry.py`, `governance.py` | NEW/CHANGE | PG | **Yes** |
| GUI | `app/*_view.js`, `css_app.html` | CHANGE | API | **Yes** |
| Drive features removal | `app/drive_mount.py`, `storage/eject_manager.py`, … | CHANGE (experimental only) | – | Yes |
| Windows shell / installer | new | NEW | Code-signing certificate | Yes (unsigned) |
| Migration tooling | new `tools/migrate/` | NEW | A1, A2, A4 for real data | **Synthetic only** |
| Bug fixes S1–S3 | see report S | CHANGE | A5 | After approval |

## Preserving existing processed outputs (instruction 6)
Each migrated study carries a **provenance bundle**, built read-only from the existing files:
- **Original study:** the hash set of the source DICOM, linked to the RID.
- **Processed outputs:** each file's SHA-256 and the step that produced it.
- **Candidate identifiers:** `candidates.nii.gz` hash, candidate id → core volume/fingerprint table (the key the calls re-attach by).
- **Expert annotations:** calls, marks, ratings, refmasks, by reviewer, hashed.
- **Software versions and parameters:** the existing `review/<ID>_manifest.json` (environment and FreeSurfer build stamp, per `environment.yml`), pathway, `PIPE_ENV` flags.

Migration acceptance = every hash and every candidate↔annotation link reproduced in the vault and DB. **Nothing is re-run.** Studies with missing provenance are flagged, not repaired. A study that is already known to be invalid (Study-026) is kept as is and flagged.
