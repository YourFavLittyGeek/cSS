# Percival: from physics to probability — an AI framework for detecting cortical superficial siderosis on MRI

*Version 3.2, formatted for NeuroImage: Clinical; 10 key formulas in the main text, complete mathematics in Supplement S1. Working draft for co-author review: Introduction and Methods. Results and Discussion will be added after model development is complete. Items marked [AUTHOR] need information that is not in the repository.*

[Author names] · [Institution] · [Corresponding author]

## Abstract

Cortical superficial siderosis (cSS) is a haemorrhagic marker of cerebral amyloid angiopathy that is associated with future intracerebral haemorrhage and is part of the Boston criteria version 2.0. It is graded visually on susceptibility-weighted MRI, and reading is difficult because the deposits are thin, follow the folded cortex and share their contrast with veins and artefacts. We describe Percival, a research framework for computer-assisted detection and ranking of cSS candidates in which every step is an explicit function of the image. A deterministic detector (ALBUS) expresses darkness as a robust z-score against the local cortex, enhances thin dark lines with a multiscale Hessian filter, retains them by hysteresis in a band around the pial surface and orders them with a definition-based score. A penalized logistic model (NOX) characterizes each candidate from 35 quantitative measurements and acquisition descriptors. A small surface-aligned convolutional network (LUMOS) has been implemented and evaluated but is not yet part of the score. An integration model, trained on patient-grouped out-of-fold component outputs with explicit missingness and disagreement terms, is calibrated to a candidate-level Percival Score from 0 to 100. We explain each key formula in plain language with worked examples, state the properties of the score, and describe the reference standard and the validation framework. [Results to be added.] Percival is research software and has not been clinically validated.

**Keywords:** cortical superficial siderosis; cerebral amyloid angiopathy; susceptibility-weighted imaging; computer-aided detection; machine learning; interpretability

**Highlights**

-   Percival splits cSS detection into separately specified, inspectable steps.
-   Darkness is measured against local cortex with robust statistics.
-   Candidates are sought as thin dark lines in a band around the pial surface.
-   Learned components are trained and combined with patient-grouped folds.
-   Missed lesions can be traced to the step at which they were lost.

## 1. Introduction

Cortical superficial siderosis (cSS) is the deposition of hemosiderin along the superficial cortex over the cerebral convexities. It is thought to be the residue of repeated, often clinically silent, bleeding into the subarachnoid space from fragile cortical or leptomeningeal vessels, and in older adults its main cause is cerebral amyloid angiopathy (CAA).^1,2^ In a histopathologically confirmed series, superficial siderosis was found on T2\*-weighted MRI in 60.5% of patients with CAA and in none of the controls with haemorrhage of another cause.^3^ cSS is one of the haemorrhagic markers of the Boston criteria version 2.0,^4^ and in a pooled analysis of 1,239 patients with CAA it was associated with a higher risk of future intracerebral haemorrhage (adjusted hazard ratio 2.14), particularly when disseminated.^5^ It is rare in the general older population (26 of 6,049 participants in two population cohorts).^6^ Recognizing cSS and describing its extent therefore inform diagnosis and risk estimation.^7,8^

cSS is visible because hemosiderin is paramagnetic. It distorts the magnetic field around the deposit, which shortens the effective transverse relaxation time (T2\*) and produces signal loss on gradient-recalled echo (GRE) images; susceptibility-weighted imaging (SWI) adds phase information to accentuate the contrast.^9^ On these sequences cSS appears as a thin curvilinear dark line following the pial surface of one or more sulci, often doubled ("track-like") when both banks of a sulcus are coated.^2^

The same physics makes cSS hard to read reproducibly. Signal loss and apparent size depend on field strength, echo time, voxel size and sequence;^10,11^ the deposit is a thin sheet on folded cortex that may occupy only a few voxels; and cortical veins, microbleeds, calcification and air–bone interfaces can look similar on a single image.^2,7,11^ Separating these relies on shape, position relative to the brain surface and continuity across slices. cSS is graded visually, for example as absent, focal (three or fewer sulci) or disseminated (more than three sulci) in each hemisphere.^2^ Such scales are practical but compress burden into few categories; a semi-automated segmentation study found a wide range of burden within the highest category.^12^ Automated detection is better developed for cerebral microbleeds^13,14^ and amyloid-related imaging abnormalities,^15^ but in a focused, non-systematic search we did not identify an automated method for cSS detection whose steps can each be inspected.

Computer-assisted reading of cSS involves distinct tasks: proposing image regions that may be cSS, measuring them, analysing their appearance and combining the evidence for a human reader. These tasks fail in different ways. In particular, a model that ranks candidates can only act on the candidates it is given, so a lesion that is never proposed cannot be recovered later. Writing each step as an explicit function of the image allows every score to be traced to the image properties behind it and every missed lesion to be attributed to the step at which it was lost.

The objective of this article is to describe Percival, a research framework for computer-assisted detection and ranking of cSS candidates on SWI and T2\*-GRE: the MRI principles behind each design choice, the components as they are currently implemented, the way a candidate score is computed, and the framework used to train and evaluate it. Percival is research software; it has not been clinically validated, and its performance will be reported separately.

## 2. Materials and methods

### 2.1 Study design and research framework

This is a single-centre methodological development study of retrospective MRI data [AUTHOR: confirm centre, study period, ethics approval and waiver of consent]. Percival is developed iteratively: each development cycle retrains the learned components on all expert-reviewed examinations available at that time and evaluates them by patient-grouped cross-validation. The methods below describe the configuration implemented at repository commit c284d14 (detector file SHA-256 prefix 7077663dffb1; model recipe "frozen-v1"). Procedures that are implemented but not part of the current scoring configuration, and procedures that are planned, are identified as such.

### 2.2 Study population and MRI data

Examinations were identified from [AUTHOR: source, inclusion and exclusion criteria, indication]. The development dataset recorded in the repository comprises 117 examinations reviewed by experts. One examination was excluded before analysis because of a processing problem (a 0.17 mm in-plane SWI of about 164 million voxels that could not be processed within practical time and memory). The 116 analysed examinations produced 1,765 candidates, of which 1,761 have an expert label and 4 were not read. Examinations are grouped by patient for all training and evaluation. The number of distinct patients is not yet resolved: the identity registry used by the software assigns 106 patient identifiers, whereas a separate recovery audit resolves 99 patients and could not resolve 18 examinations [AUTHOR: reconcile from the identity registry]. Patient demographics and clinical diagnoses are [AUTHOR: to be added from the clinical records].

### 2.3 MRI acquisition and image characteristics

SWI or T2\*-GRE examinations acquired in routine care on [AUTHOR: scanners, field strengths, sequences, echo times, voxel sizes] were used without re-acquisition. Because darkness and apparent lesion size depend on field strength, echo time and voxel size, six descriptors of each acquisition are recorded and given to the characterization model (below), and all spatial thresholds are specified in millimetres rather than voxels.

### 2.4 Overview: from image to score

Percival answers four questions for every candidate, in order:

1.  **Is it dark** compared with the cortex around it? (darkness score)
2.  **Is it a thin line**, rather than a blob or flat shading? (line response)
3.  **Is it on the brain surface**, where cSS lies? (distance to the surface)
4.  **How cSS-like is it overall?** (ALBUS score, NOX odds, Percival Score)

The chain is:

> image → darkness, line shape and position → candidates with an ALBUS score → NOX odds from 35 measurements → combined and calibrated → **Percival Score (0–100)** for the reader

Table 1 lists every symbol used below. Each formula is followed by its meaning in plain words; worked examples are shown in shaded boxes and can be skipped without losing the thread. The full mathematics, including the derivations and the fitting procedures, is given in Supplement S1. Figure 1 shows the architecture.

![](/home/user/cSS/research/manuscript_v3_audit/figures/Figure1_architecture.png){width=100%}

**Figure 1. Architecture of Percival.** Preprocessing places the anatomy on the susceptibility image grid and computes the signed pial distance. ALBUS proposes candidates and gives each a definition score $s_4$. For each candidate, the recalibrated detector score and the NOX log-odds enter the integration model, which is trained on out-of-fold component outputs and calibrated to the Percival Score. LUMOS (dashed) is implemented and evaluated but is not an input in the current configuration. A lesion that ALBUS does not propose receives no score. Thumbnails are from a synthetic phantom; no patient data are shown.

**Table 1. Notation.**

| Symbol | Meaning | Unit |
|---|---|---|
| $I$ | Susceptibility-weighted image intensity | arbitrary |
| $T_2^{*}$, TE | Effective transverse relaxation time; echo time | ms |
| $d_p$ | Signed distance to the pial surface (negative inside the brain) | mm |
| $z$ | Darkness score: how many typical spreads darker than nearby cortex | none |
| $\mathrm{ref}$, $s$ | Local cortical reference intensity; typical cortical spread | intensity |
| $R$ | Line response (thin-line filter) | none |
| $s_4$ | ALBUS score (agreement with the definition of cSS) | none |
| $\ell_N$ | NOX log-odds that the candidate is cSS | log-odds |
| $u$ | Output of the integration model | log-odds |
| PS | Percival Score | 0–100 |

### 2.5 Physical basis: why cSS is dark

Hemosiderin is paramagnetic: it distorts the scanner's magnetic field in and around the deposit, so protons fall out of step and the voxel loses signal faster. On a gradient-echo image the signal decays approximately as

EQSTART${\displaystyle S(\mathrm{TE}) \;\propto\; e^{-\mathrm{TE}/T_2^{*}}}$EQNUM(1)

*In plain words:* more iron means a shorter $T_2^{*}$ and a darker voxel, and a longer echo time makes the difference larger. SWI adds the phase of the signal to make the darkness more conspicuous.^9^

> **Example.** At an echo time of 20 ms, a voxel with $T_2^{*}=40$ ms keeps $e^{-0.5}\approx61\%$ of its signal, whereas a voxel with $T_2^{*}=10$ ms keeps $e^{-2}\approx14\%$.

Four consequences shape the design. Darkness depends on the scanner and coil, so it must be measured relative to nearby tissue (Section 2.7.1). cSS is a thin sheet on the surface,^2^ so it is sought as a thin dark line near the pial surface (Sections 2.7.2–2.7.3). Apparent size depends on field strength, echo time and voxel size,^10,11^ so all distances are set in millimetres and acquisition descriptors are given to the learned components. Veins are dark too,^2,11^ so shape and position must separate them (Sections 2.7.4 and 2.8).

### 2.6 Preprocessing: where is the brain surface?

The image is analysed on its original grid without resampling, so thin lesions are not blurred. Examinations whose slices are not axial are not analysed, and a tilt above 20° lowers the quality rating. When a same-session T1-weighted image is available, it is segmented with SynthSeg^16^ or FreeSurfer^17^ (which also provides the Destrieux atlas^18^), aligned to the susceptibility image, and its labels are copied onto the susceptibility grid; otherwise the susceptibility image is skull-stripped with SynthStrip^19^ and segmented directly.

For every voxel, Percival then computes its distance to the pial surface:

EQSTART${\displaystyle d_p(\bm x)=\mathrm{dist}(\bm x,\ \text{tissue})-\mathrm{dist}(\bm x,\ \text{non-tissue})}$EQNUM(2)

*In plain words:* this is a ruler laid across the cortical surface. It is negative inside the brain, zero on the surface and positive in the CSF: −2 mm means "2 mm deep to the surface", +1 mm means "1 mm out in the sulcal CSF". The direction pointing out of the brain is also computed, after light smoothing (Supplement S1).

Because the search for cSS is defined by this ruler, a misaligned T1 image would shift the search itself. The offset between the anatomical surface and the intensity edge of the susceptibility image is therefore measured on every examination; an offset above 1.5 mm marks the examination as low-confidence, and a failed alignment stops the analysis.

### 2.7 Candidate generation (ALBUS)

ALBUS is a fixed set of rules with no training: the same image always gives the same candidates. It adapts to each image only through normalization (a local intensity reference, percentile thresholds computed within the examination, and smoothing scales converted from millimetres to voxels).

#### 2.7.1 Is it dark?

Each voxel is compared with the cortex within about 10 mm of it:

EQSTART${\displaystyle z=\frac{I-\mathrm{ref}}{s},\qquad s=1.4826\times\mathrm{median}\,\lvert I_{\mathrm{cortex}}-\mathrm{median}(I_{\mathrm{cortex}})\rvert}$EQNUM(3)

*In plain words:* the darkness score says how many "typical spreads" a voxel is darker than its neighbourhood. The spread $s$ uses medians rather than averages, so the dark lesions themselves cannot distort it, and the factor 1.4826 makes it equal to the usual standard deviation for normally distributed data. The reference is computed twice; the second time, cortex that was already clearly dark is left out, so that extensive cSS cannot hide itself by lowering its own reference.

> **Example.** If cortical intensities have a median of 100 and a median absolute deviation of 10, then $s\approx14.8$. A voxel of intensity 60 in cortex averaging 100 has a darkness score of $(60-100)/14.8\approx-2.7$. Uniformly darker cortex, such as the iron-rich motor strip, is compared with similar neighbours and does not stand out.

#### 2.7.2 Is it a thin line?

Darkness alone also picks up microbleeds and broad shading. A Hessian-based line filter^20^ measures, in each axial slice, how sharply the intensity bends:

EQSTART${\displaystyle R=\max_{\sigma\in\{0.6,\,1.2,\,1.8\}\,\mathrm{mm}}\ \max\left(\lambda_2(\sigma),\,0\right)}$EQNUM(4)

where $\lambda_2(\sigma)$ is the larger curvature of the image after smoothing at scale $\sigma$.

*In plain words:* across a dark line the intensity dips and rises again (strong curvature), whereas along it the intensity barely changes. A round blob curves strongly in every direction and flat tissue in none, so the filter responds mainly to lines. The three scales respond best to lines about 1, 2 and 2.5 mm wide (Supplement S1 derives this), and because they are fixed in millimetres the same physical widths are targeted on every scanner.

#### 2.7.3 Is it on the surface?

Only voxels from 3.5 mm inside to 4 mm outside the pial surface are searched, excluding white matter, deep grey matter and the outer 3 mm of the brain mask, where skull and air cause artefacts. Within this band, voxels must be both dark and line-like, with a strict and a lenient threshold:

EQSTART${\displaystyle \text{strong: } z<-2.5 \ \text{and}\ R>P_{85},\qquad \text{weak: } z<-2.0\ \text{and}\ R>P_{80}}$EQNUM(5)

where $P_{85}$ and $P_{80}$ are percentiles of the line response within the band of that examination. A connected group of weak voxels is kept only if it contains at least one strong voxel.

*In plain words:* this rule ("hysteresis") works like tracing a faint line on paper: start from a point you are sure of and follow the line while it remains reasonably visible. A faint stretch of cSS is kept because it is attached to a convincing part; an isolated faint spot is discarded.

Nearby fragments are then merged, and objects smaller than 25 mm³, thinner than 2.4 mm through-plane, not elongated or without nearby cortex are removed. Of the further rules of the cSS definition (Supplementary Table S3), only two remove candidates (most of the core below the tentorium, and contact with the ventricles); all others lower the rank and add a flag for the reader. Figure 2 shows these steps on a synthetic image.

#### 2.7.4 How cSS-like is it? The ALBUS score

Each candidate receives a score that reflects how well it fits the radiological description of cSS:

EQSTART${\displaystyle s_4=\sqrt{\mathrm{depth}}\times(0.25+\mathrm{surf})\times(0.25+\mathrm{sheet})\times(0.5+\alpha)\times(1+\mathrm{tram})\times\text{penalties}}$EQNUM(6)

The terms are: *depth*, the average darkness (the square root damps it, because veins are often darker than cSS); *surf*, closeness to the expected depth (equation 7); *sheet*, how flat the object is in three dimensions (0 = tube or blob, 1 = flat sheet); $\alpha$, how parallel it is to the surface (0 = perpendicular, 1 = parallel); *tram*, the fraction of probe lines along the surface normal that find a matching dark line on the opposite bank of the sulcus; and fixed *penalties* (0.5 near artefacts, 0.7 within 5 mm of the midline, 0.5 for a through-plane extent above 40 mm, 0.3 below the tentorium). The added constants mean that no single weak feature can bring the score to zero: a candidate that fails one part of the definition is ranked lower, not discarded.

The surface term is a bell curve centred 0.5 mm below the pial surface, where cSS is expected:

EQSTART${\displaystyle \mathrm{surf}=\exp\!\left[-\left(\frac{d_p+0.5\ \mathrm{mm}}{1.5\ \mathrm{mm}}\right)^{2}\right]}$EQNUM(7)

where $d_p$ is the candidate's median distance to the surface. It equals 1 at the expected depth, 0.5 at 1.25 mm from it, and about 0.06 at 2.5 mm from it (3 mm deep in the cortex, or 2 mm out in the CSF).

> **Example.** A cSS-like candidate (depth 4, at the expected depth, sheet 0.8, parallel $\alpha=0.9$, tram-track in half the probes, no penalties) scores $2\times1.25\times1.05\times1.4\times1.5\approx5.5$. A darker vein (depth 6) running 2 mm out in the CSF (surf ≈ 0.06), tube-like (sheet 0.3), oblique ($\alpha=0.3$) and without a tram-track scores $2.45\times0.31\times0.55\times0.8\approx0.34$. Although the vein is darker, the cSS-like candidate ranks about 16 times higher.

The ALBUS score is a ranking, not a probability. ALBUS proposes candidates; it does not decide whether they are cSS.

![](/home/user/cSS/research/manuscript_v3_audit/figures/Figure2_pipeline_on_phantom.png){width=100%}

**Figure 2. Candidate generation on a synthetic image (0.5 mm pixels).** (a) Image with cSS lining both banks of a sulcus, a surface vein and a vein cross-section. (b) Signed pial distance. (c) Search band. (d) Darkness z-score. (e) Line response. (f) Hysteresis: strong (yellow) and weak (blue) voxels. (g) Candidates: both veins are proposed together with the cSS, which is why candidate characterization is needed. (h) Surface term of the definition score. (i) Detector-score recalibration for three slopes. Panels a–g use simplified two-dimensional versions of the equations; the phantom contains no patient data.

### 2.8 Candidate characterization (NOX)

NOX describes each candidate with numbers a radiologist would recognize and learns from labelled examples how much each one counts. There are 35 inputs: 29 measurements computed from the image and masks, in five groups (darkness, position relative to the surface, local shape, overall shape and size, and relation to veins; Supplementary Table S4), and six descriptors of the acquisition. Missing values are replaced by the training median, and each input is standardized. The model is a penalized logistic regression:

EQSTART${\displaystyle \ell_N=\beta_0+\beta_1x_1+\beta_2x_2+\dots+\beta_{35}x_{35}}$EQNUM(8)

where $x_j$ are the standardized measurements and $\ell_N$ is the log-odds that the candidate is cSS.

*In plain words:* each measurement pushes the odds up or down by an amount learned from the data. A weight of 0.8 on "parallel to the surface", for example, means that a candidate one standard deviation above average on that measurement has its odds multiplied by $e^{0.8}\approx2.2$.

Training gives the two classes equal total weight (if 10% of candidates are cSS, each cSS candidate counts 5 times and each other candidate about 0.56 times), caps the contribution of any one patient at the equivalent of 20 candidates, and corrects for the probability of selection for labelling. A penalty that keeps the weights small, needed because many of the 35 inputs are correlated, is chosen by five-fold cross-validation in which all candidates of a patient stay in the same fold (Supplement S1). For the same reason, individual weights are not interpreted as independent effects. Tree-based alternatives are implemented but not used in the current configuration.

### 2.9 Image analysis (LUMOS)

LUMOS is a small convolutional neural network that classifies candidates from the image around them; it is a classifier, not a segmentation model. For each candidate, a patch of 24.5 × 8.5 mm is resampled at 0.5 mm in a frame attached to the brain surface, so that cSS always appears as a band just inside the surface whatever its orientation in the scanner, whereas a vein in the CSF appears higher in the patch and a vein crossing the cortex appears as a vertical streak. The current variant has seven input channels (local darkness, tissue fractions and surface distance), two convolutional layers and 1,713 trainable parameters, far fewer than typical imaging networks, which limits over-fitting. It is trained with class balancing, early stopping on held-out patients and anatomically plausible augmentation, and three networks are averaged, each applied to the patch and its mirror image (architecture and training details in Supplement S1).

*Current status.* LUMOS is implemented, trained and evaluated by cross-validation, but it is **not** an input to the Percival Score in the current configuration ("frozen-v1"). It will be added only if it passes a pre-specified paired test showing that it improves on NOX in the same patient folds.

### 2.10 Integration and Percival Score

The final step combines the evidence into one calibrated score. The integration model is a penalized logistic regression whose inputs are:

EQSTART${\displaystyle \bm x=\Big[\ \underbrace{\alpha+\beta\log(s_4+0.05)}_{\text{ALBUS, on the log-odds scale}},\ \ \ell_N,\ \ \text{missing-component flags},\ \ \text{disagreement between components}\ \Big]}$EQNUM(9)

*In plain words:* the ALBUS score is first put on the log-odds scale with an increasing transformation ($\beta>0$), so the ALBUS order is never reversed. The model then weighs ALBUS and NOX. When a component cannot produce an output, its value is not guessed; the model instead uses the learned effect of "this information is missing". Disagreement between components (their spread and range) can lower confidence even when one component is very positive. LUMOS log-odds would enter here once admitted.

To avoid over-optimistic inputs, the integration model learns only from component outputs on patients that the component did not see during training ("out-of-fold" outputs, averaged over five random fold splits; stacking^21^). Its output $u$ is then calibrated so that scores are honest (among candidates given 70, about 70% should be cSS), and the **Percival Score** is

EQSTART${\displaystyle \mathrm{PS}=100\times\frac{1}{1+e^{-(a+b\,u)}}}$EQNUM(10)

where $a$ and $b$ are calibration constants estimated with a slope shared across cross-validation folds (Supplement S1).

> **Example.** If the calibrated log-odds $a+b\,u$ equals 0, the Percival Score is 50; if it equals 2, the score is 88; if it equals −2, the score is 12.

The Percival Score is a candidate-level score intended to approximate the probability that a proposed object is cSS. Its calibration has so far been assessed only in development data, and it is not a diagnosis for the whole examination. A candidate with no learned evidence receives no score ("insufficient evidence"), and a candidate in an examination of insufficient image quality is marked for expert review. The spread of a 20-member patient-bootstrap ensemble of the integration model is reported as uncertainty.

For reading, two thresholds divide candidates into low, intermediate and high bands: the lower one keeps sensitivity at or above 0.95 and the upper one keeps specificity at or above 0.90 in development out-of-fold scores. Both are re-estimated in 200 patient-level bootstrap resamples, and the more cautious value is used (Supplement S1). These thresholds have not yet been independently validated.

### 2.11 Properties of the score

Four consequences of these formulas matter for interpretation.

-   **A lesion that ALBUS does not propose can never be found later.** The proportion of true lesions found at any threshold cannot exceed the proportion proposed by ALBUS. Candidate generation and candidate ranking must therefore be evaluated separately.
-   **Higher ALBUS scores usually, but not necessarily, give higher Percival Scores.** The ALBUS transformation and the calibration are increasing by construction, but because the disagreement terms also depend on the ALBUS score, whether the fitted integration model preserves the order must be checked for each fitted model.
-   **Missing information is handled openly,** through the learned effect of the missing flag, never through an invented negative opinion.
-   **Acquisition matters.** Darkness and apparent size depend on field strength, echo time and voxel size (equations 1 and 3). Acquisition descriptors are given to NOX, but differences between scanners remain a possible source of variation.

### 2.12 Candidate localization and segmentation

Percival produces four distinct spatial outputs, which are not equivalent. (1) *Localization*: each candidate's position, hemisphere and atlas region. (2) *Core outline*: the voxels retained by hysteresis. (3) *Extent outline*: the core grown, in order of reach, into voxels with $z<-1.5$ within 5 mm of the core. (4) *Hemispheric grading*: a multifocality grade derived from the sulci touched by candidates [AUTHOR: confirm whether all candidates or only reader-accepted candidates are used]. Expert-corrected outlines exist for a subset of candidates but were edited from the extent outline and therefore cannot validate it. A three-dimensional lesion-tracking module exists as research code only. No segmentation output of Percival has been validated against independent expert outlines.

### 2.13 Expert annotation and review

Two reference sources are used, and they are kept separate. *Reader 1* reviewed each examination in the study software, labelled every candidate as cSS or not, and marked cSS that no candidate covered [AUTHOR: identity, qualification and experience]. The review was blinded to scores but showed candidate outlines, so it is not independent of the detector. *Reader 2*, a radiologist [AUTHOR: qualification], performed a free read without candidate display on a stratified, weighted subsample of 55 examinations; inverse-probability weights correct for the sampling design. Candidates that were not read are excluded from training and evaluation and are never treated as negative. Interobserver agreement between Reader 1 and Reader 2 is [AUTHOR/planned].

### 2.14 Model training and optimization

All learned components are trained only on development data with folds grouped by patient, so no patient contributes to both training and testing within a fold. The penalty strength, the out-of-fold stacking inputs and the calibration are fitted inside this patient-grouped scheme. Model types, input lists and the combiner are fixed by the frozen-v1 recipe and changed only by an explicit, logged decision; weights are relearned in each development cycle.

### 2.15 Validation strategy

Percival is evaluated at two levels that answer different questions. *Candidate ranking* is evaluated on labelled candidates by patient-grouped five-fold cross-validation repeated over five seeds; because it is conditional on the candidates generated, it says nothing about lesions that were never proposed. *Lesion detection* is evaluated against the Reader 2 free read, recording for each reference lesion the step at which it was lost (never generated, removed by a rule or gate, or shown with an incomplete outline). The current evaluations are internal. A previously designated held-out test group has been consulted during development and is therefore treated as validation data, not as an independent test set. Planned validation comprises a sealed consecutive cohort opened once per milestone, a second independent free reader, an independent outline study for segmentation, and external data [AUTHOR: confirm].

### 2.16 Statistical analysis

Candidate-level discrimination is summarized by the area under the receiver operating characteristic curve with patient-level bootstrap confidence intervals; calibration by the calibration slope and intercept and the Brier score; and lesion-level detection by weighted sensitivity with patient-level bootstrap confidence intervals, together with false-positive candidates per examination. Comparisons between models use paired analyses on identical patient folds. [AUTHOR: confirm the pre-specified primary end point.]

### 2.17 Software implementation and reproducibility

Percival is implemented in Python; learned components use NumPy without external machine-learning libraries, and anatomical processing uses FreeSurfer 8.2.0. Every run writes a record of input checksums, parameters, software versions and the detector file's SHA-256 checksum. An archive module stores processed studies with checksum-verified copies, and a separately labelled experimental environment ("shadow mode") runs research models without affecting clinical outputs. [AUTHOR: code- and data-availability statement.]

## 3. Results

[To be added after model development is complete; see the Results readiness checklist in the audit report.]

## 4. Discussion

[To be added.]

## Data and code availability

[AUTHOR: data- and code-availability statement.]

## CRediT authorship contribution statement

[AUTHOR]

## Declaration of competing interest

[AUTHOR]

## Acknowledgements and funding

[AUTHOR]

## References

1. Kumar N, Cohen-Gadol AA, Wright RA, et al. Superficial siderosis. Neurology. 2006;66:1144-1152. doi:10.1212/01.wnl.0000208510.76323.5b
2. Charidimou A, Linn J, Vernooij MW, et al. Cortical superficial siderosis: detection and clinical significance in cerebral amyloid angiopathy and related conditions. Brain. 2015;138:2126-2139. doi:10.1093/brain/awv162
3. Linn J, Halpin A, Demaerel P, et al. Prevalence of superficial siderosis in patients with cerebral amyloid angiopathy. Neurology. 2010;74:1346-1350. doi:10.1212/WNL.0b013e3181dad605
4. Charidimou A, Boulouis G, Frosch MP, et al. The Boston criteria version 2.0 for cerebral amyloid angiopathy: a multicentre, retrospective, MRI-neuropathology diagnostic accuracy study. Lancet Neurol. 2022;21:714-725. doi:10.1016/S1474-4422(22)00208-3
5. Charidimou A, Boulouis G, Greenberg SM, et al. Cortical superficial siderosis and bleeding risk in cerebral amyloid angiopathy: a meta-analysis. Neurology. 2019;93:e2192-e2202. doi:10.1212/WNL.0000000000008590
6. Shoamanesh A, Akoudad S, Himali JJ, et al. Cortical superficial siderosis in the general population: the Framingham Heart and Rotterdam studies. Int J Stroke. 2021;16:798-808. doi:10.1177/1747493020984559
7. Wardlaw JM, Smith EE, Biessels GJ, et al. Neuroimaging standards for research into small vessel disease and its contribution to ageing and neurodegeneration. Lancet Neurol. 2013;12:822-838. doi:10.1016/S1474-4422(13)70124-8
8. Duering M, Biessels GJ, Brodtmann A, et al. Neuroimaging standards for research into small vessel disease—advances since 2013. Lancet Neurol. 2023;22:602-618. doi:10.1016/S1474-4422(23)00131-X
9. Haacke EM, Xu Y, Cheng YC, Reichenbach JR. Susceptibility weighted imaging (SWI). Magn Reson Med. 2004;52:612-618. doi:10.1002/mrm.20198
10. Nandigam RN, Viswanathan A, Delgado P, et al. MR imaging detection of cerebral microbleeds: effect of susceptibility-weighted imaging, section thickness, and field strength. AJNR Am J Neuroradiol. 2009;30:338-343. doi:10.3174/ajnr.A1355
11. Greenberg SM, Vernooij MW, Cordonnier C, et al. Cerebral microbleeds: a guide to detection and interpretation. Lancet Neurol. 2009;8:165-174. doi:10.1016/S1474-4422(09)70013-4
12. van Harten TW, Koemans EA, Voigt S, et al. Quantitative measurement of cortical superficial siderosis in cerebral amyloid angiopathy. Neuroimage Clin. 2023;38:103447. doi:10.1016/j.nicl.2023.103447
13. Dou Q, Chen H, Yu L, et al. Automatic detection of cerebral microbleeds from MR images via 3D convolutional neural networks. IEEE Trans Med Imaging. 2016;35:1182-1195. doi:10.1109/TMI.2016.2528129
14. Koschmieder K, Paul MM, van den Heuvel TLA, et al. Automated detection of cerebral microbleeds via segmentation in susceptibility-weighted images of patients with traumatic brain injury. Neuroimage Clin. 2022;35:103027. doi:10.1016/j.nicl.2022.103027
15. Sima DM, Phan TV, Van Eyndhoven S, et al. Artificial intelligence assistive software tool for automated detection and quantification of amyloid-related imaging abnormalities. JAMA Netw Open. 2024;7:e2355800. doi:10.1001/jamanetworkopen.2023.55800
16. Billot B, Greve DN, Puonti O, et al. SynthSeg: segmentation of brain MRI scans of any contrast and resolution without retraining. Med Image Anal. 2023;86:102789. doi:10.1016/j.media.2023.102789
17. Fischl B. FreeSurfer. Neuroimage. 2012;62:774-781. doi:10.1016/j.neuroimage.2012.01.021
18. Destrieux C, Fischl B, Dale A, Halgren E. Automatic parcellation of human cortical gyri and sulci using standard anatomical nomenclature. Neuroimage. 2010;53:1-15. doi:10.1016/j.neuroimage.2010.06.010
19. Hoopes A, Mora JS, Dalca AV, Fischl B, Hoffmann M. SynthStrip: skull-stripping for any brain image. Neuroimage. 2022;260:119474. doi:10.1016/j.neuroimage.2022.119474
20. Sato Y, Nakajima S, Shiraga N, et al. Three-dimensional multi-scale line filter for segmentation and visualization of curvilinear structures in medical images. Med Image Anal. 1998;2:143-168. doi:10.1016/s1361-8415(98)80009-1
21. Wolpert DH. Stacked generalization. Neural Netw. 1992;5:241-259. doi:10.1016/S0893-6080(05)80023-1
