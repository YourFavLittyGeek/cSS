# Percival - cerebral superficial siderosis (cSS) research platform

Version: `cSS_pipeline_v4.13/scripts/VERSION` (currently v5.26). Research software. **Not clinically validated and
not a diagnostic system**: every output is reviewed by a human reader.

## What it does

Percival finds candidate cSS on SWI MRI, measures them, and helps expert readers review and grade them. It keeps a
history of every run and every review decision.

| Component | Role | Main code (under `cSS_pipeline_v4.13/`) |
|---|---|---|
| ALBUS | mathematical detector: candidates, rules, score | `scripts/detect_css.py`, `scripts/albus_*.py` |
| NOX | measured characteristics of each candidate | `unified_engine/uengine/characteristics_component.py`, `scripts/css_features.py` |
| LUMOS | image-appearance models (off in the current frozen recipe) | `unified_engine/uengine/percival/lumos*`, `cnn.py` |
| PERCIVAL | final model, patient-level split, nested validation, sealed test (lockbox) | `unified_engine/uengine/percival/` |
| PENSIEVE | history, provenance, study archive | `unified_engine/uengine/pensieve*.py`, `provenance.py` |
| SHADOW | governed experiments, kept apart from production | `unified_engine/uengine/shadow_governed.py` |

Details: `docs/engineering/CLEANSY_ARCHITECTURE.md`. Methods: `cSS_pipeline_v4.13/PIPELINE.md`.

## Install and run (macOS)

- Environment: `conda env create -f cSS_pipeline_v4.13/environment.yml` (env `css`). FreeSurfer 8.x and `dcm2niix`
  are installed separately.
- Desktop app: build with `bash cSS_pipeline_v4.13/tools/build_percival_dev_app.sh <output folder>`, then follow
  `cSS_pipeline_v4.13/app/mac_percival/INSTALL.md`.
- Command-line pipeline: `cSS_pipeline_v4.13/RUNBOOK.md`.

## Tests

    cd cSS_pipeline_v4.13
    ~/miniforge3/envs/css/bin/python tests/run_isolated_suite.py [pattern]

The runner uses a temporary home, project and volumes folder and refuses to write to a live project. Do not run
tests against a real project. Optional lint (advisory): `ruff check .` in `cSS_pipeline_v4.13/`.

## Data handling

- Study codes only in code, logs and commits; patient names stay in the local identity vault.
- No MRI images are stored in this repository; test fixtures are synthetic.
- Research records under `cSS_pipeline_v4.13/reference_audit/`, `audit/`, `docs/` and `unified_score/` (expert calls,
  missed marks, cohort manifests) are pseudonymised: study codes and hashed patient keys, no names. They are provenance
  and must not be edited.
- A search of the Python code for network calls found only calls to 127.0.0.1 (the local app and reviewer).

## What is and is not validated

Validation status, cohorts and open questions are documented in `cSS_pipeline_v4.13/CLAUDE.md`,
`cSS_pipeline_v4.13/HANDOVER.md` and the audit reports under `cSS_pipeline_v4.13/docs/`. Final performance claims
depend on the sealed test cohort (lockbox); figures from development data are early-warning estimates only.

## Engineering documents

`docs/engineering/CLEANSY_*.md`: repository audit, changelog, test report, scientific integrity report, technical
debt, architecture and review status.
