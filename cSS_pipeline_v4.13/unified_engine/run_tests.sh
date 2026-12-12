#!/usr/bin/env bash
# All tests of the Unified Score engine (SYNTHETIC data only). Each stage runs once; full output in $LOG.
#   1 pinned production sources   2 static check   3 engine unit tests (unittest)
#   4-5 Stage 2 imaging: P1 index + geometry gate, P2 patches, P3 synthetic cohort (pinned sources, unit tests)
#   (the Stage-1 shadow engine, its app screen and the synthetic Image ML model were retired 2026-12-12)
# usage: bash unified_engine/run_tests.sh [LOG]      exit code = number of failing stages
set -u
E="$(cd "$(dirname "$0")" && pwd)"; R="$(dirname "$E")"; PY="${PY:-python3}"; LOG="${1:-$(mktemp -t uengine_tests)}"; : > "$LOG"; bad=0
stage() { echo "=== $1" | tee -a "$LOG"; shift; "$@" >> "$LOG" 2>&1; local rc=$?; tail -3 "$LOG" | sed 's/^/    /'; [ $rc -eq 0 ] || { bad=$((bad+1)); echo "    -> FAILED (exit $rc)"; }; }
stage "1 pinned production sources" "$PY" -c "import sys, json; sys.path.insert(0, '$E'); from uengine import provenance as pv; p = pv.verify_sources(); print(json.dumps(dict(ok=not p, problems=p))); sys.exit(1 if p else 0)"
stage "2 static check" "$PY" "$E/tools/static_check.py"
cd "$E/tests"
stage "3 engine tests" "$PY" -W error::ResourceWarning -m unittest -v test_engine_provenance test_schema test_math_preservation test_characteristics \
  test_patient_split test_funnel test_ml test_evaluation test_leakage test_synthetic
stage "4 Stage 2 imaging: pinned sources" "$PY" "$E/run_imaging.py" verify
stage "5 Stage 2 imaging tests (synthetic)" "$PY" -W error::ResourceWarning -m unittest -v test_imaging_geometry test_imaging_registration test_imaging_index test_imaging_patches \
  test_synthetic_cohort
echo "=== SUMMARY: $bad failing stage(s); log $LOG"; exit $bad
