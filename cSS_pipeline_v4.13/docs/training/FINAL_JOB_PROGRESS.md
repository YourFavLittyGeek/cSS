# FINAL JOB progress (resume file)

Job: `docs/training/FINAL_JOB_FOR_CLAUDE_MAC_2026-12-09.md`. Work branch `claude/percival-final` (worktree `~/Projects/cSS-p22b`, package
`cSS_pipeline_v4.13/`). Never merged by Claude. Clone work folder `~/PERCIVAL_FINAL/` (local, outside the project; MRI-derived files are
deleted per exam; results there are study codes / counts / measured numbers only).

| Item | Status | Commit | Next step / notes |
|---|---|---|---|
| 1 Merge P2.2c | done | 2e0f5ca on claude/phase0-safety + main (ff, pushed) | merge suite: 1 environmental failure (test_pensieve_move, AppleDouble files; passes alone) - final suite reruns it |
| M1/M2 runner | running (8/65 exams at 23:40) | d5adae3 | `reference_audit/tools/final_m.py run` started from `~/percival_code_only` (P2.2c tree, identical code); log `~/PERCIVAL_FINAL/m_run.log`, per-exam `~/PERCIVAL_FINAL/m_out/per/`; then `final_m.py summary --out ~/PERCIVAL_FINAL/m_out` |
| D1 soft gates default | done (code) | d5adae3 | `pipe_env` adds CSS_SOFT_GATES=1; rollback setting `p24_soft_gates: false`; measured as arm D1 in the M pass |
| T1-T4 cohorts | done (code + tests) | 0e4a714 | seal n required in the app; lockbox guard (never-touched patients, audit list); fresh_test retired; release internal validation; Process next N. Owner questions -> report |
| T5-T9, T11-T13 | engine part done | efd8f83 | GUI / reviewer / Model Center parts (T5 unread list, T6 incl_p record, T7 freeze, T9 recipe, T11, T12, T13a) still todo |
| L code + synthetic | done | 81305cf, f151ece | lumos-depth1, DepthEnsemble, PixelLogistic fix, LUMOS off; final_l.py; gather running (`~/PERCIVAL_FINAL/l_gather.log`) |
| M3 gallery + M4 | todo | | |
| D experiments | runner + phantom tests done | 1298cd9 | D pass waits for the M pass (one detector at a time) |
| L1 + L6 on clones | todo | | |
| T14-T15 | todo | | |
| Suite, build, report | todo | | |
