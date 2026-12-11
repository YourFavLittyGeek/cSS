# 05 — Figure and Table Plan

Rules: no fabricated MRI, no invented results. Real image panels only from anonymised study codes with institutional authorisation; otherwise use the existing phantoms (PH3/PH6), clearly labelled "synthetic phantom". Implemented components drawn with solid outlines; proposed components dashed and labelled "proposed".

## Figures

| # | Title | Scientific message | Evidence required | Composition | Implemented vs proposed |
|---|---|---|---|---|---|
| 1 | Percival architecture | Six named components; what runs, what is off, what is proposed | 01 §2–3 | Block diagram ALBUS → NOX (+LUMOS, greyed "off") → PERCIVAL; PENSIEVE and SHADOW as side layers; lockbox dashed | LUMOS "off (L6)"; patient model, 3-D learning, lockbox opening dashed |
| 2 | Pre-processing and generation pipeline | Every stage at which a lesion can be lost is recorded | `detect_css.py` stage bits (`work/ID_gen.nii.gz`) | Flow: SWI/T1 → labels+registration QC → z-map → zone → ridge/seeds → merge → gates → rules → list; each arrow annotated with the loss bucket name used in §17.3 | All implemented |
| 3 | ALBUS mathematics | How darkness, surface relation and ridge combine; why score_v4 is a heuristic | 02 §2 | Panels: (a) z-map construction (phantom), (b) pial band and signed distance (phantom), (c) score_v4 factor curves (on_surf vs p; sheet; alignment), (d) order-statistic loss curve 1−(n/(n+1))^k | Implemented |
| 4 | NOX characterisation | Measurements by domain; redundancy | 02 §3; correlation matrix on development features (counts/aggregates only) | (a) domain table graphic; (b) feature correlation heat map clustered by domain [requires a read-only export on the owner's machine] | Implemented; correlation matrix TO GENERATE |
| 5 | LUMOS | Input representation and the negative re-admission result | `cnn.py`, `lumos_depth.py`, `final_l6_pair.json` | (a) patch geometry schematic (u, v, n axes) on phantom; (b) network diagram; (c) forest plot: NOX, LUMOS alone, NOX+LUMOS−NOX with CIs | Implemented, off |
| 6 | Integration and score | What the 0–100 score is and is not | 02 §5; bench results | (a) stack diagram; (b) AUC bars ALBUS / NOX / frozen-v1 with seed ranges; (c) reliability (calibration) plot on dev OOF [TO GENERATE] | Implemented |
| 7 | Evaluation framework | Candidate vs lesion vs hemisphere vs patient; where verification bias enters | 03 §4 | Nested boxes: generated candidates ⊂ whole-scan lesions; arrows to metrics per unit | Framework; FROC dashed (proposed) |
| 8 | Data separation and leakage prevention | Patient partitions, frozen folds, internal validation vs never-opened lockbox | `split.py`, `lockbox*.py`, 03 §5 | Timeline swimlane of v001–v003 consultations; lockbox sealed state "not yet sealed" | Lockbox dashed |
| 9 | Expert vs AI | Where lesions are lost | FREE_READ_RESULTS §3; clone_mark_level_v3 | (a) stacked bars of lesion fates (a)/(b)/(c); (b) R1–R2 grade confusion matrix; (c) optional anonymised real example panel [AUTHORISATION REQUIRED] | Implemented |
| 10 | 3-D spatial analysis | **Omit from main paper.** No implemented 3-D analysis contributes to any reported output. At most a supplementary schematic of the research tracker, labelled "research, not validated". | — | — | Proposed/research |

## Tables

| # | Title | Content | Source |
|---|---|---|---|
| 1 | Component inventory | 01 §2 table with status class A–F | 01 |
| 2 | Feature definitions | name, domain, definition, unit, normalisation, missing-data rule, ALBUS-mask dependence, reliability | 02 §3; `docs/percival_app/NOX_FEATURES.md` |
| 3 | Processing parameters | 02 §7 | 02 |
| 4 | Dataset characteristics | exams, patients (with reconciliation note), protocols, candidate classes, marks, outlines, free reads | 03 §1–3 [acquisition columns TO COMPLETE] |
| 5 | Annotation states | expert ±/uncertain/not reviewed/unavailable; AI ±/uncertain; reader independence | 03 §4 |
| 6 | Model and experiment inventory | v001–v003, frozen-v1, LUMOS variants, D1/DLOC/DSURF/ridge3p detector experiments, TAL revisions, each with data, outcome, adopted? | FINAL_JOB_REPORT, ALBUS_DETECTION_AUDIT, TAL |
| 7 | Validation methodology | unit, metric, CI method, current availability | 03 §6, 07 |
| 8 | Limitations and implementation status | 10 matrix condensed | 10 |
