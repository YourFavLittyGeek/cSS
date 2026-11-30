# P. Experimental Branch Isolation Report

Date: 2026-11-30 · Stage: discovery and planning only · No source, data or configuration changed.

Labels used in every report: **[V]** verified fact (checked in git or code) · **[A]** assumption · **[U]** unknown · **[R]** recommendation.

## 1. Required confirmations (Part 0.4)

| # | Item | Result |
|---|---|---|
| 1 | Protected baseline branch | **`claude/phase0-safety`** (the same commit is on `claude/css-detection-audit-2esnbb`, which the HANDOVER calls "main/default on GitHub") [V] |
| 2 | Protected baseline commit | **`3466ecb240c54aaa0b1483bdba78d4a417c9af7e`**. It is the docs commit on top of the last code commit `ee1bd97` (the final GUI build), dated 2026-11-30 10:34 -0500 [V] |
| 3 | Working-tree status | This cloud clone has a clean tree (0 changed files) [V]. The user's Mac worktrees (`~/percival_code_only`, `~/Projects/cSS`, `~/Projects/cSS-unified-score-ml`) were **not inspected** because they aren't reachable from this session [U] |
| 4 | Experimental branch | `experimental/windows-university-vault` was created **locally** at `3466ecb` [V]. It was **not pushed**: this session may push only to `claude/percival-windows-audit-plan-l646uh`, so pushing the experimental branch needs your approval |
| 5 | Experimental working directory | Proposed: `Percival_Development/Percival_Experimental_Windows/` as a separate `git worktree` of the experimental branch. **Not created**: the worktree step was blocked by this session's permission guard [V] |
| 6 | Production isolation | Guaranteed for this stage: only git reads, one fetch, one local branch creation, and new files under `Migration_Planning/`. No data, database, vault, Pensieve or registry access exists from this container [V] |

## 2. Where these reports live
- The reports are committed on the session branch `claude/percival-windows-audit-plan-l646uh`, in a new folder `Migration_Planning/`, and touch no other files.
- That branch was at `3bbfa14` (v5.14, identical to `main` / `release/v5.14`) [V]. These documents are the only change on it.
- No protected branch (`main`, `release/v5.14`, `claude/phase0-safety`, `claude/css-detection-audit-2esnbb`, tag `percival-v5.25-dev-20261125`) was modified, reset, rebased or force-pushed [V].

## 3. Isolation rules for the future experimental project [R]
- **Branch:** all experimental work goes on `experimental/windows-university-vault`. It is never merged into `claude/phase0-safety` or `main` without a separate approval. Promotion happens only through the validation in report O.
- **Directory:** use its own worktree or clone. Never use `~/percival_code_only` (the HANDOVER says `~/Projects/cSS-unified-score-ml` shares worktree metadata with it, so never touch either one).
- **Configuration:** a new application ID (`PercivalExperimentalWin`) and new env vars (`PERCIVAL_EXP_BASE`, not `CSS_BASE`). Settings, `app_data/` and the keystore namespace are all separate.
- **Ports:** keep away from 8765–8773, 8800, 8830, 8831, 8857/8858. Use 8900+ instead.
- **Python:** a separate environment (`percival-exp-win`) with locked dependencies. Never reuse `~/miniforge3/envs/css`.
- **Data:** synthetic data only (`uengine/synthetic.py`, `scripts/make_synthetic.py`, phantoms). University storage stays disabled behind an explicit feature flag (`vault.backend = disabled`) until approved.
- **Tests:** extend the existing guard `tests/_isolation.py` / `tests/run_isolated_suite.py` (temp HOME, write-refusing guard) so it also refuses UNC paths and the PostgreSQL production DSN.

## 4. Actions that need your permission
1. Push `experimental/windows-university-vault` to GitHub.
2. Create the separate worktree directory.
3. Whether the experimental branch should start from `3466ecb` (recommended) or from `ee1bd97` (the same code without the HANDOVER note).

## 5. Stage 2 update: branch and directory prepared and verified (2026-11-30)
- **Scientific baseline (protected):** `3466ecb240c54aaa0b1483bdba78d4a417c9af7e`.
- **Reported final GUI build (recorded separately, not the baseline):** `ee1bd97`. It is the code parent of `3466ecb`, which adds only the HANDOVER note.
- **Pushed:** `experimental/windows-university-vault` → GitHub at `3466ecb` (a new ref; no existing ref was touched).
- **Verification:** `git ls-remote origin` taken before and after the push and diffed. The **only** difference is the added line `3466ecb… refs/heads/experimental/windows-university-vault`. `main`, `release/v5.14`, `claude/phase0-safety`, `claude/css-detection-audit-2esnbb`, every other branch and the tag `percival-v5.25-dev-20261125` are unchanged.
- **Separate working directory:** `/home/user/Percival_Development/Percival_Experimental_Windows` (a git worktree of the experimental branch, in this cloud container). Its tree is clean, with HEAD = `3466ecb`.
- **Mac installation and research data:** not reachable from this container, so **neither operation could modify them**. Both operations were git-only, on GitHub and in this container. On your Mac, the existing worktrees (`~/percival_code_only`, `~/Projects/cSS`, `~/Projects/cSS-unified-score-ml`) gain nothing unless someone fetches. A fetch only adds a remote-tracking ref and does not change their checkouts.
- **Recommended on the Mac, only when you choose:** create a new folder outside those worktrees with `git clone --branch experimental/windows-university-vault … ~/Percival_Development/Percival_Experimental_Windows`. Don't use `git worktree add` from `~/percival_code_only`, because of the shared-metadata warning in the HANDOVER.
