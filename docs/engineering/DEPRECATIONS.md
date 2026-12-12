# Deprecation register

Retired code stays reversible: it is either kept behind a refusal / null-object guard, or removed from the tree and recoverable from
git history (commit `81d9bd4` is the last commit that contains every retired item unchanged). Machine-readable summary:
`unified_engine/uengine/legacy_guard.py: RETIRED` (shown in PERCIVAL › System).

| # | Module / item | Replacement | Retired | How it is retired | Deletion condition |
|---|---|---|---|---|---|
| 1 | uScore separate scorer: in-app train, freeze, cohort score, held-out evaluation, app screen (`app/unified_gui.py`, `unified_score/uscore` model part) | PERCIVAL Decision Engine (`uengine/percival/meta.py`); x1–x5 extractors kept as NOX inputs | 2026-11-24 | app train / freeze / score-all refuse (`retired`); CLI only with `--research-unverified` (stamped); screen labelled "retired prototype" | when no saved uScore model is needed for comparison and `check_heldout_protection.py` is ported to the Decision Engine's locked test cohort |
| 2 | Shadow Lab fixed trials (`uengine/shadow_lab.py`) and `governance.py` promotion / rollback | SHADOW (`uengine/shadow_governed.py`) + component registry (`uengine/percival/component_registry.py`) | 2026-11-24 | trials synthetic-only (no label reads), labelled `SYNTHETIC DEMONSTRATION`, never "replicated"; `promote_proposal` / `rollback` evaluate for the record and refuse; no 'active' record, no legacy PENSIEVE or Vault write; null memory / Vault by default | when the SHADOW GUI no longer offers the demonstration and its tests are retired |
| 3 | CORE fixed-weight engine (`uengine/percival_core.py`) | kept: labelled comparison baseline | 2026-11-24 | off by default (`features.experimental_core`); output only under `experimental_core`; inputs are the candidate's real NOX measurements (missing → `unavailable`, no invented defaults); never writes the PERCIVAL score | never deleted while it is a reported baseline |
| 4 | legacy ALBUS / NOX engines (`uengine/albus.py`, `uengine/nox.py`), LUMOS Vault loader (`lumos.py _load_active_checkpoint`) | ALBUS = `detect_css.py` + `albus_detection.py`; NOX = detector measurements + x1–x5; LUMOS = `LumosImageIntelligence.from_percival_model` | 2026-11-24 | REMOVED 2026-12-12 (user request): the three modules and the tests that only exercised them are deleted; their CORE caller was already removed 2026-11-28 | done (recover: `git checkout 6efde11 -- <path>`) |
| 5 | legacy PENSIEVE sqlite writers and GUI tiles (`uengine/pensieve.py` writers, `/api/percival/pensieve`, `/api/percival/pensieve_query`) | `uengine/pensieve_index.py` (per project, rebuilt from authoritative records) | 2026-11-24 | reviewer writes removed (architecture integration); routes answer `retired` + the index summary; module kept for its own tests | when `tests/test_pensieve.py` and the other legacy tests are ported to `pensieve_index` |
| 6 | older prototypes: Stage-1 shadow-mode engine (`uengine/shadow.py`, `run_engine.py`), synthetic image model (`uengine/synthetic.py`, `train_demo.py`), gate-locked `uengine/unified_fusion.py`, `scripts/train_ranker.py`, `scripts/classify_surface_patches.py` | PERCIVAL Decision Engine | 2026-11-24 | kept: still read by tests and tools (`check_ranker`, `check_v52`, `check_v511`, `test_fusion`, `ml_component`); research guards (`label_guard`, `research_only`) unchanged | archive when no test, tool or import reads them |
| 7 | frozen app bundles in the repository (`app/mac/cSS Pipeline.app`, `docs/gui_v514/rc1–rc5/dist`) | `install.sh` (backup first) / `tools/build_percival_dev_app.sh` from the current tree | 2026-11-24 | removed from the tree (654 files); `app/mac/START_HERE.txt` explains why. The old launcher copied the frozen, pre-Phase-3 code into `~/css_project/app` with `rsync --update` at every start | done (recover: `git checkout 81d9bd4 -- <path>`). An installed `/Applications/cSS Pipeline.app` is not touched |

Readers checked before retiring (imports, API routes, GUI, tests): see the commit message of the Stage 1 commit.

**Older storage system, removed 2026-12-12 (user request).** The pre-Phase-1 copy paths that the Pensieve move
(`app/pensieve_move.py`) and the verified transfer engine (`uengine/transfer/`) replaced are deleted: `uengine/staging.py`,
`uengine/pensieve_backup.py`, the `UnifiedTransferEngine` class (only `compute_sha256` and `flush_durability` remain in
`unified_transfer_engine.py`), the workspace stage / archive / queue flow, the transfer-manager queue, `TransferQueueManager`,
`VolumeWatcher`, sync execution and the disabled migration executors. Their API ops already answered `retired` and still do.
Read-only parts stay (sync preview, migration plans, transfer policies and queue view). Recover with
`git checkout 248cf03 -- <path>`.
