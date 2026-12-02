# GUI speed + MRI Workstation redesign (2026-12-02)

User: "investigate the slowness of the gui ... it takes ages to load compared to older gui"; then "yes, and redesign the MRI
Workstation screen from scratch ... slowness is noted when opening Dashboard or Study Manager".

## How it was measured
APFS clone of the user's project (`cp -c`, 117 studies; paths inside the clone re-pointed, vault path disabled), the app's own request
handler served on a spare port without its background workers (no processing), identity lookups stubbed (vault locked in a clone;
also keeps names out of the test), headless Chrome driven over the DevTools protocol: every sidebar screen clicked twice, time until the
network was idle. Reviewer sessions (8765-8773) and the app were never touched.

## Causes (profiled)
| screen | before | cause |
|---|---|---|
| Anatomy QC | 28-35 s | every NIfTI of every study fully gunzipped on each visit to prove it is not truncated (~2,150 files, 26 of 29 s) |
| Percival / Dashboard | 8-9 s | Training-Center `selection()` computed 5x per visit (state, readiness, architecture x2, test_group), ~2 s each, in parallel |
| Settings / Data Vault | 3-5 s | folder sizes walked (~120,000 stats) twice per visit; `diskutil` twice |
| Study Manager | ~2 s | review files re-hashed (sha256) and `review/` listed once per study |
| every screen | +0.3-0.4 s | sidebar eject check ran `diskutil` on every click |
Shared root cause: `glob('review/<ID>_*')` lists the whole flat folder (2,261 files; `work/` 2,278) once per study and pattern -
~1 million names per screen.

## Fixes (app/ui_cache.py; no result changes, only repeated work skipped)
1. `fast_glob` (installed in the app process): simple patterns answered from a sorted listing, re-listed when the directory mtime changes;
   a directory changed in the last 3 s is always listed fresh; anything unusual goes to the real glob.
2. `stat_memo`: per-file answers (sha256 of review files, NIfTI readability, CSV row / call counts, the ML authorisation flag) kept under
   (size, mtime_ns, ctime_ns, inode); a file written in the last 3 s is always recomputed, so a same-tick rewrite is never missed.
   Readability answers persist in `app_data/cache/file_checks.json` (positive answers only; a changed file is checked again).
3. `coalesce`: concurrent identical requests share one computation (Percival selection 2 s, storage overview 20 s), never reused across a
   POST (every POST bumps a generation counter before and after).
4. `diskutil` answers cached per (mount point, device id).
5. Start-up warm-up thread fills the caches 3 s after launch.

## After (same clone, second visit / first visit after restart)
Dashboard 0.8-0.9 s, Study Manager 0.4-1.2 s, MRI Workstation 0.3 s, Percival 0.8 s, Anatomy QC 0.6 s (2.1 s after a restart, 32 s on the
very first run ever while the check file is built), Data Vault / Settings 0.2 s, other screens 0.2-0.4 s.
In the real app the background workers share the server, so times can be a little longer.

## MRI Workstation (app/workstation_view.js; replaces the checkbox launcher - kept as a fallback in css_app.html readView)
Before: reviewer-name field, one checkbox per processed study (117), three buttons, separate blind-read form. Nothing told the reader what
was left to read.
Now, in the approved Obsidian & Parchment style (existing tokens / classes only):
- top bar: "Reading as" (reviewer name, or reader code in blind mode), mode switch Review with AI support / Blind read, Viewer settings;
- Up next: the first study still to read, its cohort / candidates / QC, Start reading, Read all N to read, candidates still without a call;
- status chips with counts from the call ledger's review state: To read, Not started, In progress, Needs re-review, Reviewed, All;
- worklist: search, cohort filter, include Pensieve studies, sortable columns (study, cohort, candidates, progress, state, cSS called),
  progress bar = calls / candidates, reviewers, Open per row (double-click also opens), multi-select with a floating action bar;
- blind read: banner, packets panel, create a packet from the selection; progress, cSS called and reviewers are hidden, nothing AI is
  ever shown in the worklist (a test checks the file never uses AI score fields).
Data: /api/results and /api/packets only. Opening: the app's existing review() and /api/blind.

Tests: tests/test_ui_speed.py (glob equivalence incl. hidden files / brackets / recursion, new / removed / renamed files, memo
invalidation incl. same-size rewrite and back-dated mtime, truncated NIfTI found after a persisted answer, coalescing / expiry / POST /
errors, workstation wiring).
