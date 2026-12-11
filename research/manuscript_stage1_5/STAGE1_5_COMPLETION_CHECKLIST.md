# Stage 1.5 completion checklist

| Task / acceptance criterion | Status | Notes |
|---|---|---|
| Initial repository audit (branch `claude/inspiring-rubin-bcw8ef` @ a01b1b1; Stage 1 package and audit read; tools and schemas identified) | Completed | Baseline inventory in the executive report §0 |
| A. BASE weighted sensitivity | **Blocked** (requires author authorisation, decision 1) | The estimator was verified and documented. BASE unweighted 0.511 / 0.667. Strata and per-exam fates are not committed. |
| A. Reproduce P1 via the same pathway | Blocked | Same missing inputs; committed values only |
| B. Study-027 influence | Completed (aggregate level) | Primary vs exclusion analyses, stage split and share of misses |
| B. Independent adjudication | Requires author authorisation | Material and protocol specified; not performed |
| C. Patient grouping audit | Partially completed | Fold grouping verified in code. Registry vs recovery conflict (≥ 10 exams). Test partition inside the CV. |
| C. Vault verification | Requires author authorisation | Privacy-preserving procedure specified |
| D1. Model configurations | Completed | |
| D2. Clustered CIs: NOX, ALBUS, combiners (seed 0) | Completed (from committed outputs) | Patient bootstrap, 1,000 replicates |
| D2. Clustered CI for frozen-v1; paired frozen-v1 − NOX; pooled multi-seed CI | **Blocked** (requires authorisation, decision 5) | Per-candidate OOF scores are not committed |
| D2. Mean-of-bounds "CI" and seed ranges correctly labelled | Completed | |
| D3. Stacking leakage assessed | Completed | L6 combiners affected; benchmark frozen-v1 and single components not. Nested run feasible, not run. |
| D4. Recommendation | Completed | NOX alone as primary |
| E. Denominators and provenance | Partially completed | E5/E6 reconciled; E1, E2, E4, E7, E9 and E10 unresolved |
| F. Per-exam failure table | **Blocked** | Aggregate CSV only; no fabrication |
| G. Architecture and claims | Completed | |
| H. Publication readiness | Completed (journal instructions unverified) | |
| No data, labels, mappings, code or Stage 1 package modified; nothing committed or pushed | Completed | Only new files in `research/manuscript_stage1_5/` |
