# Q. Resource and Infrastructure Requirements (estimates [A])

| Resource | Proposal | Notes |
|---|---|---|
| Share storage | Starting point ~2–4 TB | Per study: DICOM ~0.3–1 GB, processed + recon ~0.5–1.5 GB [A]. 70 planned patients plus about 150 development plus 60 sealed (HANDOVER plan) ≈ 300 studies ≈ 0.5–0.8 TB, plus versions and checkpoints. Growth ×3 |
| PostgreSQL | 1 managed instance (2 vCPU, 8 GB, 100 GB), daily backup + PITR | Ideally a university DBaaS |
| Coordination API | 1 small VM (2 vCPU, 4 GB) or a container next to PG | TLS, SSO integration |
| Linux workers | 2+ nodes, 8–16 cores, 32–64 GB RAM each. recon-all ≈ hours/study on CPU; SynthSeg minutes | Or an HPC queue (Apptainer) |
| GPU | 1 GPU node (≥ 16 GB VRAM) for LUMOS/CNN training and SynthSeg | Optional at first; the current Mac trains on CPU/MPS [A] |
| Workstations | Windows 11, 16–32 GB RAM, 100 GB SSD cache, WebView2 | Managed build |
| Licences | FreeSurfer licence (free, per site); code signing certificate | |
| People | 1 developer (lead), part-time DBA/IT liaison, PI time for approvals and validation sign-off, expert reviewer time for equivalence checks | |
| Environments | dev (synthetic), staging (synthetic + approved test data), pilot (approved) | Never shared with the stable Mac project |
