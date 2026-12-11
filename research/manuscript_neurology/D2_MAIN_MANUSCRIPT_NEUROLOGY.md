---
title: "A Reproducible Computational Method for Identifying Candidate Cortical Superficial Siderosis on Susceptibility-Sensitive MRI: Development and Internal Evaluation"
---

**Article type:** Research Article (*Neurology*®). **DRAFT, NOT FOR SUBMISSION WITHOUT AUTHOR VERIFICATION** (see Deliverable 6).

**Title:** A Reproducible Computational Method for Identifying Candidate Cortical Superficial Siderosis on Susceptibility-Sensitive MRI: Development and Internal Evaluation

**Running title:** Computational candidate detection of cSS

**Authors and affiliations:** [AUTHOR TO SUPPLY]
**Corresponding author:** [AUTHOR TO SUPPLY]
**Search terms:** [AUTHOR TO SELECT from the journal list]: cerebral amyloid angiopathy; MRI; intracerebral hemorrhage; diagnostic test assessment; all imaging.
**Submission type / word counts:** title [count at submission]; abstract 333 words; main text 3508 words (bracketed author placeholders included) (Introduction to Conclusion); references 26; display items 6 (2 figures, 4 tables).
**Study funding:** [AUTHOR TO SUPPLY]
**Disclosures:** [AUTHOR TO SUPPLY]

---

## Abstract

**Background and Objectives.** Cortical superficial siderosis (cSS) is a core imaging marker of cerebral amyloid angiopathy and is associated with future lobar intracerebral hemorrhage. Its detection on MRI is laborious and reader-dependent. We developed a fully specified computational method that proposes and ranks candidate cSS regions, and evaluated its component steps in development data.

**Methods.**
- *Design.* Retrospective, single-source development study.
- *Method.* A rule-based detector (ALBUS) generated candidates from local darkness, a pial search band, ridge filtering and morphological rules. A feature model (NOX; penalized logistic regression) ranked the candidates. A stacked combination of the two produced the candidate-level Percival score. An image network (LUMOS) was evaluated but inactive.
- *Reference standards.* One expert's candidate-assisted calls (R1), and a second reader's aid-free read (R2) of a design-stratified subset.
- *Evaluation.* Patient-grouped cross-validation on frozen folds, repeated over 5 seeds.

**Results.**
- *Cohort.* After 1 exclusion, 116 examinations remained (106 patients by the benchmark identity mapping).
- *Candidates.* The detector produced 1,765 candidates; R1 labeled 1,761, of which 139 were cSS.
- *Candidate-level discrimination* (AUROC, mean [range over 5 seeds]):
  - detector score: 0.707 [0.694–0.724];
  - feature model: 0.910 [0.906–0.914];
  - stacked score: 0.911 [0.906–0.916], with no evidence of improvement over the feature model.
- *Detection of R2 lesions* (55 examinations; 141 lesions in 34; inverse-probability-weighted):
  - lesion sensitivity 0.47 (95% CI 0.29–0.69); unweighted 53/141;
  - hemisphere sensitivity 0.84 (0.76–0.92);
  - patient sensitivity 0.87 (0.79–0.96).
- *Missed R2 lesions.* Of the 88 not shown, 65 were never generated as candidates. 37 of these 65 came from a single examination.
- *Reader agreement.* R1 and R2 agreed moderately on hemisphere grades (weighted κ 0.41, 0.27–0.54).

**Discussion.** Among generated candidates, ranking was good. Lesion detection was limited by candidate generation. All estimates are internal development estimates against single-reader references, without independent testing. The method is not a diagnostic test and does not replace expert review. Before any clinical evaluation it needs:
- improved candidate generation;
- an adjudicated multi-reader reference standard;
- independent, external validation.

---

## Introduction

### Why cSS matters
- Cortical superficial siderosis (cSS) is linear hemosiderin deposition in the superficial cortical layers and the overlying leptomeninges.[1,2]
- In older adults without trauma, its main cause is cerebral amyloid angiopathy (CAA).
- It is a supporting hemorrhagic marker in the Boston criteria version 2.0.[3]
- Its extent (focal, ≤ 3 sulci; disseminated, > 3 sulci) is associated with the risk of future lobar intracerebral hemorrhage and with transient focal neurological episodes.[2,4]
- Reliable detection and grading therefore matter for diagnosis, prognosis and antithrombotic decision-making in CAA, as well as for research cohorts.

### Why susceptibility-sensitive MRI is used, and its limits
- Hemosiderin is paramagnetic. It shortens T2* and perturbs the local magnetic field, so it appears hypointense on T2*-weighted gradient-echo (GRE) and susceptibility-weighted imaging (SWI).[5,6]
- The same physics creates difficulties:
  - The apparent size and darkness of a lesion depend on field strength, echo time, voxel size and orientation ("blooming").
  - Partial-volume averaging in thick slices dilutes thin deposits.
  - Mimics are common: cortical and sulcal veins, susceptibility artifacts at air–bone interfaces, and microbleeds.[1,7]
- Visual grading requires slice-by-slice inspection of every sulcus, and agreement between readers is imperfect.

### Why automation is difficult
cSS is thin, curvilinear and follows the folded cortical surface. Unlike microbleeds, it is not a compact blob, so methods designed for microbleed detection do not apply directly. Published computational work on cSS is scarce. [AUTHOR TO VERIFY AND CITE any prior automated cSS detection studies; none were verified for this draft.]

### Gap and objective
There is no fully specified, reproducible computational method for cSS whose individual steps can be inspected and evaluated separately. We describe such a method. We report its internal development performance for five distinct tasks, which we keep apart throughout:
1. candidate generation;
2. candidate-level classification;
3. lesion detection;
4. hemisphere- and patient-level detection;
5. agreement with expert grading.

Clinical diagnosis is not evaluated.

---

## Methods

### Study design, setting and cohort
- **Design.** Retrospective development study of clinical susceptibility-sensitive MRI examinations held in a single research project. [AUTHOR TO SUPPLY: institution(s), period, referral population, clinical indications, inclusion and exclusion criteria, and the clinical characteristics of patients (age, sex, CAA status).]
- **Cohort.** A read-only recovery audit identified 117 examinations with a completed expert review.
  - 99 examinations mapped one-to-one to 99 pseudonymized patients.
  - For 18 examinations the patient mapping was held only in an identity vault, which was not opened for this work.
  - One examination (Study-020) was excluded from all model evaluation by the data owner. The reason is not recorded.
- **Patient identity in model evaluation.** The evaluation used the 116 remaining examinations, grouped into 106 patients by the evaluation software's own identity mapping. **This differs from the 99 resolved patients of the recovery audit.** The discrepancy has not been reconciled (Table 1).

### Ethics
[AUTHOR TO SUPPLY: approving ethics committee or IRB and reference number; whether informed consent was obtained or waived; data-protection basis.]

All outputs used study codes and salted hashes of pseudonymous identifiers. No names, record numbers or accession numbers were used.

### MRI acquisition
- Examinations were acquired on 3 T and 1.5 T scanners with SWI or T2*-GRE magnitude images. The sequence type, echo time, repetition time, field strength, manufacturer and slice thickness were read from the image headers.
- **Protocol groups among the benchmark candidates:**

  | Protocol | Candidates |
  |---|---|
  | 3 T | 1,364 |
  | 1.5 T, 3 mm slices | 328 |
  | 3 T, 3 mm slices | 39 (no cSS) |
  | 1.5 T | 30 |

- **Anatomy route.** Labels came either from a T1-weighted image registered to the susceptibility image (94 of 117 examinations) or from the susceptibility image alone (23).
- [AUTHOR TO SUPPLY: per-examination distributions of echo time and voxel size; SWI versus GRE counts; scanner models.]

### Computational method
The method has four layers (Figure 1). Full equations and parameters are in the Supplement (S2–S7).

1. **ALBUS: rule-based candidate generation.**
   - *Normalization.* Each voxel's darkness is a robust z-score:
     - the denominator is the global median absolute deviation (MAD) of cortical intensity;
     - the centre is a local cortical reference (a Gaussian-weighted mean over 10 mm);
     - the reference is recomputed after excluding dark cortex, so that a lesion does not lower its own reference.
   - *Search band.* The search is restricted to a band from 3.5 mm inside to 4 mm outside the pial surface, defined by a signed distance from the tissue boundary. The band excludes white matter and a 3 mm rim at the brain-mask edge.
   - *Seeds.* A two-dimensional multiscale ridge filter (Sato; 0.6–1.8 mm) enhances thin dark lines. Seeds are voxels with z < −2.5 and a ridge response above the 85th percentile of the band. They are extended by hysteresis into connected voxels with z < −2.0 and a ridge response above the 80th percentile.
   - *Objects.* Objects are merged across small gaps.
   - *Gates.* Hard gates remove objects that are:
     - < 25 mm³;
     - on a single thin slice;
     - compact (elongation < 2);
     - not cortical.
   - *Rules.* A catalogue of anatomical and morphological rules (Supplementary Table S3) targets veins, skull-base and falx artifacts, and ventricular structures. In the evaluated configuration only two rules remove objects (infratentorial location; ventricular contact). The others flag objects, and flagged objects are ranked lower.
   - *Rank score.* A multiplicative score (score_v4) combines darkness, surface position, sheet-like versus tube-like curvature, alignment with the surface normal, and bilateral sulcal ("tram-track") lining.
2. **NOX: quantitative characterization.** Each candidate is described by 35 features:
   - darkness;
   - position relative to the pial surface and CSF;
   - local curvature (sheet versus tube);
   - size and shape;
   - vessel continuity;
   - 6 acquisition descriptors.

   A penalized logistic regression is fitted with:
   - training-fold median imputation and standardization;
   - class-balanced weights;
   - patient weights that limit the influence of examinations with many candidates;
   - nested, patient-grouped selection of the penalty.
3. **Percival score: integration.** The out-of-fold log-odds of ALBUS (a monotone recalibration of score_v4) and NOX are combined by a penalized logistic "stack". The stack includes missing-component indicators and a component-disagreement term. The result is calibrated by Platt scaling (fold-specific intercepts, a common slope) and displayed as 0–100. **The displayed value is a candidate-level development-set frequency of R1 "cSS" calls, not a patient-level or transportable probability.**
4. **LUMOS: image-appearance network.** Two small convolutional networks were evaluated:
   - 1,425 parameters, on surface-aligned intensity projections;
   - 1,713 parameters, on the "depth1" input, which preserves position along the surface normal.

   **LUMOS was inactive in the evaluated score** (no image component in the frozen recipe).

**Supporting software.**
- *Pensieve* is the store for examination, candidate, review and provenance records. It does not compute.
- An exploratory "shadow component" facility in the training software did not contribute to any reported result.

**Spatial outputs.** Candidate extent is obtained by constrained growth within 5 mm of each detected core through dark voxels. Hemisphere grades (0–2) follow a sulcal rule when Destrieux labels are available and a 10 mm Euclidean clustering rule otherwise. The Euclidean rule was used in 116 of 117 examinations. Grades and extent are descriptive and were not evaluated as outcomes.

### Reference standards
The reference processes were kept separate (Table 1).

- **R1: candidate-assisted calls.**
  - *Reader.* One designated expert.
  - *Task.* The reader reviewed every candidate the detector proposed. Each was classified as cSS, normal, vessel, artifact or microbleed (1,770 calls; 0 uncertain).
  - *Additional annotations.* The reader could add marks for lesions they judged missed (88 active marks in 26 examinations) and correct outlines (71 outlines). Missed-lesion marking was not a systematic whole-scan search:
    - 36 reviews predated a software fix for saving marks;
    - 55 examinations have no marks, which does not imply that no lesions were missed.
  - *Blinding.* The review records show the score as not visible (`ai_visible = false`). Candidate outlines were shown. [AUTHOR TO VERIFY the exact display conditions.]
  - *Role.* R1 calls define the candidate-level labels.
- **R2: aid-free read.**
  - *Reader.* A second reader.
  - *Task.* 55 examinations were read with all aids hidden (55/55 recorded). Every lesion was marked and each hemisphere graded 0–2.
  - *Selection.* Examinations were selected by design tier from the 117:
    - all 35 examinations in which R1's read and an earlier radiologist grade disagreed (tier A1);
    - random samples of 10 concordant-positive and 10 concordant-negative examinations (tier A3).
    - The 26 tier-A2 examinations were not read, so the read represents 91 of 117 examinations.
  - *Lesion definition.* 339 marks were grouped into 141 lesions (same detector object, or touching marks in the same cortical territory).
  - *Known overlap.* R2 is the same person who produced the earlier radiologist grades that define tier A1. The provenance of those grades is unverified.
- **Adjudication.** None. No consensus or third reader resolved discrepancies.

### Outcomes and units of analysis
Each estimand below has its own unit and reference.

1. **Candidate classification** (unit: candidate; reference: R1).
   - AUROC.
   - Top-30 recall: the number of cSS patients and lesions with at least one cSS candidate among each examination's 30 highest-ranked candidates.
   - False positives per examination within the top 30.
2. **Lesion detection** (unit: R2 lesion). A lesion counts as detected if a shown detector object overlaps its once-dilated mark by ≥ 1 voxel, or has a centroid within 5 mm.
3. **Hemisphere and patient detection** (unit: R2-positive hemisphere or patient). Detected if at least one R2 lesion in it is detected.
4. **Lesion fate** (unit: R2 lesion not shown). The furthest pipeline stage that the lesion reached.
5. **Grade agreement** (unit: hemisphere). Weighted κ between R1 and R2.

### Statistical analysis
- **Validation design.**
  - All model estimates come from patient-grouped cross-validation on frozen folds (5 seeds); every examination of a patient is in one fold.
  - Imputation, standardization and penalty selection were done within training folds.
  - A historical "test" partition (14 examinations) had been consulted three times during development. It is therefore not an independent test, and no result is reported as one.
- **Candidate-level AUROC** is the mean over seeds, with the seed range. Bootstrap CIs for these AUROCs were not available.
- **Paired comparisons** of adding LUMOS used the same patients and folds, with 95% CIs from resampling.
- **Detection sensitivity.**
  - Estimated with inverse-probability weights by design tier (A1 weight 1; concordant-positive 2.5; concordant-negative 3.1) and a ratio estimator. Unweighted counts are reported alongside.
  - CIs: study-clustered bootstrap within design strata (2,000 resamples; 95% percentile).
  - Detection was measured for a soft-rule configuration of the detector run on copies of the 55 examinations. This configuration differs from the current software default in two settings (Supplement S8).
- **Leakage and shortcut checks:**
  - acquisition descriptors alone, predicting patient cSS status;
  - protocol hold-out (train on other protocols, test on the left-out protocol);
  - feature-model ablations.
- **Multiplicity.** No correction for multiple comparisons. All analyses are descriptive.
- **Software.** Python (NumPy, SciPy, scikit-image). Benchmark script commit 342ddbe. Fold file hash 782050580c83b99d. [AUTHOR TO SUPPLY versions.]

### Data availability
[AUTHOR TO SUPPLY.] Suggested wording: De-identified derived data (candidate features, labels, fold assignments) will be shared with qualified investigators on reasonable request, subject to ethics approval and a data-use agreement. MRI cannot be shared publicly.

### Code availability
[AUTHOR TO SUPPLY repository access policy.]

---

## Results

### Cohort and reference accounting
Table 1 traces examinations, patients, candidates, calls, marks and lesions through each step.
- **Candidates.** On the original review lists R1 made 1,770 calls. Excluding Study-020 (5 calls, none cSS) leaves 1,765 candidates. When candidates were regenerated on copies of the data, 4 had no matching call, leaving **1,761 labeled candidates: 139 cSS and 1,622 non-cSS**.
- **Patients.** In the evaluation data, 46 patients had cSS (by R1 call or R1 missed-lesion mark).
- **R2.** R2 found 141 lesions in 34 of 55 examinations.
  - One examination contained 43 of these 141 lesions.
  - R2 graded 110 hemispheres: grade 0 in 63, grade 1 in 18, grade 2 in 29.

### Candidate-level classification (unit: candidate; reference: R1)
Table 2 summarizes candidate-level performance.
- **Discrimination.** The ALBUS rank score discriminated R1-called cSS from other candidates with AUROC 0.707 (range over seeds 0.694–0.724). The NOX feature model reached 0.910 (0.906–0.914), and the stacked score 0.911 (0.906–0.916).
- **Stack versus NOX.** The stacked score did not measurably improve on NOX. The seed ranges overlap and the top-30 counts are identical.
- **Top 30.** At the top-30 level:
  - ALBUS ranked a cSS candidate for 44 of 46 cSS patients (132 of 191 cSS lesions);
  - NOX and the stack each ranked one for 45 of 46 (136 of 191).
  - About 10.4 non-cSS candidates per examination remained in the top 30 for all three models.

### Image network (LUMOS; inactive in the scored model)
- The 7-channel depth1 network ensemble (1,713 parameters per member) reached a candidate AUROC of 0.793 on its own (0.811 excluding one outlier examination). Its training AUROC was 1.0, which indicates overfitting.
- The 3-channel network (1,425 parameters) reached 0.724, and a pixel-level logistic baseline 0.52–0.57.
- Adding depth1 to NOX changed AUROC by +0.005 (95% CI −0.006 to +0.023), and adding it to ALBUS + NOX by +0.012 (−0.001 to +0.034).
- LUMOS was therefore not admitted to the score.

### Acquisition and protocol analyses
- **By protocol.** NOX AUROC was 0.931 for 3 T and 0.834 for 1.5 T with 3 mm slices (seed 0). Field strength and slice thickness are confounded in these groups, so neither effect can be isolated.
- **Protocol hold-out.** With protocol held out, NOX reached 0.891 (3 T) and 0.828 (1.5 T, 3 mm).
- **Acquisition features.** Removing the acquisition descriptors from NOX gave 0.917. Acquisition descriptors alone predicted patient cSS status with AUROC 0.45 (0.34–0.56).
- **Learning curve.** NOX AUROC rose from 0.874 to 0.914 as the training data grew from 25% to 100%, and had not plateaued.

### Detection of aid-free reader lesions (unit: R2 lesion, hemisphere, patient)
Table 3 gives detection against R2. With the soft-rule configuration:
- **Weighted sensitivity:**
  - lesion 0.47 (0.29–0.69); unweighted 53/141 = 0.38;
  - hemisphere 0.84 (0.76–0.92); unweighted 36/46;
  - patient 0.87 (0.79–0.96); unweighted 28/34.
- **Production configuration as originally reviewed:** 0.35, 0.68 and 0.74.
- **Lesion grouping.** A footprint-only grouping gave 221 rather than 141 lesions. This affects only lesion-level figures.

### Why R2 lesions were missed (unit: R2 lesion not shown)
Figure 2 traces the 88 R2 lesions that were not shown:
- 10 touched an outline but not a core;
- 3 were removed by a rule (infratentorial);
- 10 were removed by the volume gate;
- **65 were never generated as candidates:**
  - 29 lay outside the search band;
  - 26 had no band voxel with z < −2;
  - 5 failed the ridge criterion;
  - 5 had no strong seed.

Where the outside-band marks lay:
- 37 of the 50 outside-band marks were in voxels labeled as white matter or deep nuclei;
- 13 lay just beyond the pial band;
- none was at the brain-mask rim.

Concentration in one examination:
- 37 of the 65 never-generated lesions came from that single examination.
- Without it, the never-generated lesions were: outside band 13, darkness 7, ridge 5, seed 3.

### Agreement between references (unit: hemisphere and lesion)
- **Hemisphere grades.** R1 and R2 agreed with linear weighted κ 0.41 (0.27–0.54). R2 graded higher in 33 hemispheres and lower in 7.
- **R2 versus the earlier radiologist grades.** κ 0.86 (0.77–0.93). These are the same person, so this is intra-reader agreement.
- **Lesions.** 92 of R2's 141 lesions were never called or marked by R1, and 27 of 81 R1 lesion units were not marked by R2.

---

## Discussion

### Principal findings
- **Ranking among candidates.** Engineered features ranked generated candidates well: AUROC about 0.91 against the candidate-assisted reference.
- **Detection.** The method proposed fewer than half of the lesions found by an aid-free reader.
- **Why the two differ.** They answer different questions:
  - candidate AUROC is conditional on a lesion having been generated;
  - lesion sensitivity is the product of generation, retention and display.

  Most missed lesions were never generated, so further work on the classifier cannot recover them.
- **Hemisphere and patient level.** Sensitivity was higher at these levels (0.84 and 0.87), because one detected lesion suffices for the unit to count as detected.

### Neurological relevance
- The clinically used quantity is the number and distribution of involved sulci, for Boston criteria v2.0 and for risk stratification.[3,4] A method that finds at least one lesion in most affected hemispheres but misses many individual lesions could:
  - support screening attention;
  - underestimate extent, and so misclassify disseminated as focal cSS.
- This study does not test whether the method improves reader accuracy, efficiency or grading. Such reader studies are required before any claim of clinical utility.

### What the method contributes
- Each step is specified with equations and parameters (Supplement). Each candidate carries:
  - its generation codes;
  - rule flags;
  - measurements;
  - a ranked score.
- This allows failures to be attributed to specific stages, as the fate analysis showed.
- The comparison between the hand-weighted detector score (0.71) and the learned feature model (0.91) shows that the same measured properties carry more information when their weights are learned.

### What it does not establish
The study does not establish:
- diagnostic accuracy for cSS;
- performance at sites or on scanners outside the development data;
- calibrated patient-level probability;
- accuracy of grading or extent.

On the score specifically:
- **The displayed score is a candidate-level frequency** calibrated on the same development data, with labels from one candidate-assisted reader.
- **Calibration stages.** The calibration slope was estimated within folds and the intercept refitted on all development candidates. No held-out calibration assessment exists.
- **Synthetic evidence.** In synthetic simulations (Supplement S6, §8), calibration did not transfer under acquisition shift.

On patient-level summaries:
- Using the maximum candidate score as a patient-level summary has a specific failure mode. A patient whose cSS was never generated can still score highly because of a non-cSS candidate, a "right patient, wrong candidate" result.
- We therefore report no patient-level diagnostic accuracy for the score.

### Candidate-generation failures
- The never-generated lesions arose at two points:
  - the boundary between cortex and white-matter labels;
  - the darkness threshold.
- **Concentration in one examination.** Both causes were concentrated in a single examination with 43 R2 lesions. Its high-resolution T1 labels and deep marks are under review: the reader's self-review of lesions not shown tagged some marks as misplaced.
- **Configuration under test.** A configuration that admits voxels up to 4 mm into white-matter labels is now the software default. Its detection performance against R2 has not been measured.

### Reference-standard limitations
- **Two imperfect, unadjudicated references:**
  - R1 saw only generated candidates, which causes partial verification;
  - R2 read only a design-selected subset.
- **Disagreement.** The two readers disagreed substantially (κ 0.41; 92 R2 lesions unseen by R1). Neither can be treated as ground truth.
- **Weighting.** The weighting of R2 results corrects for the tier selection only if the tiers were defined independently. They were defined from grades given by R2 at an earlier time.

### Acquisition variability and generalizability
- Performance was lower for 1.5 T thick-slice examinations, consistent with partial-volume dilution of thin deposits. Because field strength and slice thickness co-vary in these data, their separate effects cannot be identified.
- The acquisition-only analysis did not detect a shortcut. Its CI includes 0.5, so the analysis has limited power, and residual protocol effects cannot be excluded.
- All data came from one project, with patient identity unresolved for 18 examinations.

### Comparison with prior work
- Visual rating of cSS and its prognostic value are established.[1–4]
- To our knowledge [AUTHOR TO VERIFY with a systematic search], computational cSS detection has received little study compared with microbleed detection.[8] Direct comparison was therefore not possible.

### Requirements for translation and future validation
Before clinical evaluation the method needs:
1. Redesign and re-evaluation of candidate generation against aid-free reads.
2. A multi-reader reference standard independent of the method, with adjudication.
3. Reconciliation of patient identities.
4. An independent test cohort that was never consulted during development.
5. External multi-site validation with predefined endpoints, including calibration.
6. Reader studies of clinical utility.

Reporting should follow TRIPOD+AI and, for any diagnostic-accuracy claim, STARD.[9,10]

### Limitations
- One-source retrospective data.
- Single-reader references without adjudication.
- Unresolved patient identity for 18 examinations, and an unexplained exclusion.
- No independent test.
- A documented mild stacking leakage at the meta-model level.
- Calibration fitted on development labels.
- Detection measured for a configuration that differs from the current default.
- Grades computed mostly by a Euclidean approximation.

---

## Conclusion
A fully specified computational method ranked candidate cSS regions well among the candidates it generated. In internal development data, however, it detected fewer than half of the lesions marked by an aid-free reader, mainly because the lesions were never generated as candidates. The method is a research tool for transparent candidate generation and characterization. It is not a diagnostic test. Improved candidate generation, an adjudicated reference standard and independent external validation are required before its clinical value can be assessed.

---

## Statements

**Ethics and consent.** [AUTHOR TO SUPPLY]
**Study funding.** [AUTHOR TO SUPPLY]
**Disclosures / conflicts of interest.** [AUTHOR TO SUPPLY]
**Data availability and data access.** [AUTHOR TO SUPPLY]; see Methods.
**Code availability.** [AUTHOR TO SUPPLY]
**Reporting guideline.** TRIPOD+AI checklist (Deliverable 5). STARD items are completed where applicable.
**Use of AI in manuscript preparation (proposed; check against the current *Neurology* policy).** "An AI assistant (Claude, Anthropic) was used to audit internal reports against source records, draft and edit the text, and produce schematic, non-image figures. It was not used to analyze patient data or generate images. All authors reviewed and verified every statement, number, equation and reference, and take full responsibility for the content." [AUTHOR TO CONFIRM the placement required by the journal.]
**Classification of Evidence.** [AUTHOR DECISION: required by *Neurology* only for certain study types; likely not applicable to a methods-development study; to be confirmed.]

---

## References
*No reference has been verified against its source. Each must be checked (authors, title, journal, year, DOI/PMID) before submission. Bibliographic details are deliberately limited to what was carried from the earlier draft.*

1. Linn J, et al. Prevalence of superficial siderosis in patients with cerebral amyloid angiopathy. *Neurology*. 2010. [VERIFY]
2. Charidimou A, et al. Cortical superficial siderosis: detection and clinical significance in cerebral amyloid angiopathy and related conditions. *Brain*. 2015. [VERIFY]
3. Charidimou A, et al. The Boston criteria version 2.0 for cerebral amyloid angiopathy. *Lancet Neurol*. 2022. [VERIFY]
4. Duering M, et al. Neuroimaging standards for research into small vessel disease — advances since 2013 (STRIVE-2). *Lancet Neurol*. 2023. [VERIFY]
5. Haacke EM, et al. Susceptibility weighted imaging (SWI). *Magn Reson Med*. 2004. [VERIFY]
6. Yablonskiy DA, Haacke EM. Theory of NMR signal behavior in magnetically inhomogeneous tissues. *Magn Reson Med*. 1994. [VERIFY]
7. Greenberg SM, et al. Cerebral microbleeds: a guide to detection and interpretation. *Lancet Neurol*. 2009. [VERIFY]
8. [AUTHOR TO SUPPLY a verified review of automated microbleed detection]
9. Collins GS, et al. TRIPOD+AI statement. *BMJ*. 2024. [VERIFY]
10. Bossuyt PM, et al. STARD 2015. *BMJ*. 2015. [VERIFY]
11. Wardlaw JM, et al. STRIVE. *Lancet Neurol*. 2013. [VERIFY]
12. Sato Y, et al. Three-dimensional multi-scale line filter for segmentation and visualization of curvilinear structures. *Med Image Anal*. 1998. [VERIFY]
13. Billot B, et al. SynthSeg. *Med Image Anal*. 2023. [VERIFY]
14. Destrieux C, et al. Automatic parcellation of human cortical gyri and sulci. *NeuroImage*. 2010. [VERIFY]
15. Wolpert DH. Stacked generalization. *Neural Netw*. 1992. [VERIFY]
16. Van Calster B, et al. Calibration: the Achilles heel of predictive analytics. *BMC Med*. 2019. [VERIFY]
17. Riley RD, et al. Sample size for developing a clinical prediction model. *BMJ*. 2020. [VERIFY]
18. Mongan J, et al. CLAIM. *Radiol Artif Intell*. 2020. [VERIFY]
19. Varma S, Simon R. Bias in error estimation when using cross-validation for model selection. *BMC Bioinformatics*. 2006. [VERIFY]
20. Gregoire SM, et al. MARS. *Neurology*. 2009. [VERIFY]
21. Maier-Hein L, et al. Metrics Reloaded. *Nat Methods*. 2024. [VERIFY]
22. Roberts M, et al. Common pitfalls … machine learning … COVID-19. *Nat Mach Intell*. 2021. [VERIFY]
23. Fischl B. FreeSurfer. *NeuroImage*. 2012. [VERIFY]
24. Frangi AF, et al. Multiscale vessel enhancement filtering. *MICCAI*. 1998. [VERIFY]
25. Chakraborty DP, Berbaum KS. Observer studies involving detection and localization. *Med Phys*. 2004. [VERIFY]
26. Isensee F, et al. nnU-Net. *Nat Methods*. 2021. [VERIFY]

---

## Tables and figures (6 display items)

**Figure 1. Method overview and active components.**

![Figure 1](figures/N_fig1_overview.png)

*Legend.* Flow from the susceptibility-sensitive image and anatomical labels:
1. through rule-based candidate generation (ALBUS);
2. to quantitative characterization (NOX);
3. to the stacked, calibrated candidate-level Percival score (0–100).

Solid boxes are active in the evaluated version. The image network LUMOS (dashed) was evaluated separately and contributed nothing to the score. Pensieve stores records only. Extent and grading are descriptive outputs. The schematic contains no patient images.

**Table 1. Cohort and reference-standard accounting (separate denominators).**

| Step | Count | Unit | Source |
|---|---|---|---|
| Examinations with completed R1 review | 117 | examination | recovery audit |
| — patients resolved (1 exam each) | 99 | patient | recovery audit |
| — examinations with unresolved patient mapping | 18 | examination | recovery audit |
| Excluded from evaluation (Study-020; reason not recorded) | 1 | examination | benchmark |
| Examinations in model evaluation | 116 | examination | benchmark |
| Patients in model evaluation (benchmark identity mapping; **not reconciled with 99 + 18**) | 106 | patient | benchmark |
| R1 candidate calls, original lists | 1,770 | call | recovery audit |
| Candidates after excluding Study-020 (5 calls) | 1,765 | candidate | benchmark |
| Labeled candidates (4 without matching call) | 1,761 | candidate | benchmark |
| — cSS (R1) | 139 (45 examinations) | candidate | both |
| cSS patients (R1 call or mark) | 46 | patient | benchmark |
| cSS lesions, top-30 denominator (R1 calls + marks, grouped) | 191 | lesion | benchmark |
| R1 missed-lesion marks (active) | 88 (26 examinations); 52 used in the benchmark (selection AV) | mark | recovery audit / benchmark |
| R2 aid-free reads | 55 examinations (A1 35, A3 20) representing 91/117 | examination | free-read report |
| R2 lesions | 141 (34 examinations; 339 marks) | lesion | free-read report |
| R2 hemispheres graded | 110 (63 / 18 / 29 at grades 0 / 1 / 2) | hemisphere | free-read report |

**Table 2. Candidate-level classification against R1 (development cross-validation, 1,761 candidates, 139 cSS).**

| Model | Active in score | AUROC, mean [range over 5 seeds] | Top-30 cSS patients (/46) | Top-30 cSS lesions (/191) | Non-cSS per exam in top 30 |
|---|---|---|---|---|---|
| ALBUS score_v4 | yes (as recalibrated component) | 0.707 [0.694–0.724] | 44 | 132 | 10.44 |
| NOX feature model | yes | 0.910 [0.906–0.914] | 45 | 136 | 10.41 |
| Percival stacked score (frozen-v1) | — | 0.911 [0.906–0.916] | 45 | 136 | 10.41 |
| LUMOS depth1 ensemble (alone) | **no** | 0.793 | — | — | — |
| NOX + LUMOS − NOX, ΔAUROC [95% CI] | **no** | +0.005 [−0.006, +0.023] | 45 both | — | — |
| NOX, 3 T / 1.5 T 3 mm (seed 0) | | 0.931 / 0.834 | | | |
| NOX, protocol hold-out 3 T / 1.5 T 3 mm | | 0.891 / 0.828 | | | |
| Acquisition descriptors only (unit: **patient**) | | 0.45 [0.34, 0.56] | | | |

*Footnote.* Seed ranges are not confidence intervals. Field strength and slice thickness are confounded across the protocol groups.

**Table 3. Detection of R2 aid-free lesions (55 examinations; soft-rule detector configuration).**

| Level (n positive) | Weighted sensitivity [95% CI] | Unweighted | Production as reviewed, weighted |
|---|---|---|---|
| Lesion (141 in 34 exams) | 0.47 [0.29, 0.69] | 53/141 (0.38) | 0.35 |
| Hemisphere (46) | 0.84 [0.76, 0.92] | 36/46 (0.78) | 0.68 |
| Patient (34) | 0.87 [0.79, 0.96] | 28/34 (0.82) | 0.74 |

*Footnote.*
- Weights are the inverse selection probabilities by design tier: A1 = 1, concordant-positive 2.5, concordant-negative 3.1. The estimator is a ratio estimator.
- The estimates represent 91 of 117 examinations.
- CIs are from a study-clustered bootstrap within strata (2,000 resamples).

**Table 4. Agreement between reference processes.**

| Comparison | Unit | Statistic |
|---|---|---|
| R1 vs R2 hemisphere grade | 110 hemispheres | linear weighted κ 0.41 [0.27, 0.54] |
| R2 vs earlier radiologist grade (same person) | 110 hemispheres | κ 0.86 [0.77, 0.93] (intra-reader) |
| R2 lesions never called or marked by R1 | lesion | 92/141 |
| R1 lesion units not marked by R2 | lesion unit | 27/81 |

**Figure 2. Fate of the 141 R2 lesions under the soft-rule configuration.**

![Figure 2](figures/N_fig2_fates.png)

*Legend.* Each R2 lesion is assigned the furthest stage reached by any of its marks:
- shown, 53;
- touching an outline but not a core, 10;
- removed by rule, 3;
- removed by volume gate, 10;
- never generated, 65 (outside search band 29, insufficient darkness 26, ridge criterion 5, no strong seed 5).

Hatched portions show the 37 never-generated lesions from one examination. Unit: R2 lesion. Reference: R2 aid-free read.
