# PERCIVAL: P2.1 merge checklist

**Merge:** `claude/percival-p2.1` (it contains `claude/percival-p1` up to 99d1cf0) into `claude/phase0-safety` (production d631e66).
- A merge commit only: no rebase, no squash, no force.
- **The merge waits for the owner to type exactly "MERGE P2.1".**
- **Open owner decision before the merge:** the outline change from the wider zone (report section 6). Merging means option 1, accepting it, unless the owner chooses otherwise.

## 1. What stays the same for the user

- **The existing 117 lists are unchanged.** No exam is re-processed or re-labelled. Old lists keep the old scoring rule, because they have no `infra_core` column.
- **The new behaviour applies only to newly processed exams.**
- **Production behaviour is fully recoverable.** With the new switches off, the detector outputs and the 0–4 score are byte-identical to d631e66 on 65 of 65 exams. The manifest lists 5 more switch keys, all empty.

## 2. Defaults that change for the user, and how to roll each back

All of these affect newly processed exams only.

**1. Search zone +4 mm into the white-matter / deep-grey labels**
- Where: `app/css_app.py` `PIPE_ENV`, `CSS_ZONE_WM_MM="4"`.
- What the user sees:
  - about 10 more objects per exam (median; about 3 in the top 30);
  - more lesions shown;
  - some production objects get a slightly different core or outline (report section 6).
- Rollback: setting `"p21_zone_wm": false`. It removes only this switch.

**2. Soft E1 with a hard infratentorial core**
- Where: `PIPE_ENV`, `CSS_SOFT_E1_CORE="1"` (`P21_SOFT_E1_CORE = True`, `css_app.py:115`).
- What the user sees:
  - E1 objects with < 50 % infratentorial voxels are shown and flagged, never deleted (about 8 per exam);
  - three columns are appended last to both lists (`infra_core_frac`, `infra_core`, `e1_softened`);
  - accepted soft-E1 objects count in the 0–4 score; hard-core objects are deleted and never score.
- Rollback: setting `"p21_soft_e1_core": false`.

**3. Everything back to production:** setting `"pipeline_defaults": "production"` gives `CSS_V53=1`, `CSS_ZONE2=1`, `CSS_CONF=1` only.

**How to apply a settings rollback.**
- Settings live in `$CSS_BASE/app_data/settings.json`.
- They take effect for exams processed after the change.

## 3. Every changed file (against production d631e66)

These are in addition to the P1 follow-up files already on `claude/percival-p1`.

**Detector and score**
- `scripts/detect_css.py`
- `scripts/detect_css_ridge3p.py`
- `scripts/score_css.py`

**Detector pins:** `7077663d…`, with a history entry `c2add886… → 7077663d…`.
- `scripts/albus_measure.py`
- `unified_engine/uengine/provenance.py`
- `tests/test_albus_rules.py`

**App:** `app/css_app.py`, for the defaults and rollbacks.

**Audit tools** (read-only on the project):
- `reference_audit/tools/p21_verify.py`
- `reference_audit/tools/p21_rescore.py`

**Tests**
- `tests/test_p21_detector.py`, new
- `tests/test_p1_analysis.py`, generation-bit anchor

**Documents and results**
- `audit/PERCIVAL_P21_REPORT.md`
- this checklist
- `audit/PERCIVAL_P22_BACKLOG.md`
- `audit/PERCIVAL_FREE_READ_FOLLOWUP.md` (the Study-020 reason and the Pensieve move)
- `audit/p21_results/p21_verify_summary.json`
- `audit/p21_results/p21_rescore_summary.json`

## 4. Verification before merge

- **Exams:** 65 = 54 free-read exams (Study-020 excluded: processing problem) + 26 marked exams − 15 in both. Study-122 was read from Pensieve, with every file sha256-verified.
- **Switches off:** 65 of 65 byte-identical to d631e66, for both the detector outputs (8 files) and the score JSON.
- **New defaults:**
  - **free-read exams:** 71 of 139 lesions shown (R1 52, R0 35), 0 lost;
  - **marked exams:** 35 of 50 shown (R1 25, R0 18), 0 lost.
- **Soft E1:**
  - the 3 earlier soft-E1 lesions are shown;
  - 213 E1 objects deleted; 0 shown objects with ≥ 50 % infratentorial voxels;
  - 3 deleted objects below 50 % are deleted by E16.
- **Outlines:** 18 of 1,170 production objects have extent Dice < 0.95 (lowest 0.65). This is an owner decision.
- **Re-score with the owner rule and hash check:** see report section 8.
- **Live project:** fingerprinted around every detector run. 0 changes.
- **Full isolated suite:** see report section 10.
- **Privacy check** on every committed file:
  - no MRN, names, accession numbers or dates of birth;
  - no `/Users/` paths;
  - study codes only.

## 5. After "MERGE P2.1" (not before)

1. Merge `claude/percival-p2.1` into `claude/phase0-safety` with a merge commit, then push. Fast-forward the main branch as in the root CLAUDE.md.
2. Record the current commit of `~/percival_code_only`. This is the rollback point.
3. Check that no app instance is running, and that no copy job is running (`pgrep -fl "ditto|rsync|css_app"`).
   - Ports 8765–8773, 8800, 8830 and 8831 are never killed.
   - If any of them is in use: stop and tell the owner.
4. Update `~/percival_code_only` to the merge commit (checkout / fast-forward; no reset).
5. **Rebuild the Mac app** from the merge commit with `tools/build_percival_dev_app.sh`:
   - keep the current `/Applications/Percival Dev.app` (bundle 6605a2f) as a rollback copy;
   - confirm that the bundled scripts and app files have the same hashes as the merge commit.
6. Start the app once and confirm that the project opens with all 117 exams.
7. **Rollback:**
   - the deployment: `git -C ~/percival_code_only checkout <recorded commit>`, with the app closed;
   - the app: put the kept bundle back.
