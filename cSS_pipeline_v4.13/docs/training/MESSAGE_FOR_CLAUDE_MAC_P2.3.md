# Message for Claude Mac: P2.3 (saved 2026-12-09, not sent yet)

Paste the block below to Claude Mac when the owner is ready. Background: `docs/training/PERCIVAL_TRAINING_AUDIT_AND_PLAN_2026-12-09.md`.

```text
Owner decisions (2026-12-09), from the planning session after a code audit of P2.2c. Read
docs/training/PERCIVAL_TRAINING_AUDIT_AND_PLAN_2026-12-09.md (branch claude/magical-curie-t1mth5) first; verify every finding
against the code before changing anything, and report any finding you think is wrong.

Decisions:
- ONE final test only: the lockbox, 120 patients (n = 120). The fresh 30+30 test cohort is retired.
- Every other patient trains: new patients go to "development only".
- The old locked test group (internal validation, ~9-10 patients) is released into development (owner decision, recorded).
- Training in manual cycles of ~60 patients with a FIXED recipe; models stay experimental; one model is frozen and evaluated on the
  lockbox once at the end.
- The owner's blind free read of the lockbox exams is done gradually during the cycles (free-read server).

First: MERGE P2.2c (2e0f5ca), fast-forward only, push both branches as in CLAUDE.md, full isolated suite, report.

Then P2.3 on a new branch from the merged commit.

A. Cohorts and processing
1. Seal dialog: "Number of patients to seal" field, sent to dry run and seal; refuse when blank; the dry run shows n and the
   development / lockbox patient and exam counts.
2. Split: show the current new-patient policy on screen; switch to development_only (typed confirmation, name, reason). Remove or
   disable the fresh_test cohort and the OPEN FINAL TEST button so there is only one final test.
3. Owner action "Release the internal-validation group into development": a new split version (typed confirmation, name, reason,
   recorded). Explain what it changes in split.py's "test stays test" rule and what remains protected.
4. "Process next N imported exams" (default 60): development exams only, fixed seeded order, never lockbox exams.

B. Training fixes (audit findings)
5. Top-30 over ALL candidates of each exam in every evaluation (cycle report, nested, lockbox), never only the labelled ones; report
   unread candidates inside each ordering's top 30; add a "top-30 completion read" list in the reviewer (unread candidates that the
   current model OR ALBUS puts in an exam's top 30).
6. Record inclusion probabilities from sample_plan on every label (top 30: 1; ranks 31-60: 5/30; tail: 5/n_tail); use inverse-inclusion
   weights in training, calibration and lesion metrics; remove the patient-cap weights from calibration; use the same calibration and
   threshold functions in the nested check and in the saved model.
7. Replace the cross-dataset "improved" verdict (meta.module_report, component_freeze): compare with / without a change on the SAME
   patients and folds (paired).
8. Remove acquisition features from the NOX inputs (keep them for subgroup calibration / drift). Add a shortcut check: acquisition
   alone predicting the patient's cSS status (should be ~0.5); report it.
9. Frozen-recipe mode for cycles: NOX penalised logistic, PERCIVAL stack_reg, LUMOS out of the combiner until repaired, 5 seeds
   averaged. Recipe review only by an explicit owner action.
10. LUMOS diagnostic and repair: spread of out-of-fold LUMOS scores, chosen penalty, per-fold AUC, share of candidates with a valid
    patch; sanity tests (over-fit a small set; shuffled labels -> 0.5; one-number darkness baseline); cap the pixel-logistic penalty;
    fallback to the simplest kind (meta.py:441). LUMOS returns only if NOX + LUMOS beats NOX alone on the paired nested comparison.
    Report the diagnosis in plain language before changing the model.
11. Training-review reads never load PERCIVAL scores; record read_phase=initial, ai_visible=False; confirm such labels are accepted as
    primary ground truth; test it.
12. Paired per-cycle report in Model Center: new version vs previous version vs ALBUS on the same patients (nested): cSS patients in
    the top 30 (and which are lost vs ALBUS), cSS lesions in the top 30 (missed marks in the denominator), AUC with CI, calibration;
    with the written stop rule (stop when two cycles in a row add nothing beyond the interval, or all development patients are read).
13. Small fixes: missing score_v4 -> missing (not 0.0); nested must re-decide the use of the marks inside each outer fold.

C. Final evaluation and wording
14. Final lockbox evaluation (built now, used once at the end): after authorize (OPEN LOCKBOX ONCE + frozen model hash + sealed plan),
    process the lockbox exams, score them with the frozen model and ALBUS, compute the pre-registered metrics (top 30 over all
    candidates) against the owner's blind free read. Refuse a second opening.
15. Model Center wording: explain why cycle models say "experimental" (D2: acceptance only through the lockbox).

Tests for every item, synthetic data only. Do NOT import, seal or train on real data. Stop after part A and report; then B; then C.
Report in plain language and wait for approval at each stop.
```
