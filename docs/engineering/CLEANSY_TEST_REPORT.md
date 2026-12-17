# Cleansy - test report

Updated after each cleanup group. Runner: `cSS_pipeline_v4.13/tests/run_isolated_suite.py <pattern>` (temporary HOME,
CSS_BASE and volumes root; refuses writes to the live project).

## Environment

- Linux container, running as **root**, Python 3 with pip-installed numpy, scipy, nibabel, pandas, scikit-learn,
  scikit-image, matplotlib. No FreeSurfer, no dcm2niix, no `/Volumes`, no conda `css` env.
- The suite is written for the user's Mac (`~/miniforge3/envs/css/bin/python`). Results here are a **comparison tool**,
  not a verdict on the code. Failures shared by baseline and cleansy are not counted as regressions.

## Baseline (`ce3ed20`) vs cleansy start (`17a2a3e`)

1. Whole suite in one process: stopped at 30 minutes on both trees (5 and 10 tests done). Not usable here.
2. Per module, 90 s each, cleansy: 45 pass, 59 fail, 12 time out. 42 of the failures were missing `scikit-image` (40)
   and `matplotlib` (2); both were then installed.
3. The 71 non-passing modules rerun with 300 s each, on both trees:

| Module result | Count |
|---|---|
| Pass on both | 6 |
| Fail on both | 55 |
| Time out on both (300 s) | 10 |
| Different between trees | **0** |

| Individual tests in those 71 modules | `ce3ed20` | cleansy |
|---|---|---|
| Tests run | 591 | 562 |
| ERROR + FAIL | 119 | 115 |
| Failing only on this tree | 4 | **0** |

- The 29 tests missing on cleansy tested code that `simplify-core` removed (with its tests).
- Baseline-only failures: `test_phase1b_transfer_service` (2), `test_final_master_delivery.test_3_staging_and_archival`,
  `test_study_workspace_manager...lifecycle` - all in the older storage system that `simplify-core` replaced.
- Typical shared failures: `IsADirectoryError` on temp folders, `.partial` leftovers, permission-based refusals that
  do not trigger for root. To be confirmed on the Mac.
- Modules that time out at 300 s on both (model training or long phantoms): test_albus_redetect, test_balanced_test_group,
  test_final_lumos, test_final_training, test_lumos_missed_marks, test_lumos_second_look, test_nox37_validation,
  test_p1_d2, test_p22, test_stage2_extent_outline.

## Rule for later groups

After each cleanup group: rerun every module the group's files touch, plus all 51 modules that pass here.
A group is accepted only if no test that passes at `17a2a3e` fails afterwards.
