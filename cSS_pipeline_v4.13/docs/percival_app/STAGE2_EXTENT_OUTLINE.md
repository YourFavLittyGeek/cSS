# Stage 2 — the full extent as the default learning outline (2026-11-30)

**User decision (2026-11-30):** "the newer outline after segmentation is much better - make it the default and start step 2."

## Two outlines
| Outline | What it is | Where it lives |
|---|---|---|
| **Ridge core** | The detector's candidate object: dark (z < -2) **and** top-20 % Sato ridge voxels. It carries the candidate number, the fingerprint and the expert calls. | `review/ID_candidates.nii.gz` (never changed) |
| **Full extent** | The core grown by 6-connected propagation through the detector's dark map (`work/ID_dark.nii.gz`), at most 5 mm. A voxel reachable from two cores goes to the nearer one. | `review/ID_candidates_extent.nii.gz` + `ID_extent.csv/json` (`uengine/imaging/refine.py`, version albus-extent/1.0) |

## Where each outline is used now
| Part | Outline | Since |
|---|---|---|
| Reviewer outline, 3-D view, thumbnails, volume shown | extent (core dotted inside) | Stage 1a, 2026-11-28 |
| Grading 0–4 (`score_css.py`) | accepted candidates grown 5 mm (the same rule) | before Stage 1 |
| **LUMOS** (image patch) | **extent by default**, core only when the extent is measurably worse (see below) | **Stage 2, this change** |
| NOX (30 measurements) | core. The 7 extent measures are tested for incremental value by the 37-measurement validation framework (NOX37_VALIDATION.md); they reach NOX only after a pass on real data + your named adoption | 2026-12-01 |
| SHADOW | core columns + extent measures (now available for every study a training cycle gathers) | Stage 2 makes the data complete |
| ALBUS | produces the core; its rules are unchanged | — |
| Expert-marked missed cSS (LUMOS / NOX) | the dark voxels inside the drawing, grown through the drawn area (unchanged) | 2026-11-28 |

## The LUMOS decision (every training cycle)
`uengine/percival/meta.py component_oof()`:
1. LUMOS is trained on the **core** patches and on the **extent** patches.
2. Both use the **same patient folds** and the same missed-mark decision.
3. The two are compared, paired, on the candidates that have both patches.
4. **The extent is used unless** its paired out-of-fold log loss is worse than the core's by more than one patient-bootstrap SE (`no_harm`), or LUMOS on the extent cannot be trained (fewer than 20 candidates with an extent patch). In those cases the core is kept.
5. Locked-test patients are never used. Nested CV repeats the same choice inside each outer fold (`nested.py`).

The decision and its numbers are recorded in the model:
- `intelligence.families.image.outline`: chosen, compared_on, log loss / AUC core vs extent, paired delta ± SE, decision text, rule;
- `component_config.LUMOS.outline`;
- `components.image_outline`.

The model scores new studies with the **same** outline. A candidate without an extent patch gets no LUMOS value under an extent model; it never silently falls back to its core patch. Models trained before Stage 2 load as `core`.

Shown in: Percival › Lumos › "Outline LUMOS learns on".

## Data (`app/percival_gui.py`)
- `_maps_ext(sid)` makes the extent when it is missing or stale (deterministic, derived). It then extracts one patch per candidate with the **same** extractor, frame and size as the core patch (`patches.extract_objects`).
- The gather cache is version 8 and includes `review/ID_extent.json` in its key. Rows carry `maps_ext` next to `maps`.
- An ineligible image is ineligible on both outlines.

## Cost
Each training cycle now trains LUMOS twice per fold (core + extent), and nested CV does the same, so training takes longer.

## Tests
`tests/test_stage2_extent_outline.py`, 8 tests:
- row swap; missed marks keep their own patch;
- save/load, with old models loading as core;
- extent chosen when better, core kept when the extent is measurably worse;
- too few extent patches → core; comparison switched off → core;
- `train_cycle` records the outline and scores with it, with no core fallback;
- real extraction on a synthetic study: one patch per candidate, extent larger than the core, the core list byte-identical.

## Not changed
The detector (`detect_css.py`), its rules and score_v4, `ID_candidates.nii.gz`, candidate ids and calls, NOX's approved feature set, PERCIVAL's meta-model rules, and the locked test.

## Follow-up (2026-12-01): NOX on the extent, through SHADOW
- Percival › Shadow Lab › "Full-extent measures" › **Propose as NOX hypotheses** registers one `nox_measurement` hypothesis per extent
  measure. The measures are extent_mm3, growth_ratio, thickness_mm, contrast_in_out, extent_slices, extent_mm and cap_frac. Core
  measures are left out because they duplicate NOX's own volume. A measure is skipped when it is already registered or when no eligible
  development candidate has a current extent.
- Registration only: each hypothesis still needs SHADOW discovery, PERCIVAL confirmation and a named approval. The approval creates a new
  NOX version, and rollback stays available.
- Fixed before it could matter: an approved `extent_*` measure used to be looked up in the candidate CSV, which does not have it, so NOX
  would have trained on an all-missing column. `gather()` now reads it from the study's current extent (`_extent_value`).

## Stage 3 (2026-12-01): grading by the extent vs the expert grades
- `score_css.py ID --outline extent --tag NAME` assigns sulci and gyri, counts lines and seeds the growth from each accepted candidate's
  **current** full extent. It stops when the extent is missing or stale, or when no tag is given. It writes only `ID_score_NAME.json`.
- Fix: a tagged (hypothetical) score no longer overwrites the reader's `ID_css_mask.nii.gz`. agreement.py reads that mask for Dice.
- `compare_outline_grades.py [--expert labels/expert_grades.csv]` scores every expert-graded, fully read study twice on the reader's own
  accepted candidates. The two runs use the tags `outline_core` and `outline_extent`; the extent is made when missing.
- It writes `results/outline_grade_comparison_{patients,summary,paired,skipped}.csv`:
  - agreement and quadratic kappa per outline (the compare_grades.py statistics);
  - the paired patient-bootstrap difference, extent − core;
  - the patients changed, and which outline is closer to the expert.
- Locked-test patients are left out unless `--include-test` is given. A study counts as locked test when labels/study_meta.csv gives
  split `test` or Percival's latest dataset manifest gives partition `test`. Choosing a grading rule on test patients would spend the
  test set. Studies with an unknown partition are counted.
- The 0–4 rule itself is NOT changed. Switching the default grading outline is your decision, after the comparison on your data.
- Tests: `tests/test_stage3_outline_grading.py` (6).

## Still open
- Run `compare_outline_grades.py` on the expert-graded cohort, then decide whether grading moves to the extent.
- Run the proposed extent hypotheses through discovery → confirmation → approval in Shadow Lab once enough labelled studies have an extent.
