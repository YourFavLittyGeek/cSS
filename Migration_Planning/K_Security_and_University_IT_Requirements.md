# K. Security and University IT Requirements

Nothing here is assumed to be approved. Each item must be confirmed in writing by the named authority.

| Topic | Question / requirement | Authority |
|---|---|---|
| Storage classification | Is the proposed share approved for **identifiable PHI / original DICOM** (headers contain names, MRN, dates)? Or only for de-identified data? A "secured shared folder" is not automatically suitable | University IT security, privacy office |
| HIPAA | Is the use research under an IRB waiver or authorization? Limited data set? Is a DUA needed for multi-site data? | Privacy office, IRB |
| IRB / data-use | Approved investigators list, permitted uses (model training, sharing results), retention, external sharing | IRB |
| Authentication | SSO method (Entra ID OIDC / AD Kerberos), MFA, service identities for workers | IT identity team |
| Authorization | AD groups mapped to Percival roles. Who approves group membership | PI + IT |
| Encryption | At rest (share volume, PostgreSQL, backups); in transit (SMB3 encryption, TLS 1.2+ for the API) | IT security |
| Network | Workstation subnet → share/API; worker subnet → share; VPN for remote access; no internet exposure | Network team |
| Folder permissions | Users get **no direct write** to published areas. Writes go only through the service account; humans have read-only access to imaging | IT storage |
| Backup / DR | Snapshot frequency, off-site copy, restore test, RPO/RTO for PG and the share | IT storage / DBA |
| Audit retention | How long access and audit logs are kept; SIEM forwarding | IT security, compliance |
| Data retention / disposal | Per IRB and university records policy | Records office, IRB |
| Access revocation | Leaver process: AD disable → tokens revoked → locks released → assignments reassigned | PI + IT |
| Onboarding | Training (HIPAA/CITI), IRB amendment adding the person, role request workflow | PI, IRB |
| Incident response | Reporting contact, breach procedure, kill-switch (disable the service account) | IT security |
| Identity store | The MRN ↔ RID link held separately (encrypted DB schema or a separate host), custodian-only access, recovery-key escrow (replacing today's macOS Keychain plus `SHOW RECOVERY KEY` recovery) | Privacy office |
| Workstations | Managed Windows build, BitLocker, EDR. Is the local cache allowed to hold DICOM? (Proposal: pseudonymised derivatives only, auto-evicted) | IT desktop |
| Software approval | Running FreeSurfer containers on university servers/HPC; licence (FreeSurfer licence file per site) | Research computing |

Hard rules carried over [R]: no shared accounts, no hardcoded credentials, secrets only in the OS store or the institution's vault, identifiers never in logs or commits (this is already a project rule in the HANDOVER).
