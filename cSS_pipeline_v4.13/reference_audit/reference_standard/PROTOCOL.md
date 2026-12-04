# Percival expert reference standard: protocol (P0.6)

Status: **Completed and verified (data structures, validators, store, worklist), awaiting project-owner review.**

No reading has started. No label has been created. Starting Phase A is decision **D4** and needs the project owner.

Code:
- `schema.py`: the records and the rules.
- `workflow.py`: the store, the worklist and the status command.

Tests: `tests/test_reference_standard.py` (8 tests).

## 1. Why this is needed

All 117 historical reads (Study-001…126, reader R1) were candidate-assisted validation reads:
- the reader saw ALBUS candidates;
- the AI meter and score were hidden;
- there was no systematic whole-scan search.

They are good per-candidate labels. They are **not** an independent reference standard.

Their hemisphere grades (`reviewer_score.L_score / R_score`) were **not graded directly by the reader**. They were computed by `score_css` from the accepted candidates, with the Euclidean approximation in 116 of 117 exams (Destrieux sulcal scoring in 1). A lesion the reader never saw as a candidate, and never marked, cannot raise them.

## 2. Phases

| Phase | What the reader sees | What it gives | Reference level it can reach |
|---|---|---|---|
| **A: free read** | The MRI only. No ALBUS candidates, AI score, corrected outlines, radiologist grade or earlier read. | Per hemisphere: grade 0/1/2 or non-assessable (with a reason), plus localised lesion marks and an attestation per hemisphere. | `independent_single_reader`, or `independent_adjudicated` with two readers |
| **B: candidate-assisted** | Phase A view plus the ALBUS candidates. Allowed only after the same reader's Phase A is locked. | Candidate calls, plus lesions found only now (recorded separately). | `candidate_assisted` (never independent) |
| **Adjudication** | The discordant reads. | Final grade per hemisphere: agreement, adjudicated or consensus. | `independent_adjudicated` only if every input was Phase A |
| LEGACY (in memory only) | Historical validation read. | Hemisphere grade computed from the accepted candidates. | `candidate_assisted` |

## 3. Rules the code enforces

1. **Missing ≠ negative.** A hemisphere with no valid record is `missing`, never grade 0. A missing radiologist or expert grade puts the exam in tier A1, never in the concordant-negative group.
2. **Non-assessable ≠ 0.** It carries no grade and needs a reason: motion, susceptibility_artifact, incomplete_coverage, wrong_sequence, image_corrupt, registration_or_display_problem or other.
3. **Grades must match the marks.** A grade above 0 needs at least one localised lesion mark in that hemisphere. Grade 0 with marks is refused.
4. **Every aid must be recorded as hidden.** In Phase A, every aid must be recorded explicitly as `false` (hidden). An absent field does not count as hidden. Each hemisphere also needs the attestation.
5. **Same-reader re-reads carry a memory flag.** If the same reader has read the exam before, `washout_days` is required. Below 28 days (a project heuristic, not a standard) the read is kept but labelled `independent_memory_caveat`. R1's validation reads ran from 2026-11-25 to 2026-12-02. An R1 Phase A within 28 days of that reader's read of the same exam gets this flag (all of them until about 2026-12-23; the latest until 2026-12-30). A second reader (R2) avoids it.
6. **Order is enforced.**
   - A Phase A started after the same reader's Phase B is not a free read, and it is not used.
   - A Phase B must start after that reader's Phase A finished, and must reference its hash.
   - Phase B never overrides Phase A.
7. **Discordant Phase A reads stay `missing` until adjudicated.** The adjudicator must not be one of the readers, unless the basis is declared as `consensus`.
8. **Records are locked by content.**
   - Every stored record carries the sha256 of its content and the previous record's hash (a chain).
   - `status` reports any change made after locking.
   - A second Phase A by the same reader is refused unless it is explicitly superseded, with a reason.
   - Nothing is deleted.
9. **Only named people.** Automated actors (`claude`, `percival`, `auto`, …) are refused as readers or adjudicators.
10. **No identifiers.** Records use study codes and reader codes (R1, R2 …). `status` replaces reader names from file names with codes.

Storage: `<project>/percival/reference_standard/records.jsonl`. It is created only by `workflow.py submit`. Nothing else in the project is written.

## 4. Which exams need a Phase A read (not all 117)

The command is in the handover. The per-exam plan stays local in `~/PERCIVAL_P0_RUNS/phaseA_plan/`. Only the counts are committed, in `reference_audit/117_review_recovery/phaseA_plan_summary.json`.

| Tier | Rule | Exams | Needed for |
|---|---|---|---|
| A1 required | Hemispheric discordance (presence vs absence) between the expert's validation read and the radiologist grade, or a missing grade | 35 | any exam- or hemisphere-level reference use |
| A2 conditional | Final review saved before the mark-save fix (01e95bc), no marks: the missed-lesion search may be incomplete | 26 | only if the exam is used for missed-candidate or whole-scan evaluation |
| A3 sample | Deterministic sample of the remaining concordant exams: 10 positive, 10 negative (seed `percival-p0-phaseA-sample-v1`) | 20 | measuring how often candidate-assisted reading misses or changes a grade |
| none | Everything else | 36 | nothing at P0. Their candidate calls stay valid as candidate labels. |

Core reading load: **55 exams** (A1 + A3). It is 81 if A2 is needed. 4 of the selected exams have MRI that is not on this Mac (the drive must be mounted).

**Hide the tiers from the reader.** The reader works from `phaseA_reader_list.txt`. It contains study codes only, in a hash-shuffled order that mixes all tiers. Do not open `phaseA_plan.csv` before reading.

## 5. What this does not do

- It does not decide that the radiologist grade or the expert read is right. A1 means "uncertain", not "wrong".
- It does not create, change or re-label any historical call, mark, outline, final review or score.
- It does not make the 117 an independent test set. They were trained on (v001–v003). Final claims need the sealed lockbox (P0.5).
