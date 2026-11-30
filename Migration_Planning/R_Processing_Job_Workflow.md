# R. Linux Processing Job Workflow (Windows client → Linux workers) [R]

Linux workers are the primary execution environment, and Windows is the researcher-facing application. Workers run the **unchanged** pipeline (`run_css.sh` / `prep_anat.sh` / `detect_css.py` / `uengine/percival/*`) from a pinned container image.

## 1. Job states
```mermaid
stateDiagram-v2
  [*] --> DRAFT: client builds request
  DRAFT --> SUBMITTED: POST /jobs (validated, authz)
  SUBMITTED --> QUEUED: inputs verified PUBLISHED
  QUEUED --> CLAIMED: worker SKIP LOCKED
  CLAIMED --> RUNNING: inputs staged + hashes verified
  RUNNING --> OUTPUT_STAGED: tool exit 0
  OUTPUT_STAGED --> VALIDATING: manifest + QC checks
  VALIDATING --> PUBLISHED: atomic rename + DB commit
  RUNNING --> FAILED: non-zero / timeout
  VALIDATING --> FAILED: QC / hash mismatch
  QUEUED --> CANCELLED: user cancel
  RUNNING --> CANCEL_REQUESTED: user cancel
  CANCEL_REQUESTED --> CANCELLED: worker stops at step boundary
  CLAIMED --> QUEUED: heartbeat lost (lease expiry)
  RUNNING --> QUEUED: heartbeat lost, attempt < max
  FAILED --> QUEUED: retry (same or chosen method - pathway_rules)
  PUBLISHED --> [*]
```

## 2. Submission
- **Request:** `job_type` (import_verify, preprocess, detect, nox_features, lumos_infer, train, validate, migrate_verify), `study_id`/`dataset_version_id`, pinned `pipeline_version` (git commit + container digest), parameters (method/pathway per `app/pathway_rules.py`, the existing `PIPE_ENV` flags), priority, and an idempotency key.
- **The server checks:** permissions, that the inputs are `PUBLISHED`, method requirements (the existing ✓/✗ rules), and duplicates. The same idempotency key or the same (inputs, version, params) hash returns the existing job.
- **Frozen-science guard:** the job runs only with a pipeline version in the approved list. During the migration that list is the baseline commit plus its validated container.

## 3. Execution on the worker
1. Claim with `FOR UPDATE SKIP LOCKED`, set the lease (heartbeat every 30 s, TTL 5 min).
2. Copy the inputs to worker scratch and verify their SHA-256 against the manifest.
3. Run the steps (the existing step boundaries: import, anatomy, align, detect, qc). Each step writes a `job_events` row with timing, tool versions and the log tail. Stdout and stderr go to the job log, using study codes only.
4. Write the outputs to `.staging/<job_id>/`, then build the manifest (path, size, SHA-256, producing step, versions, parameters).
5. Validate: expected files are present, NIfTI geometry is sane, the QC grade is recorded, and the hashes are re-read from the share.
6. Publish: atomic rename into the versioned folder plus one DB transaction (outputs, provenance links, job → PUBLISHED). **Without that commit, the outputs do not exist.**

## 4. Monitoring
Client: the Processing screen polls or streams `GET /jobs?mine` and `GET /jobs/{id}/events` (state, step k/N, elapsed, ETA from `DEFAULT_MIN`, worker, last heartbeat). Admin: queue depth, worker health, failure rates. Notifications go into the existing notification centre.

## 5. Cancellation
- `QUEUED`: cancelled immediately.
- `RUNNING`: `CANCEL_REQUESTED`. The worker checks between steps; a long FreeSurfer step gets SIGTERM, then SIGKILL after a grace period. Staging is discarded and **nothing is published**. The job is recorded as CANCELLED, with who cancelled it and when.

## 6. Recovery
- **Worker crash or network loss:** the lease expires, the job returns to QUEUED (attempt + 1, maximum 3), and orphaned staging is swept after the TTL. Published data is never touched.
- **Failure:** the error is classified (input, tool, resource, QC). Retry uses the same or a chosen method (the existing "Retry with method choice"). Failed outputs are kept in quarantine for diagnosis. The quarantine period is not chosen (D15).
- **API or DB outage:** workers finish their current step, hold the outputs in staging and retry the commit. Clients show "sync pending".
- **Workstation crash:** jobs are server-side, so nothing is lost. Local drafts are recovered from the local SQLite.

## 7. Result delivery
On `PUBLISHED` the client is notified and fetches derived viewer data into its content-addressed cache (by hash). Expert review assignment can be created automatically when the policy says so. Results are never pushed to a workstation without a request, and identifiable data never reaches workers.
