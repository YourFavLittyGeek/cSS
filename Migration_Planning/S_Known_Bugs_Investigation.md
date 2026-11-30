# S. Known Bugs: Independent Investigation (read-only)

I investigated these by reading the code at baseline `3466ecb` in the experimental worktree. **Nothing was changed.** I could not reproduce them by running code, because this container lacks the `css` environment and FreeSurfer. The reproduction steps below are designed to run in Phase 1 under `tests/run_isolated_suite.py`.
**Fixes are proposed only. They will be implemented on `experimental/windows-university-vault` after the plan is approved.**

---

## Bug 1: `detect_css.py` NameError `_dil` on uengine synthetic-image studies

- **Location:** `cSS_pipeline_v4.13/scripts/detect_css.py:641-647` [V]
  ```python
  SULC = np.zeros(seg.shape, bool)
  for _c in (_ctxL, _ctxR):
      if _c.any():
          _dil = ndi.distance_transform_edt(~_c, sampling=vox) <= ZONE2_R_MM
          SULC |= ndi.distance_transform_edt(_dil, sampling=vox) > ZONE2_R_MM
  RIBSUL = (_ctxL | _ctxR | (SULC & ~DUALC)); del _dil
  ```
- **Root cause [V by reading]:** `_dil` is bound only inside `if _c.any()`. When the segmentation has **no cortical parcellation labels** (values 1000–2999, the aparc+aseg cortex), neither branch runs and `del _dil` raises `NameError`. uengine synthetic images (`uengine/synthetic.py`) evidently produce a label map without 1000–2999 cortex labels [A, consistent with the HANDOVER's observation that phantom_v4, which has them, runs fine]. The same applies to any real study whose segmentation lacks the cortex parcellation, for example a failed or partial SynthSeg run without `--parc` [A].
- **Affected:** ALBUS (`detect_css.py`), and every caller: `scripts/run_css.sh`, `app/albus_redetect.py` / `scripts/albus_measure.py`, and synthetic test fixtures.
- **Reproduction:** run `detect_css.py` on a study whose `synthseg` label map has all values 1000–2999 set to 0 (derive it from phantom_v4 by zeroing those labels; no new data needed). Expected: `NameError: name '_dil' is not defined` at line 647.
- **Proposed fix (output-neutral):** change only the cleanup, to `_dil = None` before the loop (or `globals().pop('_dil', None)` instead of `del`). `_dil` is not read after line 647 [V by grep], so no detection value changes.
- **Required validation (ALBUS is frozen):**
  1. Bitwise-identical `candidates.nii.gz`, `*_candidates.csv` and dark map on phantom_v4 and on all the synthetic studies that ran before the change.
  2. A new regression test for the no-cortex case.
  3. Decide what a cortex-less study should then produce. This is a **scientific** question, because RIBSUL then has no cortex term. The proposed behaviour is to stop with a clear QC error rather than produce candidates. That decision needs your approval.

## Bug 2: shared `.tmp` race (ai_backfill FileNotFoundError)

- **Original report:** two threads saving `app_data/patients.json` at once collided on one shared `patients.json.tmp`.
- **Status of the original path [V]:** **already fixed** in the baseline (`app/safe_json.py`, 2026-11-28). `save()` uses `f"{p}.tmp.{pid}.{thread_id}"` under a process-wide `RLock`, with fsync and a `.bak`. `css_app.jsave` delegates to it (`app/css_app.py:105-108`).
- **Remaining instances of the same pattern [V]:** fixed `".tmp"` names written without a lock:
  | Location | File written | Concurrent writers |
  |---|---|---|
  | `app/css_app.py:2890-2891` `write_results_file()` | `cSS_results.xlsx.tmp` | `ai_backfill()`, which is started as a **daemon thread** at app start (`:3649`) and from `/api/...` (`:3598`), plus other export paths. Two backfills at once means the second `os.replace` hits FileNotFoundError, or a half-written xlsx |
  | `app/css_app.py:3583-3586` `/api/vset` | `review/viewer_settings.json.tmp` | Parallel HTTP requests (ThreadingHTTPServer) and the reviewer process. Read-modify-write without a lock can also lose updates |
  | `app/css_app.py:1085` | `review/cohort_import.csv.tmp` | Protected by `IMPORT_LOCK` [V], so low risk |
  | `app/css_app.py:633-635` | `private/names.csv.tmp` | Needs a caller check |
- **Also [V]:** `ai_backfill()` has no lock, so two backfills can score the same study twice and both rewrite the results file.
- **Reproduction:** in an isolated synthetic project with ≥ 2 finished studies, call `ai_backfill` from two threads (or POST the backfill endpoint twice quickly). Repeat 50 times and expect intermittent `FileNotFoundError: cSS_results.xlsx.tmp` in `launcher.log`.
- **Proposed fix:**
  - (a) One helper, `safe_json.atomic_write_bytes(path, data)`, with a unique tmp name, fsync and replace, used by all four sites.
  - (b) A module-level `BACKFILL_LOCK`, taken non-blocking: a second call returns "already running".
  - (c) `/api/vset` read-modify-write under a lock.
  - This changes no science outputs. Test: a 2-thread stress test, 0 errors over 200 iterations.

## Bug 3: `tests/check_app_image_ml.py` "existing inputs byte-identical after runs" fails

- **Test logic [V]:** `before = tree(B)` hashes every file under `review/ data/ work/ raw/` (`:27-33`, `:65`). The app is then started (`:66`), and at the end it asserts `tree(B) == before` (`:106`).
- **Root cause [V by reading; matches the HANDOVER note]:** at start-up the app launches `ai_backfill` (`app/css_app.py:3649`). For every patient with status `done`, a `review/<ID>_candidates.csv` and no `review/<ID>_score_ai.json`, it runs `ai_score()`, which **creates** `review/SYN00x_score_ai.json` (`:2876-2880`, `:2810-2813`). The test's snapshot counts that new app output as a change to "existing inputs". The test only began failing once backfill could act on synthetic studies; it fails at `8714efc` and later, per the HANDOVER.
- **Classification:** most likely a **test defect** (it compares the whole folder, including app-generated outputs), not data corruption. The existing files are not modified; a new file is added. The test should still be tightened rather than loosened.
- **Reproduction:** run the check under the isolated suite, then diff `tree(B)` before and after. The only expected additions are `review/SYN00{1..4}_score_ai.json` (plus the results file if it sits under these folders).
- **Proposed fix:** compare only the files that existed before (`all(after[k] == v for k, v in before.items())`), and separately assert that the only new files match an allow-list of app outputs (`*_score_ai.json`). This keeps the protection that no existing input changes.
- **What would change the classification:** if the diff shows any **existing** file changed, it becomes a real data-integrity bug. Then stop and report before fixing.

## Summary
| Bug | Root cause | Science impact | Fix size | Needs approval because |
|---|---|---|---|---|
| 1 | Unbound `_dil` when there are no cortex labels | None for the fix itself; the cortex-less behaviour is a scientific decision | 1 line + test | ALBUS is frozen |
| 2 | Original fixed; same pattern remains in 4 sites plus an unlocked backfill | None | Small helper + locks | App behaviour |
| 3 | Test snapshot includes outputs the app creates at start-up | None | Test change | Test semantics |
