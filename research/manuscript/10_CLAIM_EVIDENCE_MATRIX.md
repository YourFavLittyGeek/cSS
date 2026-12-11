# 10 — Claim–Evidence Matrix

Suitability: **Y** = publishable as stated; **Q** = publishable only with the stated qualifier; **N** = not publishable now.

| # | Claim | Code evidence | Experimental evidence | Limitations | Suitable |
|---|---|---|---|---|---|
| 1 | ALBUS is a deterministic, definition-anchored candidate generator with hand-set parameters | `detect_css.py` (constants at :112-124; score at :1071) | rule parity on 8,476 objects | — | Y |
| 2 | ALBUS is "adaptive" | none (E30 is inert or off) | — | — | **N** |
| 3 | Every generation stage that can lose a lesion is recorded per voxel | `work/ID_gen.nii.gz` stage bits; `ID_dropped.csv`; `ID_excluded.csv` | used in FREE_READ §3 and FINAL M | — | Y |
| 4 | The fixed score discriminates cSS among candidates (AUC 0.71) | `:1071` | BENCH_STEP_A | development, single reader, conditional on generation | Q |
| 5 | NOX discriminates cSS from mimics among candidates (AUC 0.91) | `meta.py:47-66`, `learners.py` | BENCH_STEP_A, FINAL L6 | non-nested headline; ≈ 46 positive patients; conditional | Q |
| 6 | Integration improves on NOX | `meta.py` stack_reg | 0.911 vs 0.910 | — | **N** (evidence says no gain) |
| 7 | Learned image features add information beyond NOX | `cnn.py`, `lumos_depth.py` | +0.005 [−0.006, +0.023] | underpowered | **N**; report the negative with its CI |
| 8 | The Percival score is a probability of cSS | Platt calibration code | v002 test slope 2.31 | no external calibration | **N**; report it as a candidate development score |
| 9 | ALBUS shows ≈ 87 % of positive patients / 84 % of hemispheres / 47 % of lesions (current default) | p1 defaults in `css_app.py` | FREE_READ §4 (IPW) | single free reader, unadjudicated; one dominant exam; development; A2 not represented | Q |
| 10 | Most missed lesions are never generated | gen stage bits | FREE_READ §3 (65/88); clone marks (23/48) | depends on the reference | Q |
| 11 | Reader agreement on grade is moderate (κ 0.41) | `agreement.py` | FREE_READ §5 | R1 grade is computed, not read | Q |
| 12 | R2 agrees with the radiologist grade (κ 0.86) | — | FREE_READ §5 | same person: intra-reader | Q (stated as intra-reader) |
| 13 | Patient-level partitions prevent leakage | `split.py`, `check_partitions` | — | 18 exams unresolved at one audit; 99 vs 106 | Q, after C1 |
| 14 | The results are independently validated | — | — | test group reused; no lockbox | **N** |
| 15 | NOX characterises morphology independently of ALBUS | — | — | measured on the ALBUS mask | **N** |
| 16 | Expert-corrected outlines validate the extent | `refine.py` | Dice 0.91 vs extent | anchored | **N** |
| 17 | The framework performs 3-D analysis | `shape3d.py`, `track3d.py` (recorded/research) | synthetic Dice 0.86; real 0.34 | not used in any output | **N** (describe as research modules only) |
| 18 | Acquisition covariates are not a shortcut | `meta.ACQ_FEATURES` | shortcut AUC 0.45 [0.34, 0.56] | small n | Q |
| 19 | Pre-specified feature interactions add nothing (synthetic) | TAL branch | Rev 0: +0.0003 | synthetic only | Q (supplement) |
| 20 | Calibration does not transport under acquisition shift (synthetic) | TAL | Rev 0/1: slope 0.27–0.60; CITL +1 to +2 | synthetic | Q (supplement) |
| 21 | Thickness is not identifiable from magnitude SWI | TAL Rev 1, Rev 3 | CRLB analysis | synthetic, physics-standard | Q (supplement) |
| 22 | Missing labels are never treated as negatives | `eligibility.py` | tests | — | Y |
| 23 | Reviews are blinded to the AI score, with provenance | `blind_gate.py`, ledgers | 117 reads `ai_visible=false` | candidates were shown | Q |
| 24 | Grade follows Charidimou / Boston v2.0 | `score_css.py` | phantoms | Euclidean approximation in 116/117 exams; no κ vs direct grade | Q |
| 25 | Clinical diagnostic utility | — | — | — | **N** |
