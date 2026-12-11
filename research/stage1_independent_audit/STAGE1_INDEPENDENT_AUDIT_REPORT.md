# Independent scientific audit of the Stage 1 manuscript-planning package

**Audited package:** `research/manuscript_neurology_stage1/STAGE1_SCIENTIFIC_RECONSTRUCTION_PACKAGE.md` (+ .docx), branch `claude/inspiring-rubin-bcw8ef`, commit a01b1b1.

**Method.** Every quantitative claim was traced to committed primary records:
- JSON outputs;
- audit reports;
- benchmark scripts;
- source code.

The package was **not modified**. This report is new, is not committed and is not pushed. No data, labels, mappings, configurations or models were touched. No computation re-ran a detector or a model; the derived numbers below are arithmetic on committed JSON counts.

**Source abbreviations used below:**

| Code | Path |
|---|---|
| FR | `audit/PERCIVAL_FREE_READ_RESULTS.md` |
| FRJ | `audit/free_read_results/free_read_{lesion_fates,sensitivity,per_study_counts}.json` |
| FU | `audit/PERCIVAL_FREE_READ_FOLLOWUP.md` |
| FUJ | `audit/free_read_results/followup_{sensitivity,zone_darkness}.json` |
| P21 | `audit/PERCIVAL_P21_REPORT.md` |
| FJ | `cSS_pipeline_v4.13/docs/training/FINAL_JOB_REPORT.md` |
| FJM | `cSS_pipeline_v4.13/audit/final_results/final_m_summary.json` |
| L6 | `cSS_pipeline_v4.13/audit/final_results/final_l6_pair.json` |
| BENCH | `cSS_pipeline_v4.13/docs/training/BENCH_STEP_A_RESULTS.md` |
| REC | `cSS_pipeline_v4.13/reference_audit/117_review_recovery/` |
| TAGS | `cSS_pipeline_v4.13/audit/final_results/final_tags_summary.json` |

---

## 1. Executive verdict

**The Stage 1 package is directionally sound but not scientifically reliable as it stands.**

What is sound:
- The core distinction it draws, candidate ranking versus lesion detection, is correct.
- Most of its numbers are copied accurately.

What is wrong. It contains **four material errors**, each caused by not consulting records that are committed in the repository:

1. **"The reason for excluding Study-020 is not recorded" is false.** FU line 4 and FJM `excluded` record the owner decision of 2026-12-07: a processing problem. The SWI is 1072 × 1272 × 120 at 0.17 mm in-plane, about 164 M voxels, and each detector run takes about 25 min and 7 GB.
2. **"No primary record of 65 free-read exams" is false.** P21 line 176 and the P21 merge checklist line 74 define 65 = 54 free-read exams (55 − Study-020) + 26 R1-marked exams − 15 overlap. 65 is a *union of two reference sets*, not a free-read count.
3. **"The current default has not been evaluated against R2" is false.** P21 §2 and FJ §2 / FJM (arm BASE = "the current app defaults (P2.1 zone + 4 mm WM, soft rules, soft E1 core)") evaluated it on the same 139 R2 lesions: **71/139 shown** (unweighted), against 52/139 for the configuration behind 0.47. *Weighted* estimates for the current default are not in the records.
4. **"Free-read detector c2add886 not present in the clone" misreads the record.** c2add886… is the SHA-256 pin of `detect_css.py`, not a git commit. The current file hashes to 7077663d (verified here: `sha256sum` → 7077663dffb1). The pin history is c2add886 → 7077663d (P21 §11). No commit in this clone contains the c2add886 file content. P21 §1 item 5, however, reports byte-identical outputs to production with the new switches off, on 65/65 exams.

It also **understates two problems**:

- **The 0.47 result describes a superseded detector file and configuration.** Under the current defaults, R2 lesion detection is higher: 71/139 = 0.51 unweighted, or 64/96 = 0.67 without Study-027.
- **The influence of Study-027 is larger than the package conveys.** Without it, R2 lesion sensitivity under the configuration behind 0.47 rises from 0.47 to **0.61 weighted [0.51, 0.71]** (FU §1).

Its central narrative needs re-qualification. Candidate generation *is* the largest single category of loss in every configuration and in every subset. Its magnitude, however, is dominated by one examination. Under the current defaults and without that examination, 20 R2 lesions remain never generated, spread across a handful of patients (§4).

---

## 2. Verified evidence table

Status codes:
- **V**: verified in a primary record;
- **V\***: verified, but the Stage 1 wording is wrong or incomplete;
- **NV**: not verifiable from the repository.

| # | Claim | Reported | Primary source | Status | Qualification |
|---|---|---|---|---|---|
| 1 | Weighted R2 lesion sensitivity | 0.47 [0.29, 0.69] | FRJ `free_read_sensitivity.json` → sensitivity.b.lesion: weighted 0.4673, ci95 [0.2906, 0.6871] | V | 55 exams incl. Study-020; arm (b), the P1 defaults; detector pin c2add886 |
| 2 | Unweighted | 53/141 | same: n_detected 53, n_units 141, unweighted 0.3759 [0.2232, 0.5960] | V | — |
| 3 | 88 not shown; 65 never generated | 88 / 65 | FRJ `free_read_lesion_fates.json` fates.b: shown 53, outline_incomplete 10, rule 3, gate 10, never_generated 65; stages zone 29, darkness 26, ridge 5, seed 5 | V | R2 lesions, arm (b) |
| 4 | 37 of 65 from one exam | 37 | FUJ `followup_sensitivity.json` runs: never_generated 64 (excl. Study-020) → 27 (excl. 020 + 027) ⇒ Study-027 = 37 | V | Study-027 = 43 R2 lesions (FRJ per_study) |
| 5 | Without Study-027 | — | FU §1 table "without Study-027": new defaults 50/96; weighted 0.61 [0.51, 0.71]; hemisphere 0.84; patient 0.87 | V (absent from Stage 1) | also excludes Study-020 |
| 6 | Current default vs R2 | "not measured" (Stage 1) | FJM tables.BASE.free_read: shown 71/139 (all); 64/96 without Study-027 | **V\***: Stage 1 wrong | unweighted only; same 54 exams |
| 7 | NOX AUROC | 0.910 [0.906, 0.914] | BENCH table (5 seeds, min–max) | V | development CV; seed range, not a CI |
| 8 | ALBUS AUROC | 0.707 [0.694, 0.724] | BENCH | V | no fitting (score_v4 order; `bench_run.py` docstring) |
| 9 | Stack (frozen-v1) | 0.911 [0.906, 0.916] | BENCH | V | not better than NOX (§6) |
| 10 | NOX in L6 | "0.91" (FJ) | L6 per seed: 0.891, 0.912, 0.906, 0.905, 0.908 (mean 0.904) | V\* | a separate run from BENCH; "0.91" rounds a mean of 0.904 |
| 11 | ALBUS + NOX combiner in L6 | — | L6: 0.885, 0.911, 0.893, 0.898, 0.905 (mean 0.898) | V (absent from Stage 1) | **below NOX in 5/5 seeds** |
| 12 | LUMOS depth1 alone | 0.793 (0.811) | FJ §4 (L1) | V | training AUROC 1.0 |
| 13 | NOX + LUMOS − NOX | +0.005 [−0.006, +0.023] | L6 summary: auc_delta_mean 0.00518; ci95_lower_mean −0.00644; ci95_upper_mean 0.02264 | V\* | the "CI" is the **mean of per-seed bounds**, not a pooled interval. Seed 0 alone gives +0.015 [+0.0005, +0.040] |
| 14 | Acquisition-only AUROC | 0.45 [0.34, 0.56] | FJ §4 | V | unit = patient |
| 15 | Protocol hold-out (NOX) | 0.828 / 0.891 | BENCH | V | — |
| 16 | 99 vs 106 patients | — | REC summary.json n_patients 99 (18 blank keys); L6 `patients` 106; `reference_audit/tools/final_l.py` line 6: "Patients = the identity registry's patient ids (the app's grouping)" | V (both) / NV (mapping) | §5 |
| 17 | 1,770 / 1,765 / 1,761 | — | REC manifest (Study-020 n_calls 5); BENCH; L6 labelled 1761, unread 4 | V | cause of the 4 unread: NV |
| 18 | Study-020 exclusion reason | "not recorded" (Stage 1) | FU line 4; FJM excluded | **V\***: Stage 1 wrong | processing problem |
| 19 | 55 vs 65 | "65 not found" (Stage 1) | P21 line 176; merge checklist line 74 | **V\***: Stage 1 wrong | 65 = 54 + 26 − 15 |
| 20 | Weights | 1 / 2.5 / 3.1 | FRJ design: A1 35 (w 1), A3-pos 10 of 25 (2.5), A3-neg 10 of 31 (3.1); ratio estimator | V | 91/117 represented |
| 21 | R2 = RAD | — | FR summary item 6 | V (as stated) | radiologist_grades.csv provenance "pending" (REC) |
| 22 | Stacking leakage note | — | FJ §7 item 4: "R7: mild stacking leakage"; "R1: nested does not run the 5-seed averaging" | V | not quantified |
| 23 | Reader self-tags of lost lesions | — | TAGS: 69 real, 12 misplaced, 1 not cSS, 1 untagged of 83 (BASE, free-read + marked); Study-027: 27 real / 10 misplaced / 1 not cSS of 38 | V | "owner tags (one reader)". The tagger is not named in the record (NV) |

---

## 3. Critical discrepancies

### Resolved here

| ID | Competing values | Sources | Supported | Note |
|---|---|---|---|---|
| R-1 | Study-020 reason "not recorded" vs "processing problem" | Stage 1 vs FU/FJM | processing problem | Stage 1 error |
| R-2 | 55 vs 65 exams | FRJ (55 R2 reads) vs P21 (65 = 54 + 26 − 15) | both are correct, for different sets | Stage 1 error ("not found") |
| R-3 | Current default "unevaluated" vs 71/139 | Stage 1 vs FJM | 71/139 (unweighted) | Stage 1 error |
| R-4 | c2add886 "commit missing" vs file pin | Stage 1 vs P21 §11 | file pin | Stage 1 error. Old file content not in the repository; P21 claims switch-off byte-identity |
| R-5 | 141 vs 139 R2 lesions | FRJ (incl. Study-020's 2) vs FU/FJM (excl.) | both | always state which |
| R-6 | 1,770 → 1,765 | REC manifest | 5 Study-020 calls | — |
| R-7 | 37 / 65 | FUJ arithmetic | 37 | — |
| R-8 | 191 vs 189 lesion denominators | BENCH (R1 calls + drawn marks, candidate-level top-30) vs FJM (139 R2 + 50 R1-marked lesions = 189) | different sets | 189 = 139 + 50 (FJM tables) |

### Unresolved

| ID | Issue | Needed |
|---|---|---|
| U-1 | 99 vs 106 patients | identity-registry export (§5) |
| U-2 | Provenance of `radiologist_grades.csv` | author |
| U-3 | Cause of the 4 unread clone candidates | repository run log on the Mac |
| U-4 | 88 R1 marks vs 52 "drawn marks" in BENCH/L6 | selection rule (likely the marks with valid patch maps, given `final_l.py` line 67 `if m.get("maps") is not None`, but **unverified**) |
| U-5 | Weighted sensitivity for the current default | re-run of the existing analysis tool with BASE fates |
| U-6 | Per-exam distribution of arm-(b) never-generated lesions | per-lesion fates are not committed (FRJ per_study holds counts only) |
| U-7 | Identity of the "owner" tagger | author |
| U-8 | Proper pooled CI for ΔAUROC | re-analysis |

---

## 4. 37/65 sensitivity analysis

All numbers derive from committed counts:
- arm (b): FRJ / FUJ;
- arm BASE: FJM.

"Not shown" = outline incomplete + rule + gate + never generated.

### Arm (b): P1 defaults, the configuration behind 0.47

| Subset | R2 lesions | Shown | Not shown | Never generated (share of not shown) | Weighted lesion sens. |
|---|---|---|---|---|---|
| All 55 exams | 141 | 53 | 88 | 65 (74 %) | 0.47 [0.29, 0.69] |
| 54 (excl. Study-020) | 139 | 52 | 87 | 64 (74 %) | 0.47 [0.30, 0.68] |
| **53 (excl. Study-020 and Study-027)** | **96** | **50** | **46** | **27 (59 %)** | **0.61 [0.51, 0.71]** |
| Study-027 alone (derived) | 43 | 2 | 41 | 37 (90 %) | — |

**Composition of the 46 not-shown lesions without Study-027:**

| Fate | Lesions |
|---|---|
| Never generated | 27 |
| Outline incomplete | 10 |
| Removed by gate | 6 |
| Removed by rule | 3 |

By stage, the never-generated lesions without Study-027 are zone 13, darkness 7, ridge 5, seed 3 (FR §3). FR quotes this split with Study-020 still included, so it totals 28. Study-020's one never-generated lesion cannot be assigned to a stage from committed files.

### Arm BASE: current app defaults (zone + 4 mm WM, soft rules, soft E1 core; detector 7077663d)

| Subset | R2 lesions | Shown | Not shown | Never generated (share of not shown) | Unweighted sens. |
|---|---|---|---|---|---|
| 54 exams | 139 | 71 | 68 | 52 (76 %) | 0.51 |
| **53 (excl. Study-027)** | **96** | **64** | **32** | **20 (63 %)** | **0.67** |
| Study-027 alone (derived) | 43 | 7 | 36 | 32 (89 %) | — |

**Distribution of the 20 never-generated lesions in the remaining exams.** Counts are lesions (patients), from FJM BASE `excluding_Study-027` / FJ §2:

| Stage | Lesions (patients) |
|---|---|
| Zone, WM/deep beyond +4 mm | 5 (4) |
| Zone, beyond the pial band | 2 (2) |
| Darkness | 7 (5) |
| Ridge | 2 (2) |
| Seed | 4 (3) |

That makes at most 16 patient-buckets, with overlap possible. No single remaining exam is shown to dominate. Per-exam identities are not in the committed summary.

### Effect of the reader's own re-review

FJ §11 / TAGS, BASE configuration, free-read + marked lesions combined:
- 69 of the 83 lesions not shown were tagged "real, clearly visible";
- without Study-027, 42 of 45 were tagged real;
- 10 of Study-027's 38 lost marks were tagged "mark misplaced".

This is one reader re-tagging their own marks, so it is not adjudication.

### Conclusion

| Question | Answer |
|---|---|
| Is generation the largest category of loss? | **Yes**, in every configuration and subset: 59–76 % of not-shown lesions |
| Is it "the principal bottleneck" in an absolute sense? | **Not established.** Without Study-027 under the current defaults, 20 never-generated lesions remain against 12 lost after generation (8 outline-incomplete, 4 gate) |
| How much of the effect is one exam? | Study-027 alone is 37/65 (arm b) or 32/52 (BASE) of all never-generated lesions. Its marks lie 5–16 mm under the cortex (FJ §2 point 1) and some are tagged misplaced |

**Defensible wording:** "most lesions that were not shown had never been generated as candidates; one examination contributed over half of these, and in the remaining examinations generation failures were fewer and spread across several mechanisms."

---

## 5. Patient-mapping audit (99 vs 106)

**What the records show:**

1. **Recovery audit (REC).**
   - 117 exams; 99 have a salted patient key, one exam each (`n_patients_multiple_exams: 0`).
   - 18 exams have **blank** keys, because the mapping lives only in the identity vault, which the recovery tool did not open (RECOVERY_INVENTORY §1).
2. **Benchmark and L6.**
   - The patient = "the identity registry's patient ids (the app's grouping)" (`reference_audit/tools/final_l.py` line 6).
   - Exams without an id are skipped (line 57: `if not pat: … "no patient id"`).
   - All 116 exams contributed candidates (1,765 = 1,770 − 5), so the app registry assigned an id to every exam, including the 18.
3. **Arithmetic.** 116 exams → 106 ids means **at least 10 exams share an id with another exam**. Among the 98 resolved exams in the benchmark (99 − Study-020's patient), REC finds no multi-exam patient. So every shared id must involve at least one of the 18 unresolved exams.
4. **Fold separation.**
   - `bench_run.py` line 246 stops if the frozen folds do not cover exactly the row patients.
   - `validation.check_partitions` requires all of a patient's exams to be in one partition.
   - Folds are built per registry id.
   - **Under the registry grouping, no patient crosses folds.**
5. **What cannot be verified.** Whether the registry ids are *correct*, i.e. whether two ids belong to one person (leakage) or one id merges two people (harmless for leakage). The registry and the vault are not in the repository. The fold file (sha 782050580c83b99d) is not committed.

**Implication.** "Patient-grouped cross-validation" may be claimed **only as "grouped by the application's identity registry"**, with the 18-exam caveat. "Patient-separated" in the strict sense requires an export of the exam → registry-id map, checked against the vault. The *direction* of the 99/106 difference is also worth noting: 106 < 116 means the registry *merges* exams, which is the conservative direction for leakage. Leakage would arise only if a true patient were *split* across ids, and that cannot be excluded.

---

## 6. Model-performance audit

| Model | Configuration (source) | AUROC | Verdict |
|---|---|---|---|
| ALBUS | score_v4 order, no fitting (`bench_run.py` docstring) | 0.707 [0.694, 0.724] | V |
| NOX | `learners.fit_tabular('logistic')` on `meta.CHAR_NEW` (35 inputs), training_weights (`bench_run.py`) | BENCH 0.910 [0.906, 0.914]; L6 run mean 0.904 | V; the two runs differ by about 0.006 |
| frozen-v1 | ALBUS recalibration + NOX logistic, component OOF logits averaged over 5 inner fold seeds, stack_reg combiner (`bench_run.py` docstring; `meta.RECIPES`) | 0.911 [0.906, 0.916] | V |
| ALBUS + NOX (L6 combiner, cross-fitted) | L6 design string | mean 0.898; < NOX in 5/5 seeds | V |
| LUMOS depth1 | 3 × 1,713-parameter DepthCNN ensemble | 0.793 | V |
| NOX + LUMOS | L6 | mean 0.910 | ΔAUROC +0.005 (per seed −0.006 to +0.015) |

**Does integration help?**
- In BENCH, frozen-v1 exceeds NOX by 0.001. The seed ranges overlap almost entirely and the top-30 counts are identical (45/46; 136/191).
- In L6, the cross-fitted ALBUS + NOX combiner is *below* NOX in every seed.
- **There is no evidence that combining ALBUS with NOX improves discrimination. The L6 data point weakly in the opposite direction.**
- LUMOS shows a small, inconsistent gain. The re-admission rule (written before the run: mean lower bound > 0) was correctly applied. Note, however, that "mean of per-seed bounds" is not a valid pooled CI.

**Validation design.**
- Development, patient(registry)-grouped 5-fold CV on frozen folds, 5 seeds.
- λ is nested.
- The stack has a documented mild leakage (FJ R7).
- Calibration and thresholds are fitted on development labels (code).
- The 14-exam historical test set was consulted, which is part of development.

**These are descriptive development estimates, not unbiased generalization estimates.**

---

## 7. Configuration audit

| Item | Configuration behind 0.47 (arm b) | Current app default (arm BASE) |
|---|---|---|
| Detector file | SHA-256 pin c2add886… (FR §2) | 7077663d… (this checkout; P21 §11 pin history) |
| Environment | CSS_CONF=0, CSS_E12_INPUTS=1, CSS_SOFT_RULES=1, CSS_SOFT_RULES_ORDER=1 (FR §2) | + CSS_ZONE_WM_MM=4, CSS_SOFT_E1_CORE=1 (`app/css_app.py:103–126`; FJ §2) |
| Code commit | merge d631e66 (FRJ: "branch detector = d631e66"); **not in this clone** | detector last changed in 71c4b16 (MERGE P2.1); present |
| R2 lesions shown | 53/141; 52/139 | 71/139 |
| Weighted sensitivity | 0.47 [0.29, 0.69] | **not computed** |
| Reproduced? | yes: FU rerun 2026-12-07 reproduces 52/139 (FUJ note: "reproduces ebe1c1e") | FJ: measurement runner byte-identical to BASE on 65/65 |

**Caveats:**
- The app icon runs bundle commit 6605a2f, not d631e66 (FU item 6). That is a deployment fact, not an evaluation input.
- The current detector file's equivalence to c2add886 with the new switches off rests on P21's byte-identity report. It cannot be re-run here.

---

## 8. Scientific interpretation

| Question | Evidence | Can claim | Cannot claim |
|---|---|---|---|
| 1. Does ALBUS generate candidates for reader lesions? | R2: 0.47 weighted (old config); 0.51 unweighted (current). Without Study-027: 0.61 weighted / 0.67 unweighted. Hemisphere about 0.84, patient about 0.87 | ALBUS shows about half of an aid-free reader's lesions and at least one lesion in most positive hemispheres, in development data, against one reader | an independent-reader sensitivity; a value for the current config with weighting; generalization |
| 2. Can NOX rank generated candidates? | AUROC about 0.90–0.91 against R1 calls | strong development discrimination among generated candidates against one candidate-assisted reader | accuracy against an independent reference; calibrated probabilities |
| 3. Does combining help? | BENCH +0.001; L6 combiner < NOX in 5/5 seeds; LUMOS +0.005 inconsistent | no measurable benefit | "hybrid AI improves performance" |

**The Percival score** is a development-calibrated, candidate-level frequency of R1 cSS calls. It is **not** a patient-level probability: patient summaries use the max candidate score, and calibration is fitted on development labels.

**Weighting versus reader independence.**
- **The weighting** (ratio estimator; A1 census w = 1, A3 strata w = pool/sample) corrects **examination sampling only**, for 91/117 exams, conditional on tier.
- **The tiers** were defined by disagreement between R1 and `radiologist_grades.csv`. Per FR, those grades come from the same person as R2 (RAD = R2), and their provenance is "pending" (REC).
- **The estimate** is therefore "sensitivity against R2, corrected for how R2's exams were sampled". It says nothing about independence from R2's own reading habits. It is **not** an independent-reader sensitivity.

---

## 9. Required additional analyses (prioritized)

1. **Weighted R2 sensitivity for the current default (BASE).** Rerun the committed analysis on BASE fates, with and without Study-027. Without it, the paper reports a superseded configuration. *(Existing data and tools.)*
2. **Identity-registry export.** Map the 116 exams → 106 registry ids, check the 18 unresolved exams against the vault, and confirm that no person spans folds. If the grouping changes, rerun BENCH. *(Existing data.)*
3. **Adjudication of Study-027.** Independently review its 43 marks (deep WM, 10 tagged misplaced) and decide whether they are cSS. Report the main results with and without it as a pre-specified sensitivity analysis. *(Second reader needed.)*
4. **Proper CIs.** Patient-cluster bootstrap CIs for BENCH AUROCs, and a pooled paired bootstrap for ΔAUROC (stack − NOX; LUMOS). *(Existing data.)*
5. **Per-exam fate tables.** Commit de-identified per-lesion fates (study code, fate, stage) for arms b and BASE. *(Existing outputs.)*
6. **Provenance of `radiologist_grades.csv`** and of the tagger identity. *(Author.)*
7. **A fully nested stack evaluation**, or drop the stack and report NOX as the ranking model. *(Existing data.)*
8. **Explain the 88 → 52 drawn marks** and the 4 unread candidates. *(Repository logs.)*
9. **An independent, adjudicated multi-reader reference and a never-consulted test set.** *(New data.)*

---

## 10. Publication recommendation

| Option | Supported now? | Minimum needed |
|---|---|---|
| Technical methods paper (e.g. an imaging-informatics or computational venue) | **After items 1, 2, 4, 6** | the current-default weighted result; verified grouping; real CIs; provenance. A Study-027 sensitivity analysis must be reported |
| Neuroimaging methods journal | **After items 1–7** | the above, plus Study-027 adjudication (or pre-specified exclusion), per-exam fates, and nested-stack clarity |
| *Neurology* Research Article | **No** | item 9: an independent adjudicated multi-reader reference standard, a never-consulted (ideally external) test set, cohort demographics and ethics, and preferably a clinically meaningful endpoint (focal vs disseminated grading accuracy, reader agreement or time with vs without the method) |

The Stage 1 recommendation is upheld in direction, but **sharpened**. The present evidence does not even support a methods paper until the current-default result is computed with the same weighted estimator and the patient grouping is verified.

**Journal instructions.** The Neurology author center refused automated retrieval earlier in this session (HTTP 403). It was not retried. **No journal requirement is verified.** The author must confirm the limits against the live site.

---

## 11. Author decisions required

1. **Which configuration is the paper about?** Recommendation: the current default (BASE), with the P1 configuration as history.
2. **How to treat Study-027.** Options: adjudicate it, pre-specify its exclusion, or report both. Its deep-WM marks conflict with the definition of cSS as superficial.
3. **Provide or authorize an export of the exam → identity-registry mapping** for the 116 exams, and a vault check of the 18 unresolved.
4. **Who produced `radiologist_grades.csv`, when, and was it blinded?** Also: who made the "owner tags"?
5. **Report NOX alone as the ranking model and drop the stack from the claims?** The evidence shows no stack benefit.
6. **Commit de-identified per-lesion fate tables** so that the analysis is auditable.
7. **Choose a target venue tier** given items 1–3 of §9.

*End of audit. No manuscript text has been written. Nothing has been committed or pushed.*
