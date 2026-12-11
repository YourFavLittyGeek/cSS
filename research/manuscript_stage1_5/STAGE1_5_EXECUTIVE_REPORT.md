# Stage 1.5 executive report: scientific evidence completion

Date: 2026-12-11. Branch `claude/inspiring-rubin-bcw8ef` @ a01b1b1. Nothing was committed or pushed.

**What was actually done.** I read code and committed outputs, and performed arithmetic on committed outputs (`analysis/stage15_derive.py`; input SHA-256 values are in `analysis/stage15_derived.json`). **No detector, model, bootstrap or MRI processing was run.** Every interval quoted was computed by the original tools and is cited as such.

## 0. Baseline inventory

**Files written:** only new files in `research/manuscript_stage1_5/`.

**Inputs read (unchanged):**

- `audit/free_read_results/*.json` and `audit/p1_results/lesion_level_v1.json`;
- `cSS_pipeline_v4.13/audit/final_results/*.json`;
- `cSS_pipeline_v4.13/reference_audit/117_review_recovery/*`;
- `cSS_pipeline_v4.13/docs/training/{BENCH_STEP_A_RESULTS,FINAL_JOB_REPORT}.md`;
- tools: `p1_free_read_analysis.py`, `final_m.py`, `final_l.py`, `bench_run.py`, `uengine/percival/{validation,meta,nested}.py`.

The Stage 1 package and the untracked `research/stage1_independent_audit/` were not modified.

**Inputs that are Mac-local (not in Git) and block several tasks:**

- `phaseA_plan.csv` (per-exam strata);
- `final_m` `per/<study>.json` (per-exam BASE fates);
- the arm caches;
- `folds_v1.json`;
- the benchmark `scorecard.jsonl` and out-of-fold scores;
- the registry's id per exam.

## 1. Main findings

1. **The BASE weighted sensitivity cannot be computed from the repository.** The estimator is a ratio estimator with design weights (A1 = 1, A3-pos 2.5, A3-neg 3.1) and a stratified, study-clustered bootstrap (2,000 replicates). It is appropriate for the design, with small-stratum caveats. It needs per-exam strata and per-exam fates, and neither is committed.
   - BASE unweighted: **71 of 139 = 0.51**, and **64 of 96 = 0.67 without Study-027**. No valid interval exists.
   - P1 (historical) weighted: 0.47 [0.30, 0.68], or 0.61 [0.51, 0.71] without Study-027.
   - On the same 139 lesions, BASE shows 19 more lesions than P1.
2. **Study-027 dominates the misses** (43 lesions in one exam):
   - 32 of 52 never-generated lesions under BASE, and 37 of 64 under P1 (not 65: that figure included Study-020);
   - 36 of 68 lesions not shown under BASE;
   - it moves P1's weighted estimate by 0.15.

   **Candidate generation remains the largest failure class without it:** 20 of 32 not shown under BASE (darkness 7, zone-WM 5, seed 4, pial band 2, ridge 2). The absolute numbers are small, and the per-exam spread is unknown. The fast owner tags (27 real, 10 misplaced, 1 not cSS) are a screen, not an adjudication.
3. **NOX is the strongest validated component.** AUROC 0.892 [0.846, 0.924] at seed 0 (patient bootstrap); 5-seed mean 0.905 (L6) and 0.910 (benchmark). ALBUS's own ranking is 0.705 [0.642, 0.758].
4. **The integrated system shows no meaningful improvement over NOX:**
   - frozen-v1 0.911 vs NOX 0.910, with identical top-30 counts and no paired CI;
   - ALBUS+NOX is below NOX in all 5 seeds;
   - NOX+LUMOS gains +0.005 on average. Its CI excludes 0 in only 1 of 5 seeds, it is leakage-affected, it failed the pre-registered re-admission rule, and LUMOS is off in the shipped recipe.
   - The committed "CI [−0.006, 0.023]" is a mean of per-seed bounds, **not a confidence interval**.
5. **Stacking leakage (R7)** affects the L6 combiner estimates only. The benchmark's frozen-v1 is nested on outer-training rows, and single components are unaffected. A fully nested procedure (`nested.py`) exists but was not run.
6. **Patient grouping:**
   - Folds are grouped by app registry id (verified by construction in code).
   - The registry (106 ids for 116 exams) conflicts with the recovery keys (99 distinct keys, no repeat exams, 18 blank) for at least 10 exams.
   - The 14 "test"-partition exams are inside the CV, so **there is no held-out test set**.
   - Patient independence is **not verified**.
7. **Denominators:**
   - 1,770 → 1,765 is reconciled (Study-020's 5 candidates).
   - 1,765 → 1,761 (4 unread) is unexplained.
   - 189 (R2 lesions + R1 marked lesions) and 191 (R1 cSS candidates + 52 drawn marks) are **different evaluation sets**. Both contain "139" by coincidence.
   - 88 marks → 50 lesions is reconciled; the 52 drawn marks are not.
   - The provenance of `radiologist_grades.csv` and the tagger's identity are unknown.
8. **Architecture:** a rule-based generator plus a logistic-regression ranker. "Hybrid AI system" overstates it. The Percival score is a candidate-level score, not a patient-level probability.

## H. Publication readiness

Journal instructions were **not verified**: the Neurology author centre returned HTTP 403 earlier, and no current official source was accessed in this stage.

| Option | Sufficient now | Still required | Must be excluded or qualified | Design fit |
|---|---|---|---|---|
| 1. Imaging-informatics / computational methods journal | Pipeline description; failure-mode analysis; NOX internal CV with patient-clustered CIs; negative LUMOS result; leakage assessment | BASE weighted estimate (decision 1); paired frozen-v1 − NOX CI or drop the stack; identity verification or a softened claim | Clinical accuracy; "validated"; "hybrid AI"; stack superiority | **Best fit**, as a development and technical-failure-analysis paper |
| 2. Neuroimaging methods journal | As above | As above, plus independent adjudication of the reference (at least Study-027) and ideally a second free reader | Generalisability; reader-independent sensitivity | Acceptable, with a second reader |
| 3. Neurology Research Article | Not sufficient | Independent multi-reader reference, external or held-out cohort, clinical population description (ethics, demographics), patient-level clinical endpoint | Almost all performance claims would need qualification as development estimates | **Not supported** by the current design (single site, single reader, no held-out set) |

## Remaining decisions

See `AUTHOR_DECISIONS_REQUIRED.md`. The blocking items are:

1. authorise the per-exam export or the BASE re-analysis;
2. the primary configuration (BASE recommended);
3. Study-027 handling and adjudication;
4. the identity-vault verification.
