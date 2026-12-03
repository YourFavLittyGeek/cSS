# PERCIVAL — Phase 2: Scientific Audit Challenge and Implementation Blueprint

| | |
|---|---|
| Date | 2026-12-03 |
| Production commit audited | **`0722a2c`** (`claude/phase0-safety` = `claude/css-detection-audit-2esnbb` = GitHub `HEAD`), unchanged since the Phase 1 audit |
| Phase 1 audit | `audit/PERCIVAL_MASTER_SCIENTIFIC_AUDIT.md` at **`e92f0f5`** (`77b4f5a` + one arithmetic correction). Not modified by this phase. |
| New branches / experiments since Phase 1 | **None** (`git ls-remote` 2026-12-03: identical heads; TAL still `5278890`) |
| Method | Read-only. Fresh detached worktree of `0722a2c`; code reading with file:line references; numerical checks in `calc.py` (Appendix B, reproducible); repository reports quoted as **[REPORTED]**. No production file, configuration, model or MRI data was touched. Nothing was implemented. |
| Data | No clinical data was available. Every real-data number is quoted from committed reports and labelled [REPORTED]. |

Evidence labels:

| Label | Meaning |
|---|---|
| [CODE] | Shown by the source code |
| [RUN] | Calculation or test run in this phase |
| [SYN] | Shown on synthetic data or phantoms |
| [REPORTED] | Real data, quoted from committed reports |
| [EST] | Established literature |
| [HYP] | Hypothesis |
| [PLAN] | Planning heuristic |
| [DESIGN] | Project-specific design choice |

All paths are relative to `cSS_pipeline_v4.13/`.

---

## A. Executive decision

**Phase 1's central conclusions hold:**
- the detector's rule cascade has never had its sensitivity cost measured;
- the evidence layers overlap;
- the reference standard and the test set are the binding constraints.

**Several Phase 1 statements were wrong or overstated and are corrected here** (Section B):
- **The "15–22 % lesion loss" figure is withdrawn.** It is not identifiable. Under the stated assumptions the possible range runs from 1.6 % to 24 % (k = 15), and the assumptions themselves do not hold.
- **The proposed "ΔR2\*\_eff" feature is wrong as named.** On SWI it measures partial-volume- and phase-mask-weighted attenuation, not R2\* (demonstrated below).
- **"Use a 3-D filter on isotropically resampled data" was naïve for thick-slice data.**
- **"FROC is missing" was partly incorrect.** `validation.lesion_level` already computes sensitivity at fixed FP/study.
- **"Double counting" was overstated.** It causes collinearity and misleading diagnostics, not biased out-of-fold probabilities.
- **The repository already holds strong prior work that Phase 1 under-credited:**
  - a complete, pre-specified false-negative measurement design (`reference_audit/`) with an exact stratified estimator;
  - real-data evidence that ALBUS `score_v4` barely ranks shown objects (AUC 0.67 development, **0.33 held-out**, 15 vs 19 objects [REPORTED]).

**New findings:**
- **The test patients may have influenced the rule thresholds as well as E30.** E30 *and* the E12–E25 thresholds are both "models" fitted on M02–M11. The app copies E30's model file when older-project studies are linked (`app/processing_manager.import_production_models`). Whether linked patients sit in the Percival test partition **cannot be determined from the repository**.
- **The rule cascade is first-match** (`detect_css.py:1148-1215`). `excluded.csv` therefore records only the first rule that fired, and no existing output gives per-rule marginal effects.
- **`CSS_KEEP_ALL=1` does not switch off the generation gates**, and it overwrites the live candidate lists. A safe counterfactual needs a disposable project copy plus `CSS_SOFT_GATES=1`.
- **E9 is dead under the production flags** (subsumed by E18), and **E26 is inert** (threshold 0).
- **LUMOS missed-mark positives have no origin check**, so a footprint shortcut is possible (`meta._with_marks`, `meta.py:190`).
- **Locked-test metrics are computed and stored in every training cycle** (`meta.py:819`), although only acceptance use is gated.

**Decision.** The next version of Percival should be built in four steps:
1. **Measure before changing (P0).** Run the counterfactual rule experiment and the provenance audit. Rebuild the reference standard and the lockbox.
2. **Separate generation from prioritisation (P1).** ALBUS keeps everything except definitional and technical exclusions. All other rules become *rule-margin features*. Reviewer workload is controlled by ranking and display budgets, not by deletion.
3. **One measurement registry, one decision model (P1–P2).**
   - NOX becomes a versioned measurement registry.
   - PERCIVAL fits one penalised (or Bayesian) logistic candidate model on registry measurements, plus an optional LUMOS logit that must earn its place.
   - Outputs are calibrated per level (candidate → lesion → hemisphere → patient).
4. **Physics where it is identifiable (P1–P3).**
   - Acquisition is handled as a stratifying covariate, not as a quantity to invert.
   - Measurements are labelled "apparent".
   - Phase is used where the cohort has it.
   - Susceptibility estimation (TAL R3) stays in SHADOW.

Nothing requires rewriting the application. The infrastructure is kept: blind gate, eligibility engine, ledgers, registry, nested CV and the reference_audit package.

---

## B. Challenge of the previous audit

### B.1 Verdict table

| # | Phase 1 claim | Actual implementation / evidence | Reproduction | Verdict | Corrected conclusion | Action |
|---|---|---|---|---|---|---|
| 1 | Authoritative production = `0722a2c`; `main` stale | `git ls-remote` unchanged 2026-12-03 | §Appendix B.1 | **CONFIRMED** | — | — |
| 2 | Production activates M02–M11-fitted rules | `app/css_app.py:103` `PIPE_ENV = dict(CSS_V53="1", CSS_ZONE2="1", CSS_CONF="1")` | grep | **CONFIRMED** | Active: E1–E9, E12–E25 (except E26 inert), E27, plus E30 when a model file is present (§D) | P0-1 |
| 3 | Rule loss ≈ 15–22 % via (61/62)^k | Assumes independence, i.i.d. lesions, the same population and the same reader | [RUN] calc.py | **INCORRECT as an estimate** | Not identifiable (§B.2). Remove the number. The only valid quantity is a measured design-based estimate (§D.3). | Remove from Phase 1 executive summary at next revision |
| 4 | `score_v4` is a hand-weighted heuristic | `detect_css.py:1033-1040` | read | **CONFIRMED** + strengthened | [REPORTED] AUC among *shown* objects 0.67 (dev, in-sample) / 0.33 (held-out, 15 vs 19) — `reference_audit/docs/PHASE2_SCIENTIFIC_AUDIT.md:36`. As a discriminator it is unestablished. | §F |
| 5 | ALBUS–NOX "double counting" | 4 of 5 `score_v4` inputs are NOX columns (`darkness_z`, `pial_dist_mm`, `tube_ratio`, `tram_frac`; `surface_alignment` is not) — `meta.py:47-58` | read | **PARTIALLY CONFIRMED** | Overlap is real. In a stack fitted on out-of-fold log-odds it does **not** bias probabilities. It causes collinear meta-coefficients, unstable "contributions", and agreement/disagreement diagnostics that measure shared inputs, not independent evidence. | §F |
| 6 | E30 may leak test labels | E30 reads `{CSS_BASE}/review/confidence_model.json` (`detect_css.py:1242`). In the app it exists only if copied by `import_production_models` during "link" (`processing_manager.py:558`). `fit_confidence.py` refuses `evaluation_studies.txt` studies. | read | **UNVERIFIED** (not demonstrated, not excluded) | Leakage requires linked M-series patients to be in the Percival test partition. Repository cannot answer. **The same pathway applies to the E12–E25 thresholds (new).** | §E |
| 7 | Magnitude-only physics; TE/B0 unused in measurements | `css_qc.py:34-37` records them; no measurement uses them. Phase optional (`run_css.sh --phase`, `mimic_rules.py`, E10 off) | grep | **CONFIRMED** | — | §C |
| 8 | Proposed feature ΔR2\*\_eff = −ln(1−c)/TE | Partial volume, SWI phase mask, noise floor | [RUN] §C.2 | **INCORRECT as named** | It is an *attenuation index*, not R2\* | §C.2 |
| 9 | Axial-only Sato causes orientation bias | `detect_css.py:386-393` | read + [SYN]/[REPORTED] ALBUS_DETECTION_AUDIT finding 1 | **CONFIRMED (mechanism); impact PARTIALLY CONFIRMED** | [REPORTED] the orientation-fair ridge experiment on 56 real studies newly covered **0** missed marks. Measured clinical impact so far: none shown. | §G (lower priority than Phase 1 implied) |
| 10 | Replace with a 3-D filter on isotropic resampling | — | reasoning §C.4 | **INCORRECT for thick-slice data** | Interpolation cannot restore through-plane frequencies. Use native-resolution multiplanar + surface-oriented detection. | §G |
| 11 | Ridge percentile makes sensitivity fall with disease burden | `np.percentile(R[shell], 85)` | reasoning | **PARTIALLY CONFIRMED** | The mechanism exists, but cSS occupies a few cm³ of a pial-band shell of hundreds of cm³, so the percentile shift is probably small [HYP]. The real issue is cross-scan comparability of a contrast-linear response. | Measure (§D.3 arm E) |
| 12 | LUMOS sees the detector footprint | `cnn.py:13` channel 3 `object_footprint` | read | **CONFIRMED** (already open in project: IMPLEMENTATION_REPORT row 27) | — | §I |
| 13 | LUMOS has 1,425 parameters | `cnn.py:78-80` (f1 = 8, f2 = 16) | arithmetic | **CONFIRMED** | — | — |
| 14 | 30 NOX features are non-identifiable at ~16 positive patients | `meta.py:47-58` | [RUN] Riley calc §N.3 | **CONFIRMED (direction)** | Quantified as a planning heuristic | §H |
| 15 | Locked test consulted every cycle | `meta.py:819` computes `evaluate_test` in every `train_cycle`. **Acceptance** is gated: `percival_gui.test_reuse_gate`, one consultation per declared milestone (`milestone_declare`, `fresh_test_cohort` flag). `split.balance_plan` adds patients by class. | read | **PARTIALLY CONFIRMED** | Acceptance reuse is controlled procedurally. Test *metrics* are still computed and stored every cycle (informal reuse). Milestones can be declared repeatedly on the same patients. Outcome-dependent balancing changes the test case-mix. | §N.2 |
| 16 | FROC missing | `validation.lesion_level` (`validation.py:~183`): sensitivity at FP/study 0.5/1/2/4 with missed marks in the denominator | read | **PARTIALLY INCORRECT** | A fixed-FP operating-point analysis exists. Missing: lesion grouping (unit = candidate), complete missed-lesion ascertainment, and CIs. | §N |
| 17 | Single reader | Current Percival labels come from one designated expert. **[REPORTED]** reference_audit agreement: 5 readers, 431 paired object reads, median κ 0.68 (IQR 0.65–0.72) | read | **PARTIALLY CONFIRMED** | Multi-reader agreement data exist for the older project. The Percival training labels are single-reader. | §L |
| 18 | Free-read protocol designed but not default | `reference_audit/ws_prepare.py`, pathway A | read | **CONFIRMED** | Phase 1 under-credited the completeness of this design | §L |
| 19 | Excluded objects invisible to learning | `review_web.py:87` `AUDIT_ON = False`; eligibility only for shown candidates | read | **CONFIRMED** | — | §D, §G |
| 20 | Two Pensieve schemas | `uengine/pensieve.py` (9 tables) + `uengine/pensieve_index.py` (9 tables) | read | **CONFIRMED** | Both live (HANDOVER §5b) | §K |
| 21 | Reliability signals enter the probability model | `meta.meta_inputs("stack_unc")` | read | **PARTIALLY CONFIRMED** | Only when 1-SE selects `stack_unc`. Which model the user's v002 chose is unknown here. | §J |
| 22 | Calibration slope ridge | `validation.calibrate(lam=1.0)` | read | **CONFIRMED** + refined | The ridge shrinks the slope towards 0, biasing towards under-confident scores. The intercept is refitted to the *development candidate* base rate, so the score is conditional on development case-mix. | §J |
| 23 | Volumetric 3-D shape unreliable on thick slices | Hessian σ 0.8/1.6 mm (`detect_css.py:510-520`) on 2–3 mm slices = sub-voxel through-plane σ | read | **CONFIRMED** | — | §H |
| 24 | Pial surface area is the best extent measure | Cited in `score_css.py` (van Harten 2023, not verified) | — | **UNVERIFIED** | Plausible [HYP] | Measure in the outline study |
| 25 | Dead modules (7) | Not imported on the production path. `math_component` / `unified_fusion` / `characteristics_component` are imported by non-production harnesses (`synthetic.py`, `experiment.py`, `prototype/`) | grep | **PARTIALLY CONFIRMED** | `albus.py`, `nox.py`, `lumos.py`, `shadow.py` are fully orphaned. The other three serve test and prototype harnesses only. | §O |
| 26 | Sealed 30 + 30 test cohort | Precision: 27/30 → Wilson 0.74–0.97 | [RUN] | **PARTIALLY CONFIRMED** | A balanced cohort cannot estimate PPV/NPV and invites spectrum bias. Size it by precision and separate consecutive from enriched cohorts (§N.1). | §N |

### B.2 Why the order-statistic estimate is withdrawn [RUN]

The single-rule result P(X_new > max(X₁..X_n)) = 1/(n+1) needs:
1. X_new **exchangeable** with the development lesions (same population, scanners and reader);
2. a **continuous** measure.

The 15–22 % figure added a third assumption:

3. **independence** of the k rule events.

None holds:

| Assumption | Reality | Effect |
|---|---|---|
| Independence across rules | Rules share inputs: `skull_frac` gates E19/E20/E21; `cortex_frac` appears in E7/E17/E21; E13/E22/E25 all measure midline proximity | Fréchet bounds for k = 15: **max pᵢ = 1.6 % ≤ P(loss) ≤ Σpᵢ = 24.2 %**. Gaussian-copula simulation with threshold at sample max (n = 61, k = 15): mean loss 21.8 % at ρ = 0, 11.9 % at ρ = 0.6, 5.8 % at ρ = 0.9 |
| i.i.d. development lesions | 61 lesions in **10 patients** | With between-patient correlation (ICC 0.5 / 0.8), the per-rule exceedance probability for a new patient rises from 1.6 % to 2.4 % / 3.7 % (simulation) |
| Same population | Development = M02–M11, one non-expert reader, AI meter visible (repeat-read κ 0.65 visible vs 0.87 hidden, `detect_css.py:124`). The app cohort comes from other scanners and readers. | Exchangeability fails; no predictive interpretation |
| Every rule "at the sample max" | Only some (E13, E15, E18–E21, E24, E25, E27) are documented that way; E24 was set with the cSS maximum at 0.00 | Per-rule p is not 1/62 |

**Corrected statement.** "The thresholds were set at or near the extremes of a small, clustered, single-reader development sample. Their effect on new patients is unknown and cannot be bounded usefully from the development data. It must be measured on independently read reference lesions (§D.3)."

The existing real evidence is a **floor**, not an estimate:
- 10 unique reader-drawn missed marks: 4 true misses, 6 extent-only.
- One lesion lost to E7 (M14 #1), one to a generation gate, two never generated (M06) [REPORTED, PRODUCTION_FALSE_NEGATIVE_ANALYSIS.md].
- An unblinded excluded-object audit found 0/129 cSS. It is anchored (the reader saw the rule) and cannot be used as an estimate.

### B.3 Numerical thresholds proposed in Phase 1, reclassified

| Phase 1 number | Class | Replacement |
|---|---|---|
| ICC < 0.75 → measurement not admitted | **Planning heuristic**. Koo & Li (*J Chiropr Med* 2016;15:155, doi:10.1016/j.jcm.2016.02.012) label 0.75–0.90 "good" as an interpretive convention, not an admission standard. | Admit by **effect on discrimination**: report ICC(2,1) with CI and the attenuation of the measure's standardised effect, d_obs = d_true·√ICC. Provisional screen: lower CI bound of ICC ≥ 0.5 [PLAN, provisional]. |
| "≥ 40–50 positive development patients" (repository) / "≥ 30 patients" (Phase 1 Stage 1) | **Unsupported** | Precision- and Riley-based calculations (§N.3), re-estimated with a learning curve |
| Lesion sensitivity ≥ 0.90, lower CI ≥ 0.80 | **Unsupported** | **Non-inferiority vs the current detector** on paired reference lesions (margin Δ = 0.05 [DESIGN], to be agreed), plus FP/exam ≤ reviewer budget B (DESIGN) |
| FP/exam "e.g. 20" | **Project-specific design choice** | Set from measured reviewer time per candidate × acceptable minutes per study |
| Events-per-variable 10–20 | **Planning heuristic** (superseded by Riley et al. 2020) | Riley criteria (§N.3) |
| Test cohort 30 + 30 | **Planning heuristic** | Precision targets (§N.1) |
| 100 positive patients before a 3-D CNN | **Unsupported** | Learning-curve criterion: adopt an image model only when its paired Δ log loss vs NOX has a CI excluding 0 in nested CV |
| Calibration slope CI inside [0.8, 1.25] to show 0–100 | **Project-specific design choice** | Keep as a provisional display gate, labelled [DESIGN] |
| Existing app acceptance: slope 0.6–1.6, AUC ≥ MATH, Brier ≤ active + 0.01 | **Project-specific design choice** | Keep. Document as design. |

---

## C. Corrected scientific foundation

### C.1 Taxonomy of quantities (must not be confused)

| Category | Definition | Percival examples |
|---|---|---|
| 1. Directly measured image property | Voxel values as reconstructed | SWI/GRE magnitude intensity; phase (scanner units) |
| 2. Derived image feature | A deterministic function of image values (± segmentation) without a physical model | `darkness_z`, `edge_contrast`, attenuation index A, `tube_ratio`, extent/volume of a thresholded object |
| 3. Physics-informed estimate | A model-based quantity whose validity depends on stated physical assumptions | Dipole-fit polarity (`phase_z`, `mimic_rules.py`); orientation cos²θ to B0; resolution-aware apparent thickness |
| 4. Quantitative MRI biomarker | Calibrated, protocol-independent physical quantity | R2\* (multi-echo magnitude fit), χ (QSM), m = Δχ·t (TAL R3). **None available in production.** |
| 5. Latent model feature | Learned representation | LUMOS CNN activations / logit; PERCIVAL logits |

### C.2 Attenuation mathematics (corrected)

**Sign convention:**

  A = 1 − I_c / I_r,

where I_c is the candidate signal (median over the object) and I_r is the local reference (the detector's 2-pass local cortex mean, `detect_css.py:305-321`). A ∈ (−∞, 1]; A > 0 means darker.

**Monoexponential index:**

  ΔR2\*\_eff = −ln(I_c / I_r) / TE  [s⁻¹].

It equals a true tissue R2\* difference **only if all of the following hold**:
1. Both voxels are fully occupied by homogeneous tissue (no partial volume).
2. Signal decay is monoexponential at this TE. In the static-dephasing regime decay is quadratic at short TE (Yablonskiy & Haacke 1994).
3. ρ, T1 weighting and the receive field are equal at candidate and reference.
4. The image is a **magnitude** image, not an SWI phase-masked image.
5. I_c is well above the Rician noise floor.

[RUN] Effect of violating them (TE = 20 ms):

| True lesion ΔR2\* (s⁻¹) | f = 1.0 (no PV) | f = 0.5 | f = 0.25 |
|---|---|---|---|
| 30 | A 0.45 → 30.0 | A 0.23 → 12.8 | A 0.11 → 6.0 |
| 100 | A 0.86 → 100 | A 0.43 → 28.3 | A 0.22 → 12.2 |
| 300 | A 1.00 → 300 | A 0.50 → **34.5** | A 0.25 → 14.3 |

- With partial volume the index **saturates at about −ln(1−f)/TE** whatever the iron load: a thin band in a large voxel cannot exceed about 35 s⁻¹ at f = 0.5.
- An SWI phase mask mᵢⁿ (n = 4) adds −n·ln(m)/TE: **+21 s⁻¹ at m = 0.9, +71 s⁻¹ at m = 0.7**. The mask is orientation- and filter-dependent.
- At reference SNR 10, the noise floor caps the measurable index near 104 s⁻¹.

**Conclusion.** On clinical SWI the index is a **partial-volume-, blooming-, phase-mask- and SNR-dependent attenuation measure**.
- Use **A** (dimensionless, bounded) as a descriptive NOX measurement (category 2).
- Record TE, B0, voxel volume, contrast type (SWI vs GRE magnitude) and vendor with it.
- Handle the acquisition dependence **statistically**: stratification or a random intercept per protocol.
- Report ΔR2\*\_eff only for GRE magnitude images, labelled "apparent, partial-volume-weighted", and **never as iron concentration or tissue R2\***.
- True R2\* requires multi-echo magnitude data (≥ 3 echoes) and a fit. That is a SHADOW item, conditional on its availability in the cohort.

### C.3 Acquisition normalisation: what can be corrected

| Factor | Mathematically normalisable? | Recommended handling |
|---|---|---|
| Intensity scaling (receiver gain, vendor scaling) | **Yes.** Ratios and z-scores to a local reference remove global and slowly varying scale. | Already done (local reference, MAD). Keep. |
| Smooth bias field | Largely (local 10 mm reference) | Keep. Test the reference width (10 mm undocumented) in a sensitivity analysis. |
| Voxel size / slice thickness | **No** (information loss; partial volume) | Record the voxel volume. Make morphology resolution-aware (flag `acquisition_limited`, as `shape3d` does). Stratify validation by slice-thickness class. |
| TE | Partially, only for GRE magnitude under monoexponential assumptions | Covariate / stratum. Do not invert. |
| B0 | No (blooming ∝ Δχ·B0·TE geometry; SNR) | Covariate / stratum; protocol random intercept when ≥ 3 protocols have enough patients. |
| TR / flip angle | Affects T1 weighting of the *reference* similarly. Ratio largely cancels it. | Record. Ignore in the model unless the data show an effect. |
| Orientation (sheet vs B0; slice plane) | Geometric quantity computable (cos²θ from the pial normal and the affine) | Feature/covariate (category 3). Stratify sensitivity by orientation bin. |
| Vendor SWI processing (filter width, mask power n) | **No** (often undocumented) | Record the series description. Protocol stratum. |
| Reconstruction (parallel imaging, partial Fourier) | No | Record. Protocol stratum. |

**Metadata are necessary but not sufficient.** They tell us *which stratum* a scan is in. They do not restore what the acquisition did not measure.

### C.4 Thick-slice acquisition: what is lost [EST]

- A slice of thickness Δz is a box-car integral through-plane (sinc-like slice profile). Spatial frequencies above about 1/(2Δz) are **absent from the data**.
- Interpolation (resampling to isotropic) adds **no information**. It produces a smooth estimate under a smoothness prior. A 0.5 mm sheet lying parallel to a 3 mm slice is averaged with 2.5 mm of neighbouring tissue *within one voxel*. No resampling can separate it.
- Therefore:
  - **Native anisotropic 3-D filtering** is valid when the filter scale in each axis respects that axis's sampling (σ_z ≳ Δz/2). Thin through-plane structure is then unresolvable *by design*.
  - **Resampled data** inherit the native resolution limit. A Hessian on resampled voxels responds to interpolation kernels, not anatomy.
  - **Genuine isotropic acquisitions** (common for 3-D SWI at 3 T, often 0.6–1 mm) allow true 3-D shape analysis.
  - **Multiplanar detection** on native slices plus orthogonal reformats increases orientation coverage *only where the reformat plane has adequate sampling*.
  - **Surface-oriented detection** samples intensity along the pial normal from a T1-derived surface. It is orientation-invariant relative to anatomy but limited by registration error (~1–2 mm, gated at 1.5 mm in `css_qc`) and by the native PSF.

### C.5 Measurements: physical meaning and recommended use

| Measurement | Physical meaning | Required data | Assumptions | Acquisition dependence | Recommended use |
|---|---|---|---|---|---|
| Attenuation index A | Fractional signal loss vs local cortex | SWI or GRE magnitude | Reference is lesion-free cortex | High (TE, B0, mask, PV) | Descriptive NOX feature; stratified |
| `darkness_z` | Loss in robust noise-like units | Same | MAD of cortex ≈ noise + anatomy variation | High | Feature; not comparable across protocols without stratification |
| Edge contrast | Sharpness of the lesion border | Same | 1–2 mm ring represents surroundings | High (resolution, SNR) | Feature, **not** a hard rule (E18 removal) |
| Apparent width / thickness (2V/A) | Width of the dark band, including blooming and PSF | Mask + voxel geometry | — | High: blooming ∝ B0·TE; PSF ∝ voxel | **Descriptive only.** Never "deposit thickness" (TAL Rev 1: not identifiable from magnitude). |
| Apparent volume | Volume of the thresholded dark region | Mask | Threshold choice | High | Descriptive; burden only within a protocol |
| Pial surface area covered | Area of cortex lined by the dark band | T1 surface + registration | Registration error < voxel | Moderate (less blooming-dependent) [HYP] | **Primary extent measure** |
| Sulcal count / Charidimou grade | Clinical spatial extent | Destrieux labels | Sulcal assignment rule (4 mm, 15 %) | Moderate | Primary clinical output; validate κ |
| Signed pial distance | Position relative to the cortex–CSF interface | Labels | Registration | Moderate | Feature |
| Tube vs sheet (Hessian) | Local dimensionality | Isotropic or near-isotropic data | σ ≥ voxel in every axis | **Invalid on thick slices** | Feature only when `acquisition_limited` = false |
| Venous continuity (`vessel_wm_mm`, x1) | Connection to the venous tree | Vessel map | Vessel map completeness | Moderate | Feature (vein discrimination) |
| Orientation cos²θ (new) | Dipole geometry relative to B0 | Pial normal + affine | — | — | Covariate |
| Phase polarity (`phase_z`) | Paramagnetic vs diamagnetic | Phase on the SWI grid | Background removal; sign convention fitted on veins | Vendor | Calcification flag only (veins are also paramagnetic) |
| Field moment m = Δχ·t | Iron amount per area | Complex multi-echo | Slab model | — | SHADOW only |

### C.6 Magnitude and phase in the actual cohort

- **Availability is unknown from the repository.** The app can stage a PHASE series with the SWI (`css_app.py:1083`). The import wizard only reports "a phase series is available (optional)".
- **P0 action:** a read-only inventory of `raw/<ID>/SWI/*` and the DICOM ImageType tags (counts only) to establish how many studies have phase, how many have multiple echoes, vendor, B0, TE, and SWI vs GRE.
- **If phase is present:**
  - unwrapping is needed (Laplacian or path-based) or a homodyne high-pass, which is what `css_common.homodyne_highpass` does: wrap-safe, but it removes low-frequency lesion fields too;
  - background-field removal (e.g. V-SHARP or PDF) is needed for QSM;
  - the sign convention must be fitted per site. `mimic_rules` does this on the vessel map (good design).
- **Defect:** `css_common.phase_to_radians` (`:370-378`) rescales by the *observed* min/max. A masked or partially wrapped phase image then gets a wrong scale. It should use the DICOM-declared range (e.g. Siemens −4096…4095) from the sidecar. [CODE, minor]
- **If phase is absent**, the best defensible magnitude-only strategy is:
  1. local-reference attenuation and z;
  2. morphology and continuity on the native grid;
  3. surface-referenced features from T1;
  4. FLAIR for acute SAH;
  5. explicit acknowledgement that calcification cannot be separated (rare cortical mimic).

---

## D. Exclusion-rule investigation

### D.1 Mechanics of the cascade [CODE]

- `exclusion(r)` calls `exclusion_v4(r)` (`detect_css.py:1137-1215`). It returns the **first** rule that fires. Then E30 is checked if no rule fired, then the mixed-object rescue (off).
- A side guard restores one E30-excluded object per hemisphere if a hemisphere would otherwise be empty (`:1271-1280`).
- `CSS_KEEP_ALL=1`:
  - makes `exclusion_v4` return "" for every object and also blocks E30 (`:1141`, `:1148`);
  - leaves the **generation gates** G1–G4 (`:855-885`), search-zone and hysteresis seeding **unchanged**;
  - leaves the geometry unchanged: merging and BAND are computed before the rules;
  - writes `review/ID_candidates.csv/.nii.gz` **in place**, which would change cand_ids and break call attachment in a live project;
  - changes `refine.py` extents, because excluded objects act as growth barriers.
- `CSS_SOFT_GATES=1` converts G1–G3 into tier-4 candidates (G0 < 5 voxels and G4 stay hard).

**Safe mechanism:** run on a **disposable clone of the study** (the pattern already used by `app/albus_redetect.py`: APFS clone, pinned detector, nothing written to the project) with `CSS_KEEP_ALL=1 CSS_SOFT_GATES=1` plus the production flags. Compute all rule predicates on the resulting rows.

### D.2 Complete exclusion-rule inventory (production flags)

Order = evaluation order. "Active" assumes `CSS_V53=1 CSS_ZONE2=1 CSS_CONF=1` and T1 anatomy.

| Rule | Condition (exact) | Threshold origin | Development population | Rationale | FP target | FN risk | Redundancy | Recommendation |
|---|---|---|---|---|---|---|---|---|
| G-zone | Search zone = pial band −3.5…+4 mm minus WM/deep labels, minus 3 mm skull-strip rim | v3/v4 design | P006 | cSS is cortical/subarachnoid | Deep structures | Reader-added voxels 93 % outside the dark map, 65 % WM-labelled [REPORTED] | — | Keep, but widen inward by registration tolerance; measure |
| G-seed | Hysteresis: strong z < −2.5 ∧ R > P85; weak z < −2 ∧ R > P80 | v3 | P006 | Dark ridge | Noise | Two M06 misses "not generated" [REPORTED] | — | Re-tune by FROC (§G) |
| G1 | volume < 25 mm³ | v4 | P006 | Specks | Noise | [SYN] lesions ≤ ~8 mm³ true volume lost | E4 | **Soft** (tier) |
| G2 | slices below the mm gate | v4 / Phase 1 in mm | — | Single-slice noise | Noise | Flat in-plane lesions on thick slices | — | **Soft** |
| G3 | elongation < 2.0 (single piece) | v4 (tram ≈ 2.4) | — | Microbleeds are round | CMB | [SYN] compact disc patches ≤ ~100 mm³ lost | `cmb_like` | **Soft** → feature |
| G4 | no cortex label within 2 voxels | v4 | — | Not cortical | Extracerebral | Registration error | E17/E21 | Keep hard only with registration OK |
| E1 | infratentorial ∨ infra_frac ≥ 0.3 (T1) / 0.5 | v4.9.2 | P006 | **Definitional** (supratentorial) | Cerebellum / tentorium | Occipital / inferior temporal cSS within 5 mm of the tentorium | — | **Keep hard**, but on the share *inside* infratentorial labels (not "within 5 mm") |
| E2 | basal_frac ≥ 0.3 (within 5 mm of basal cisterns) | v4.9.2 | P006 | Circle of Willis / basal veins | Vessels | Mesial temporal cSS | E3 | Soft / later |
| E3 | rel_height < 0.2 ∧ full bottom (T1) | v4.9.2 | P006 | Skull-base artefact | Air–bone | Inferior temporal / orbitofrontal cSS | E8, E14, E24 | Soft, acquisition-dependent (TE, B0) |
| E4 | extent_mm < 6 | v4.8 | P006 | Not curvilinear | Specks | Small focal cSS; low resolution | G1 | Soft (rank) |
| E15 | skull_frac ≥ 0.70 ∧ pial_dist > 0 | "just beyond cSS max 0.64" | M02–M11 | Inner table / dura | Skull band | Convexity cSS under thin CSF | E17, E19–E21 | **Group: extracerebral** → one soft geometric score; hard only for > X mm outside the brain mask |
| E12 | first-pass object > 3000 mm³ | largest cSS 830 | M02–M11 | Band artefact | Large bands | Disseminated confluent cSS | E20 | Soft ("very large object" review flag) |
| E16 | vent_frac ≥ 0.3 (≤ 3 mm of ventricle/choroid) | M02–M11 | M02–M11 | Not cortical | Choroid plexus / ependymal veins | Low | — | **Keep hard** (anatomical) if registration is OK |
| E17 | out_frac ≥ 0.6 ∧ cortex_frac < 0.4 ∧ ¬tram | M02–M11 | M02–M11 | Outside the brain surface | Dura / skull | Moderate | E15, E21 | Extracerebral group |
| E20 | vol > 1000 ∧ skull_frac ≥ 0.3 | "cSS max 895" | M02–M11 | Skull-backed large | Skull | Extensive cSS near the convexity | E12, E15 | Extracerebral group |
| E19 | darkness_z > 4.5 ∧ skull_frac ≥ 0.3 | "cSS max 4.3" | M02–M11 | Signal void | Air–bone | **High: darkness is acquisition-dependent** (3 T / long TE make real cSS darker) | E15 | **Remove** as hard; feature only |
| E21 | cortex_frac < 0.33 ∧ skull_frac ≥ 0.3 | "cSS min 0.38" | M02–M11 | Off-cortex skull-backed | Dura | Moderate | E7, E17 | Extracerebral group |
| E18 | edge_contrast < 1.5 | "cSS min 1.72" | M02–M11 | Ill-defined | Faint normal cortex | **High: SNR/resolution-dependent; subtle cSS** | **Subsumes E9** | **Remove** as hard; feature |
| E26 | ZONE2 ∧ zone2_frac < 0 | set to 0 (v5.8.1) | — | — | — | — | **Inert** | Remove the code path or document as off |
| E27 | sylvian_frac ≥ 0.2 | "cSS max 0.09" | M02–M11 | Sylvian vessels | MCA branches / veins | Perisylvian / opercular cSS | — | Soft |
| E28 / E29 | off (`CSS_STRUCT` unset) | — | — | — | — | — | — | Keep off |
| E25 | dual_contact_frac ≥ 0.3 | "cSS max 0.17" | M02–M11 | Interhemispheric | Falx / sinus | Medial-surface cSS | E13, E22 | **Group: midline** → one soft score |
| E13 | midline_frac ≥ 0.5 | "cSS max 0.36" | M02–M11 | Midline | Falx / sinus | Medial cSS | E25, E22 | Midline group |
| E22 | piece in mid-sagittal plane: dist ≤ 8 mm ∧ cos ≥ 0.9 ∧ ext ≥ 25 mm | midline_probe: 0/55 cSS | M02–M11 | Falx sheet | Falx / SSS | Long medial cSS | E13, E25 | Midline group (geometric falx model is defensible → may stay hard after measurement) |
| E24 | skullbase_frac ≥ 0.2 (nearest cortex orbitofrontal / frontal pole / temporal pole / entorhinal / pars orbitalis) | "no cSS has any skull-base share (max 0.00)" | M02–M11 | Air–bone surfaces | Artefact | **High: blanket regional exclusion; no empirical margin** | E3, E8, E14 | **Group: skull-base** → soft, acquisition-dependent |
| E14 | "orbitofrontal" region ∧ mask_edge < 8 mm | v5.3 | M02–M11 | Air–bone | Artefact | Orbitofrontal cSS | E24 | Merge into skull-base group |
| E5 | pial_dist > 0.5 ∧ tube > 0.45 ∧ ¬(tram ≥ 0.2) | v4.8 | P006 | Vein in mid-sulcus | Veins | Moderate (tube_ratio unreliable on thick slices) | E7 | **Group: vascular** → soft (strong prior) |
| E6 | vessel_wm ≥ 4 mm ∧ axis_normal ≥ 0.5 ∧ ¬(tram ≥ 0.4) | v4.11 | P006 | Penetrating vessel | Medullary / transcortical veins | Low–moderate | — | Vascular group |
| E7 | cortex_frac < 0.3 ∧ pial_dist > 0.3 ∧ ¬tram (T1) | v4.12 (P006 cSS ≥ 0.55; P011 FP) | P006, P011 | Off cortex | Veins | **Documented real miss: M14 #1** [REPORTED] | E5, E17 | Vascular group; soft |
| E8 | artifact_zone ∧ rel_height < 0.4 ∧ full bottom (T1) | v4.17 | — | Skull-base artefact | Artefact | Inferior temporal cSS | E3, E24 | Skull-base group |
| E9 | edge_contrast < 0.75 | v4.8 | P006 | Faint | Normal cortex | — | **Dead under V53** (E18 at 1.5 fires first) | Remove (or keep as the only edge rule if E18 goes) |
| E10 / E11 | off | — | — | — | — | — | — | Keep off pending validation |
| E30 | confidence_pct < cut (lopo_min), model file present | `fit_confidence.py` | M02–M11 (+ grades) | Learned mimic filter | Mixed | Fitted cut "(1−0.10) × lowest LOPO confidence of a protected cSS"; v5.10.2 notes the in-sample cut lost 6/54 cSS in LOPO [REPORTED, docstring] | NOX | **Disable upstream** (§E) |

**Count:**
- Hard-active in production: **23 rules** (E1–E9, E12–E25 except E26) plus 4 generation gates, plus E30 when a model file is present.
- **Definitional or technical** (defensible as hard): E1 (revised), E16, G4 (with registration OK), and possibly E22 after measurement.
- **Everything else** becomes a rule-margin feature.

### D.3 Counterfactual detector experiment (design; not run)

**Reference lesions.**
- Pathway A of `reference_audit` (`ws_prepare.py`): whole-scan blinded free read by ≥ 2 expert readers. They draw every cSS lesion without candidates, followed by adjudication.
- Lesion definition: an adjudicated, connected region on one sulcal territory.
- Every lesion carries definite/probable, length, lobe, orientation bin, and slice-thickness class.
- Without pathway A, the experiment can only report a **floor** (incidental missed marks).

**Arms.** All arms run on disposable clones, with a pinned detector (sha `c15b29f6…`) and identical inputs.

| Arm | Configuration | Purpose |
|---|---|---|
| A | Production (`CSS_V53=1 CSS_ZONE2=1 CSS_CONF=1`, model file as in the project) | Baseline |
| B | A + `CSS_KEEP_ALL=1 CSS_SOFT_GATES=1` | Upper bound of retention given generation |
| C_r | B rows, removing objects where any active rule **except r** fires (in memory: rules are row-wise pure functions; requires §D.4 parity) | Marginal contribution of rule r |
| D_g | B rows minus group g removed. Groups: extracerebral {E12, E15, E17, E19, E20, E21}; midline {E13, E22, E25}; skull-base {E3, E8, E14, E24}; vascular {E5, E6, E7}; faint {E9, E18}; Sylvian {E27}; size {E4}; definitional {E1, E2, E16}; learned {E30}; gates {G1–G3} | Group effect and interactions |
| E | B with z/ridge seeds relaxed one step (−2.0/−1.5; P80/P75) | Generation-stage loss (separate from rules) |

**Matching.** A lesion counts as retained if a shown object overlaps ≥ 1 voxel of it **and** its centroid is within 3 mm, using the `reference_audit/evaluate.py` matching rule.
- One object matching several lesions: each lesion is retained; the object counts once for FP purposes.
- Several objects matching one lesion: fragmentation = objects per lesion.

**Outcomes per arm.**

| Outcome | Unit | Statistic |
|---|---|---|
| Candidate count | Study | Median, IQR |
| Reference lesions retained / eliminated | Lesion | Proportion, patient-cluster bootstrap CI (2,000) |
| Lesion-level sensitivity | Lesion | Same; by stratum (orientation bin, slice class, lobe, length) |
| Hemisphere-level sensitivity | Hemisphere with ≥ 1 lesion | ≥ 1 lesion retained |
| Study-level sensitivity | Positive study | ≥ 1 lesion retained |
| FP burden | Study | Unmatched shown objects / study; non-cSS by the reference |
| Duplicates / fragmentation | Lesion | Objects per retained lesion |
| Processing cost | Study | Wall time, peak RSS |

**Rule value metrics.**
- For each rule r: ΔL_r = lesions lost only by r (arm C_r vs B), and ΔFP_r = FP removed only by r.
- Report the exchange rate **lesions lost per 100 FP removed**, with a cluster-bootstrap CI.
- Interactions: Shapley-style attribution over groups (D_g in all 2^|g| subsets is feasible for 9 groups = 512 in-memory evaluations).

**Pre-registered decision rule** [DESIGN]:
- If the upper CI bound of ΔL_r is ≥ 1 lesion per 50 positive studies, the rule cannot remain hard. It becomes a soft feature (and is applied later as a ranking penalty).
- A rule with ΔL_r = 0 (exact one-sided upper bound reported) and ΔFP_r large stays hard but is re-measured each release.
- **Safety checks are never switched off in production during the experiment.** The experiment runs only on clones.

### D.4 Required tooling (P0)

1. `scripts/albus_rules.py` (new, pure): `predicates(row, flags) -> {rule: bool}` and `first_match(row, flags)`.
   - **Parity test:** on every existing `candidates.csv` + `excluded.csv` (KEEP_ALL rows of the same run), `first_match` must reproduce the production `reason` for 100 % of objects.
   - `detect_css.py` is **not** changed in P0. The module re-implements and is checked against it.
2. `reference_audit/tools/rule_counterfactual.py` (new): runs arm B on a clone (reusing `albus_redetect` clone logic) and writes the predicate matrix plus the arm tables to `$CSS_BASE/reference_audit/counterfactual/<run>/`.

---

## E. E30 provenance and leakage assessment

### E.1 Facts [CODE]

| Item | Finding |
|---|---|
| Training code | `scripts/fit_confidence.py` → `css_confidence.fit` → `css_model.fit_lr` (L2 logistic, class-balanced) |
| Features | 30 (`css_confidence.DOMAINS`): location 7, form 6, surface 6, course 3, minIP 2, darkness 4, size 2 |
| Labels | Calls from reads `ST, ML, Redo_v53, Blind_v57` (or `review/adjudication.csv`). cSS = any read called cSS; not cSS = read and never called, **plus every object in a hemisphere a radiologist graded 0** (`radiologist_grades.csv`). |
| Training studies | CLI list (documented use: M02–M11); recorded in the model JSON as `studies` |
| Cut | (1 − 0.10) × the lower of the final-model and LOPO lowest protected-cSS confidence; `cut_method` recorded; E30 applies only for `lopo_min` |
| Guard | Refuses studies in `review/evaluation_studies.txt` (M12–M15, M01) |
| Activation | `{CSS_BASE}/review/confidence_model.json` present ∧ `CSS_CONF=1` (always in the app) ∧ `cut_method == "lopo_min"` |
| How it reaches an app project | Only via study **linking**: `css_app.proc_post("link")` → `processing_manager.import_production_models(src, B)` copies the model byte-for-byte (sha256 verified) and records `review/production_models.json` |
| Influence | **Candidate generation** (E30 removes objects before the list exists), plus the side guard |
| Training dates / versions | Model JSON + `confidence_fit_summary.txt` in the *source* project (not in git) |

### E.2 Leakage pathways

| # | Pathway | Can test patients influence it? | Status |
|---|---|---|---|
| 1 | Parameter estimation | Only if a test patient was among `studies` | **Unverifiable** from the repo |
| 2 | Feature selection | E30's 30 features were chosen on M02–M11 | Same condition |
| 3 | Threshold selection | The E30 cut **and the E12–E25 thresholds** were set on M02–M11 | Same condition (**new: applies even without E30**) |
| 4 | Candidate generation | Yes, via 1–3 | Same condition |
| 5 | Dataset selection | Eligibility uses shown candidates only; E30 shapes "shown" | Same condition |
| 6 | Model version selection | `percival_gui` acceptance uses the locked test once per milestone; metrics are computed every cycle | **Procedural reuse** (§N.2) |

Leakage into PERCIVAL's locked test **occurred iff** some patient P satisfies all of:
- P ∈ E30's `studies` (or M02–M11);
- P is linked or re-imported into the Percival project;
- `_partition(P) == "test"`.

Re-imports under a new study code are matched by patient identity (MRN grouping in the identity vault), so this is checkable on the user's machine.

**Classification.**
- **Not demonstrated.**
- Until the check below passes, the v001/v002 test results are **"provenance incomplete — potentially contaminated through detector thresholds"**.
- Development estimates are unaffected for leakage purposes (they are optimistic for other reasons).

### E.3 Required evidence (read-only script, P0)

`tools/provenance_e30.py` (new, read-only, runs on the Mac, prints counts and hashed codes only):
1. Presence and sha256 of `review/confidence_model.json` and `ranker_model.json`, and `production_models.json` (source path, time).
2. `studies` of the model; `cut_method`; feature list.
3. Linked studies (`patients.json` cohort == "linked") and their identity-vault patient keys.
4. Patient keys of the M02–M15 source studies (if the source project is present), joined to Percival patient keys via the identity vault.
5. Partition of each joined patient (`_partition`) and the milestone log.
6. Output: a table {threshold source (E30 / E12–E25), n patients in test, n in development}. No identifiers leave the machine.

### E.4 Recommendation

- **Disable E30 in the upstream path now.** Change `PIPE_ENV` `CSS_CONF="0"` in a new build, which is a configuration change in `app/css_app.py:103`.
  - This is reversible: the `confidence_pct` column is still written when a model file exists.
  - It is justified on scientific grounds (a learned filter upstream of labels) independent of leakage.
- **Retain `confidence_pct` as a candidate-ranking / rule-margin feature only.** Note that its 30 inputs overlap NOX, so it is **not** added to NOX as a separate feature (double use). Its information is captured by the registry measurements.
- **Do not retrain E30.** Its function moves into PERCIVAL's candidate model.
- **Restore confidence in the E12–E25-based results** only after the §E.3 check shows zero test-partition overlap. Otherwise re-designate the overlapping patients as development and re-run acceptance on a fresh cohort.

---

## F. Revised mathematical architecture

### F.1 ALBUS: what `score_v4` measures [CODE]

```
d   = mean(−z) over object            (darkness, MAD units)
p   = median signed pial distance (mm)
τ   = median Hessian tube ratio (NaN → 0.5)
a   = median |e3 · n| alignment (NaN → 0.5)
t   = tram fraction (NaN → 0)
s4  = √max(d,0) · (0.25 + exp(−((p+0.5)/1.5)²)) · (1.25 − τ) · (0.5 + a) · (1 + t)
        · 0.5^[artifact zone] · 0.7^[midline zone] · 0.5^[S-I extent > 40 mm] · 0.3^[infratentorial]
```

- It is a **heuristic ranking score**: a fixed-coefficient log-additive model (Phase 1 §4.2).
- It is not a detection score: generation does not use it.
- It is not a probability.
- It mixes signal (d) and anatomy (p, a, t) with shape (τ).
- It is **interpretable only ordinally**, and its ordinal value is unestablished [REPORTED: AUC 0.33 held-out among shown objects].
- Inside PERCIVAL it enters as `MathRecalibration`: logit = a + b·log(s4 + 0.05), b ≥ SLOPE_MIN (`ml_component.py:151-164`).

### F.2 Feature dependency matrix (production inputs)

Source maps: Z = z-map (`detect_css.py:316-321`); SD = pial signed distance (`:285-292`); H = 3-D Hessian (`:507-533`); M = object mask; L = labels; V = vessel map; S = uScore decomposition.

| Measurement | Source | ALBUS s4 | E-rules | E30 | NOX | LUMOS | Relation |
|---|---|---|---|---|---|---|---|
| darkness_z | Z, M | **d** | E19 | ✓ | ✓ | (implicitly: minIP channel) | **Identical** in s4 / E30 / NOX |
| darkness_z_p10, dark_frac_z3 | Z, M | | | | ✓ | | Derived from the same Z (highly correlated with darkness_z [HYP, ρ > 0.8]) |
| x2_core_contrast_nu | S | | | | ✓ | | Darkness of the core (different normalisation) — same construct |
| edge_contrast | Z, M ring | | E9, E18 | ✓ | ✓ | (implicitly) | Identical E-rule / E30 / NOX |
| dark_cv | Z, M | | | ✓ | ✓ | | Identical E30 / NOX |
| region_z | Z, L | | | | ✓ | | Regional darkness |
| pial_dist_mm | SD, M | **p** | E5, E7, E15 | ✓ | ✓ | (patch frame from SD) | Identical s4 / rules / E30 / NOX |
| cortex_frac | L, M | | E7, E17, E21 | ✓ | ✓ | | Identical |
| bank_frac, surface_contact_frac_1mm, csf_adjacent_frac | SD, L | | | (bank) | ✓ | | Derived from the same SD — highly correlated with pial_dist [HYP] |
| tube_ratio | H | **τ** | E5 | (struct) | ✓ | | Identical s4 / rule / NOX |
| surface_alignment | H, SD | **a** | | (struct_surf_cos) | | | Only in s4 (and the E30 analogue) |
| tram_frac | M, SD | **t** | E5–E7, E17 overrides | ✓ | ✓ | | Identical |
| flatness_3d, sphericity, elongation_3d, struct_thick_mm, cand_radius_med_mm, log_volume | M | | E4, E12, E20 | ✓ (size) | ✓ | **Footprint channel** | Same mask → mutually correlated; LUMOS footprint encodes them |
| tortuosity | M skeleton | | | | ✓ | | |
| vessel_wm_mm, x1_vessel_continuity_mm, local_cont_max_mm, local_branch_points | V, M | | E6 | ✓ | ✓ | | x1 and vessel_wm are two implementations of one construct |
| x5_extracranial_mm, skull_frac | S / brain mask | | E15, E19–E21 | | ✓ | | Same construct (extracerebral continuation) |
| rel_height, sulcal_depth_mm | Affine, L | | E3, E8 | ✓ | ✓ | | Position |
| dual_contact_frac | L | | E25 | ✓ | ✓ | | Identical |

**Consequences:**
- The PERCIVAL stack's three "independent components" are not independent.
- The rules act as hard pre-selection on features NOX then models, which produces selection-induced **range restriction**. Among shown objects, the features used by the rules carry less discriminative signal than they do in the population. This is a plausible explanation of the P006 observation that "veins were darker than cSS among candidates" (a Berkson-type selection effect) [HYP].

### F.3 LUMOS inputs

`cnn.patch_maps` (`cnn.py:37-56`) builds three channels:
1. minIP of SWI/median along the surface normal;
2. mean along the normal;
3. **fraction of the object mask along the normal (footprint)**.

The frame (u, v, n) comes from `pial_sd` (T1 surface), the patch centre from the object, and the object from ALBUS (core or extent outline).

LUMOS therefore depends on ALBUS through four routes:
- **Centring** — necessary for any candidate classifier; acceptable.
- **The footprint channel** — the shape and size NOX already measures; redundant, and a channel for shortcut learning.
- **The surface frame** — anatomy context; registration-dependent.
- **Which objects exist** — selection.

Expected effects of each input design:

| Input design | Localisation | Leakage / shortcut risk | Duplication with NOX |
|---|---|---|---|
| Image-only, centred patch | From centring | Lowest | Lowest |
| Image + candidate mask | Better delineation | **Missed-mark positives have masks built differently** (dark voxels inside a drawing / prism, `patches.extract_marks`) → mask statistics can predict y = 1 for marks. There is **no origin-AUC check** for LUMOS (only `no_harm` on candidates, `meta.py:223`). | High (shape) |
| Image + anatomy context (pial SDF channel) | Better (surface relation) | Registration error | Moderate (pial distance) |
| Image + detector segmentation (extent) | As mask | As mask | High |

**[REPORTED]** No real-data footprint ablation exists (IMPLEMENTATION_REPORT row 27: OPEN).

### F.4 PERCIVAL: exact fusion [CODE]

Inputs per candidate (`meta.Components.predict`):
- `Z.math = a_m + b_m·log(s4 + 0.05)`
- `Z.char = f_NOX(X_char)`: L2 logistic / GBT / forest; median imputation; NaN if every feature is missing
- `Z.image = f_LUMOS(maps)`, with test-time augmentation (mirror); NaN without a patch
- `Z.rel_*`

Meta-models (`meta_inputs`):
- M2: β·[Z.math, Z.char, Z.image, 1{char missing}, 1{image missing}] with NaN → training median (PenalizedLogistic pre-transform), λ = 1e-2.
- M3: M2 + spread = sd(Z), gap = max − min; λ nested.
- M4: Z with NaN → 0, missing indicators, three REL signals, three pairwise |gaps|; λ nested.
- M5: 150 boosted stumps.
- `equal_mean`: nanmean(Z).
- `math_only`: monotone IRLS on Z.math.

Selection: `validation.select_kind` (fold-stratified AUC; simplest within one paired SE).

Calibration (`validation.calibrate`):
- Common slope b with one intercept per fold, ridge λ = 1 on b, slope ≥ SLOPE_MIN.
- Then the intercept is refitted on all development candidates with b fixed.
- p = σ(a + b·meta_logit). Score = 100·p.
- Ensemble sd from 20 bootstrap meta-models (components fixed).

Bands: red if p < max{t: sens ≥ 0.95}; green if p ≥ min{t: spec ≥ 0.90} (development OOF).

Status: `insufficient` (no learned component), `review` (QC insufficient or ≥ 2 abstention triggers), `uncertain`, `reliable`.

**Evidence counted more than once:**
- darkness, pial distance, tubularity and tram via Z.math and Z.char;
- shape via Z.char and the LUMOS footprint;
- reliability via M4 inputs *and* the status logic.

**Missing data:** imputing a missing component's log-odds with the training median is reasonable, but it is confounded with missingness mechanisms (no T1 → SWI-only SynthSeg route → different measurement quality). The indicators partly absorb this.

### F.5 Proposed dependency graph

```mermaid
flowchart LR
  subgraph RAW[Images + metadata]
    SWI[SWI / GRE magnitude] ; PH[phase?] ; T1 ; FL[FLAIR] ; META[protocol: B0, TE, voxel, vendor, SWI/GRE]
  end
  subgraph ALBUS[ALBUS: objects only]
    OBJ[objects + generation trace + rule-margin vector m_r]
  end
  subgraph NOX[NOX registry: one source per measurement]
    MEAS[measurement table: id, value, unit, category, reliability state]
  end
  subgraph LUMOS[LUMOS: image only]
    PATCH[centred native patch, no mask] --> LOG[image logit, OOF]
  end
  subgraph PERCIVAL[PERCIVAL: one decision model]
    CAND[candidate p]; LES[lesion p]; HEM[hemisphere]; PAT[patient p]; UNC[uncertainty + completeness]
  end
  SWI & T1 & FL & PH --> ALBUS
  ALBUS --> MEAS
  META --> MEAS
  SWI --> PATCH
  OBJ -. centroid only .-> PATCH
  MEAS --> CAND
  LOG -. only if conditional value shown .-> CAND
  CAND --> LES --> HEM --> PAT
  MEAS --> UNC
```

Rules:
1. Each measurement has **one implementation** in the registry. Duplicates (x1 vs vessel_wm, x5 vs skull_frac, x2 vs darkness_z) are resolved by reproducibility.
2. **ALBUS emits no evidence score.** It emits rule-margin features mᵣ = signed distance to rule r's threshold (in the rule's units), which the registry holds like any other measurement.
3. **LUMOS gets no mask and no NOX measurement.**
4. **Reliability never enters the probability.** It enters intervals and abstention.

### F.6 Fusion model choice by sample size

| Effective patients with cSS in development | Model | Why |
|---|---|---|
| < ~20 | **No learned fusion.** Report NOX-registry descriptive results; rank by a pre-specified, physics-signed logistic with **fixed weakly-informative priors** (Bayesian logistic, sign constraints from the cSS definition). | Estimation is not stable. Priors encode the definition transparently. |
| ~20–60 | **Penalised logistic** (ridge or group lasso by domain), ≤ ~5–8 df, patient-clustered CV; or Bayesian logistic with hierarchical shrinkage | Riley-type limits (§N.3) |
| ~60–200 | Penalised GAM (smooth terms for 2–3 key measurements, ≤ 4 df each), protocol random intercept | Non-linearity becomes estimable |
| > ~200, ≥ 3 protocols | Gradient boosting (monotone constraints), a hierarchical model, or a LUMOS intermediate fusion | Interactions estimable |

These bands are [PLAN]. Move between them only when a nested paired comparison favours the richer model (Δ log loss CI < 0).

---

## G. Improved ALBUS design

**Principle:** ALBUS **generates and describes**. It does not decide that a lesion cannot exist.

### G.1 Generation (high recall, native resolution)

| Element | Design | Rationale |
|---|---|---|
| Darkness | Keep the 2-pass local reference and z (`detect_css.py:299-321`). Add a local MAD (heteroscedasticity). | Proven; scale-free |
| Ridge, native in-plane | 2-D Sato/Frangi at mm scales on **native** slices (as now) | Respects in-plane resolution |
| Ridge, through-plane | Anisotropic 3-D Hessian with σ_axis ≥ ½·spacing_axis, on the **native** grid; computed only when spacing_z ≤ 2× in-plane (otherwise recorded as unavailable) | No interpolation claims |
| Surface-oriented seed (new) | For each pial vertex (recon-all route): min of the SWI sampled along the normal at −1…+2 mm → surface map; dark connected patches on the mesh (geodesic connectivity) → seeds | Orientation-invariant relative to anatomy; detects sheets parallel to the slice plane (finding 1) as dark *patches* on the surface |
| Seed threshold | z threshold plus a ridge response normalised by its MAD in normal cortex (replaces the shell percentile) | Comparable across scans |
| Union | Objects from any seed source, with provenance bits (extend `work/ID_gen.nii.gz`) | Traceable fate |
| Grouping | Merge pieces connected **on the pial surface** within the same sulcus (geodesic gap ≤ g mm), replacing Euclidean 3 mm / 5 mm + label merging | Joins tram-track banks; avoids chaining veins across sulci |

Experimental evidence available: ridge3p (orientation-fair ridge) A/B on 56 real studies found 0 newly covered missed marks [REPORTED]. Arm E of §D.3 plus pathway-A lesions decides whether the surface seed adds lesions. **No adoption without that.**

### G.2 Hard exclusions kept

Only these remain hard:
- E1 (revised: inside infratentorial labels);
- E16;
- outside the brain mask by more than a geometric margin;
- registration failure as a *study-level* stop (already exit 5);
- possibly E22 after measurement.

Everything else becomes rule-margin features mᵣ.

### G.3 Prioritisation and workload control (no sensitivity penalty)

- **Order:** by PERCIVAL candidate probability. Before a model exists, order by a transparent prior score (F.6 row 1).
- **Display budget:** the reviewer sees the top K per study (K set from measured reading time; [DESIGN]), then a collapsed **"below budget" list that is always accessible**.
- **Workload–sensitivity curve:** sensitivity *as a function of K* is measured on reference lesions (FROC at study level). The budget is chosen on that curve, so the sensitivity cost of the budget is **known and reported**, not hidden.
- **Audit sample:** a random 5–10 % sample of below-budget and rule-flagged objects is shown blinded (rule hidden) in every review. The existing `--audit` / `AUDIT_ON` machinery in `review_web.py` gives a continuous, design-based estimate of residual misses.

### G.4 Segmentation and extent

- Keep albus-extent/1.1. The 5 mm limit is to be decided by the **independent outline study** (`docs/percival_app/OUTLINE_STUDY.md`, two blinded readers, from scratch).
- Report extent as pial area plus sulcal set.
- In counterfactual arms the extent must be recomputed per arm (excluded objects are barriers).

---

## H. Improved NOX design

### H.1 Measurement registry (`uengine/percival/registry_measurements.py`, new; or extend `feature_schema.py`)

Each entry: `id, version, definition (formula), source maps, unit, category (C.1), acquisition dependence, reliability rule (reliable / acquisition_limited / unavailable), reproducibility (ICC with CI, perturbation spec), domain, implementation reference (file:function), tests`.

### H.2 Core registry, version 1 (≤ 14 measurements, ≤ 7 domains)

| Domain | Measurement | Definition | Unit |
|---|---|---|---|
| Signal | Attenuation A | 1 − median(I_obj)/I_ref | — |
| Signal | Darkness z (p10) | −P10 of z over the object | MAD units |
| Signal | Edge contrast | median z(ring 1–2 mm) − median z(object) | MAD units |
| Surface relation | Pial distance | Median signed distance | mm |
| Surface relation | Bank share | Share within −2.5…+1 mm of the pial surface | — |
| Surface relation | Tram | Two surface pieces on opposite banks (surface route) | — |
| Sheet vs tube | Tube ratio | Median \|λ2/λ3\| | — (acquisition_limited on thick slices) |
| Venous | Venous continuation | Continuation length into WM / to a sinus (one implementation: x1 or vessel_wm, chosen by ICC) | mm |
| Extracerebral | Extracerebral continuation | x5 or skull_frac (one) | mm or — |
| Position | Midline proximity, skull-base share, relative height | As E13/E24/E3 inputs | mm / — |
| Extent | Pial area covered; geodesic length | Surface route | mm², mm |
| Orientation | cos²θ to B0 | Pial normal · scanner z | — |
| FLAIR | FLAIR CSF z | As now | MAD units |
| Phase | Phase polarity t | `mimic_rules` | — (unavailable if no phase) |
| Rule margins | mᵣ for retained-as-soft rules | Signed distance to the threshold | Rule units |

**Admission order:**
1. definition and implementation exist with a test;
2. reproducibility (ICC under the `uscore/perturb.py`-style perturbation: registration shift ±1 mm, noise, segmentation threshold ±0.25 z);
3. domain representative chosen by reproducibility, not discrimination;
4. then the NOX-37 framework (nested, Holm) decides discrimination.

Everything else stays recorded (SHADOW).

### H.3 3-D morphology

- Use surface-based descriptors (pial area, geodesic length, surface pieces) as primary.
- Volumetric descriptors only when spacing permits (`shape3d` states).
- No shape-embedding component.

---

## I. Improved LUMOS design

| Item | Design |
|---|---|
| Representation | **Native 2.5-D**: the object's 5 native slices, in-plane resampled to 0.5 mm over 32 mm (already extracted: `patches.py` NATIVE, css-patch/2.0), plus optionally the surface-aligned maps **without** the footprint channel |
| Channels | SWI (magnitude) only. Optional context channel: pial SDF from T1 (arm only). |
| Models (simplest first) | PixelLogistic → SmallCNN (as now) → multi-view (axial + surface-aligned). 3-D CNN only on isotropic acquisitions and only under §F.6 |
| Marks | Missed-mark positives admitted only after an **origin-AUC check on the image representation** (can a model tell mark patches from candidate cSS patches? AUC ≤ 0.6 [DESIGN]). With the footprint removed this risk falls. |
| Pre-training (P3) | Self-supervised (contrastive) on unlabelled candidate patches (thousands available) — SHADOW |
| Uncertainty | TTA spread (keep) + ensemble only if it improves log loss |

**Ablation design (nested patient CV, identical folds, paired Δ log loss + Δ Brier + calibration slope, patient-cluster bootstrap):**

| Arm | Inputs |
|---|---|
| 1 | ALBUS (s4 recalibrated) |
| 2 | NOX registry |
| 3 | LUMOS image-only |
| 4 | ALBUS + NOX |
| 5 | ALBUS + LUMOS |
| 6 | NOX + LUMOS |
| 7 | All |
| 3b / 6b | LUMOS with footprint (current) — measures the footprint's contribution |
| 3c | LUMOS + pial SDF context |

**Decision:** LUMOS enters production iff arm 6 beats arm 2 (CI of Δ log loss < 0) **and** arm 6 ≈ 6b (the footprint is not needed). ALBUS stays out of the stack iff arm 4 ≈ arm 2.

---

## J. Improved Percival design

### J.1 Levels and their definitions

| Level | Unit | Target | Model |
|---|---|---|---|
| Candidate | ALBUS object | Expert call cSS vs not (eligible labels) | Penalised / Bayesian logistic on the registry (+ LUMOS) — §F.6 |
| Lesion | Adjudicated lesion; automated grouping = objects connected on the pial surface within one sulcus | Lesion is cSS | p_lesion = calibrated function of member probabilities: logistic on (max p, member count, area). Not noisy-OR (miscalibrated: TAL Rev 2 CITL ≈ +3.4 [SYN]). |
| Hemisphere | Hemisphere | Any cSS; sulcal count / grade | Logistic on (max p_lesion, Σ area of p > t, n sulci of p > t) fitted at hemisphere level; grade via `score_css` on lesions above t |
| Study | Examination | Any cSS | From hemispheres (max-based, calibrated at study level) |
| Patient | Patient (≥ 1 study) | cSS present | = study model on the reference study; longitudinal rules [DESIGN] |

A multiple-instance-learning formulation (attention pooling) is a P3 SHADOW alternative once candidates per patient and patients are numerous.

### J.2 Score semantics

- **Candidate score** = 100 × P̂(designated expert reference calls this ALBUS candidate cSS | candidate, development case-mix). It is a calibrated **conditional** probability, shown as "Candidate confidence (calibrated)". It is labelled conditional on detection and on the development mix.
- **Patient / hemisphere** outputs are shown as probabilities **only** after level-specific calibration with a slope CI inside the display gate [DESIGN]. Before that they are labelled "research score (not a probability)".
- Remove the ridge on the calibration slope (λ = 0). With too few data, **do not display** rather than shrink.

### J.3 What every output must show

- Point value + 80 % interval:
  - full-pipeline patient-cluster bootstrap (component refits included) for candidates;
  - Wilson/Beta interval for patient outputs.
- **Completeness panel** (new). For the study and each hemisphere:
  - share of cortex inside the search zone;
  - share in skull-base / artefact-flagged zones (soft-ruled);
  - QC status and registration;
  - missing sequences (T1, FLAIR, phase);
  - slice thickness class;
  - reviewer completeness attestation.
  - **A high score never hides an incomplete examination.** "cSS present" can be high while "cSS absent" can never be asserted for an incompletely assessed hemisphere.
- Missing information, abstention triggers (reliability), and component disagreement (only between genuinely distinct sources: NOX vs LUMOS-image-only).
- Supporting measurements in physical units, with reference percentiles among expert-confirmed cSS and mimics.

---

## K. Pensieve and Shadow redesign

### K.1 Pensieve

| Change | Detail |
|---|---|
| One schema | Merge `pensieve.py` and `pensieve_index.py` into one SQLite schema. Authoritative tables: studies, patients (pseudonymous key), runs (detector/preprocessing versions), objects, measurements (registry id + version), labels (reader, phase A/B, blinding state, attestation), lesions (reference), predictions (model + run), datasets (content hash), partitions (hash + seal), experiments, approvals |
| Immutable files stay the record | Ledgers, snapshots, model JSON; the DB indexes them by sha256 |
| Training-run record (new) | Code commit, detector sha, registry versions, dataset manifest hash, partition hash, environment lock (conda list hash, FreeSurfer 8.2.0, dcm2niix version), seeds, metrics, artefacts |
| Migration | Additive: new tables first, backfill from both old schemas, compare counts, switch readers, keep old tables read-only for one release (rollback = point readers back) |

### K.2 Shadow governance

```
Hypothesis (pre-registered: plan file + sha in Pensieve, before data)
  → Experiment (dev folds only; lockbox physically unavailable to the Shadow runner)
  → Reproducible evidence (run record; rerun-equality test)
  → Independent validation (next milestone's fresh cohort, or a pre-declared internal hold-out within development)
  → Approval (named person + typed phrase, as in component_registry)
  → Production integration (new versioned release; regression panel; rollback = registry rollback)
```

- Shadow may propose new exclusion criteria only as *rule-margin features*, never as hard rules.
- Proposals that change ALBUS require the §D.3 lesion-level non-inferiority.

---

## L. Ground-truth framework

| Element | Design | Repository support |
|---|---|---|
| Phase A — independent free read | Expert reads the whole scan without candidates or AI. Marks every lesion (pen / 3-D outline), grades each hemisphere (0/1/2), attests completeness per hemisphere (all cortex reviewed; image quality adequate / limited / non-diagnostic) | `reference_audit/ws_prepare.py` (whole-scan packets), annotation schema |
| Phase B — candidate-assisted | Then ALBUS candidates are shown (scores hidden). Each is called; new lesions found in B are marked "found in B" (measures the AI-assist effect) | `review_web.py` blind read |
| Second reader | Independent phase A on a **pre-specified random subset** (size by κ precision, §N.3) and all lockbox cases | `reference_audit/agreement.py` |
| Adjudication | Third expert, or consensus, for disagreements at lesion and hemisphere level; provenance retained | eligibility "adjudicated" class |
| Uncertain labels | "Probable" kept as a separate class. Primary analyses on definite; sensitivity analyses on definite + probable. Never coerced to negative. | eligibility UNCERTAIN |
| Explicit negatives | A hemisphere is negative only with a phase-A attestation and grade 0 | new attestation field |
| Incomplete examinations | Hemisphere flagged non-assessable; excluded from specificity, reported | new |
| Missed lesions | A phase-A lesion with no candidate = generation miss; phase-B-only lesions recorded separately | `label_missed.py`, `patches.mark_fate_now` |
| Agreement metrics | κ (lesion-level detection agreement via matched lesions, hemisphere grade weighted κ, patient status), with patient-cluster bootstrap CIs | `agreement.py` (already has cluster CIs) |
| Lost marks (pre-2026-11-25) | Studies flagged "missed-lesion search incomplete"; excluded from sensitivity denominators until re-read in phase A | — |

---

## M. Training strategy

| Stage | Entry criteria | Data / labels | Method | Validation | Exit | Failure |
|---|---|---|---|---|---|---|
| A. Measurement validation | Pinned preprocessing | Development studies; no labels needed for reproducibility; phantoms | Geometry checks (affine, orientation), QC, registration error distribution, ICC of each registry measurement under perturbation | ICC with CI; phantom recovery | Registry v1 frozen with reliability states | A core measure with ICC lower bound < 0.5 [PLAN] → redefine or drop |
| B. Detection optimisation | Stage A; phase-A reference lesions on development patients | Lesion-level reference | FROC tuning of ≤ 4 generation parameters (z, normalised ridge threshold, grouping gap, surface seed on/off) by nested patient CV; §D.3 results define hard vs soft | Lesion sensitivity vs FP/study with cluster CI; non-inferiority vs production | ALBUS vN frozen; workload curve published | Non-inferiority fails → keep the production generator |
| C. Quantitative characterisation | B frozen | Candidate labels (eligible) | Domain-level ablation of registry measurements (NOX-37 framework, nested, Holm) | Paired Δ log loss CI | Registry subset for the model | No domain adds information → model on the pre-specified prior only |
| D. Image learning | C frozen; image patches for candidates | Candidate labels | §I arms | Nested paired comparison vs arm 2 | LUMOS adopted or kept in Shadow | No conditional value → Shadow |
| E. Integration | C (+ D) | OOF component predictions **from the same outer folds** (already implemented: shared folds) | Candidate model (§F.6) → lesion / hemisphere / patient models fitted on OOF candidate probabilities | Nested; calibration per level | Model vN candidate | Calibration slope CI excludes 1 → do not display that level as a probability |
| F. Calibration and independent validation | Frozen model + analysis plan hash | Sealed lockbox (§N) | One opening | Pre-registered metrics | Report (TRIPOD+AI) | Below pre-declared non-inferiority → not promoted; the cohort is spent; a new cohort is needed |
| G. Controlled improvement | Released vN | New development data; Shadow proposals | §K.2 | Regression panel + nested paired comparison | vN+1 candidate | Regression on the panel → reject |

Fusion never sees in-sample component predictions. `component_oof` and the shared folds already guarantee this; keep it.

---

## N. Statistical validation

### N.1 Two cohorts

| | A. Consecutive representative | B. Enriched reference |
|---|---|---|
| Sampling | All eligible patients over a period (e.g. a CAA clinic or memory clinic referral stream) | Selected cSS-positive patients with varied extent/location + mimic-rich negatives (veins, CMB, calcification, artefact) |
| Supports | Patient-level sensitivity *and* specificity at real prevalence, PPV/NPV, FP per exam in practice, calibration-in-the-large | Lesion-level sensitivity by stratum (orientation, lobe, size, slice class), FROC, rule-loss estimates, specificity against hard mimics |
| Does not support | Rare-stratum sensitivity (too few) | PPV/NPV, prevalence-dependent calibration |
| Role | **Lockbox** (final) | Development reference audits; internal validation; rule experiments |

A balanced 30 + 30 cohort is an *enriched* cohort. It must not be used for PPV, NPV or calibration-in-the-large.

### N.2 Lockbox

1. **Definition before collection:** inclusion criteria, period, n (precision-based), analysis plan, primary metrics and non-inferiority margins. Commit the plan; its sha256 goes into Pensieve.
2. **Sealing:** patient keys stored hashed (salted), in a separate encrypted file (existing `keystore.py`, separate key).
   - The app's training, Shadow and eligibility code receive only `partition == "lockbox"` and **cannot load images, labels or measurements** for these patients.
   - Reading is done by experts in phase A/B; labels are written to a sealed store.
3. **Change required:**
   - Remove `evaluate_test` from `meta.train_cycle` (`meta.py:816-822`) and replace it with an *internal validation* set (development patients held out by design) for early warning.
   - Test evaluation becomes a separate CLI `tools/lockbox_evaluate.py`. It requires: frozen model hash, plan hash, a named person, and a log entry. It refuses a second run for the same plan.
4. **Detector freeze:** lockbox studies are processed with the frozen ALBUS version only, after the freeze. No candidate-list optimisation may look at them.
5. **The current test group** (9–15 patients, consulted for M1 and M2 and outcome-balanced) is re-designated **internal validation**.

### N.3 Metrics, confidence intervals and precision planning

| Task | Metric | CI |
|---|---|---|
| Candidate detection (generation) | Retained reference lesions / reference lesions | Patient-cluster bootstrap |
| Lesion detection | FROC (sensitivity vs FP/exam); sensitivity at the budget K | Cluster bootstrap |
| Lesion classification | Log loss, Brier, AUC, calibration slope / intercept | Cluster bootstrap |
| Segmentation | Dice, HD95, surface-area error vs **independent** outlines | Bootstrap by patient |
| Hemisphere | Sensitivity / specificity for involvement; weighted κ for grade | Wilson / bootstrap |
| Study / patient | Sensitivity, specificity, PPV/NPV (cohort A only), AUC, calibration | Wilson / bootstrap |
| Reference reliability | κ (lesion, grade, patient) | Cluster bootstrap |

**Precision planning [RUN]**
- Wilson CI half-width for sensitivity:
  - at s = 0.9: n_pos ≈ 34 (±0.10), 63 (±0.075), 141 (±0.05);
  - at s = 0.8: n_pos ≈ 60, 107, 245.
  - Example: 27/30 gives 0.74–0.97.
- Zero-event upper bounds (one-sided 95 %): 0/30 → 9.5 %, 0/60 → 4.9 %, 0/100 → 3.0 %, 0/300 → 1.0 %. This applies to per-rule lesion loss and to audit samples.
- Riley criterion (i) for a prediction model (shrinkage 0.9). These are **independent units**; candidates within a patient count for less.
  - Prevalence 0.3 and anticipated R²cs at 30 % of maximum (0.21): p = 5 parameters → n ≈ 187 (56 events); p = 8 → 299 (90 events); p = 30 → 1,119 (336 events).
  - At 15 % of maximum: roughly double.
  - The present 30-feature NOX model is therefore 1–2 orders of magnitude short. A ≤ 5-parameter model is the realistic first target.

All of these are [PLAN]: they depend on anticipated R² and prevalence. Re-estimate them with a learning curve after Stage C.

**Development estimates:** nested patient-grouped CV (`percival/nested.py`) is the headline. Single-level OOF is labelled "selection basis".

---

## O. Remove / replace / merge / add matrix

| # | Item (files) | Class | Current | Proposed | Dependencies | DB migration | Back-compat | Tests | Expected benefit | Risk | Rollback |
|---|---|---|---|---|---|---|---|---|---|---|---|
| O1 | E30 upstream (`app/css_app.py:103`) | REMOVE (disable) | `CSS_CONF="1"` | `"0"`; `confidence_pct` still recorded | none | none | Lists change only where E30 removed objects (they reappear) | Phase 1 detection tests; check side guard unused | Removes the learned upstream filter | More candidates per study | Set "1" again |
| O2 | Rule predicates (`scripts/albus_rules.py` new) | ADD | Inline in `detect_css.py` | Pure module + parity test | — | none | `detect_css.py` unchanged in P0 | 100 % first-match parity on existing lists | Enables counterfactuals | Parity drift | Delete the module |
| O3 | Counterfactual runner (`reference_audit/tools/rule_counterfactual.py`) | ADD | — | §D.3 | O2, clone logic from `app/albus_redetect.py` | none (files) | — | Clone isolation test (live files hash unchanged) | Measured rule loss | Disk/time | — |
| O4 | E30 / threshold provenance (`tools/provenance_e30.py`) | ADD | — | §E.3 | identity vault | none | — | Synthetic identity fixture | Leakage verdict | Exposes identifiers if misused → counts/hashes only | — |
| O5 | Test evaluation in training (`meta.py:816-822`, `percival_gui.py`) | REPLACE | Computed every cycle | Internal validation in cycle; lockbox CLI | N.2 | Add `partitions.sealed` | Old models keep their `test` block (labelled historical) | Cycle never touches lockbox (adversarial leakage test extended) | True lockbox | User workflow change | Re-enable flag |
| O6 | Hard rules E2–E9, E12–E15, E17–E21, E24, E25, E27 (`detect_css.py`) | REPLACE → soft (after O3 results) | Hard first-match | Rule-margin features; hard only E1 (revised), E16, G4, (E22) | O3 evidence | measurements table | Detector version bump; old lists kept | P006 regression panel; lesion non-inferiority | Recovered sensitivity | More FP; workload | Detector version rollback |
| O7 | E9 / E26 | REMOVE | Dead / inert | Delete paths | — | — | No output change | Identity of outputs on regression studies | Clarity | — | git revert |
| O8 | `score_v4` as evidence (`meta.py` INDEP) | REMOVE from stack | `math` component | ALBUS only orders before a model exists; acceptance keeps "AUC ≥ ALBUS" as a comparator | O9 | — | Old models load (math ignored if absent) | Ablation arm 4 vs 2 | Removes collinearity | — | Registry rollback |
| O9 | NOX registry (`uengine/percival/registry_measurements.py`, `feature_schema.py`) | REPLACE | 30 columns | ≤ 14 measurements, versioned, ICC-gated | Stage A | measurements table + registry version | Old models keep `char_cols` | Registry unit tests; ICC runner | Identifiable model | Lost signal → NOX-37 framework decides | Registry v000 |
| O10 | Attenuation index, orientation, protocol record | ADD | — | §C | metadata | columns | — | Phantom test of A; affine tests of cos²θ | Acquisition-aware validation | — | — |
| O11 | LUMOS footprint channel (`cnn.py`) | EXPERIMENT → REMOVE if arms agree | 3 channels | Image-only native 2.5-D | O5, I-ablation | model `channels` field | Old models declare channels | Ablation; origin-AUC for marks | Independence | Lower AUC | Keep the 3-channel family |
| O12 | LUMOS marks origin check (`meta._with_marks`) | ADD | `no_harm` only | Origin AUC on image representation | — | — | — | Synthetic shortcut test (marks with distinct mask must be refused) | Prevents shortcut | Fewer positives | Flag |
| O13 | Meta families M3/M4/M5, REL in probability (`meta.py`) | SIMPLIFY | 6 families | Candidate model §F.6; REL → status only | O8, O9 | — | Old models load | Nested comparison | Stability | — | Registry rollback |
| O14 | Calibration ridge (`validation.calibrate`) | IMPROVE | λ = 1 on slope | λ = 0 + display gate | — | — | — | Calibration tests on synthetic | Honest calibration | More "not shown" | Parameter |
| O15 | Hierarchical outputs (`uengine/percival/levels.py` new; `score_css.py` lesion grouping) | ADD | Candidate only (+ max-based patient metric) | §J | O9, lesion grouping | lesions, predictions(level) | Candidate score unchanged in meaning | Level-calibration tests | Research-question alignment | Complexity | Feature flag |
| O16 | Completeness panel (`review_web.py`, `percival_view.js`) | ADD | — | §J.3 | Attestation field | labels.attestation | — | UI test | Prevents false reassurance | — | Hide panel |
| O17 | Phase-A/B protocol + attestation (`review_web.py`, `reference_audit`) | ADD (promote) | Optional package | Default for reference and lockbox cohorts | — | labels.phase | Old labels = "phase unknown" (not primary GT, already handled) | Blind-gate tests | Valid reference | Reader time | — |
| O18 | Pensieve merge (`pensieve.py`, `pensieve_index.py`) | MERGE | Two schemas | One + run records | — | **Yes** (additive, backfill) | One release dual-read | Migration count-equality test | Integrity | Migration bugs | Readers to old tables |
| O19 | Orphans `uengine/albus.py`, `nox.py`, `lumos.py`, `shadow.py` | REMOVE (move to `legacy/`) | Unused | — | Import check | — | — | Full import smoke test | Clarity | Hidden importer | git revert |
| O20 | `unified_fusion.py`, `characteristics_component.py`, `math_component.py`, `prototype/` | EXPERIMENT-only | Used by harnesses | Mark experimental | — | — | — | — | Clarity | — | — |
| O21 | uScore model / ranker (`unified_score/uscore/model.py`, `train_ranker.py`, `rank_candidates.py`) | REMOVE models, keep x1/x2/x5 extractors | Separate learned scores | Registry measurements | O9 | — | — | — | Fewer models | — | Revert |
| O22 | `phase_to_radians` range (`css_common.py:370`) | IMPROVE | Observed min/max | DICOM-declared range from the sidecar | — | — | Only E10/reviewer | Unit test with a partial-range phase | Correct phase scale | — | Revert |
| O23 | Surface-oriented seed + geodesic grouping (`detect_css.py` → new `albus_surface.py`) | EXPERIMENT (P1/P2) | — | §G.1 | recon-all route, O3 | — | Detector version bump | FROC by orientation bin; regression panel | Orientation-invariant recall | Registration dependence | Disable seed |
| O24 | Ridge threshold normalisation | EXPERIMENT | Shell percentile | MAD-normalised | O3 arm E | — | Version bump | As above | Cross-scan comparability | — | Revert |
| O25 | Self-supervised LUMOS pretraining; QSM; TAL estimator | EXPERIMENT (P3) | — | Shadow | Phase / multi-echo inventory | — | — | Pre-registered | — | Cost | — |

**Independent** (can be done in any order): O1, O2, O4, O7, O12, O14, O19, O22.

**Coordinated** (need the redesign sequence): O3 → O6 → O23/O24; O9 → O8 → O13 → O15 → O16; O5 + O17 (lockbox + protocol); O18 (Pensieve) before O15 writes level predictions.

---

## P. Prioritised roadmap

**P0 — Scientific validity and leakage prevention** (no model training)

| WP | Content | Files |
|---|---|---|
| P0.1 | Provenance check E30 + E12–E25 (O4); disable E30 upstream (O1) | `tools/provenance_e30.py`, `app/css_app.py:103` |
| P0.2 | Rule predicate module + parity (O2) | `scripts/albus_rules.py`, `tests/test_albus_rules_parity.py` |
| P0.3 | Counterfactual runner (O3); run arms A–E on all studies with phase-A reference (initially incidental marks = floor) | `reference_audit/tools/rule_counterfactual.py` |
| P0.4 | Lockbox redesign (O5); re-designate the current test group as internal validation; write the lockbox plan | `meta.py`, `percival_gui.py`, `tools/lockbox_evaluate.py`, `docs/` plan |
| P0.5 | Reference protocol default for reference and lockbox cohorts (O17); completeness attestation | `review_web.py`, `reference_audit/` |
| P0.6 | Cohort inventory (phase, echoes, B0, TE, vendor, slice thickness; counts only) | `tools/cohort_acquisition_inventory.py` |
| P0.7 | Correct the Phase 1 report's withdrawn statements (B.1 rows 3, 8, 10, 16) by addendum | `audit/` |

**P1 — Detection and measurement correction**
- O6 (soft rules, driven by P0.3 evidence), O7, O10, O9 registry v1 with ICC (Stage A), O16 completeness panel, O22.
- O23/O24 as experiments evaluated by FROC.

**P2 — Model architecture and training**
- O8, O13, O14, O11 + O12 (LUMOS ablation), O15 hierarchical outputs, O18 Pensieve merge, O21.
- Stages B–E.

**P3 — Advanced research (Shadow, pre-registered)**
- Surface-seed detector at scale; multi-view LUMOS; self-supervised pretraining.
- TAL estimator and QSM, conditional on the P0.6 inventory; MIL attention pooling; Bayesian hierarchical protocol models.

**P4 — Optimisation**
- Runtime (native-grid filtering cost), memory scheduler integration, GUI simplification (O19/O20 clean-up), reviewer ergonomics for phase A.

---

## Q. Acceptance criteria per milestone

| Milestone | Measurable test |
|---|---|
| P0.1 | Script output exists on the Mac; a table of overlap counts; if overlap > 0, affected test patients re-designated and logged. E30 disabled: `manifest.json` shows `CSS_CONF=0`; no `E30@` reasons in new lists. |
| P0.2 | `first_match` reproduces production `reason` for 100 % of objects across all available studies (counts reported). |
| P0.3 | Live project fingerprints unchanged (sha256 of `review/`, `work/` before/after). Arm tables per study. Rule-level ΔL_r, ΔFP_r with CIs. Report states "floor" if no phase-A lesions. |
| P0.4 | `train_cycle` contains no lockbox access (static test + adversarial test extended). `lockbox_evaluate` refuses without a plan hash and a frozen model hash, and refuses a second run. |
| P0.5 | Phase-A reads produce lesion masks, hemisphere grades and attestations; blind gate shows no AI output before phase A completes (test). |
| P1 registry v1 | Every measurement: definition, unit, category, implementation, test, ICC with CI on ≥ the development set. Duplicates resolved. |
| P1 soft rules | Lesion-level sensitivity (cluster CI) non-inferior to arm A (margin [DESIGN]) and FP/study at budget K within the reviewer budget. P006 regression panel: known lesions retained (`check_known.py`). |
| P2 LUMOS | Ablation table complete. Adoption only under §I decision rule. Origin-AUC test passes for marks. |
| P2 PERCIVAL | Nested development: log loss, Brier, AUC, slope per level with CIs. Level shown as a probability only if the slope CI meets the display gate. |
| Lockbox | One logged opening; pre-registered metrics reported with CIs; TRIPOD+AI checklist. |

Focused tests per change are listed in §O. The full isolated suite runs only at the end of each P-level (integration gate), not after every change.

---

## R. Final verdict

**The next production version of Percival should be smaller and stricter, not larger:**
- **ALBUS:** a high-recall object generator on the native image grid, with a short list of definitional hard exclusions and every other former rule exposed as a measured margin. Its sensitivity is known from a counterfactual, reference-lesion experiment.
- **NOX:** a versioned registry of about a dozen reproducibility-tested measurements, each with a stated physical meaning ("apparent", "attenuation", never "iron" or "thickness") and acquisition context.
- **LUMOS:** an image-only model that is used only if it adds information beyond NOX in nested patient-level comparisons.
- **PERCIVAL:** one interpretable candidate model sized to the number of patients, with calibrated lesion, hemisphere and patient outputs, visible uncertainty and completeness, and no probability claim without level-specific calibration.
- **Evidence:** a phase-A free-read reference with a second reader and explicit negatives, a consecutive sealed lockbox opened once, and an enriched reference cohort for lesion-level work.
- **PENSIEVE and SHADOW:** one schema and pre-registered experiments.

**What must not be claimed until measured:**
- any sensitivity of the current detector;
- any benefit of 3-D or orientation-robust detection;
- any contribution of LUMOS beyond NOX;
- any patient-level performance;
- any physical interpretation of SWI darkness as iron.

**The first actions** are the provenance check, disabling E30, the rule-predicate parity module, and the counterfactual experiment. None changes model training, and all are reversible.

---

### Appendix A — References added in Phase 2

- Koo TK, Li MY. A guideline of selecting and reporting intraclass correlation coefficients for reliability research. *J Chiropr Med* 2016;15:155–163. doi:10.1016/j.jcm.2016.02.012
- Riley RD et al. Calculating the sample size required for developing a clinical prediction model. *BMJ* 2020;368:m441. doi:10.1136/bmj.m441
- Yablonskiy DA, Haacke EM. *MRM* 1994;32:749–763. doi:10.1002/mrm.1910320610
- Gudbjartsson H, Patz S. The Rician distribution of noisy MRI data. *MRM* 1995;34:910–914. doi:10.1002/mrm.1910340618
- Schweser F et al. Quantitative susceptibility mapping for investigating subtle susceptibility variations in the human brain. *NeuroImage* 2012;62:2083–2100. doi:10.1016/j.neuroimage.2012.06.051 (V-SHARP background removal)
- Fréchet bounds: Nelsen RB. *An Introduction to Copulas*, 2nd ed., Springer 2006. doi:10.1007/0-387-28678-0
- Collins GS et al. TRIPOD+AI. *BMJ* 2024;385:e078378. doi:10.1136/bmj-2023-078378

Citations are from the auditor's knowledge. Verify them before use in a manuscript.

### Appendix B — Reproduction

1. Repository state: `git fetch origin '+refs/heads/*:refs/remotes/origin/*'`; `git ls-remote origin` (heads listed in the header).
2. Worktree: `git worktree add --detach <scratch>/p2 0722a2c`.
3. Calculations (`calc.py`, also reproduced here in full):

```python
import numpy as np
# B.2 Frechet bounds and copula simulation
for n in (61,10):
    p=1/(n+1)
    for k in (10,15,23): print(n,k,p,1-(1-p)**k,min(1,k*p))
rng=np.random.default_rng(0); k=15
for rho in (0,.3,.6,.9):
    C=rho*np.ones((k,k))+(1-rho)*np.eye(k); L=np.linalg.cholesky(C); loss=[]
    for _ in range(2000):
        thr=(rng.standard_normal((61,k))@L.T).max(0); new=rng.standard_normal((4000,k))@L.T; loss.append((new>thr).any(1).mean())
    print(rho,np.mean(loss),np.percentile(loss,[5,95]))
for icc in (0,.5,.8):
    loss=[]
    for _ in range(3000):
        pe=rng.standard_normal(10)*np.sqrt(icc); pid=rng.integers(0,10,61)
        thr=(pe[pid]+rng.standard_normal(61)*np.sqrt(1-icc)).max()
        new=rng.standard_normal(20000)*np.sqrt(icc)+rng.standard_normal(20000)*np.sqrt(1-icc); loss.append((new>thr).mean())
    print(icc,np.mean(loss))
# C.2 attenuation
TE=.02
for D in (30,100,300):
    for f in (1,.5,.25): r=1-f*(1-np.exp(-TE*D)); print(D,f,1-r,-np.log(r)/TE)
for m in (.9,.7): print(m,-4*np.log(m)/TE)
# N.3 Wilson, zero-event bounds, Riley criterion (i)
def wilson(x,n,z=1.96):
    p=x/n; d=1+z*z/n; c=(p+z*z/(2*n))/d; h=z*np.sqrt(p*(1-p)/n+z*z/(4*n*n))/d; return c-h,c+h
print(wilson(27,30)); print([1-.05**(1/n) for n in (30,60,100,300)])
prev=.3; maxR2=1-np.exp(2*(prev*np.log(prev)+(1-prev)*np.log(1-prev)))
for p in (5,8,30): print(p, p/((0.9-1)*np.log(1-0.3*maxR2/0.9)))
```

4. Code evidence: file:line references throughout (`0722a2c`).
