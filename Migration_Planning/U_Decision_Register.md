# U. Decision Register

Status: **APPROVED** (by you, in writing in this session), **DEFERRED** (needs a later approval or an external authority), **UNRESOLVED** (open, needs your choice). Last updated: planning stage 2, 2026-11-30.

| # | Decision | Status | Date / source | Notes |
|---|---|---|---|---|
| D1 | Protected scientific baseline = `3466ecb240c54aaa0b1483bdba78d4a417c9af7e` | APPROVED | Stage-2 instruction 1 | |
| D2 | `ee1bd97` recorded separately as the *reported final GUI build* (it is the code parent of the baseline; HANDOVER zip sha256 `62753bd4…d637`) | APPROVED (recorded) | Instruction 1 | Not the baseline |
| D3 | Mac app and all research data preserved; experimental work isolated | APPROVED | Instruction 2 | |
| D4 | Push `experimental/windows-university-vault` (at the baseline) and create the separate worktree | APPROVED and DONE | Instruction 3 | Verified: see P §5 |
| D5 | Linux processing servers primary, Windows researcher-facing | APPROVED (proposal) | Instruction 4 | Workflow in R |
| D6 | Shared drive not assumed approved for identifiable DICOM; Tier B default | APPROVED | Instruction 5 | E §5 |
| D7 | Preserve existing processed outputs and provenance; no regeneration for Windows | APPROVED | Instruction 6 | T |
| D8 | Scientific responsibilities frozen; no retuning, retraining, threshold or ground-truth changes during the migration | APPROVED | Instruction 7 | |
| D9 | Bugs investigated; fixes only in the experimental branch after plan approval | APPROVED (process) | Instruction 8 | S |
| D10 | Implementing the bug fixes | DEFERRED | – | Needs plan approval |
| D11 | Behaviour of ALBUS on a study without cortex labels (stop with a QC error vs other) | UNRESOLVED | – | Scientific decision (S, bug 1) |
| D12 | PostgreSQL as the central DB | UNRESOLVED (recommended) | – | Hosting depends on IT |
| D13 | Role additions: adjudicator, model approver (two-person rule), identity custodian | UNRESOLVED | – | F §3 |
| D14 | Removal list for drive/Mac features (experimental only) | UNRESOLVED | – | I |
| D15 | Retention periods (data, audit, quarantine, backups), RPO/RTO | DEFERRED | – | Governance/IT. Not chosen. Earlier numeric suggestions in J/R are withdrawn |
| D16 | Share data classification; HIPAA/IRB scope | DEFERRED | – | University IT security, privacy office, IRB |
| D17 | De-identification profile options (date shift, device identity, private-tag allow-list) | DEFERRED | – | Privacy office/IRB |
| D18 | Identity-store hosting, custodian, recovery-key escrow | DEFERRED | – | Privacy office + PI |
| D19 | Real-data migration of any kind | DEFERRED | – | Needs D16–D18 |
| D20 | Installing infrastructure (PG, workers, SSO integration) | DEFERRED | – | IT |
| D21 | Running the isolated test suite in a provisioned environment (Phase 1) | UNRESOLVED | – | Needed to reproduce bugs and confirm 637/637 |
| D22 | Implementation start (Phase 1 onward, synthetic only) | UNRESOLVED | – | Your go-ahead |
| D23 | Production configuration changes | DEFERRED | – | None planned |
