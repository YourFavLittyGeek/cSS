# PERCIVAL P2.2b: before importing the new exams (report)

- **Branch:** `claude/percival-p2.2b`, from production `506d408` (the P2.2 merge).
- **Date:** 2026-12-08.
- **Merge:** waits for the owner's "MERGE P2.2b".
- **Tests:** synthetic only (`tests/test_p22b.py`, 13 tests, temporary folders).
- **Live project:** not used. The app and the reviewer were not started on it.

## 1. Verification first (file:line at `506d408`)

| # | Claim | Verdict | Where (506d408) |
|---|---|---|---|
| B1 | review_web checks the lockbox by exam hash only, so an exam imported for a lockbox patient after the seal opens | CONFIRMED | `review_web.py:997-1002` uses `LB.is_lockbox_study` only. Several routes read `q["study"]` directly instead of going through `study()`. When the engine could not be imported, the check returned False (open). |
| B2 | The Study Manager, dashboard, css_report workbook / exports and the queue do not hide lockbox studies | CONFIRMED | `app/css_app.py` had no lockbox code at all (0 matches). `scripts/css_report.py` had none either. `study_export.py` already refused (P2.2). |
| B3 | Re-running run_css.sh on `data/<ID>_swi.nii` overwrites `swi_source` with sidecar None | CONFIRMED | `swi_resample.py:59-64`: the sidecar is looked up as `data/<ID>_swi.json`, which never exists, so the record is replaced by `sidecar: None`. |
| B4 | No app buttons for the duplicate-patient report, the unlinked-exam report, Seal lockbox or training-review mode | CONFIRMED | None of these appears in `css_app.py`, `css_app.html`, `workstation_view.js` or `import_wizard_view.js` (0 matches). They existed only as functions or command-line tools (`import_wizard.py:620, 651`, `lockbox_seal.py:118`, `review_web.py:135` / `--train-review`). |
| B5 | An import cannot run without starting processing | CONFIRMED | `css_app.py:1067`: every imported exam becomes "waiting" (or "decision"), and the worker starts it immediately. The only global pause is a setup-problem hold. Sealing before detection therefore depended on timing. |

## 2. Changes (current file:line)

**B1. Reviewer blocks by patient**
- `lockbox.exam_blocked` (`lockbox.py:164`) blocks an exam when either:
  - its exam hash was sealed, or
  - its registry record belongs to a sealed lockbox patient (`_registry_index`, `:148`, reads the identity registry only, never the vault).
- This covers exams imported after the seal: every import writes a registry record.
- A code with no record (an exam being imported) is not blocked.
- Any failing check while a seal exists blocks the exam. This includes an unreadable or missing registry (fail closed).
- `review_web.lockbox_blocked` (`:997`) uses it. When the engine cannot be imported and `sealed.json` exists, the exam is blocked (before this change it was opened).
- Gates in the reviewer:
  - one GET gate for every `/api/` route that names a study (`:1471`);
  - one POST gate (`:1550`);
  - lockbox exams are left out of the start list (`:1759`).
- The refusal does not repeat the study code (`:1008`).

**B2. App and workbook**
- `css_app.lockbox_hidden` (`:3449`, fails closed) hides lockbox exams from:
  - `state()`: the Study Manager and dashboard (`:3547`; the count of hidden exams is shown, `:3563`);
  - `results()`: the Results view, results workbook and exports (`:3238`);
  - the queue (`next_to_start`);
  - the processing-manager list (`:207`);
  - the review selection and counts (`:3211`, `:3223`).
- `lockbox_request_refused` (`:3459`) refuses, with HTTP 403, every GET (`:3581`) and POST (`:3682`) that names a lockbox study.
- `css_report.py:18, 37` leaves lockbox exams out of the reviewer workbook. If the check fails while a seal exists, every exam is left out.
- The blind free-read server is separate (`free_read_web.py`, not started from the app) and keeps its logged access (P2.2).
- The identity screen still lists study codes, but no images or scores.

**B3. SWI source record** (`swi_resample.py:59`)
- An earlier `swi_source` record is kept when the new source is either:
  - the project's own copy (`data/<ID>_swi.nii[.gz]`), or
  - a file without a sidecar.
- A real new import with its own sidecar still replaces the record.
- With no earlier record, the behaviour is unchanged.

**B4. Owner buttons**
- **Where:** *Processing* page, card "Before detection: lockbox" (`css_app.html:1175`).
- **Duplicate-patient report:** shows study codes and counts only. MRN-level groups appear only when the vault is already unlocked; MRNs are never shown.
- **Unlinked-exam report:** shows study codes only.
- **Seal lockbox…** (`sealDlg`, `:1191`; server side `lockbox_post`, `css_app.py:3502`):
  - **Step 1, dry run.** Nothing is written. It shows the counts and any problems, and returns a one-use token.
    - Development = every patient with an exam that already has detector output (the 117, plus any later processed exam).
    - Lockbox = the other patients in the seeded order, with all of their exams.
  - **Step 2, seal.** It needs:
    - the token of an unchanged selection;
    - the evaluation-plan file (macOS file chooser);
    - a name and a reason;
    - the typed phrase **SEAL LOCKBOX**.
  - **It refuses:**
    - without a dry run;
    - when the selection changed since the dry run;
    - when the phrase is wrong;
    - when a new exam is queued or running (it must be held first);
    - for every P2.2 refusal (unlinked exams, duplicates, detector output, existing seal).
- **Training-review mode:** a tick in the MRI Workstation, "Training-review mode (top 30 + 5 + 5)" (`workstation_view.js:68`).
  - It is remembered.
  - It starts the reviewer with `CSS_TRAIN_REVIEW=1`, or explicitly `0` when not ticked (`css_app.py:3426`).
  - Blind and validation reads ignore it (P2.2).

**B5. Import only, do not process**
- A tick next to the Import button (`import_wizard_view.js:120, 143`).
- The exams are copied and registered with the new status **"imported"** (`css_app.py:1068`). The worker never starts them.
- On the Processing page they appear as "Imported, not processed", with **Process** and **Remove** buttons, plus **Process N imported exam(s)** (`/api/process_imported`, `:3781`).
- A waiting exam can be put back with **Hold** (`:3732`).
- Lockbox exams are never processed from the app (`process_imported` skips them).
- **Intended order for the 383 new exams:**
  1. Import with "Import only".
  2. Duplicate-patient report and unlinked-exam report: both must be clean.
  3. Seal lockbox: dry run, then seal.
  4. Process the imported exams (the lockbox exams stay hidden and unprocessed).
- "Reuse earlier processing" during import still brings in existing results. Such exams count as development at the seal.

## 3. Tests (`tests/test_p22b.py`)

**B1:**
- by-patient block, including an exam added after the seal;
- unsealed or unknown codes are not blocked;
- fail closed (check error, missing registry);
- the review_web gates, and a refusal that does not echo the code.

**B2:**
- hidden / refused / counted;
- the queue skips lockbox exams;
- HTTP 403 on GET and POST;
- results, review selection and counts, and the processing-manager list are filtered;
- css_report filters, and hides everything if the check fails.

**B3:**
- a re-run on the project copy and on a file without a sidecar keeps the record;
- the first record and a real new import behave as before.

**B4:**
- both reports through the app API (codes only);
- the seal flow: no dry run → refused; wrong phrase → refused; correct flow → sealed and the exams hidden;
- a changed selection → refused; queued new exams → "hold them first";
- the training-review environment is passed as 1 / 0;
- the buttons are present.

**B5:**
- import-only → "imported", never started;
- Process / Hold;
- process_imported skips lockbox exams.

**Changed P2.2 test:** `test_p22.T7Seal` now writes its registry to disk. The guards read the registry, and without one they fail closed.

**Runs:**
- `tests/run_isolated_suite.py test_p22b.py`: 13 tests, OK, ISOLATION PASS.
- `tests/run_isolated_suite.py test_p22.py`: 27 tests, OK, ISOLATION PASS.
- Full suite: see section 5.

## 4. Privacy

Every committed file is checked for:
- no MRN, names, accession numbers or dates of birth;
- no `/Users/` paths;
- synthetic codes (X001…) and uuids (pA…) only.

Report answers carry study codes and counts only.

## 5. Full isolated suite

`python tests/run_isolated_suite.py` (full suite, one run, 2026-12-08):
- 893 tests, 0 failures, 0 errors, 0 skipped.
- Live fingerprints changed: 0. Writes refused by the guard: 0.
- **ISOLATION RESULT: PASS.**
