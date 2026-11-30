# O. Scientific Equivalence and Validation Plan

"It launches" is never evidence of equivalence. Every criterion has a numeric pass rule fixed **before** testing.

## 1. Reference set
Synthetic phantoms (SYN001-006, phantom_v4 incl. PH6) plus, **only after approval**, a small set of pseudonymised real studies processed by the stable Mac app (`3466ecb`) as the reference.

## 2. Scientific checks
| Check | Method | Pass rule |
|---|---|---|
| NIfTI geometry | Compare affine, shape, voxel spacing, orientation codes (nibabel) | Exact, or float diff < 1e-5 mm |
| Voxel data | Hash; if different, max abs diff | Identical for dcm2niix with the same version |
| Segmentation integrity | Dice per label (SynthSeg/aseg) | Same build: identical. Otherwise Dice ≥ 0.98 per label and a documented review |
| Registration | Affine difference, landmark error | < 0.5 mm |
| ALBUS candidates | `candidates.nii.gz` hash, candidate count, core volumes, ranks | Identical given identical inputs |
| NOX features | 30 measurements per candidate | Identical (same inputs) or rel. diff < 1e-6 |
| LUMOS / PERCIVAL scores | Re-score with a frozen model | Max abs diff < 1e-6; rank order identical |
| Training reproducibility | Retrain v002 config on the migrated dataset version, same seed and folds | Fold AUC and test AUC within ±0.01; same model choice |
| Patient-level separation | Leakage checker over all versions | 0 overlaps |
| Ground truth integrity | Calls, marks, ratings, refmasks per reviewer/study vs `review/` files | 100 % row and hash match |

## 3. Data integrity
SHA-256 for every file, file counts and sizes, manifest reconciliation, a forced-interrupt test (kill during upload, then resume, then verify), and a duplicate import test.

## 4. Multi-user
Two clients annotating the same study (separate rows, no overwrite), lock lease expiry and recovery, reassignment, permission matrix (negative tests per role), PG failover/restart mid-transaction, concurrent dataset creation, two concurrent training jobs (separate namespaces).

## 5. Windows
Clean install on a managed image, dependency self-check, MRI viewer, worker round-trip, GPU detection (worker), restart/recovery with unsent drafts, upgrade, uninstall (vault untouched).

## 6. Sign-off
A validation report with all raw comparison tables, signed by the PI. Any failure blocks promotion.
