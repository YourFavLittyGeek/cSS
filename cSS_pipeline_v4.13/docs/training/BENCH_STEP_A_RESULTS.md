# Step A results: PERCIVAL benchmark on a clone (2026-12-09)

`scripts/bench_run.py` at 342ddbe, clone `~/PERCIVAL_UBRAIN_RUNS/bench_2026-12-09` (116 exams, Study-020 excluded, 0 copied from
Pensieve), live project fingerprint unchanged at prepare, gather and run. Development data, single expert reader, patient-grouped
cross-validation on frozen folds (`folds_v1.json`, sha 782050580c83b99d, 5 seeds). Not a validation result. Run time 21 min.

**Data:** 1,765 candidates (1,761 read, 139 cSS, 4 unread), 106 patients, 52 drawn missed marks; 46 cSS patients and 191 cSS lesions in
the top-30 denominator. Identical to FINAL_JOB L6 (1,761 / 4 / 106 / 46).

**Acceptance (owner decision 2026-12-09: ALBUS 44 / 46, NOX 45 / 46).** The handover's "ALBUS 45 / 46" was a slip: in
`audit/final_results/final_l6_pair.json` ALBUS is 44 / 46 and the model arms are 45 / 46.

| row | AUC mean [min, max over 5 seeds] | top-30 cSS patients | top-30 cSS lesions | FP / exam in top 30 | PASS |
|---|---|---|---|---|---|
| albus (score_v4) | 0.707 [0.694, 0.724] | 44 / 46 | 132 / 191 | 10.44 | yes (44) |
| nox | 0.910 [0.906, 0.914] | 45 / 46 | 136 / 191 | 10.41 | yes (45) |
| frozen-v1 | 0.911 [0.906, 0.916] | 45 / 46 | 136 / 191 | 10.41 | - |

Per-protocol AUC (seed 0, within-cohort folds), candidates: 3T 1,364; 1.5T3mm 328; 3T3mm 39 (no cSS); 1.5T 30.

| protocol | albus | nox | frozen-v1 |
|---|---|---|---|
| 3T | 0.787 | 0.931 | 0.935 |
| 1.5T3mm | 0.573 | 0.834 | 0.835 |

**Learning curves** (component refitted on 25 / 50 / 75 / 100 % of each fold's training patients; same test folds; 5 repeats):

| component | 25 % | 50 % | 75 % | 100 % | last-step gain | verdict |
|---|---|---|---|---|---|---|
| NOX | 0.874 | 0.896 | 0.901 | 0.914 | +0.013 | still rising |
| LUMOS-depth1 (20 epochs) | 0.771 | 0.793 | 0.806 | 0.816 | +0.010 | still rising (just over the 0.01 rule) |

SD over repeats at 75 %: NOX 0.008, LUMOS 0.011, so both gains are about one SD: a modest rise, not a steep one.

**Protocol hold-out, NOX** (train on the other protocols, test on the left-out one; 0 patients span two protocols):
1.5T3mm 0.828 (56 patients, 73 cSS) vs 0.834 within-cohort; 3T 0.891 (48 patients, 65 cSS) vs 0.931 within-cohort. 1.5T and 3T3mm
have 1 patient each (not interpretable). The 3T drop is partly smaller training data (3T held out = trained on 58 patients only).

**Ablations, NOX** (same frozen folds): full 0.910; without acquisition 0.917 (top 30: 45); without pial depth 0.909 (45);
without score_v4: skipped (not a NOX input).

**Reading (decision rule of IDEAS section 6.2):** NOX gains > 0.01 AUC from 75 to 100 %, so more labelled reads (weighted toward
1.5 T 3 mm, where ALBUS is weakest) is the best next step. LUMOS is also still rising, but from a lower level. Acquisition inputs add
nothing (removing them is slightly better), and pial depth alone adds nothing given the other surface measures.
