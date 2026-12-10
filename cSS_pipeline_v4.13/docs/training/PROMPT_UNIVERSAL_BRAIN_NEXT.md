# Prompt for Claude (Mac terminal): continue the PERCIVAL benchmark work

Paste everything below the line into Claude Code, started in the repository folder on the Mac.

---

You are continuing work on PERCIVAL (cSS detection on SWI MRI, research software). Repository `YourFavLittyGeek/cSS`, package
root `cSS_pipeline_v4.13/`.

1. `git fetch origin claude/universal-brain-percival-ideas-ijdqqp` and check it out. Work only on this branch.
2. Read, in order:
   - `CLAUDE.md` (root);
   - `cSS_pipeline_v4.13/HANDOVER.md` (hard rules, section 2);
   - `cSS_pipeline_v4.13/docs/training/HANDOVER_UNIVERSAL_BRAIN_WORK.md` (this job: state, code, rules, work list);
   - `cSS_pipeline_v4.13/docs/training/IDEAS_FROM_UNIVERSAL_BRAIN.md` (the reasoning).
3. Read the code before changing it: `uengine/percival/benchmark.py`, `analysis.py`, `meta.py` (`top30_all`,
   `exams_for_top30`, `RECIPES`, `CHAR_NEW`), `learners.py`, `validation.py`, `lockbox.py`, `split.py`, `app/percival_gui.py`
   (`gather`, `_maps`), `scripts/compare_grades.py`.
4. Run `python tests/test_benchmark.py` and `python tests/test_patch_parity.py` in the `css` env. Both must pass before you
   start.
5. Do the work list in HANDOVER_UNIVERSAL_BRAIN_WORK.md section 4, **one step at a time (A, then B, ...)**. After each step:
   - synthetic tests pass;
   - the full suite passes if shared code changed;
   - commit by explicit file name and push this branch;
   - **stop and give me a short numbered summary in plain language, no Terminal steps.**
   Do not start the next step until I say so.
6. Hard rules:
   - real data only on fresh clones, never the live project;
   - never open the lockbox;
   - split the graded cases only with my typed confirmation;
   - never kill ports 8765-8773 / 8800 / 8830 / 8831;
   - do not change `scripts/detect_css.py`;
   - no model promotion;
   - no force-push;
   - no merge into the main branch;
   - no pull request;
   - study codes only.
7. If a result contradicts the handover (for example, the ALBUS-only row does not give 45 / 46), stop and tell me. Do not
   adjust things to make it match.

Start with step A.
