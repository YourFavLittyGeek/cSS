# F. Database and Multi-User Architecture [R]

## 1. Decision
- **PostgreSQL (≥ 15)** is the single transactional store, reached only through the Percival Coordination API. Clients never get direct DB credentials.
- **SQLite stays only on each workstation** as a cache (thumbnails, offline drafts, viewer state). The current `pensieve.db` and JSON state (`patients.json`, `settings.json`) are **not** shared.
- **Never** share SQLite over SMB. Its file locking is unreliable on network shares [V, documented SQLite limitation].

## 2. Core schema (abridged)
`users`, `roles`, `user_roles`, `projects`, `study_permissions` · `patients(rid)`, `studies(sid)`, `series`, `imports`, `files(manifest)` · `processing_runs`, `jobs`, `job_events` · `candidates` · `review_assignments`, `review_locks`, `annotations` (append-only, `revision`, `supersedes_id`), `calls`, `missed_marks`, `outline_ratings`, `ref_masks` · `datasets`, `dataset_versions`, `dataset_members`, `partitions` · `experiments`, `experiment_artifacts`, `metrics` · `models`, `model_versions`, `promotions`, `approvals` · `audit_log` (append-only, hash-chained).

## 3. Roles
The proposed roles are adopted. **Two separations are added:**
- **Ground-truth adjudicator**, separate from the expert reviewer. They resolve disagreements, and adjudication is recorded as its own revision.
- **Model approver**, separate from the model developer. Nobody can promote a model they trained (two-person rule).
- **Identity custodian:** the only role that can see the MRN ↔ RID link (a PI or a delegated data manager).

| Capability | Admin | PI | Researcher | Expert reviewer | Adjudicator | Dataset mgr | Model dev | Model approver | Auditor | Identity custodian |
|---|---|---|---|---|---|---|---|---|---|---|
| Import DICOM | – | ✓ | ✓ | – | – | ✓ | – | – | – | – |
| Annotate | – | ✓ | – | ✓ | ✓ | – | – | – | – | – |
| Create a dataset version | – | ✓ | ✓ | – | – | ✓ | ✓ | – | – | – |
| Run an experiment | – | ✓ | ✓ | – | – | – | ✓ | – | – | – |
| Promote a model | – | ✓* | – | – | – | – | – | ✓ | – | – |
| Read the audit log | ✓ | ✓ | – | – | – | – | – | – | ✓ | – |
| Manage users | ✓ | ✓(project) | – | – | – | – | – | – | – | – |
| View identifiers | – | – | – | – | – | – | – | – | – | ✓ |

\*Only if the PI is not the experiment author. The system administrator gets **no** access to research content by default.

## 4. Concurrency rules
- **Reviews are independent by design.** Each reviewer's annotations are their own rows (this matches today's `review/ID_calls_by_<reviewer>.csv`). Two reviewers therefore never overwrite each other. Consensus is a separate derived record.
- **Review locks** apply per (study, reviewer, task). They are leases with a heartbeat (e.g. 15 min TTL, renewed every 60 s). On expiry the lock is released and drafts are kept as an `unsubmitted` revision.
- **Optimistic concurrency:** every editable row carries `row_version`. A stale write gets HTTP 409, and the UI shows a diff rather than silently overwriting.
- **Assignments** move through `assigned → in_progress → submitted → (reassigned | withdrawn)`, with full history kept.
- **Crash safety:** drafts are saved every 10 s to the local SQLite **and** the server. Submit is a single transaction. Completed work is never held only in memory.
- **Jobs** are claimed with `SELECT … FOR UPDATE SKIP LOCKED`, with a heartbeat. A dead worker's job returns to the queue, and outputs it left in staging are ignored.
- **Attribution:** every row records `created_by`, `created_at` (server UTC) and `client_id`. `audit_log` captures before/after hashes.

## 5. Authentication
University SSO (OIDC with Entra ID, or Kerberos/AD, to be confirmed). Per-user tokens, no shared accounts, no stored passwords. Workers use a managed service identity.
