# B. Latest Percival Version Discovery Report

## 1. Sources inspected [V]
- 17 remote branches, 1 tag (`percival-v5.25-dev-20261125` → `0cb269d`), and 0 GitHub releases (the releases API returned nothing). App zips are built locally into `~/PERCIVAL_releases` and are not in git (HANDOVER §4).
- Commit graph of all refs. Read in the baseline: `CLAUDE.md`, `cSS_pipeline_v4.13/HANDOVER.md` and `docs/implementation_2026-11-28/ARCHITECTURE_REPORT.md`.

## 2. Candidate baselines

| Ref | Commit | Date | What it is | Verdict |
|---|---|---|---|---|
| `main`, `release/v5.14`, session branch | `3bbfa14` | 11-19 | v5.14 cSS Pipeline app plus the experimental unified score. It has no Percival engines (no ALBUS/NOX/LUMOS/Pensieve split) | Obsolete. Despite its name, `main` is **11 days and ~100 commits behind** |
| `experimental/unified-gui` | `6f0ca44` | 11-20 | v5.14.2-rc5 UX redesign | Superseded |
| `feature/unified-score-ml-integration` | `5bca173` | 11-21 | v5.24 unified learning engine | Ancestor of the baseline |
| tag `percival-v5.25-dev-20261125` | `0cb269d` | 11-25 | v5.25-dev setup-wizard fix | Ancestor. 62 commits older than the baseline |
| `claude/pensive-brahmagupta-09dlhu` | `335951f` | 11-26 | One audit document on a side branch | Its content was verified and absorbed into the baseline (`docs/AUDIT_pipeline_2026-11-26_VERIFICATION.md`) |
| **`claude/phase0-safety` = `claude/css-detection-audit-2esnbb`** | **`3466ecb`** (code `ee1bd97`) | 11-30 | Percival v5.25-dev: ALBUS→NOX+LUMOS→PERCIVAL CORE, validation 2.0, encrypted identity vault, Pensieve move, Data Vault, Transfer engine, final GUI | **Canonical baseline** |
| `experimental/*` (structural, 3d, morphology, phase2, unified-score) and `fix/*`, `phase1/*`, `baseline/v5.11.0-phase1` | various | 11-12…11-19 | Feature branches | All older, and merged into the line that leads to the baseline |

How the choice was made: the baseline holds the most complete scientific pipeline and the newest commits, and the HANDOVER names it the working branch. Its handover reports an isolated suite of **637/637 pass** at `ee1bd97` [V as a claim in the HANDOVER; **not re-run here**, because the conda `css` environment and FreeSurfer are absent from this container and installing them is not allowed]. The newest code build is `Percival_v5.25-dev_ee1bd97.zip` (sha256 `62753bd4…d637`, per the HANDOVER).

## 3. Differences: main (v5.14) → baseline (v5.25-dev)
- **Added:** `unified_engine/uengine/` with `percival/` (meta, nested, validation, cnn, learners, component_api), `imaging/`, `transfer/` (journaled transfers with SHA-256 checks), `storage/`, `setup/`, `pensieve*.py`, `shadow_governed.py` and `identity_service.py`. Also new: the app GUI modules (`percival_gui.py` at 170 KB, `css_app.py` at 258 KB), `keystore.py` (macOS Keychain), `pensieve_move.py`, `drive_mount.py`, `albus_redetect.py`, the reviewer with Stage 1a/1b outlines, and the Obsidian & Parchment GUI.
- **Removed in the baseline:** the Unified and Fusion components, the CORE fixed-weight baseline, and the Shadow Lab demo.

## 4. Known open problems in the baseline (from the HANDOVER; not re-verified)
- `detect_css.py` raises a NameError (`_dil`, line 647) on `uengine` synthetic-image studies. Phantom_v4 studies run.
- `jsave` uses one shared `.tmp` name, so two threads saving at once can collide (ai_backfill FileNotFoundError).
- `tests/check_app_image_ml.py` fails its "byte-identical inputs" check.
- Legacy and disconnected modules remain: `uengine/{albus,nox,lumos,percival_core}.py`, `transfer_manager.py`, `unified_transfer_engine.py`, `patient_split.py`, `/api/wizard|migration|legacy/*`, and hidden prototype screens.
- `start_fresh.sh` hard-codes `/Users/<user>/percival_code_only/...`.
- The external drive hung on 2026-11-28, so the drive-bound tests were not re-verified.
- v002 model: not accepted (test calibration slope 2.31). Patient-level AUC is unreliable (n = 14).
- Missing components: the deep-learning segmentation (planned), Stage 2 and 3 of the extent work, and per-cohort test metrics.

## 5. Unknowns [U]
- Uncommitted work on the user's Mac.
- Whether the installed app on the Mac is the `ee1bd97` build.
- The contents of `~/PERCIVAL_audit_2026-11-27/` and `~/PERCIVAL_GUI_REDESIGN_PHASE1/`, which are outside the repo.
