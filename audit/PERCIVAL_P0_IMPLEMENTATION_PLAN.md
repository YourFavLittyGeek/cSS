# PERCIVAL — P0 Implementation Plan

| | |
|---|---|
| Date | 2026-12-03 |
| Implementation branch | `claude/percival-p0-implementation` (new; worktree `~/Projects/cSS-p0`) |
| Base | `0722a2c` = `claude/phase0-safety` = `origin/claude/css-detection-audit-2esnbb` (production, unchanged) |
| Audits read in full | `audit/PERCIVAL_MASTER_SCIENTIFIC_AUDIT.md` (Phase 1, last change `e92f0f5`) and `audit/PERCIVAL_PHASE2_IMPLEMENTATION_BLUEPRINT.md` (Phase 2, `d99d85c`), both from `origin/claude/percival-scientific-audit-p4b8js` and copied unchanged onto this branch |

Labels: **[FACT]** checked on this machine or in the code during this session · **[HYP]** hypothesis · **[REC]** recommendation · **[DESIGN]** design choice.

---

## 1. Verified repository and branch state [FACT]

| Item | State |
|---|---|
| Repository | `github.com/YourFavLittyGeek/cSS` (remote `origin`) |
| Production working folder | `~/percival_code_only` = git worktree on `claude/phase0-safety` at `0722a2c`. Working tree clean (only the three untracked files that HANDOVER says must never be committed). **Not modified.** |
| `~/Projects/cSS-unified-score-ml` | Shares the **same** worktree metadata as `~/percival_code_only`. Its files date from 2026-11-22, so `git status` there shows about 370 "changes". These are stale files, not new work. HANDOVER §1 says never modify that folder. **Not modified.** |
| `~/Projects/cSS` | Main checkout on `claude/css-detection-audit-2esnbb` at old `7936c16` (192 behind). Not modified. |
| Production head | `origin/claude/phase0-safety` = `0722a2c` (2026-12-02 16:14 −0500, "HANDOVER: 6605a2f"). Identical to the default branch. |
| Has production moved past `0722a2c`? | **No.** Both audits therefore apply to the current code without adjustment. |
| Audit branch | `origin/claude/percival-scientific-audit-p4b8js` = `d99d85c`. Three commits on top of `0722a2c` (`77b4f5a`, `e92f0f5`, `d99d85c`), all documentation. |
| Other new remote branches | `claude/percival-model-tal-research-f9foke` (`5278890`, isolated TAL research) and `experimental/windows-university-vault`. Neither touches the production path. |
| Tags | `baseline_pre_fix_20231123`, `nox37-experimental-baseline`, `percival-v5.25-dev-20261125` |
| Uncommitted user changes | None in the production folder. Nothing was reset, cleaned or stashed. |

---

## 2. Current production architecture (from the code at `0722a2c`) [FACT]

This is unchanged from Phase 1 §2.2 and was re-checked where P0 depends on it.

- `app/css_app.py:103`: `PIPE_ENV = CSS_V53=1 CSS_ZONE2=1 CSS_CONF=1`.
- `scripts/detect_css.py` (ALBUS). The rule cascade `exclusion()` / `exclusion_v4()` is at lines 1137–1215. It is **first-match**: only the first rule that fires is written to `review/<ID>_excluded.csv` (`reason` = text, `rule_version` = `E<n>@<ver>`).
  - The v5.3 rules E12–E27 are switched off per study when no T1 anatomy exists (`detect_css.py:273`).
  - `_band`, the input to E12, is **not** written to any CSV.
- E30 is active only if all three hold: `{CSS_BASE}/review/confidence_model.json` exists, `CSS_CONF=1`, and `cut_method == "lopo_min"` (or `CSS_CONF_ALLOW_OPTIMISTIC=1`) (`detect_css.py:1141`, `:1242-1247`). **Verified in the source.**
- `unified_engine/uengine/percival/meta.py:705` `train_cycle()` always calls `evaluate_test()` on the locked test rows (`:819`). Acceptance is gated separately by `app/percival_gui.py:2591` `test_reuse_gate()`.

---

## 3. Main scientific weaknesses that P0 addresses (from both audits)

1. The rule cascade's cost in lesions has never been measured (Phase 2 §B.2 withdrew the 15–22 % estimate).
2. E30 and the E12–E25 thresholds were fitted on M02–M11. Whether those patients overlap the Percival test group is unverified (Phase 2 §E).
3. The locked test group is computed in every training cycle and has been consulted repeatedly. It behaves as internal validation, not as a lockbox (Phase 2 §N.2).
4. The reference standard is candidate-assisted and single-reader. It has no completeness attestation and no free read (Phase 1 §9, Phase 2 §L).

---

## 4. The existing 117-examination review infrastructure (first inspection, read-only) [FACT]

| Record | Location (in `~/Percival_project/review/`) | Count |
|---|---|---|
| Final review (one per exam, designated expert reader) | `<ID>_final_<reviewer>.json` | **117** (Study-001 … Study-126, codes with gaps) |
| Candidate calls by the expert | `<ID>_calls_<reviewer>.csv` | 117 |
| Event journal (blind ids, every call with file sha) | `<ID>_events_<reviewer>.jsonl` | 117 |
| Review log | `<ID>_review_log.csv` | 107 |
| ALBUS kept / excluded lists + masks | `<ID>_candidates.csv/.nii.gz`, `<ID>_excluded.csv/.nii.gz` | 117 |
| Detector manifest (version, switches, frozen thresholds, input sha256, environment) | `<ID>_manifest.json` | 117 |
| Missed-cSS marks (expert-identified detector misses) | `<ID>_missed_by_<reviewer>.csv` (+ effective `<ID>_missed.csv`) | 26–27 studies, 90 rows (88 active, 2 deleted) |
| Expert-corrected outlines | `<ID>_refmask_by_<reviewer>.nii.gz` + `.jsonl` log (Dice / HD95 against extent and core) | 27 studies |
| ALBUS extent outlines | `<ID>_candidates_extent.nii.gz`, `<ID>_extent.json/.csv` | 114 |
| Outline ratings | `<ID>_outline_by_<reviewer>.jsonl` | 1 file |
| Excluded-object rule audit | `<ID>_rule_audit.csv` | 117 |
| Re-read history | `review/call_history/<ID>/` | several |
| Patient grouping (pseudonymous UUID), partition, dataset use | `percival/eligibility/current.json`, `percival/split/v00*.json`, `percival/datasets/ds00*.json`, `percival/registry/v00*/model.json` | — |
| Test consultations | `percival/split/test_consultations.jsonl` | 3 (v001 → M1, v002 → M3, v003 → M4) |

First facts that shape the plan:
- **All 117 final reviews**: `read_mode = validation`, `read_phase = initial`, `ai_visible = false`, `meter_visible = 0`.
- **All 90 missed marks**: `context = candidate_review`, `read_phase = initial`.
- No record of a candidate-free whole-scan read (Phase A) exists.
- **All 117 detector manifests**: `pipeline_version v4.18`, `CSS_V53=1 CSS_ZONE2=1 CSS_CONF=1`, `confidence.model = false`, `exclusion_applied = false`. **E30 never applied to any of the 117 lists.** 94 studies ran with T1 anatomy (v5.3 rules active) and 23 SWI-only (v5.3 rules off).
- `review/confidence_model.json` is **absent** from the live project. No `confidence_model.json`, `production_models.json`, `evaluation_studies.txt` or M02–M15 study file exists anywhere under the home folder (searched to depth 6). The external drive `/Volumes/Percival` is **not mounted**.
- `detect_css.py` is unchanged between `f3c7db6` (the earliest build seen in the manifests) and `0722a2c`. The 117 lists were made by the current production detector code.
- The missed-mark save bug was fixed in `01e95bc` (2026-11-25 20:49). The first saved mark is from 2026-11-25 23:41. Exams finalised before that may have lost marks.

---

## 5. P0 tasks, files and acceptance criteria

All new code is **additive**. Production defaults are unchanged.

| WP | Deliverable | Files (new unless stated) | Acceptance |
|---|---|---|---|
| P0.1 Provenance | Read-only provenance tool. It inspects the E30 model, the E12–E25 provenance, linked studies, partitions, test consultations, model registry and dataset exposure. Output uses hashed patient keys only, and classifies each finding as confirmed / potential / no overlap detected / incomplete. | `scripts/audit_provenance.py`, `tests/test_audit_provenance.py` | Synthetic fixture test passes. Run on the Mac writes a report. **No write inside the project** (sha256 fingerprint of the inspected files before and after). |
| P0.2 117 recovery | Read-only recovery tool: per-exam inventory, machine-readable manifest (JSON + CSV), missed-mark inventory with source-supported miss classes, corrected-outline inventory, eligibility per engine, free-read status | `reference_audit/117_review_recovery/recover_117.py`, `RECOVERY_INVENTORY.md`, `manifest_117.json`, `manifest_117.csv`, `missed_marks_117.csv`, `corrected_outlines_117.csv`, `FREE_READ_REQUIREMENT.md`; test `tests/test_recover_117.py` | Every figure comes from the records. Missing → "missing" / "unknown", never negative. Project fingerprint unchanged. |
| P0.3 Rule module | Pure re-implementation of `exclusion_v4` with production order, first match, reasons, explicit and counterfactual evaluation. Constants are checked against `detect_css.py` by AST (no execution) and against the manifests' `frozen_rules`. | `scripts/albus_rules.py`, `tests/test_albus_rules.py`, `reference_audit/tools/rule_parity.py` | **100 % first-match parity** on all 117 real `candidates.csv` + `excluded.csv` (kept rows → no rule; excluded rows → the same `rule_version`). Known unobservable input (`_band` → E12) reported explicitly. `detect_css.py` byte-identical. |
| P0.4 Counterfactual | (a) In-memory arms over recorded rows: all predicates per object, rule-only, leave-one-out, groups, plus the expert-identified-miss floor. (b) Clone mode for arm B (`CSS_KEEP_ALL=1 CSS_SOFT_GATES=1`) on an APFS clone, never in the live project. | `reference_audit/tools/rule_counterfactual.py`, `tests/test_rule_counterfactual.py` | Starts only after P0.3 parity. Live fingerprints unchanged. Reports "floor, candidate-assisted" and never sensitivity when no Phase-A reference exists. |
| P0.5 Lockbox | Sealed-lockbox registry (salted patient hashes, plan hash), a guard that refuses lockbox patients in `train_cycle` / nested / Shadow rows, a one-time authorised evaluation CLI with an append-only event log, and the historical test-group status (internal validation) | `unified_engine/uengine/percival/lockbox.py`, `tools/lockbox_evaluate.py`, a **guard call** in `meta.train_cycle` (inert while no lockbox is sealed), `tests/test_lockbox.py` | Without a sealed lockbox: behaviour identical (existing tests pass). With one: a lockbox patient in the rows → refused. CLI refuses without plan and model hash, and refuses a second run. |
| P0.6 Reference workflow | Phase A / Phase B / adjudication record schema and validators (missing ≠ negative, uncertain kept, per-hemisphere attestation, non-assessable hemispheres). Worklist of exams that need Phase A, built from the recovery manifest. | `reference_audit/reference_standard/schema.py`, `workflow.py`, `PROTOCOL.md`; `tests/test_reference_standard.py` | Validator tests. No labels created. |
| P0.7 Readiness | ALBUS / NOX / LUMOS readiness from the recovery manifest | `audit/PERCIVAL_MODEL_READINESS_117.md` | Every number traceable to `manifest_117.json`. |
| Reports | Implementation report and Mac handover | `audit/PERCIVAL_P0_IMPLEMENTATION_REPORT.md`, `audit/PERCIVAL_P0_MAC_HANDOVER.md` | — |

### Files that must remain untouched
- `scripts/detect_css.py`, `scripts/css_confidence.py`, `scripts/fit_confidence.py`, `app/css_app.py` (`PIPE_ENV`), every production threshold, `review_web.py`.
- Everything in `~/Percival_project` (MRI, `review/`, `percival/`, `app_data/`, `private/`), `/Volumes/Percival`, `~/percival_code_only`, `~/Projects/cSS-unified-score-ml`.
- Partitions (`percival/split/*`), the registry, datasets, eligibility files and test consultations.

---

## 6. Decisions deferred to the project owner (not taken in P0)

| # | Decision | Why it needs the owner |
|---|---|---|
| D1 | Disable E30 in production (`CSS_CONF=0`) | Production configuration. The provenance tool shows E30 was inert for all 117 exams, so the decision is not urgent. |
| D2 | Remove `evaluate_test` from `train_cycle` and re-designate the historical test group as internal validation in the app | Production behaviour and partition semantics. P0 provides the guard and the classification only. |
| D3 | Convert hard rules to soft features | Needs P0.4 evidence on a Phase-A reference. |
| D4 | Start Phase-A free reading on the subset listed in `FREE_READ_REQUIREMENT.md` | Clinical reading time. |
| D5 | Record `_band` (E12 input) in the detector output | Detector change. Recommended for P1. |

---

## 7. Mac-specific operations

- Python: `~/miniforge3/envs/css/bin/python` (numpy, pandas, nibabel).
- Read-only tools open project files read-only; SQLite is opened with `mode=ro`.
- The clone counterfactual uses `cp -c` (APFS clone) into a scratch folder. The pinned detector runs there.
- The 96 exams moved to the Pensieve store have their MRI on `/Volumes/Percival`, which is **not mounted**. Those MRIs are "inaccessible" until the drive is connected. Their `review/` records stay on the Mac.
- Never touch ports 8765–8773, 8800, 8830 or 8831. Tests run only through the isolated runner.

## 8. Privacy and security

- Reports carry study codes and **salted hashes** of the pseudonymous patient UUIDs, never MRN, name or accession.
- The identity vault (`private/identity_vault.local.enc`, Keychain key) is **not** decrypted by any P0 tool. Joins use the pseudonymous patient UUIDs already present in the eligibility and split files.
- Reviewer file names include the reader's name. Committed reports refer to "the designated expert reader (R1)".
- Nothing is sent to any external service.

## 9. Rollback

- Every change sits on `claude/percival-p0-implementation`. Production is untouched. Rollback means not merging, or `git revert <sha>` per milestone commit.
- The only edit to an existing production file is the inert lockbox guard in `meta.py`. It is a no-op without `percival/lockbox/sealed.json`, and reverting it is a single commit.

## 10. Dependencies and blockers

- The M02–M11 source project and E30's `confidence_model.json` are **not on this Mac**. The E12–E25 overlap verdict can only be "incomplete provenance" unless the owner locates that project (it may be on the external drive or another computer).
- Phase-A reference lesions do not exist. Lesion-loss and sensitivity figures can only be a **floor** from candidate-assisted missed marks.
- MRI for 96 exams is on the unmounted drive. The clone counterfactual needs it.

## 11. Expected final build

The branch `claude/percival-p0-implementation` with the tools, tests and reports above. The read-only tools are executed on this Mac against `~/Percival_project` and their outputs committed as aggregate reports (study codes and hashes only). Clone-mode counterfactual commands are documented for later execution.
