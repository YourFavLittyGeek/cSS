# Task A: BASE weighted sensitivity

**Status: BLOCKED for the weighted estimate.** No BASE weighted sensitivity or confidence interval is reported here, because the committed records cannot support one. The unweighted point estimate is reported, with no interval.

## A.1 The existing estimator (verified in code)

The estimator is `cSS_pipeline_v4.13/reference_audit/tools/p1_free_read_analysis.py`, functions `ratio`, `sens_block` and `boot_strat` (lines 251-281):

- **Unit.** An R2 lesion: R2's free-read marks, grouped with `p1_analysis.group_lesions`.
- **Detected.** At least one mark of the lesion matches a shown object (MATCH_RULE).
- **Weights.** Each exam takes the weight of its design stratum:
  - A1 = 1, a census of the 35 A1 exams;
  - A3-pos = 25 / 10 = 2.5;
  - A3-neg = 31 / 10 = 3.1.

  The pool and sample sizes come from `free_read_sensitivity.json` → `design`.
- **Point estimate.** A ratio estimator: Σ_s w_s·shown_s / Σ_s w_s·n_s over studies with at least one R2 lesion.
- **Interval.** A study-clustered bootstrap that resamples studies with replacement within each stratum (A1, A3-pos, A3-neg). It uses 2,000 replicates, seed 20261206, and the 2.5th and 97.5th percentiles. Replicates with an undefined ratio are dropped.

**Is this appropriate for the design?** Broadly, yes. Exams were sampled by stratum, so stratified resampling of whole exams respects both the sampling design and the within-exam correlation of lesions. Three caveats apply:

1. **Small strata.** Only 10 exams were sampled per A3 stratum, and only the lesion-bearing ones enter the estimate. The percentile interval can therefore be unstable and anti-conservative.
2. **Variance of the weights is ignored.** The weights are treated as fixed, and the finite-population correction is not applied.
3. **Coverage.** The estimate covers 91 of 117 exams (A1 plus A3); the 26 A2 exams are not represented.

These caveats belong in the paper.

## A.2 Why the BASE weighted value cannot be computed here

The ratio needs, for every free-read exam, three things: (i) its design stratum, (ii) its number of R2 lesions and (iii) its number of lesions shown under BASE.

| Need | Committed? | Where it is |
|---|---|---|
| (ii) R2 lesions per exam | Yes | `audit/free_read_results/free_read_per_study_counts.json` |
| (i) Stratum per exam | **No** | `~/PERCIVAL_P0_RUNS/phaseA_plan/phaseA_plan.csv` (Mac-local, the `--plan` argument). `phaseA_plan_summary.json` holds counts only. |
| (iii) BASE shown per exam | **No** | `final_m.py` writes `--out/per/<study>.json`. Only the merged `final_m_summary.json` (totals) was committed. |
| P1 shown per exam | **No** | The `--cache` of `p1_free_read_analysis.py`, which is local and deleted. |

Without (i) and (iii), the weighted estimate is not identifiable. I did **not** transfer the P1 weighted-to-unweighted ratio (×1.25) onto BASE. That transfer would assume the same per-stratum distribution of misses, which BASE changes. The same blocker means the historical P1 weighted value **could not be reproduced in this container**; it can only be read from the committed JSON.

## A.3 What can be stated now (committed outputs; arithmetic only)

| Configuration | Subset | Exams with R2 lesions | R2 lesions | Shown | Unweighted | Weighted [95 % CI] | Source |
|---|---|---|---|---|---|---|---|
| P1 (arm b) | 55 exams incl. Study-020 | 34 | 141 | 53 | 0.376 [0.223, 0.596] | 0.467 [0.291, 0.687] | `free_read_sensitivity.json` sensitivity.b.lesion |
| P1 | Study-020 excluded | 33 | 139 | 52 | 0.374 [0.231, 0.593] | 0.467 [0.297, 0.681] | `followup_sensitivity.json` runs.all_exams_except_Study-020 |
| P1 | Study-020 and Study-027 excluded | 32 | 96 | 50 | 0.521 [0.424, 0.627] | 0.614 [0.513, 0.715] | same file, runs.excluding_Study-020_and_Study-027 |
| **BASE** | Study-020 excluded | 33 patients | 139 | 71 | **0.511 (no CI)** | **not computable** | `final_m_summary.json` tables.BASE.free_read.all |
| **BASE** | Study-020 and Study-027 excluded | 32 patients | 96 | 64 | **0.667 (no CI)** | **not computable** | same file, excluding_Study-027 |
| BASE | Study-027 only | 1 | 43 | 7 | 0.163 | n/a | subtraction |

Notes on the table:

- The P1 intervals are those committed by the original tool.
- The BASE unweighted values are simple proportions. **They are not study-clustered and carry no valid interval.** A binomial interval would ignore the clustering of lesions within exams and is deliberately not given.
- **Unchanged inputs.** BASE and P1 share the same 139 lesions, the same grouping rule (lesion grouping on arm-B objects) and the same matching rule, so the numerators are comparable. Paired change: +19 lesions shown (52 → 71) overall and +14 (50 → 64) without Study-027.

**Hemisphere and patient level.** BASE (`final_m_summary.json`) shows a lesion in 32 of 33 R2-positive patients, or 31 of 32 without Study-027. This is a patient-level *any-lesion-shown* count. It is not the R2-grade-based "patient" sensitivity of the P1 tool, whose definition also requires grade ≥ 1. The two are not interchangeable.

## A.4 Exact procedure to unblock (needs the owner's Mac; no data change)

1. Re-run the BASE arm: `final_m.py run --pass m` on the 65 exams, or reuse the existing `per/*.json` if they are still on disk.
2. Run `p1_free_read_analysis.py analyse` with `--plan ~/PERCIVAL_P0_RUNS/phaseA_plan/phaseA_plan.csv --manifest …`. The arm-b cache must be replaced by the BASE lists. This needs a small new adapter or an `--arm-dir` option in a **Stage 1.5 copy** of the tool; the production tool should not be edited.
3. Use `--exclude Study-020`, and then `--exclude Study-020,Study-027`.
4. As a parity check, re-run P1 arm b and require 0.4669 and 0.6138 exactly.
5. Commit only the output JSONs (study codes and counts only).

An alternative, which needs no detector re-run, is to export two de-identified tables to the repository:

- `study, stratum`, derived from the plan CSV;
- `study, n_R2_lesions, n_shown_BASE`, derived from `per/*.json`.

With those two tables, `ratio` and `boot_strat` can run here unchanged.
