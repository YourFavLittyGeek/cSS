# PERCIVAL P2.2c: review of P2.2b before the 383 new exams (report)

- **Branch:** `claude/percival-p2.2c`, from production `16ad7f0` (the P2.2b merge).
- **Date:** 2026-12-08.
- **Merge:** waits for the owner's approval.
- **Tests:** synthetic only (`tests/test_p22c.py`, 22 tests, temporary folders).
- **Live project:** read once for counts only (section 4). Nothing was written, imported or sealed there.
- **Not done, as instructed:** the 383 new exams are not imported, and nothing is sealed.

## 1. Route audit

**How the list was made.**
- `tools/lockbox_route_audit.py` reads every route from the source code, using Python's own parser.
- It covers the app (`app/css_app.py`) and the reviewer (`scripts/review_web.py`, including its route table and the outline-study routes).
- For each route it lists the request fields the code reads.
- The full list is in `audit/PERCIVAL_P22C_ROUTES.md`.

| | GET | POST | Routes with a study field | Routes that pass the whole request on | Routes that read no field |
|---|---|---|---|---|---|
| App | 221 | 230 | 115 | 29 | 193 |
| Reviewer | 22 | 18 | 15 | 3 | 15 |

**How a study is named.** More ways than the four keys P2.2b checked:
- **Keys:** `code`, `codes`, `study`, `studies`, `study_code`, `study_id`, `study_ids`.
- **Paths and file names:** `path`, `src`, `subpath`, `source_paths`, for example `review/<code>_candidates.csv`.
- **Dict keys:** `changes = {code: …}` in the study selection.
- **Hidden in a list:** `patients` (the queue) and `codes` (blind packets, review).
- **Indirectly, through another identifier:**
  - `item` (an outline-study item points to a study);
  - `packet` (a blind packet lists studies);
  - `quarantine_id` (a quarantined file has its original path);
  - `run_id` and `row_uid` (always sent together with `code`).
- **Non-/api/ pages:** `/qc?code=` (the QC page).
- **Path segment:** no route takes a study code as a path segment. It is still checked.

**Problems found at `16ad7f0`:**
1. **`/qc?code=<lockbox exam>` opened.** The P2.2b gate covered `/api/` paths only, and the QC page is `/qc`. Its previous/next links also listed every finished exam, lockbox exams included.
2. **Only 4 named fields were checked.**
   - The P2.2b app check read only `code`, `study`, `study_code`, `study_id` and the lists `codes`, `studies`, `study_ids`.
   - So a study named under any other field passed the gate. Examples: `/api/files/*?subpath=review/<code>…`, `/api/sel/apply {changes: {<code>: …}}`, `/api/queue {patients: [{code: …}]}`.
3. **Reviewer gates were narrow.**
   - Its GET gate checked `?study=` only, and its POST gate the body `study` only.
   - The outline-study window loads studies through `item`, which was not checked against the lockbox.
4. **`/api/blind` opened an existing packet without checking its studies.**
5. **The Pensieve summary listed every study code,** lockbox exams included.

**Changes:**
- **One gate in front of every route of both servers.** `lockbox.request_names_lockbox` (`lockbox.py:251`) runs on `/api/` routes and pages alike. It searches every value, every dict key, every list item, nested values, the raw path and query (repeated keys included), and URL-decoded text. It looks for every registry name of a lockbox exam: study code, de-identified code and study uuid.
  - **Whole names, any case.** `X004` matches in `review/x004_candidates.csv`, but not in `X0040` or `AX004`. Any case is needed because macOS file names ignore case.
  - **Fail closed.** If a lockbox is sealed and the check itself fails (for example, an unreadable registry), every request that carries a value is refused. Bare pages without values still open, so the app does not freeze.
  - **Wiring:**
    - app: `css_app.lockbox_request_refused` (`:3467`), called on GET (`:3613`) and POST (`:3714`);
    - reviewer: `review_web.lockbox_request_names` (`:1008`), called on GET (`:1482`) and POST (`:1561`).
  - The P2.2b per-key check stays as a second layer. It also covers a sealed exam that has no registry record.
- **Reviewer study loader** (`study()`, P2.2) still refuses lockbox exams.
- **Outline-study window:**
  - an item that points to a lockbox exam is refused before anything loads (`os_item`);
  - the item→study map leaves such exams out;
  - the app never passes a lockbox exam to the window (`outline_study_open`).
- **Blind packets:** `/api/blind` refuses a packet whose `packet.json` lists a lockbox exam.
- **Quarantine restore:** refused when the quarantined file's original path names a lockbox exam.
- **Listings:**
  - the file-manager browse leaves lockbox files out (`lockbox_scrub`);
  - the QC page navigation leaves lockbox exams out;
  - the Pensieve summary leaves lockbox exams out.
- **Free-read server:** it now logs access by patient as well (`exam_blocked`). An exam imported for a lockbox patient after the seal is therefore logged too. This server is still the one allowed way to open a lockbox exam.

**Tests (one request per route):**
- `test_every_app_route_refuses_a_sealed_exam` and `test_every_reviewer_route_refuses_a_sealed_exam` loop over the generated list. New routes are therefore tested automatically.
- They send each of the 491 routes 8 or more requests, for two exams: the sealed exam, and an exam imported for a lockbox patient after the seal. The requests name the exam by:
  - each field the route reads;
  - an unknown field;
  - a list;
  - a dict key;
  - a nested value;
  - a file name;
  - lower case;
  - a path segment.
- Every request must get HTTP 403, marked as a lockbox refusal, and the answer must not repeat the code.
- Further tests:
  - repeated and URL-encoded keys;
  - the QC page;
  - a development exam is never refused;
  - with no seal, nothing is refused;
  - fail closed;
  - quarantine restore;
  - file listing;
  - outline study and blind packet;
  - the reviewer's loader and outline item.

## 2. Background jobs

For each job: was it already safe at `16ad7f0`, and what changed. The risk is a lockbox exam that has detector output anyway. For example, it was imported with "Reuse earlier processing" after the seal, or something was queued before the seal.

| Job | At `16ad7f0` | Now |
|---|---|---|
| **ai_backfill** (AI score + unified score after each patient) | **Not safe.** It scored every finished exam with a candidate list. | Skips lockbox exams. `ai_score` and `queue_unified` also refuse them themselves. |
| **Second look scan** | **Not safe** when called directly. The reviewer and app routes were gated by `code`, but `percival_gui.second_look` had no check. | `may_read` refuses lockbox exams, so there is no scan, no thread and no file. |
| **ALBUS re-detection** | **Not safe.** The queue worker ran every queued study. | The worker drops lockbox exams. `albus_marks` never queues one. The miss report leaves them out. |
| **Training gather and patch / feature cache** | Safe (P2.2: `gather`, `_maps` and `_maps_ext` return nothing; the selection filters; `train_cycle` refuses lockbox rows). | Unchanged, now on the same single rule (`exam_blocked`). The Training Center study list leaves lockbox exams out. |
| **Model Center scoring and calibration / drift monitoring** | Scoring was safe (`score_study`, P2.2). **The drift and study-level monitoring were not:** they read every score file. | `may_read` refuses lockbox exams, so these loops skip them. |
| **Pensieve move and restore** (manual, automatic after review, "free space", "move earlier") | **Not safe.** No lockbox check anywhere. | `pensieve_move.move`, `restore`, `start_restore` and `ensure_local` refuse lockbox exams. The automatic mover and the summary skip them. |
| **Processing queue** | Safe (P2.2b: the queue and "Process imported" skip lockbox exams). | Unchanged. Tested again after "Retry failed": a lockbox exam put back to waiting is still never started. |

**Tests (`C2Jobs`):** each job runs with one development exam and two lockbox exams, both with detector output. The development exam is processed, and the lockbox exams are never read, scored or moved:
- a monitoring loop must read the development exam's score file and not the lockbox exam's;
- a Pensieve move leaves the drive empty.

## 3. swi_source

`swi_resample.record_source` (`:59`) now keeps an earlier record only when the source is the project's own copy (`data/<ID>_swi.nii` or `.nii.gz`). Any other file replaces the record, even without a sidecar (the record then says sidecar `None`). The P2.2b test that expected "kept" for a file without a sidecar is changed to the new rule.

**Tests:**
- both project-copy names keep the record;
- a different file without a sidecar replaces it;
- a later re-run on the project copy keeps the new record.

## 4. What `plan_selection` does when n is blank, and the counts for the 383

**Rule** (`lockbox_seal.py:61`). With n blank (`None`):
- **Development patients:** every patient with at least one development exam. A development exam is one with a candidate list (`review/<code>_candidates.csv`).
- **Lockbox:** **every other patient in the registry.** There is no cut-off when n is blank. The seeded order (`sha256("percival-lockbox-v1|" + patient)`) matters only when a number n is given.
- **Exams:** each lockbox patient brings all of their exams. The earliest exam by DICOM study date is recorded as the analysis exam.
- **The app never sends n:** "Seal lockbox" calls the dry run with no fields. So in the app, n is always blank. A number can be given only on the command line (`--n`).

**Today (live project, counts only, read-only):**
- 117 exams, 117 patients, all 117 with a candidate list (Study-020 included).
- 0 non-development patients, 0 unlinked exams, no seal.

**What the dry run will show after the 383 are imported** (import-only, no reuse of earlier processing):

| Dry-run field | Value |
|---|---|
| development_studies | 117 |
| development_patients | 117 |
| candidates (= selected) | P = the number of **new** patients among the 383 |
| lockbox_exams | 383 − F, where F = new exams that belong to one of the 117 development patients (follow-ups) |

- If every new exam is a new patient with one exam: **383 patients, 383 exams in the lockbox, and none of the new exams goes to development.**
- A follow-up exam of a development patient stays development. It is not hidden and can be processed.
- An exam imported with "Reuse earlier processing" has a candidate list, so it counts as development, and its whole patient with it.

**Owner check before sealing:**
- `development_studies` must be 117;
- `development_patients` must be 117;
- `selected` must equal your count of new patients;
- `lockbox_exams` must be 383 minus the follow-ups.

If you want part of the 383 for development, n must be set: on the command line, or with an app field added on request. With n blank, every new patient is locked.

**Test (`C4Selection`):** 117 development exams, plus 380 new patients, 2 of them with a second exam, plus 1 follow-up of a development patient. Expected: 117 / 117 / 380 / 380 / 382. The follow-up stays development, and n = 100 selects 100. A second test confirms the app sends no n.

## 5. Performance of the lockbox check

**Measured** with 500 exams, sealed, 283 hidden, one `state()` refresh = 500 `lockbox_hidden` calls, in the isolated runner:

| | Time per refresh | Lockbox / registry file reads per refresh |
|---|---|---|
| Before (`16ad7f0`) | **356 ms** | **1934** |
| Now | **3 ms** | **0** |

**Why it was slow:** `exam_blocked` re-read `sealed.json` and `salt.key` several times per exam, and rebuilt the hash sets each time. The app refreshes `state()` every few seconds.

**Fix:** `lockbox._view` (`:171`) keeps the sealed record, salt and hash sets, and `blocked_names` keeps the name list. Both are re-read only when `sealed.json`, `salt.key` or `registry.json` change (modification time, size, inode). The registry index was already cached this way.

The test also checks that a registry change (a new exam for a lockbox patient) is seen at once.

## 6. Tests and checks

- `tests/run_isolated_suite.py test_p22c.py`: 22 tests, OK, ISOLATION PASS. Live fingerprints changed: 0.
- **Earlier tests changed** to the new code. None of them showed a leak:
  - `test_p22b` B3: a different file without a sidecar now replaces the record (section 3).
  - `test_p22b` B1: it checked the text of the old reviewer gate; it now checks the new gate.
  - `test_p22` T7: it simulated a failing check by breaking `percival_gui.IDS`. `percival_gui` now uses the one rule `lockbox.exam_blocked`, so the test breaks the registry index instead.
- **Note on the test runner:** `run_isolated_suite.py` runs only the first file named. The earlier tests were therefore checked through the full suite.
- **Full isolated suite after the P2.2b merge** (`16ad7f0`, production): 893 tests, 0 failures, 0 errors, 0 skipped. Live fingerprints changed: 0. ISOLATION PASS.
- **Full isolated suite on this branch:**
  - **First run:** 915 tests, 2 failures. These were the two earlier tests written against the old internals (below); they showed no leak.
  - **After updating those tests:** 915 tests, 0 failures, 0 errors, 4 skipped. Live fingerprints changed: 0. ISOLATION PASS.
  - **The 4 skips** were `test_phase1e_eject_vault`: its temporary disk image did not attach that time. That file was run again on its own: 11 tests, 0 skipped, OK, ISOLATION PASS.
- **Privacy:** synthetic codes only (X001…, Y000…, D000…, N000…). The committed files contain no names, MRNs, accession numbers, dates of birth or `/Users/` paths. The live project was read once for counts only (section 4).
- **Not changed:**
  - the detector, the models, training and the reference standard;
  - no real-data training, no model promotion;
  - the v1 model stays experimental and is not activated.
