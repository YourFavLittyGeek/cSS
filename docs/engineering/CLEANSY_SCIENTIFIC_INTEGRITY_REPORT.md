# Cleansy - scientific integrity report

## Scope of what cleansy changed

Cleansy's own commits (`305a6fb`, `900cb99`, `80d6774`, this one) touch **no formula, threshold, weight, feature
definition, split, label or schema**. Files modified by those commits:

| File | Change | Scientific? |
|---|---|---|
| `app/percival_gui.py` | two unused local variables removed | No - values were never read |
| `uengine/wizard.py`, `uengine/storage_service.py` | unused exception names | No |
| `uengine/percival/split.py` | one comment (`# noqa:` -> `#`) on unreachable code | No - comment only |
| `scripts/css_qc.py` | unused `glob` import | No |
| `ruff.toml`, `docs/engineering/*` | new | No |

The merged `claude/simplify-core` (`17a2a3e`) is larger and was **not written in this session**. Its claims
(training cycle split with "trained models and hashes identical", legacy engines removed) are taken from its
commit messages and checked here only through the test comparison. They are **not verified** for real data.

## Scientific files inspected, not modified

`scripts/detect_css.py`, `albus_rules.py`, `albus_measure.py`, `css_common.py`, `percival/meta.py`, `nested.py`,
`analysis.py`, `intelligence.py`, `nox_extent_validation.py`, `split.py`, `cnn.py`, `lumos3d/*`,
`uengine/provenance.py`, `unified_score/uscore/decision.py`, `pipeline.py`.

## Missing-is-not-negative: silent exception handlers in result paths

| Location | What happens on failure | Assessment |
|---|---|---|
| `meta.py:726`, `meta.py:1049`, `nested.py:150`, `analysis.py:75` | a fold / bootstrap / ablation that cannot be fitted is left as NaN or skipped; only `FIT_ERRORS` are caught, other errors stop | **Correct** - documented in comments |
| `nox_extent_validation.py:126`, `intelligence.py:61` | fold fit `ValueError` -> prediction stays NaN | Correct; no comment says so (comment could be added; left untouched because the files are protected) |
| `meta.py:486` | LUMOS image fold `ValueError` -> stays NaN, masked by `_common` afterwards | Correct |
| `css_common.py:39` voxel size | unreadable header -> `None` ("cannot be read"), callers fall back to voxel tolerances | Correct |
| `uscore/decision.py:34` | if `infra_frac` cannot be parsed, both out-of-scope flags are skipped -> a candidate can be categorised as in scope | **S1 - FIXED.** Unreadable values now add the protective flag "scope check failed", so the candidate is categorised uncertain, never in scope by default. Only used by `tests/check_uscore_seeds.py`. Test test_cleansy_scope_flags. |
| `uengine/provenance.py:117` `module_constants` | a constant whose assignment cannot be evaluated is silently left out of the provenance record | **S2 - FIXED (0b235c1).** `module_constants` raises ProvenanceError naming any requested constant that is missing. |
| `uengine/storage_service.py:121` | disk usage unreadable -> 0 % free | Not scientific; TD3 |

| `app/percival_gui.py:480` missed-cSS marks | all marks of a study are read in one `try`; one bad row stops the loop and the remaining expert-marked positives are dropped | **S3 - FIXED (commit 'Read every missed-cSS mark ...').** Category C, done at the owner's instruction (2026-12-17: fix bugs, no silent failures). A bad row is now skipped and logged by its missed_id; later rows are read. Effect: studies whose missed-cSS file had an unreadable row can gain expert-marked positives at the next training. Test test_cleansy_missed_marks_rows fails on the old code. |
| `scripts/review_web.py` `load_final` | an unreadable final review record reads as "no final record" | **S4 - FIXED.** Final saves are journaled first (history kept); an unreadable final file is now moved to `<name>.unreadable_<time>` before the new one is written, so nothing is lost. |
| `scripts/review_web.py` `reviewers()` | unreadable `reviewers.json` becomes an empty list and is written back on the next add | **S5 - FIXED.** The damaged `reviewers.json` is kept as `reviewers.json.unreadable_<time>` before the new list is written. Test test_cleansy_review_records. |

Remaining ~55 silent handlers are in the app UI (`css_app.py` 31, `percival_gui.py` 10, `study_admin.py` 6, ...);
not yet reviewed one by one (TD2).

## Labels, provenance and patient separation

- No label, review record, Pensieve record or study identifier was modified. The tracked pseudonymised research CSVs
  (expert calls, missed marks, cohort manifests) were not touched by any cleansy commit.
- `split.py`, `grade_split.py`, `lockbox*.py`, `nested.py`: only one comment changed. Patient-level grouping (`g`
  arrays in every fold loop) untouched.
- Expert labels and AI predictions: no schema change.

## Regression comparison

Per-module test comparison against `ce3ed20` (CLEANSY_TEST_REPORT.md): no test fails on cleansy that passes at the
baseline. A numeric before/after comparison of detector and Percival outputs on fixed synthetic fixtures was **not
run** here: the detector needs FreeSurfer outputs and the training tests exceed 300 s in this container. This must
be run on the Mac before promotion (SYN001-006 demo project).

## Status

| Item | Status |
|---|---|
| ALBUS formula preserved | Verified for cleansy commits (no edits); not verified numerically |
| Percival scoring preserved | Verified for cleansy commits; simplify-core refactor of `train_cycle` **not verified** |
| NOX measurements preserved | Verified for cleansy commits |
| LUMOS behaviour preserved | Verified for cleansy commits (unused imports deliberately left) |
| Patient-level separation | No change made; not re-tested numerically |
| Expert labels | No change made |
| Missing-value semantics | Unchanged semantics; S1-S5 fixed |
| MRI processing | No change made |
