# Independent expert-outline study and the independent-reference experiment (2026-12-01)

**User decision (2026-12-01).** The segmentation geometry audit is accepted
([SEGMENTATION_GEOMETRY_AUDIT.md](SEGMENTATION_GEOMETRY_AUDIT.md)). Build an independent expert-outline workflow as a separate research
capability.

**Unchanged:** the production detector, the 5 mm rule (albus-extent/1.0) and NOX's accepted 30-measurement configuration (v000). The 5 mm
rule changes only when independent-reference evidence supports a replacement **and** you approve it.

## Workflow
1. **Protocol.** Percival › Outline study › New protocol, approved with a name, a reason and the typed phrase.
   - It fixes the readers (A, B), the start mode (ridge core or blank), the targets per class, the repeat fraction, the washout (≥ 7 days)
     and the per-patient cap.
   - The sample is drawn from **development patients only**, using the partitions of the latest dataset manifest. The locked test is never
     sampled.
     - Classes: cSS, and mimics (Vessel / Normal).
     - Stratified by anatomy route (T1 / SWI-only) × field strength.
     - At most `per_patient_cap` lesions per patient and class.
     - Candidates no reader has worked on before come first.
   - Each reader gets a random order. A stratified **repeat subset** is prespecified.
   - Everything is hashed: a changed `protocol.json` is refused.
2. **Exposure is recorded.** If a reader has already worked on a study's AI outline (corrected-outline file or outline ratings under that
   name), the item is marked as exposed, so the analysis can stratify by it.
3. **Delineation.** Each reader opens "Open the outline-study window". This is a **separate reviewer process** started with
   `--outline-study`, and the server answers only the study's own routes.
   - **Not available from it:** the AI full extent, AI scores / meters / bands, expert calls, the other reader's outlines and the
     reader's own earlier outlines. This is server-enforced: other routes return 403.
   - **The window:** synchronized **axial, coronal and sagittal** views of the same 3-D volume. The reader outlines in any plane; the brush
     is in mm, and a lesion need not be equally visible in all planes.
   - **The start outline** is the ridge core, or blank.
   - **Every save is a new, permanent version** (`vNNN`, `supersedes` the previous one). Nothing is overwritten or deleted.
4. **Repeat.** Repeat items open only after the washout since that reader's first outline of the item. They start from the same core or
   blank start, **not** from the earlier outline.
5. **The normal reviewer hides the AI extent** (and the corrected-outline tools) from an enrolled reader for studies that still have items
   they haven't outlined. This is defence in depth: the protocol still relies on readers using their study name in the study window.

## Provenance of every outline version
Stored in `percival/outline_study/<protocol>/outlines/<slot>/*.json`. The voxels are in `.npz` with a sha256; both files are write-once.
- **Protocol:** id + sha256, the reader slot, the session (first / repeat), the version, the start mode, the time, the reading time and a
  note.
- **MRI:** SWI sha256, voxel size, shape, and the acquisition from `review/ID_qc.json`: sequence, vendor, field strength, TE, TR, slice
  thickness, 2D / 3D.
- **Anatomical segmentation:** the file, its sha256, the route (T1 / SWI-only) and the detector manifest's label hash.
- **Ridge core:** candidate-list sha256, voxel count, mm³, bounding box, centroid and the voxel-set hash.
- **Expansion configuration:** refine version, growth limit, rule, dark-map sha256, whether the production extent is current, and the hash
  and size of **this candidate's production extent**. These are recorded for the analysis and never shown to the reader.

## Independent-reference experiment
Code: `uengine/imaging/outline_reference_experiment.py`. Button: "Run the reference experiment". It is a read-only analysis and its result
is an immutable `percival/experiments/outline_ref_runNNN.json`, indexed in Pensieve.

**Reference.** Each reader's latest **first-session** version per item, with both readers present.

**Strategies compared,** all from the same ridge core and dark map. `fixed_5mm` must reproduce the production extent exactly, or the run is
refused.

| Family | Rule |
|---|---|
| fixed 0–8 mm | straight-line limit (production = 5 mm) |
| geodesic 3 / 5 / 7 mm | path length **through the dark voxels** from the core (physical spacing) |
| thickness × 1.5 / 2 / 3 | limit = k × core thickness, clipped to 1–8 mm |
| knee 0.05 / 0.1 | stop where growth per mm falls below f × core volume |

**Endpoints.** Each is reported per class (cSS, mimic), with patient-clustered bootstrap CIs.

| Endpoint | Measures |
|---|---|
| Boundary accuracy | Dice, HD95, ASSD and boundary F1 against each reader. **Primary:** gap = mean Dice(strategy, reader) − Dice(A, B). A strategy is **non-inferior to the readers** when the lower 95 % CI of the gap is > −0.05. |
| Volume agreement | log volume ratio vs the readers' mean (bias, 95 % limits); ICC(A,1) |
| Reproducibility | inter-reader Dice and volume ICC (A vs B); intra-reader Dice and volume ICC (first vs repeat). This is the ceiling a rule is held to. |
| Adjacent vessels and sulcal CSF | of a strategy's voxels outside **both** readers' outlines, the share in the vessel map, in CSF and in white matter |

**Sample-size re-estimate.** Every run recomputes the requirement from the observed SD of the gap and the within-patient ICC.

## Sample size (patient clustering): why 60 + 60 is a feasibility target only
`outline_study.sample_size()`; the assumptions come from the audit, which was anchored and had n = 20.

- **Design effect** DE = 1 + (m − 1) ρ. With m = 3 lesions per patient and ρ = 0.3, DE = 1.6.
- **Non-inferiority** of a rule to the readers: n = (z₀.₉₇₅ + z₀.₈)² σ² / δ² × DE. With σ = 0.15 and δ = 0.05, this is
  70.6 × 1.6 = **114 lesions per class**, about **38 patients**.
- **ICC precision** (Bonett 2002, k = 2 raters): n = 8 z² (1 − ρ)² (1 + ρ)² / (2 w²). With ρ = 0.8 and full width w = 0.2, this is
  49.8 × 1.6 = **80 lesions**.
- **The current development pool has 99 cSS candidates** (patient cap not yet applied).
- **Conclusion:** 60 cSS + 60 mimics is a feasibility / pilot target. The final sample is set by the re-estimate after the first completed
  lesions, using the observed σ and ρ. Adequacy is never assumed from the target.

## Data integrity
- **Records:**
  - every outline version is write-once;
  - the protocol is write-once and hash-checked;
  - experiment records are write-once and numbered (never overwritten);
  - the Pensieve `experiments` table is derived from the records and covers NOX 37 runs, reference experiments and audits.
- **The 2026-12-01 audit is preserved** as `percival/experiments/audit_segmentation_geometry_2026_12_01.json`. It holds the full results,
  the sha256 of every result file, the commit b2cd6c2 and the 8 accepted findings (`tools/pensieve_register_audit.py`; a second
  registration under the same id is refused).
- **Earlier corrected outlines (`review/ID_refmask_by_*`) are untouched.** They stay an anchored quality-feedback set, not the independent
  reference.

## Limitations
- **Blinding is protocol-based.** The study window cannot fetch AI output, and the normal reviewer hides the extent from enrolled readers
  for pending studies. But a person can still see a case under another name or in another tool. Exposure is recorded, not prevented.
- **Readers are identified by name**, with no authentication, the same as the rest of the reviewer.
- **The study window is new.** It has an in-plane brush in three synchronized planes, but no 3-D surface view, no undo history beyond the
  saved versions, and no other sequences such as T1 or FLAIR.
- **Mimics are Vessel / Normal calls.** Artifact and Microbleed are not sampled.
- **Consensus is avoided by design:** each rule is compared with each reader and with the readers' own agreement. STAPLE / adjudication is
  not implemented.
- **Darkness-threshold variants** need the detector's z map, which is not stored. They are not in this experiment.
- **No production change follows automatically.** A replacement rule needs this evidence plus your approval.

## Tests
- `tests/test_outline_study.py` (6):
  - sample-size formulas;
  - refusals (phrase, two readers, locked test, washout);
  - the prespecified sample, order, repeat subset and hash check;
  - permanent versions with provenance;
  - the washout gate;
  - the study server exposing only its routes and leaking no AI fields;
  - the normal-reviewer gate;
  - the reference experiment's record;
  - audit preservation in Pensieve.
- `tests/test_phase3a2_blind.py`: the route table classifies the new routes.
