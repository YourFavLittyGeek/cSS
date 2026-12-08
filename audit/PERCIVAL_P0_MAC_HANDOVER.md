# Percival P0: technical handover for the Mac

For the project owner, or the next session. Plain steps; every command is meant to be copied as it is.

**Ground rules (from `cSS_pipeline_v4.13/HANDOVER.md`, still in force):**
- Never kill ports 8765–8773, 8800, 8830 or 8831.
- Run tests only through `tests/run_isolated_suite.py`.
- `git add` by explicit file name only.
- No reset, clean, rebase or force-push.
- Never modify `~/Projects/cSS-unified-score-ml`.
- Before moving folders, run `pgrep -fl "ditto|rsync|css_app"`.

## Owner decision on the 117 (2026-12-03)

**Q3: overlap confirmed by the owner; exams not identifiable.** M-series patients (M02–M11, on whose calls E12–E25 were set) are among the 117 Percival exams. Which exams is unknown and will not be reconstructed; no M-series data is searched for and no exam is identified.

**All 117 exams are development data for any claim.** The internal-validation partition stays as it is in the project (not edited), but its results are labelled **"not independent; no validation claim"**. No performance figure from the 117 is presented as validation.

**Independent validation will come only from new patients in a sealed lockbox**, when one is created. None exists today.

## 0. Where things are

| What | Where |
|---|---|
| P0 branch (not merged, not pushed) | `claude/percival-p0-implementation`, worktree `~/Projects/cSS-p0` |
| Production working folder (untouched) | `~/percival_code_only`, branch `claude/phase0-safety` at `0722a2c` |
| Project data (only read, never written by P0) | `~/Percival_project` |
| Local raw P0 outputs (may contain per-exam detail; keep on the Mac) | `~/PERCIVAL_P0_RUNS/` |
| Committed aggregate results | `audit/p0_results/`, `cSS_pipeline_v4.13/reference_audit/117_review_recovery/` |

Set these once per terminal:

```bash
cd ~/Projects/cSS-p0/cSS_pipeline_v4.13
PY=~/miniforge3/envs/css/bin/python
```

## 1. Re-run the read-only P0 tools (any time; nothing in the project is written)

**1. Rule parity.** Proves `albus_rules.py` matches production; expect `mismatches 0`.
```bash
$PY reference_audit/tools/rule_parity.py --base ~/Percival_project --out ~/PERCIVAL_P0_RUNS/rule_parity
```

**2. Recovery of the 117 exams.** The manifests and the read-only fingerprint.
```bash
$PY reference_audit/117_review_recovery/recover_117.py --base ~/Percival_project --out ~/PERCIVAL_P0_RUNS/recovery
```

**3. Provenance.** These are the Mac-only results; Q3 needs the drive (step 2).
```bash
$PY scripts/audit_provenance.py --base ~/Percival_project --out ~/PERCIVAL_P0_RUNS/provenance
```

**4. Counterfactual from recorded data** (seconds):
```bash
$PY reference_audit/tools/rule_counterfactual.py recorded --base ~/Percival_project \
    --parity ~/PERCIVAL_P0_RUNS/rule_parity/rule_parity_summary.json --out ~/PERCIVAL_P0_RUNS/counterfactual
```

**5. Counterfactual on disposable clones** (about 3–6 min per study; marked studies only).
- It runs the pinned detector with `CSS_KEEP_ALL=1 CSS_SOFT_GATES=1` inside `--workdir`.
- It checks that the live files are unchanged before and after.
- Run it only when the Mac is idle. It uses one detector process at a time.
```bash
$PY reference_audit/tools/rule_counterfactual.py clone --base ~/Percival_project \
    --parity ~/PERCIVAL_P0_RUNS/rule_parity/rule_parity_summary.json \
    --out ~/PERCIVAL_P0_RUNS/counterfactual_clone_marked --workdir ~/PERCIVAL_P0_RUNS/cf_clones \
    --marked-only --python $PY --timeout 2400
```

**6. Lockbox status** (read-only): classifies the historical test group and shows the seal state.
```bash
$PY tools/lockbox_evaluate.py status --base ~/Percival_project
```

**7. Reference-standard status and the free-read plan** (read-only; the plan goes to `~/PERCIVAL_P0_RUNS/phaseA_plan`):
```bash
$PY reference_audit/reference_standard/workflow.py status --base ~/Percival_project
$PY reference_audit/reference_standard/workflow.py worklist --base ~/Percival_project \
    --manifest ~/PERCIVAL_P0_RUNS/recovery/manifest_full.json --out ~/PERCIVAL_P0_RUNS/phaseA_plan
```

**8. Tests** (isolated; each must end with `ISOLATION RESULT: PASS`):
```bash
for t in test_albus_rules.py test_p0_readonly_tools.py test_rule_counterfactual.py test_lockbox.py test_reference_standard.py \
         test_percival_architecture.py test_validation_m1.py test_nox37_validation.py \
         test_adversarial_scientific_acceptance.py test_lumos_missed_marks.py; do
  $PY tests/run_isolated_suite.py $t 2>&1 | grep -E "tests run|ISOLATION RESULT" | sed "s/^/$t: /"; done
```

## 2. Steps that need the external drive (Completed but awaiting Mac execution)

1. Connect the Percival drive and check it is mounted:
   ```bash
   ls /Volumes/Percival
   ```
2. *(Withdrawn 2026-12-03: M02–M11 were removed from the project and must not be used. Do not look for or open the M-series DICOM.)*
3. Provenance Q3 is settled: **overlap confirmed by the owner; exams not identifiable** (report Addendum D5). Do not search for M-series data or try to identify the exams.
   ```bash
   cd ~/Projects/cSS-p0/cSS_pipeline_v4.13
   ~/miniforge3/envs/css/bin/python reference_audit/tools/vault_m_overlap.py --base ~/Percival_project --out ~/PERCIVAL_P0_RUNS/provenance_q3
   ```
4. Re-run recovery (section 1, step 2) so that the 6 inaccessible exams show `mri_source available`.

## 3. Decisions that need the project owner (nothing below was done)

| # | Decision | What it changes | How |
|---|---|---|---|
| D1 | Turn off E30 in production (`CSS_CONF=0`) | Nothing today: E30 is inert, because there is no model file. It prevents silent activation later. | Edit `PIPE_ENV` in `app/css_app.py:103` on a new branch after approval |
| D2 | Stop `train_cycle` from evaluating the historical test group, or label its results "not independent; no validation claim" in the GUI | Removes the repeated test consultation | Code change after approval |
| D3 | Change, soften or re-order any exclusion rule | ALBUS output | Only after Phase A reads plus a lockbox evaluation |
| D4 | Start Phase A free reads (55 core exams, 81 with A2) | Creates the first independent reference labels | See section 4 |
| D5 | Record E12's `_band` input in the excluded CSV | Makes E12 analysable; additive column | Code change after approval |
| — | Resolve the 18 unlinked exams to patients | Completes patient grouping | Identity vault, project owner only |
| — | Provenance of `radiologist_grades.csv` | Decides how much weight the A1 discordance gets | Tell the next session who graded it, when, and whether blinded |
| — | Seal a lockbox of new patients | Enables one independent evaluation | Section 5 |

## 4. Phase A free reads (free-read tool, deployed with P1)

The free-read tool now exists (`scripts/free_read_web.py`, merged in d631e66). It is a separate page that loads only the
images (SWI, plus FLAIR / T1 / T2 when present). It never opens an ALBUS, reviewer or Percival file, so candidates, outlines,
AI scores, Percival output, earlier calls and marks and radiologist grades are never sent to the browser. A submitted read is
validated and appended to `percival/reference_standard/records.jsonl` (hash-chained, locked); drafts are kept in
`percival/reference_standard/drafts/R2/`. These are the only files it writes, and only when the reader opens or submits an exam.

**One-click start (Mac-local, not in git):** double-click `~/PERCIVAL_P0_RUNS/start_free_read.command`.
- It runs `free_read_web.py --base ~/Percival_project --reader R2 --reader-list phaseA_reader_list_55.txt --plan phaseA_plan.csv --port 8850`
  from `~/percival_code_only` (no `--prior-name`, no `--threshold-reader`: the radiologist has never read in the app).
- It refuses to start while any protected port (8765-8773, 8800, 8830, 8831) or 8850 is in use. It never stops anything.
- The reader list holds 55 study codes only, in a hash-shuffled order. The planning file stays on the Mac and is never shown to the reader.
- 4 of the 55 exams have their images only on the Pensieve drive; until they are brought back to the Mac the tool answers
  "the images of this exam are not on this Mac" for them (missing is not negative: they stay unread, never grade 0).

**Instruction sheet for the radiologist (give only this):**
1. Double-click "start_free_read" on the Mac; the reading page opens in the browser (keep the small window open).
2. Pick the next exam in the list and press Open; read the whole brain on SWI (FLAIR / T1 under "Sequence" if you want them).
3. Mark every cSS lesion you see (1 point, 2 box, 3 pen) and check each mark's hemisphere in the list.
4. Grade each hemisphere 0 / 1 / 2, or "non-assessable" with a reason; sign the attestation for each hemisphere.
5. Press "Submit and lock" (a read cannot be changed afterwards); "Save draft" keeps unfinished work. Close the window when done.

Grade scale (as in `schema.py`): 0 none; 1 one sulcus or up to 3 immediately adjacent sulci; 2 two or more non-adjacent or more than 3 adjacent sulci.

## 5. Lockbox (only when a new cohort and a written plan exist)

1. Write the evaluation plan: primary endpoint, analysis, sample size. Save it as a file.
2. Seal the lockbox:
   ```bash
   $PY tools/lockbox_evaluate.py seal --base ~/Percival_project --patients ~/lockbox_keys.txt --plan ~/lockbox_plan.json \
       --by "<your name>" --reason "<why>" --confirm "SEAL LOCKBOX"
   ```
   `lockbox_keys.txt` holds one pseudonymous Percival patient key per line, new patients only. Development patients are refused.
3. Copy `percival/lockbox/salt.key` to the identity-vault backup. Never put it in git.
4. Later, once a model is frozen, authorise the evaluation. This can be done **once only**:
   ```bash
   $PY tools/lockbox_evaluate.py authorize --base ~/Percival_project --model v00N --plan ~/lockbox_plan.json \
       --by "<your name>" --reason "<why>" --confirm "OPEN LOCKBOX ONCE"
   ```

## 6. Git

The branch is local only. To publish it for review (no merge), when you want:
```bash
cd ~/Projects/cSS-p0 && git log --oneline 0722a2c..HEAD
git push -u origin claude/percival-p0-implementation
```

Never merge into `claude/phase0-safety` or `main` without explicit authorization.

Rollback: production was never changed, so there is nothing to roll back there. To discard the P0 branch, remove the worktree. **Ask before running this:**
```bash
git worktree remove ~/Projects/cSS-p0
```
