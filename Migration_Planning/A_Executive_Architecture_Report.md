# A. Executive Architecture Report: Percival Experimental Windows / University Vault

Stage: **audit and planning only**. Nothing was implemented. No data, database, vault, configuration or stable branch was touched.
Reports: B–Q in this folder. Labels: [V] verified, [A] assumption, [U] unknown, [R] recommendation.

## Answers to the final questions

1. **Actual latest working Percival:** v5.25-dev, final GUI build `ee1bd97`, on `claude/phase0-safety` (= `claude/css-detection-audit-2esnbb`). `main` / `release/v5.14` (`3bbfa14`) is old v5.14. [V] (B)
2. **Protected baseline commit:** `3466ecb240c54aaa0b1483bdba78d4a417c9af7e` (the HANDOVER note on top of `ee1bd97`). [V]
3. **Experimental branch:** `experimental/windows-university-vault` was created locally at `3466ecb`. Nothing protected was changed. It is **not yet pushed** (needs your permission), and the separate worktree directory was **not created** because a permission guard blocked it. (P)
4. **Target architecture:** a Windows desktop app (existing HTML/JS GUI in pywebview/WebView2 plus a local Python service and cache) → a central Percival Coordination API → PostgreSQL + a job queue → Linux processing workers → a governed university vault share. (D)
5. **University vault:** immutable, versioned, manifest-backed folders keyed by pseudonymous IDs. Writes are staged → read-back SHA-256 → atomic rename → `PUBLISHED` in the DB. Users never write published areas directly. Identifiers are kept out of the vault. (E)
6. **Collaboration:** SSO identities, ten roles (incl. adjudicator, model approver and identity custodian), per-reviewer independent annotations, lease locks with expiry, optimistic versioning (409 rather than overwrite), and an append-only, hash-chained audit. (F)
7. **Multiple datasets:** immutable dataset versions that *reference* published studies, processing runs and annotation revisions (no copies). Partitions are per patient, sealed cohorts are protected globally, experiments are fully recorded, and promotion follows a two-person rule. (G)
8. **Database:** PostgreSQL ≥ 15 behind an API, with SQLite only as a workstation cache. Never SQLite on a share. (F)
9. **Processing environment:** mixed. The Windows UI does review and viewing; all FreeSurfer/SynthSeg/recon-all, batch ALBUS and training run on **Linux workers** in a pinned container. WSL2 is only a dev/offline fallback. Native Windows can't run FreeSurfer. (H)
10. **Must be retained:** original DICOM, every expert label/mark/rating/refmask and review history, ground truth, split versions and the sealed test-cohort identity, `detect_css.py` and `uengine/percival/*` science, the Pensieve concept, the transfer journal/hashing logic, the identity vault (under governance), and the stable Mac app itself. (I, J)
11. **Must be redesigned:** the single-process server, JSON/SQLite state, Pensieve storage, Data Vault, transfer service, reviewer persistence, Training Center orchestration, Model Registry, identity key storage, caches, and the GUI data bindings. (I)
12. **Eventually removed (experimental branch only):** drive detection/mount/eject/Emergency eject, Mac storage monitoring, Mac paths (`start_fresh.sh`), the drive setup wizard, `pensieve_move.py`, and the old `transfer_manager.py` / `unified_transfer_engine.py`. (I)
13. **Data to migrate:** originals, processed outputs that carry reviewed candidates, all expert records, split/dataset definitions, v002 (as development), phantoms as fixtures. (J)
14. **Data to archive:** v001 (invalid), legacy engines and prototypes, historic analysis folders, old reports/logs, Study-026 outputs (invalid, localizer). (J)
15. **University approvals needed:** storage classification for PHI/DICOM, IRB scope and data-use terms, HIPAA pathway, SSO/AD groups, encryption, network, backup/DR, audit and data retention, identity-store custody, worker/HPC hosting, workstation cache policy, incident response. (K)
16. **Major risks:** segmentation drift orphaning existing calls (S1), cohort leakage (S2), label loss in migration (S3), science changed for convenience (S4), unreliable small-n metrics (S5), the share not being approved for PHI (T1), no worker infrastructure (T2). (N)
17. **Order:** Phases 0 → 10 (M). The synthetic-only Phases 1–8 can run while approvals (K) are pending. Milestone validations come at Phases 4, 6, 8 and 9.

## Decisions needing your approval (priority order)
1. **Confirm the baseline:** `3466ecb` (code `ee1bd97`), not `main`.
2. **Allow pushing** `experimental/windows-university-vault` to GitHub, and creating the separate worktree folder.
3. **Processing model:** Linux workers as primary (recommended), versus a WSL2-only workstation setup.
4. **Central database:** PostgreSQL behind an API, and who hosts it (university DBaaS?).
5. **Start the university governance requests** (K): especially whether the share may hold identifiable DICOM, or whether a de-identified vault is required.
6. **Migrate existing processed outputs instead of regenerating them** (protects the existing calls), with regeneration only via an equivalence study.
7. **Role model additions:** adjudicator, model approver (two-person rule), identity custodian.
8. **Removal list for the experimental branch** (I §drive features). The stable Mac app keeps them, including Emergency eject.
9. **Retention periods** (J §3).
10. **Fix the known baseline bugs** (`_dil` NameError, `.tmp` race, `check_app_image_ml`) in the experimental branch, and decide whether to report or backport them to stable separately.
11. **Permission to run the isolated test suite** in a provisioned environment (Phase 1). It was not run in this audit.

## What was not verified [U]
The state of the user's Mac (uncommitted work, installed build, real data inventory), the actual test results at `ee1bd97` (HANDOVER claims 637/637), native-Windows behaviour of every third-party tool, and all university infrastructure facts.

---

## Planning stage 2: revised plan summary (2026-11-30)
- **Baseline vs GUI build:** the protected scientific baseline is `3466ecb240c54aaa0b1483bdba78d4a417c9af7e`. The reported final GUI build is `ee1bd97` (its code parent). The two are recorded separately (U: D1, D2).
- **Isolation done:** the experimental branch is pushed at the baseline and the separate worktree is created. The before/after ref comparison shows no protected ref changed (P §5).
- **Processing workflow:** submit → queue → claim (lease) → stage and verify inputs → run the unchanged pipeline → stage outputs → validate → atomic publish. It includes cancellation, crash/lease recovery, retry with a method choice, and delivery by content hash (**R**).
- **Vault security:** a Tier A/B/C model (the share is Tier B, de-identified, until approved), a PS3.15 de-identification profile with geometry preservation verified by test, a separate identity store, encryption, RBAC through service-account writes, a hash-chained audit, PITR plus snapshot DR. Periods are left to governance (**E §5–11**).
- **Existing outputs:** migrated with a per-study provenance bundle (source hashes, outputs, candidate fingerprints, annotations, versions and parameters). Never regenerated (**T**).
- **Science frozen:** ALBUS, NOX, LUMOS, PERCIVAL CORE, Pensieve and SHADOW responsibilities unchanged. No retuning, retraining, threshold or ground-truth changes (**T**, D8).
- **Bugs (S):**
  1. `_dil` is unbound when there are no cortex labels (a 1-line output-neutral fix plus a scientific decision on cortex-less studies).
  2. The original `patients.json.tmp` race is already fixed in `safe_json.py`, but the same pattern remains in `write_results_file`/`ai_backfill`, `/api/vset` and others.
  3. The test snapshot counts `*_score_ai.json` files that the app creates at start-up. This is most likely a test defect.
- **Dependency map:** **T**. **Decision register:** **U**. Retention suggestions are withdrawn (D15).
