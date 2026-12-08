# PERCIVAL P2.2 backlog: external-review claims, checked against the code

Status: **backlog only, nothing implemented.** Each claim from the external review was checked by reading the code on branch
`claude/percival-p2.1` (commit 3c02e63). Line numbers refer to that commit. Paths are relative to `cSS_pipeline_v4.13/`.
`meta.py` = `unified_engine/uengine/percival/meta.py`.

Result: **6 of 6 claims CONFIRMED.** None of them affects detection (ALBUS candidates and outlines). All of them concern PERCIVAL
model training, model choice or scoring defaults. No PERCIVAL model is active for clinical use, and every model activation needs
explicit human approval (`meta.py` acceptance criteria). So these items are not urgent, but they should be fixed before the next
model is trained.

| # | Claim | Verdict |
|---|---|---|
| 1 | Patient weights are not used everywhere in train_cycle | CONFIRMED |
| 2 | NOX still uses x2_core_contrast_nu, which the registry dropped | CONFIRMED |
| 3 | NOX features overlap with the ALBUS score_v4 inputs | CONFIRMED |
| 4 | LUMOS image marks: footprint channel, no origin check | CONFIRMED |
| 5 | Model choice and acceptance use candidate-level metrics only | CONFIRMED |
| 6 | score_css.py defaults to the core outline | CONFIRMED |

---

## 1. Patient weights are not used everywhere in train_cycle (CONFIRMED)

**Evidence**

- `meta.py:759` computes `w = patient_weights(dev)` (definition at `meta.py:144`; it caps how much any one patient can weigh).
- `w` is passed to meta-model discovery (`meta.py:775`, `discover(Z, y, g, w, ...)`) and to the final meta-model fit
  (`meta.py:789`, `Meta(chosen).fit(Z, y, g, w)`).
- Calibration does not get it: `meta.py:780` calls `V.calibrate(meta_oof, y, MFID, None, CAL_LAMBDA)`. The 4th argument is `w`
  (`validation.py:132`, `def calibrate(z, y, fid, w=None, lam=1.0)`). With `None`, every candidate weighs 1 (`validation.py:136`).
- The bootstrap ensemble does not get it either: `meta.py:805` calls `Meta(chosen).fit({...}, y[idx], g[idx])` with no `w`, and
  `Meta.fit` defaults to `w=None` (`meta.py:565`).

**Why it matters:** a patient with many candidates pulls the calibration and the uncertainty band (`meta_ensemble`, used at
`meta.py:899`) more than the point model, which is weighted. So the three parts of one model are fitted to different targets.

**Proposed fix:** pass `w` to `V.calibrate` (`meta.py:780`) and `w[idx]` to the ensemble fit (`meta.py:805`). Record
`weights="patient-capped"` in the model's calibration block. Add a test: on synthetic data where one patient has 10× the
candidates, the calibration intercept with `w` must differ from the unweighted one, and the ensemble must be fitted with weights.

## 2. NOX still uses x2_core_contrast_nu, which the registry dropped (CONFIRMED)

**Evidence**

- `meta.py:57`: `PREDICTORS = ["x1_vessel_continuity_mm", "x2_core_contrast_nu", "x5_extracranial_mm"]`.
- `meta.py:58`: `CHAR = NOX_V000 + NOX_ADDED + PREDICTORS`, the built-in NOX feature set.
- `meta.py:765`: when no approved registry feature set is given, the built-in `CHAR` is used.
- `registry_measurements.py:17`: `REGISTRY_VERSION = "nox-registry/1.1"` ("x2 dropped").
- `registry_measurements.py:235`: `DROPPED = {"x2_core_contrast": "ICC(2,1) 0.19 under perturbation - dropped from the registry (not computed)"}`.

**Why it matters:** a measurement shown to be unreproducible (ICC 0.19) can still enter a model through the built-in fallback.

**Proposed fix:** remove `x2_core_contrast_nu` from `PREDICTORS`, or filter `CHAR` against `registry_measurements.DROPPED`.
Bump `NOX_BUILTIN_VERSION`. Add a test that no built-in NOX feature maps to a dropped registry measurement. Existing models are not
changed; they keep their recorded feature list.

## 3. NOX features overlap with the ALBUS score_v4 inputs (CONFIRMED)

**Evidence**

- `meta.py:51`: `NOX_V000` contains `darkness_z`, `pial_dist_mm`, `tram_frac` and `tube_ratio`.
- `scripts/detect_css.py:1071-1072`: `s4 = sqrt(depth) * (0.25 + on_surf) * (0.25 + sheet) * (0.5 + aln) * (1 + tram)`. In it:
  - `on_surf` comes from `pdist` (`:1068`);
  - `sheet` comes from `tub` (`:1069`).
- These are the same quantities written as columns:
  - `depth` as `darkness_z` (`:1092`);
  - `pdist` as `pial_dist_mm` (`:1099`);
  - `tub` as `tube_ratio` (`:1100`);
  - `tram` as `tram_frac` (`:1101`).
- ALBUS is the "math" component of PERCIVAL (`meta.py:60`, `COMPONENTS = ["math", "char", "image"]`).

**Why it matters:**
- NOX and ALBUS are not independent views. Their agreement, the ablation ("NOX adds over ALBUS") and the stacking weights are
  partly the same information counted twice.
- The design documents describe the components as independent (`IN.overlap()` / `INDEP` in `meta.py`).

**Proposed fix:** do not delete features without evidence. Instead:
- (a) record the overlap explicitly in the model's `intelligence.overlap` (the 4 shared inputs);
- (b) add a NOX ablation "without the score_v4 inputs" to the nested evaluation, and report whether NOX still adds over ALBUS alone;
- (c) decide on removal from that result (owner decision).

## 4. LUMOS image marks: footprint channel, no origin check (CONFIRMED)

**Evidence**

- `unified_engine/uengine/percival/cnn.py:13`:
  `CHANNELS = ["swi_minip_along_normal", "swi_mean_along_normal", "object_footprint"]`. The third channel is the object's own mask.
- `meta.py:190-197` (`_with_marks`) adds the image patches of hand-drawn marks with `y = 1`. It is used in the folds
  (`meta.py:388`) and in the final fit (`meta.py:293`).
- The only gate for image marks is `no_harm` (`meta.py:407`). There is no origin test.
- NOX marks do have an origin test: `meta.py:229` `ORIGIN_AUC_MAX = 0.75`, and `meta.py:471-474` (`ok_origin = oa is None or oa <= ORIGIN_AUC_MAX`).

**Why it matters:**
- A hand-drawn mark's footprint has a different shape from a detector footprint: smoother, more blob-like, a different size.
- All marks are positives. The CNN can therefore learn "drawn outline = cSS" from the footprint channel instead of from the SWI
  signal.
- The `no_harm` check cannot detect this, because a shortcut can lower the log loss.

**Proposed fix:** add an image-origin test equal to the NOX one:
- train a small classifier (patient-grouped folds) to tell mark patches from detector cSS patches;
- use the image marks only if its AUC ≤ `ORIGIN_AUC_MAX`;
- run this test with and without the footprint channel, and record both;
- alternatives: train with marks on the two SWI channels only, or replace a mark's footprint with the re-detected ALBUS object's
  footprint where one exists.

## 5. Model choice and acceptance use candidate-level metrics only (CONFIRMED)

**Evidence**

- Component family choice: `meta.py:347-350` (`_select`), "fold-stratified AUC with a PAIRED patient bootstrap", on candidates.
- Meta-model choice: `meta.py:626` calls `V.select_kind` (`validation.py:91-95`), which uses the fold-stratified candidate AUC.
- `acceptance()` (`meta.py:1010-1064`) gates on:
  - candidate test AUC vs ALBUS and vs the active model;
  - Brier score;
  - calibration slope;
  - candidate AUC confidence interval;
  - nested candidate AUC;
  - patient counts.
- Patient-level and lesion-level metrics are computed (`meta.py:1001-1006`, `validation.patient_level`/`lesion_level`) and
  reported, but not used in any gate. (The patient bootstrap is used for resampling only; the metric is still per candidate.)

**Why it matters:** the clinical question is per patient (any cSS? how many hemispheres? the 0-4 score), not per candidate. A model
can raise the candidate AUC while missing patients, for example by ranking many easy candidates from a few patients well.

**Proposed fix:**
- keep the candidate AUC for choice (it has the most data);
- add to `acceptance()` a no-harm gate at the patient level: the locked-test patient-level sensitivity at the green threshold must
  not fall below ALBUS alone by more than one patient-bootstrap SE;
- report the hemisphere / 0-4 score agreement next to it;
- the thresholds are an owner decision, so propose them in the report and do not hard-code them silently.

## 6. score_css.py defaults to the core outline (CONFIRMED)

**Evidence**

- `scripts/score_css.py:56`:
  `OUTLINE = sys.argv[sys.argv.index("--outline") + 1] if "--outline" in sys.argv else "core"`.
- The `extent` outline (albus-extent/1.2, the outline readers see since P1) is used only when `--outline extent` is passed
  (`:58`).
- `:371` records the outline in the result only when it is not `core`.

**Why it matters:** the default 0-4 score is computed on the core masks, while readers judge the extent outlines. A caller that
forgets the flag gets a score based on a different outline than the one shown, and the result file does not record that.

**Proposed fix:**
- always write `result["outline"]`, including `"core"`;
- make every app call pass `--outline` explicitly;
- decide (owner) whether the default becomes `extent`.

Changing the default changes switches-off output, so it must come with its own byte-parity exception in the merge checklist, or be
guarded by a switch (for example `CSS_SCORE_OUTLINE=extent`), keeping d631e66 behaviour when the switch is off.
