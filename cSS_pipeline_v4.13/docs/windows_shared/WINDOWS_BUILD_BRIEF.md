# Percival for Windows (shared-drive server edition) - build brief for Hydrogen

Status: DRAFT for owner approval. Written 2026-12-08. Nothing in this brief has been built.
Read first: `HANDOVER.md` (hard rules), `CLAUDE.md` (science + history). The Mac app keeps working and is NOT modified
by this project except through the platform layer (section 4).

## 1. Goal
A Windows edition of the FULL Percival app (import, processing, review, training, Model Center) that lives on one Windows 11
workstation at the owner's institution. Colleagues use it only through a web browser from approved PCs on the LAN or VPN.
Nothing is installed on users' PCs. The Windows edition is the first of two; a Mac shared-drive edition comes later and must
reuse the same platform layer.

## 2. Decisions already made by the owner
- One server, many browsers. Installing the app on user PCs against the shared folder is REJECTED (data corruption risk).
- Server = Windows 11 (latest, domain-joined Pro/Enterprise expected), always on, Intel integrated/Arc graphics: NO CUDA.
  All processing is CPU only. recon-all is CPU anyway; SynthSeg runs on CPU.
- The server also holds the shared drive (a Windows folder share on the same machine; the owner supplies the path).
- Sign-in with the institution LANID + the institution password. Percival must NOT store or see passwords.
- Two initial admins (LANIDs given by the owner at install time, never committed). Admins add/remove users and other admins.
- Full app, not review-only. Patient identifiers are allowed on the server but shown only to approved roles.
- WSL2 is allowed (FreeSurfer 8.x has no native Windows build).
- Waiting on IT (ticket sent): hostname/IP, port 443 from LAN+VPN only, internal CA certificate, WSL2, directory login,
  antivirus exclusions, backup. Design for the fallback if directory login is refused (section 6).

## 3. Architecture
```
 user browser (LAN / VPN)  --HTTPS 443-->  Percival server (Windows service, native Python)
                                              |-- auth (LANID via directory), roles, audit log
                                              |-- job queue (one recon at a time, training admin-only)
                                              |-- FreeSurfer / SynthSeg via WSL2 (wrapper), CPU
                                              |-- WORK dir  = server LOCAL fast disk (processing happens here)
                                              `-- SHARE dir = shared folder on the same PC (Vault + Pensieve role)
```
- Only the server process writes project data. Users never open the share directly (NTFS ACL: service account + admins only).
- Processing on local disk, finished results moved to the share. Reuse the Pensieve logic (`app/pensieve_move.py`: journaled,
  SHA-256 read-back, delete only verified, restore on open). The share plays the Vault/Pensieve role.
- Do not run recon-all through `/mnt/...` paths on the share (slow). Copy in to WSL-local or the local Windows disk.
- SQLite (`pensieve.db`) and JSON stores live on the server's LOCAL disk, single writer. Never opened over SMB by a second machine.

## 4. Platform layer (shared by Windows now and Mac later)
Create `platform_layer/` (package, no OS branches in callers):
| module | job |
| --- | --- |
| `paths` | project/work/share roots, UNC-safe `pathlib`, long-path handling |
| `fs_ops` | safe copy, move, verify (replace APFS clone / `ditto` / `cp -c`; build on `unified_engine/uengine/transfer/checked_copy.py`) |
| `storage` | free-space, share health (replace `/Volumes`, `drive_mount.py`, `diskutil`, exFAT handling) |
| `tools_runner` | FreeSurfer/SynthSeg/dcm2niix launch (Windows = `wsl.exe` wrapper; Mac = current paths) |
| `service` | run/stop/restart, start on boot, resume unfinished jobs (Windows service via NSSM or pywin32) |
| `notify` | replace `osascript` notifications with in-app + log |
Work item (counts verified by Hydrogen: 26 code files with Mac-only calls in app/scripts/unified_engine/unified_score/tools; 134 files reference FreeSurfer/dcm2niix): audit the files that use Mac-only calls (`grep -rlE "/Volumes|/Applications/freesurfer|diskutil|hdiutil|ditto|osascript|clonefile|cp -c|Library/Application"`)
and the ~73 files that call FreeSurfer, and route them through the layer. `albus_redetect.py` currently uses an APFS clone of
the study: replace with a verified copy on the Windows side. Mac behaviour must stay byte-for-byte the same (run the isolated suite).

## 5. Server mode (multi-user web)
- HTTPS only (internal CA cert from IT; self-signed dev cert for CI). One port. REMOVE the per-reviewer ports 8765-8773
  in server mode: reviewer windows are routes on the main server with the user's session. (Do NOT kill or change ports on the
  owner's Mac setup; this applies to the Windows edition only.)
- `jsave` already routes to `app/safe_json.py` (per-process/thread temp name, lock, fsync, .bak, os.replace; verified by Hydrogen 2026-12-08).
  Still to do before multi-user: audit every OTHER JSON/CSV writer for concurrent-writer safety, and check os.replace behaviour on Windows.
- Study claim lock: a study is reviewed or re-run by one user at a time ("claimed by", timeout, visible in the reviewer).
- Per-user state: reviewer preferences, role, incognito/blind, notifications are per user, not global.
- VPN performance: send compressed slices/tiles from the server instead of whole volumes; keep preload of the next study.
- Role mapping to existing concepts: admin / expert / reviewer / blind (incognito). Identity gate (`identity.py`, `blind_gate.py`):
  MRN and names only for roles that need them; study codes elsewhere; snapshots never carry identifiers.
- Sealed test cohort and all Phase 0 safety rules are unchanged (no real-data training by the build, no manufactured labels).

## 6. Authentication and administration
- Primary: directory authentication (Kerberos / Windows integrated, or read-only LDAP bind) for the LANID; Percival keeps only an
  allow-list of LANIDs with roles. Passwords are never stored, logged or sent anywhere.
- Fallback if IT refuses directory access: Percival-managed accounts keyed by LANID with argon2/bcrypt hashes, lockout,
  forced first-time password change, session timeout. Design the auth interface so both backends plug in.
- Admin screen: add/remove user, change role, add/remove admin. Rules: the last admin cannot be removed or demoted; every change
  is written to an append-only audit log (who, what, when); removing a user ends their sessions at once.
- Audit log also records logins, reviews, marks, exports, training starts, identity reveals.
- No LANIDs, names or passwords in the repo, logs, tests or commits. Initial admins are entered at install time.

## 7. Job queue and resources
- CPU only. One recon-all at a time (configurable), SynthSeg and dcm2niix limited, training admin-only and one at a time.
- Show queue position and ETA per user. Disk guard: do not start a run below the free-space reserve (reuse `source_cleanup` rules).
- Measure on the real hardware and write the numbers into the brief (time and RAM per study).

## 8. Packaging and operations
- One installer: embedded Python environment (from `environment.yml`), the WSL2 distro step with FreeSurfer 8.x + licence file
  placement, Windows service, firewall rule (443, LAN/VPN scope given by IT), certificate import, share + ACL creation.
- Status page / tray tool for admins: service state, queue, disk, last backup, share health.
- Update path: replace app files, never touch data; version recorded in the project; rollback kept.
- Backup: scheduled copy of the share (and `pensieve.db`) to the location IT specifies; restore test documented.
- Auto restart after reboots (Windows patching) and resume of unfinished jobs.

## 9. Phases (each ends with a report and owner approval)
0. SPIKE (needs no patient data, can start now): on a Windows 11 test machine, run FreeSurfer 8.x + SynthSeg under WSL2 on one
   synthetic study (`SYN00x`) on CPU. Report time, RAM, failures, and the `wsl.exe` wrapper design. GO / NO-GO.
1. Platform layer + port. Windows CI job (GitHub Actions `windows-latest`) running the isolated suite; Mac suite unchanged.
2. Server mode: HTTPS, auth backends, roles, admin screen, audit log, claim lock, reviewer routes without extra ports, `jsave` fix.
3. Share layout, work-to-share move, backup, storage health.
4. Job queue, resource limits, progress for every user.
5. Installer, service, status page, update path.
6. Test: two-user concurrency test (same study, same file, simultaneous saves), VPN-latency viewer test, reboot/crash test,
   permission test (non-admin cannot reach share or admin screens), 24 h soak. Then a pilot with 2-3 users.
7. Later: Mac shared-drive edition = second implementation of `platform_layer`, same server mode.

## 10. Rules (inherited, still in force)
- Tests only isolated (`tests/run_isolated_suite.py`, temp HOME / CSS_BASE, write-refusing guard). Never run app tests against live data.
- Work on a NEW branch off the latest main (506d408, `claude/css-detection-audit-2esnbb` = `claude/phase0-safety`, includes P2.1 and P2.2); leave the Mac line and the owner's running app untouched.
- Stage files by explicit name; never `git add -A`; no reset / clean / rebase / force-push.
- Never commit `.claude/`, `docs/handover_claude/`, the two private engineering plans listed in `HANDOVER.md`.
- Privacy: study codes only in commits, logs, tests and external requests; never MRN / names / accession / LANIDs / passwords.
- No real-data training, no manufactured labels, no model promotion.
- Confirm before destructive actions; prefer move-to-Trash. The owner writes quickly with typos: plain-language, short reports.

## 11. Open items (answer before or during phase 0-1)
- Waiting on IT: directory login allowed? certificate? firewall scope? backup target? antivirus exclusions?
- Share path (owner will supply). Server hostname (from IT).
- Confirm Windows edition (Pro/Enterprise, domain-joined).
- Note: Windows 11 allows only 20 simultaneous SMB connections. Fine for browser-only access (users do not touch the share),
  but if direct share access is ever needed, move the share to Windows Server or a NAS.
