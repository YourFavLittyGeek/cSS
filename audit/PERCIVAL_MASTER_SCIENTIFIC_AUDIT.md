# PERCIVAL — Master Scientific, Mathematical, MRI-Physics and Machine-Learning Audit

| | |
|---|---|
| Audit date | 2026-12-03 |
| Audited commit | **`0722a2c`** (`claude/phase0-safety` = `claude/css-detection-audit-2esnbb` = GitHub default `HEAD`) |
| Also inspected | `claude/percival-model-tal-research-f9foke` (`5278890`, TAL Rev 0–3), `main`/`release/v5.14` (`3bbfa14`), tags `percival-v5.25-dev-20261125`, `nox37-experimental-baseline` |
| Mode | Read-only. No production file was changed. Branches were inspected in detached worktrees in a scratch directory. The report is committed on `claude/percival-scientific-audit-p4b8js`. |
| Data access | **No clinical data was available to this audit.** Every real-data number below is quoted from a committed report and marked **[REPORTED]**. It was not reproduced. |

**Evidence labels used throughout**

| Label | Meaning |
|---|---|
| **[EST]** | Established scientific knowledge, with a literature reference. |
| **[CODE]** | Demonstrated by reading the current implementation (file:line at `0722a2c`). |
| **[RUN]** | Demonstrated by a test or calculation run during this audit. |
| **[SYN]** | Demonstrated only on synthetic data or phantoms. |
| **[REPORTED]** | A real-data result stated in a committed report and not reproduced here. |
| **[HYP]** | A hypothesis that needs empirical testing. |
| **[REC]** | A recommendation from this audit. |

Paths are relative to `cSS_pipeline_v4.13/` unless stated otherwise.

---

## Section 1 — Executive scientific assessment

**Short answer.** In its current form Percival is a *careful, honest and well-instrumented* research system. It is **not yet a scientifically coherent model of cSS**.

**What is sound**
- **Governance and honesty.** The engineering around the science is much stronger than in a typical research codebase:
  - patient-level locked test assignment, blind-read gating and an eligibility engine;
  - missing labels are never turned into negatives;
  - write-once prediction ledgers and pre-registration in the TAL branch;
  - candid self-audits that already found many of the problems listed below.
- **Clinical anchoring.** The detector is anchored to the published cSS definition (Charidimou 2015; STRIVE-2), and grading follows the Charidimou focal/disseminated scheme and Boston v2.0 counting rules (`score_css.py`).

**Five structural problems.** They are scientific problems, not software bugs.

1. **The detection front end is a hand-built rule cascade, and it was fitted to very little data** (ALBUS, `detect_css.py`, 1,413 lines).
   - The rule set has about 30 exclusion rules (E1–E30) and roughly 60 constants.
   - The thresholds that production activates (`CSS_V53=1 CSS_ZONE2=1 CSS_CONF=1`, `app/css_app.py:103`) were set "just beyond the most extreme of 61 reader-called cSS of 10 patients read by one non-expert reader" (`detect_css.py:186`, `:123`).
   - Everything downstream (NOX, LUMOS, PERCIVAL, labels, training) only ever sees what survives this cascade. Errors it introduces are **unrecoverable** and **invisible** to candidate-level metrics.
2. **The scoring mathematics is not a probability model, and the learned layers double-count it.**
   - ALBUS `score_v4` is a product of hand-offset factors.
   - NOX re-uses the same measurements (darkness, pial distance, tubularity, tram-track) as free features.
   - PERCIVAL then stacks the two.
   - The ALBUS-side learned exclusion model (`css_confidence`, E30) adds a fourth learned model on overlapping features *upstream* of the candidate set.
3. **The physics is almost entirely magnitude-based, and thickness and volume are blooming-inflated "apparent" quantities.**
   - Phase is used only for an opt-in calcification rule.
   - Acquisition parameters (B0, TE, voxel size) are recorded but do not enter any measurement or normalisation.
   - The TAL branch showed, at least on simulations, that phase holds most of the identifiable information. Production does not yet use that result.
4. **The unit of learning does not match the unit of the research question.**
   - Models are trained and selected on **candidates** by candidate AUC.
   - The scientific outputs are **lesion extent / sulcal count per hemisphere** and **patient cSS status**.
   - Candidate AUC on detector output cannot measure missed lesions (verification bias), and the reference standard is a single reader.
5. **The evidence base is too small for the model complexity on offer.**
   - **[REPORTED]** About 82 processed studies, 16 development patients with cSS (2026-11-28), and a "locked" test group of 9–15 patients.
   - That test group has already been consulted for at least two model versions (v001, v002), so it now works as a validation set, not a lockbox.
   - No real-data performance claim of any kind is supportable yet. The repository's own documents say so; this audit agrees.

**Verdict.** Percival should be **simplified scientifically while keeping its governance**:
- one sensitivity-oriented candidate generator whose few parameters are fitted;
- one physically interpretable measurement layer with acquisition-aware normalisation;
- one image model, used only if it beats the measurement model on patient-separated folds;
- one calibrated, *lesion- and patient-level* decision layer;
- a FROC/lesion-level validation framework with an independent second reader and a single-use lockbox.

The P0 items (Section 16) concern the reference standard, the lockbox, the rule cascade's unmeasured sensitivity, and evidence double-counting. They should come before any further model or GUI work.

---

## Section 2 — Verified repository and architecture

### 2.1 Branch map (verified with `git ls-remote` + `git rev-list`, 2026-12-03)

| Ref | Head | Date | Relation | Role |
|---|---|---|---|---|
| `claude/phase0-safety` | `0722a2c` | 2026-12-02 | 147 commits ahead of `main`, 0 behind | **Authoritative production line** (HANDOVER.md: "working branch") |
| `claude/css-detection-audit-2esnbb` | `0722a2c` | — | identical | GitHub default branch (`HEAD`) |
| `main`, `release/v5.14` | `3bbfa14` | 2026-11 | ancestor | **Stale** (v5.14). Not production despite the name. |
| `experimental/windows-university-vault` | `3466ecb` | 2026-11-30 | ancestor of phase0-safety | Superseded (contained) |
| tag `percival-v5.25-dev-20261125` | `0cb269d` | 2026-11-25 | ancestor | Release tag, superseded |
| tag `nox37-experimental-baseline` | `b8afcd2` | 2026-12-01 | ancestor | Frozen NOX-37 framework |
| `claude/percival-model-tal-research-f9foke` | `5278890` | 2026-12-01 | **not** in phase0-safety (diverges at `3bbfa14`) | **Isolated TAL research** (Rev 0–3, 276 files, `experiments/model_tal/`) |
| `claude/pensive-brahmagupta-09dlhu` | `335951f` | 2026-11-26 | diverged | Earlier code audit (verified and absorbed per HANDOVER §5b) |
| `claude/percival-windows-audit-plan-l646uh` | `81abc74` | 2026-12-02 | diverged from `3bbfa14` | Docs only (SHiVAi comparison) |
| `feature/unified-score-ml-integration`, `experimental/unified-gui`, `experimental/structural-css-detection`, `experimental/*` | various | ≤ 2026-11-21 | older | Historical |

**"Revision 2"**
- TAL Revision 2 is committed and pushed on the TAL branch (`86fd8dd`, final assessment "B — REVISE").
- Revision 3 is also there and is partly complete: WP1–WP3 reports exist, and WP3b/v4b data is marked "partial (resumable)".

**Uncommitted state**
- The audit container's checkout is clean.
- The user's working folder (`~/percival_code_only`) and installed app builds cannot be inspected from here. HANDOVER §4 lists app zips up to `6605a2f` that the user may or may not have installed.
- **The running production on the user's Mac is therefore not verifiable from the repository.** The audit covers committed code only.

### 2.2 Actual production execution path [CODE]

```
app/css_app.py (ThreadingHTTPServer + pywebview; launcher app/mac_percival/launcher.sh)
 ├─ Import: import_wizard.py → series_detect.py (SWI / T1 / FLAIR / PHASE; minIP series ignored; one series per type)
 │          → dcm2niix → raw/<ID>/… ; identity.py (encrypted identity vault, keystore.py)
 ├─ Processing: scripts/run_css.sh  (env PIPE_ENV = CSS_V53=1 CSS_ZONE2=1 CSS_CONF=1)
 │     prep_anat.sh  FreeSurfer recon-all (T1) or SynthSeg (T1 or SWI) → bbregister SWI→T1 → labels in SWI space
 │     css_qc.py     protocol / coverage / pial-edge agreement / registration_ok (gate: detect & score exit 5)
 │     detect_css.py ALBUS: z-map, 2-D Sato ridge, hysteresis, merge, ~200 measurements, E1–E30, score_v4
 │     surface_features.py (recon-all route; recorded only)
 │     score_css.py  region growing (5 mm), Destrieux sulcal assignment, Charidimou grade, Boston v2.0 count
 │     [rank_candidates.py only if review/ranker_model.json exists — legacy layer 3]
 ├─ uengine/imaging/refine.py  albus-extent/1.1 (full extent, 5 mm own-core limit)
 ├─ uengine/imaging/shape3d.py nox3d-shape/1.0 (recorded only)
 ├─ Review: scripts/review_web.py (blind read via app/blind_gate.py; calls, missed-cSS marks, outline ratings, ref masks)
 ├─ Labels: call_ledger / percival/eligibility.py (rules 1.5)
 └─ PERCIVAL: app/percival_gui.py gather() → uengine/percival/meta.py
        component_oof → discover → calibration (validation.py) → thresholds → intelligence → acceptance → registry
        score_rows → percival/scores/<ID>.json + ledger
```

### 2.3 What the named components actually are [CODE]

| Name | What actually runs | Not running (despite the name) |
|---|---|---|
| **ALBUS** | `scripts/detect_css.py` (rules + `score_v4`), `css_confidence.py` (learned E30 exclusion), `refine.py` (extent). Inside PERCIVAL: a 2-parameter monotone Platt map of `log(score_v4+0.05)` (`ml_component.MathRecalibration`). | `uengine/albus.py`, `uengine/albus_detection.py` (the latter is imported only by a GUI screen) |
| **NOX** | A tabular classifier (`learners.fit_tabular`: L2 logistic / depth-2 GBT / forest) on 30 detector columns (`meta.py:47-58`: 9 v000 + 18 added + uScore x1, x2, x5). | **`uengine/nox.py` is imported by nothing in production** (grep confirms). Its "range and stability auditing" and "NoxMeasurements contract" are dead code. |
| **LUMOS** | `percival/cnn.py` SmallCNN: conv3×3×8 → pool → conv3×3×16 → GAP+GMP → dense. **1,425 parameters**. Pure numpy. Input: 3 × 49 × 25 surface-aligned maps (minIP along normal, mean along normal, **candidate footprint**). Competes with PixelLogistic and a 5-seed ensemble. | **`uengine/lumos.py` is imported by nothing.** |
| **PERCIVAL** | `percival/meta.py` `Meta`: math_only / equal_mean / stack_logit / stack_reg / stack_unc / boosted stumps, chosen by paired-bootstrap fold AUC (`validation.select_kind`). Within-fold Platt calibration. Bands at sens ≥ 0.95 / spec ≥ 0.90. | — |
| **PENSIEVE** | Two SQLite stores: `uengine/pensieve.py` (studies_memory, candidates_memory, expert_annotations, model_evolution …) **and** `uengine/pensieve_index.py` (studies, candidates, expert_calls, consensus, predictions, experiments …). Also a file-level store for studies moved off the Mac (`app/pensieve_move.py`). | Two overlapping schemas (see §5.5). |
| **SHADOW** | `uengine/shadow_governed.py` (hypothesis registration, NOX-37 framework gate, named approval). Used by `percival_gui.py`. | `uengine/shadow.py` is not imported by production. |
| uScore | `unified_score/uscore` (ridge logistic over x1–x5, nested LOPO). Since 3afe20e only its x1, x2 and x5 *features* feed NOX. Its model is no longer a PERCIVAL input. | The separate Unified/Fusion components were removed (`meta.py:7-11`). |

**Finding A-1 [CODE].** Seven modules named after the architecture (`albus.py`, `nox.py`, `lumos.py`, `shadow.py`, `unified_fusion.py`, `math_component.py`, `characteristics_component.py`) are not on the production path. HANDOVER calls a separate Gemini-era handover overstated, and these are its remnants. They make the architecture look larger than it is. **[REC] REMOVE** them (or move them to `legacy/` with a README) after a dependency check.

### 2.4 Tests run during this audit [RUN]

| Test | Result |
|---|---|
| `tests/test_percival_architecture.py` | 15 passed |
| `tests/test_validation_m1.py` (fold sharing, within-fold calibration, selection) | 15 passed (76 s) |

The full isolated suite (reported 723 / 0 failures, HANDOVER §5e) was **not re-run**: it needs the user's macOS environment and the audit did not need it.

---

## Section 2b — The scientific problem (Part II)

### 2b.1 What cSS is [EST]

- **What it is.** Cortical superficial siderosis is chronic haemosiderin (and ferritin) deposition in the subpial cortical layers and the overlying leptomeninges/subarachnoid space of the cerebral convexity. It results from repeated or single episodes of bleeding into the convexity subarachnoid space.
- **Main cause.** In older adults the dominant cause is cerebral amyloid angiopathy (CAA). There it is a core marker of the Boston criteria v2.0 and a strong predictor of future lobar ICH. Other causes include trauma, reversible cerebral vasoconstriction syndrome, and convexity SAH of other origin.
  - Linn et al., *Neurology* 2010;74:1346 — doi:10.1212/WNL.0b013e3181dad605
  - Charidimou et al., *Brain* 2015;138:2126 — doi:10.1093/brain/awv162
  - Charidimou et al., *Lancet Neurol* 2022;21:714 — doi:10.1016/S1474-4422(22)00208-3
- **Imaging definition.** On T2\*/SWI, cSS is a linear or curvilinear hypointensity that follows the gyral surface. It is often seen on both banks of a sulcus ("tram-track"). It is supratentorial, it is not contiguous with a lobar ICH (for the CAA count), and it has no FLAIR hyperintensity (FLAIR hyperintensity suggests acute convexity SAH).
  - STRIVE-2: Duering et al., *Lancet Neurol* 2023;22:602 — doi:10.1016/S1474-4422(23)00131-X
- **Severity.** Graded per hemisphere as focal (≤ 3 sulci) or disseminated (≥ 4 sulci). The multifocal pattern is counted for Boston v2.0.

**Consequence for Percival.** The clinically meaningful outputs are:
1. presence per patient;
2. extent per hemisphere in *sulci* (focal vs disseminated, Boston count);
3. relationship to ICH.

Candidate-level probability is only an intermediate quantity.

### 2b.2 Discriminating features and mimics

| Feature | Physical / pathological origin | MRI appearance | Quantification | Reproducible? | Specific to cSS? | Limitations |
|---|---|---|---|---|---|---|
| Curvilinear hypointensity along the pial surface | Paramagnetic haemosiderin → local field inhomogeneity → intravoxel dephasing (T2\* shortening) | Dark band that hugs the gyral contour | Signed distance to pial surface; surface alignment; geodesic length on the pial mesh | Depends on registration quality (SWI↔T1 error is often 1–2 mm on clinical data) | Moderately. Pial veins sit in the same space. | Blooming widens the band beyond the true deposit. |
| Tram-track (both banks) | Blood fills the sulcus and coats both banks | Two parallel dark lines with CSF between them | Two pial-surface pieces close in space but far apart on the surface (`surf_pieces`), `tram_frac` | Moderate | **High** when present; absent in focal/early cSS | Thin sulci and low resolution merge the two banks. |
| Sheet (plate) rather than tube | Deposits coat a 2-D surface; veins are 1-D tubes | Sheet: continuous across slices; vein: cylinder | Hessian eigenvalue ratios at an appropriate scale; skeleton dimensionality | Low at slice thickness ≥ 2 mm (anisotropic voxels destroy the eigen-structure) | High in theory | **[REPORTED]** few "reliable" 3-D shape values on thick-slice data (`DESIGN_3D_SHAPE_LEARNING.md` §8) |
| Not part of the venous tree | Veins connect: they continue into medullary/transcortical veins or to sinuses | Tube that leaves the surface and continues | Continuation length into WM (`vessel_wm_mm`), branching, end type | Moderate | High for excluding veins | Superficial cortical veins that stay on the surface remain hard. |
| Asymmetry / focality | Pathology is focal; physiological iron (motor cortex, cuneus) is symmetric and regional | Unilateral focal darkness | Contralateral and regional reference z (`region_z`, `mirror_region_z`) | Good | Moderate | cSS can be bilateral, and veins can be asymmetric. |
| Distance from lobar ICH | ICH-associated siderosis is a separate phenomenon for CAA counting | — | Sulci between the focus and the ICH on the Destrieux adjacency graph (`score_css.py`) | Depends on the ICH mask | Definitional | An automatic ICH mask is unreliable. |
| FLAIR not bright | Chronic haemosiderin has no FLAIR signal; acute SAH does | — | `flair_csf_z` | Good when FLAIR is co-registered | Excludes acute cSAH only | Chronic cSS can show mild FLAIR signal. |
| Paramagnetic phase | Haemosiderin Δχ > 0; calcification Δχ < 0 | Dipole pattern in high-pass phase | Fitted dipole amplitude (`mimic_rules.py`) | Depends on the vendor sign convention, background removal and orientation | **Separates calcification only.** Veins are also paramagnetic. | Phase is not always exported. |

**Confounders**

| Confounder | How it mimics cSS | Separable by |
|---|---|---|
| Cortical/pial veins | Paramagnetic deoxyhaemoglobin; curvilinear; in the sulcal CSF | Tubularity, continuation into WM or to sinuses, branching, position in mid-sulcus vs on the bank, symmetry |
| Microbleeds | Round, ≤ 5–10 mm, parenchymal | Compactness and parenchymal fraction (Greenberg et al., *Lancet Neurol* 2009;8:165, doi:10.1016/S1474-4422(09)70013-4) |
| Calcification | Dark on SWI magnitude | Diamagnetic phase / QSM (Chen et al., *Radiology* 2014;270:496, doi:10.1148/radiol.13122640) |
| Skull-base / air–bone artefact | Macroscopic field gradients at the frontal/temporal base | Position (rules E3, E8, E14, E24) |
| Partial volume at the cortex–CSF edge | Dark rim at tissue edges on magnitude | Edge contrast; local reference |
| Physiological iron (motor cortex, cuneus) | Regionally dark cortex | Regional/contralateral reference |
| Motion | Ghosting/smearing | Study-level QC |
| Laminar necrosis, haemorrhagic infarct | Cortical hypointensity | **Not handled** (needs DWI/T1, `detect_css.py:14`). Should be stated as out of scope. |

**[HYP]** Beyond the established definition, no single feature is known to be specific. Specificity has to come from *conjunctions*: surface-bound + sheet + not connected to the venous tree + focal. That conjunction is the definition, which supports a model with a small number of interpretable, physically grounded terms plus learned interactions between them.

---

## Section 3 — MRI physics audit

### 3.1 Signal model [EST]

For a gradient-echo voxel, the magnitude is approximately

  |S(TE)| = ρ · sin α · (1 − e^(−TR/T1)) / (1 − cos α · e^(−TR/T1)) · e^(−TE · R2\*)

where R2\* = R2 + R2′. The extra term R2′ comes from mesoscopic field inhomogeneity around paramagnetic deposits. In the static-dephasing regime it scales approximately as R2′ ∝ γ · Δχ · B0 · ζ, where ζ is the volume fraction (Yablonskiy & Haacke, *MRM* 1994;32:749, doi:10.1002/mrm.1910320610).

The macroscopic field outside a deposit is the dipole convolution

  ΔB(r) = B0 · [d ∗ χ](r),  with d̂(k) = 1/3 − k_z²/|k|²

(Salomir et al., *Concepts Magn Reson B* 2003;19B:26, doi:10.1002/cmr.b.10083). The phase is φ = −γ · ΔB · TE (sign convention vendor-dependent).

SWI multiplies the magnitude by a phase mask derived from the high-pass phase, raised to a power n (usually 4) (Haacke et al., *MRM* 2004;52:612, doi:10.1002/mrm.20198).

**Consequences**
1. **Darkness depends on the acquisition.** On SWI magnitude it scales with TE, B0, voxel size, phase-mask order n and orientation, not only with the amount of iron.
2. **Blooming.** The dark footprint extends beyond the deposit by a distance that grows with Δχ·B0·TE. Apparent thickness, volume and extent are therefore **acquisition-dependent overestimates**.
3. **Thickness is not identifiable from magnitude alone.**
   - TAL Rev 1 [SYN]: the Δχ–thickness trade-off is unresolvable from the magnitude deficit.
   - TAL Rev 3 WP2 [SYN]: the moment m = Δχ·t is identifiable from complex multi-echo data (relative CRLB 1.4 % at 1 mm, SNR 20), and phase carries ~4× more Fisher information than magnitude.
4. **Orientation matters.** Dipole effects depend on the angle θ to B0 through (3cos²θ − 1). The precision of m varied 3.3× with orientation [SYN, TAL WP2].

### 3.2 What Percival actually does with each input [CODE]

| Input | Handling | Assessment |
|---|---|---|
| SWI (processed magnitude × phase mask) | Main detector input. `series_detect.py` picks the highest-resolution SWI and **ignores minIP** (correct: minIP is a slab projection, not a voxel image). | Correct choice of image. But the SWI phase-mask power and the high-pass filter are vendor-processed and unknown, so "darkness" is not comparable across sites. |
| GRE magnitude (no SWI) | Treated as "SWI" if detected as such. `make_swi.py` can build a pseudo-SWI. | **Not distinguished in the measurements.** A T2\*-GRE and an SWI of the same patient give different `darkness_z` and different blooming. Needs a recorded `contrast_type` and stratified calibration. |
| Phase | Optional `data/ID_phase.nii.gz`. Used by `mimic_rules.py`: homodyne high-pass, dipole forward model of the candidate's own shape, scanner sign fitted on the vessel map, `phase_z`. | **Physically the right idea**, and the most physics-literate code in the repository. Exclusion E10 is opt-in and off in production. It has no real-data validation. Phase does not separate veins from cSS (both paramagnetic); it separates calcification. |
| Multi-echo GRE, R2\*, QSM | **Not supported.** | Missing capability (see §3.4). |
| FLAIR | Registered to SWI; `flair_csf_z`, `flair_ctx_z` (acute cSAH / cortical vein thrombosis hint). | Appropriate as a soft mimic flag. |
| T1 | FreeSurfer recon-all or SynthSeg → labels, pial surface, Destrieux sulci. bbregister SWI→T1. | Appropriate. Registration QC gate (`registration_ok`, edge shift ≤ 1.5 mm) is correct and important. |
| TE, B0, vendor, voxel size | Read into QC/metadata (`css_qc.py:34-37`, `study_meta.py`) and used as calibration *subgroups* (`meta.SUBGROUPS`). | **Not used in any measurement or normalisation.** |

### 3.3 Robustness to acquisition variability [CODE + REPORTED]

| Mechanism | Current behaviour | Problem |
|---|---|---|
| Darkness z | (I − local cortex mean, 10 mm Gaussian, dark voxels excluded in pass 2) / global cortex MAD (`detect_css.py:299-321`) | Scale-free with respect to intensity (good). The *contrast-to-noise* of a given iron load still depends on TE, B0 and voxel size, so a fixed z threshold (−2.5 / −2.0) has different sensitivity per protocol. |
| Ridge threshold | 85th/80th percentile of the Sato response **within the study's search shell** (`:391`) | **Mathematical defect.** A within-study percentile marks a fixed *fraction* of the shell as ridge regardless of disease. In a patient with extensive cSS the percentile rises and weaker foci fall below it, so sensitivity falls as disease burden rises. The Sato response is also linear in contrast ([SYN] peak 6.5/12.9/25.9 at contrast 15/30/60, ALBUS_DETECTION_AUDIT finding 2), so a percentile is a second, scan-relative darkness test. **[REC]** Threshold the ridge response in noise units: normalise Sato by the local noise MAD of the response in normal cortex, the same reference as z. |
| Ridge orientation | 2-D Sato on axial slices only (`:386-393`) | **Orientation bias** [SYN + REPORTED]: no response for bands within about 15° of the slice plane (vertex, superior convexity); with 3 mm slices, none below 30°. Ridge-pass share of dark voxels falls 0.49 → 0.14 as the cortex turns parallel to the slices [REPORTED]. Sensitivity therefore varies systematically with **anatomical location** — a spatial bias in an anatomical research tool. |
| Scales | Sato σ in mm (0.6/1.2/1.8) since v4.18 | Good correction. Through-plane resolution is still ignored. |
| Slice thickness | `passes_slice_gate` in mm (Phase 1 fix) | Good. But 3-D shape features are unreliable at ≥ 2 mm slices [REPORTED]. The design flags them `acquisition_limited` (shape3d.py), which is correct. |
| Extent | 5 mm region growth from the core at z < −1.5 | Growth into blooming depends on the protocol. No documented basis for 5 mm; the cap binds in about half of candidates [REPORTED, SEGMENTATION_GEOMETRY_AUDIT]. |

### 3.4 Physics-informed features worth adding [REC]

Only features with a defensible rationale are listed. Each needs a validation experiment before production.

| # | Feature | Definition | Physical meaning | Input | Units / normalisation | Confounders | Validation |
|---|---|---|---|---|---|---|---|
| F1 | Acquisition-normalised contrast | c = (I_cand − I_ref)/I_ref, modelled as c ≈ 1 − exp(−TE·ΔR2\*_eff); report ΔR2\*_eff = −ln(1 − c)/TE | Converts darkness into an effective relaxation-rate change, which removes first-order TE dependence | SWI/GRE magnitude + TE | s⁻¹; stratify by B0 (ΔR2\* ∝ B0) | SWI phase-mask multiplication breaks the model, so compute on **magnitude** where available | Test–retest or multi-protocol pairs; ICC; the variance explained by TE/B0 must fall |
| F2 | Orientation of the candidate sheet to B0 | θ = angle between the local pial normal and the scanner z-axis | Dipole and blooming geometry depend on θ | Pial normal (already computed, `normal`) + affine | radians; use cos²θ | Gyral orientation correlates with region | Include as a covariate/interaction; check that region effects shrink |
| F3 | Dipole-consistent phase evidence for paramagnetism | Already in `mimic_rules.phase_evidence` (phase_z, phase_r) | Paramagnetic vs diamagnetic | Phase on the SWI grid | t-statistic | Background-field residuals, veins | Calcification-positive cases (CT-confirmed); report sensitivity/specificity of E10 |
| F4 | Field-moment estimate m̂ = Δχ·t (TAL R3) | Least-squares fit of the slab dipole model to local multi-echo complex data | Iron "amount" per unit area, independent of blooming | **Complex multi-echo GRE** (usually not acquired clinically) | ppm·mm | Background fields, vein dipoles; a positive floor in lesion-free tissue (TAL WP3 Q4 failed, median 0.07) | Only on studies with that acquisition; **SHADOW**, not production |
| F5 | Resolution-aware apparent thickness | thickness = 2V/A (refine 1.1), reported with voxel size and a deconvolution note | Apparent band width = true width ⊕ blooming ⊕ PSF | Mask + voxel geometry | mm, with `acquisition_limited` flag | Blooming | Phantom series across voxel sizes; label it "apparent" in all outputs |
| F6 | Through-plane continuity | Fraction of the candidate's skeleton length that is continuous across slices, normalised by slice spacing | cSS sheets continue along the sulcus; noise does not | Mask | 0–1 | Thick slices | Ablation |
| F7 | QSM (optional) | χ map from phase (e.g. MEDI/iLSQR) | Direct susceptibility | Phase (± multi-echo) | ppm | Background removal | **SHADOW** feasibility study only (Wang & Liu, *MRM* 2015;73:82, doi:10.1002/mrm.25358) |

**What cannot be recovered from the available data [EST + SYN]**
- True deposit thickness and Δχ, separately, from magnitude-only SWI.
- Absolute iron concentration from processed SWI.
- Sign of susceptibility without phase.
- Anything orientation-resolved when only axial 2–3 mm slices exist.

---

## Section 4 — Mathematical audit

### 4.1 Formula inventory (production-relevant)

| # | Formula | Location | Expression | Variables / units | Parameters & source | Validated? | Assessment |
|---|---|---|---|---|---|---|---|
| M1 | Robust cortex scale | `detect_css.py:300-303` | Ic = min(I, P99.5); μ = median(Ic\|cortex); σ = 1.4826·MAD | a.u. | 1.4826 makes MAD consistent with SD under normality (standard) | Yes (statistics) | **KEEP** |
| M2 | Local reference, 2 passes | `:305-321` | ref = G_σ ∗ (Ic·R)/(G_σ ∗ R), σ = 10 mm; pass 2 R = cortex ∧ z > −2 | Normalised convolution | 10 mm: not documented | No | **IMPROVE**: 10 mm is an untested scale; σ is global while the mean is local (heteroscedastic SNR is ignored). Use a local MAD too, or a noise map. |
| M3 | Darkness z | `:316-320` | z = (Ic − ref)/σ | MAD units | thresholds −2.5 (strong), −2.0 (weak), −1.5 (growth) | Hand-chosen | **IMPROVE**: learn the operating point by FROC (§12), stratified by protocol |
| M4 | Ridge measure | `:386-393` | R = Sato₂D(If; σ = 0.6, 1.2, 1.8 mm), per axial slice | Raw-intensity units | σ reproduced from P006 | Partly [REPORTED] | **REPLACE** with a 3-D multi-scale plate/line filter on an isotropically resampled or anisotropy-aware grid, normalised by noise (Sato et al., *MedIA* 1998;2:143, doi:10.1016/S1361-8415(98)80009-1; Frangi et al., MICCAI 1998, doi:10.1007/BFb0056195) |
| M5 | Hysteresis seeds | `:391-393` | strong = zone ∧ z < −2.5 ∧ R > P85(R\|shell); weak = zone ∧ z < −2 ∧ R > P80 | — | 85/80 from v3 | No | **REPLACE** the percentiles (§3.3 defect) |
| M6 | Merging | `:427-457` | Join components within 3 mm (distance transform ≤ 1.5 mm each); undo if bbox diagonal > 40 mm; second pass 5 mm + same aparc label, cap 80 mm | mm | From P006 / M02–M11 | No | **IMPROVE**: merging is a lesion-definition decision. Evaluate against reader lesion counts (lesion-level F1), not by eye. |
| M7 | Generation gates | `:85-88` | vol ≥ 25 mm³, ≥ 2 slices (in mm since Phase 1), elongation ≥ 2.0, extent ≥ 6 mm (E4) | mm³, mm | v4 reasoning (tram-track ≈ 2.4) | No | **IMPROVE**: hard gates before any learning. Make them soft (the `CSS_SOFT_GATES` design exists but is off). |
| M8 | Signed pial distance | `:285-292` | pial_sd = EDT(¬tissue) − EDT(tissue) | mm | — | Standard | **KEEP**. Its precision is bounded by registration (~1–2 mm) and segmentation. |
| M9 | **ALBUS score_v4** | `:1028-1035` | s4 = √max(d,0) · (0.25 + e^(−((p+0.5)/1.5)²)) · (0.25 + 1 − τ) · (0.5 + a) · (1 + t) · Π penalties (0.5 artefact, 0.7 midline, 0.5 > 40 mm, 0.3 infratentorial) | d: mean z (MAD units, sign-flipped); p: pial distance mm; τ: tube ratio; a: alignment; t: tram fraction | Every constant hand-chosen; √ because "veins were darker than cSS (AUC 0.37)" on one patient | **No** | **REPLACE** (see 4.2) |
| M10 | css_evidence / vein_evidence | `:1042-1047` | Unweighted mean of available terms (on_surf, 1−τ, a, t, bank_frac) / (τ, sigmoid((p−0.3)/0.5), 1−a, axis_normal, min(ves_wm/VES,1)) | Mixed: probabilities, fractions, ratios | Equal weights by construction | No | **REMOVE** from any decision or display that implies evidence. The mean is not invariant to which terms are missing: a candidate missing tram gets a different scale. |
| M11 | Exclusion rules E1–E30 | `:1137-1215` | Boolean thresholds (≈ 45 constants) | Various | E12–E25: "just beyond the most extreme of 61 reader-called cSS of M02–M11" (10 patients, 1 non-expert reader) | **No** (marked "low" confidence in `RULE_CONF`) | **REPLACE** most by soft features (4.3) |
| M12 | Learned exclusion E30 (`css_confidence.py`) | `css_confidence.py`, `fit_confidence.py`, `detect_css.py:1242-1250` | conf = 100·σ(β·x), x = 30 features in 7 domains, L2, class-balanced; exclude if conf < LOPO-min cut | — | Fitted on early labelled patients | LOPO cut only | **MERGE** into the single decision model or **REMOVE**. It is a learned classifier placed *upstream* of the candidate list, on the same features NOX uses. |
| M13 | Region growing / extent | `refine.py` (albus-extent/1.1); `score_css.py` GROW_MM=5 | Watershed by reach order from cores into z < −1.5 within 5 mm of own core; excluded objects as barriers; thickness = 2V/A | mm | 5 mm undocumented [REPORTED] | Not independently | **IMPROVE** (independent outline study, already designed) |
| M14 | Sulcal grading | `score_css.py` | Focus lines a sulcus if within 4 mm and ≥ 15 % or ≥ 20 mm³; sulci adjacent if they touch or share a gyrus; grade 0/1/2 per hemisphere | — | Literature definition + chosen 4 mm/15 %/20 mm³ | No | **KEEP** the concept (it maps to the clinical scale). **IMPROVE**: validate grade agreement (weighted κ) against expert grades. |
| M15 | MATH recalibration | `ml_component.py:151-164` | logit = a + b·log(s4 + 0.05), b ≥ SLOPE_MIN | — | eps 0.05 arbitrary | Learned | Acceptable as a monotone wrapper. The real problem is M9. |
| M16 | NOX classifier | `learners.fit_tabular` | L2 logistic (λ by nested CV) / GBT depth 2, 100 trees, lr 0.1 / forest 100×depth 4; median imputation; patient weights min(1, 20/n) | — | Family by 1-SE rule | CV only | **IMPROVE** (feature redundancy, 4.4) |
| M17 | LUMOS | `cnn.py` | 1,425-parameter CNN, Adam 3e-3, L2 1e-4, ≤ 40 epochs, patience 6, patient-held-out early stopping, augmentation | — | Hand-chosen | CV only | **IMPROVE**: remove the footprint channel or test it by ablation (§8) |
| M18 | Meta-models | `meta.py:514-597` | M2: logit-stack + missing indicators; M3: + spread, gap; M4: + reliability + pairwise gaps; M5: 150 boosted stumps | — | λ grid logspace(−2, 3, 9) | CV | **SIMPLIFY** (§4.2) |
| M19 | Selection rule | `validation.select_kind` | Fold-stratified AUC; simplest within 1 paired bootstrap SE of best; "informative" if lower 2.5 % > 0.5 | — | — | Statistically reasonable | **KEEP**, but select on a proper scoring rule (log loss/Brier) as well as AUC, because the output is presented as calibrated |
| M20 | Calibration | `validation.py:121+` | Platt with one intercept per fold and a common slope; ridge on slope (λ = 1.0) | — | λ chosen because "separable data sent every score to 0/100" | — | **IMPROVE**: the slope ridge is a symptom of tiny data. Report calibration-in-the-large and slope with CIs. Do not show 0–100 until the slope CI is inside [0.8, 1.25]. |
| M21 | Bands | `meta.thresholds` | red < max t with sens ≥ 0.95; green ≥ min t with spec ≥ 0.90 (dev OOF) | — | Policy choice | — | **KEEP** as policy; add bootstrap CIs (partly implemented) |
| M22 | Locked test assignment | `meta.test_assignment`; `split.py` balance | sha256(salt+patient)[:8]/0xFFFFFFFF < 0.2, plus later "balance" additions | — | — | — | See P0-2: outcome-based balancing and repeated consultation compromise the lockbox |
| M23 | Patient weights | `meta.patient_weights` | w = min(1, 20/n_cand(patient)) | — | Cap 20 arbitrary | — | Acceptable. A mixed model or a lesion-level unit is better (§11). |

### 4.2 Why score_v4 (M9) is mathematically unsound

Taking logs:

  log s4 = ½·log d + log(0.25 + on_surf) + log(1.25 − τ) + log(0.5 + a) + log(1 + t) + Σ log penalties.

This is a **fixed-coefficient additive model in log space**:
- every coefficient is 1 (½ for darkness);
- the basis functions are log-affine transforms whose offsets (0.25, 1.25, 0.5, 1) **are the de-facto weights**.

Consequences:
- An offset of 0.25 bounds the dynamic range of the on-surface term at (0.25 → 1.25), a factor of 5.
- (1 + t) bounds tram-track at a factor of 2.
- The penalty 0.3 for infratentorial is a log-odds shift of −1.2 applied *after* E1 already excludes infratentorial objects. It is redundant.
- The √ on darkness was chosen because veins were darker than cSS on one patient (P006, AUC 0.37). This encodes a **sample-specific confound** — vein density in that scan — as a structural law.
- PERCIVAL's MathRecalibration learns only a scale b and offset a on log(s4), so these hand weights are **never re-estimated**. A logistic regression on the five log-terms would learn them from data at the cost of five parameters — which NOX already effectively does.

**Demonstrated consequence: double-counting.**
- NOX's v000 set contains `darkness_z, pial_dist_mm, tube_ratio, tram_frac` — four of the five s4 inputs — plus `edge_contrast, cortex_frac, …` (`meta.py:47`).
- The "independent components" stacked by PERCIVAL (`INDEP = ["math", "char", "image"]`) are therefore a fixed linear combination of a subset of NOX inputs and NOX itself.
- In stacking theory (Wolpert, *Neural Networks* 1992;5:241, doi:10.1016/S0893-6080(05)80023-1) this does not bias OOF estimates, but it gives:
  - unstable meta-coefficients from collinearity;
  - a misleading "agreement between ALBUS and NOX", which is agreement between functions of the same measurements;
  - "disagreement intelligence" that mostly measures the **non-linearity mismatch** between s4 and the NOX model, not independent evidence.

**[REC] REPLACE.**
- Treat ALBUS as a **generator** with a ranking score *only for review ordering*.
- Remove `math` as a stacked evidence source **or** remove the s4 inputs from NOX — not both kept.
- Preferred: a single interpretable GAM/logistic decision model on physically grounded measurements, with ALBUS rule outcomes as *features* (soft), not as a separate learner.

### 4.3 The exclusion cascade: an estimate of unmeasured sensitivity loss

Rules E12–E25 were placed "just beyond the most extreme" value among n = 61 reader-called cSS.

For a continuous measure and a new cSS drawn from the same distribution, the probability that it falls beyond the sample extreme is 1/(n+1) ≈ 1.6 % per rule (order-statistic argument, distribution-free).

With k such one-sided rules acting on near-independent measures:

  P(a new cSS is lost) ≈ 1 − (61/62)^k = **14.7 % for k = 10; 21.6 % for k = 15**.

These figures are an order-of-magnitude bound. The rules are correlated, some are conditional on `skull_frac`/T1 anatomy, and E26 is off.

The protocol shifts the distributions too: a different TE or B0 moves `darkness_z`, so E19 at 4.5 SD will cut darker-scanning sites much more often.

**The current validation cannot see this loss.** Candidate-level AUC is computed on candidates that survived the rules. The only window onto it is the expert "missed cSS" marks, and those were lost before 2026-11-25 because of a save bug (HANDOVER §5b).

**[REC] P0.** Measure it directly:
1. Run the detector with `CSS_KEEP_ALL=1` on every reviewed study (the rules then only *annotate*).
2. Compute, on the reference lesions, the fraction removed by each rule (rule-level sensitivity loss with Wilson CIs).
3. Compare with the number of non-cSS removed.

Any rule with a loss CI above 0 and a modest FP reduction should become a soft feature.

### 4.4 Correlated features, redundancy and identifiability

**NOX v000+added (30 features).** Built-in algebraic redundancies [CODE]:
- `darkness_z` ↔ `darkness_z_p10` ↔ `dark_frac_z3` ↔ `x2_core_contrast_nu` ↔ `edge_contrast` — all functions of the same z map.
- `cortex_frac` ↔ `surface_contact_frac_1mm` ↔ `pial_dist_mm` ↔ `bank_frac` ↔ `csf_adjacent_frac`.
- `log_volume` ↔ `cand_radius_med_mm` ↔ `struct_thick_mm` ↔ `sphericity` ↔ `flatness_3d`.
- `vessel_wm_mm` ↔ `x1_vessel_continuity_mm` ↔ `local_cont_max_mm`.

**Sample-size arithmetic** (Riley et al., *BMJ* 2020;368:m441, doi:10.1136/bmj.m441):
- With ≈ 30 candidate predictors and the [REPORTED] 33 cSS candidates in 16 development patients, the events-per-parameter ratio is about 1.
- The effective sample is closer to the patient count (16) than the candidate count, because candidates within a patient are correlated.
- Stable estimation of a 30-parameter logistic model needs on the order of hundreds of events. The L2 penalty keeps it *computable*, but individual coefficients are **not identifiable**. Their signs and sizes will change between folds and versions, so per-feature "contributions" shown in the GUI are not interpretable.

**[REC]**
1. Group features into **6–8 physically defined domains** (darkness, surface relation, sheet-ness, venous continuity, position, size, FLAIR, phase).
2. Pre-specify **one or two representatives per domain** using reproducibility (ICC across re-segmentation or perturbation; `uscore/perturb.py` exists), not discrimination.
3. Fit a penalised GAM or logistic model with ≤ 8–10 degrees of freedom until events reach about 10–20 per df.
4. Report domain-level ablation (grouped permutation importance with patient-bootstrap CIs) instead of per-feature coefficients.

**Parameters that are not estimable at the current cohort size**
- the 45 exclusion-rule thresholds;
- boosted-stump meta-models (150 stumps);
- LUMOS CNN weights (1,425 parameters on fewer than 100 positive candidates — data augmentation does not create independent patients);
- subgroup calibration by field strength, sequence or anatomy route (`meta.SUBGROUPS`);
- interaction terms.

**Parameters that are estimable**
- one calibration intercept and slope;
- one operating point;
- 5–8 domain coefficients with wide CIs.

**Global, acquisition-specific or patient-specific?**
- Learn parameters **globally**, with acquisition entering as normalisation (F1, F2) or as **one** random intercept per protocol in a hierarchical model once there are 3 or more protocols with 10 or more patients each.
- Patient-specific parameters are not identifiable. The patient enters only as a grouping (random) effect.

### 4.5 Uncertainty quantification [REC]

| Level | Method |
|---|---|
| Measurement | Perturbation ICC: re-run segmentation under small registration shifts and noise (`uscore/perturb.py` already perturbs). Propagate by the delta method or simulation into the score. |
| Model | Patient-cluster bootstrap of the whole training pipeline (refit including selection) → per-candidate score intervals. The current 20-member meta-bootstrap ignores component-model uncertainty. |
| Prediction set | Split-conformal prediction at the patient level, giving a guaranteed-coverage "review required" set (Angelopoulos & Bates, arXiv:2107.07511). TAL Rev 2's "three-state gate" failed [SYN], so it needs pre-specified evaluation. |
| Study-level | Aggregate candidate probabilities with a model that accounts for within-patient correlation (§11), not noisy-OR. TAL Rev 2 showed noisy-OR calibration-in-the-large around +3.4 [SYN]. |

### 4.6 TAL research (isolated branch) — assessment

| Revision | Hypothesis tested | Derivation / method | Result | Verdict |
|---|---|---|---|---|
| Rev 0 | A prespecified additive logistic model ("TAL") with anatomically motivated interactions beats alternatives | L2-ML, robust standardisation, Platt/isotonic, nested patient CV | Interactions added +0.0003 AUC; v3-generator test 0.837 [SYN] | **Informative negative**: the interactions carry no information on these generators. Decision "Revise". |
| Rev 1 | A "signal-deficit field" yields thickness and mass | Moment features; derivation tests passed (mass invariance, covariance additivity) | Thickness is **not identifiable from magnitude**; measurement validity failed for thickness | **Correct and important negative result.** It directly invalidates production thickness as a physical quantity. |
| Rev 2 | Reliability-aware, acquisition-aware and exam-level models | ICC admission, harmonisation, gate | No pre-registered winner. Reliability masking **harmful** (T −0.09, FP/exam ×4). Harmonisation modest. Gate flags 46 % and misses shifts [SYN] | Informative negatives. Exam-level aggregation needs proper calibration. |
| Rev 3 WP1–2 | Susceptibility forward model + Cramér–Rao bounds | Dipole kernel validated against the analytic sphere (< 5 % error); Fisher information; Jacobian checked to 2 % | m = Δχ·t identifiable (1.4 %); phase about 4× more informative than magnitude; strong orientation dependence; P1 and P3 failed narrowly | **Methodologically the strongest work in the repository.** The derivation is standard and correctly checked. |
| Rev 3 WP3 | Model-based estimators reach the CRLB under misspecification | NLS on complex multi-echo data, folded cortex, background residuals, pial veins | Efficient (1.07); anatomy-informed bias 6.7 %; **positive floor in lesion-free cortex** (Q4 fail); exploratory AUC 0.993 [SYN] | Promising but **entirely synthetic** and dependent on **complex multi-echo data that clinical cSS cohorts rarely have**. |

**Recommendation for TAL: RETAIN in SHADOW. Do not integrate.**
- Its Rev 1 negative result should be **applied** to production now: relabel `thickness_mm`, `volume_mm3` and `extent_mm` as *apparent, blooming-inclusive, protocol-dependent*.
- Its Rev 3 estimator should get a **feasibility check on real data**: how many of the user's studies have exported phase, and how many have multiple echoes? It continues only if a real subset exists.
- Its pre-registration discipline should become the **template for every SHADOW experiment**.

---

## Section 5 — Component audit

For each component: (1) does it exist, (2) is it connected, (3) does it perform its responsibility, (4) is its output used, (5) is it independently measurable, (6) does it duplicate another component, (7) does it add unnecessary complexity, (8) the decision.

### 5.1 ALBUS — detection

| Q | Answer |
|---|---|
| 1–2 | Yes: `detect_css.py` + `css_confidence.py` + `refine.py`, on the production path. |
| 3 | It detects candidates and applies definition-based exclusions. **It does not adapt.** Thresholds are frozen by design (good for reproducibility); E30 is the only learned part. "Adaptive Mathematical Detection Engine" does not describe the code. |
| 4 | Its candidates define every downstream dataset. s4 feeds PERCIVAL as `math`. |
| 5 | Lesion-level sensitivity is *measurable only with missed-lesion marks*. These exist since 2026-11-25. They were not systematically elicited (a reviewer may skip marking). |
| 6 | s4 duplicates NOX inputs. E30 duplicates NOX's role. |
| 7 | Yes. 30 rules and ~200 recorded columns, many deprecated ("vein_tree_mm, mirror_dark_frac, branch_per10mm … to be NaN"). |
| 8 | **IMPROVE + REPLACE parts.** Keep the zone, z-map, and anatomy and QC gates. Replace the 2-D percentile ridge with a 3-D noise-normalised filter. Convert the M02–M11-fitted rules into soft features. Stop using s4 as evidence. Tune the generator's **operating point by FROC** on reference lesions, independently of downstream models (§11 Stage 1). Changes go in as versioned detector releases with a non-inferiority test on lesion-level sensitivity. |

### 5.2 NOX — measurement

| Q | Answer |
|---|---|
| 1–2 | The *measurements* exist (computed by `detect_css.py`, `refine.py`, `shape3d.py`, uScore). The NOX *model* is `learners.fit_tabular` on 30 columns. `uengine/nox.py` is dead code. |
| 3 | Partly. It quantifies signal, size and position. 3-D morphology is recorded only (`shape3d`), and resolution-limited. **No candidate-level measurement reliability** reaches the model: reliability flags exist for the shape descriptors but are not used. |
| 4 | Yes, as the `char` log-odds. |
| 5 | Yes (CV, ablation framework NOX-37). |
| 6 | Overlaps ALBUS (s4 inputs) and E30 (same 30-feature idea). |
| 7 | 30 features for 16 positive patients is too many (§4.4). |
| 8 | **IMPROVE.** NOX should be the *measurement layer*: a versioned schema of physically defined, reproducibility-tested measurements, each with units, an acquisition-dependence note and a reliability state. The *classifier* belongs in PERCIVAL. Reduce to domain representatives. Feature selection is decided by reproducibility first and the NOX-37 framework (well designed: nested folds, Holm correction, named approval) second. |

### 5.3 LUMOS — image model

| Q | Answer |
|---|---|
| 1–2 | Yes. SmallCNN (1,425 parameters) / PixelLogistic / 5-seed ensemble on surface-aligned 2.5-D maps, extent outline by default since Stage 2. |
| 3 | It reads pixels (not the feature table). Good. But **channel 3 is the detector's own footprint** (`cnn.py:13`), so LUMOS sees the segmentation shape and size that NOX already measures. Its "independent visual evidence" is partly NOX geometry again. The surface-aligned frame depends on the pial surface: if registration is wrong, the patch is wrong. |
| 4 | Yes, as the `image` log-odds. |
| 5 | Yes. Ablations against NOX exist in the design. |
| 6 | Partly duplicates NOX (footprint). |
| 7 | The model is appropriately *small*. The surrounding machinery (second look, mark learning with origin-AUC checks, extent vs core double training) is complex relative to the data. |
| 8 | **IMPROVE / EXPERIMENT.** (a) Ablate the footprint channel; if image-only performance holds, drop it, which gives independence. (b) Add a native 2.5-D/3-D patch in *scanner* coordinates (already extracted, `patches.py` NATIVE) as an alternative that does not depend on the pial frame. (c) Keep LUMOS in the decision only if it adds information **conditional on NOX** (paired patient-bootstrap Δ log loss CI > 0). Otherwise it stays in SHADOW until there are about 100+ positive patients. |

### 5.4 PERCIVAL — integration

| Q | Answer |
|---|---|
| 1–2 | Yes. `meta.py`, with shared stratified patient folds (the fix after v001's pooled-fold failure was correct and important: [REPORTED] pooled AUC 0.508 while every fold ranked correctly). |
| 3 | It integrates, calibrates and bands, and reports disagreement and OOD. But the components are not independent (§4.2), so "learn how much each source contributes" is ill-posed. The output is a **candidate** probability. There is no calibrated **lesion/hemisphere/patient** output. |
| 4 | Score and bands are shown after the blind read. |
| 5 | Yes, on the test group (but see the lockbox issue). |
| 6 | M3/M4 meta-models with disagreement and reliability terms add parameters with no identifiable benefit at this sample size. |
| 7 | Six meta-model families, a 20-member ensemble, OOD on two spaces, a disagreement table and an abstention policy, for about 30 positive candidates. |
| 8 | **SIMPLIFY + ADD.** Keep stack_logit at most (or a single decision model, §15). Add the **patient-level** model (§11 Stage 4). Calibrate per level. Keep the "insufficient evidence ≠ low score" rule (excellent). |

**[REPORTED] v002 numbers on real data.**
- Development fold AUC 0.88, nested 0.83, test candidate AUC 0.96 vs ALBUS 0.87, test calibration slope 2.31, patient-level AUC 0.52 on 8 vs 6 patients. Not accepted.
- The candidate AUC 0.96 alongside a patient-level AUC of 0.52 is exactly what one expects when candidate metrics are dominated by easy within-patient negatives (veins) and by a handful of positive patients.
- **These numbers carry no generalisation claim**, and the system correctly refused promotion.

### 5.5 PENSIEVE — memory

| Q | Answer |
|---|---|
| 1–2 | Yes: two SQLite schemas (`pensieve.py`: 9 tables; `pensieve_index.py`: 9 tables), a file store, write-once ledgers and review snapshots. |
| 3 | Provenance is strong: input sha256 manifests, model registry, ledger, snapshots with "score visible to reviewer". Expert calls are separated from predictions (separate tables and files). |
| 6 | **Two databases model the same entities** (studies, candidates, expert annotations/calls, missed lesions, corrections). That risks divergence. |
| 8 | **MERGE** into one schema with one authority for each entity. Keep the file-level ledgers as the immutable record and the database as an index. Add **dataset manifests** as first-class, content-addressed objects (§10). |

### 5.6 SHADOW — sandbox

| Q | Answer |
|---|---|
| 1–2 | `shadow_governed.py` is connected (hypothesis registration, NOX-37 gate, named approval). `shadow.py` is dead. The earlier "Shadow Lab demo" was removed (0283000). |
| 3 | It governs adoption well. It does not yet *run* pre-registered experiments end-to-end; TAL ran outside it. |
| 8 | **KEEP + IMPROVE.** Adopt TAL's pre-registration format (hypotheses, criteria and analysis plan committed before data). Shadow runs must use **development folds only, never the lockbox**. |

### 5.7 Actual architecture (as implemented)

```mermaid
flowchart LR
  MRI[SWI / T1 / FLAIR / phase?] --> PREP[prep_anat: FreeSurfer or SynthSeg, bbregister, css_qc gate]
  PREP --> DET[detect_css.py: z-map, 2-D Sato pct ridge, hysteresis, merge]
  DET --> RULES[E1–E29 hard rules; E30 learned css_confidence]
  RULES -->|kept candidates| S4[score_v4 hand product]
  RULES -->|kept candidates| MEAS[~200 measurements + uScore x1-x5 + extent + shape3d]
  RULES -.excluded/dropped: invisible to learning.-> X[(excluded.csv)]
  MEAS --> NOX[NOX: logistic/GBT/forest on 30 cols]
  MEAS --> PATCH[surface-aligned 2.5-D patch incl. footprint]
  PATCH --> LUMOS[LUMOS: 1.4k-param CNN]
  S4 --> MATH[Platt on log s4]
  MATH & NOX & LUMOS --> META[PERCIVAL meta: 6 families, 1-SE, Platt, bands]
  META --> SCORE[candidate Percival Score 0-100]
  DET --> GRADE[score_css: extent, sulci, Charidimou grade]
  REVIEW[expert blind review + missed marks] --> LABELS[eligibility → y]
  LABELS --> NOX & LUMOS & META
```

---

## Section 6 — Detection and segmentation audit

**Sensitivity vs specificity**
- The generator is tuned for a "clean list" (P006 reader feedback drove rules E4–E9; M02–M11 drove E12–E25).
- **No lesion-level sensitivity has been measured** against an independent reference. The only real evidence is [REPORTED]: "reader-added voxels are 93 % outside the dark map and 65 % white-matter-labelled", and an orientation-fair ridge found 0 additional missed marks in 56 studies.
- **Missed-lesion capture** exists (pen marks, ALBUS re-detection, fate report). It is not a *systematic* search: no protocol requires the reader to sweep the whole cortex and state "no further cSS".

**Fragmentation and merging**
- The core is thin and fragmented. **[REPORTED]** core Dice 0.23 vs corrected outlines; a dome on 3 mm slices splits into 9 pieces [SYN].
- Merging at 3 mm misses a one-slice gap at 3 mm slices (finding 9).
- Lesion counts, and hence the sulcal grade, depend on these choices.

**Extent / segmentation**
- albus-extent/1.1 fixed four real bugs (thickness quantisation, cap_frac definition, growth into excluded objects, lost voxels).
- The 5 mm limit is undocumented.
- Expert reference outlines are **anchored**: 15 of 20 were edited from the 5 mm extent, so they cannot validate 5 mm. This was correctly recognised in `SEGMENTATION_GEOMETRY_AUDIT.md`. The independent outline study (two blinded readers, from scratch) is the right fix.

**Anatomical integration**
- FreeSurfer surfaces, Destrieux sulci and bbregister are used for:
  - (a) the search zone and pial distance (detection);
  - (b) the sulcal grade (description);
  - (c) position rules E2, E3, E13, E24, E25, E27.
- The registration gate (edge shift ≤ 1.5 mm → refuse) correctly refuses to treat bad registration as truth.
- **Untested.** Whether anatomy *improves* detection, compared with the SWI-only SynthSeg route, is not established. Run a paired comparison on studies that have both routes. The pathway selection exists (`pathway_rules.py`), so this is feasible.
- The 1.5 mm gate is coarse relative to the on-surface Gaussian width (1.5 mm) used in s4, so the "on surface" evidence is near the registration noise floor.

---

## Section 7 — 3-D morphology and shape learning

| Property | Captured? | Where | Comment |
|---|---|---|---|
| Physical coordinates | Yes | EDTs with `sampling=vox`; Sato σ in mm; refine 1.1 in mm | Good. |
| Anisotropy | Partly | Slice gate in mm; shape3d marks `acquisition_limited` | Hessian `tube_ratio` (σ 0.8, 1.6 mm) on 3 mm slices is not meaningful in z. |
| Length / tortuosity | Yes | `path_length_mm`, `tortuosity`, skeleton (3-D skeletonize on anisotropic voxels: biased) | Resample to isotropic before skeletonising, or use a geodesic on the pial mesh (`surface_features.geo_length_mm` — recorded only, recon-all route). |
| Thickness | Apparent only | 2V/A | Blooming-inclusive (TAL Rev 1). |
| Surface area | Yes | `score_css` pial area; `surf_area_mm2` | **The best physical extent measure** (less protocol-dependent than volume; van Harten 2023 as cited in `score_css.py`). Should be NOX's primary size measure. |
| Curvature, bending | Yes (recorded) | `shape3d` k1/k2/mean/Gauss | Few reliable values on clinical slices [REPORTED]. |
| Sheet vs tube | Yes | Hessian, `struct_cls` | Resolution-limited. |
| Connectivity / branching / venous continuation | Yes | `css_vessel.py`, `vessel_wm_mm` | Physically meaningful vein discriminator. |
| Relation to sulci | Yes | Destrieux mapping, bank_frac, tram | Good. |
| Orientation to B0 | **No** | — | Add F2. |

**What the evidence supports**
- At typical clinical resolution (0.5–0.9 mm in-plane, 2–3 mm slices), **surface-projected 2-D descriptors** carry most of the reliable 3-D information: area on the pial mesh, geodesic length, surface pieces/tram, continuity.
- **Volumetric 3-D shape descriptors** (curvature, sphericity, flatness) are **acquisition-limited**.
- **[REC]** NOX should describe lesions **on the cortical surface** (a 2-manifold), not as voxel blobs. The cortex is the domain of the disease.

**3-D learning for LUMOS**
- Do not add a 3-D CNN, transformer or geometric-deep-learning component at the current N (about 16–50 positive patients).
- Order of experiments (SHADOW, patient-grouped CV, paired Δ log loss):
  1. 2.5-D surface-aligned without footprint;
  2. native 2.5-D (5 slices);
  3. multi-view;
  4. small 3-D CNN on isotropically resampled patches, only once there are at least about 100 positive patients.
- Signed distance fields, graph or skeleton embeddings and topology (persistent homology) are **REJECTED for now**. They have no demonstrated information beyond surface area, continuity and tram descriptors, and they would add a component for its name's sake.

**Validation**: grouped ablation of the surface domain vs volumetric shape domain, stratified by slice thickness (≤ 1.3, ≤ 2.1, > 2.1 mm), with patient-bootstrap CIs.

---

## Section 8 — Machine-learning model audit

| Model | Algorithm | Input → output | Target | Params | Loss / optimiser | Hyper-parameters | Training / inference code | Saved | Validation | Status | Decision |
|---|---|---|---|---|---|---|---|---|---|---|---|
| css_confidence (E30) | L2 logistic, class-balanced | 30 detector features → confidence 0–100, exclusion below cut | Early reader calls | 31 | Log loss / IRLS (`css_model.fit_lr`) | L2 by nested LOPO; cut = LOPO minimum | `fit_confidence.py` / `detect_css.py:1242` | `review/confidence_model.json` (user's Mac) | LOPO | Active when its cut method is `lopo_min` | **REMOVE or MERGE** (learned filter upstream of all labels; training-set overlap with the PERCIVAL test cohort must be checked) |
| Ranker (legacy layer 3) | Logistic | Features → `score_model` | Reader calls | ~20 | Log loss | — | `train_ranker.py` / `rank_candidates.py` | `review/ranker_model.json` if present | Refuses training studies | Legacy | **REMOVE** |
| uScore | Ridge logistic, nested LOPO, inner Platt | x1–x5 → score | Calls | 6 | Log loss | λ nested | `unified_score/uscore/model.py` | — | Nested LOPO | Features re-used in NOX; model not in PERCIVAL | **REMOVE the model; keep x1, x2, x5 as measurements** |
| MATH recalibration | Monotone Platt | log(s4+0.05) → logit | Calls | 2 | Log loss, IRLS, slope ≥ min | eps 0.05 | `ml_component.py` | In model.json | Fold OOF | Active | **REMOVE** as evidence (§4.2); keep s4 for ordering only |
| NOX | L2 logistic / GBT(100, d2, lr .1) / forest(100, d4) | 30 features → logit | Expert calls (eligible) | 31 / ~400 leaves / ~1,600 leaves | Log loss | 1-SE family choice | `learners.py` | registry/vNNN | Shared patient folds; nested | Trained by the user (v001, v002) | **IMPROVE** (domains, ≤ 10 df) |
| LUMOS SmallCNN | CNN | 3 × 49 × 25 maps → logit | Calls (+ missed marks as positives) | 1,425 | Weighted BCE, Adam 3e-3, L2 1e-4 | ≤ 40 epochs, patience 6, batch 64 | `cnn.py` | registry | Patient-held-out early stop; outer folds | Trained by the user | **EXPERIMENT** (ablate footprint; conditional value vs NOX) |
| LUMOS PixelLogistic | L2 logistic on 3×7×5 block means | Maps → logit | Calls | 106 | Log loss | λ nested | `learners.py:243` | registry | Same | Candidate family | **KEEP** as the image baseline |
| LUMOS ensemble | 5 × SmallCNN, augmented, balanced | — | — | 7,125 | — | — | `cnn.SeedEnsemble` | — | — | Candidate family | **REMOVE** at this N |
| Second look | LUMOS scan of non-candidates | — | — | — | — | — | `second_look.py` | — | Inactive until ≥ 50 marks / 10 patients / 70 % recall | Inactive | **KEEP inactive** (correct gating) |
| PERCIVAL meta | Logistic stacks / 150 stumps | 3 logits (+ indicators, gaps, reliability) | Calls | 4–13 / 150 stumps | Log loss | λ nested | `meta.py` | registry | Shared folds, paired bootstrap | Trained (v001 rejected, v002 not accepted) | **SIMPLIFY** |
| Calibration | Platt, fold intercepts, common slope, slope ridge | Meta logit → p | Calls | 2 | — | λ_slope 1.0 | `validation.py` | registry | Within-fold | Active | **IMPROVE** |
| OOD | Mahalanobis, shrinkage covariance, 99th percentile | Features / patch statistics | — | — | — | — | `intelligence.OOD` | — | — | Active | **KEEP** as a flag |
| track3d | Research 3-D tracker | — | — | — | — | — | `imaging/track3d.py` | — | [REPORTED] Dice 0.34 vs core 0.23 on anchored outlines; flags fire on 19/20 | Research | **SHADOW** |

**uScore and reliability predictors**
- x1–x5 carry `reliable / unreliable / unavailable` states, and unreliable values contribute zero. That is a **measurement-reliability** concept.
- The PERCIVAL REL inputs (`rel_albus_tier2`, `rel_nox_missing`, `rel_lumos_spread`) enter **as predictors of cSS** in M4. That conflates *reliability of a measurement* with *probability of disease*.
- Reliability should modulate **uncertainty** (interval width, abstention), not the point probability. Otherwise a model can learn, for example, "missing NOX ⇒ cSS" from sampling artefacts.
- **[REC]** Remove REL from the probability model. Use it only for abstention and intervals.

**Interpretability [REC]**
- Per candidate, show:
  1. the measurements in physical units against reference distributions of expert-confirmed cSS and mimics (percentiles);
  2. which definitional criteria are met;
  3. the image patch;
  4. calibrated probability with an interval;
  5. which inputs were missing or unreliable.
- Drop "linear contributions" of stacked log-odds. With collinear components they are not stable explanations.

---

## Section 9 — Ground-truth and review audit

**What is done well [CODE]**
- **Labels.** Eligibility engine 1.5 (`eligibility.py`):
  - not reviewed ≠ negative;
  - Unsure, out-of-scope and conflicting calls are never used;
  - designated-expert requirement, incomplete-review detection and journal repair;
  - patient identity must be verified;
  - "not primary ground truth" when blinding is unknown or AI was visible.
- **Blinding.** `blind_gate.py` withholds AI outputs per study until a completed blind read, fails closed, and journals any release. The blind read uses blinded candidate ids. Snapshots record whether the score was visible.
- **Missed lesions.** Pen marks, plane-correct since the 2026-11-25 fix, plus ALBUS re-detection and confirmation.

**Remaining scientific problems**

| # | Problem | Why it matters | [REC] |
|---|---|---|---|
| G1 | **Single reader.** Historical repeat-read κ was 0.65 with the AI meter visible and 0.87 hidden (`detect_css.py:124`). | One reader's errors become "truth". κ 0.65 vs 0.87 shows the anchoring effect of AI. | A second blinded expert on at least 20–30 % of studies; κ at candidate, lesion and hemisphere-grade level; adjudication. |
| G2 | **Verification bias.** The reader only adjudicates ALBUS candidates; missed lesions are optional pen marks. | Sensitivity estimates are inflated. Negatives are "not cSS among candidates", not "no cSS in the brain". | A **study-level completeness attestation**: a mandatory final question, "I have reviewed the whole cortex; there is no additional cSS", recorded per hemisphere, with missed-lesion marking *before* candidates are shown in a sub-sample (true independent read). |
| G3 | **Candidate presentation precedes independent read.** The blind read hides scores but **shows candidate outlines**. | Candidate outlines are AI output. A truly independent reference reads the raw images first. | For the reference-standard cohort: phase A free read (draw/mark everything, grade hemispheres) → phase B candidate adjudication. `reference_audit/` already contains such a design (EXPERT_ANNOTATION_PROTOCOL.md). Make it the default for the lockbox cohort. |
| G4 | **Lost historical marks** (before 2026-11-25) | Missing positives in early studies | Flag those studies "missed-lesion search incomplete" and exclude them from sensitivity estimates. |
| G5 | **Label unit mismatch** | Candidates ≠ lesions (fragments, merges) | Define a **lesion** as the expert-adjudicated union of candidates and marks per contiguous sulcal territory. Keep candidate→lesion links. |
| G6 | **Negative studies** | Specificity at patient level needs confirmed cSS-negative patients | Explicit "no cSS" attestations per patient (the G2 question). |

---

## Section 10 — Training pipeline audit

| Stage | Implemented? | Connected? | Notes |
|---|---|---|---|
| MRI → candidates | Yes | Yes | Real data processed: [REPORTED] 82 studies. |
| Expert review | Yes | Yes | [REPORTED] 72 studies with final review file (2026-11-28). |
| Ground truth | Yes | Yes | Eligibility 1.5. |
| Feature extraction / gather | Yes | Yes | Cache v11. Pensieve-moved studies are restored first. |
| Dataset construction | Yes | Yes | Dataset manifests (ds001 …) exist. |
| Splitting | Yes | Yes | Patient-level hash + balance + early-warning test group (see P0-2). |
| Training | Yes | Yes | Real cycles run by the user (v001, v002). |
| Validation | Yes | Yes | validation 2.0 (shared stratified folds, nested). |
| Calibration | Yes | Yes | Within-fold Platt. |
| Registry / promotion | Yes | Yes | Acceptance rules; v002 not accepted. |
| Inference | Yes | Yes | `score_rows`, ledger. |

**Defects and risks**
- **L1 — Lockbox erosion (P0).**
  - The acceptance test consults the locked test group every cycle ("every test consultation uses the milestone", HANDOVER §5c).
  - The group was **re-balanced by outcome** (patients added "without cSS"; patients with expert marks counted "with cSS").
  - It is now a repeatedly used validation set with outcome-dependent composition. The planned *fresh consecutive sealed 30 + 30 cohort, opened once* is the correct remedy and should be made binding.
- **L2 — Hyper-parameter selection inside the reported development numbers.**
  - Family choice (1-SE), λ, outline choice (core vs extent), marks yes/no and meta choice are selected on the same OOF predictions that are reported as "development AUC".
  - "Nested" exists. **Always report the nested estimate** as the development estimate (Varma & Simon, *BMC Bioinformatics* 2006;7:91, doi:10.1186/1471-2105-7-91).
- **L3 — Upstream learned filter (E30).** If `confidence_model.json` was fitted on studies whose patients are now in the test group, the test candidate set is label-informed. **Verify on the user's machine**: intersect `CONF_MODEL["studies"]` with the test partition.
- **L4 — Candidate-level unit.** Many candidates per patient. Patient weights cap at 20. Selection by candidate AUC (§12).
- **L5 — Augmentation physics.**
  - The 1.5 T vs 3 T "simulation" by 2× block averaging changes resolution only. Field strength changes contrast and blooming (ΔR2\* ∝ B0), not only resolution.
  - The ±10 % intensity scale and bias field are fine. Rotation within the surface plane is plausible.
  - **[REC]** Rename it "resolution augmentation" and do not claim field-strength robustness.
- **L6 — Reproducibility.**
  - Seeds are fixed; numpy-only models are deterministic. The registry stores the model JSON and the manifest hashes.
  - **Missing**: a single immutable "training run record" containing the code commit, dataset manifest hash, partition hash, feature schema version, detector sha, preprocessing versions (FreeSurfer 8.2.0, SynthSeg, dcm2niix) and environment lock.
  - Most of these are recorded somewhere. They should be in one content-addressed record.

**Correct training unit**
- Candidate for the candidate classifier, **lesion** for detection metrics, **hemisphere** for grade, **patient** for status.
- All partitions are by **patient**, which is implemented.
- Multiple examinations of one patient: same partition (`check_partitions`). Duplicate examinations: counted once (fingerprint). Both are correct.

---

## Section 11 — Recommended training strategy

| Stage | Goal | Entry criteria | Method | Exit / success criteria |
|---|---|---|---|---|
| **0. Foundation** | Trustworthy reference and measurements | — | (a) Reference protocol with free read then adjudication (G2/G3) on a **sealed consecutive cohort** (target 30 cSS + 30 non-cSS patients, never used for development). (b) Second reader on ≥ 20 % of development studies. (c) Measurement reproducibility: perturbation ICC per NOX measure. (d) `CSS_KEEP_ALL` re-runs to quantify rule losses. | κ (hemisphere grade, weighted) reported with CI. Every NOX measure has an ICC; ICC < 0.75 → not admitted. Rule-loss table published. |
| **1. ALBUS generator** | Maximise lesion-level sensitivity at a tolerable FP load | Stage 0 complete on ≥ 30 development patients with lesion-level reference | Optimise the *few* generator parameters (z threshold, noise-normalised ridge threshold, merge gap, gates) by **FROC**: lesion-level sensitivity vs FP per examination, with patient-bootstrap CIs. Grid or Bayesian search over ≤ 5 parameters, nested by patient. Hard exclusions limited to definitional ones (infratentorial, outside brain, registration failure). | Lesion-level sensitivity ≥ 0.90 (lower CI ≥ 0.80) at ≤ N FP/exam (N set by reader capacity, e.g. 20). Non-inferior to the current detector on sensitivity (margin 0.05). |
| **2. NOX measurements + model** | Discriminate cSS vs mimics among generated candidates | Stage 1 frozen; ≥ 40 positive development patients | Penalised logistic/GAM on 6–8 domain representatives (+ F1/F2 when validated), patient-clustered. Grouped ablation. | Nested patient-level CV: AUC, log loss, Brier, calibration slope with CIs. A domain is kept only if its paired Δ log loss CI excludes 0 *or* it is definitional. |
| **3. LUMOS** | Test whether pixels add information conditional on NOX | Stage 2 frozen; ≥ 50 positive patients | Image baselines (PixelLogistic → SmallCNN without footprint → native 2.5-D). Report **conditional** value: NOX + image vs NOX, paired. | Adopt only if Δ log loss CI < 0 (improvement) in nested CV; otherwise SHADOW. |
| **4. Integration** | Calibrated candidate, hemisphere and patient outputs | Stages 2–3 frozen | Late fusion = one logistic layer on NOX logit (+ LUMOS logit) **or** a single joint model; no math/ALBUS evidence term. Patient-level model: **multiple-instance** aggregation that is a calibrated function of candidate probabilities and counts — for example a logistic on (max p, top-3 mean p, n candidates with p > t, surface area of high-p candidates), fitted at patient level. Hemisphere grade: from expert-confirmable lesions mapped to sulci. | Patient-level AUC with CI; calibration slope CI includes 1; hemisphere-grade weighted κ vs expert. |
| **5. Iteration** | Improve without drift | A locked versioned production model | New data → development only. Retrain on a schedule (e.g. every +20 patients) or on drift detection (OOD rate, calibration-in-the-large on new reviewed data). Compare candidate vs incumbent on the **same** nested folds plus a fixed internal "regression panel" of hard cases (P006 etc.). The lockbox is opened **once** per pre-declared milestone (new sealed cohort each time). | Promotion only if non-inferior on lesion sensitivity *and* better on the pre-declared primary metric. |

**Answers to the specific questions**
- **Train Albus independently first?** Yes. Its objective (lesion recall at a given FP/exam) differs from the classifier's, and downstream models depend on its output distribution. Freeze it during Stages 2–4.
- **Nox and Lumos independently or jointly?** Independently first. Joint (intermediate fusion) training is not justified below about 100–200 positive patients.
- **Late vs intermediate fusion?** Late, with ≤ 3 parameters.
- **Missing component outputs?** NOX measurements: model-based imputation plus missing indicators *only for definitionally missing inputs* (no FLAIR, no phase). Never impute the label-dependent reliability signal.
- **Calibration?** Platt (2 parameters) within nested folds. Isotonic only above about 200 events. Separate calibration for each output level.
- **How new data improves models?** Full refit on all development data (the models are small). No incremental or continual learning, so catastrophic forgetting does not arise. Keep every version. A fixed regression panel catches regressions on known hard cases.
- **When to retrain?** On a schedule tied to new labelled patients, or a pre-declared drift alarm. Never after a single review (already implemented).
- **What triggers rejection?** Worse nested primary metric (paired CI); lesion-sensitivity non-inferiority failure; calibration slope CI excluding 1; any leakage or integrity error.
- **How to demonstrate improvements?** Pre-registered paired comparison on identical patient folds, with the primary metric declared in advance, and a one-time lockbox confirmation.

---

## Section 12 — Validation framework

| Task | Unit | Primary metric | Secondary | CI method |
|---|---|---|---|---|
| Detection (ALBUS) | Lesion (reference) | **FROC**: lesion sensitivity vs FP per exam; partial AUC of FROC up to the reader-capacity FP rate (Chakraborty & Berbaum, *Med Phys* 2004;31:2313, doi:10.1118/1.1769352) | Missed-lesion analysis by location, orientation and slice thickness | Patient cluster bootstrap |
| Candidate classification | Candidate | Log loss, Brier | ROC-AUC, PR-AUC (prevalence-dependent: report prevalence) | Patient cluster bootstrap |
| Segmentation / extent | Lesion | Dice, HD95, boundary F1, surface-area error (mm²) vs **independent** outlines | Volume bias (Bland–Altman) | Bootstrap (Maier-Hein et al., *Nat Methods* 2024;21:195, doi:10.1038/s41592-023-02151-z) |
| Localisation | Lesion | Hit if overlap or centroid within d mm, with d pre-declared | — | — |
| Hemisphere grade | Hemisphere | Weighted κ / exact agreement on 0/1/2 | Focal vs disseminated sensitivity | Bootstrap by patient |
| Patient status | Patient | Sensitivity and specificity at the pre-declared operating point; AUC | Calibration-in-the-large, slope | Wilson / bootstrap |
| Reference reliability | Reader pair | κ (lesion, grade, patient) | % agreement | Bootstrap |
| Calibration | Each level | Calibration slope and intercept, calibration curve (Van Calster et al., *BMC Med* 2019;17:230, doi:10.1186/s12916-019-1466-7) | ECE (secondary only) | Bootstrap |

**Biases to guard against**
- **Spectrum bias.** Use a consecutive sealed cohort, not balanced by selection.
- **Verification bias.** Use free-read lesions (§9).
- **Leakage.** Patient partitions are already in place; verify E30 (L3).
- **Acquisition shift.** Report every metric stratified by B0, vendor, SWI vs GRE, and slice thickness.
- **Institutional generalisability.** Requires an external cohort, which is not available.

**Minimum evidence before any research performance claim**
1. A sealed consecutive cohort of about 30 + 30 patients, opened once, with an independent free-read reference.
2. Patient-level sensitivity and specificity with 95 % CIs. With 30 positives, a sensitivity of 0.90 has a Wilson CI of about 0.74–0.97.
3. Lesion-level FROC with CIs.
4. Agreement of the reference with a second reader.

Report according to TRIPOD+AI (Collins et al., *BMJ* 2024;385:e078378, doi:10.1136/bmj-2023-078378). Until then, Percival is **experimental research decision support**. That status is already stated in the GUI ("not a probability", research wording) and should stay.

---

## Section 13 — Missing capabilities

1. Lesion-level reference objects (expert-adjudicated union of candidates and marks) and **FROC evaluation**.
2. A **study completeness attestation** per hemisphere (explicit negatives).
3. A **free-read-first** protocol for the reference cohort (designed in `reference_audit/`, not default).
4. Measurement **reproducibility (ICC) gate** for NOX admission.
5. **Acquisition-aware normalisation** (TE, B0, SWI vs GRE) and orientation to B0.
6. A **3-D, noise-normalised** ridge/plate filter (or validated alternative) replacing the axial percentile ridge.
7. A **patient-level** and **hemisphere-level** calibrated model.
8. A single **training-run record** (code, data, partition, schema, environment hashes).
9. A rule-level **sensitivity-loss** report from `CSS_KEEP_ALL` runs.
10. An inventory of which studies have **phase / multi-echo** data, needed to decide whether TAL-type physics has a future in this cohort.
11. A **sealed lockbox** procedure with a one-time opening log.

---

## Section 14 — Recommendation matrix

| # | Item | Class | Existing | Problem | Proposed | Benefit | Complexity | Depends on | Validation | Priority |
|---|---|---|---|---|---|---|---|---|---|---|
| R1 | Locked test group | **REPLACE** | Hash split + outcome balancing + repeated consultation | No longer a lockbox | Sealed consecutive cohort; development/validation for every cycle; one logged opening per milestone | Honest generalisation estimate | Low | Data collection | — | **P0** |
| R2 | Reference standard | **ADD/IMPROVE** | Single expert, candidate-first blind read, optional marks | Verification bias; single rater | Free read → adjudication on the reference cohort; second reader ≥ 20 %; completeness attestation | Valid sensitivity; κ | Medium | Reader time | κ with CI | **P0** |
| R3 | Rule cascade E12–E30 | **REPLACE** (soft) | ~45 hard thresholds fitted on 10 patients | Unmeasured lesion loss (≈ 15–20 % order-of-magnitude bound) | `CSS_KEEP_ALL` audit; keep only definitional hard rules; others become features | Recovered sensitivity; learnable | Medium | R2 | Rule-loss table; FROC non-inferiority | **P0** |
| R4 | score_v4 as evidence | **REMOVE** | `math` component in the stack | Hand weights; double counting with NOX | Use s4 for review ordering only; drop it from the meta-model | Removes collinearity | Low | — | Paired Δ log loss | **P0** |
| R5 | E30 learned exclusion | **REMOVE / MERGE** | `css_confidence` upstream | Learned filter on overlapping features; possible test leakage | Disable; its features go to NOX | Clean data flow | Low | Verify L3 | Rule-loss table | **P0** |
| R6 | Development estimate reporting | **IMPROVE** | OOF after selection | Optimistic | Report nested CV as the headline | Honest numbers | Low | — | — | **P0** |
| R7 | Ridge filter | **REPLACE** | 2-D axial Sato, study percentile | Orientation bias; burden-dependent threshold | 3-D multi-scale plate filter, anisotropy-aware, noise-normalised threshold | Location-unbiased sensitivity | Medium | R3 | FROC by orientation bin; P006 regression | P1 |
| R8 | NOX feature set | **IMPROVE** | 30 correlated columns | Non-identifiable coefficients | 6–8 domains, ICC-gated, ≤ 10 df | Stable, interpretable | Medium | R2, ICC | Nested grouped ablation | P1 |
| R9 | Apparent physical quantities | **IMPROVE** | thickness/volume/extent | Blooming- and protocol-dependent | Rename "apparent"; record TE/B0/voxel; prefer pial surface area | Correct science | Low | — | — | P1 |
| R10 | Patient and hemisphere outputs | **ADD** | Candidate score only | Wrong unit for the research question | MIL-style calibrated patient model; grade from lesions | Clinically meaningful outputs | Medium | R2 | Patient AUC, κ grade | P1 |
| R11 | PERCIVAL meta families | **SIMPLIFY** | 6 families, REL as predictors | Over-parameterised; reliability ≠ probability | One late-fusion logistic; REL only in uncertainty/abstention | Stability | Low | R4 | — | P1 |
| R12 | Pensieve | **MERGE** | Two DB schemas | Divergence risk | One schema + immutable files | Integrity | Medium | — | Migration tests | P1 |
| R13 | Dead modules | **REMOVE** | `albus.py`, `nox.py`, `lumos.py`, `shadow.py`, `unified_fusion.py`, `math_component.py`, `characteristics_component.py` | Misleading architecture | Delete or move to `legacy/` | Clarity | Low | Import check | Test suite | P1 |
| R14 | Training-run record | **ADD** | Scattered provenance | Reproducibility | Content-addressed run record | Reproducibility | Low | — | Re-run equality | P1 |
| R15 | LUMOS footprint channel | **EXPERIMENT** | Channel 3 = detector mask | Not independent of NOX | Ablation; native 2.5-D variant | Independence | Low | R8 | Paired Δ log loss | P2 |
| R16 | Acquisition features F1/F2 | **EXPERIMENT** | — | Protocol-dependent darkness | ΔR2\*_eff, cos²θ | Cross-protocol robustness | Medium | Metadata | Variance explained by protocol ↓ | P2 |
| R17 | Extent rule (5 mm) | **IMPROVE** | Undocumented | Anchored references | Independent outline study (designed) | Valid segmentation | Medium | Readers | Dice/HD95 vs independent outlines | P2 |
| R18 | Phase evidence (E10) | **EXPERIMENT** | Opt-in dipole fit | Unvalidated | Validate on CT-confirmed calcification | Mimic specificity | Medium | Phase availability | Sens/spec | P2 |
| R19 | Surface-based morphology | **IMPROVE** | Recorded only (`surface_features.py`) | Not used | Make pial-mesh area / geodesic length / pieces the core shape domain | Resolution robustness | Medium | recon-all route | Ablation by slice thickness | P2 |
| R20 | TAL susceptibility estimator | **EXPERIMENT (SHADOW)** | Synthetic only | Needs complex multi-echo | Feasibility on the real subset with phase | Physical quantification | High | R10-inventory | Pre-registered | P3 |
| R21 | 3-D CNN / geometric DL / shape embeddings | **REJECT for now** | Design doc only | No data to support | Revisit at ≥ 100 positive patients | — | High | — | — | P3 |
| R22 | QSM | **EXPERIMENT** | — | — | Feasibility | Direct χ | High | Phase | — | P3 |
| R23 | Governance (blind gate, eligibility, ledger, registry, pre-registration) | **KEEP** | — | — | — | — | — | — | — | — |
| R24 | Sulcal grading (score_css) | **KEEP + validate** | Charidimou / Boston v2.0 | Grade agreement untested | Weighted κ vs expert grades | Clinical validity | Low | R2 | κ | P1 |

---

## Section 15 — Proposed future architecture

```mermaid
flowchart TB
  subgraph INPUT[Acquisition-aware input]
    MRI[SWI or GRE magnitude · phase if present · T1 · FLAIR] --> META0[protocol record: B0, TE, vendor, voxel, SWI/GRE]
    MRI --> ANAT[FreeSurfer / SynthSeg, registration QC gate]
  end
  subgraph ALBUS[ALBUS — candidate generator, sensitivity-first]
    GEN[3-D noise-normalised plate/line filter + z-map in search zone]
    HARD[definitional hard rules only: outside brain, infratentorial, registration fail]
    GEN --> HARD
  end
  subgraph NOX[NOX — measurement layer, no classifier]
    DOM[6–8 domains, ICC-gated, physical units, reliability state:\n darkness ΔR2*eff · pial surface relation · sheet vs tube ·\n venous continuity · position · surface area/geodesic length · FLAIR · phase]
  end
  subgraph LUMOS[LUMOS — optional image evidence]
    IMG[image patch without detector mask → logit; adopted only if conditional value > 0]
  end
  subgraph PERCIVAL[PERCIVAL — single decision model]
    CAND[candidate model: penalised logistic/GAM on NOX (+ LUMOS logit)]
    LES[lesion assembly → sulcal mapping → hemisphere grade]
    PAT[patient model: calibrated MIL aggregation]
    UNC[uncertainty: cluster bootstrap · conformal abstention · OOD · reliability]
    CAND --> LES --> PAT
    CAND --> UNC
  end
  ANAT --> ALBUS
  META0 --> NOX
  HARD --> DOM --> CAND
  HARD --> IMG --> CAND
  REF[Reference standard: free read → adjudication, 2nd reader, completeness] --> TRAIN[Training: nested patient CV, FROC, run record]
  TRAIN --> CAND & PAT
  LOCK[(Sealed lockbox, opened once per milestone)] -.final evaluation only.-> PAT
  SHADOW[SHADOW: pre-registered experiments on dev folds — TAL, QSM, 3-D models] -.evidence + approval.-> TRAIN
  PENSIEVE[(PENSIEVE: one schema + immutable ledgers, manifests, run records)] --- TRAIN & REF & PERCIVAL
```

**Key differences from today**
1. ALBUS becomes a generator only, not an evidence source.
2. The rule cascade shrinks to definitional rules.
3. NOX becomes a measurement *layer*; there is one classifier.
4. LUMOS must earn its place conditionally on NOX.
5. Outputs exist at lesion, hemisphere and patient level.
6. Reliability drives uncertainty, not the probability.
7. The reference standard and lockbox are first-class components.

---

## Section 16 — Prioritised implementation roadmap

**P0 — scientific correctness and critical defects** (before any further model training is interpreted)
1. **Lockbox.** Freeze the current test group as "early-warning validation". Define and seal a fresh consecutive cohort (target 30 + 30), with a one-opening log (R1).
2. **Reference standard.** Free-read-first protocol on the sealed cohort; second reader; per-hemisphere completeness attestation; flag the pre-2026-11-25 studies with lost marks (R2, G2–G4).
3. **Rule-loss audit.** Run `CSS_KEEP_ALL=1` on all reviewed studies and tabulate lesions and non-cSS removed per rule. Demote rules with measurable lesion loss (R3).
4. **Remove double counting.** Drop `math` from the meta-model inputs, or drop s4's inputs from NOX (R4). Disable E30 after verifying its training studies against the test partition (R5, L3).
5. **Report nested CV** as the development estimate (R6).

**P1 — essential architecture and pipeline**
6. 3-D noise-normalised ridge (R7) with FROC by orientation bin and the P006 regression check.
7. NOX domains with an ICC gate (R8). Rename apparent quantities (R9). Make surface-based morphology the core shape domain (R19).
8. Patient and hemisphere outputs (R10). Grade-κ validation (R24).
9. Simplify meta and move REL to uncertainty (R11). Merge Pensieve schemas (R12). Remove dead modules (R13). Add the run record (R14).

**P2 — model and mathematical improvements**
10. LUMOS footprint ablation and native 2.5-D (R15). Acquisition features (R16). Independent outline study for the extent rule (R17). Phase/E10 validation (R18).

**P3 — advanced research (SHADOW, pre-registered)**
11. TAL estimator feasibility on real phase/multi-echo data (R20). QSM (R22). 3-D CNNs and geometric learning only at ≥ 100 positive patients (R21).

---

## Section 17 — Real-data training readiness

| Step | Status | Evidence |
|---|---|---|
| 1. Synthetic pipeline testing | **Done** | Isolated suite reported 723/0 [REPORTED]; 30 targeted tests re-run here [RUN] |
| 2. Real MRI preprocessing | **Done (operational)** | [REPORTED] 82 studies processed; memory scheduler for SynthSeg peaks; one study invalid (1-slice localiser, Study-026, re-run needed) |
| 3. Real expert annotation | **Partial** | [REPORTED] 72 final reviews; single expert; marks before 2026-11-25 lost; no second reader; no completeness attestation |
| 4. Dataset construction | **Done (mechanically)** | ds001: 48 studies, 33 cSS candidates in 16 development patients [REPORTED, 2026-11-28] |
| 5. Initial model training | **Done as an internal experiment** | v001 (rejected; validation bug since fixed), v002 (not accepted) [REPORTED] |
| 6. Internal validation | **Not credible yet** | Test group of 9–15 patients, consulted repeatedly and outcome-balanced; patient AUC 0.52 on 8 vs 6 patients [REPORTED] |
| 7. Independent validation | **Not started** | No sealed cohort, no external data |

**Conclusion.**
- The earlier statement "real training blocked by the absence of a completed real cohort and expert labels" is **no longer literally true**: real training cycles have run on the user's machine.
- It **remains true in substance**: no real-data result can yet support a performance claim.
- The binding constraints are now **reference-standard quality** (single reader, verification bias) and **sample size** (16 → ≥ 40–50 positive development patients), not software.

---

## Section 18 — Final scientific verdict

Percival's engineering discipline is already research-grade:
- blinded review gating, patient-level partitions, eligibility rules, immutable ledgers;
- honest self-audits, and a pre-registered physics branch that reports its own failures.

Its **scientific core has not kept pace**:
- The detector is a 30-rule cascade fitted to 10 patients from one non-expert reader, and its sensitivity cost is unmeasured.
- Its hand-weighted score is stacked with a learner that reuses the same measurements.
- Its physical quantities ignore blooming and acquisition.
- Its learning target is the detector's candidates rather than the patient's lesions.

The ALBUS/NOX/LUMOS/PERCIVAL/PENSIEVE/SHADOW naming describes the *intended* architecture well. Several of the named modules do not run, and several of the running layers duplicate each other.

**The three most important changes**
1. **Make the reference standard and the lockbox real.** Free read first, a second reader, explicit negatives, and one sealed consecutive cohort opened once. Without this, no other improvement can be demonstrated.
2. **Turn ALBUS into a sensitivity-first generator tuned by FROC**, with only definitional hard rules, and measure what the current rules cost.
3. **Collapse the evidence layers into one interpretable, physically grounded decision model** that produces calibrated candidate, hemisphere and patient outputs. Physics enters through acquisition-aware normalisation and surface-based morphology. TAL-style susceptibility estimation stays in SHADOW until phase/multi-echo data exist in the cohort.

Deep and 3-D learning, shape embeddings and QSM are legitimate future research. At the present cohort size, none of them is justified in production.

---

### Appendix A — Additional references

- Wardlaw JM et al. STRIVE. *Lancet Neurol* 2013;12:822–838. doi:10.1016/S1474-4422(13)70124-8
- Fischl B. FreeSurfer. *NeuroImage* 2012;62:774–781. doi:10.1016/j.neuroimage.2012.01.021
- Destrieux C et al. Automatic parcellation of human cortical gyri and sulci. *NeuroImage* 2010;53:1–15. doi:10.1016/j.neuroimage.2010.06.010
- Greve DN, Fischl B. Boundary-based registration. *NeuroImage* 2009;48:63–72. doi:10.1016/j.neuroimage.2009.06.060
- Billot B et al. SynthSeg. *Med Image Anal* 2023;86:102789. doi:10.1016/j.media.2023.102789
- Gregoire SM et al. MARS. *Neurology* 2009;73:1759–1766. doi:10.1212/WNL.0b013e3181c34a7d
- Dawid AP, Skene AM. Observer error rates via EM (multi-reader latent truth). *Appl Stat* 1979;28:20–28. doi:10.2307/2346806
- Ilse M, Tomczak J, Welling M. Attention-based deep multiple instance learning. ICML 2018, PMLR 80:2127–2136
- Isensee F et al. nnU-Net. *Nat Methods* 2021;18:203–211. doi:10.1038/s41592-020-01008-z

Citations are given from the auditor's knowledge and should be checked against the publisher's record before reuse in a manuscript. "van Harten 2023" is cited as it appears in `score_css.py` and was not independently verified.

### Appendix B — Reproduction notes for this audit

```
git fetch origin '+refs/heads/*:refs/remotes/origin/*' '+refs/tags/*:refs/tags/*'
git worktree add --detach <scratch>/p0  origin/claude/phase0-safety          # 0722a2c
git worktree add --detach <scratch>/tal origin/claude/percival-model-tal-research-f9foke
cd <scratch>/p0/cSS_pipeline_v4.13
HOME=$(mktemp -d) CSS_BASE=$(mktemp -d) python3 -m pytest -q tests/test_percival_architecture.py tests/test_validation_m1.py
```

Order-statistic bound (§4.3): for continuous i.i.d. data, P(X_new > max(X_1..X_n)) = 1/(n+1); with n = 61 and k rules, 1 − (61/62)^k.
LUMOS parameter count (§8): 3·9·8+8 + 8·9·16+16 + 2·16+1 = 224 + 1,168 + 33 = 1,425.
