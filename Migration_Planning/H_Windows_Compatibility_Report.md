# H. Windows Compatibility Report

Sources: `environment.yml`, `scripts/*.sh`, and a grep for Mac-only calls in the baseline [V]. Native support for the third-party tools is from general knowledge [A] and must be re-verified in Phase 4.

## 1. Dependencies

| Dependency | Use in Percival | Native Windows | Notes |
|---|---|---|---|
| Python 3.11–3.13, numpy, scipy, pandas, nibabel, scikit-image, matplotlib, openpyxl, cryptography, pydicom | Everywhere | ✓ | Pin with conda-lock. The baseline was tested with py 3.13 / numpy 2.5 (env file comment) [V] |
| dcmtk (`dcmdjpeg`) | JPEG DICOM | ✓ (conda-forge win builds) [A] | |
| dcm2niix | NIfTI conversion | ✓ binaries exist [A] | Output must be bit-identical on worker and workstation. Version pinned |
| FreeSurfer 8.x (recon-all, mri_synthseg, mri_synthstrip) | `prep_anat.sh` (16 calls), `run_css.sh`, `run_lemon.sh` | **✗ none** | Linux/macOS only. WSL2 or Linux workers required |
| SynthSeg / SynthStrip standalone | Fallback pathway | partial [A] (TensorFlow/PyTorch versions could be ported, but the outputs would differ from the FreeSurfer builds) | Not acceptable without an equivalence study |
| PyTorch / CNN (`uengine/percival/cnn.py`) | LUMOS | ✓ CPU/CUDA [A] | Check whether LUMOS uses torch or numpy (`cnn.py`). Not verified here |
| pywebview | App window | ✓ WebView2 backend [A] | |
| macOS Keychain (`app/keystore.py` `MacKeychain`) | Identity vault key | ✗ | Replace with DPAPI / Windows Credential Manager behind the same interface |
| bash scripts (`run_css.sh`, `prep_anat.sh`, `run_all.sh`, launchers, build) | Pipeline orchestration | ✗ | Port the orchestration to Python. Shell scripts that only call FreeSurfer stay on Linux workers |
| `diskutil`, `/Volumes`, `osascript`, `ditto`, APFS `cp -c` clone (`drive_mount.py`, `eject_manager.py`, `albus_redetect.py`, `import_wizard.py`, `storage_*`) | Drive and copy logic | ✗ | REMOVE or replace (`shutil` plus a hashed copy; temp copy instead of clone) |
| `os.replace` atomic state | `safe_json.py` | ✓ with caveats | Antivirus or indexer handles can cause PermissionError, so add retry |
| Paths | Many `"/"` joins and `~/` | needs an audit | `pathlib`, long-path opt-in, UNC, case-insensitive file names |
| Ports / ThreadingHTTPServer | App server | ✓ | Firewall prompt: bind to 127.0.0.1 only |

## 2. Processing architecture comparison

| Criterion | A. Native Windows | B. Windows + WSL2 | C. Windows desktop + Linux workers |
|---|---|---|---|
| FreeSurfer / recon-all | ✗ impossible | ✓ | ✓ |
| Scientific equivalence with the current Mac pipeline | low | medium (same Linux build, but a different OS than the Mac) | medium-high (a pinned container image, reproducible) |
| Multi-user | ✗ per machine | ✗ per machine | ✓ central queue |
| University IT acceptability | ✓ | often restricted (Hyper-V, admin rights) [U] | needs servers/HPC [U] |
| Data movement | local | local | worker ↔ vault on the network (no PHI on the workstation) |
| GPU | local | CUDA in WSL possible | central GPU nodes |
| Recommendation | UI, viewer, review, light NOX/LUMOS inference | dev/offline fallback only | **primary for all preprocessing, ALBUS batch, training** |

**Recommended mixed model:** the Windows app (UI, viewer, review, uploads) plus Linux workers in a pinned container (FreeSurfer 8.2.0 as in the current baseline, plus dcm2niix, ALBUS, NOX/LUMOS training). Pure-Python steps such as ALBUS can also run on Windows for equivalence testing, but the published outputs come from workers.

## 3. Windows installation design
- **Installer:** MSIX or WiX MSI, per user, no admin. It bundles an embedded Python (conda-pack or a PyInstaller onedir) plus the WebView2 evergreen runtime check.
- **Config:** `%APPDATA%\PercivalExp\config.toml` (no secrets). Cache in `%LOCALAPPDATA%\PercivalExp`. Logs are rotating JSON lines, also shipped to the API.
- **Updates:** a signed channel (e.g. the MSIX App Installer feed). The app refuses to start against a server whose schema version is incompatible.
- **Uninstall:** removes the app and cache, never vault data. It offers an export of unsent drafts first.
- **Workers:** an OCI image (Docker/Apptainer for HPC) with digests recorded per run.
