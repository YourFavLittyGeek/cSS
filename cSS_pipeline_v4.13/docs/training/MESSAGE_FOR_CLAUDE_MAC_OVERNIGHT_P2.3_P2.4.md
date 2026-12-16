# Message for Claude Mac: OVERNIGHT JOB = P2.2c merge + P2.3 + P2.4 + new build (saved 2026-12-09)

> **SUPERSEDED 2026-12-09 by `FINAL_JOB_FOR_CLAUDE_MAC_2026-12-09.md`. Do not send this one.** A second check found real free-read loss
> data and the ridge3p experiment (0 marks recovered), which change the detector part.

One message, sent once in the evening. Claude Mac works through the night without stopping for approval and leaves a morning
report and a new app zip. It does NOT install the build, touch real data, merge into the release branches beyond what is stated,
or pin the detector: those stay for the owner in the morning.

The two detailed specs it implements (on branch `claude/magical-curie-t1mth5`):
- `cSS_pipeline_v4.13/docs/training/MESSAGE_FOR_CLAUDE_MAC_P2.3.md`
- `cSS_pipeline_v4.13/docs/training/MESSAGE_FOR_CLAUDE_MAC_P2.4_DETECTOR_LUMOS.md`
- background: `cSS_pipeline_v4.13/docs/training/PERCIVAL_TRAINING_AUDIT_AND_PLAN_2026-12-09.md`

```text
OVERNIGHT JOB (owner: authorised 2026-12-09). Work autonomously through the night, go deep, verify everything against the code,
and leave me a finished new build and a morning report. I will NOT be available to answer questions: where the specs say "stop and
report / wait for approval", do NOT stop - write what you would have asked into the morning report, take the SAFEST option
(opt-in, default unchanged, nothing on real data), and continue with the next item.

0. READ FIRST (in this order)
   - git fetch origin claude/magical-curie-t1mth5 and read, from that branch, in full:
       cSS_pipeline_v4.13/docs/training/PERCIVAL_TRAINING_AUDIT_AND_PLAN_2026-12-09.md   (background, findings with line numbers)
       cSS_pipeline_v4.13/docs/training/MESSAGE_FOR_CLAUDE_MAC_P2.3.md                    (spec 1: items 1-15)
       cSS_pipeline_v4.13/docs/training/MESSAGE_FOR_CLAUDE_MAC_P2.4_DETECTOR_LUMOS.md     (spec 2: parts 0, D, L)
     Copy all three into the working branch under docs/training/ so the specs travel with the code.
   - Your own HANDOVER.md and CLAUDE.md rules apply in full.
   - Those two specs are the contract. P2.4 part L REPLACES P2.3 item 10 (do not build item 10 separately).
   - Before changing anything in each item, verify the finding against the current code. If a finding is wrong, do NOT implement it:
     write "finding wrong, because ..." in the report and move on. If the code moved, follow the intent, not the line number.

1. AUTHORISATIONS FOR TONIGHT (and only these)
   - MERGE P2.2c: authorised. Fast-forward only (2e0f5ca), push both branches exactly as in CLAUDE.md, run the full isolated suite.
     If the fast-forward is not possible or the suite fails on P2.2c itself: do NOT merge, build P2.3/P2.4 on top of P2.2c on the new
     branch anyway, and report it.
   - New work branch from the result: claude/percival-p2.3-p2.4. Commit per item (small commits, message "P2.3 item N: ..." /
     "P2.4 D2: ..."), push the work branch after every part so nothing is lost if the Mac sleeps or the session ends.
   - Do NOT merge the work branch into claude/phase0-safety / main / the release branch. I merge in the morning after reading.
   - Do NOT update the pinned detector sha256 (needs "PIN DETECTOR P2.4" from me). Detector switches stay OFF by default, EXCEPT
     D1 (CSS_SOFT_GATES as a new app default for newly processed exams), which I approve now, with its rollback setting.
   - Do NOT seal, open the lockbox, import, process, re-detect, train, or promote anything on real data. Do NOT open or read my real
     projects. Synthetic data and temporary projects (temporary HOME) only.
   - Never kill ports 8765-8773 / 8800 / 8830 / 8831 (my reviewer / free-read sessions may be running). Never quit or restart my
     running Percival app. Explicit git add only; no reset / clean / rebase / force-push; never commit .claude/, docs/handover_claude/
     or the files listed in HANDOVER.md as never-to-commit. Study codes only.

2. ORDER OF WORK
   A. P2.3 part A (items 1-4: seal n field, split policy development_only + retire fresh_test, release internal-validation group
      action, "Process next N").
   B. P2.3 part B (items 5-9, 11-13; item 10 is replaced by P2.4 part L).
   C. P2.4 part 0 (loss tables, re-run-on-copies button, per-mark threshold distances) - build only, I run it.
   D. P2.4 part D (D1-D5 + "Compare detector switches on copies" harness + phantom tests; OFF = byte-identical proof).
   E. P2.4 part L (L1 diagnosis tools, L2 lumos-depth1 input, L3 ensemble + selection fix, L4 re-detected mark patches,
      L5 fallback fix, L6 paired re-admission rule) with the depth-only synthetic proof test.
   F. P2.3 part C (item 14 final lockbox evaluation - built and tested on synthetic data, never run; item 15 Model Center wording).
   G. Full suite, build, report (section 4).
   If one item is blocked (failing test you cannot fix properly, unclear design), commit what is safe behind a switch that is OFF,
   mark it BLOCKED in the report with the reason, and continue with the next item. Never leave the branch with a failing suite:
   revert your own last change on that item instead (git revert / a new commit, not reset).

3. QUALITY BAR ("go deep")
   - Every item has tests (synthetic). Every new switch: a test that OFF gives byte-identical output to before.
   - Never skip, weaken, or mark-as-expected a failing test to get green. Pre-existing failures: list them, do not hide them.
   - After parts B, D and E: re-read your own diff as a reviewer (correctness, leakage between train / test / lockbox, weights,
     patient grouping, missing-value handling) and fix what you find before moving on. Record what you found.
   - Look for hidden mistakes beyond the specs in the code you touch (same class of problems as the audit: labelled-only metrics,
     weight mismatches, silent fallbacks, leakage, defaults that turn missing into 0). Fix small, safe ones with tests; list bigger
     ones in the report with file:line and a proposed fix - do not start large unplanned redesigns tonight.
   - Pure numpy rule stays (no sklearn / torch in env 'css'). Mind the Mac's memory: tests one at a time, no parallel heavy jobs.

4. END OF NIGHT
   - Full isolated suite (tests/run_tests.sh, tests/run_uscore_tests.sh and the Percival checks) - record pass / fail counts.
   - Build the app zip from COMMITTED files of the work branch: bash tools/build_percival_dev_app.sh ~/PERCIVAL_releases
     -> Percival_v5.25-dev_<sha>.zip + _BUILD_INFO.txt; record the sha256. Do NOT install it, do NOT replace my installed app.
   - Update HANDOVER.md (state, new switches, rollback settings, zip name + sha256) and push the work branch.
   - Write docs/training/OVERNIGHT_REPORT_P2.3_P2.4.md (also pushed), plain language, in this structure:
       1. One-paragraph summary: what is done, what is blocked, is the build ready to install.
       2. Table: every item (P2.3 1-15, P2.4 0.1-0.3, D1-D5, harness, L1-L6) -> done / partly / blocked / finding wrong, commit sha,
          tests added, one line on what it does for me in the app.
       3. Findings verified true / wrong (each F-D and F-L, each audit finding touched), with the evidence.
       4. Extra problems found during the night (file:line, severity, fixed or proposed).
       5. Test results (counts, any failures with output) and the byte-identical proofs.
       6. The decisions I must make in the morning, each as one clear question, in this order: merge the work branch; install the
          build; seal the lockbox (n = 120) with the new dialog; run part 0 loss tables on my data; which detector switches to compare;
          anything else you deferred.
       7. Exactly what I should click, in order, after installing the build (steps for the first cycle under the new plan).
   - Then stop. Do not start anything else.
```
