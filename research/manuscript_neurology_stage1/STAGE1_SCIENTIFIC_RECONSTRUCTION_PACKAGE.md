# Percival manuscript reconstruction: Stage 1

**Scientific reconstruction, evidence audit and publication strategy.**
**Stage 1 only. No manuscript text is drafted here.**

## Sources and how they were used

| Code | Source | Role | Location convention |
|---|---|---|---|
| **D1** | `research/manuscript_revision/Percival_Methodology_Manuscript_Revised.docx` (about 56 pp.; built from `09_REVISED_MAIN_MANUSCRIPT.md` + `10_SUPPLEMENTARY_MATHEMATICAL_METHODS.md`) | primary scientific narrative | main-text § numbers (§1–§25) and supplement S-numbers |
| **D2** | `research/manuscript_neurology/Document_A_Main_Manuscript_Neurology.docx` (about 17 pp.; from `D2_MAIN_MANUSCRIPT_NEUROLOGY.md`) | failed condensed attempt | Abstract, Methods/Results subsection names, Tables 1–4, Figures 1–2 |
| **REC** | `cSS_pipeline_v4.13/reference_audit/117_review_recovery/` (summary.json, manifest_117.csv, RECOVERY_INVENTORY.md, FREE_READ_REQUIREMENT.md, phaseA_plan_summary.json) | primary record behind D1/D2 | — |
| **FR** | `audit/PERCIVAL_FREE_READ_RESULTS.md` | primary record | — |
| **BENCH** | `cSS_pipeline_v4.13/docs/training/BENCH_STEP_A_RESULTS.md` | primary record | — |
| **FJ** | `cSS_pipeline_v4.13/docs/training/FINAL_JOB_REPORT.md` | primary record | — |
| **CODE** | repository source at the documentation commit | primary record | file:function |

**Why primary records were consulted.** The brief says to treat D1 as the primary source. However, the audit behind D2 established that **D1 itself contains factual errors**: it misattributes "65/88", misstates the cause of the misses, mislabels the hold-out AUROCs and gives the wrong unit for the shortcut test. These were found by tracing D1's numbers to the records they were copied from. Where D1 and a primary record disagree, both values are preserved below and the primary record is named. No outside knowledge was used to fill project information.

**Restrictions observed.** Nothing in the repository, data, labels or history was changed. No clinical information was sent to any external service.

**Journal page.** The single automated attempt to read the Neurology author center returned HTTP 403. It was not retried, because the site refuses automated access (see Deliverable 8).

---

## Deliverable 1: Scientific identity of the paper

**Scientific question.** In clinical susceptibility-sensitive MRI, can a fully specified computational method propose regions that may represent cortical superficial siderosis (cSS) and characterize them quantitatively? And at which stage of that process is cSS lost?

**Methodological contribution.** The best-supported description is:

> **a transparent, staged candidate-generation and candidate-ranking method for cSS, with explicit stage-by-stage failure analysis.**

The alternative descriptions fit the evidence less well:

- **"A hybrid mathematical and machine-learning pipeline"** describes the architecture but overstates the learning contribution. The evaluated score uses only two components. The image network (LUMOS) was tested and excluded (D1 §12; FJ L6). The stack adds nothing measurable over NOX (D1 §19.1; BENCH).
- **"A reproducible computational method for candidate generation and characterization"** is accurate but omits the most informative result: the failure analysis.
- **"An AI diagnostic tool"** is unsupported. No diagnostic outcome was evaluated.

The contribution therefore has three parts:
1. A deterministic generator whose every decision is recorded per voxel and per object (generation codes, gates, rule flags; D1 §10, S4).
2. A learned ranking of the generated candidates.
3. The ability to say, for each missed reader-identified lesion, *which stage lost it* (FR §3).

**Neurological relevance.** cSS is a marker of CAA, and its extent (focal vs disseminated) matters for prognosis and the Boston v2.0 criteria (D1 §4–5; references unverified). A method that ranks candidates well but fails to *propose* many lesions would systematically under-count involved sulci. That bears directly on extent grading, which is the clinically used quantity.

**Strongest finding.** Good candidate ranking does not produce good lesion detection, because candidate generation is the limiting stage.

| Measure | Value | Source |
|---|---|---|
| Candidate-level AUROC, NOX | 0.910 | BENCH |
| Candidate-level AUROC, stack | 0.911 | BENCH |
| R2 lesion sensitivity, IPW (soft-rule configuration) | 0.47 [0.29, 0.69] | FR |
| R2 lesion sensitivity, unweighted | 53/141 = 0.38 | FR |
| R2 lesions not shown, of which never generated | 88, of which 65 | FR §3 |

The conclusion is supported, with a major qualification: **37 of the 65 never-generated lesions come from one examination** (FR §3). Without that examination, the never-generated lesions are 28 (zone 13, darkness 7, ridge 5, seed 3). The narrative must say that the generation bottleneck is real but its *size* is driven by one case.

**Most important limitation.** All of the following hold:
- There is no independent test and no external validation (the historical test set was consulted three times; D1 §17).
- Both references are single-reader and unadjudicated.
- The two references disagree substantially: κ_w 0.41; 92 of 141 R2 lesions were never seen by R1 (FR).
- Patient identity is unresolved for 18 exams (REC).

**What the paper can legitimately claim:**
- The method is fully specified and inspectable.
- In development cross-validation against a candidate-assisted reader, learned features ranked generated candidates with AUROC about 0.91.
- Against an aid-free reader in a design-selected subset, fewer than half of the lesions were shown; most misses occurred before classification.
- An image network added no measurable information.

**What it cannot claim:**
- diagnostic accuracy;
- patient-level probability;
- clinical utility;
- generalization;
- grading accuracy.

---

## Deliverable 2: Evidence register

Confidence levels:
- **H**: primary record and D1 agree;
- **M**: primary record only, or D1 only, without contradiction;
- **L**: conflicting, or unclear derivation.

### Cohort and acquisition

| ID | Claim | Source location | Supporting evidence | Conf. | Qualification |
|---|---|---|---|---|---|
| EV1 | 117 exams with a final R1 review | D1 §16.1; REC RECOVERY_INVENTORY §1 | "Exams with a final expert review: 117" | H | Codes Study-001…126; 9 codes never used |
| EV2 | 99 exams resolved to 99 patients; 18 unresolved | D1 §16.1; REC summary.json n_patients 99; manifest (18 blank keys) | listed codes 008, 038, 050, 061, 065, 073, 079, 103, 112, 116, 117, 120–126 | H | mapping is in an unopened identity vault |
| EV3 | Partition: development 85, test 14, unknown 18 | REC summary.json | — | H | "test" was consulted (EV40) |
| EV4 | Study-020 excluded; 116 exams in the benchmark | D1 §16.4 X1; BENCH line 3 | "116 exams, Study-020 excluded" | H | reason not recorded |
| EV5 | 106 patients in the benchmark | D1 §16.4 X2; BENCH; FJ §4 | "106 patients" | H (stated) / L (derivation) | 99 + 18 ≠ 106 |
| EV6 | Anatomy route: T1 94, SWI-only 23 | D1 §9 | — | M | primary-record location AV (in the manifest "anatomy" column) |
| EV7 | Protocol candidate counts: 3T 1,364; 1.5T3mm 328; 3T3mm 39 (0 cSS); 1.5T 30 | BENCH | — | M | **not in D1**; per-exam TE and voxel size not tabulated anywhere |
| EV8 | MRI local 111, inaccessible 6 | D1 §16.1; REC | — | H | — |
| EV9 | Field strengths 3 T and 1.5 T; SWI and T2*-GRE | D1 §16.1 | — | M | counts by sequence: none |

### Readers and reference standards

| ID | Claim | Source location | Supporting evidence | Conf. | Qualification |
|---|---|---|---|---|---|
| EV10 | R1 is one designated expert, candidate-assisted | D1 §16.2; REC (reviewers R1:117; read_mode validation; phase initial) | — | H | REC records `ai_visible=False`; meaning AV |
| EV11 | 1,770 R1 calls; 139 cSS in 45 exams; rejected Normal 637, Vessel 475, Artifact 417, Microbleed 98; near-ICH 4; 0 uncertain | D1 §16.2; REC §1 | — | H | — |
| EV12 | 88 active (+2 deleted) R1 missed marks in 26 exams / 25 patients | D1 §16.2; REC | — | H | "not a systematic whole-scan search"; 36 exams "possibly incomplete"; 55 exams no marks |
| EV13 | 71 corrected outlines in 27 exams; Dice 0.91 vs extent, 0.35 vs core | D1 §19.5; REC | — | H | 64/71 outlines **started from the ALBUS extent**: anchored |
| EV14 | R2 free read of 55 exams, aids hidden 55/55, no earlier R2 read | D1 §16.2; FR §1 | — | H | — |
| EV15 | Tiers: A1 35 (all read), A2 26 (not read), A3 20 (10+10 sampled), "–" 36 | FR §2; REC phaseA_plan_summary | weights 1 / 2.5 / 3.1 | H | D1 gives the weights but not the tier sizes |
| EV16 | 339 marks → 141 lesions in 34 exams; 43 lesions in one exam | D1 §16.2; FR §1 | — | H | footprint-only grouping gives 221 lesions |
| EV17 | R2 hemisphere grades 0/1/2 = 63/18/29 | D1 §19.5; FR §1 | — | H | — |
| EV18 | R2 = RAD (same person) | D1 §16.2; FR summary item 6 | — | H | RAD provenance "pending" (REC) |
| EV19 | No adjudication | FR §5 ("Nothing here adjudicates them") | — | H | not stated in D1 |

### Candidate classification

| ID | Claim | Source location | Supporting evidence | Conf. | Qualification |
|---|---|---|---|---|---|
| EV20 | 1,765 candidates; 1,761 read; 4 unread; 139 cSS | D1 §19.1; BENCH | — | H | 1,770 − 5 (Study-020) = 1,765 (REC manifest) |
| EV21 | ALBUS AUROC 0.707 [0.694, 0.724] | D1 §19.1; BENCH | brackets = min–max over 5 seeds | H | not a CI |
| EV22 | NOX 0.910 [0.906, 0.914] | BENCH; D1 §19.1 (gives 0.910 only) | — | H | — |
| EV23 | Stack (frozen-v1) 0.911 [0.906, 0.916] | BENCH; D1 §19.1 (0.911 only) | — | H | no paired test vs NOX |
| EV24 | Top-30 patients 44/46 (ALBUS), 45/46 (NOX, stack); lesions 132/191, 136/191; FP/exam 10.44 / 10.41 | BENCH; D1 §19.1 | — | H | D1 omitted the denominators /46 and /191 |
| EV25 | Per protocol (seed 0): ALBUS 3T 0.787, 1.5T3mm 0.573; NOX 0.931 / 0.834; stack 0.935 / 0.835 | BENCH; D1 §19.2 (without the stack values) | — | H | B0 and slice thickness confounded |
| EV26 | Protocol hold-out (NOX): 1.5T3mm 0.828; 3T 0.891 | BENCH | — | H (record) | **D1 §19.2 mislabels these as ALBUS 0.828 / NOX 0.891** |
| EV27 | NOX without acquisition descriptors 0.917; without pial depth 0.909 | BENCH; D1 §19.2 (0.917 only) | — | H | — |
| EV28 | Acquisition-only AUROC 0.45 [0.34, 0.56] (0.38 [0.28, 0.49] without Study-027) | FJ §4; D1 §19.2 | predicts the **patient's** cSS status | H (value) | **D1 implies candidate level** |
| EV29 | Learning curve, NOX 0.874 / 0.896 / 0.901 / 0.914 (25–100 %) | BENCH; D1 §19.2 | SD at 75 % = 0.008 | H | "still rising", modest |

### LUMOS

| ID | Claim | Source location | Supporting evidence | Conf. | Qualification |
|---|---|---|---|---|---|
| EV30 | depth1 ensemble AUROC 0.793 (0.811 without Study-027); training AUC 1.0; shuffled labels 0.45 | FJ §4; D1 §19.3 (0.79 / 0.81) | — | H | overfits |
| EV31 | swi2 CNN 0.724; pixel model 0.565 → 0.524 | FJ §4; D1 (gives 0.52–0.57 only) | — | H | — |
| EV32 | NOX + LUMOS − NOX = +0.005 [−0.006, +0.023]; ALBUS + NOX + LUMOS − ALBUS + NOX = +0.012 [−0.001, +0.034] | FJ §4; D1 §12, §19.3 (first value only) | — | H | CI method AV |
| EV33 | Architecture: 3-channel = 1,425 parameters; 7-channel depth1 = 1,713 | CODE percival/cnn.py; D1 S6 §2 | — | H | **D1 §12 pairs "1,425" with the 0.79 result** (wrong architecture) |
| EV34 | LUMOS inactive in frozen-v1 | CODE meta.py RECIPES `image_kinds=[]`; D1 §8 | — | H | — |
| EV35 | LUMOS learning curve 0.771 → 0.816 (20 epochs) | BENCH | — | M | different run from EV30 |

### Integration and calibration

| ID | Claim | Source location | Supporting evidence | Conf. | Qualification |
|---|---|---|---|---|---|
| EV36 | stack_reg inputs: component logits, missing indicators, spread, gap | CODE meta.py meta_inputs; D1 §13, S7 | — | H | gap = 2·spread with two components |
| EV37 | Calibration: fold intercepts + common slope (ridge λ = 1 on the slope); slope clamp 10⁻³; intercept refit on all candidates; weights 1/incl_p | CODE validation.calibrate; FJ §8; D1 §13 | — | H | fitted on development labels, not held out |
| EV38 | Display S = 100·p | CODE meta.py; D1 §13 | — | H | candidate-level development frequency |
| EV39 | Thresholds: Sens ≥ 0.95 / Spec ≥ 0.90 on development OOF data | CODE meta.thresholds; D1 §13 | — | H | unweighted (FJ R5) |

### Validation

| ID | Claim | Source location | Supporting evidence | Conf. | Qualification |
|---|---|---|---|---|---|
| EV40 | Historical test consulted 3 times; v002 slope 2.31, patient AUROC 0.52 | D1 §17 | — | M | primary-record location AV |
| EV41 | Frozen folds sha 782050580c83b99d, 5 seeds, patient-grouped | BENCH; D1 §17 | — | H | fold file not committed |
| EV42 | "Mild stacking leakage" (R7); nested path lacks seed averaging (R1) | FJ §7.4 | — | M | **not in D1** |
| EV43 | Patient max-score aggregation | CODE validation.patient_level; D1 S7 §9 | — | H | — |

### Detection and error analysis

| ID | Claim | Source location | Supporting evidence | Conf. | Qualification |
|---|---|---|---|---|---|
| EV44 | Sensitivity, arm (b): lesion 0.47 [0.29, 0.69], unweighted 0.38 (53/141) [0.22, 0.60]; hemisphere 0.84 [0.76, 0.92], 36/46; patient 0.87 [0.79, 0.96], 28/34 | FR §4; D1 §19.4 | ratio IPW estimator; study-clustered bootstrap within strata, 2,000 resamples | H | represents 91/117 exams; **D1 calls arm (b) the "current default"; it is not** (EV49) |
| EV45 | Arm (a), production as reviewed: 0.35 [0.22, 0.54], 0.68, 0.74 | FR §4; D1 §19.4 | — | H | — |
| EV46 | Fates of the 141 (arm b): shown 53, outline-incomplete 10, rule 3 (E1), gate 10 (G1), never generated 65 (zone 29, darkness 26, ridge 5, seed 5) | FR §3 | — | H | **D1 §19.4/Fig. 12 attributes these to R1's 88 marks: wrong** |
| EV47 | 37 of the 65 from one exam (Study-027) | FR §3 | — | H | not in D1 |
| EV48 | Outside-zone marks: 37 WM/deep label, 13 beyond the band, 0 at the rim | FR §3 | — | H | **D1 §19.4/§20 says "inside the 3 mm mask rim": wrong** |
| EV49 | Arm (b) env = CONF 0, E12_INPUTS, SOFT_RULES (+ORDER); the current app adds ZONE_WM_MM = 4 and SOFT_E1_CORE | FR §2; CODE app/css_app.py:103–126 | — | H | current config detection not measured |
| EV50 | R1 vs R2 κ_w (linear) 0.41 [0.27, 0.54]; R2 vs RAD 0.86 [0.77, 0.93]; 92/141 R2 lesions unseen by R1; 27/81 R1 units unmarked by R2 | FR §5; D1 §16.2/§19.5 | — | H | — |
| EV51 | R1 mark fates (clone): shown_core 34, extent_incomplete 6, rule_only 15, gate_only 10, not_generated 23 | D1 (summary of prior analysis) | — | L | conflicts with the REC miss_class scheme (EV52) |
| EV52 | REC miss_class: candidate_generation_failure 24, excluded_by_rule 17, extent_beyond 14, generation_gate 13, mixed … | REC summary.json | — | M | — |
| EV53 | M pass: 83 of 189 lesions not shown (45 without Study-027) | FJ summary | — | M | a third lesion denominator |

### Spatial analysis and reproducibility

| ID | Claim | Source location | Supporting evidence | Conf. | Qualification |
|---|---|---|---|---|---|
| EV54 | Euclidean grading fallback in 116/117 | D1 §14 | — | M | primary location: REC/earlier summary, AV |
| EV55 | Thickness 2V/A; growth ≤ 5 mm watershed | CODE refine.py; D1 §14, S8b | — | H | not identifiable below voxel size (TAL, synthetic) |
| EV56 | Benchmark script commit 342ddbe | BENCH; verified present in the clone | — | H | — |
| EV57 | Free-read detector c2add886 / merge d631e66 | FR §2 | — | M | **not present in the clone** |
| EV58 | TAL synthetic: ECE 0.013 in domain; slope 0.27–0.60 under shift; CITL +1 to +2; thickness not identifiable | D1 §19.6 | — | M | synthetic only; reports on another branch |

---

## Deliverable 3: Discrepancy register

Classification codes:
- **RS**: resolvable from source;
- **RV**: requires repository verification;
- **AC**: requires author confirmation;
- **AA**: requires additional analysis;
- **AD**: requires additional data.

| ID | Discrepancy | D1 says | D2 says | Primary record | Class |
|---|---|---|---|---|---|
| X1 | 117 vs 116 exams | both; X1 | both; Table 1 | Study-020 removed (5 calls, 0 cSS) | RS (count); reason **AC** |
| X2 | 99 vs 106 patients | X2 "not reconciled" | Table 1 "not reconciled" | 99 + 18 = 117 ≠ 106. Benchmark identity source undocumented | **AC + RV**. Until resolved, patient-grouped CV and patient bootstrap rest on an unverified grouping |
| X3 | 1,770 / 1,765 / 1,761 | 1,765 / 1,761 | chain explained | 5 calls removed; 4 clone candidates without a matching call | RS (arithmetic); cause of the 4 **RV** |
| X4 | 45 cSS exams vs 46 cSS patients | X5 "follows from X1/X2" | separated | 45 = exams with R1 cSS *calls*; 46 = patients with a call **or mark**, benchmark identity | RS (definitions differ; not a conflict) |
| X5 | 55 vs 65 free-read exams | X4: "55 vs 65 in different reports" | dropped | REC: 55 = Phase-A core, 81 = core + conditional A2. FR: 55 complete. **No primary record of "65 exams" was found**; "65" appears as never-generated lesions and as REC "active marks in LUMOS-listed studies" | RS: 55 is correct; "65 exams" appears to be a confusion. **AC** to confirm |
| X6 | "65 of 88" | R1's 88 marks (§19.4, Fig. 12) | R2's 88 not-shown lesions | FR §3: R2 | RS: **D1 is wrong** |
| X7 | Mechanism of zone misses | "inside the 3 mm mask rim" (§19.4, §20) | WM/deep labels; 0 at the rim | FR §3 | RS: **D1 is wrong** |
| X8 | Protocol hold-out | "ALBUS 0.828 / NOX 0.891" | NOX 0.828 (1.5T3mm), 0.891 (3T) | BENCH | RS: **D1 is wrong** |
| X9 | Acquisition shortcut unit | candidate implied | patient | FJ | RS: **D1 is wrong** |
| X10 | Configuration behind 0.47 | "current default" | soft-rule arm (b) | FR §2 vs CODE | RS (labelling). Current config performance: **AA** |
| X11 | LUMOS parameter count | 1,425 with the 0.79 result | 1,713 for depth1 | CODE | RS: **D1 is wrong** |
| X12 | Sato definition | §10.3: larger eigenvalue of the inverted slice; S2: −μ1 of −I | corrected in the supplement | λ_max(H I) = −λ_min(H(−I)). §10.3 is inconsistent with S2 | sign RS. Exact skimage form for the installed version **RV** (skimage not installed in the audit environment) |
| X13 | "Exactly 15 % exceed P85" | S3 | corrected ("at most about 15 %") | numpy linear interpolation; ties from max(0, ·) zeros | RS |
| X14 | score_v4 log form at depth 0 | Eq. 4.19 without a domain | domain stated | CODE: √max(depth, 0) → s4 = 0; log(s4 + 0.05) finite | RS |
| X15 | Global scale vs local centre | consistent: s is global, ref is local (§10.1) | consistent | CODE | RS (no conflict, but must be stated clearly) |
| X16 | Rule catalogue completeness | "30 rules" | "catalogue with activity status" | CODE: no E23; E10/E11, E26, E28/E29, E30 inactive; E8/E22 procedural | E23 RS. E8/E22 closed form **AC** |
| X17 | Disagreement terms | collinear noted | Δ = 2σ | CODE (nanstd ddof 0) | RS. Coefficients individually unidentified |
| X18 | Calibration on development labels | described, not flagged | flagged | CODE | RS. Held-out calibration: **AA/AD** |
| X19 | 0–100 meaning | candidate frequency | same | — | RS |
| X20 | Meta-level leakage | "slight optimism cannot be excluded" | "mild stacking leakage documented" | FJ R7 | RS (disclosure). Fully nested re-run: **AA** |
| X21 | IPW validity | weights stated | flagged | Tier A1 = disagreement between R1 and the "radiologist grade", which was produced by the same person as R2 | **AC** (provenance of radiologist_grades.csv). Defensibility: see note below |
| X22 | R1 mark-fate schemes | clone scheme | both | REC scheme differs | **AC** |
| X23 | Lesion denominators 141 / 189 / 191 | 141, 191 | 141, 191 | FJ adds 189 | RS (different sets); grouping rules **RV** |
| X24 | 88 vs 52 R1 marks | 88 | both | BENCH "52 drawn marks" | **AC/RV** |
| X25 | Euclidean fallback 116/117 | stated | stated | primary location not re-found | **RV** |
| X26 | Thickness / segmentation | 2V/A, anchored Dice not noted | anchored noted | REC (64/71 start from extent) | RS. Validation: **AD** |
| X27 | Free-read detector commit | not stated | stated | absent from the clone | **RV** |
| X28 | Demographics, ethics, inclusion criteria | absent | placeholders | none in the records | **AD/AC** |
| X29 | References | unverified | unverified | none verified | **AC** (each one) |
| X30 | AUROC CIs | seed ranges only | seed ranges only | none in the records | **AA** |
| X31 | R1 display conditions | "candidate-assisted" | `ai_visible=false` | REC | **AC** |
| X32 | "Shadow" component | not mentioned | "shadow component facility" | CODE/CLAUDE.md v5.24: eligibility-engine "shadow components" | **AC** (what it is; it played no part in the results) |

**Note on X21 (IPW defensibility).** Inverse-probability weighting corrects for selection *if* selection depends only on the recorded tier and every target exam had a non-zero selection probability. Two problems remain:

1. **A2 exams had zero probability of selection.** The estimate therefore describes only 91/117 exams. This is acknowledged in FR.
2. **Tier A1 is defined by disagreement between R1 and the earlier radiologist grade.** That grade came from the same person who later performed R2. R2's free read is thus likely to correlate with the earlier grade, and so with the tier. This is not itself a bias in the weighting, because the weights condition on tier. It does make A1 a set selected for *R2-style* positivity, so the A1 cases may systematically contain lesions that R1 (and the candidate pipeline) missed.

The weighting is defensible as a *design-based correction for the sampling of this particular reader*. It does **not** produce a reader-independent sensitivity. Both weighted and unweighted values must be shown, together with this caveat.

---

## Deliverable 4: Proposed article narrative

### Recommended narrative

Cortical superficial siderosis is one of the most informative haemorrhagic markers of cerebral amyloid angiopathy, and the clinically relevant judgement depends on how many sulci are involved. On susceptibility-sensitive MRI, cSS appears as a thin dark line following the folded cortex. It is easily confused with cortical veins and air–bone artefacts, and its apparent thickness and contrast change with field strength, echo time and slice thickness. For these reasons visual assessment is laborious, and readers often disagree.

Automated assistance is attractive only if its behaviour can be inspected. We therefore designed the method as a staged process in which each stage can be measured separately:

1. **Generation.** A deterministic, rule-based procedure proposes candidate regions. It uses darkness relative to nearby cortex, proximity to the pial surface, a ridge filter for thin dark lines, and anatomical rules for known mimics.
2. **Description and ranking.** Each candidate is described with interpretable measurements and ranked by a regularized logistic model.
3. **Integration.** The ranking is integrated into a displayed candidate-level score.

An image-based neural network was also developed and evaluated, but it was not adopted.

We evaluated these stages against two different reference processes, which answer different questions.
- **R1, candidate-assisted calls.** An expert reviewed the generated candidates. This tells us how well the method *ranks what it proposes*.
- **R2, aid-free read.** A second reader read a design-selected subset without assistance. This tells us how much of what a reader sees the method *proposes at all*.

The results separate sharply.
- **Ranking.** Among generated candidates, learned features ranked expert-called cSS with high discrimination: AUROC about 0.91. The stack and the image network added nothing measurable.
- **Detection.** Fewer than half of the aid-free reader's lesions were shown. Most of the missed lesions were never generated, so no improvement in ranking could have recovered them.
- **Hemisphere and patient level.** Detection was considerably higher, which is consistent with a method that usually finds *some* lesion in an affected hemisphere but under-counts lesions.

The failure analysis then explains where generation failed: at the cortical/white-matter label boundary and at the darkness threshold. It also shows that a single examination with an unusual label geometry drives much of this.

Finally, the paper must show the limits of both references:
- the two readers disagreed substantially;
- the R2 sample was selected using earlier grades by the same reader;
- patient identity is incomplete for part of the cohort.

The discussion translates these findings into requirements. They are not claims:
- better generation;
- an adjudicated reference independent of the method;
- reconciled identities;
- a never-consulted test set;
- external validation;
- reader studies before any statement about clinical value.

**Improvement over the narrative proposed in the brief.** The brief's sequence is sound. Two changes are recommended:
1. The *two-reference design* should be introduced as the methodological device that makes the central finding visible (ranking vs detection). It should not appear as a limitation tacked on at the end.
2. The concentration of misses in one examination must be part of the result, not hidden in the supplement. Otherwise the generation bottleneck is overstated.

---

## Deliverable 5: Main manuscript outline

The total stays within the main-text limit stated in the brief (4,500 words, AC). Continuous prose throughout; bullets only inside tables.

| Section | Purpose | Approx. words |
|---|---|---|
| Title / running title | restrained; "candidate generation and ranking", "development" | — |
| Abstract (structured; headings per the verified journal format) | written **last, after the discrepancies are resolved** | ≤ 350 |
| **Introduction** | | **550** |
| — cSS in CAA and why extent matters | neurological lead | 200 |
| — Imaging basis and difficulty (thin morphology, blooming, mimics, reader variability) | why it is hard | 200 |
| — Gap and objective (staged, inspectable method; ranking vs detection) | question | 150 |
| **Methods** | | **1,500** |
| — Study design, setting, examinations, ethics | cohort; identity caveat | 200 |
| — MRI data | acquisition variability (needs data) | 120 |
| — Overview of the computational method (one paragraph per stage, with one or two key equations in words) | for neurologists; detail in the supplement | 450 |
| — Reference processes (R1, R2 sampling tiers, lesion definition, no adjudication) | central design | 300 |
| — Outcomes and units of analysis | five separate tasks | 150 |
| — Statistical analysis and validation design (patient-grouped CV, nesting status, IPW, CIs, leakage checks, terminology) | rigour | 280 |
| **Results** | | **1,250** |
| — Cohort and reference accounting | Table 1 | 200 |
| — Ranking of generated candidates | ALBUS vs NOX vs stack; no stack gain | 250 |
| — Image network | negative result | 120 |
| — Acquisition and protocol | confounded subgroup; shortcut test | 180 |
| — Detection of aid-free lesions | lesion vs hemisphere vs patient; weighted and unweighted | 220 |
| — Where lesions were lost | fate analysis; one-exam concentration | 200 |
| — Agreement between references | κ; lesion overlap | 80 |
| **Discussion** | | **1,050** |
| — Principal finding: ranking ≠ detection | | 200 |
| — Neurological implications (under-counting extent) | | 180 |
| — Generation failures and how to test fixes | | 170 |
| — Reference-standard and sampling limitations | | 200 |
| — Acquisition, generalization, calibration (score meaning; max aggregation) | | 180 |
| — Feasibility vs utility; requirements for validation | | 120 |
| Conclusions | | 100 |
| Statements (ethics, funding, disclosures, data, code, AI use) | | — |
| References | ≤ 50, each verified | — |

---

## Deliverable 6: Supplementary methods outline (mapping from D1)

| Supplement section | Content | D1 source | Corrections to carry |
|---|---|---|---|
| eMethods 1. Notation and mathematical foundations | symbol table; image model; robust statistics; Gaussian derivatives; Hessian; EDT/signed distance; shape descriptors; logistic model | S1 (02 §1–13) | Sato expression (X12); percentile ties (X13) |
| eMethods 2. MRI physics | signal decay; dipole field; dephasing; blooming derivation; partial volume; orientation; SWI vs GRE; physical vs apparent vs engineered quantities | D1 §6; S1 §3 | — |
| eMethods 3. Preprocessing | series selection; header capture; anatomy routes; masks; signed distance; normal; clipping; robust scale; two-pass local reference | D1 §9; S4 §4.1–4.2; S8 stages 1–8 | stating scale vs centre explicitly (X15) |
| eMethods 4. ALBUS | zone and rim; WM extension; Sato; thresholds; hysteresis; merging (gap, 40 mm, V53); 3-D Hessian; gates; per-object measurements; tram-track; rule catalogue with activity status; score_v4 and its domain; worked example; outputs and exit codes | S4 §4.1–4.8; S2; S3 | E23 absent; E8/E22 AC; X14; production vs experimental flags |
| eMethods 5. NOX | feature dictionary (35, by domain: equation, unit, mask, missing behaviour, acquisition sensitivity (reasoned), collinearity group, inclusion); learner | S5 | ICC only for x2 |
| eMethods 6. LUMOS | inputs (swi3/swi2/depth1); architectures 1,425 / 1,713; forward equations; loss; Adam; early stopping; augmentation; ensemble; result-to-architecture map; re-admission tests | S6; D1 §12, §19.3 | X11 |
| eMethods 7. Percival integration and calibration | ALBUS recalibration; OOF; stack_reg design and Δ = 2σ; missing indicators; calibration stages and data used; display; thresholds; ranking vs calibration; patient max aggregation; synthetic TAL (labelled) | S7; D1 §13, §19.6 | X17, X18, X20 |
| eMethods 8. Segmentation and spatial analysis | constrained growth; cap_frac; thickness 2V/A and its limits; surface %; Destrieux assignment; adjacency; grading; Euclidean fallback; 2-D vs 3-D | S8b; D1 §14 | anchored Dice (X26) |
| eMethods 9. Workflow | 22 stages with QC | S8 | — |
| eMethods 10. Statistical methodology | units and denominators; validation terminology; nesting table; calibration stages; CIs; IPW design and assumptions; configuration of the detection analysis; subgroups; multiplicity; missing data | D1 §17–18; S9 | X21 note; X10 |
| eMethods 11. Error analysis | candidate-level FP classes; R2 lesion fates for arms a/b/c; never-generated stages; one-exam concentration; outside-zone mark locations; R1 mark fates (both schemes); reader disagreement; candidate–lesion matching rule | D1 §19.4–19.5 (with corrections) + FR | X6, X7, X22 |
| eMethods 12. Reproducibility and equation-to-code traceability | evaluated commits (verified / not verified); seeds; environment; data provenance; equation-to-code table; limitations | S10; 13 | X27 |
| eTables / eFigures | see Deliverable 7 | | |

Nothing in D1's technical content is dropped. The only material removed is D1's errors (X6–X9, X11, and the X12 main-text form).

---

## Deliverable 7: Figure and table strategy

### Main display items: 5 proposed (limit per the brief: 7)

| # | Item | Purpose | Source | Status |
|---|---|---|---|---|
| Figure 1 | Staged method and the two reference processes. Generation → description → ranking → score, with R1 attached at the candidate stage and R2 at the whole-scan stage; LUMOS shown as evaluated and inactive | the core design idea in one picture | D2 Fig. 1 needs redrawing to add the reference processes | redraw (schematic, no MRI) |
| Table 1 | Cohort and reference accounting with separate denominators | transparency | D2 Table 1 (good) + X2/X5 resolution | needs author confirmation |
| Table 2 | Ranking of generated candidates (AUROC with seed range, top-30 with denominators, protocol and shortcut rows with units) | ranking result | BENCH, FJ | add bootstrap CIs (AA) |
| Figure 2 | Ranking vs detection: paired panel. Left: candidate AUROC by model. Right: R2 sensitivity at lesion / hemisphere / patient, weighted with CI and unweighted | the central message | BENCH, FR | new plot from reported numbers only |
| Figure 3 | Fate of the 141 R2 lesions, with the one-exam portion shown separately | where detection fails | D2 Fig. 2 (correct) | retain |
| (optional) | De-identified clinical example of a generated candidate, a missed lesion and a mimic | clinical grounding | **requires real, consented, de-identified images** | AD |

Reader agreement (D2 Table 4) moves into the text and eTable.

### Supplementary items

| Type | Items |
|---|---|
| eTables | notation; preprocessing; ALBUS parameters; rule catalogue with activity; NOX dictionary; LUMOS architectures and results; score components; units/denominators; nesting status; lesion fates by arm; R1 mark fates (both schemes); reader agreement; evaluated versions |
| eFigures | workflow (D1 fig14); physics curves (D1 fig02: plots, not images); score_v4 worked example (D1 fig07); calibration illustration (D1 fig08, illustrative); LUMOS architecture (D1 fig11) |

**Do not use:**
- D1 synthetic image-like panels (fig04 Hessian blobs, fig05 hysteresis, fig09 growth). Synthetic textures may be mistaken for data, per the brief.
- D1 fig12, which is wrong: it attributes R2 fates to R1 marks.
- D1 fig15, which uses illustrative factor values that could be misread as measured.

---

## Deliverable 8: Neurology submission requirements

### Confirmed in this session

None. The official author center (https://www.neurology.org/neurology-journals-author-center) returned **HTTP 403** to automated retrieval. It was not retried, because the site refuses automated access. **No journal requirement in this package is verified.**

### Stated in the commissioning brief (to be confirmed by the author against the live instructions)

| Requirement | Value from the brief |
|---|---|
| Article type | Research Article |
| Main text | ≤ 4,500 words (excluding abstract, tables, legends, appendices, references) |
| Abstract | structured, ≤ 350 words |
| References | ≤ 50 |
| Figures + tables | ≤ 7 combined |
| Required content | reporting guideline, ethics and consent, data access and availability, AI disclosure |

### Recommendations (not journal-verified)

- **Reporting guideline.** TRIPOD+AI as primary (prediction-model development with AI). CLAIM for the imaging-AI items. STARD only for the R2 detection analysis, stated as partially applicable.
- **Statements.** Ethics approval and consent or waiver; funding; disclosures; data availability and access; code availability; AI-use disclosure. The wording must follow the journal's current policy; a draft is in D2 "Statements".
- **Classification of Evidence.** Applicability to a methods-development study is an author decision.
- **Supplementary material.** Check the current format rules for online supplements (eMethods / eTables / eFigures naming is common but unverified here).

**Action for the author.** Paste the current author-instruction pages, or a PDF of them, into the session so that this deliverable can be completed against verified text.

---

## Deliverable 9: Publication-readiness verdict

| Option | Verdict | Reasoning |
|---|---|---|
| **A methodology paper now** | **No** | The cohort identity (X2) and the provenance of the tier grades (X21) are unresolved. The headline detection result describes a configuration that is not current (X10). There are no demographics or ethics statement (X28), no AUROC CIs (X30) and no verified references (X29). These are prerequisites for any journal, not only *Neurology*. |
| **A paper after clarification and reanalysis** | **Possible, but in a technical / neuroimaging-methods journal rather than Neurology** | Required work: (1) reconcile identities and re-run the patient-grouped CV if the grouping changes; (2) document the radiologist-grade provenance and the Study-020 exclusion; (3) bootstrap CIs for candidate AUROC; (4) a fully nested stack run, or a clear leakage disclosure; (5) evaluate the current default configuration against R2; (6) supply demographics and ethics; (7) verify the references. All are achievable with existing data. The paper would then be a defensible *development and failure-analysis* methods report. |
| **A Neurology Research Article** | **Only after additional data collection** | *Neurology* expects clinical relevance and evidence beyond development data. Minimum: an adjudicated multi-reader free-read reference independent of the method; a test set never consulted during development (preferably multi-site); and ideally an outcome of neurological relevance, such as the accuracy of focal vs disseminated grading with and without the method, or reader time and agreement. Without these, the strongest finding (ranking ≠ detection) is methodologically valuable but clinically preliminary. |

**Overall.** The scientific story is clear and honest, and it is worth telling: a transparent pipeline whose learned ranking is good, but whose detection is bounded by generation, with a stage-resolved failure analysis. That story is presently supported only by development data against imperfect references. It should first be stabilized through clarification and reanalysis. A *Neurology* submission should wait for independent, adjudicated evidence.

---

## Appendix: Section-by-section critique of Document 2 (failed 17-page draft)

| D2 section | Worth retaining | Lost from D1 | Misleading / incomplete | Rewrite how | To supplement | Author confirmation |
|---|---|---|---|---|---|---|
| Title page | restrained title; explicit "draft" flag | — | word counts computed with placeholders; "submission type" line mixes metadata | final counts after drafting | — | authors, funding, search terms |
| Abstract | separation of reference standards; honest conclusion | — | **heavy bullet structure** (not an abstract); too many numbers; reads as an audit; presents 0.47 without the configuration caveat | write last, in prose, after X2/X10/X21 are resolved; 3–4 key numbers only | — | journal headings |
| Introduction | correct clinical lead; five-task framing | D1 physics motivation (blooming, partial volume) compressed to one line | bullet lists instead of argument; prior-work paragraph is a placeholder; references unverified | 3 prose paragraphs: clinical importance → imaging difficulty → gap/objective | — | literature on automated cSS/CMB detection |
| Methods: design/cohort | identity caveat stated | — | placeholders for setting, criteria, demographics | prose with Table 1 | 18-exam list | setting, dates, criteria, demographics, ethics |
| Methods: MRI | protocol counts table | D1 §6 physics, Table 2 variables | inline table interrupts prose; acquisition distributions absent | one paragraph; table to the supplement | physics (eMethods 2) | TE / voxel / sequence distributions |
| Methods: computational method | the right content and the active/inactive distinction | most equations, worked examples, rule rationale, score_v4 meaning, Δ = 2σ, calibration stages | nested bullets read as a software manual; unexplained shorthand (score_v4, frozen recipe, depth1, Pensieve, "shadow component") | one prose paragraph per stage, concept first, one key equation or quantity in words, a pointer to eMethods | everything technical | E8/E22; Shadow |
| Methods: references | strong: R1/R2/tiers/no adjudication | — | bullets; tier logic and its circularity (X21) only hinted at | prose; state explicitly why two references exist and what each measures | IPW derivation | radiologist-grade provenance; R1 display |
| Methods: outcomes/statistics | units separated; terminology disciplined | D1 metric-definition table | list format; "bootstrap CIs not available" stated without consequence | prose; state the validation tier ("development cross-validation"); move formulas to the supplement | metric table | CI method for ΔAUROC |
| Results | correct numbers (corrections applied) | — | **Results as bullets**; numbers stacked without interpretation; abrupt transitions; too many sub-analyses in the main text | prose ordered by the narrative (ranking → detection → fates → agreement), 1–2 key numbers per paragraph, the rest in tables | protocol details, LUMOS variants, arm (a)/(c) | X2, X10 |
| Discussion | correct feasibility/utility distinction; patient-max failure mode | D1 comparison of hand-weighted vs learned score as an insight | bullet lists; repeats Results; "concentrated in one examination" given without implications; limitations list duplicated | prose; lead with ranking ≠ detection; integrate limitations into the argument; one short limitations paragraph | — | — |
| Conclusion | appropriately cautious | — | — | keep, tighten | — | — |
| Statements | complete skeleton; honest AI disclosure | — | placeholders | complete after author input | — | all |
| References | — | — | **all unverified**; ref 8 is a placeholder; several cited only for completeness | rebuild from verified sources only; ≤ 50 | technical refs | each reference |
| Tables 1–4 | Tables 1 and 3 are accurate and useful | — | Table 2 crowded (mixes units); Table 4 could be text | split as in Deliverable 7 | — | — |
| Figures 1–2 | Fig. 2 correct and informative | — | Fig. 1 omits the reference processes | redraw Fig. 1 | — | — |

**Underlying editorial problem.** D2 was written as an *audit report formatted as a manuscript*. Every caveat became a bullet, every number was given equal weight, and the scientific argument was never stated in prose.

**The fix is structural, not cosmetic:**
1. Decide the single message (ranking ≠ detection; generation limits).
2. Let each section argue toward it in continuous prose.
3. Keep only the numbers needed for that argument in the main text.
4. Move everything else, including the audit trail, to the supplement and to the author-verification documents.

**Terminology to fix in drafting.** Use "cSS" consistently (D2 mixes in "cSS lesions", "R2 lesions" and "lesion units"). Define "candidate", "lesion" and "shown" once. Avoid code names (frozen-v1, arm (b), depth1, score_v4) in the main text, or define each at first use.
