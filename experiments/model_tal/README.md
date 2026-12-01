# Percival – Model TAL (isolated research experiment)

**This is a research experiment and is not part of Percival.** Nothing in `cSS_pipeline_v4.13/` imports it, and it
imports nothing from that directory. All data here is synthetic (Stage A). Evaluation on real MRI is **blocked** until
three things are in place: expert-reviewed MRI, candidate-level labels with provenance, and institutional authorization.

## Layout
| Dir | Content |
|---|---|
| `reports/` | 00 baseline and isolation, 01–07 scientific reports (start at `07_FINAL_ASSESSMENT.md`) |
| `synthetic_data/` | phantom generator (0.5 mm fine grid, block-averaged to anisotropic scanner grids) and dataset builder |
| `feature_engineering/` | five evidence groups, physical units, measurement status codes |
| `mathematical_core/` | `tal.py` (eta, f_i, interactions, missing/QC handling, calibration), `score.py` (one visible score) |
| `validation/` | metrics, patient-cluster bootstrap, nested patient-grouped CV |
| `models/` | experimental champion–challenger registry with gates and rollback |
| `benchmarks/` | `run_benchmarks.py` runs TAL-02 … TAL-09 |
| `results/` | data (+ provenance JSON with SHA-256), JSON results, figures, experimental registry |
| `tests/` | TAL-01 correctness tests |

## Reproduce
```bash
cd experiments
pip install numpy scipy scikit-learn pandas matplotlib pytest
python3 -m model_tal.synthetic_data.build            # ~4 min on 4 cores, deterministic seeds
python3 -m pytest -q model_tal/tests                 # TAL-01 (11 tests)
python3 -m model_tal.benchmarks.run_benchmarks       # TAL-02..09 (~25 min)
```

## Revision 1 (autonomous mathematical research)
Everything is in `revision_1/`; rev-0 files are untouched and still reproduce bit-exactly.
Start with `revision_1/reports/REVISION_1_FINAL_ASSESSMENT.md` (decision: **B. Revise**).
