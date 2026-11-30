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
| NOX (30 measurements) | core (detector columns + uScore x1/x2/x5). Extent measures reach NOX only through a confirmed SHADOW hypothesis + your approval (component registry; no silent feature-set change) | unchanged governance |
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

## Next (not built)
- **NOX on the extent:** register extent measures as SHADOW hypotheses (Shadow Lab). Confirmation + approval creates a new NOX version.
- **Stage 3:** compare grading by extent vs the expert grades.
