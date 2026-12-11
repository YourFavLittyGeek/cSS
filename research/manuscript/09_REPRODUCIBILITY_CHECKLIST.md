# 09 — Reproducibility Checklist

| Item | Value / location | Status |
|---|---|---|
| Code revision | `claude/phase0-safety` @ `fec77fd` (examined); results in the paper were produced at `342ddbe` (benchmark), `db1f764` and earlier (FINAL JOB), and `d631e66` (free-read detector) | Cite each result's commit. Tag a release for the paper. |
| Detector identity | `scripts/detect_css.py` pinned hash `7077663d` (FINAL JOB); free-read runs used deployed detector `c2add886…` | Reconcile the two hashes in the supplement. |
| Ruleset | v4.18 (117 lists), v4.19+p1soft (new defaults) | Recorded per candidate row. |
| Environment | Python 3.11, conda env `css` (`environment.yml`); numpy/scipy/scikit-image/nibabel; pure-numpy models (no torch/sklearn in production) | Lock file needed (exact versions). |
| External tools | FreeSurfer 8.2.0 (recon-all `-no-v8`, SynthSeg, bbregister), dcm2niix | Version in each run manifest. |
| Detector parameters | 02 §7; env flags in `app/css_app.py:103-126` | Complete. |
| Model recipe | `frozen-v1` (`meta.py:860`) | Complete. |
| Folds | `folds_v1.json`, sha `782050580c83b99d`, 5 seeds | Mac-local file. Publish the hash, not the content. |
| Data | 117 exams (single site, IRB-restricted); counts only in `reference_audit/117_review_recovery/summary.json` | Not shareable. Synthetic phantoms are reproducible (`tests/`). |
| Reference reads | Hash-chained Phase A records (`reference_standard/workflow.py`) | Verify the chain at publication time. |
| Validation procedure | `scripts/bench_run.py` on a clone; `reference_audit/tools/p1_free_read_analysis.py`; `final_m.py` | Scripts committed. |
| Tests | `tests/run_isolated_suite.py` (synthetic only; last full run: 1,007 tests, 1 environmental failure) | Re-run on the release tag. |
| Randomness | Fixed seeds (bootstrap seed 20261203; fold seeds 0–4) | Complete. |
| Missing | A single content-addressed training-run record; a merged Pensieve schema; an exported rule catalogue | Gaps. |

## Reproduction steps (on the owner's machine, read-only on the live project)

1. Check out the release tag. Create the conda env from `environment.yml`.
2. Run the isolated suite: `python tests/run_isolated_suite.py`.
3. Clone the project. Run `scripts/bench_run.py` (prepare → gather → run) against `folds_v1.json`. Compare with `docs/training/BENCH_STEP_A_RESULTS.md`.
4. Run `reference_audit/tools/p1_free_read_analysis.py` on clones. Compare with `audit/free_read_results/*.json`.
5. Confirm that the live project's fingerprint is unchanged.

Per the HANDOVER rules: never run against the live project, and never touch ports 8765–8773, 8800 or 8830.
