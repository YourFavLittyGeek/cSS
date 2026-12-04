# PERCIVAL: generation experiments plan (zone tolerance, surface seed)

Status: **plan only.** Owner decision 6 (P1): clone experiments only, judged at lesion level. Nothing in this step changes the detector.
Development data only. No validation claim. A missing mark does not make an object negative.

## Why

The P1 lesion-level count (audit/p1_results/lesion_level_v1.json) has 50 marked lesions on 26 exams. 18 of them are **not generated**: no object is ever formed, so no rule or ordering can bring them back.
The P1 stage analysis (audit/p1_results/not_generated_stages.json) gives the first failing generation stage for 23 marks. It groups them into 19 lesions; the lesion table (lesion_level_v1.json) counts 18 not-generated lesions. The cause of the 1-lesion difference was not traced.

| First failing stage | Marks | Lesions | Experiment it points to |
|---|---|---|---|
| outside the search zone | 9 | 7 | E1 zone tolerance |
| not dark enough | 6 | 5 | none here: the darkness threshold is not changed in this plan |
| no ridge (all thick-slice exams) | 5 | 4 | E2 surface seed |
| hysteresis (no strong seed connected) | 3 | 3 | E2 surface seed |

The 9 "outside zone" marks:

- 7 lie in a WM or deep-nucleus label and 2 lie beyond the pial band;
- their distance from the zone is a median of 2.5 mm (range 0.9–3.9 mm).

## E1: zone tolerance

- **Change (clone only):** let the search zone include WM-labelled voxels (and pial-band edge voxels) within a tolerance *t* of the labelled cortex. Try *t* = 1, 2 and 3 mm, one run per value; this covers the observed 0.9–3.9 mm.
- **Switch:** a new opt-in environment switch, default off. Off must stay byte-identical to the current detector (checked like the P1 flags-off parity).
- **Hypothesis:** the cortex/WM label boundary misses the true cortex by a few millimetres at these marks. This fits the registration note: pial distance ICC is 0.52.
- **Main risk:** the 3-D vessel tubes that run on into WM, which E5 and E25 exclude today.

## E2: surface seed

- **Change (clone only):** on exams with slices thicker than 2× the in-plane size, allow a seed from the 3-D surface-aligned darkness (pial band, darkness z < −2.0) when the per-slice Sato ridge finds none. This targets the 5 "no ridge" marks and the 3 hysteresis marks.
- **Switch:** a new opt-in switch, default off, with the same parity requirement as E1.

## How each experiment is judged (lesion level, the same rules for both)

1. **Runs:** fresh APFS clones of the 26 marked exams, made with reference_audit/tools/p1_merge_verify.py.
   - The live review/ and work/ are fingerprinted before and after every run.
   - Study-121 and Study-122 are read from Pensieve, sha256-verified.
2. **Baseline:** the new defaults (D1 off, D5, soft-rule ordering, K = 50).
3. **Primary result:** lesions newly generated (any object matches a mark under MATCH_RULE), split as within K = 50 or below budget.
4. **Safety (must be 0):**
   - lesions shown by the baseline that are lost;
   - baseline objects that are no longer identical.
5. **Cost:**
   - extra objects per exam, in total and within K = 50, with a study-clustered bootstrap 95 % CI;
   - the share of new objects that are flagged.
6. **Reported by first failing stage,** so the result is tied to the mechanism it targets.
7. **Not allowed:**
   - no threshold is chosen on the 26 exams and then reported on them as a result;
   - no training, evaluation or promotion of models;
   - no re-processing of the 117 lists.

## Decision rule (to be confirmed by the owner before any run)

An experiment goes forward to a detector change proposal only if all of these hold:

- it generates at least 2 more marked lesions (not marks);
- it loses 0 lesions;
- it adds at most 5 objects per exam within K = 50.

Any adopted change is a new rule version and gets its own parity proof.

## Not in this plan

- Darkness threshold changes for the 6 "not dark" marks.
- Any change to the rules, the soft-rule order or the budget.
- Anything that reads the identity vault.
