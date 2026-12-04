# PERCIVAL: P1 merge checklist

**Merge:** `claude/percival-p1` (it contains P0, `claude/percival-p0-implementation`) into `claude/phase0-safety` (production 0722a2c).
- A merge commit only: no rebase, no squash, no force.
- **The merge waits for the owner to type exactly "MERGE P1"** after the free-read walk-through. The walk-through must run on an exam outside the 55, with no AI output visible.
- The Study-029 candidate-18 adjudication is **pending owner review** and does not block the merge.

## 1. What stays the same for the user

- **The existing 117 lists are unchanged.** No exam is re-processed or re-labelled. Lists written as v4.18 are still read as v4.18.
- **The new detector applies only to newly processed exams,** unless the owner asks for re-processing.
- **Production behaviour is fully recoverable:** with every new flag off, the detector is byte-identical to 0722a2c on 26/26 marked exams. See `audit/p1_results/p1_merge_verify.json`.
- **The reviewer on an existing list** looks the same except for a new "Priority" column, which shows "—":
  - no flag marks (old lists have no soft-rule columns);
  - no display budget (the budget applies only to soft-rule lists).

## User-visible changes

These apply to newly processed exams only. Details and rollbacks are in section 2.

**Outlines (extents) of non-flagged objects: fixed in albus-extent/1.2. Verification is complete on 24 of 26 exams; 2 are pending.**
- **Reason for the change:** under refine 1.1, excluded objects were growth barriers, and soft-rule flagged objects competed for voxels instead. On the 26 marked exams, 102 of 532 production objects changed outline: Dice below 0.95, 42 below 0.80, lowest 0.45, total −5.6 %. No lesion changed class. This is recorded in `p1_merge_verify.json` → `extent_v11`.
- **1.2 rule:**
  - flagged objects are barriers for the non-flagged ones, exactly like excluded objects in production;
  - each flagged object then gets its own outline under the same rule;
  - its walls are the non-flagged cores and outlines plus the excluded objects;
  - with no flagged objects the output is byte-identical to 1.1.
- **Result, (a) production flags vs (b) new defaults:**
  - 24 exams: all **515 of 515** production objects have Dice = 1.0 and identical volume;
  - 1,074 flagged objects got their own outline (17 keep only their core, enclosed by production outlines);
  - flagged outlines overlap production outlines in 0 voxels;
  - 0 lesion class changes.
- **Pending:** Study-121 and Study-122 (17 production objects) were blocked because the Pensieve drive was not mounted. They must be run before this item can be removed.
- **Existing extents:** stored 1.1 extents stay current for lists without flagged objects, so the 117 existing extents are not recomputed.

**With D2 on, every new model is registered as experimental; making one active requires an explicit override.**
- Acceptance gives the reason "D2: no independent test evaluation in training cycles; acceptance needs a sealed lockbox evaluation or a recorded owner override".
- Model Center refuses activation without an override and a reason.

**Lists, reviewer and training:** see section 2, items 3, 4 and 6.

## 2. Defaults that change for the user, and how to roll each back

All of these affect newly processed exams only.

**1. D1: E30 confidence rule off**
- Where: `app/css_app.py` `PIPE_ENV`, `CSS_CONF="0"`.
- What the user sees: E30 never excludes an object. The confidence percentage is still recorded when a model exists. Today there is no confidence model, so nothing changes in practice.
- Rollback: setting `"d1_conf_off": false`, which turns E30 back on and changes nothing else.

**2. D5: E12 inputs recorded, v4.19**
- Where: `PIPE_ENV`, `CSS_E12_INPUTS="1"`.
- What the user sees:
  - two columns are appended last to both lists (`e12_first_pass_mm3`, `e12_band`);
  - shown rows read `rule_version` v4.19;
  - the manifest records `detector_version` v4.19.
- Rollback: setting `"pipeline_defaults": "production"`.

**3. Soft rules, ordering only**
- Where: `PIPE_ENV`, `CSS_SOFT_RULES="1"` and `CSS_SOFT_RULES_ORDER="1"`.
- What the user sees:
  - Only the hard set removes objects: E1, E16, the generation gates, and a registration failure (the detector stops, exit 5).
  - Objects that another rule would have excluded stay in the list, flagged and listed below the unflagged ones.
  - New columns: `rule_flags`, `soft_rule_first`, and `rm_*` margins.
  - On the 26 marked exams the list grew from 20.5 to 66.5 objects per exam.
- Rollback: setting `"pipeline_defaults": "production"`.

**4. Reviewer marks and display budget**
- Where: `scripts/review_web.py` and `review_web.html`.
- What the user sees, on soft-rule lists:
  - flagged objects carry ⚑, and the tooltip names the rule;
  - objects ranked above 50 are behind one "Show N below budget" button (pressing → on a hidden object also reveals them);
  - the Candidates tab has a Priority column;
  - none of this appears in a blind or validation read.
- Rollback: environment `CSS_REVIEW_BUDGET=0` removes the budget; `git revert` of the reviewer files removes the marks.

**5. E22 stays soft**
- Where: no code change.
- What the user sees: E22 flags objects but does not delete them.
- Why: (a) 1 marked lesion would be lost, so the owner rule kept it soft.
- Rollback: not needed.

**6. D2: no test-partition evaluation inside a training cycle**
- Where: `uengine/percival/meta.py`, `d2_enabled()`, now on unless `CSS_PERCIVAL_D2=0`.
- What the user sees:
  - training no longer reports metrics on the locked test group; it reports an internal development-only check;
  - stored test blocks are labelled "historical, not independent";
  - the LUMOS second-look gate reads "not ready" without a held-out check;
  - every new model fails acceptance with the D2 reason, so it is registered as experimental and activation needs an explicit override with a reason.
- Rollback: environment `CSS_PERCIVAL_D2=0`.

**7. Registry v1.1**
- Where: `uengine/percival/registry_measurements.py`.
- What the user sees:
  - x2 is no longer computed;
  - pial distance and bank share are labelled registration-sensitive;
  - the three accepted representatives are recorded.
- Recorded only: no rule, score or model uses these.
- Rollback: `git revert`.

**8. Detector pins**
- Where: `provenance.py`, `albus_measure.py`, `detect_css_ridge3p.py`, `test_albus_rules.py`.
- What the user sees: ALBUS re-detection and the ridge3p runner accept the new detector (c2add886…) and refuse the old one.
- Rollback: `git revert`, which restores c15b29f6.

**9. Free-read mode, from P0/P1**
- Where: `scripts/free_read_web.py`, `free_read.html`.
- What the user sees: a separate free-read page with no AI output. The existing reviewer is unchanged by it.
- Rollback: `git revert`.

**10. Lockbox, from P0**
- Where: `uengine/percival/lockbox.py`, `tools/lockbox_evaluate.py`.
- What the user sees: nothing until a lockbox is sealed.
- Rollback: `git revert`.

**How to apply a settings rollback.** Settings live in `$CSS_BASE/app_data/settings.json`.
1. Quit the app.
2. Add the key.
3. Start the app again.

**Full rollback of the deployment:** see section 5.

## 3. Every changed file (against production 0722a2c)

**Detector and rules**
- `scripts/detect_css.py` (M): D5 columns + v4.19, soft-rule switches.
- `scripts/albus_rules.py` (A): rule predicates, `READABLE_RULESETS`.
- `scripts/albus_measure.py` (M): pin.
- `scripts/detect_css_ridge3p.py` (M): pin.

**App**
- `app/css_app.py` (M): new `PIPE_ENV` defaults, `PIPE_ENV_PRODUCTION`, `pipe_env()`.
- `app/percival_gui.py` (M): D2 labels.

**Reviewer**
- `scripts/review_web.py` (M): `cand_priority`, budget.
- `scripts/review_web.html` (M): flag marks, budget button, Priority column.
- `scripts/free_read_web.py` (A), `scripts/free_read.html` (A): free-read mode.
- `scripts/audit_provenance.py` (A).

**Engine**
- `unified_engine/uengine/imaging/refine.py` (M): albus-extent/1.2.
- `unified_engine/uengine/provenance.py` (M): pin + pin history.
- `unified_engine/uengine/percival/meta.py` (M): D2.
- `unified_engine/uengine/percival/registry_measurements.py` (A): registry v1.1.
- `unified_engine/uengine/percival/lockbox.py` (A).
- `unified_engine/uengine/percival/nox_extent_validation.py` (M).
- `tools/lockbox_evaluate.py` (A).

**Audit tools** (read-only on the project): `reference_audit/tools/`
- `clone_reconcile.py`, `mark_attribution.py`, `p1_analysis.py`, `p1_clone_runs.py`, `p1_merge_verify.py`, `p1_extent_verify.py`, `registry_icc.py`, `rule_counterfactual.py`, `rule_parity.py`, `vault_m_overlap.py`
- all added.

**Reference standard and recovery**
- `reference_audit/reference_standard/`: `PROTOCOL.md`, `schema.py`, `workflow.py`.
- `reference_audit/117_review_recovery/`: `recover_117.py`, `RECOVERY_INVENTORY.md`, `FREE_READ_REQUIREMENT.md`, manifests and summaries.
- Study codes and counts only.

**Tests, added**
- `test_albus_rules`, `test_clone_reconcile`, `test_free_read`, `test_lockbox`, `test_mark_attribution`, `test_p0_readonly_tools`
- `test_p1_analysis`, `test_p1_d2`, `test_p1_detector`, `test_reference_standard`, `test_registry_measurements`
- `test_extent_v12`, `test_review_priority`, `test_rule_counterfactual`, `test_vault_m_overlap`

**Tests, modified**
- `test_extent_v11` (version string), `test_albus_redetect`, `test_balanced_test_group`, `test_lumos_missed_marks`, `test_validation_m1`.
- These now run their legacy test-partition checks with `CSS_PERCIVAL_D2=0`.

**Audit documents and results**
- `audit/PERCIVAL_*.md`, including this checklist.
- `audit/p0_results/*`, `audit/p1_results/*`.

## 4. Verification before merge

**Parity, flags off.** Fresh clones of the 26 marked exams; Study-121 and Study-122 from Pensieve, sha256-verified.
- 26/26 byte-identical to 0722a2c.
- Compared: candidates and excluded CSVs, both label volumes, and the dropped list.

**New defaults**
- 0 lesions lost (18/18 production-shown lesions still shown).
- 7 lesions added: 6 within K = 50, all through flagged objects.
- 532/532 production objects identical.

**Extents, (a) production flags vs (b) new defaults:**
- 1.1: 102 of 532 objects changed (the reason for 1.2).
- 1.2: 515 of 515 identical on 24 exams; Study-121 and Study-122 pending (Pensieve drive not mounted).
- Flagged outlines never overlap production outlines.

**E22 data**
- (a) = 1 marked lesion would be removed;
- (b) = 58 objects (2.23 per exam);
- decision: soft.

**Live project:** review/ and work/ were fingerprinted before and after every detector run and overall. 0 changes.

**Full isolated suite (`tests/run_isolated_suite.py`, final code, run once on its own):**
- 840 tests run: 0 failures, 0 errors, 0 skipped.
- Isolation PASS: 0 live fingerprints changed.
- The 3 earlier detector-pin failures now pass: `test_albus_redetect` (2) and `test_ridge3p` (1).

**Privacy check** on every committed file:
- no MRN, names, accession numbers or dates of birth;
- no `/Users/` paths;
- study codes only.

## 5. After "MERGE P1" (not before)

1. Merge `claude/percival-p1` into `claude/phase0-safety` with a merge commit, then push.
2. Record the current commit of `~/percival_code_only`. This is the rollback point.
3. Check that no app instance is running.
   - Ports 8765–8773, 8800, 8830 and 8831 are never killed.
   - If any of them is in use: stop and tell the owner.
4. Update the checkout to the merge commit (fast-forward / checkout; no reset).
5. Start the app once and confirm it opens the project.
6. **Rollback of the deployment:** `git -C ~/percival_code_only checkout <recorded commit>` with the app closed.
