# 01 — Critical review of the first manuscript draft

**Object of review:** `research/manuscript/04_MANUSCRIPT_DRAFT.md` (201 lines) and `Percival_Manuscript_Draft.docx`. These files are kept unchanged. They were also read against the companion documents 01, 02, 03, 05 and 07 in `research/manuscript/`.
**Reviewer stance:** this is a hostile methodological review. The question for each section is whether a reader who knows MRI and statistics, but not this code base, could reproduce or judge the method from the text alone.
**Verdict:** the first draft is **not reconstructable**. It describes the system with component names, version labels and summary numbers. It contains no numbered equations. It refers twice to supplementary material that does not exist: "Supplementary S2" (equations) and "S3" (rule catalogue). It presents engineering decisions as if they were results.

## 1. Failure-type taxonomy used in this review

| Code | Failure type | Count in draft (approx.) |
|---|---|---|
| F1 | Names introduced without explanation (ALBUS, NOX, LUMOS, V53, E12, stack_reg, frozen-v1, lumos-depth1 …) | > 40 |
| F2 | Parameters stated without meaning or unit (z_thr −2.5, r_pct 85, 25 mm³, 0.75, 3 mm …) | ≈ 30 |
| F3 | Variables used without definition (pdist, tram, tube, depth, contact) | 12 |
| F4 | Algorithms named without steps (hysteresis, watershed growth, two-sweep Dijkstra, merge) | 9 |
| F5 | Measurements without a calculation (thickness, surface %, darkness, extent) | 15 |
| F6 | AI described without architecture or mathematics (LUMOS, NOX learner, meta-model) | 3 components |
| F7 | Metrics reported without interpretation (candidate AUC vs lesion sensitivity, top-30, FP/exam) | all results |
| F8 | Components without a stated purpose (missing indicators, spread/gap terms, fold intercepts) | 6 |
| F9 | Claims without evidence (“transparent”, “robust”, “protocol-independent”) | ≈ 8 |
| F10 | Concepts used before their prerequisites (z-score before normalisation; pial distance before the tissue mask) | ≈ 10 |

## 2. Section-by-section review

Each entry gives the **problem**, **why it matters**, the **missing explanation**, the **equations or figures needed**, and the **rebuild plan** (with the revision file that carries it out).

### Title and abstract
- **Problem.** The title is 34 words long. "Transparent" is used as a claim. The abstract gives AUC 0.91 next to lesion sensitivity 0.47 with no explanation of why they differ. "Development-stage" appears only once.
- **Why it matters.** A reader will read 0.91 as diagnostic accuracy. It is not: it is candidate-level discrimination among *already generated* candidates.
- **Missing.** The unit of analysis, the reference standard (one reader, R1, assisted by candidates), and the fact that there is no independent test.
- **Equations or figures.** None in the abstract. Figure 1 (architecture) is needed early.
- **Rebuild.** Shorter title. Use a structured abstract that states the unit of analysis for every number. → `09` §1–3.

### §1 Introduction and §2 Scientific rationale
- **Problem.** cSS is described clinically, but the *imaging physics* that makes cSS dark on SWI is never explained. Haemosiderin appears without the susceptibility mechanism.
- **Why it matters.** Every detector parameter (darkness, ridge filter scale, blooming, TE sensitivity) only makes sense if the signal mechanism is known.
- **Missing.** Signal decay, susceptibility-induced dephasing, blooming as a function of TE and B0, partial volume. The distinction between a physical quantity (χ, R2*), an apparent measurement (SWI magnitude) and an engineered feature (z, R).
- **Equations or figures.** S(TE) = S0·exp(−TE·R2*); ΔB ∝ Δχ·B0; Figure 2 (signal decay and blooming, synthetic).
- **Rebuild.** New "MRI physics" section. → `09` §6, `02` §3.

### §3 Objectives
- **Problem.** Five objectives are listed without hypotheses or estimands.
- **Rebuild.** Restate them as *development* objectives with a named estimand for each: candidate AUC, hemisphere sensitivity, and so on. → `09` §4.

### §4 Overall system architecture
- **Problem.** The four component names appear in one paragraph, with no data flow, no input/output types and no statement of which component is used in production. In fact LUMOS is **off**, and frozen-v1 has `image_kinds=[]`.
- **Why it matters.** A reader assumes the CNN contributes to the score. It does not in the current recipe.
- **Equations or figures.** Figure 1 (data-flow graph). Table 7 (score components with on/off state).
- **Rebuild.** → `09` §8; `08` (22 stages).

### §5 MRI acquisition and pre-processing
- **Problem.** "Registration to SynthSeg labels" is stated, but not the label sets, the tissue mask, the signed distance or the fallback when registration fails (exit code 5).
- **Missing.** Definitions of the tissue mask T, the cortex mask C_x, the pial signed distance d_p and the surface normal n.
- **Equations.** d_p(x) = EDT(x; ¬T) − EDT(x; T); n = ∇(G_σ∗d_p)/‖·‖.
- **Rebuild.** → `03` §4.2; `09` §9.

### §6 Candidate generation (ALBUS)
- **Problem (F1, F2, F4, F10).** "Normalised darkness below −2.5 and Sato ridge above the 85th percentile with hysteresis" is stated without:
  - defining the darkness scale (two-pass local-reference robust z);
  - defining the Sato filter (Hessian eigenvalues, scales 0.6/1.2/1.8 mm converted to pixels, 2-D per slice);
  - saying which voxels the percentiles are computed over (the pial shell);
  - defining hysteresis (weak component kept if it contains a strong voxel, 26-connectivity, per hemisphere).

  The 30 exclusion rules are referred to as "S3", which does not exist.
- **Why it matters.** The candidate generator sets the *ceiling* on sensitivity: 65 of the 88 marks for missed lesions were never generated. The generator cannot be criticised if it is not specified.
- **Equations or figures.**
  - Eqs. for MAD normalisation, local reference, Sato vesselness, the two thresholds, hysteresis, merge distance and bounding-box limit.
  - Figure 3 (normalisation on a synthetic profile), Figure 4 (Hessian eigen-geometry), Figure 5 (hysteresis).
  - Table 3 (parameters), Table 4 (full rule catalogue).
- **Rebuild.** → `03` (complete), `09` §10, `10` S1–S4.

### §7 Mathematical detection methodology — rationale and limits
- **Problem.** `score_v4` is quoted as a "product of surface, sheet, alignment and tram-track terms". The factor was written "(0.25 + S)", which is inaccurate: the code uses 0.25 + (1 − τ), where τ is the tube ratio. There are no definitions of on_surf, the penalty multipliers or the order-statistic reasoning.
- **Equations.** The exact Eq. (score_v4) with all multipliers, and a worked example using synthetic numbers.
- **Rebuild.** → `03` §4.7; `09` §10.6.

### §8 Quantitative characterisation (NOX)
- **Problem.** The draft says "27 features in six domains" but gives no feature equations, units, masks or ICC. It also omits that the NOX learner is a penalised logistic regression with fold-median imputation and patient weights min(1, 20/n_p).
- **Equations.** One defining equation per feature. Logistic likelihood with the L2 penalty and weights.
- **Rebuild.** → `04` (feature dictionary); `09` §11; Table 5.

### §9 LUMOS
- **Problem (F6).** "A small CNN" with no layer table, no parameter count derivation (1,425), no loss, no optimiser constants and no definition of the input maps. It also omits that the input was redesigned (lumos-swi3 → swi2 → depth1) and that LUMOS is **not** in the frozen score.
- **Equations.** Convolution, ReLU, max-pool, GAP/GMP, weighted BCE, Adam update, parameter count.
- **Rebuild.** → `05`; `09` §12; Table 6.

### §10 Candidate integration and the Percival score
- **Problem (F8).** "Stacked meta-model with calibration" is not defined. The draft omits:
  - that the stack design matrix contains missing-indicator, spread and gap terms;
  - that calibration uses one intercept per fold and a common penalised slope (λ = 1);
  - that the 0–100 display is simply 100·p;
  - that the red/green thresholds come from sensitivity ≥ 0.95 and specificity ≥ 0.90 on development data.
- **Why it matters.** A reader cannot tell ranking from calibrated probability. In this design the displayed number is a calibrated development-set probability, not a risk for a new site.
- **Rebuild.** → `06`; `09` §13.

### §11 Segmentation and spatial analysis
- **Problem (F4, F5).**
  - "Grown to the visible extent" without the constrained watershed (5 mm, barrier, 6-connectivity).
  - Thickness without the formula 2V/A.
  - Surface involvement without its estimator.
  - The sulcal (Destrieux) and Euclidean grading routes are not separated, although the Euclidean fallback was used in 116 of 117 exams.
- **Rebuild.** → `07`; `09` §14; Figures 9–10.

### §12 Expert annotation and §13 Dataset
- **Problem.**
  - The draft says 99 patients in one place and 106 in another, with no reconciliation.
  - R2 and the "RAD" reads are the same person, and the draft does not say so.
  - Free-read exams are reported as 55 in one place and 65 in another.
  - The verification bias of candidate-assisted reading is not discussed.
- **Why it matters.** Specificity and candidate AUC are conditional on what the reader was shown (partial verification).
- **Rebuild.** → `09` §16 with an explicit discrepancy table.

### §14 ML methodology and §15 Statistics
- **Problem (F7).**
  - No metric is defined.
  - The bootstrap resampling unit is not stated (it is the patient).
  - "Top-30" is not defined.
  - There is no reason given for why candidate AUC (0.91) and lesion sensitivity (0.47) measure different things.
- **Rebuild.** One formula block per metric, with numerator, denominator, unit and interpretation. → `09` §17–18; `10` S9.

### §17 Results
- **Problem.**
  - Numbers are given without interpretation.
  - The LUMOS null result (+0.005 [−0.006, +0.023]) is stated but not explained.
  - The 65/88 "never generated" decomposition is not linked to the generator stages.
- **Rebuild.** Interpret each result. Separate synthetic (TAL) from clinical results. → `09` §19.

### §18–21 Discussion, limitations, future work, conclusion
- **Problem.**
  - The limitations are a list with no ranking by severity.
  - The future work does not separate proposals from implemented functionality.
- **Rebuild.** → `09` §20–23; `12`.

### Supplementary outline
- **Problem.** It is only an outline. S2 and S3 are cited but empty.
- **Rebuild.** → `10` (complete supplement S1–S10) and `03` (full rule catalogue). No supplementary reference in the revised text points to anything that does not exist.

## 3. Global defects and their fixes

| # | Global defect | Fix in revision |
|---|---|---|
| G1 | No notation table | `02` §1; Table 1 |
| G2 | No numbered equations in the main text | `09` has numbered equations (1)–(60+) |
| G3 | Empty supplementary references | `10` exists. Every "S" reference was checked (`12` §4) |
| G4 | Implementation is not distinguished from textbook theory | `13` marks every equation as exact, equivalent or theoretical |
| G5 | Production state is not distinguished from experiments | Table 7, with an on/off column; LUMOS is marked "off" |
| G6 | Clinical and synthetic evidence are mixed | TAL results are confined to `09` §19.6 and labelled synthetic |
| G7 | Inconsistent terminology (CSS, cSS, siderosis) | "cortical superficial siderosis (cSS)" throughout |
| G8 | Dataset numbers are not reconciled | `09` §16.4 discrepancy table (X1–X7) |

## 4. Acceptance criteria that cannot be fully met (declared up front)

1. **The full exact equation set of every rule cannot be written from documentation alone.** Some rules (E8, E22, E28/E29) depend on intermediate maps whose construction spans hundreds of lines. They are given as operational definitions with code pointers in `03` §4.6 and `13`, not as closed-form expressions.
2. **Real MRI figures cannot be produced.** Patient images may not be used in outputs. All figures are synthetic diagrams, and clinical figure slots are marked as placeholders.
3. **References were not verified online in this session.** They are carried over from `research/manuscript/06_REFERENCES.md` with the same caveat.
4. **The 99 vs 106 patient discrepancy could not be resolved** from committed artefacts. It is documented, not explained away.
5. **No numerical check was re-run.** All numbers are quoted from committed reports.
