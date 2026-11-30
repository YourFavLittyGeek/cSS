# J. Data Migration and Retention Plan

**No migration is started.** The inventory below is by category, based on the HANDOVER description of the user's Mac and drive [A]. A real file-level inventory needs read-only access to the Mac [U].

## 1. Inventory and classification

| Category | Current location (per HANDOVER/code) | Class |
|---|---|---|
| Original DICOM | `/Volumes/Percival/Dicom`, `AI Training cSS`, `AI Training CAA` ("never touch") | **PRESERVE PERMANENTLY** → MIGRATE TO THE VAULT (copy, with the originals kept until sign-off) |
| NIfTI (`raw/*.nii.gz`) | project `raw/`, Pensieve store `studies/<code>/<ver>/` | MIGRATE (source of the current results). REBUILD only after an equivalence check |
| Processed MRI, segmentations, surfaces, masks (`data/`, `synthseg/`, `work/`, `subjects/`) | project, Pensieve store | MIGRATE with provenance. These carry the reviewed candidates, so the calls re-attach by core volume |
| Candidate images, `candidates.nii.gz`, dark maps, extent | `work/`, `review/` | **MIGRATE**. Never regenerate in place: the calls depend on them |
| Quantitative features / caches | `percival/cache` | REBUILD from verified inputs (cache) |
| Expert labels: calls, missed marks, outline ratings, refmasks, review logs | `review/<ID>_*` | **PRESERVE PERMANENTLY** → MIGRATE into PG plus exports |
| Ground truth / call ledger | `review/`, Pensieve index | **PRESERVE PERMANENTLY** |
| Review history / events | `review/*.jsonl`, logs | PRESERVE → MIGRATE |
| Training datasets / split versions (v001, balanced test group, sealed cohort plan) | project `percival/` | **PRESERVE** (the sealed-test identity is a scientific safeguard) → MIGRATE as dataset versions |
| Model checkpoints / registry (v001, v002) | project | ARCHIVE (v001 is invalid by the root-cause analysis). Migrate v002 as `development` |
| Synthetic phantoms (SYN001-006, phantom_v4) | `~/Percival_demo`, repo | MIGRATE as test fixtures (the experimental branch uses only these) |
| Validation results / reports | `docs/`, project reports | ARCHIVE |
| Databases (`pensieve.db`, transfer journal) | project | MIGRATE contents. Keep the original files read-only in the archive |
| Identity vault (encrypted) | `private/` + Keychain | PRESERVE in the separate identity store, under the custodian only |
| Logs | `logs/`, `launcher.log` | ARCHIVE (with retention per policy) |
| Temporary files (`import_src`, staging, `.tmp`) | project | ELIGIBLE FOR DELETION AFTER EXPLICIT APPROVAL |
| Duplicates (old project copies, drive backups in the Trash, `~/css_project`, `~/Percival_V1_unused_setup`, `~/Percival_project_old_*`) | Mac | Review individually. ELIGIBLE FOR DELETION only after approval and a hash comparison |
| Study-026 (processed on a 1-slice localizer) | project | Results are invalid: flag them, keep them archived, reprocess |

## 2. Migration mechanics (designed, not built)
1. **Read-only inventory** that writes `migration_manifest_<date>.jsonl` (path, size, mtime, SHA-256, category, study code, proposed destination).
2. **Dry run** that reconciles the manifest against the vault layout (E). It reports conflicts and duplicates (same hash) and any study without originals.
3. **Copy** through a staged upload, with read-back hashing on the share and atomic publication. The journal makes it resumable.
4. **Reconcile:** source count, size and hash set must equal the destination exactly. Any mismatch blocks sign-off.
5. **Post-migration validation:** reopen a sample of studies in the reviewer. Recompute NOX on migrated inputs and compare (report O). Ground-truth row counts per reviewer must match `review/` files.
6. **Sources stay untouched** until the PI signs off and the approved retention period has passed (D15).

## 3. Retention policy
**Not chosen** (decision register D15). The retention periods for originals, processed outputs, temporary data, quarantine, logs, audit and backups will come from the IRB, the records office and IT. The numeric suggestions in the first version of this report are withdrawn. Until that decision exists: nothing is deleted, and the sources stay untouched.
