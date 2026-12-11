# 01 — Scientific Implementation Inventory (Percival)

| | |
|---|---|
| Repository state examined | `claude/phase0-safety` = `claude/css-detection-audit-2esnbb` at **`fec77fd`** (2026-12-10). This includes `claude/percival-final` (`b0376c5`). |
| Also examined | TAL research branch `claude/percival-model-tal-research-f9foke` (`5278890`); master audit (written against `0722a2c`, which is no longer present in this clone's object store; its findings were re-checked against `fec77fd` where stated). |
| Mode | Read-only. No production file, model, database, annotation or MRI was touched. No patient data was available in this container; every real-data number is quoted from committed reports and labelled **[REPORTED]**. |
| Paths | Relative to `cSS_pipeline_v4.13/` unless stated otherwise. |

Status classes used throughout the manuscript package:

| Class | Meaning |
|---|---|
| **A** | Implemented and verified (code read in this review; tests or committed results exist) |
| **B** | Implemented but not scientifically validated |
| **C** | Experimentally evaluated using synthetic data only |
| **D** | Proposed but not implemented |
| **E** | Incomplete or disconnected (code exists, not on the production path) |
| **F** | Unknown / requires additional investigation |

---

## 1. Actual end-to-end data flow (verified in code)

```
DICOM ─► app/import_wizard.py + series_detect.py (SWI / T1 / FLAIR / phase; minIP ignored)
       ─► dcm2niix ─► raw/<ID>/…  (identity vault: app/identity.py, AES-GCM keystore)
       ─► scripts/run_css.sh
            prep_anat.sh  : recon-all (classic, -no-v8) or SynthSeg (T1 or SWI) ; bbregister SWI→T1 ; labels to SWI grid
            css_qc.py     : protocol, orientation, coverage, label–edge agreement, registration_ok  (exit 5 gate)
            detect_css.py : ALBUS (z-map, 2-D Sato ridge, hysteresis, merge, ~200 measurements, rules, score_v4)
            score_css.py  : growth, sulcal assignment, Charidimou-style grade, Boston v2.0 count
       ─► uengine/imaging/refine.py  albus-extent/1.1 (full extent)    ─► shape3d.py nox3d-shape/1.0 (recorded only)
       ─► scripts/review_web.py (blind gate, calls, missed marks, outline ratings, reference masks)
       ─► call_ledger + percival/eligibility.py  (labels; missing ≠ negative)
       ─► app/percival_gui.py gather() ─► uengine/percival/meta.py train_cycle / score_rows
            component OOF (NOX, LUMOS, ALBUS recalibration) ─► meta-model ─► within-fold Platt ─► bands
       ─► percival/scores/<ID>.json, registry, ledgers ; PENSIEVE SQLite index + file store
```

Default detector environment for **newly processed** exams (`app/css_app.py:103-126`):
`CSS_V53=1 CSS_ZONE2=1 NOVIEW=1` + `CSS_CONF=0` (E30 off) + `CSS_E12_INPUTS=1` + `CSS_SOFT_RULES=1` + `CSS_SOFT_RULES_ORDER=1` + `CSS_ZONE_WM_MM=4` + `CSS_SOFT_E1_CORE=1`; `CSS_SOFT_GATES` off (`P24_SOFT_GATES=False`).
**The 117 historical review lists were produced with the older `PIPE_ENV_PRODUCTION` (`CSS_CONF=1`, hard rules).** Any analysis must state which detector configuration produced the candidate list it evaluates.

## 2. Stage-by-stage inventory

| # | Stage | In → Out | Method | Stored | Validated? | Class |
|---|---|---|---|---|---|---|
| 1 | Import / series choice | DICOM → NIfTI per sequence | `series_detect.py` rules (highest-res SWI, minIP excluded, 1-slice localisers skipped) | `raw/`, manifest | Unit tests; one real failure found (Study-026 localiser) and rule added | A |
| 2 | Anatomy | T1 or SWI → labels on SWI grid | FreeSurfer 8.2 recon-all / SynthSeg; bbregister | `work/*_swispace.nii.gz` | Standard tools; no study-specific accuracy evaluation | B |
| 3 | QC gate | images + labels → `qc.json` | label-edge robust rigid fit, shift ≤ 1.5 mm | `review/ID_qc.json` | Phantom-calibrated; real data shows SWI-only shifts of 4.5–7 mm are an edge-fit artefact (whole-mask Dice 0.96–0.97) **[REPORTED]** | B |
| 4 | Darkness normalisation | SWI → z map | robust 2-pass local cortex reference (σ = 10 mm), global cortex MAD | in memory, `work/ID_dark` | Statistical construction standard; parameters untested | B |
| 5 | Ridge / seeds | z, SWI → seed mask | 2-D axial Sato (σ = 0.6/1.2/1.8 mm), percentile 85/80 within shell, hysteresis | `work/ID_gen.nii.gz` stage bits | Orientation and burden dependence documented (audit F1–F2) | B |
| 6 | Merge + gates | components → objects | 3 mm merge (2×slice, ≤ 4 mm), 40 mm cap; 2nd pass 5 mm same aparc; G1 ≥ 25 mm³, G2 slices (mm), G3 elongation ≥ 2 | `work/ID_dropped.csv` | Hand-set | B |
| 7 | Exclusion rules E1–E30 | objects → kept / excluded / flagged | Boolean thresholds; E12–E25 set "just beyond the most extreme" of 61 R1 cSS calls in M02–M11 | `review/ID_excluded.csv`, `rule_flags` | Offline parity reproduction 8,476/8,476 objects **[REPORTED]**; not validated for sensitivity | B |
| 8 | ALBUS score_v4 | measurements → rank score | hand product (Section 2 of 02_METHODOLOGY) — `detect_css.py:1071` | `candidates.csv` | Benchmark AUC 0.707 on 1,761 dev candidates **[REPORTED]** | B |
| 9 | E30 learned exclusion | 30 features → exclusion | L2 logistic (`css_confidence.py`) | `review/confidence_model.json` | **Inert for all 117 exams** (no model file) **[REPORTED]**; off by default now | E |
| 10 | Extent | core → full extent | albus-extent/1.1 watershed into z < −1.5 within 5 mm of own core | `review/ID_extent*` | 5 mm undocumented; expert outlines anchored (Dice vs extent 0.91) | B |
| 11 | Sulcal grade | accepted foci → 0/1/2 per hemisphere, Boston count | `score_css.py` (Destrieux or Euclidean approximation) | `review/ID_score.json` | Euclidean approximation used in 116/117 exams **[REPORTED]**; no κ vs independent grade of the algorithmic grade | B |
| 12 | NOX measurements | object → ~30 columns | detector + css_features + uScore x1/x5 + acquisition (`meta.py:47-66`) | `candidates.csv`, gather cache | Perturbation ICC registry exists (x2 dropped, ICC 0.19) | B |
| 13 | NOX model | features → logit | `learners.fit_tabular` (L2 logistic / GBT / forest); frozen-v1 recipe: logistic | registry | Patient-grouped CV on frozen folds: AUC 0.910 **[REPORTED, development]** | B |
| 14 | LUMOS | surface-aligned patches → logit | SmallCNN (1,425 params), PixelLogistic, ensembles; `lumos-depth1` DepthCNN | registry | depth1 alone 0.79–0.82; **adds nothing over NOX** (+0.005 [−0.006, +0.023]); **switched off** | B (off) |
| 15 | PERCIVAL integration | component logits → calibrated candidate score | `meta.py` families (math_only … stack_reg …); frozen-v1 = `stack_reg`, NOX logistic, no image | registry, `scores/` | frozen-v1 AUC 0.911 ≈ NOX alone 0.910 **[REPORTED]**; v001 rejected, v002/v003 experimental | B |
| 16 | Calibration / bands | logit → 0–100, bands | within-fold Platt (fold intercepts, common slope, slope ridge λ=1); bands at sens ≥ 0.95 / spec ≥ 0.90 | registry | v002 test slope 2.31 (miscalibrated) **[REPORTED]** | B |
| 17 | Patient / hemisphere output | candidate → patient | Not a calibrated model. Top-K detection, grade from `score_css` | — | — | D |
| 18 | Review + labels | reader calls → eligible labels | blind gate, eligibility 1.5, ledger | `review/`, ledger | Engineering-tested | A |
| 19 | Reference standard (free read) | whole-scan read, no aids | `reference_audit/reference_standard/` workflow, hash-chained records | Mac-local records | 55 Phase A reads by R2, chain verified **[REPORTED]** | A (process) / B (as reference) |
| 20 | Lockbox | sealed patients → one-time evaluation | `lockbox.py`, `lockbox_seal.py`, grade lockbox (`grade_split.py`) | — | Synthetic tests only; **not sealed, never opened** | E |
| 21 | Provenance (PENSIEVE) | events → index | two SQLite schemas + file store + ledgers | `pensieve.db`, `percival/` | Engineering tests | A (engineering) |
| 22 | SHADOW | hypotheses → governed adoption | `shadow_governed.py` (registration, NOX-37 framework, named approval) | experiments index | Governance only; does not run experiments end-to-end | B |
| 23 | 3-D morphology (NOX-3D) | extent → curvature etc. | `shape3d.py` | `review/ID_shape3d.json` | Recorded only; few reliable values on thick slices | B (not a predictor) |
| 24 | 3-D tracker | three planes → 3-D lesion | `imaging/track3d.py` albus-track3d/0.1 | — | Synthetic Dice 0.86; real (anchored) 0.34 vs core 0.23 | C (research) |
| 25 | LUMOS-3D / 3-D shape learning | — | `docs/percival_app/DESIGN_3D_SHAPE_LEARNING.md` | — | — | D |
| 26 | TAL | synthetic candidates → models | isolated branch | branch only | Synthetic only | C |

## 3. Named architecture vs. running code

| Name | What actually runs | Dead / disconnected code carrying the name |
|---|---|---|
| **ALBUS** | `scripts/detect_css.py` (+ `refine.py`); inside PERCIVAL a 2-parameter monotone recalibration of log(score_v4+0.05) | `uengine/albus.py`, `uengine/albus_detection.py` (GUI only) — class E |
| **NOX** | measurement columns + `learners.fit_tabular` | `uengine/nox.py` imported by nothing in production — class E |
| **LUMOS** | `percival/cnn.py`, `lumos_depth.py`; **currently off** by the L6 decision | `uengine/lumos.py` — class E |
| **PERCIVAL** | `percival/meta.py` + `validation.py` | — |
| **PENSIEVE** | `uengine/pensieve.py` and `uengine/pensieve_index.py` (two overlapping schemas), `app/pensieve_move.py` | — |
| **SHADOW** | `uengine/shadow_governed.py` | `uengine/shadow.py` — class E |

**"ALBUS — adaptive mathematical detection"** does not describe the code: the detector is deterministic with fixed, hand-selected thresholds. The only learned component (E30) is inert/off. The manuscript must call ALBUS a *deterministic, rule-based candidate generator*.

## 4. Discrepancies (not silently resolved)

| # | Between | Discrepancy | Status |
|---|---|---|---|
| X1 | Audit (0722a2c) vs current code | Audit describes production with `CSS_CONF=1` and hard rules; current defaults turn E30 off and make all rules except E1/E16 *soft (flag + reorder)* and widen the zone by 4 mm into WM. | Both true for different exam sets: 117 lists made under old defaults; new exams under new defaults. |
| X2 | Recovery inventory vs benchmark | 117 exams → 99 patients resolved, 18 unresolved; benchmark/FINAL JOB use 116 exams / **106 patients**. | F — the patient-resolution step between 2026-12-03 and 12-09 is not documented in the committed files examined. Must be reconciled before any patient-level claim. |
| X3 | Free-read results | R2 is described as an *independent second reader*, but the free-read report states R2's free reads agree with "RAD's original grades (**same person**, different time and method)". | F — reader identity/independence relationship between R2 and the RAD grade sheet must be stated explicitly; the R2-vs-RAD κ 0.86 is intra-reader, not inter-reader. |
| X4 | Free-read count | Free-read report: 55 exams (R2). FINAL JOB part M: "65 free-read + marked exams". | Likely 55 free-read ∪ 26 marked minus overlap; not verified. F. |
| X5 | NOX "37 measurements" vs "30" vs CHAR_NEW | Docs: NOX-37 framework; code: 30 in `CHAR`, `CHAR_NEW` = 29 + 6 acquisition = 35. | Feature set depends on model version; manuscript must cite `CHAR_NEW` / `v000-p22`. |
| X6 | Owner brief vs TAL | Brief: "~10,000 candidates / ~1,050 patients". Rev-0 design table: dev 300 + test 100 + approval 150 + 100 + five shift sets × 60 = **950 patients**; candidates ≈ 5,796 + 1,775–2,710 (≈ 7,600–8,500). Rev 1 states ~18,000 rendered candidates over two generators. | Brief figures are approximate; exact totals by revision are in the TAL provenance JSONs (not regenerated here). |
| X7 | Brief vs TAL | Brief: "strong synthetic R0v transport performance". TAL Rev 1: R0v:GAM beats linear under transport in discrimination, **but calibration does not transport** (CITL +1 to +2). | Manuscript reports both. |
| X8 | Docs vs code — LUMOS | Older docs/GUI present LUMOS as an active evidence source; L6 decision switched it off. | Current: off. |
| X9 | "Percival Score" wording | GUI says "not a probability"; calibration code produces a Platt probability. | It is a candidate-level, development-calibrated score; not a validated probability (see 02 §6). |
| X10 | Study-027 | 31–38 lost lesions concentrate in one exam with deep-WM marks; label check commit b86fe32. | Sensitivity figures must be reported with and without Study-027. |
| X11 | Study-020 | Excluded by owner decision 2026-12-07; reason not in examined docs. | F |

## 5. What is *not* in the repository (blocks some sections)

- No interobserver study with two independent readers on the same exams beyond R1-vs-R2 on 55 exams (and X3 complicates it).
- No scanner/vendor table in committed form (only protocol strata: 3T, 1.5T3mm, 3T3mm, 1.5T).
- No independent segmentation reference (all 71 corrected outlines are AI-anchored).
- No sealed lockbox, no external cohort.
- No real images may be used for figures from this container (none present; privacy rules).
