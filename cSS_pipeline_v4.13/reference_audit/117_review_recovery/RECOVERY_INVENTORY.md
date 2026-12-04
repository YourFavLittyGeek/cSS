# Recovery inventory: the 117 expert-reviewed MRI exams (P0.2)

**Status: Completed and verified (read-only).** Some items are *Pending project-owner review* or *Blocked by missing data*; these are marked where they appear.

- Tool: `recover_117.py`. It read 1,229 project files and changed none (`fingerprint_check.json`: before = after).
- Source: `~/Percival_project`, project state of 2026-12-03.
- Nothing in the project was written, renamed, re-labelled or re-run.

Files in this folder:

| File | Content |
|---|---|
| `manifest_117.json` / `.csv` | One row per exam: study code, hashed patient key, partition, acquisition, read conditions, counts, exposure and eligibility per engine. Each patient key is a salted hash of the Percival pseudonymous patient UUID. |
| `missed_marks.csv` | One row per expert missed-candidate mark: study code, plane, shape, status, mark-fate class, rule id. Points and outlines stay in the project. |
| `corrected_outlines.csv` | One row per expert-corrected ALBUS outline: study code, candidate, call, start source, slices, Dice against the original extent and core. |
| `summary.json` | All counts below. |
| `fingerprint_check.json` | The read-only proof. |
| `phaseA_plan_summary.json` | Counts of the P0.6 free-read plan (see `FREE_READ_REQUIREMENT.md`). |
| `manifest_full.json` (local only, `~/PERCIVAL_P0_RUNS/recovery/`) | Same as the manifest, plus per-exam fields that must not leave the Mac. |

No names, MRNs, accession numbers, DICOM UIDs or raw patient UUIDs are in any committed file. This was checked by grep before the commit.

## 1. What exists

| Item | Count | Note |
|---|---|---|
| Exams with a final expert review | 117 | Study-001…126 (9 codes never used) |
| Readers | 1 (R1, the designated expert) | No second reader in any exam |
| Patients resolved | 99 exams → 99 patients | 1 exam per patient |
| Patients **not** resolved | 18 exams | Study-008, 038, 050, 061, 065, 073, 079, 103, 112, 116, 117, 120–126. The mapping is only in the identity vault (not opened). **Blocked by missing data** (needs the project owner) |
| Candidate calls | 1,770 | 0 unreviewed, 0 uncertain |
| Accepted cSS | 139 | in 45 exams |
| Rejected | 1,627 | Normal 637, Vessel 475, Artifact 417, Microbleed 98 |
| Near ICH | 4 | |
| Exams with 0 candidates shown | 10 | They count as reviewed |
| Missed-candidate marks | 88 active + 2 deleted | 26 exams, 25 patients; all drawn during candidate review, axial; pen 73, rectangle 15 |
| Expert-corrected ALBUS outlines | 71 | 27 exams. All are voxel NIfTI masks with a JSONL edit log, and all span several slices (median 9). They start from the ALBUS extent (64) or from an earlier saved outline (7). |
| Original ALBUS outputs (candidates, excluded objects, gate drops, core + extent masks) | present for all 117 | `extent` in 114 exams |
| Review history (event log, blind ids, snapshots) | present for all 117 | |
| Radiologist grades (`review/radiologist_grades.csv`) | 117 | Provenance not recorded in the project: **Pending project-owner review** |
| MRI on this Mac | 111 | 6 are in the Pensieve store on `/Volumes/Percival` (not mounted): **Blocked by missing data** |

## 2. Read conditions (why none is an independent reference)

All 117 reads were made under the same conditions:
- `read_mode=validation`, `read_phase=initial`;
- `ai_visible=false`, meter hidden;
- candidates shown, numbered blind.

So each read is a **candidate-assisted validation read**. The reader judged ALBUS candidates and could mark missed lesions. There was no candidate-free whole-scan read.

The hemisphere grades `L_score / R_score` were **computed by `score_css` from the accepted candidates**: Euclidean approximation in 116 exams, Destrieux in 1. They were not graded directly by the reader. A lesion that never became a candidate and was not marked cannot raise them.

Missed-lesion search status:

| Status | Exams | Meaning |
|---|---|---|
| Marks recorded | 26 | Candidate-assisted; not a systematic search |
| No marks, saved after the mark-save fix | 55 | No marks does **not** mean no missed lesions |
| No marks, saved **before** the mark-save fix (01e95bc, 2026-11-25 20:49) | 36 | Marks could not be saved then. Missed-lesion search possibly incomplete. The first saved mark came at 23:42. |

**Independent free read: not established for any of the 117 exams.**

## 3. Missed marks: why ALBUS did not show the lesion

Each mark was classified from its stored fate and from overlap with the ALBUS objects:

| Class | Marks |
|---|---|
| Candidate generation failure (no object there at all) | 24 |
| Removed by a generation gate (volume, slices, elongation, cortex) | 13 |
| Removed by an exclusion rule | 17 |
| Extends beyond a shown candidate the reader called cSS | 14 |
| Mixed (rule + gate + overlap combinations) | 20 |

The rules named in the fate texts were E15 (18), E25 (8), E17 (6), E12 (4) and E6 (3), plus 1 each for E1, E5, E13 and E27. Two used the short form "skull base", which can be E3, E8 or E24.

The marks are counted once per rule named, so a mark that names two rules counts twice.

The recorded counterfactual (P0.4) puts the 34 marks on excluded objects onto 23 distinct objects. No single rule recovers more than a few of them; see `audit/p0_results/counterfactual_recorded.json`.

Marks by partition: development 71, test 10, unknown 7. LUMOS used marks from listed studies: v001 14, v002 22, v003 45, all development (test_marks 0).

## 4. Corrected outlines

These are **expert-corrected AI segmentations**, not independent segmentations.

- Agreement with what ALBUS proposed: Dice against the extent is median 0.91 (IQR 0.82–0.97); against the core it is 0.35 (0.23–0.46). So the reader mostly kept the extent.
- Calls on the outlined candidates: cSS 39, Vessel 19, Microbleed 5, Normal 4, Artifact 4.
- Voxels are anisotropic: mostly 0.86×0.86×2.0 mm or 0.9×0.9×3.0 mm.

## 5. Training and test exposure

| | Exams |
|---|---|
| Partition (split v002) | development 85, test 14, unknown 18. One of the 18 unknown is a test patient (split v002 has 15 test patients). |
| Trained on | v001–v003: 38; v002–v003: 13; v003: 34; none: 14; unknown: 18 |
| Evaluated as "locked test" | 10 by v001–v003, 4 by v002–v003 (3 consultations; see `audit/p0_results/provenance_report.json` Q5) |
| E30 learned exclusion applied | 0 (no model file; all manifests `confidence.model=false`) |
| ALBUS rules active (V53 block) | 94 (T1 route); 23 SWI-only exams have V53 off |

## 6. Eligibility per engine (counts of exams)

| Use | Eligible | Internal validation only | Not eligible / pending |
|---|---|---|---|
| ALBUS candidate classification (development) | 85 | 14 | 18 pending (patient not resolved) |
| ALBUS missed-candidate development | 19 | 5 | 91 no marks, 2 pending |
| Segmentation training (expert-corrected AI segmentation) | 25 | – | 90 no outlines, 2 pending |
| NOX measurement development | 25 (outlined) | 14 | 60 candidate-level only, 10 no candidates, 8 pending |
| LUMOS image-pattern development | 85 | 14 | 10 no candidates, 8 pending |
| Independent reference-standard evaluation | **0** | – | 117 (no free read; single reader; trained on) |

"Internal validation only" means the exam is in the historical test partition. That partition is internal validation (consulted 3 times), not a lockbox (P0.5).

## 7. Open items

| Item | Status |
|---|---|
| Resolve the 18 unresolved exams to patients (vault; project owner only) | Blocked by missing data |
| Mount `/Volumes/Percival` for the 6 inaccessible exams and the M-series provenance check | Completed but awaiting Mac execution |
| Provenance of `radiologist_grades.csv`: who read, when, blinded or not | Pending project-owner review |
| Phase A free reads for the exams in `FREE_READ_REQUIREMENT.md` | Pending project-owner review (D4) |
