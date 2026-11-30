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

---

# Expansion (planning stage 2): security, de-identification and continuity

**Starting position:** the shared drive is **not assumed to be approved for identifiable DICOM**. Until written approval exists (K), the design assumes **Tier B (de-identified only)** for the shared vault.

## 5. Data tiers
| Tier | Content | Where | Who |
|---|---|---|---|
| A: Identifiable | Original DICOM with full headers; MRN/name/accession; identity link table | **Only** in an approved restricted enclave (the current Mac drive remains the source until then). Never on the general share | Identity custodian (+ import service account) |
| B: Pseudonymised research | De-identified DICOM derivatives, NIfTI and all processed outputs, keyed by RID/SID | University vault share | Role-based (F) |
| C: Aggregate | Reports, metrics, model artifacts | Vault `09`, `07` | Broader read |

## 6. DICOM de-identification
- **Profile:** DICOM PS3.15 Annex E Basic Application Confidentiality Profile with the options that research needs: *Retain Longitudinal Temporal Information with Modified Dates* (date shift per patient) and *Retain Device Identity* only if approved. The exact options are a governance decision [U].
- **Removed or replaced:** PatientName, PatientID, BirthDate (→ age), AccessionNumber, Institution/Physician/Operator names, StudyID, free-text comments, private tags (default **remove**, with an allow-list only for scanner tags needed for physics, e.g. SWI phase parameters, reviewed one by one).
- **UIDs:** Study/Series/SOP Instance UIDs are re-mapped with keyed hashing (HMAC with a custodian-held key), so they are consistent across imports and not reversible without the key.
- **Burned-in text / secondary captures:** blocked by default (excluded series types; the existing 1-slice localizer exclusion helps); OCR screening is optional.
- **Preserved:** all geometry and acquisition tags that the pipeline reads (PixelSpacing, SliceThickness, ImageOrientation/Position, EchoTime, etc.). **Verified by test:** de-identified → dcm2niix gives a NIfTI bitwise-identical to the original → dcm2niix (O).
- **Tooling:** pydicom with a versioned profile file, in a de-identification job inside the enclave. Its output gets its own manifest plus a `deid_profile_version` recorded per study. The originals are never modified.
- **Existing outputs:** the processed outputs already on the Mac/drive were made from identifiable DICOM but are themselves NIfTI. They must be screened (NIfTI headers' `descrip`/`aux_file`, JSON sidecars from dcm2niix, file names, logs, xlsx exports) before entering Tier B.

## 7. Identity-linkage separation
- MRN ↔ RID, the date-shift values and the UID-HMAC key live **only** in the identity store: a separate DB schema or host, its own encryption key and custodian-only access. The vault, the workers and the research DB contain no identifiers.
- Re-identification (e.g. the reviewer's "Standard" identity line) is a logged, role-gated API call. Today it is served from the local encrypted vault (`app/identity.py`). The default in the experimental build is Incognito, with study codes only.
- The current Keychain-protected identity vault migrates only with custodian approval, and the recovery key is put in escrow first.

## 8. Encryption
In transit: SMB3 encryption, and TLS 1.2+ for the API, DB and workers. At rest: share volume encryption (IT), PostgreSQL storage/TDE or volume encryption, encrypted backups, BitLocker on workstations. The identity store gets an additional application-level AES-256-GCM layer (the existing scheme) with the key in the institution's key vault or HSM, never in config files.

## 9. Role-based access on the vault
- Humans never get direct write access to published folders. Writes go through service accounts, and every write is a job.
- Read access is through AD groups per tier and per project. Folder ACLs mirror the DB permissions. Access is checked at the API level as well, because ACLs alone cannot express study-level grants.
- Quarterly access review, and automatic revocation through the leaver process.

## 10. Audit logs
- Application audit: an append-only `audit_log` hash chain (who, what, when, before/after hash, client). Exported daily to `08_PENSIEVE/audit_exports` as signed files.
- File-access audit: share access logging (IT) forwarded to the SIEM.
- Identity-store access is logged separately and reviewed by the privacy office.
- The audit **retention period is not chosen here.** It awaits a governance decision.

## 11. Backups and disaster recovery
- PostgreSQL: continuous WAL archiving plus PITR, and a nightly full backup off-site.
- Vault: IT snapshots and off-site replica. Published objects are immutable, so restoring is consistent. After a restore, Percival re-verifies the manifests (a full hash scan) and reconciles them with the DB.
- Identity store: a separately encrypted backup with a different custodian key.
- **The RPO/RTO targets and backup retention are not chosen.** They come from IT and governance (K). Restore drills are part of Phase 9 (synthetic).
- DR runbook: freeze writes, restore DB to a time T, restore vault snapshot ≥ T, reconcile, and re-queue jobs published after T.
