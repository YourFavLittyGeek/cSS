# Task C: Patient grouping and validation independence

No PHI was read or printed. The recovery manifest holds only salted hashes of pseudonymous patient UUIDs (`RECOVERY_INVENTORY.md` line 13), and these were counted, never displayed. The identity vault and `patients.json` were not accessed.

## C.1 Two identity sources

| Source | Used by | Exams | Distinct ids | Exams sharing an id |
|---|---|---|---|---|
| Recovery manifest `patient_key` (`reference_audit/117_review_recovery/manifest_117.csv`) | recovery audit, Phase A plan | 117 (99 keyed, 18 blank) | 99 | **0** (all 99 keyed exams have `n_exams_same_patient = 1`) |
| App identity registry, via `PG.IDS().patient(study)` (`reference_audit/tools/final_l.py`, gather) | L1, L6, `final_roc_points`, benchmark (`bench_run.py`) | 116 (Study-020 excluded) | **106** | at least 10 (116 − 106) |

**Exams with a blank recovery key** (18): Study-008, 038, 050, 061, 065, 073, 079, 103, 112, 116, 117, 120, 121, 122, 123, 124, 125 and 126.

- All 18 have partition "unknown"; the MRI of 6 is marked inaccessible.
- Together they hold 161 candidates, 5 accepted cSS calls and 7 active R1 marks.
- Study-121 and Study-122 are among the 26 marked exams.
- Study-020 has a key, so the benchmark's 116 exams = 98 keyed + 18 blank-key exams.

**Arithmetic consequence (an inference, not a verification).** Suppose the registry and the recovery key agree one-to-one on the 98 keyed exams. Then the 18 blank-key exams map to only 8 registry ids, meaning the registry treats several of them as repeat exams of the same patients. If they do not agree, the registry merges some keyed exams that the recovery audit calls distinct. **Either way, the two sources disagree about patient identity for at least 10 exams.** Which source is correct cannot be determined from the repository.

The registry's id per exam is **not committed**. The L6/ROC outputs report only totals (106 patients, 45 or 46 cSS patients), so I could not list which exams the registry assigns to each id.

## C.2 How folds are built (verified in code)

1. **Folds partition patient ids.** `uengine/percival/validation.py:40` `folds()` splits the *unique group ids* into k disjoint sets, and test indices are all rows of those ids. **By construction, a registry id cannot appear in two test folds, and no id is in both the training and test sides of a fold.** Patients with cSS are dealt first, to balance positives.
2. **A missing id refuses the run.** `meta.check_partitions` refuses rows with no patient and patients split across development and locked test. `final_l.py` skips exams with no id. `nested.py:115` asserts no patient leakage per outer fold.
3. **Folds differ by analysis.**
   - The benchmark uses frozen `folds_v1.json` (sha 782050580c83b99d). That file is **Mac-local, not committed**.
   - L6 and ROC build folds on the fly (`MT.folds`, seeds 100-104).
   - So the fold files themselves could not be inspected here.

## C.3 The "locked test" partition was not held out

- `manifest_117.csv` partition: development 85, **test 14**, unknown 18.
- `final_l.py` refuses only exams the lockbox gate blocks, and its docstring says "none are sealed today". The benchmark and L6 use all 116 exams, Study-020 apart.
- **The 14 exams labelled "test" are therefore inside the cross-validation**: development data, not an untouched test set.
- No independent held-out cohort is used anywhere in the reported results. (This is inferred from the exam counts. The partition flag per benchmark row was not exported.)

## C.4 Verification status

| Statement | Status |
|---|---|
| Folds are grouped by app registry id | **Verified in code** (constructive guarantee) |
| No registry id appears in two folds | **Verified by construction.** The frozen fold file was not inspected (not committed). |
| Registry ids represent unique, distinct patients | **Not verified.** Contradicted by the recovery keys for at least 10 exams. |
| Independent confirmation of no patient overlap between folds | **Not established** |
| A locked test cohort was held out | **No.** The test-labelled exams are in the CV. |

## C.5 Privacy-preserving verification procedure (requires owner authorisation)

This runs on the owner's Mac. Nothing leaves it except aggregate counts.

1. Generate a fresh random salt and keep it in memory only.
2. For each of the 117 exams, compute three salted hashes:
   - `h_vault = H(salt‖vault patient UUID)`, read from the identity vault, read-only;
   - `h_reg = H(salt‖registry id)`;
   - `h_rec = H(salt‖recovery key)`, where present.
3. Write the crosswalk (study code → three hashes) to a temporary file **outside the Git repository**, then delete it.
4. Return only these aggregates:
   - number of distinct `h_vault`, `h_reg` and `h_rec`;
   - number of exams where vault and registry disagree on "same patient as another exam";
   - for each frozen fold file and each L6 seed, the number of `h_vault` values whose exams fall in more than one test fold (expected 0);
   - the number of blank-key exams resolved by the vault.
5. Print no names, MRNs, accession numbers, dates of birth or exam dates.

**Until this is done, the paper may say:** "cross-validation folds were grouped by the application's pseudonymous patient identifier". It may **not** say that patient independence between folds was verified.
