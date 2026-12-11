# About DEIDENTIFIED_FAILURE_ANALYSIS.csv

**Per-examination and per-lesion fates are NOT in the repository**, so this CSV is **aggregate only**:

- one row per configuration (P1 or BASE) × subset (all / without Study-027 / Study-027 only);
- every number is taken from a committed JSON or derived by subtraction;
- generator: `analysis/stage15_derive.py`.

**No per-exam rows were created**, and none were imputed from totals.

**Source needed for the per-exam table:**

- BASE: `final_m.py`'s `--out/per/<study>.json`, Mac-local, holding per-lesion fates and stages with study codes;
- P1: the arm-b cache of `p1_free_read_analysis.py`.

Exporting the study code, configuration, lesion number, fate and stage from those files (no MRI, no identifiers) would allow the preferred table.
