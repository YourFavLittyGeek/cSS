# Segmentation geometry audit: the ALBUS full extent (2026-12-01)

**Status: findings for approval. Nothing in the pipeline was changed.**
- The production detector, `refine.py` (albus-extent/1.0, 5 mm), and NOX's accepted 30-measurement configuration (v000) are unchanged.
- No mask, measurement or record was written. Every extent here was recomputed in memory.
- The recomputation reproduces the stored production extent and its 7 measures **exactly**, checked on 3 real studies and in the test.
- The NOX 37-measurement framework is frozen as tag `nox37-experimental-baseline` (b8afcd2; module sha256 259b054f…0207).

**Tools and results**
- Tool: `tools/segmentation_geometry_audit.py` (read only; it refuses an output folder inside the project).
- Test: `tests/test_segmentation_geometry_audit.py`.
- Raw results (per candidate, CSV + JSON): `~/PERCIVAL_SEGMENTATION_AUDIT/`.
- Data: the development project (75 studies with a dark map; 68 have candidates, 1,033 candidates). Expert calls are from
  `review/ID_calls.csv` (76 cSS, 332 Vessel, 311 Normal, 245 Artifact, 67 Microbleed).
- Expert-corrected outlines: 20 candidates in 10 studies, one reviewer. Four more studies with outlines have no dark map on disk and could
  not be audited.

**Evidence labels:** **[REAL]** = real MRI from the project. **[SYNTHETIC]** = phantoms with a known lesion, which show mechanism only and
are never evidence about real lesions.

---

## 1. Is the 5 mm limit scientifically justified?
**Finding: no documented justification.**
- The value is inherited from `score_css.py` (`GROW_MM = 5.0`, "van Harten-style seeded region growing"). No source in the repository gives
  5 mm, and the cited method was not checked for that number.
- **[REAL] The 5 mm cap, not the image, often sets the size.** In about half of all candidates the growth is stopped by the 5 mm cap rather
  than by the end of the dark voxels:
  - cap_frac > 0.2 in 51 % of cSS, 61 % of Vessel, 58 % of Normal and 43 % of Artifact candidates;
  - the leak warning is on for 43–61 % of every class.

  So for those candidates the extent's size is an artefact of the parameter.
- **[REAL] Expert outlines look like they support 5 mm, but the comparison is circular.**
  - On the 20 corrected outlines, 5 mm had the best median Dice (0.94; 4 mm 0.81, 6 mm 0.84, core 0.23) and was the best fixed limit for
    17/20.
  - But 15/20 outlines were drawn **starting from the 5 mm extent itself**. For those, Dice with 5 mm is 0.96; for the 5 not started from
    it, 0.46.
  - Editing an outline made with 5 mm favours 5 mm. **This does not validate 5 mm.**
- **[SYNTHETIC] Beyond 1–3 mm, distance adds little lesion and some vessel.** Lesion recovery plateaus after 1–3 mm. The extra distance
  mainly adds vessel capture when a vessel touches the lesion:
  - with a vessel within 2 mm, 1 mm captures it in 19 % of phantoms and 3–8 mm in 44 %;
  - for 3 mm-thick lesions, Dice is 0.905 at 1 mm and 0.80 at 5 mm;
  - for 1 mm lesions, Dice rises slowly, 0.49 at 1 mm to 0.57 at 8 mm.

## 2. Alternative fixed and adaptive expansions
- **[REAL] No alternative improved agreement** with the (anchored) expert outlines. Mean Dice difference vs 5 mm, with patient-bootstrap CI:

  | Rule | Δ Dice | 95 % CI |
  |---|---|---|
  | 4 mm | −0.064 | [−0.136, −0.033] |
  | 6 mm | −0.016 | [−0.072, −0.014] |
  | 3 × core thickness | −0.013 | [−0.17, −0.004] |
  | knee rule (stop when growth per mm < 5 % of the core) | −0.032 | — |

  Because of the anchoring, this cannot show that 5 mm is *right*. It only shows that the current references cannot tell the rules apart.
- **[SYNTHETIC] Adaptive rules help thin lesions slightly.** The knee rule gives Dice 0.69–0.70 vs 0.66 for 5 mm, but it does not reduce
  vessel capture.
- **[REAL] The dark map limits growth more than the distance does.** Where the reviewer outlined much more than the extent (7 of 20), the
  extent's sensitivity stays at 0.07–0.40 whatever the limit, because the voxels the reviewer added are not in the dark map:
  - 93 % of the reviewer-added voxels lie outside the dark map;
  - 65 % of the reviewer-added voxels carry a white-matter label, which the detector's search zone excludes by design.

  The growth limit cannot reach them. The levers are the **darkness threshold** (z < −1.5) and the **zone definition**, not the distance.

## 3. Preservation and traceability
- **Kept, and traceable:**
  - the ridge core `ID_candidates.nii.gz` is never modified (its hash is recorded in `ID_extent.json`);
  - the extent is versioned, with input hashes for the SWI, the core list and the dark map;
  - each reference record stores the extent version and inputs it was drawn against, the start point, the read phase and the time.

  For all 20 audited outlines the candidate list is unchanged since drawing, so none are stale.
- **Gaps:**
  1. **[REAL] Stored extents are out of date in about half the studies.** Only 32 of 68 studies have an up-to-date stored extent; the rest
     were made from older inputs or never made. That's safe (a stale extent is never shown, and it is regenerated on demand), but it means
     the stored set is not a frozen snapshot.
  2. **The extent record does not name the anatomical segmentation.** The dark map depends on the labels, and only the detector manifest
     records them. 17 of 81 studies use SWI-only anatomy (SynthSeg on SWI), which is coarser.
  3. **Re-saving an outline overwrites its voxels.** The log keeps every save's metrics (64 saves for 20 candidates; 22 for one), but the
     earlier voxels are lost, so intra-rater change cannot be measured afterwards.

## 4. What the expanded boundary captures **[REAL]**
- **The growth shell (extent minus core) never contains white matter**, by construction (the search zone excludes it). It is cortex + CSF,
  in different proportions by expert call (median share of the shell):

  | Expert call | cortex | CSF | vessel map | growth ratio (median) | touches another candidate's extent |
  |---|---|---|---|---|---|
  | cSS (76) | **0.62** | 0.38 | 0.15 | 3.1 | 39 % |
  | Vessel (332) | 0.33 | **0.67** | 0.16 | 5.3 | 35 % |
  | Normal (311) | 0.33 | 0.66 | 0.16 | 4.7 | 63 % |
  | Artifact (245) | 0.50 | 0.49 | 0.25 | 3.9 | 64 % |

  For non-cSS candidates the growth runs mainly through dark sulcal CSF, along vessels and sulcal structures.
- **Against the expert outlines:**
  - the agreed growth was 43 % cortex and 56 % CSF (14 % in the vessel map);
  - what the extent added that the reviewer removed was 68 % CSF and 15 % vessel map (small: 1,000 voxels in 12 candidates);
  - what the reviewer added that the extent missed was mostly outside the dark map (see 2).
- **Descriptive only, not a test:** the shell's cortex share separates cSS from the other calls better than any of the 7 measures. On the
  same development calls, AUC 0.72 for the cortex share; growth_ratio 0.37 and cap_frac 0.49 (chance).

  It is a **hypothesis** for Shadow Lab, not evidence.

## 5. Repeatability and spatial stability of the 7 measures **[REAL]**, 20 studies
Agreement is ICC(A,1) between the baseline measure and the measure after the perturbation. Read 0.75–0.9 as good, > 0.9 as excellent and
< 0.5 as poor (Koo & Li 2016).

| Perturbation | extent_mm3 | growth_ratio | thickness | contrast | slices | extent_mm | cap_frac |
|---|---|---|---|---|---|---|---|
| exact repeat / translation | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 |
| dark map ±1 voxel (registration) | 1.00 | 0.98 | 0.96 | **0.77** | 1.00 | 1.00 | 0.97 |
| core +1 voxel | 1.00 | **0.50** | 0.98 | 0.97 | 1.00 | 1.00 | 0.94 |
| core −1 voxel | **0.68** | **0.01** | 0.94 | 0.91 | 0.88 | 0.85 | **0.58** |
| every second slice (resolution) | 1.00 | 0.83 | 0.93 | 0.81 | **0.61** | 0.98 | **0.44** |
| limit 4 mm / 6 mm | 0.99 / 1.00 | 0.88 / 0.93 | 0.95 / 0.98 | 0.96 / 0.98 | 1.00 | 1.00 | 0.87 / 0.95 |

The measures are deterministic and translation-exact. **growth_ratio** depends on the core's size (it is a ratio to the core volume), and
**cap_frac** depends on the limit and the slice thickness. **extent_slices** is a count, so it changes with slice thickness.

**Validity against the expert outlines (n = 20, anchored):**

| Measure | ICC(A,1) |
|---|---|
| extent_slices | 0.94 |
| extent_mm3 | 0.81 |
| thickness_mm | 0.59 |
| contrast_in_out | 0.52 |
| extent_mm | 0.42 |
| growth_ratio | 0.29 |

## 6. Can expert-corrected outlines serve as an independent reference?
**Not yet.** The current outlines:
- come from one reviewer;
- cover only 20 candidates in 10 studies;
- were mostly made by editing the AI extent (15/20), so they are anchored to it;
- were all drawn in the initial read only;
- vary widely in what was included (one outline is 13× the extent);
- were drawn with the extent visible as the starting outline;
- have no second reader and no repeat.

They are useful as **quality feedback** but cannot evaluate the AI outline independently. Section 9 gives the protocol that would make
them independent.

## 7. Are the 7 extent measures reliable enough for NOX experiments?
**Partly.** Based on the perturbation ICCs, the validity ICCs and what each measure means:

| Measure | Verdict | Reason |
|---|---|---|
| extent_mm3 | **reliable enough** | stable (ICC ≥ 0.99 except core erosion 0.68), validity 0.81 |
| thickness_mm | **reliable enough** | stable ≥ 0.93, validity 0.59 (moderate) |
| contrast_in_out | **usable with caution** | registration 0.77, resolution 0.81, validity 0.52 |
| extent_mm | **usable with caution** | stable ≥ 0.85, validity 0.42 |
| extent_slices | **replace** | a slice count: resolution ICC 0.61; craniocaudal length in mm would be protocol-independent |
| growth_ratio | **not reliable** | core erosion ICC 0.01, validity 0.29; it measures the core as much as the lesion |
| cap_frac | **QC flag, not a predictor** | depends on the limit and the slice thickness (0.44); it says *where growth stopped*, not what the lesion is |

## 8. Mathematical recommendations (not implemented; for approval)
1. **Record why growth stopped.** Add a derived *boundary type* per candidate: image-bounded (growth ended in the dark map) vs cap-bounded
   (cap_frac > 0.2). Report cap-bounded extents as lower bounds. Don't treat the volume as a lesion size where the cap decided it.
2. **Use the dark-path distance rather than straight-line distance.** Measure the limit as the geodesic distance along the dark voxels from
   the core. On a curved band, the straight-line distance can cut through CSF.
3. **Test the darkness threshold and the zone, not only the distance.** The reviewer-added voxels lie outside the dark map, partly
   white-matter-labelled, especially with SWI-only anatomy. A z-threshold sweep (−1.0 / −1.5 / −2.0) needs the detector's z map, which is
   detector-side work for a later stage.
4. **Change the NOX experimental set** (a revision of the frozen framework, not yet done):
   - keep extent_mm3 and thickness_mm;
   - keep contrast_in_out and extent_mm with their caveats;
   - replace extent_slices by craniocaudal extent in mm;
   - drop growth_ratio, or replace it by log(extent volume) − log(core volume) with a stability check;
   - move cap_frac to a QC covariate or stratum.
   - Shadow Lab may test the shell composition (cortex / CSF / vessel shares) as **new hypotheses**.
5. **Provenance:**
   - add the anatomy-label hash and the dark-map provenance to `ID_extent.json`. This is a new version albus-extent/1.1; old extents become
     stale and are regenerated, and only derived files change;
   - make reference outlines **append-only**, keeping every saved voxel set, so intra-rater change can be measured.

## 9. Proposed validation experiment (prespecified, read-only analysis)
**Reference standard.** An *independent outline mode* in the reviewer (needs approval; not built):
- outlines start from the **core or blank**, never the extent, and the extent stays hidden;
- candidates in random order; development patients only;
- **two readers**, blind to each other;
- 20 % redrawn after at least 2 weeks for intra-rater agreement;
- consensus by union-then-adjudication, or STAPLE.

**Sample.**
- At least 60 cSS candidates from at least 20 patients, plus at least 60 mimics (Vessel / Normal).
- Stratified by anatomy route (T1 vs SWI-only) and field strength.
- 50–60 candidates give an ICC 95 % CI of about ±0.1 around 0.8.

**Rules compared, all in memory:**
- fixed 2–8 mm;
- geodesic limit;
- thickness-adaptive;
- knee;
- darkness-threshold variants, if the z map is available.

**Endpoints.**
- **Primary:** per-lesion Dice with the consensus reference, with a patient-clustered bootstrap. A rule is acceptable if its Dice is within
  0.05 of the readers' own inter-rater Dice; it can't be asked to beat the readers.
- **Secondary:**
  - HD95;
  - volume bias (Bland–Altman);
  - CSF / vessel-map capture beyond the reference;
  - the share of cap-bounded extents.
- **Measure reliability:** ICC(A,1) of each measure against the reference-derived value, and under the perturbations above.

**Entry rule for NOX experiments.** Perturbation ICC ≥ 0.75 **and** validity ICC ≥ 0.60. Only the qualifying measures go into a new NOX 37
framework run.

**Decision gates (each needs your approval):**
1. Choose the growth rule.
2. Revise the experimental measurement set.
3. Run the framework on real labels.

The production detector and NOX change only after gate 3 passes.

## Limitations
- **Real evidence is small and anchored:** 20 corrected outlines, one reviewer, 75 % drawn from the extent.
- **Expert calls come from the shared calls file**, which is not adjudicated consensus. The cSS count is small (76).
- **No study-level held-out set was used**, because this is a geometry audit, not a performance claim. The univariate AUCs are descriptive.
- **Anatomy classes come from each study's own labels.** 17 studies use SWI-only SynthSeg, so "white matter" in the reviewer-added voxels
  can partly be mislabelled cortex.
- **The perturbations simulate** registration (dark map shifts), detector boundary (core ±1 voxel) and resolution (every second slice).
  They are not real re-scans; test–retest MRI would be needed for true repeatability.
- **The synthetic phantoms are simplified:** one band, one vessel, a fixed partial-volume rim.

## Decisions requested
1. Approve the **boundary-type flag** and the **provenance version (albus-extent/1.1)**. Both derived; no core or detector change.
2. Approve the **independent outline mode** in the reviewer and the reference protocol (section 9).
3. Approve **revising the NOX experimental extent set** per section 7. This changes the frozen framework, so it would become a new
   framework version.
4. Approve **append-only reference outlines**.
5. Keep **5 mm** as the production rule until the independent-reference experiment is done. The current evidence can neither justify
   changing it nor validate it.
