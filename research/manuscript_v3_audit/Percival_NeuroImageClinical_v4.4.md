# Percival: from physics to probability — an AI framework for detecting cortical superficial siderosis on MRI

*Version 4.4, formatted for NeuroImage: Clinical. Working draft for co-author review: Introduction and Methods. Items marked [AUTHOR] require information that is not available in the repository.*

[Author names] · [Institution] · [Corresponding author]

## Abstract

Cortical superficial siderosis (cSS) is a haemorrhagic marker of cerebral amyloid angiopathy that predicts future intracerebral haemorrhage and is part of the Boston criteria version 2.0. It is graded visually on susceptibility-weighted MRI, where thin deposits on folded cortex must be distinguished from veins and artefacts. We describe Percival, a framework for computer-assisted detection and ranking of cSS in which each step is an explicit function of the image. A deterministic detector (ALBUS) measures darkness against the local cortex with robust statistics, enhances thin dark lines, restricts the search to a band around the pial surface and orders candidates with a score derived from the radiological definition of cSS. A characterization model (NOX) estimates the odds that each candidate is cSS from 35 quantitative measurements and acquisition descriptors, and a surface-aligned convolutional network (LUMOS) estimates the same odds from the image itself. An integration model combines these estimates, accounting for missing and disagreeing evidence, into a calibrated candidate-level Percival Score from 0 to 100. We follow a synthetic image through every step and state the properties of the resulting score. [Results to be added.]

**Keywords:** cortical superficial siderosis; cerebral amyloid angiopathy; susceptibility-weighted imaging; computer-aided detection; machine learning; interpretability

**Highlights**

-   Percival detects cSS in explicit, inspectable steps from image to score.
-   Darkness is measured against local cortex with robust statistics.
-   Candidates are sought as thin dark lines in a band around the pial surface.
-   Measurement-based and image-based models are combined and calibrated.
-   Each missed lesion can be traced to the step at which it was lost.

## 1. Introduction

Cortical superficial siderosis (cSS) is the deposition of hemosiderin in the superficial layers of the cerebral cortex over the convexities. It is thought to be the residue of repeated, often clinically silent, bleeding from fragile cortical or leptomeningeal vessels into the subarachnoid space. In older adults, its principal cause is cerebral amyloid angiopathy (CAA).^1,2^ In a histopathologically confirmed series, superficial siderosis was present on T2\*-weighted MRI in 60.5% of patients with CAA and in none of the controls with haemorrhage of another cause.^3^ cSS is one of the haemorrhagic markers of the Boston criteria version 2.0.^4^ In a pooled analysis of 1,239 patients with CAA, it was associated with a higher risk of future intracerebral haemorrhage (adjusted hazard ratio 2.14), particularly when disseminated.^5^ By contrast, it is rare in the general older population: 26 of 6,049 participants in two population cohorts.^6^ The presence and extent of cSS therefore inform both the diagnosis of CAA and the estimation of bleeding risk.^7,8^

cSS is visible on MRI because hemosiderin is paramagnetic. It distorts the local magnetic field, accelerates the loss of phase coherence among precessing protons and shortens the effective transverse relaxation time (T2\*). The result is signal loss on gradient-recalled echo (GRE) images. Susceptibility-weighted imaging (SWI) accentuates this loss by incorporating the phase of the signal.^9^ On these sequences, cSS appears as a thin curvilinear hypointensity that follows the pial surface of one or more sulci. When both banks of a sulcus are affected, it often forms a bilinear, track-like pattern.^2^

The same physics makes reading difficult. The apparent size of a deposit depends on field strength, echo time, voxel size and sequence.^10,11^ cSS is a thin sheet on folded cortex and may occupy only a few voxels in a few slices. Cortical veins, microbleeds, calcification and air–bone interfaces produce similar hypointensities.^2,7,11^ Readers separate them by shape, position relative to the pial surface and continuity across slices, which they integrate mentally across many images. In practice, cSS is graded visually, for example as absent, focal (three or fewer sulci) or disseminated (more than three sulci) in each hemisphere.^2^ Such scales are practical but compress lesion burden into few categories; a semi-automated segmentation study found a wide range of burden within the highest category.^12^

Automated methods exist for cerebral microbleeds^13,14^ and for amyloid-related imaging abnormalities.^15^ In a focused search of the literature, we did not identify an automated method for cSS whose individual steps can be inspected. Such a method must propose regions that may contain cSS, describe them, analyse their appearance and combine this evidence into an ordering for the reader. These tasks fail in different ways. In particular, a lesion that is never proposed cannot be recovered by any later step. If each task is an explicit function of the image, every score can be traced to the image properties that produced it, and every missed lesion can be attributed to the step at which it was lost.

Here we describe Percival, a framework for computer-assisted detection and ranking of cSS on SWI and T2\*-GRE. We follow a single synthetic image through each step, from the cortical surface to the final candidate score, and we state the mathematical properties of that score.

## 2. Materials and methods

### 2.1 Overview of the framework

Percival processes each examination in two stages (Figure 1). First, a rule-based detector, ALBUS, proposes candidates. A candidate is a connected group of voxels that may represent cSS. ALBUS gives each candidate a definition score. Second, two learned models assess each candidate: NOX uses quantitative measurements of the candidate, and LUMOS uses the image around it. An integration model combines the three assessments into a calibrated Percival Score, which orders the candidates for the reader.

Four properties of cSS on susceptibility-weighted MRI shape this design:

-   Absolute signal intensity varies with coil sensitivity, field strength, echo time and position. Percival therefore measures darkness relative to the neighbouring cortex, not against a fixed threshold.
-   cSS is a thin sheet on the pial surface,^2^ which appears in each slice as a thin curvilinear line. Percival therefore searches for line-like structures within a defined distance of that surface.
-   The apparent size of a susceptibility lesion depends on field strength, echo time and voxel size.^10,11^ Percival therefore specifies all distances in millimetres and supplies acquisition descriptors to the learned models.
-   Veins share the contrast of cSS, because deoxyhaemoglobin is also paramagnetic.^2,11^ Shape and position relative to the surface, rather than darkness, must therefore separate the two.

The framework separates proposal from judgement. ALBUS aims to propose every plausible candidate and accepts that veins and artefacts will be included, because a lesion that is not proposed cannot be recovered later. NOX and LUMOS then judge each proposal from complementary evidence. NOX uses interpretable measurements that encode radiological knowledge. LUMOS uses image patterns that are hard to express as measurements. The integration model weighs these judgements and converts them into a calibrated score.

To illustrate each step, we follow one synthetic image with 0.5 mm pixels (Figure 2a). It contains cSS lining both banks of a sulcus, a vein running along the surface and a vein seen in cross-section. The image contains no patient data. Panels b–h of Figure 2 pair each step with an everyday example and show a simplified two-dimensional version of the operations described below. Complete equations, derivations and implementation details are given in Supplement S1.

![](/home/user/cSS/research/manuscript_v3_audit/figures/Figure1_architecture.png){width=100%}

**Figure 1. Architecture of Percival.** Preprocessing places the anatomy on the susceptibility image grid and computes the signed pial distance. ALBUS proposes candidates and gives each a definition score $s_4$. For each candidate, the recalibrated detector score and the NOX and LUMOS log-odds enter the integration model, which is trained on out-of-fold component outputs and calibrated to the Percival Score. A lesion that ALBUS does not propose receives no score. Thumbnails are from a synthetic phantom; no patient data are shown.

### 2.2 Image preprocessing and cortical surface geometry

Every later step depends on knowing where the pial surface is. Preprocessing therefore places the anatomy on the susceptibility-weighted image and measures each voxel's distance from that surface.

Percival analyses images on their acquired voxel grid, without resampling, so that interpolation does not blur thin lesions. It does not analyse examinations with a non-axial voxel array, and it lowers the image-quality rating when obliquity exceeds 20°. When a T1-weighted image from the same session is available, Percival segments it with SynthSeg^16^ or FreeSurfer^17^; FreeSurfer also provides the Destrieux cortical parcellation.^18^ The T1-weighted image is registered to the susceptibility-weighted image by rigid or boundary-based registration. The anatomical labels are then transferred by nearest-neighbour interpolation, which preserves label identity. Without a T1-weighted image, Percival skull-strips the susceptibility-weighted image with SynthStrip^19^ and segments it directly.

Three masks follow from the labels. The brain mask is the labelled brain dilated by 5 mm, so that it includes the subarachnoid space over the convexity. Cerebrospinal fluid is the part of the brain mask without a tissue label. The tissue mask $T$ is the labelled tissue with interior holes filled.

A diver 2 m below the waves and a gull 3 m above them can be placed on one ruler whose zero is the sea surface, negative below and positive above. Percival measures position in the same way, with the pial surface as zero. For each voxel $\bm x$, it computes the signed pial distance

EQSTART${\displaystyle d_p(\bm x)=\mathrm{EDT}(\bm x;\,T)-\mathrm{EDT}(\bm x;\,\neg T),}$EQNUM(1)

where $\mathrm{EDT}(\bm x;M)$ is the Euclidean distance, in millimetres, from $\bm x$ to the nearest voxel of the mask $M$. The signed distance is negative within the brain, zero on the pial surface and positive in the subarachnoid space (Figure 2b). A value of −2 mm, for example, denotes a voxel 2 mm deep to the surface. The outward surface normal is the gradient of the smoothed signed distance.

Registration error would shift the surface, and with it the entire search. Percival therefore estimates, on every examination, the residual offset between the anatomical surface and the intensity boundary of the susceptibility-weighted image. An offset above 1.5 mm marks the examination as low-confidence, and failed registration halts the analysis.

![](/home/user/cSS/research/manuscript_v3_audit/figures/Figure2_everyday_pipeline.png){width=100%}

**Figure 2. Following one synthetic scan through candidate generation, with an everyday example for each step.** Each panel pairs an everyday example (left, beige) with the corresponding step on the synthetic image (right, blue). (a) The synthetic image (0.5 mm pixels): cSS lining both banks of a sulcus, a surface vein and a vein in cross-section. (b) Signed pial distance, read like height above or below sea level. (c) The search band, like searching for lost keys near the door. (d) Darkness z-score relative to neighbouring cortex, like height judged within one room. (e) Line response, like a crack versus a hole. (f) Hysteresis, like following faint footprints from a clear one. (g) Candidates: like a wide net that catches an old boot with the fish, both veins are proposed together with the cSS. (h) Each candidate is then characterized and scored (Figures 4d and 5); the scores shown are illustrative. The phantom contains no patient data.

### 2.3 Candidate generation (ALBUS)

With the surface in place, ALBUS looks for cSS. It is a rule-based detector with no trained parameters. It finds voxels that are dark relative to the neighbouring cortex, line-like and near the pial surface. It groups these voxels into candidates and scores each candidate against the radiological definition of cSS.

#### 2.3.1 Relative darkness

*Purpose: to decide which voxels are dark, in a way that does not depend on the scanner.*

Whether a person looks tall depends on the people around them: a height of 180 cm is tall in most rooms but ordinary in a basketball team. Darkness on susceptibility-weighted MRI behaves in the same way. Absolute intensity varies with coil sensitivity, field strength, echo time and position in the head. Percival therefore judges a voxel dark only in comparison with the cortex around it.

When a billionaire enters a café, the mean income of the customers rises sharply, but the median barely changes. Percival describes normal cortex with the median for the same reason. It first caps the brightest 0.5% of brain voxels, giving the image $I_c$. It then estimates a typical cortical intensity $\mu$ and spread $s$ from all cortical voxels $C_x$, using the median and the scaled median absolute deviation (MAD):

EQSTART${\displaystyle \mu=\mathrm{median}_{C_x}(I_c),\qquad s=1.4826\cdot\mathrm{median}_{C_x}\lvert I_c-\mu\rvert.}$EQNUM(2)

Like the median income, the median and the MAD are unaffected by up to 50% of outlying values, so dark lesions do not distort the description of normal cortex. The factor 1.4826 makes $s$ equal to the standard deviation for normally distributed data.

Darkness is then measured against a local reference: a Gaussian-weighted average of the cortical intensity around each voxel, restricted to cortical voxels by normalized convolution. Each voxel's darkness is expressed as a z-score against this local reference.

To judge whether a patch of lawn is dying, one compares it with the usual colour of the lawn. If a large brown patch is included when that usual colour is estimated, the usual colour turns greenish-brown and the patch hardly stands out. The obviously brown area must therefore be set aside first, and the usual green taken from the rest. In the same way, a ward on which half the patients are febrile would make 38 °C look normal unless the febrile patients are set aside first. Percival therefore computes the local reference twice:

EQSTART${\displaystyle z_1=\frac{I_c-\mathrm{ref}_{C_x}}{s},\qquad z=\frac{I_c-\mathrm{ref}_{C_x\cap\{z_1>-2\}}}{s}.}$EQNUM(3)

The second pass leaves out cortex that is already markedly dark ($z_1\le-2$). Without this step, extensive cSS would lower its own local reference and conceal itself (Figure 3). Conversely, uniformly hypointense cortex, such as the iron-rich primary motor cortex, is compared with similarly dark neighbours and is not flagged. As a worked example, with a cortical median of 100 and a MAD of 10 ($s\approx14.8$), a voxel of intensity 60 in cortex averaging 100 has $z\approx-2.7$. Settings: capping at the 99.5th percentile; Gaussian width σ = 10 mm.

In the synthetic image, both the cSS and the veins are dark by this criterion (Figure 2d). Darkness alone is therefore not enough, and the next step adds shape.

![](/home/user/cSS/research/manuscript_v3_audit/figures/Figure3_everyday_darkness.png){width=100%}

**Figure 3. Relative darkness (equations 2 and 3).** (a) A billionaire entering a café moves the average income but not the median. In the same way, dark lesions (15% of simulated cortex) drag the average intensity and its standard deviation away from normal tissue, whereas the median and the scaled median absolute deviation stay with normal cortex. (b) A large brown patch, if included, turns the "usual colour" of a lawn greenish-brown and hides itself (step 1); set aside, it leaves a true green against which the patch stands out (step 2). In the same way, the first-pass reference (dashed) is pulled down by a 15 mm deposit, whereas the second-pass reference (solid), which leaves out cortex with $z_1\le-2$, stays close to normal cortex. (c) As a result, the centre of the deposit reaches the strong threshold only in the second pass. Simulated data; no patient data.

#### 2.3.2 Enhancement of thin dark structures

*Purpose: to favour thin lines, the shape of cSS in a slice, over round or broad dark regions.*

A crack and a hole in a wall are both dark, but only the crack is long and narrow. In the same way, darkness alone does not separate a thin line of cSS from a microbleed or from broad shading. Percival therefore applies a multiscale Hessian line filter^20^ in each axial slice. The filter measures how sharply intensity curves in each direction. It responds strongly where intensity curves sharply across a structure but little along it, as for a thin line. It responds weakly to round structures, which curve in every direction, and to uniform regions (Figure 4a).

The filter is applied at three scales, which act like sieves of three mesh sizes. For a line with a Gaussian profile, the response is greatest when the filter scale equals √2 times the half-width of the line (Supplement S1). Each scale is therefore most sensitive to one line width: approximately 1, 2 and 2.5 mm (Figure 4b). Because the scales are defined in millimetres, the same physical widths are targeted at every resolution. Analysis in the axial plane matches the acquired resolution, which is typically highest in-plane. Settings: scales 0.6, 1.2 and 1.8 mm.

In the synthetic image, the resulting line response $R$ highlights the cSS and the surface vein (Figure 2e).

#### 2.3.3 Search band and hysteresis

*Purpose: to look only where cSS can occur, and to keep the faint parts of a lesion without keeping noise.*

A search for lost keys begins near the door rather than in the attic. Because cSS lies on the pial surface, Percival likewise restricts the search to a band around that surface:

EQSTART${\displaystyle Z=\{\bm x\in B:\ -3.5\ \mathrm{mm}\le d_p(\bm x)\le4.0\ \mathrm{mm}\}\setminus\big(W\cup\mathrm{Rim}_{3\,\mathrm{mm}}\big),}$EQNUM(4)

where $B$ is the brain mask, $W$ the white matter and deep grey nuclei, and $\mathrm{Rim}_{3\,\mathrm{mm}}$ the outer 3 mm of the brain mask, where susceptibility artefacts from bone and air are frequent (Figures 2b, 2c and 4d). The band extends into the subarachnoid space because hemosiderin and its blooming lie on and beyond the pial surface. White-matter voxels within 4 mm of the band may join a candidate, so that lesions touching the white matter are not divided.

A tracker following footprints in sand starts from one clear print and follows the fainter prints that continue from it. An isolated faint mark elsewhere is ignored. ALBUS follows a lesion in the same way. Within the band, a candidate voxel must be both dark and line-like, and two sets are defined:

EQSTART${\displaystyle \mathcal S=Z\cap\{z<-2.5\}\cap\{R>P_{85}\},\qquad \mathcal W=Z\cap\{z<-2.0\}\cap\{R>P_{80}\},}$EQNUM(5)

where $P_{85}$ and $P_{80}$ are the 85th and 80th percentiles of the line response within the band of the same examination. The strong set $\mathcal S$ contains unequivocal voxels; the weak set $\mathcal W$ contains fainter ones. A connected group of weak voxels is kept only if it contains at least one strong voxel. This hysteresis rule keeps faint portions of a lesion that continue from an unequivocal core and rejects isolated faint voxels (Figures 2f and 4c). Settings: 26-connectivity, applied separately in each hemisphere.

![](/home/user/cSS/research/manuscript_v3_audit/figures/Figure4_everyday_shape_position.png){width=100%}

**Figure 4. Shape, continuity and position.** (a) A finger drawn across a crack meets a sharp bend, but drawn along it meets none; a hole bends sharply in every direction. Only a line combines one large and one small curvature (Hessian eigenvalues for a line, a blob and a flat region). (b) Three sieves sort three grain sizes; each of the three filter scales responds best to one line width (peaks at √2 × half-width). (c) Footprints followed from a clear print: segments below the weak threshold are kept when they contain a voxel below the strong threshold (green) and discarded otherwise (grey). (d) A dart scores most at the bullseye: the surface term (equation 7) is 1 at −0.5 mm and 0.5 at ±1.25 mm from that depth; the bar shows the search band (equation 4). Analytic curves and simulated data; no patient data.

#### 2.3.4 Candidate formation and definition rules

*Purpose: to turn the kept voxels into whole lesions, and to remove objects that cannot be cSS.*

cSS is a thin sheet sampled by discrete slices, so a single lesion often appears as several separate pieces, particularly on thick-slice acquisitions. Percival therefore merges nearby pieces, undoes merges that would create implausibly long objects, and joins fragments in the same cortical region. It then discards objects that are too small, too thin through the slices, not elongated or without adjacent cortex. These criteria remove noise while keeping small genuine deposits that extend over at least two slices. The remaining objects are the candidates. Settings: merging distance 3–4 mm depending on slice spacing; maximum merged length 40 mm; regional joining within 5 mm; minimum volume 25 mm³; minimum through-plane extent two slices or 2.4 mm.

The detector then applies rules derived from the radiological definition of cSS (Supplementary Table S3). Two rules remove a candidate: an infratentorial location of most of its core, and contact with the ventricles. All other rules lower the candidate's rank and attach a flag for the reader.

In the synthetic image, both veins are proposed together with the cSS (Figure 2g). Like a wide net that also catches an old boot, ALBUS is deliberately permissive. Separating the cSS from the veins is the task of the steps that follow.

#### 2.3.5 Definition score

*Purpose: to give ALBUS its own ordering of candidates, based on what the radiological definition says cSS looks like.*

When applicants are rated on several qualities that are multiplied together, excellence in one quality cannot make up for weakness in all the others. A single weakness lowers the rating without eliminating the applicant. The definition score applies this principle to the features of cSS described in the radiological literature:^2^

EQSTART${\displaystyle s_4(c)=\sqrt{\max(\mathrm{depth},0)}\,\left(0.25+\mathrm{surf}\right)\left(0.25+\mathrm{sheet}\right)\left(0.5+\alpha\right)\left(1+\mathrm{tram}\right)\prod_k\pi_k,}$EQNUM(6)

The factors are:

-   depth, the mean of $-z$ over the candidate, that is, how dark it is;
-   surf, how close it lies to the expected depth below the pial surface (equation 7);
-   sheet, its three-dimensional flatness (0 for a tube or blob, 1 for a plane);
-   $\alpha$, the alignment of its plane with the pial surface (0 perpendicular, 1 parallel);
-   tram, the fraction of probes along the surface normal that meet a matching hypointensity on the opposite bank of the sulcus, with brighter cerebrospinal fluid between them;
-   $\pi_k$, fixed penalties of 0.5 near artefact zones, 0.7 within 5 mm of the midline, 0.5 for a through-plane extent above 40 mm and 0.3 for an infratentorial location.

Undefined terms take neutral values (sheet = α = 0.5, tram = 0).

A dart earns full points at the bullseye and fewer on each ring outward. The position term works in the same way:

EQSTART${\displaystyle \mathrm{surf}=\exp\!\left[-\left(\frac{\tilde d_p+0.5\ \mathrm{mm}}{1.5\ \mathrm{mm}}\right)^{2}\right],}$EQNUM(7)

where $\tilde d_p$ is the median signed pial distance of the candidate. The term equals 1 for a candidate centred 0.5 mm deep to the pial surface. It falls to 0.5 at 1.25 mm from this depth and to 0.06 at 2.5 mm, that is, 3 mm within the cortex or 2 mm within the subarachnoid space (Figures 2h and 4d).

Two design choices matter. The square root reduces the influence of darkness, because veins are often darker than cSS. The additive constants ensure that a candidate lacking one feature is ranked lower rather than given a score of zero. As an illustration, take a candidate with depth 4 at the expected depth, a sheet value of 0.8, an alignment of 0.9 and tram-track evidence in half of the probes. It scores 5.5. A darker vein (depth 6) that lies 2 mm within the subarachnoid space, is tubular (sheet 0.3) and oblique (α = 0.3), and has no tram-track evidence scores 0.34 (Figure 5a). Like the applicant, the vein loses on several qualities at once, and its greater darkness cannot compensate.

The definition score orders candidates; it is not a probability. Turning evidence into a probability is the task of NOX, LUMOS and the integration model.

### 2.4 Candidate characterization (NOX)

*Purpose: to estimate, from measurements a reader would recognize, the probability that each candidate is cSS.*

Neurologists routinely combine several findings into a risk estimate with scores such as ABCD² or CHA₂DS₂-VASc, in which each finding adds points to a total. NOX follows the same logic, except that it learns the weight of each finding from labelled examples rather than taking it from consensus.

NOX describes each candidate with 35 inputs. Twenty-nine are measurements computed from the image and the anatomical masks (Supplementary Table S4). Six describe the acquisition, so that the model can account for differences in field strength, echo time and resolution. The 29 measurements fall into five groups, each encoding a distinction that a reader uses:

-   **Darkness:** the mean and 10th-percentile darkness of the candidate; the fraction of voxels darker than three spreads; the variation of darkness along the candidate; and its darkness relative to its own cortical region, which separates a deposit from naturally hypointense cortex.
-   **Position relative to the pial surface:** the median signed pial distance; the fractions of the candidate within 1 mm of cerebrospinal fluid, on one sulcal bank and in contact with both banks; the tram-track fraction; and the depth within the sulcus.
-   **Local shape:** three-dimensional flatness; the ratio of tube-like to sheet-like structure; sphericity, which is high for microbleeds; and the in-plane half-width.
-   **Global shape and size:** three-dimensional elongation; tortuosity, which is high for winding veins; structure thickness; and log volume.
-   **Vascular context:** the longest continuation of the candidate through dark or vessel-like voxels; continuation into the deep white matter, which characterizes transcortical veins; the number of nearby branch points; the length of vessel segments crossing the candidate; and extension of the dark region outside the brain, which characterizes artefacts at bone and air interfaces.

Position in the head is also described by the height within the cerebrum and the fraction of the candidate adjacent to the skull. Phase and FLAIR measurements were not included. They were available for only a minority of candidates and would have introduced systematic missingness across scanners.

NOX models the log-odds that a candidate is cSS, $\ell_N$, by L2-penalized logistic regression. Missing values are replaced by the training median, and inputs are standardized. Training observations are weighted in three ways: the two classes contribute equally, each patient contributes at most the equivalent of 20 candidates, and each candidate is weighted by the inverse of its probability of selection for labelling.

A judge gives limited weight to several witnesses who repeat the same account. The penalty does the same for related measurements, keeping their weights small. Its strength is selected by five-fold cross-validation with folds grouped by patient. Because several measurements are related by construction, individual coefficients are not interpreted as independent effects.

### 2.5 Image-based analysis (LUMOS)

*Purpose: to estimate the same probability directly from the image, capturing patterns that measurements miss.*

An experienced reader often recognizes cSS at a glance, before measuring anything. LUMOS is designed to learn this kind of visual pattern from the image around each candidate.

Before two faces in a crumpled photograph can be compared, the photograph must be flattened. LUMOS flattens the folded cortex in the same way. For each candidate, it resamples an image patch at 0.5 mm in a local frame aligned with the pial surface: one axis runs along the candidate, one along the outward surface normal, and the third completes the frame. In this frame, cSS always appears at the same position just deep to the surface, whatever its orientation in the scanner. A vein in the subarachnoid space appears further outward, and a vein crossing the cortex appears perpendicular to the surface.

The input has seven channels of 49 × 17 samples (24.5 × 8.5 mm): the minimum and mean local darkness across a 3 mm slab; the minimum darkness in the perpendicular plane; the cortical, cerebrospinal fluid and white-matter fractions; and the signed surface distance.

The design of LUMOS reflects the size of the available training data. Three choices reduce what must be learned, and therefore the risk of over-fitting: a small network, an input frame that removes orientation as a source of variation, and channels that already encode darkness and anatomy. The network has two convolutional layers with 8 and 16 filters of 3 × 3, a max-pooling layer, global average and maximum pooling and a linear output, totalling 1,713 trainable parameters. Global maximum pooling lets the network respond to the most cSS-like 4 × 4 mm region anywhere in the patch.

LUMOS is trained with class-balanced cross-entropy and weight decay using the Adam optimizer. Training stops early on 20% of training patients held out. Augmentation includes reflection, in-plane rotation of up to 15°, smooth intensity variation and simulated coarser sampling. Three networks trained from different random starting points are each applied to the patch and to its reflection, and the six outputs are averaged to give the log-odds $\ell_L$. Training details are given in Supplement S1. [AUTHOR: confirm that LUMOS is admitted to the scoring configuration used for the Results; the repository configuration "frozen-v1" currently excludes it.]

### 2.6 Integration and Percival Score

*Purpose: to combine the three assessments into one calibrated score, taking account of agreement, disagreement and missing evidence.*

A panel of three judges illustrates this step. Agreement among the judges increases confidence, disagreement reduces it, and an absent judge does not count as a vote against. The integration model combines the three assessments of each candidate in the same way.

First, the definition score is placed on the log-odds scale by a monotone recalibration,

EQSTART${\displaystyle g(s_4)=a_0+\beta\log(s_4+0.05),\qquad\beta\ge10^{-3},}$EQNUM(8)

which preserves the ordering produced by ALBUS. The integration model is then an L2-penalized logistic regression on the input vector

EQSTART${\displaystyle \bm x(c)=\Big[\,g(s_4),\ \ell_N,\ \ell_L,\ \delta_N,\ \delta_L,\ \mathrm{SD}(\bm\ell),\ \max\bm\ell-\min\bm\ell\,\Big],}$EQNUM(9)

where $\delta_N$ and $\delta_L$ indicate that NOX or LUMOS could not produce an output, and $\bm\ell$ is the vector of available component log-odds. The standard deviation and range of $\bm\ell$ measure how much the components disagree. Concordant assessments therefore strengthen the score, and discordant ones lower confidence (Figure 5b). A missing component is not imputed; its effect on the score is the learned coefficient of its indicator.

Students are fairly assessed only on questions they have not seen during practice. For the same reason, the integration model is trained on out-of-fold component outputs (stacked generalization^21^). Each output comes from a component trained without the patient concerned, averaged over five random fold partitions. This prevents the integration model from learning from optimistic outputs computed on the components' own training data.

A weather forecast is well calibrated when it rains on about 70% of the days for which a 70% chance of rain was announced. To give the Percival Score the same property, the output $u$ of the integration model is calibrated by logistic recalibration, with a slope shared across cross-validation folds and an intercept refitted on all data. The Percival Score is

EQSTART${\displaystyle \mathrm{PS}(c)=100\cdot\frac{1}{1+\exp\!\big[-(a+b\,u(c))\big]}.}$EQNUM(10)

The Percival Score is a candidate-level estimate, from 0 to 100, of the probability that a proposed object is cSS. A calibrated log-odds of 0 gives a score of 50, and a log-odds of 2 gives 88 (Figure 5c). Its calibration has been assessed only in development data.

Three situations are handled explicitly. Candidates without any learned evidence receive no score and are labelled "insufficient evidence". Candidates in examinations of insufficient image quality are referred for expert review. The spread of a 20-member patient-bootstrap ensemble of the integration model is reported as a measure of uncertainty.

Like a traffic light, two review thresholds divide candidates into low, intermediate and high bands (Figure 5d). The lower threshold maintains a sensitivity of at least 0.95, and the upper threshold a specificity of at least 0.90, in out-of-fold development scores. Each is set to the more conservative of its point estimate and the 10th or 90th percentile over 200 patient-level bootstrap resamples.

![](/home/user/cSS/research/manuscript_v3_audit/figures/Figure5_everyday_scoring.png){width=100%}

**Figure 5. From definition score to Percival Score.** (a) An applicant scored by multiplying qualities is pulled down by a single weakness; likewise, the darker vein of Section 2.3.5 loses on position, shape and orientation, and its definition score (equation 6) falls to 0.34 against 5.5 for the cSS-like candidate. (b) A panel of judges: agreement is convincing and a split vote calls for caution. The integration model (equation 9) sees concordant components (A), discordant components with large spread (B) and a missing LUMOS output with its indicator set (C). (c) On days forecast as "70% rain" it should rain about 7 times in 10; the calibrated log-odds are converted to the Percival Score (equation 10), and the slope corrects over- or under-confidence. (d) A traffic light: two thresholds define low, intermediate and high review bands, shown on simulated score distributions. Illustrative values and simulated data; no patient data.

Three properties follow from this construction:

-   **The score cannot rescue a lesion that was never proposed.** Fish that never enter the net cannot be sorted on the boat, however good the sorter. The score is defined only for candidates proposed by ALBUS, so the proportion of lesions detected at any threshold cannot exceed the proportion proposed. Candidate generation and candidate ranking are therefore evaluated separately.
-   **A better definition score does not lower the Percival Score.** The recalibration and the final calibration are monotone by construction. A higher definition score therefore raises the Percival Score whenever the fitted integration model increases with its first input. Because the disagreement terms also depend on that input, this condition is verified for each fitted model.
-   **Missing evidence acts only through its indicator.** It affects the score only through the learned coefficient of its indicator.

In the synthetic image, the cSS and the two veins all reach this stage. NOX and LUMOS add independent evidence to the definition score, and the integration model turns the combined evidence into one score for each candidate (Figure 2h).

### 2.7 Candidate localization and segmentation

For each candidate, Percival reports three things: its location (hemisphere and Destrieux region); a core outline, consisting of the voxels kept by hysteresis; and an extent outline. The extent outline grows the core, in order of distance, into voxels with $z<-1.5$ within 5 mm. At the examination level, Percival derives a multifocality grade per hemisphere from the sulci involved by the candidates [AUTHOR: confirm whether all candidates or only reader-accepted candidates are used].

### 2.8 Study design and population

This retrospective single-centre study was approved by [AUTHOR: ethics committee, approval number, consent waiver]. Examinations were identified from [AUTHOR: source, period, inclusion and exclusion criteria]. Experts reviewed 117 examinations. One was excluded because of a processing failure. The 116 analysed examinations yielded 1,765 candidates, of which 1,761 were labelled. The number of distinct patients is [AUTHOR: 99 or 106, to be reconciled from the identity registry]. Demographic and clinical characteristics are [AUTHOR].

### 2.9 MRI data

Examinations were acquired in routine clinical care on [AUTHOR: scanners, field strengths, sequences, echo times, voxel sizes]. Six acquisition descriptors were recorded for each examination and supplied to NOX.

### 2.10 Reference standard

Two reference sources were used and kept separate.

Reader 1 [AUTHOR: qualification and experience] reviewed every examination in the study software. Reader 1 labelled every candidate as cSS or not cSS while blinded to the scores, but with the candidate outlines displayed, and marked any cSS not covered by a candidate.

Reader 2, a radiologist [AUTHOR: qualification], performed a free read, without candidate display, on a stratified sample of 55 examinations. The sample comprised all 35 examinations of one stratum and random samples of 10 of 25 and 10 of 31 examinations from two further strata. Inverse-probability weights of 1, 2.5 and 3.1, respectively, correct estimates for this sampling design. [AUTHOR: definition of the strata.]

Candidates that were not reviewed were excluded from training and evaluation. They were not treated as negative.

### 2.11 Model training

NOX, LUMOS and the integration model are trained on the development data with cross-validation folds grouped by patient, so that no patient contributes to both training and evaluation within a fold. Every quantity estimated from data is estimated within this patient-grouped scheme. This includes the NOX and integration penalties, the recalibration of the definition score, the calibration constants and the review thresholds. The integration model uses only out-of-fold component outputs.

A versioned configuration fixes the model families, the input lists and the integration model; these change only through a recorded decision. Coefficients are re-estimated in each development cycle as new expert-reviewed examinations are added. Each new model is compared with the current model on identical patient folds before it replaces it.

### 2.12 Validation

Validation answers two separate questions: how well proposed candidates are ordered, and how many lesions are found at all.

Candidate ranking is evaluated on labelled candidates by patient-grouped five-fold cross-validation, repeated with five random partitions. This analysis depends on candidate generation and is blind to lesions that were never proposed.

Lesion detection is therefore evaluated separately against the Reader 2 free read. Each reference lesion is matched to the candidates and assigned one of four outcomes:

-   shown to the reader with an adequate outline;
-   shown with an incomplete outline;
-   removed by a definition rule or size criterion;
-   never generated.

Lesions that were never generated are further attributed to the step at which they were lost: outside the search band, insufficient darkness, insufficient line response, or no strong voxel. This attribution identifies which component limits detection and directs further development. All performance estimates in this study come from development data. [AUTHOR: independent test cohort and external validation.]

### 2.13 Statistical analysis

Candidate-level discrimination is summarized by the area under the receiver operating characteristic curve, with patient-level bootstrap confidence intervals. Calibration is summarized by the calibration slope and intercept and by the Brier score. Lesion-level detection is summarized by weighted sensitivity per lesion, hemisphere and patient, with patient-level bootstrap confidence intervals, and by false-positive candidates per examination. Models are compared with paired analyses on identical patient folds. [AUTHOR: primary end point.]

### 2.14 Software and reproducibility

Percival is implemented in Python. The learned components use NumPy without external machine-learning libraries, and anatomical processing uses FreeSurfer 8.2.0. Each run records the checksums of its inputs, the parameters, the software versions and the checksum of the detector. [AUTHOR: code and data availability.]


## 3. Results

[To be added.]

## 4. Discussion

[To be added.]

## Data and code availability

[AUTHOR]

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
