# 03 — Dataset and Validation Audit

No patient data, identifiers or images were accessed for this document. All counts are quoted from committed, count-only summaries (`reference_audit/117_review_recovery/summary.json`, `audit/PERCIVAL_FREE_READ_RESULTS.md`, `audit/final_results/*.json`, `docs/training/*.md`) and are **[REPORTED]**. Every figure is development data.

## 1. Data categories

| Category | Exists? | Count | Source |
|---|---|---|---|
| Real patient MRI (processed) | Yes | 117 exams with final review (Study-001…126; 9 codes unused); 111 local, 6 in Pensieve store | summary.json |
| Synthetic MRI / phantoms | Yes | PH1–PH6, PHM, stress-test generators; TAL generators v1–v4 | tests/, TAL branch |
| Public controls | Partly | OpenNeuro LEMON (presumed healthy, not expert-read), 3 processed | CLAUDE.md |
| Expert candidate labels (R1) | Yes | 1,770 calls: 139 cSS (45 exams), 1,627 rejected (Normal 637, Vessel 475, Artifact 417, Microbleed 98), 4 near-ICH, 0 uncertain | summary.json |
| Expert missed-lesion marks (R1) | Yes | 88 active (26 exams, 25 patients); candidate-assisted | summary.json |
| Expert-corrected outlines (R1) | Yes | 71 in 27 exams; **AI-anchored** (Dice vs ALBUS extent median 0.91) | RECOVERY_INVENTORY §4 |
| Independent free reads (Phase A, no aids) | Yes | 55 exams, reader R2, 141 lesions in 34 exams (43 in one exam), 110 hemispheres graded (0: 63, 1: 18, 2: 29) | FREE_READ_RESULTS |
| Radiologist grade sheet (RAD) | Yes | 117 exams; provenance initially unrecorded; free-read report states RAD and R2 are the same person | FREE_READ_RESULTS §5 |
| Weak labels: hemisphere grades for ~500 cases | Planned | grade lockbox / dev split code, **not run on the real sheet** | `grade_split.py`, GRADE_LOCKBOX_PLAN.md |
| AI candidates / outlines | Yes | all 117 (core + extent in 114) | summary.json |
| Historical model outputs | Yes | registry v001 (rejected), v002, v003 (experimental) | MODEL_READINESS |

## 2. Patient grouping

- 2026-12-03 recovery: **99 exams resolved to 99 patients (1 exam each); 18 exams unresolved** (identity vault not opened).
- 2026-12-09 benchmark: 116 exams, **106 patients**; 0 patients span two protocols.
- **Discrepancy X2:** how the 18 unresolved exams became resolved (or whether some are counted as separate patients by default) is not documented in the committed files reviewed. Until reconciled, the conservative position is: *patient independence is verified for 99 exams; for the remainder it is asserted, not verified.* No result may assume multiple exams are independent patients.

## 3. Acquisition (strata available in committed results)

Candidates by protocol (benchmark): 3T 1,364; 1.5T/3 mm 328; 3T/3 mm 39 (no cSS); 1.5T 30. Voxels mostly 0.86×0.86×2.0 or 0.9×0.9×3.0 mm; 64 exams with slices > 2.1 mm. 94 exams on the T1 route, 23 SWI-only. **Missing for the manuscript:** vendor, TE, TR, flip angle, SWI-vs-GRE per exam in an exportable count table.

## 4. Reference standard — current state

| Level | Reference available | Limitation |
|---|---|---|
| Candidate | R1 calls, blinded to AI score but **shown candidates** | single reader; candidate-assisted; same reader set E12–E25 thresholds (M-series overlap confirmed by owner, exams unidentifiable) |
| Lesion (whole scan) | R2 free reads on 55 exams | single free reader; 43/141 lesions in one exam; lesion grouping rule-dependent (141 vs 221) |
| Hemisphere grade | R2 free-read grades (55 exams); R1 grades are **computed** from accepted candidates | R2 vs R1 linear-weighted κ 0.41 [0.27, 0.54] |
| Segmentation | none independent | all outlines AI-anchored |
| Patient status | R2 free reads (34 positive of 55) | selection by tier (IPW required) |

Label states that must be kept distinct: expert-positive, expert-negative, uncertain, not reviewed, unavailable (6 exams off-line; 18 unresolved patients), AI-positive/negative/uncertain. The eligibility engine (`eligibility.py`) already never turns "not reviewed" into negative; manuscripts must follow the same rule (e.g., the 55 "no marks after the fix" exams do **not** imply no missed lesions).

Interobserver agreement available: R1 vs R2 hemisphere κ_w 0.41 (55 exams). Historical R1 repeat-read κ 0.65 (meter visible) vs 0.87 (hidden) on M02–M06. R2 vs RAD κ_w 0.86 is **intra-person**, not inter-reader (X3).

## 5. Leakage audit

| Risk | Finding | Severity |
|---|---|---|
| Patient overlap across partitions | Enforced by `check_partitions`; 18 unresolved exams in 2026-12-03 | Major until X2 resolved |
| Threshold fitting on evaluation data | E12–E25 fitted on R1's calls of M02–M11; M-series patients are among the 117 (owner) | **Critical for any ALBUS sensitivity claim on the 117** |
| Test-set reuse | Historical "locked" test consulted 3× (v001–v003) and rebalanced by outcome | Critical: it is internal validation only |
| Calibration leakage | Within-fold Platt — correct; bands from dev OOF | Low |
| Model/feature selection leakage | Family, λ, outline, marks, meta chosen on OOF; nested estimates exist but headline numbers in reports are often non-nested | Moderate |
| Learned upstream filter (E30) | Inert for all 117 (no model file) | Resolved |
| Candidate duplication | Fingerprint re-attachment and dedup | Low |
| Reader anchoring | Reference reads after AI candidate exposure (R1) | Major |
| Detector-defined label space | Labels exist only for generated candidates | Major (verification bias) |
| Selection of free-read exams by discordance | Handled with inverse-probability weights; A2 (26) unrepresented | Moderate |

## 6. Validation readiness

| Claim | Ready? |
|---|---|
| Candidate-level discrimination on development data (patient-grouped CV) | Yes, as development evidence only |
| Whole-scan lesion/hemisphere/patient detection sensitivity of ALBUS | Partially: IPW estimate on 55 free-read exams, single reader, development |
| Specificity at patient level | No (needs confirmed negatives with completeness attestation) |
| Segmentation accuracy | No (no independent outlines) |
| Grade agreement (algorithm vs expert) | Partially (R2 grades exist; algorithm-on-free-read comparison not reported) |
| Calibration of a probability | No (development only; v002 test slope 2.31) |
| Independent / external validation | **No** — no sealed lockbox, no external cohort |
