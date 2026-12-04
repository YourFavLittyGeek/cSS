# PERCIVAL P1 — first corrective changes (branch only, behind flags)

Branch `claude/percival-p1` (from e4d10bc), worktree `~/Projects/cSS-p1`. Not pushed. Production (`~/percival_code_only`, 0722a2c),
`~/Projects/cSS-p0` and `~/Projects/cSS-unified-score-ml` were not touched.

**Data status.** All 117 exams are development data; nothing here is a validation claim. The reference used below is the
expert's missed-cSS marks: incidental, candidate-anchored, drawn by one reader (R1, who also set the detector thresholds). They are a
floor, not a reference standard. Missing is never counted as negative.

**Live project.** Read-only throughout. Every detector run was on an APFS clone outside the project. `review/` and `work/` were
fingerprinted before and after every run (size + mtime per detector run; sha256 of all 5,349 files around each analysis): 0 changes.

**Arm-B cache** (MRI-derived volumes, local disk only, not synced): `~/PERCIVAL_P1_RUNS/armB_cache` (26 exams). It is to be deleted
once these results are committed (see "Clean-up" below).

---

## WP1 — Free-read mode (Phase A) in the reviewer

| | |
|---|---|
| Files | `scripts/free_read_web.py` (new), `scripts/free_read.html` (new), `reference_audit/reference_standard/schema.py`, `reference_audit/reference_standard/workflow.py`, `tests/test_free_read.py` (new), `tests/test_reference_standard.py` |
| Flag | Separate opt-in server (`python scripts/free_read_web.py --base … --reader R2 --reader-list … [--plan …]`, default port 8850; ports 8765–8773, 8800, 8830, 8831 are refused). The normal reviewer is unchanged. |
| Rollback | Do not start the server; or `git revert 7ae97ef`. |
| Commit | 7ae97ef |

**What it does**
- A whitelist server, separate from `review_web.py`. It can only open `data/<ID>_swi.nii` and `work/<ID>_{flair,t1,t2}_swispace.nii.gz`, plus its own store `percival/reference_standard/`, the Mac-local reader list and the plan. Every other route answers 404.
- No ALBUS candidates, extents, scores, Percival output, earlier calls or marks, radiologist grades or corrected outlines are opened, so none of them can be sent.
- The reader marks lesions (point / box / pen) in the canonical grid used by the existing marks. They grade each hemisphere 0/1/2 or non-assessable (with a reason) and sign the attestation per hemisphere.
- Records are written through `workflow.submit` and validated by `schema.validate` (checklist 2 adds three conditions: extent, Percival output, earlier calls/marks hidden).
- The reader never sees why an exam was selected. The tier stays in the Mac-local plan; A1 exams are simply not listed for R1.

**Rules enforced**
- Grade > 0 needs a localised lesion in that hemisphere; grade 0 with a lesion is refused; both hemispheres need a state and an attestation.
- Every aid is recorded as hidden.
- The washout is computed from the existence and modification time of the reader's earlier review files; those files are never opened. A Phase A read before `MIN_WASHOUT_DAYS` (28, a project heuristic) is accepted but labelled `independent_memory_caveat`. The flag is not shown to the reader.
- Phase A after the same reader's Phase B is refused.
- A1 exams refuse an R1 Phase A (prior read, or the threshold reader): R2 is required. The flag is set by the server from the plan; a value sent by the browser is ignored, and `workflow.submit --plan` overrides a forged flag.

**Tests** (isolated): `test_free_read.py` 12/12, `test_reference_standard.py` 9/9.
- Adversarial test: a temporary project is filled with sentinels in candidates, extents, scores, calls, marks, finals, grades, outlines and Percival output.
  - Every free-read route and every `review_web.py` route is requested, plus traversal attempts and query variants.
  - No response contains a sentinel, every non-free-read route answers 404, and the server opened no file outside its whitelist (patched `open` / `nib.load`).
- Also tested: A1 hidden and refused for R1 (prior read / threshold reader), accepted for R2; washout flag; Phase B-before-A refused; six grade/mark inconsistencies refused; invalid geometry refused; marks rasterise in the existing canonical grid; HTML calls only `/api/fr/`.

**Not done.** A real-browser walk-through (Playwright) was not run.

---

## WP2 — D1, D2 and D5 (built, not deployed)

| | |
|---|---|
| Files | `app/css_app.py` (D1), `unified_engine/uengine/percival/meta.py` and `app/percival_gui.py` (D2), `scripts/detect_css.py` (D5; this file also carries the WP3 switch, see WP3), `scripts/albus_rules.py`, `reference_audit/tools/p1_clone_runs.py` (new), `tests/test_p1_d2.py` (new), `tests/test_p1_detector.py` (new), `tests/test_albus_rules.py` (detector pin) |
| Flags | D1: setting `d1_conf_off` (default False). D2: `CSS_PERCIVAL_D2=1` (default off). D5: `CSS_E12_INPUTS=1` (default off). |
| Rollback | Flags off (default), or `git revert` of the WP2 commit. |

**D1.**
- `pipe_env(SET)`: with `d1_conf_off: true` the app passes `CSS_CONF="0"`, so E30 never excludes. With the setting absent, `PIPE_ENV` is unchanged (CSS_CONF="1").
- `confidence_pct` is still recorded whenever `review/confidence_model.json` exists. On this project no confidence model exists, so CSS_CONF is currently inert (0 E30 rows in 26/26 clone runs with CSS_CONF=0 and with CSS_CONF=1).

**D2** (CSS_PERCIVAL_D2=1).
- `train_cycle` drops the locked-test (internal-validation) rows and marks before anything else reads them; only the partition marker is looked at.
- `evaluate_test` / `evaluate_marks` are not called. The model's `test` block reads "not evaluated (D2)", and `internal_check` reports development-only cross-validated metrics (nested when recorded, else single-level, labelled optimistic): "NOT independent; no validation claim".
- Lockbox rows are still refused by `assert_no_lockbox`.
- Stored models keep their test block. `meta.test_block()` returns it read-only, labelled "historical, not independent"; the Model registry view shows that label only with D2 on.
- With D2 on, `acceptance()` cannot pass, because there is no independent cohort: no promotion path.

**D5** (CSS_E12_INPUTS=1).
- Two columns are appended last in `candidates.csv` and `excluded.csv`: `e12_first_pass_mm3` (largest first-pass object volume among the object's voxels) and `e12_band` (= first-pass volume > 3000 mm³).
- The manifest records `detector_version = v4.18.1-p1d5`.
- `rule_version` (RULESET v4.18) is not changed, because no rule changed. Bumping it would change every kept row; this is a decision item.

**Tests** (isolated): `test_p1_d2.py` 4/4, `test_p1_detector.py` 4/4 (PH3 phantom).
- D2: test rows are poisoned objects that fail on any read except the partition marker; `evaluate_test` is patched to fail.
- E30 fires with CSS_CONF=1 and a lopo_min model whose cut excludes everything, and never fires with CSS_CONF=0, while `confidence_pct` is still recorded.
- D5 columns are appended, production columns are identical, and albus_rules reproduces every first match with E12 recomputed.
- Flags off: byte-identical.
- `test_albus_rules.py` pin: updated to the new detector sha after the clone proof below (the test exists to force that re-check).

**Parity on the marked exams, from fresh clones** (`p1_clone_runs.py`; `audit/p1_results/p1_parity.json`)

Production detector A = scripts extracted from 0722a2c (sha c15b29f69af7af29), on the same clone as the branch runs.

| Check | Result |
|---|---|
| Exams | 26 of 26 marked exams (24 from the project, Study-121/122 from the sha256-verified Pensieve copy) |
| Branch, every new flag off, vs production | byte-identical in 26/26: `candidates.csv`, `excluded.csv`, both label volumes, `dropped.csv` |
| Final re-check after the last detector edit (branch sha 16610136dea7382e) | byte-identical in 26/26 |
| D1 (CSS_CONF=0) vs production | byte-identical in 26/26; 0 E30 rows (no confidence model on this project) |
| D5: production columns and label volumes | identical in 26/26; 2 columns appended |
| D5: rule parity with E12 recomputed | 2,000 / 2,000 rows (1,836 + 164); **9 of 9 E12 rows recomputed, 0 by reason text**; e12_band consistent with the volume in 2,000 / 2,000 |
| Live files | unchanged after every run |

Side finding (not a P1 effect), production on the clone vs the live lists:
- label volumes byte-identical in 26/26;
- the live `candidates.csv` carries the reviewer's columns (`near_ich`, `reviewed`, `accept`);
- in 4 exams some numbers differ only in text form (`-3.00` vs `-3.0` in `piece_*`), consistent with the reviewer re-writing the file;
- in 3 exams the recorded FLAIR feature values differ (in both lists). This is probably because the cloned files get new
  modification times and the detector's stale-FLAIR check reads modification times. Objects, rules and order are the same.

---

## WP3 — Rule penalties instead of deletions (simulation first)

| | |
|---|---|
| Files | `scripts/detect_css.py` (switch, in the WP2 commit because both edit this file and partial staging is not allowed), `scripts/albus_rules.py` (`MARGIN_SPEC`, `margins`, `rule_flags`, `SOFT_HARD`), `reference_audit/tools/p1_analysis.py` (new), `tests/test_p1_analysis.py` (new) |
| Flags | `CSS_SOFT_RULES=1` (default off); ordering option `CSS_SOFT_RULES_ORDER=1` (default off, needs CSS_SOFT_RULES) |
| Rollback | Flags off; `git revert` |
| Result | `audit/p1_results/soft_rule_budget_simulation.json` |

**What it does**
- Objects firing a hard rule anywhere in the order stay excluded, with production's first-match reason. The hard set is E1 and E16; generation gates G0/G4 and the registration stop are not exclusion rules and are unchanged.
- Every other object stays in the list with:
  - `rule_flags` (every rule that fires, in production order);
  - `soft_rule_first` (the rule production would have applied);
  - 36 margin columns `rm_<rule>_<input>`: signed distance to each threshold in the input's units (> 0 = on the firing side).
- The ordering option puts flagged objects below unflagged ones; nothing is hidden. The detector checks its own cascade against albus_rules in soft mode: 0 mismatches in 26 exams.
- The live candidate lists were not changed.
- On the D-recommended "reviewer ordering option": implemented as the detector's ranking (cand_id = rank, which the reviewer lists in order). The reviewer UI was not changed. Decision item.

**Simulation** (arm-B cache, 26 exams, 88 active marks, 50 lesions; study-clustered bootstrap 95 % CI):
- (a) production order = objects production shows, by score;
- (b) soft-rule order = unflagged then flagged, by score (hard-rule and gate-dropped objects not listed);
- (b+g) = (b) then the gate-dropped objects (the "below budget" list).

| K / study | Lesions (a) | Lesions (b) | Gain (b − a) [CI as share of 50] | Lesions (b+g) | Marks (a) / (b) / (b+g) of 88 | Extra objects reviewed, (b) | Extra / study [CI] |
|---|---|---|---|---|---|---|---|
| 10 | 14 (28 %) [0.15–0.42] | 15 [0.16–0.45] | +1 [0.00–0.07] | 15 | 26 / 27 / 27 | 69 | 2.7 [1.3–4.0] |
| 20 | 17 [0.18–0.50] | 19 [0.22–0.56] | +2 [0.00–0.11] | 19 | 33 / 37 / 37 | 214 | 8.2 [5.3–11.1] |
| 30 | 17 | 20 [0.22–0.59] | +3 [0.00–0.12] | 20 | 33 / 38 / 38 | 400 | 15.4 [11.1–19.5] |
| 50 | 18 [0.21–0.52] | 24 [0.32–0.66] | +6 [0.04–0.22] | 25 | 34 / 49 / 51 | 762 | 29.3 [22.3–35.7] |
| 100 | 18 [0.21–0.52] | 25 [0.32–0.68] | +7 [0.06–0.24] | 30 | 34 / 50 / 62 | 1,178 | 45.3 [36.6–53.6] |

Reading.
- Production never shows more than 18 of 50 lesions, whatever the budget.
- With soft rules, the gain is small at K ≤ 30 (+1 to +3 lesions, CIs including 0). It reaches +6 lesions at K = 50 for about 29 extra objects per study.
- The extra objects were never read by the expert: they are workload, not false positives.
- No lesion reached by soft rules sits outside K = 100 (25 = all lesions any soft-rule object touches).

---

## WP4 — Lesion-level counting and the adjudication queue

| | |
|---|---|
| Files | `reference_audit/tools/p1_analysis.py` (`group_lesions`, `lesions`, `adjudication`), `tests/test_p1_analysis.py` |
| Flag | none (read-only analysis) |
| Result | `audit/p1_results/lesion_level_v1.json`; Mac-local `~/PERCIVAL_P1_RUNS/adjudication/adjudication_list.csv` |

Grouping:
- Two marks belong to one lesion when they match the same arm-B object (MATCH_RULE), or when their footprints touch after one dilation in the same sulcal territory (Destrieux label of the nearest cortex within 3 mm; Desikan–Killiany when no Destrieux map exists).
- The grouping is transitive.
- A lesion takes the best class of its marks.

| Five-class | Marks (88) | Lesions (50) |
|---|---|---|
| shown_core | 34 | 18 |
| generated_extent_incomplete | 6 | 3 |
| rule_only | 15 | 7 |
| gate_only | 10 | 4 |
| not_generated | 23 | 18 |

Lesion sizes: 31 lesions with 1 mark, 10 with 2, 4 with 3, 3 with 4, 1 with 6, 1 with 7.

Rule/gate attribution at lesion level:
- **rule_only lesions (7)**, by P0 rules: E15; E15 with E17/E6; E3 with E15; E5; E25; E1; E17 with E25.
  With E12 now known, the rules firing on the matched arm-B objects include E12 in 3 of the 7 lesions. In every one of those 3 an earlier rule (E3 or E15) fires too, so E12 is never the only reason.
- **gate_only lesions (4)**: all G1_volume. At mark level: G1_volume 6, G3_elongation 4.

**Adjudication list (Mac-local, no relabelling).**
- 2 conflicts: both are the Study-029 marks (missed_id 1 and 4) that overlap shown candidate 18, which a reader called Microbleed.
- No other mark/call conflict was found: a missed-cSS mark overlapping a shown candidate whose call is not cSS.
- Reader files are not named in the list.

---

## WP5 — Why 23 marks were never generated (read-only)

| | |
|---|---|
| Files | `reference_audit/tools/p1_analysis.py` (`stages`), `tests/test_p1_analysis.py` |
| Flag | none; no detector change |
| Result | `audit/p1_results/not_generated_stages.json` |

Method:
- Bits of `work/<ID>_gen.nii.gz` are read in the mark footprint dilated once (the matching neighbourhood).
- First failing stage, in generation order: zone → z < −2 → ridge > weak percentile → strong seed in the weak component → kept.
- The live generation record matches the P1 clone run in 12/12 exams.
- `why_missed.py` was read for the bit definitions. It reads the W1 audit packet, which is not part of this cohort, so its stage logic was re-implemented here on the marks.

| First failing stage | Marks (23) | Lesions with ≥ 1 never-generated mark (19) |
|---|---|---|
| Outside the search zone | 9 (7 in WM / deep-nucleus label, 2 beyond the pial band; distance to the zone median 2.5 mm, range 0.9–3.9) | 7 |
| Not dark enough (no zone voxel with z < −2) | 6 | 5 |
| No ridge (no dark zone voxel above the weak percentile) | 5 | 4 |
| Weak component without a strong seed (hysteresis) | 3 | 3 |
| Seed kept, dropped by G0/G4 | 0 | 0 |

(18 lesions are entirely not generated; one more lesion has a never-generated mark alongside a better-classed mark.)

Strata (marks):

| Stratum | Value | Marks | Stages |
|---|---|---|---|
| Slice thickness | thin (≤ 1.5 mm) | 5 | 4 not dark, 1 outside zone |
| | medium | 6 | 4 outside zone, 1 not dark, 1 hysteresis |
| | thick (> 2.5 mm) | 12 | **5/5 "no ridge" marks**, 4 outside zone, 2 hysteresis, 1 not dark |
| Pial orientation | parallel to the slice plane (cos² ≥ 0.75) | 1 | not dark |
| | oblique / perpendicular | 22 | |
| Lobe | parietal | 10 | 7 outside zone, 3 no ridge |
| | frontal | 11 | 5 not dark, 3 hysteresis, 2 no ridge, 1 outside zone |
| | temporal | 2 | |
| Mark type | pen | 19 | |
| | box | 4 | |

Limit: z and ridge values are not stored per voxel, so only the bits are available. A numeric z or percentile per mark would need a detector change, and none was made.

**Recommendation on G.1** (to test, not to adopt):
- (1) The largest single stage is "outside the zone": WM-labelled voxels within ~4 mm of the pial surface, mostly parietal. A zone tolerance into WM labels (or the surface-oriented seed of G.1, which follows the pial surface rather than the labels) is the first candidate. It must be run as a counterfactual arm on clones with the extra-object cost reported, as in WP3.
- (2) All "no ridge" marks are on thick slices: G.1's through-plane / surface seed addresses exactly this.
- (3) Finding 1 (sheets parallel to the slice plane) is not supported here (1 of 23).
- No G.1 change is justified by these 23 marks alone.

---

## WP6 — NOX measurement registry v1

| | |
|---|---|
| Files | `unified_engine/uengine/percival/registry_measurements.py` (new), `reference_audit/tools/registry_icc.py` (new), `tests/test_registry_measurements.py` (new) |
| Flag | recorded only; nothing uses it |
| Rollback | `git revert` |
| Result | `audit/p1_results/registry_v1_icc.json` |

Registry:
- 21 entries, 16 computable, each with id, version, formula, source maps, unit, category, acquisition dependence, reliability rule, implementation reference and test.
- `attenuation_A` = 1 − I_obj/I_ref and `cos2_b0_apparent` (pial normal · world z) are labelled **apparent**.
- Tram, FLAIR CSF z, phase polarity, pial area / geodesic length and rule margins are registered but not perturbable here (surface route, FLAIR, phase, detector rows).

Reproducibility:
- 24 development exams, 236 production-shown objects (≤ 20 per exam), on clones.
- 11 conditions: baseline; registration ±1 mm on x, y, z (labels, pial distance, mask, vessel map and label-derived references moved together); noise 0.5 shell SD (2 seeds); segmentation threshold ±0.25 z (object re-segmented around the mask).
- ICC(2,1), absolute agreement, with study-clustered bootstrap CIs.
- No labels, no training, no outcome-based selection.

| Measurement | ICC(2,1) [95 % CI] |
|---|---|
| darkness_p10 | 0.94 [0.92–0.96] |
| edge_contrast | 0.94 [0.92–0.96] |
| darkness_median | 0.93 [0.90–0.95] |
| venous_wm_reach* | 0.93 [0.86–0.97] |
| tube_ratio | 0.89 [0.84–0.92] |
| attenuation_A (apparent) | 0.87 [0.82–0.91] |
| venous_x1 | 0.83 [0.77–0.88] |
| skull_proximity* | 0.74 [0.65–0.83] |
| cos2_b0_apparent | 0.72 [0.65–0.79] (180 objects with a coherent normal) |
| extracerebral_x5 | 0.68 [0.55–0.81] |
| bank_share | 0.59 [0.51–0.65] |
| pial_distance | 0.52 [0.42–0.60] |
| x2_core_contrast | **0.19 [0.09–0.22]** |
| skullbase_share | 0.97 [0.93–0.99] |
| midline_distance | 1.00 [1.00–1.00] |
| relative_height | 1.00 [1.00–1.00] |

\* Registry re-implementations, **not** the detector's `vessel_wm_mm` / `skull_frac` (those are computed inside `detect_css.py` and cannot be re-run under perturbation without a detector change).

Duplicates (higher ICC chosen; reproducibility only):
- darkness: darkness_p10 (0.94) over darkness_median (0.93; CIs overlap) and x2 (0.19 — noise-sensitive: the decomposed core changes with added noise);
- venous: venous_wm_reach (0.93) over x1 (0.83; CIs touch);
- extracerebral: skull_proximity (0.74) over x5 (0.68; CIs overlap).

Pial distance and bank share are the registration-sensitive measurements (median change about 0.5 SD per 1 mm shift along z).

Correction made during the run (reported, not hidden):
- In the first run, the threshold perturbation shifted the whole image. That is a no-op for every shell-relative measurement.
- The midline and height references did not move with the registration shift, so those ICCs were trivially 1.0.
- Both were fixed and the run repeated. The first output is kept Mac-local as `registry_v1_icc_FIRST_RUN_threshold_noop.json` and is not used.
- Midline distance, relative height and skull-base share remain near 1 because a 1 mm shift is small against their scale.

---

## Tests

- Focused, isolated (`tests/run_isolated_suite.py`), all passing:
  - test_free_read 12, test_reference_standard 9, test_p1_d2 4, test_p1_detector 4, test_p1_analysis 5, test_registry_measurements 24;
  - also test_albus_rules (with the new pin), test_lockbox 6, test_balanced_test_group 3.
- Full suite (one run, isolated, at the end): **829 tests, 3 failures, 0 errors**; 0 writes refused; no live file changed.
  - The 3 failures are `test_albus_redetect` (2) and `test_ridge3p` (1).
  - All three are hash pins on `detect_css.py`: `uengine/provenance.py DETECTOR_SHA256`, `scripts/albus_measure.py PINNED`, `scripts/detect_css_ridge3p.py PINNED`.
  - They fail only because the P1 detector differs from the pinned 0722a2c file. On production 0722a2c they pass (the detector there is the pinned one).
  - The in-memory patch anchors of both tools were checked against the new detector: each is found exactly once (3/3 and 5/5).
  - The pins were **not** updated: `provenance.py` is the app's integrity record of the production detector, so changing it is a merge decision (item 9).

## Blocked / not done

- The reviewer UI ordering option was not built into `review_web.html` (done as the detector ranking).
- No browser walk-through of the free-read page.
- Numeric z / ridge percentile per never-generated mark: not stored, so not reported.
- Detector `vessel_wm_mm` / `skull_frac` / `tram` under perturbation: not possible without a detector change.
- `p1_clone_runs.py` has no unit test of its own (it is an audit runner, exercised on the 26 real clones).

## Decisions needed before merge (answered: see "Owner decisions applied" below)

1. D5 version: keep `rule_version` = v4.18 and record `detector_version` in the manifest (as built), or bump RULESET (changes every kept row)?
2. D1: switch `d1_conf_off` on in the app? (No effect today: there is no confidence model.)
3. D2: switch `CSS_PERCIVAL_D2` on? This ends locked-test evaluation inside training cycles; independent evaluation then needs the sealed lockbox (new patients).
4. WP3: is a soft-rule list worth about 29 extra objects per study at K = 50 for +6 of 50 lesions (CI 4–22 % of lesions)? If yes: hard set E1 + E16 only, or add E22 (blueprint G.2 "possibly")? And should ordering live in the detector ranking (as built) or in the reviewer?
5. WP4: adjudicate the two Study-029 marks against the Microbleed call (Mac-local list). No relabelling has been done.
6. WP5/G.1: run the WM-label zone tolerance and the surface seed as counterfactual arms on clones before any detector change?
7. WP6: accept the representatives (darkness_p10, venous_wm_reach, skull_proximity), or require the detector's own `vessel_wm_mm` / `skull_frac` (needs a recorded-only detector change to be perturbable)? Drop x2 from v1 (ICC 0.19)?
8. Free-read: start Phase A with R2 on the 35 A1 exams (plan already Mac-local)?
9. At merge, move the production detector pins (`uengine/provenance.py DETECTOR_SHA256`, `scripts/albus_measure.py`, `scripts/detect_css_ridge3p.py`) to the P1 detector sha 16610136dea7382e…? Until then, ALBUS re-detection and the ridge3p runner refuse the branch detector (by design).

## Clean-up

- `~/PERCIVAL_P1_RUNS/armB_cache` (MRI-derived) and `~/PERCIVAL_P1_RUNS/clones/_snap` (production and branch lists of the clones) are to be deleted after this commit, as instructed. See the final message for the deletion status.
- `~/PERCIVAL_P1_RUNS/p1_scratch` holds sha256-checked copies of Study-121/122 label maps from the Pensieve drive; it goes with the cache.

## Owner decisions applied (merge preparation, 2026-12-03)

Full list of changed files, defaults and rollbacks: `audit/PERCIVAL_MERGE_CHECKLIST.md`. Verification data: `audit/p1_results/p1_merge_verify.json`.

### What was decided and applied

1. **D5.** With `CSS_E12_INPUTS=1`:
   - shown rows get `rule_version` **v4.19**, and the manifest `detector_version` is v4.19;
   - excluded rows keep their rule ids and versions;
   - lists already written as v4.18 are still read as v4.18 (`albus_rules.READABLE_RULESETS`);
   - no exam was re-run.
2. **D1.** `CSS_CONF="0"` is now the default in the app's `PIPE_ENV`.
3. **D2.** On by default (`CSS_PERCIVAL_D2=0` switches it off).
   - A training cycle never evaluates on the test partition.
   - A stored test block is labelled "historical, not independent".
   - The LUMOS second-look gate is still recorded. With no held-out check it reads "not ready".
   - Four older tests that exercise the test-partition evaluation now run explicitly with D2 off, as the rollback path.
4. **Soft rules, ordering only,** are on by default (`CSS_SOFT_RULES=1`, `CSS_SOFT_RULES_ORDER=1`).
   - Only the hard set removes objects: E1, E16, the generation gates and a registration failure.
   - Flagged objects are listed below unflagged ones.
   - Reviewer screen:
     - flagged objects carry a flag mark, and the tooltip names the rule production would have applied;
     - objects ranked above the display budget (K = 50) are hidden behind one "Show N below budget" button;
     - the Candidates tab has a Priority column;
     - nothing is shown in a blind or validation read.
   - The budget applies only to lists made with soft rules. The 117 existing lists display as before; the only visible change is the new Priority column showing "—".
   - Test: `tests/test_review_priority.py`.
5. **E22 stays soft.** On the 26 marked exams, with the new defaults:
   - (a) 1 marked lesion would be removed by an E22 hard rule (Study-075, lesion 8, rule_only);
   - (b) 58 objects would be removed (2.23 per exam);
   - E22 was never the first rule to match (0 objects).
   - The owner's condition for a hard rule was (a) = 0 and (b) ≥ 1 per exam. (a) is not 0, so **E22 stays soft**.
6. **Registry v1.1.**
   - Accepted: darkness_p10 (ICC 0.94), venous_wm_reach (0.93), skull_proximity (0.74).
   - x2_core_contrast is dropped (ICC 0.19; no longer computed).
   - pial_distance (0.52) and bank_share (0.59) are flagged **registration-sensitive**.
   - **Note: the E5, E7 and E15 thresholds (0.3–0.5 mm on pial distance) lie within registration error.** Their decisions near the threshold are not reproducible.
7. **Zone tolerance and surface seed.** Plan only, with no detector change: `audit/PERCIVAL_P2_GENERATION_EXPERIMENTS_PLAN.md`.
8. **Hash pins moved to the new detector:**
   - files: `uengine/provenance.py` (`DETECTOR_SHA256` + `DETECTOR_PIN_HISTORY`), `scripts/albus_measure.py`, `scripts/detect_css_ridge3p.py`, and the test pin in `tests/test_albus_rules.py`;
   - old hash `c15b29f69af7af29aae408810ad859f5ba900b7c85ce9ffb7b2970685aee73bf` (production 0722a2c);
   - new hash `c2add88672b209783012974a764f52b04768f9cc287a29f2c395cd5b9d58cab1`;
   - reason: "D5 additive columns + v4.19 + soft-rule ordering; parity-verified".
9. **Deleted:** `~/PERCIVAL_P0_RUNS/reconcile_clones/` (two small production-work folders; deletion confirmed).
10. **Study-029, candidate 18:** "pending owner review" in the Mac-local adjudication list. It no longer blocks the merge.

### Verification (fresh clones, 26 marked exams; `reference_audit/tools/p1_merge_verify.py`)

- **Every new flag off:** byte-identical to production 0722a2c on **26/26** exams. Compared: candidates and excluded CSVs, both label volumes, and the dropped list.
- **New defaults:**
  - 0 marked lesions lost;
  - 18 of 18 production-shown lesions still shown;
  - 7 lesions added (6 of the 7 rule_only lesions and 1 extent-incomplete lesion), 6 of them within K = 50, all through flagged objects;
  - 532 of 532 production objects present with identical voxels;
  - list length 20.5 → 66.5 objects per exam (1,196 flagged, 482 below budget);
  - soft-rule parity mismatches: 0.
- Study-121 and Study-122 were read from Pensieve, sha256-verified.
- The live review/ and work/ were unchanged before and after every run and overall.
- Limits:
  - the marks are one reader's incidental floors, not a reference standard;
  - development data only; no validation claim.

### Merge review follow-up (extents, D2 acceptance)

**Extent effect of soft rules** (`reference_audit/tools/p1_extent_verify.py`; fresh clones, 26 exams; refine albus-extent/1.1 run on the outputs of (a) production flags and (b) the new defaults):
- Excluded objects are growth barriers. Under soft rules most of them become competing candidates: barrier voxels fall from 981,432 to 80,785.
- 532 production objects compared:
  - extent Dice median 1.00, 5th percentile 0.74, minimum 0.45;
  - 318 identical; 102 below 0.95; 42 below 0.80;
  - volume change: 187 smaller (as low as −71 %), 26 larger (up to +24 %); total −5.6 %.
- No marked lesion changes class because of extents.
- **Material:** stated in the checklist under "User-visible changes".

**Acceptance under D2.** When the test block is `not_evaluated`, `meta.acceptance` gives "D2: no independent test evaluation in training cycles; acceptance needs a sealed lockbox evaluation or a recorded owner override". It no longer says "too few test candidates".
- Every new model is therefore registered as experimental.
- Activation needs an explicit override with a reason.
- Test: `test_p1_d2.test_acceptance_reason_under_d2`.

### Extents: albus-extent/1.2 (soft rules stay ordering-only)

Under 1.1, 102 of 532 production objects changed outline with soft rules on. Soft rules must be ordering-only, so `refine.py` 1.2 makes flagged objects barriers for the non-flagged ones; each flagged object then grows its own outline, walled by the non-flagged cores and outlines and the excluded objects.

Focused tests: `tests/test_extent_v12.py` (6):
- non-flagged outlines are identical with or without flagged objects;
- byte-identical to 1.1 when there are no flagged objects (golden hashes from the 1.1 code);
- a flagged object never takes a production voxel;
- `run()` and `current()` handle the flags.

Re-run on fresh clones:
- 26 of 26 exams: 532 of 532 production objects have Dice 1.0 and identical volume (24 exams on 2026-12-03; Study-121/122 from the
  sha256-verified Pensieve copy on 2026-12-04, after the merge, same tool and code).
- 1,196 flagged outlines (17 core-only), with 0 voxels of overlap with production outlines.
- 0 lesion class changes.

### Full isolated suite (final code)

- 840 tests: 0 failures, 0 errors, 0 skipped.
- Isolation PASS: 0 live files changed.
- The 3 detector-pin failures from the earlier P1 run now pass.

### Known issue, not caused by P1

`uengine.provenance.verify_sources()` reports that `scripts/css_common.py` and `scripts/train_ranker.py` differ from their pins. The files are byte-identical to production 0722a2c, so this already exists in production; P1 does not change it.
