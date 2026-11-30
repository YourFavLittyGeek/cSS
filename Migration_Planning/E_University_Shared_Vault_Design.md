# E. University Shared Vault Design [R]

This is a design only. No folders were created, and no connection to any university drive was made.

## 1. Logical layout
The folder tree you proposed (`00_SYSTEM` … `10_ARCHIVE`) is adopted with three changes:
- **Content-addressed, immutable leaves.** For example `01_ORIGINAL_DICOM/studies/<RID>/<import_id>/...` plus a `manifest.json`. A published directory is never edited. Corrections create a new version.
- **`.staging/` per area** with a `<job_id>.partial` prefix. Data reaches its final path only by an atomic rename within the same share. A `PUBLISHED` record in PostgreSQL is the only signal that something is complete.
- **No identifiable data in the vault.** `RID` = pseudonymous research ID. The MRN ↔ RID link lives in a separate identity store (report K).

## 2. What goes where

| Item | File (vault) | Database record | Immutable manifest |
|---|---|---|---|
| Original DICOM | ✓ (`01`) | study, series, import event | ✓ SHA-256 per file, plus the manifest hash |
| NIfTI, registrations, SynthSeg/recon outputs, masks, surfaces | ✓ (`02`) | processing run (tool versions, pathway, worker, code commit) | ✓ |
| Candidates (`candidates.nii.gz`, dark map, extent, images) | ✓ (`03`) | candidate rows (id, core volume, fingerprint) | ✓ |
| NOX measurements / features | parquet export (`03/features`) | ✓ (feature version, rows) | ✓ for exports |
| Expert calls, missed marks, outline ratings | export only | **✓ authoritative** (append-only revisions) | periodic signed exports in `04` |
| Reference masks (Stage 1b) | ✓ NIfTI (`04/annotations`) | revision row + hash | ✓ |
| Dataset definitions and snapshots | JSON (`05/versions`) | ✓ | ✓ snapshot manifest |
| Training runs, checkpoints, predictions | ✓ (`06`) | experiment rows | ✓ |
| Model registry | artifacts (`07`) | ✓ status, approvals | ✓ |
| Pensieve provenance / audit | exports (`08`) | ✓ | ✓ |
| Configuration, schemas | `00_SYSTEM` | schema version | ✓ |

## 3. Required behaviours
- **Stable IDs:** `RID` (patient), `SID` (study = RID + acquisition), `IMP` (import), `RUN` (processing). All are UUIDv7 plus a short human-readable code (the existing study codes are kept as aliases).
- **Duplicate detection:** StudyInstanceUID plus the SHA-256 set of the DICOM files. If found, the import is refused or linked; nothing is copied twice.
- **Atomic publication:** stage → hash on the share (read-back) → compare with the manifest → rename → DB `PUBLISHED`. This reuses the logic in `uengine/transfer/journal.py` and `checked_copy.py`.
- **Interrupted transfers:** a resumable per-file journal. Partial staging is swept after a TTL, and only staging owned by the job.
- **Versioning:** new versions get new folders, and pointers live in the DB. `superseded` moves to `10_ARCHIVE` only through a governed job.
- **Retention, backup, monitoring:** these rely on the university's snapshot/backup service (to be confirmed). Percival adds daily manifest re-hash sampling, a quota dashboard and an orphan scan.
- **Original DICOM is never modified.** De-identified derivatives live in `01_ORIGINAL_DICOM/deid/<RID>/<version>` with their own manifests and a link record kept in the identity store.

## 4. Open questions [U]
- Share protocol (SMB3 with encryption? DFS?), quota, snapshots, whether ACLs are per folder, and whether Linux workers can mount the same share (Kerberos keytab or a service account).
- File-count and path-length limits (DICOM produces many files, so consider a zip-per-series option; the decision belongs in Phase 2).
