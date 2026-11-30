# M. Phased Implementation Roadmap [R]

Testing policy: each phase runs only its **essential tests** (the ones listed). A **milestone validation**, meaning the full isolated suite plus scientific equivalence, runs at the ends of Phases 4, 6, 8 and 9. There is no full suite after every small step. Rollback in every phase: the work lives only on `experimental/windows-university-vault`, so you can revert the phase's commits or drop the experimental DB, while the stable branch is never touched.

| Phase | Objectives | Depends on | Source affected | Main risks | Deliverables | Acceptance | Essential tests |
|---|---|---|---|---|---|---|---|
| 0 Discovery & isolation | Baseline, branch, worktree | – | none | Wrong baseline | Reports B, P | Baseline approved, branch pushed | – |
| 1 Architecture audit | Verify every row of C in running code; run the isolated suite on a Mac/Linux env | 0 | none | Hidden coupling in `css_app.py` (258 KB) | Call-graph, API inventory | 637-test baseline reproduced | Isolated suite (once) |
| 2 Vault + DB design | PG schema, Alembic, `VaultBackend` with a local-folder implementation | 1, IT answers (K) | new `percival_server/`, `uengine/platform/` | Schema churn | Schema v1, ADRs | Schema review signed | Migrations up/down, manifest round-trip |
| 3 Identity & coordination | SSO stub (dev IdP), roles, locks, assignments, audit | 2 | server only | Lock edge cases | API v1 | Concurrency spec passes | Lock expiry, 409 conflict, permission matrix |
| 4 Windows & processing env | Path abstraction, Windows shell (pywebview/WebView2), DPAPI keystore, Linux worker image | 1 | `app/*` adapters, `keystore.py`, new `worker/` | FreeSurfer licensing, WebView2 quirks | Installer alpha, worker image | **Milestone A:** synthetic study processed on a worker = Mac baseline outputs | Geometry/voxel/orientation checks, ALBUS bitwise compare |
| 5 Storage & sync | Staged upload, atomic publish, cache, recovery | 2, 4 | `uengine/transfer/*` reuse | Share latency, SMB locks | Transfer service | Kill-during-upload never yields PUBLISHED | Interrupted transfer, duplicate import |
| 6 Datasets & training orchestration | Dataset versions, partitions, experiment jobs, registry | 3, 5 | `uengine/percival/*` I/O adapters only | Leakage, science drift | Dataset + experiment services | **Milestone B:** v002 retrained on a dataset version reproduces its metrics within tolerance | Leakage checker, patient split, seed reproducibility |
| 7 GUI | Screens from L | 3, 5, 6 | `app/*_view.js`, `css_app.html` | Scope creep | Beta UI | Walkthrough with the PI | UI smoke (headless Chrome) |
| 8 Migration tooling | Inventory, dry run, copy, reconcile, on **synthetic** data | 5 | new `tools/migrate/` | Mis-mapping, identifiers | Migration toolkit | **Milestone C:** 100 % reconciliation on the synthetic project | Hash/count reconcile, resume |
| 9 Equivalence & multi-user validation | Report O in full | 4–8 | none | False equivalence claims | Validation report | All O criteria met | Full suite + O |
| 10 RC & deployment prep | Signed installer, runbooks, IT handover; pilot with 2–3 users on approved infra | 9 + approvals | packaging | Governance delay | RC, runbooks | PI + IT sign-off | Clean install/upgrade/uninstall |
