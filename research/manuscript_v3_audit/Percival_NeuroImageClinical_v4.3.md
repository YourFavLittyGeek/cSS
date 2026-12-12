# Percival: from physics to probability — an AI framework for detecting cortical superficial siderosis on MRI

*Version 4.3, formatted for NeuroImage: Clinical. Working draft for co-author review: Introduction and Methods. Items marked [AUTHOR] require information that is not available in the repository.*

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

Cortical superficial siderosis (cSS) is the deposition of hemosiderin in the superficial layers of the cerebral cortex over the convexities. It is considered the residue of repeated, often clinically silent, bleeding from fragile cortical or leptomeningeal vessels into the subarachnoid space, and in older adults its principal cause is cerebral amyloid angiopathy (CAA).^1,2^ In a histopathologically confirmed series, superficial siderosis was present on T2\*-weighted MRI in 60.5% of patients with CAA and in none of the controls with haemorrhage of another cause.^3^ cSS is one of the haemorrhagic markers of the Boston criteria version 2.0,^4^ and in a pooled analysis of 1,239 patients with CAA it was associated with a higher risk of future intracerebral haemorrhage (adjusted hazard ratio 2.14), particularly when disseminated.^5^ In contrast, it is rare in the general older population (26 of 6,049 participants in two population cohorts).^6^ The presence and extent of cSS therefore inform both the diagnosis of CAA and the estimation of bleeding risk.^7,8^

The detection of cSS depends on the magnetic properties of hemosiderin. Hemosiderin is paramagnetic: it distorts the static magnetic field around the deposit, accelerates the loss of phase coherence among precessing protons and shortens the effective transverse relaxation time (T2\*). The result is signal loss on gradient-recalled echo (GRE) images, which susceptibility-weighted imaging (SWI) accentuates by incorporating the phase of the signal.^9^ On these sequences cSS appears as a thin curvilinear hypointensity that follows the pial surface of one or more sulci, often with a bilinear, track-like pattern when both banks of a sulcus are affected.^2^

The same physical mechanism makes reading difficult. The extent of signal loss, and hence the apparent size of a deposit, depends on field strength, echo time, voxel size and sequence.^10,11^ cSS is a thin sheet on folded cortex and may occupy only a few voxels in a few slices, whereas cortical veins, microbleeds, calcification and air–bone interfaces produce similar hypointensities.^2,7,11^ The distinction rests on shape, position relative to the pial surface and continuity across slices, which a reader integrates mentally across many images. Clinical and research practice relies on visual grading, for example as absent, focal (three or fewer sulci) or disseminated (more than three sulci) in each hemisphere.^2^ Such scales are practical but compress lesion burden into few categories, and a semi-automated segmentation study found a wide range of burden within the highest category.^12^ Automated methods have been developed for cerebral microbleeds^13,14^ and for amyloid-related imaging abnormalities,^15^ but, in a focused search of the literature, we did not identify an automated method for cSS whose individual steps can be inspected.

Computer assistance for cSS must address several distinct tasks: proposing image regions that may contain cSS, describing them quantitatively, analysing their appearance, and combining this evidence into an ordering for the reader. These tasks fail in different ways. A model that ranks candidates can act only on the candidates it receives, so a lesion that is never proposed cannot be recovered downstream. Expressing each task as an explicit function of the image allows every score to be traced to the image properties that produced it and every missed lesion to be attributed to the step at which it was lost.

Here we describe Percival, a framework for computer-assisted detection and ranking of cSS on SWI and T2\*-GRE. We present the framework by following a single image through each step, from the localization of the cortical surface to the final candidate score, and we state the mathematical properties of that score.

## 2. Materials and methods

### 2.1 Overview of the framework

Percival processes each examination in two stages (Figure 1). In the first stage, a deterministic detector, ALBUS, proposes a set of candidate objects, each a connected group of voxels that may represent cSS, and assigns each a definition score. In the second stage, each candidate is assessed by two learned models, NOX, which uses quantitative measurements of the candidate, and LUMOS, which uses the image around it. An integration model combines the three assessments into a calibrated Percival Score, which orders the candidates for the reader.

The design follows from four properties of cSS on susceptibility-weighted MRI. First, absolute signal intensity varies with coil sensitivity, field strength, echo time and position, so darkness must be measured relative to neighbouring tissue rather than against a fixed threshold. Second, cSS is a thin sheet on the pial surface,^2^ which appears in each slice as a thin curvilinear line, so it is sought as a line-like structure within a defined distance of that surface. Third, the apparent size of a susceptibility lesion depends on field strength, echo time and voxel size,^10,11^ so all distances are specified in millimetres and acquisition descriptors are supplied to the learned components. Fourth, veins share the contrast of cSS because deoxyhaemoglobin is also paramagnetic,^2,11^ so shape and position relative to the surface, rather than darkness, must separate the two.

The framework separates proposal from judgement. ALBUS is designed to propose every plausible candidate, accepting that veins and artefacts will be included, because a lesion that is not proposed cannot be recovered later. NOX and LUMOS then judge each proposal from complementary evidence: NOX from interpretable measurements that encode radiological knowledge, and LUMOS from image patterns that are difficult to express as measurements. The integration model weighs these judgements and converts them into a calibrated score.

To illustrate each step, we follow a synthetic image (Figure 2a) with 0.5 mm pixels that contains cSS lining both banks of a sulcus, a vein running along the surface and a vein seen in cross-section. The image contains no patient data; panels b–g pair each step with an everyday example and show a simplified two-dimensional version of the operations described below. Complete equations, derivations and implementation details are given in Supplement S1.

![](/home/user/cSS/research/manuscript_v3_audit/figures/Figure1_architecture.png){width=100%}

**Figure 1. Architecture of Percival.** Preprocessing places the anatomy on the susceptibility image grid and computes the signed pial distance. ALBUS proposes candidates and gives each a definition score $s_4$. For each candidate, the recalibrated detector score and the NOX and LUMOS log-odds enter the integration model, which is trained on out-of-fold component outputs and calibrated to the Percival Score. A lesion that ALBUS does not propose receives no score. Thumbnails are from a synthetic phantom; no patient data are shown.

### 2.2 Image preprocessing and cortical surface geometry

Images are analysed on their acquired voxel grid without resampling, so that thin lesions are not blurred by interpolation. Examinations with a non-axial voxel array are not analysed, and an obliquity above 20° lowers the image-quality rating. When a T1-weighted image from the same session is available, it is segmented with SynthSeg^16^ or FreeSurfer^17^, the latter also providing the Destrieux cortical parcellation;^18^ the T1-weighted image is registered to the susceptibility-weighted image by rigid or boundary-based registration, and the anatomical labels are transferred by nearest-neighbour interpolation, which preserves label identity. The brain mask is the labelled brain dilated by 5 mm, so that the subarachnoid space over the convexity is included; cerebrospinal fluid is defined as the part of the brain mask without a tissue label, and the tissue mask $T$ is the labelled tissue with interior holes filled. Without a T1-weighted image, the susceptibility-weighted image is skull-stripped with SynthStrip^19^ and segmented directly.

A diver 2 m below the waves and a gull 3 m above them can be placed on one ruler whose zero is the sea surface, negative below and positive above. Percival measures position in the same way, with the pial surface as zero. Because cSS lies on the pial surface, every subsequent step is defined relative to that surface. For each voxel $\bm x$, Percival computes the signed pial distance

EQSTART${\displaystyle d_p(\bm x)=\mathrm{EDT}(\bm x;\,T)-\mathrm{EDT}(\bm x;\,\neg T),}$EQNUM(1)

where $T$ is the tissue mask and $\mathrm{EDT}(\bm x;M)$ is the Euclidean distance, in millimetres, from $\bm x$ to the nearest voxel of the mask $M$. The signed distance is negative within the brain, zero on the pial surface and positive in the subarachnoid space (Figure 2b); a value of −2 mm, for example, denotes a voxel 2 mm deep to the surface. The outward surface normal is obtained from the gradient of the smoothed signed distance. Because registration error would displace the surface, and therefore the entire search, the residual offset between the anatomical surface and the intensity boundary of the susceptibility-weighted image is estimated on every examination; an offset above 1.5 mm marks the examination as low-confidence, and failed registration halts the analysis.

![](/home/user/cSS/research/manuscript_v3_audit/figures/Figure2_everyday_pipeline.png){width=100%}

**Figure 2. Following one synthetic scan through candidate generation, with an everyday example for each step.** Each panel pairs an everyday example (left, beige) with the corresponding step on the synthetic image (right, blue). (a) The synthetic image (0.5 mm pixels): cSS lining both banks of a sulcus, a surface vein and a vein in cross-section. (b) Signed pial distance, read like height above or below sea level. (c) The search band, like searching for lost keys near the door. (d) Darkness z-score relative to neighbouring cortex, like height judged within one room. (e) Line response, like a crack versus a hole. (f) Hysteresis, like following faint footprints from a clear one. (g) Candidates: like a wide net that catches an old boot with the fish, both veins are proposed together with the cSS. (h) Each candidate is then characterized and scored (Figures 4d and 5); the scores shown are illustrative. The phantom contains no patient data.

### 2.3 Candidate generation (ALBUS)

ALBUS is a rule-based detector with no trained parameters. It identifies voxels that are dark relative to the neighbouring cortex, line-like and located near the pial surface, groups them into candidates and scores each candidate against the radiological definition of cSS.

#### 2.3.1 Relative darkness

Whether a person appears tall depends on the people around them: a height of 180 cm is tall in most rooms but ordinary in a basketball team. Darkness on susceptibility-weighted MRI behaves in the same way. Absolute signal intensity varies with coil sensitivity, field strength, echo time and position within the head, so a voxel is judged dark only in comparison with the cortex around it. After the brightest 0.5% of brain voxels are capped, giving the image $I_c$, a typical cortical intensity $\mu$ and spread $s$ are estimated from all cortical voxels $C_x$ by the median and the scaled median absolute deviation (MAD):

EQSTART${\displaystyle \mu=\mathrm{median}_{C_x}(I_c),\qquad s=1.4826\cdot\mathrm{median}_{C_x}\lvert I_c-\mu\rvert.}$EQNUM(2)

When a billionaire enters a café, the mean income of the customers rises sharply, whereas the median barely changes. The median and the MAD behave like the median income: they are unaffected by up to 50% of outlying values, so dark lesions do not distort the description of normal cortex; the factor 1.4826 makes $s$ equal to the standard deviation for normally distributed data. A local reference intensity is computed as a Gaussian-weighted average (σ = 10 mm) of the cortical intensity around each voxel, restricted to cortical voxels by normalized convolution, and the darkness of each voxel is expressed as a z-score. The reference is computed twice. To judge whether a patch of lawn is dying, one compares it with the usual colour of the lawn; but if a large brown patch is included when that usual colour is estimated, the usual colour turns greenish-brown and the patch hardly stands out. The obviously brown area is therefore set aside first, and the usual green is taken from the rest. In the same way, a ward on which half the patients are febrile would make 38 °C look normal unless the febrile patients are set aside first. Accordingly,

EQSTART${\displaystyle z_1=\frac{I_c-\mathrm{ref}_{C_x}}{s},\qquad z=\frac{I_c-\mathrm{ref}_{C_x\cap\{z_1>-2\}}}{s}.}$EQNUM(3)

In the second pass, cortex that is already markedly dark ($z_1\le-2$) is excluded from the reference. Without this step, extensive cSS would lower its own reference and conceal itself. Cortex that is uniformly hypointense, such as the iron-rich primary motor cortex, is compared with similarly dark neighbours and is not flagged. With a cortical median of 100 and a MAD of 10 ($s\approx14.8$), a voxel of intensity 60 in cortex averaging 100 has $z\approx-2.7$. Figure 3 illustrates both properties on simulated data. In the synthetic image, both the cSS and the veins are dark by this criterion (Figure 2d).

![](/home/user/cSS/research/manuscript_v3_audit/figures/Figure3_everyday_darkness.png){width=100%}

**Figure 3. Relative darkness (equations 2 and 3).** (a) A billionaire entering a café moves the average income but not the median. In the same way, dark lesions (15% of simulated cortex) drag the average intensity and its standard deviation away from normal tissue, whereas the median and the scaled median absolute deviation stay with normal cortex. (b) A large brown patch, if included, turns the "usual colour" of a lawn greenish-brown and hides itself (step 1); set aside, it leaves a true green against which the patch stands out (step 2). In the same way, the first-pass reference (dashed) is pulled down by a 15 mm deposit, whereas the second-pass reference (solid), which leaves out cortex with $z_1\le-2$, stays close to normal cortex. (c) As a result, the centre of the deposit reaches the strong threshold only in the second pass. Simulated data; no patient data.

#### 2.3.2 Enhancement of thin dark structures

A crack and a hole in a wall are both dark, but only the crack is long and narrow. In the same way, darkness alone does not distinguish a thin line of cSS from a microbleed or from broad shading. In each axial slice, a multiscale Hessian line filter^20^ is applied at scales of 0.6, 1.2 and 1.8 mm. The filter responds where intensity curves sharply across a structure but little along it, as for a thin line, and responds weakly to round structures, which curve in every direction, and to uniform regions. For a line with a Gaussian profile, the response is maximal when the filter scale equals √2 times the half-width of the line (Supplement S1), so the three scales act like sieves of three mesh sizes, each most sensitive to lines of one width: approximately 1, 2 and 2.5 mm (Figure 4a, b). Because the scales are defined in millimetres, the same physical widths are targeted at every resolution. Analysis in the axial plane matches the acquired resolution, which is typically highest in-plane. The resulting line response $R$ highlights the cSS and the surface vein in the synthetic image (Figure 2e).

#### 2.3.3 Search band and hysteresis

A search for lost keys begins near the door rather than in the attic. Because cSS lies on the pial surface, the search is likewise restricted to a band around that surface,

EQSTART${\displaystyle Z=\{\bm x\in B:\ -3.5\ \mathrm{mm}\le d_p(\bm x)\le4.0\ \mathrm{mm}\}\setminus\big(W\cup\mathrm{Rim}_{3\,\mathrm{mm}}\big),}$EQNUM(4)

where $B$ is the brain mask, $W$ the white matter and deep grey nuclei, and $\mathrm{Rim}_{3\,\mathrm{mm}}$ the outer 3 mm of the brain mask, where susceptibility artefacts from bone and air are frequent (Figures 2b, 2c and 4d). The band extends into the subarachnoid space because hemosiderin and its blooming lie on and beyond the pial surface; white-matter voxels within 4 mm of the band may join a candidate so that lesions touching the white matter are not divided.

A tracker following footprints in sand starts from one clear print and follows the fainter prints that continue from it, while ignoring an isolated faint mark elsewhere. ALBUS follows a lesion in the same way. Within the band, candidate voxels must be both dark and line-like, and two sets are defined,

EQSTART${\displaystyle \mathcal S=Z\cap\{z<-2.5\}\cap\{R>P_{85}\},\qquad \mathcal W=Z\cap\{z<-2.0\}\cap\{R>P_{80}\},}$EQNUM(5)

where $P_{85}$ and $P_{80}$ are the 85th and 80th percentiles of the line response within the band of the same examination. A connected component of the weak set $\mathcal W$ (26-connectivity, separately in each hemisphere) is retained only if it contains at least one voxel of the strong set $\mathcal S$. This hysteresis rule retains faint portions of a lesion that are continuous with an unequivocal core and rejects isolated faint voxels (Figures 2f and 4c).

![](/home/user/cSS/research/manuscript_v3_audit/figures/Figure4_everyday_shape_position.png){width=100%}

**Figure 4. Shape, continuity and position.** (a) A finger drawn across a crack meets a sharp bend, but drawn along it meets none; a hole bends sharply in every direction. Only a line combines one large and one small curvature (Hessian eigenvalues for a line, a blob and a flat region). (b) Three sieves sort three grain sizes; each of the three filter scales responds best to one line width (peaks at √2 × half-width). (c) Footprints followed from a clear print: segments below the weak threshold are kept when they contain a voxel below the strong threshold (green) and discarded otherwise (grey). (d) A dart scores most at the bullseye: the surface term (equation 7) is 1 at −0.5 mm and 0.5 at ±1.25 mm from that depth; the bar shows the search band (equation 4). Analytic curves and simulated data; no patient data.

#### 2.3.4 Candidate formation and definition rules

Because cSS is a thin sheet sampled by discrete slices, a single lesion frequently appears as several separate components, particularly on thick-slice acquisitions. Retained components closer than 3–4 mm, depending on slice spacing, are therefore merged, merges that would create an object longer than 40 mm are reversed, and fragments within 5 mm in the same cortical region are joined. Objects smaller than 25 mm³, with a through-plane extent below two slices or 2.4 mm, without elongation, or without adjacent cortex are discarded. These criteria remove noise and isolated voxels while retaining small genuine deposits that extend over at least two slices. The remaining objects are the candidates. The detector then applies rules derived from the radiological definition of cSS (Supplementary Table S3). Two rules remove a candidate, an infratentorial location of most of its core and contact with the ventricles; all other rules lower the candidate's rank and attach a flag for the reader. In the synthetic image, both veins are proposed together with the cSS (Figure 2g), which is the situation that the subsequent components are designed to resolve.

#### 2.3.5 Definition score

When applicants are rated on several qualities that are multiplied together, excellence in one quality cannot compensate for weakness in all others, yet a single weakness lowers the rating without eliminating the applicant. The definition score applies this principle to the features of cSS described in the radiological literature:^2^

EQSTART${\displaystyle s_4(c)=\sqrt{\max(\mathrm{depth},0)}\,\left(0.25+\mathrm{surf}\right)\left(0.25+\mathrm{sheet}\right)\left(0.5+\alpha\right)\left(1+\mathrm{tram}\right)\prod_k\pi_k,}$EQNUM(6)

where depth is the mean of $-z$ over the candidate; sheet is the three-dimensional flatness of the candidate (0 for a tube or blob, 1 for a plane); $\alpha$ is the alignment of the candidate's plane with the pial surface (0 perpendicular, 1 parallel); tram is the fraction of probes along the surface normal that encounter a matching hypointensity on the opposite bank of the sulcus with brighter cerebrospinal fluid between them; and $\pi_k$ are fixed penalties of 0.5 near artefact zones, 0.7 within 5 mm of the midline, 0.5 for a through-plane extent above 40 mm and 0.3 for an infratentorial location. Undefined terms take neutral values (sheet = α = 0.5, tram = 0). The position term works like a target on which the bullseye earns full points and the outer rings progressively fewer:

EQSTART${\displaystyle \mathrm{surf}=\exp\!\left[-\left(\frac{\tilde d_p+0.5\ \mathrm{mm}}{1.5\ \mathrm{mm}}\right)^{2}\right],}$EQNUM(7)

where $\tilde d_p$ is the median signed pial distance of the candidate. It equals 1 for a candidate centred 0.5 mm deep to the pial surface, decreases to 0.5 at 1.25 mm from this depth and to 0.06 at 2.5 mm, that is, 3 mm within the cortex or 2 mm within the subarachnoid space (Figures 2h and 4d).

The square root reduces the influence of darkness, because veins are frequently darker than cSS, and the additive constants ensure that a candidate that lacks one feature is ranked lower rather than assigned a score of zero. As an illustration, a candidate with depth 4 at the expected depth, a sheet value of 0.8, an alignment of 0.9 and tram-track evidence in half of the probes scores 5.5, whereas a darker vein (depth 6) located 2 mm within the subarachnoid space, tubular (sheet 0.3), oblique (α = 0.3) and without tram-track evidence scores 0.34 (Figure 5a). The definition score orders candidates; it is not a probability.

### 2.4 Candidate characterization (NOX)

Neurologists routinely combine several findings into a risk estimate with scores such as ABCD² or CHA₂DS₂-VASc, in which each finding adds points to a total. NOX follows the same logic, except that the weight of each finding is learned from labelled examples rather than set by consensus. It estimates the probability that a candidate is cSS from quantitative measurements. Each candidate is described by 35 inputs: 29 measurements computed from the image and the anatomical masks, grouped into darkness, position relative to the pial surface, local shape, global shape and size, and vascular context (Supplementary Table S4), and six descriptors of the acquisition, which allow the model to account for differences in field strength, echo time and resolution. Each group encodes a distinction that a reader uses. Darkness measurements include the mean and 10th-percentile darkness of the candidate, the fraction of voxels darker than three spreads, the variation of darkness along the candidate and its darkness relative to its own cortical region, which separates a deposit from naturally hypointense cortex. Surface measurements include the median signed pial distance, the fractions of the candidate within 1 mm of the cerebrospinal fluid, on one sulcal bank and in contact with both banks, the tram-track fraction and the depth within the sulcus. Local shape measurements include three-dimensional flatness, the ratio of tube-like to sheet-like structure, sphericity, which is high for microbleeds, and the in-plane half-width. Global shape and size measurements include three-dimensional elongation, tortuosity, which is high for winding veins, structure thickness and log volume. Vascular-context measurements include the longest continuation of the candidate through dark or vessel-like voxels, continuation into the deep white matter, which characterizes transcortical veins, the number of branch points nearby, the length of vessel segments traversing the candidate, and extension of the dark region outside the brain, which characterizes artefacts at bone and air interfaces. Position is described by the height within the cerebrum and the fraction of the candidate adjacent to the skull. Phase and FLAIR measurements were not included because they were available for only a minority of candidates, which would have introduced systematic missingness across scanners.

Missing values are replaced by the training median and inputs are standardized. The log-odds that the candidate is cSS, $\ell_N$, is modelled by L2-penalized logistic regression. Training observations are weighted so that the two classes contribute equally, the total contribution of each patient is capped at the equivalent of 20 candidates, and each candidate is weighted by the inverse of its probability of selection for labelling. The penalty keeps the weights small, much as a judge limits the weight given to several witnesses who repeat the same account; its strength is selected by five-fold cross-validation with folds grouped by patient. Because several measurements are related by construction, individual coefficients are not interpreted as independent effects.

### 2.5 Image-based analysis (LUMOS)

An experienced reader often recognizes cSS at a glance, before measuring anything. LUMOS is designed to learn this kind of visual pattern, and estimates the same probability directly from the image surrounding each candidate. For each candidate, an image patch is resampled at 0.5 mm in a local coordinate frame aligned with the pial surface: one axis runs along the candidate, one along the outward surface normal and the third completes the frame. Much as a crumpled photograph is flattened before two faces are compared, this alignment removes the folding of the cortex: in this frame cSS appears at a constant position just deep to the surface regardless of its orientation in the scanner, whereas a vein in the subarachnoid space appears further outward and a vein traversing the cortex appears perpendicular to the surface. The input comprises seven channels of 49 × 17 samples (24.5 × 8.5 mm): the minimum and mean local darkness across a 3 mm slab, the minimum darkness in the perpendicular plane, the cortical, cerebrospinal fluid and white-matter fractions, and the signed surface distance.

The design of LUMOS reflects the size of the available training data. A small network with few parameters, an input frame that removes orientation as a source of variation, and channels that already encode darkness and anatomy reduce what must be learned from data, and therefore the risk of over-fitting. The network has two convolutional layers with 8 and 16 filters of 3 × 3, a max-pooling layer, global average and maximum pooling and a linear output, totalling 1,713 trainable parameters. Global maximum pooling allows the network to respond to the most cSS-like 4 × 4 mm region anywhere in the patch. The network is trained with class-balanced cross-entropy and weight decay using the Adam optimizer, with early stopping on 20% of training patients held out, and with augmentation by reflection, in-plane rotation of up to 15°, smooth intensity variation and simulated coarser sampling. Three networks trained from different random initializations are each applied to the patch and to its reflection, and the six outputs are averaged to give the log-odds $\ell_L$. Training details are given in Supplement S1. [AUTHOR: confirm that LUMOS is admitted to the scoring configuration used for the Results; the repository configuration "frozen-v1" currently excludes it.]

### 2.6 Integration and Percival Score

A panel of three judges illustrates the integration step: agreement among the judges increases confidence, disagreement reduces it, and an absent judge is not counted as a vote against. The integration model combines the three assessments of each candidate in the same way. The definition score is first transformed to the log-odds scale by a monotone recalibration,

EQSTART${\displaystyle g(s_4)=a_0+\beta\log(s_4+0.05),\qquad\beta\ge10^{-3},}$EQNUM(8)

which preserves the ordering produced by ALBUS. The integration model is an L2-penalized logistic regression on the input vector

EQSTART${\displaystyle \bm x(c)=\Big[\,g(s_4),\ \ell_N,\ \ell_L,\ \delta_N,\ \delta_L,\ \mathrm{SD}(\bm\ell),\ \max\bm\ell-\min\bm\ell\,\Big],}$EQNUM(9)

where $\delta_N$ and $\delta_L$ indicate that NOX or LUMOS could not produce an output, and $\bm\ell$ is the vector of available component log-odds, whose standard deviation and range quantify disagreement between components. This design reflects how a reader weighs evidence: concordant assessments strengthen a judgement, whereas discordant ones call for caution. A missing component is therefore not imputed; its effect on the score is the learned coefficient of its indicator. Disagreement terms allow the model to reduce confidence when components conflict (Figure 5b).

Students are fairly assessed only on questions they have not seen during practice. For the same reason, the integration model is trained on out-of-fold component outputs, each produced by a component trained without the patient concerned, averaged over five random fold partitions (stacked generalization^21^). This prevents the integration model from learning from component outputs that are optimistic because they were computed on the components' own training data. A weather forecast is well calibrated when it rains on about 70% of the days for which a 70% chance of rain was announced. To give the Percival Score the same property, the output $u$ of the integration model is calibrated by logistic recalibration with a slope shared across cross-validation folds and an intercept refitted on all data, and the Percival Score is

EQSTART${\displaystyle \mathrm{PS}(c)=100\cdot\frac{1}{1+\exp\!\big[-(a+b\,u(c))\big]}.}$EQNUM(10)

The Percival Score is a candidate-level estimate, on a scale from 0 to 100, of the probability that a proposed object is cSS. A calibrated log-odds of 0 corresponds to a score of 50 and a log-odds of 2 to a score of 88 (Figure 5c). Candidates without any learned evidence receive no score and are labelled "insufficient evidence", candidates in examinations of insufficient image quality are referred for expert review, and the spread of a 20-member patient-bootstrap ensemble of the integration model is reported as a measure of uncertainty. Like a traffic light, two review thresholds divide candidates into low, intermediate and high bands: the lower threshold maintains a sensitivity of at least 0.95 and the upper threshold a specificity of at least 0.90 in out-of-fold development scores, each set to the more conservative of its point estimate and the 10th or 90th percentile over 200 patient-level bootstrap resamples (Figure 5d).

![](/home/user/cSS/research/manuscript_v3_audit/figures/Figure5_everyday_scoring.png){width=100%}

**Figure 5. From definition score to Percival Score.** (a) An applicant scored by multiplying qualities is pulled down by a single weakness; likewise, the darker vein of Section 2.3.5 loses on position, shape and orientation, and its definition score (equation 6) falls to 0.34 against 5.5 for the cSS-like candidate. (b) A panel of judges: agreement is convincing and a split vote calls for caution. The integration model (equation 9) sees concordant components (A), discordant components with large spread (B) and a missing LUMOS output with its indicator set (C). (c) On days forecast as "70% rain" it should rain about 7 times in 10; the calibrated log-odds are converted to the Percival Score (equation 10), and the slope corrects over- or under-confidence. (d) A traffic light: two thresholds define low, intermediate and high review bands, shown on simulated score distributions. Illustrative values and simulated data; no patient data.

Three properties follow from this construction. First, as fish that never enter a net cannot be sorted on the boat, however good the sorter, the score is defined only for candidates proposed by ALBUS, so the proportion of lesions detected at any threshold cannot exceed the proportion proposed; candidate generation and candidate ranking are therefore evaluated separately. Second, the recalibration and the final calibration are monotone by construction, so a higher definition score raises the Percival Score whenever the fitted integration model is increasing in its first input; because the disagreement terms also depend on that input, this condition is verified for each fitted model. Third, missing evidence affects the score only through the learned coefficient of its indicator.

### 2.7 Candidate localization and segmentation

For each candidate, Percival reports its location (hemisphere and Destrieux region), a core outline consisting of the voxels retained by hysteresis, and an extent outline obtained by growing the core, in order of distance, into voxels with $z<-1.5$ within 5 mm. At the examination level, a multifocality grade per hemisphere is derived from the sulci involved by the candidates [AUTHOR: confirm whether all candidates or only reader-accepted candidates are used].

### 2.8 Study design and population

This retrospective single-centre study was approved by [AUTHOR: ethics committee, approval number, consent waiver]. Examinations were identified from [AUTHOR: source, period, inclusion and exclusion criteria]. The development dataset comprises 117 examinations reviewed by experts, of which one was excluded because of a processing failure; the 116 analysed examinations yielded 1,765 candidates, of which 1,761 were labelled. The number of distinct patients is [AUTHOR: 99 or 106, to be reconciled from the identity registry]. Demographic and clinical characteristics are [AUTHOR].

### 2.9 MRI data

Examinations were acquired in routine clinical care on [AUTHOR: scanners, field strengths, sequences, echo times, voxel sizes]. Six acquisition descriptors were recorded for each examination and supplied to NOX.

### 2.10 Reference standard

Two reference sources were used and kept separate. Reader 1 [AUTHOR: qualification and experience] reviewed every examination in the study software, labelled every candidate as cSS or not cSS while blinded to the scores but with the candidate outlines displayed, and marked cSS not covered by any candidate. Reader 2, a radiologist [AUTHOR: qualification], performed a free read without candidate display on a stratified sample of 55 examinations: all 35 examinations of one stratum, and random samples of 10 of 25 and 10 of 31 examinations from two further strata. Inverse-probability weights of 1, 2.5 and 3.1, respectively, correct estimates for the sampling design. [AUTHOR: definition of the strata.] Candidates that were not reviewed were excluded from training and evaluation and were not treated as negative.

### 2.11 Model training

NOX, LUMOS and the integration model are trained on the development data with cross-validation folds grouped by patient, so that no patient contributes to both the training and the evaluation of a fold. All quantities estimated from data, including the NOX and integration penalties, the recalibration of the definition score, the calibration constants and the review thresholds, are estimated within this patient-grouped scheme, and the integration model uses only out-of-fold component outputs. Model families, input lists and the integration model are fixed by a versioned configuration and change only through a recorded decision; coefficients are re-estimated in each development cycle as new expert-reviewed examinations are added. Each new model is compared with the current model on identical patient folds before it replaces it.

### 2.12 Validation

Candidate ranking is evaluated on labelled candidates by patient-grouped five-fold cross-validation repeated with five random partitions. The two analyses answer different questions. Candidate-level discrimination measures how well proposed candidates are ordered, but it is conditional on generation and is unaffected by lesions that were never proposed. Lesion detection is therefore evaluated separately against the Reader 2 free read. Each reference lesion is matched to the candidates and assigned to one of four outcomes: shown to the reader with an adequate outline, shown with an incomplete outline, removed by a definition rule or size criterion, or never generated; lesions that were never generated are further attributed to the step at which they were lost (outside the search band, insufficient darkness, insufficient line response, or no strong voxel). This attribution identifies which component limits detection and directs further development. [AUTHOR: independent test cohort and external validation.]

### 2.13 Statistical analysis

Candidate-level discrimination is summarized by the area under the receiver operating characteristic curve with patient-level bootstrap confidence intervals, and calibration by the calibration slope and intercept and the Brier score. Lesion-level detection is summarized by weighted sensitivity per lesion, hemisphere and patient, with patient-level bootstrap confidence intervals, and by false-positive candidates per examination. Models are compared with paired analyses on identical patient folds. [AUTHOR: primary end point.]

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
