# Percival: from physics to probability — an AI framework for detecting cortical superficial siderosis on MRI

*Version 3.0 (audited revision), working draft for co-author review. Contains the Introduction and Methods only. Results and Discussion will be added after model development is complete. Items marked [AUTHOR] need information that is not in the repository.*

[Author names] · [Institution] · [Corresponding author]

## Introduction

Cortical superficial siderosis (cSS) is the deposition of hemosiderin along the superficial cortex over the cerebral convexities. It is thought to be the residue of repeated, often clinically silent, bleeding into the subarachnoid space from fragile cortical or leptomeningeal vessels, and in older adults its main cause is cerebral amyloid angiopathy (CAA).^1,2^ In a histopathologically confirmed series, superficial siderosis was found on T2\*-weighted MRI in 60.5% of patients with CAA and in none of the controls with haemorrhage of another cause.^3^ cSS is one of the haemorrhagic markers of the Boston criteria version 2.0,^4^ and in a pooled analysis of 1,239 patients with CAA it was associated with a higher risk of future intracerebral haemorrhage (adjusted hazard ratio 2.14), particularly when disseminated.^5^ It is rare in the general older population (26 of 6,049 participants in two population cohorts).^6^ Recognizing cSS and describing its extent therefore inform diagnosis and risk estimation.^7,8^

cSS is visible because hemosiderin is paramagnetic. It distorts the magnetic field around the deposit, which shortens the effective transverse relaxation time (T2\*) and produces signal loss on gradient-recalled echo (GRE) images; susceptibility-weighted imaging (SWI) adds phase information to accentuate the contrast.^9^ On these sequences cSS appears as a thin curvilinear dark line following the pial surface of one or more sulci, often doubled ("track-like") when both banks of a sulcus are coated.^2^

The same physics makes cSS hard to read reproducibly. Signal loss and apparent size depend on field strength, echo time, voxel size and sequence;^10,11^ the deposit is a thin sheet on folded cortex that may occupy only a few voxels; and cortical veins, microbleeds, calcification and air–bone interfaces can look similar on a single image.^2,7,11^ Separating these relies on shape, position relative to the brain surface and continuity across slices. cSS is graded visually, for example as absent, focal (three or fewer sulci) or disseminated (more than three sulci) in each hemisphere.^2^ Such scales are practical but compress burden into few categories; a semi-automated segmentation study found a wide range of burden within the highest category.^12^ Automated detection is better developed for cerebral microbleeds^13,14^ and amyloid-related imaging abnormalities,^15^ but in a focused, non-systematic search we did not identify an automated method for cSS detection whose steps can each be inspected.

Computer-assisted reading of cSS involves distinct tasks: proposing image regions that may be cSS, measuring them, analysing their appearance and combining the evidence for a human reader. These tasks fail in different ways. In particular, a model that ranks candidates can only act on the candidates it is given, so a lesion that is never proposed cannot be recovered later. Writing each step as an explicit function of the image allows every score to be traced to the image properties behind it and every missed lesion to be attributed to the step at which it was lost.

The objective of this article is to describe Percival, a research framework for computer-assisted detection and ranking of cSS candidates on SWI and T2\*-GRE: the MRI principles behind each design choice, the components as they are currently implemented, the way a candidate score is computed, and the framework used to train and evaluate it. Percival is research software; it has not been clinically validated, and its performance will be reported separately.

## Methods

### Study design and research framework

This is a single-centre methodological development study of retrospective MRI data [AUTHOR: confirm centre, study period, ethics approval and waiver of consent]. Percival is developed iteratively: each development cycle retrains the learned components on all expert-reviewed examinations available at that time and evaluates them by patient-grouped cross-validation. The methods below describe the configuration implemented at repository commit c284d14 (detector file SHA-256 prefix 7077663dffb1; model recipe "frozen-v1"). Procedures that are implemented but not part of the current scoring configuration, and procedures that are planned, are identified as such.

### Study population and MRI data

Examinations were identified from [AUTHOR: source, inclusion and exclusion criteria, indication]. The development dataset recorded in the repository comprises 117 examinations reviewed by experts. One examination was excluded before analysis because of a processing problem (a 0.17 mm in-plane SWI of about 164 million voxels that could not be processed within practical time and memory). The 116 analysed examinations produced 1,765 candidates, of which 1,761 have an expert label and 4 were not read. Examinations are grouped by patient for all training and evaluation. The number of distinct patients is not yet resolved: the identity registry used by the software assigns 106 patient identifiers, whereas a separate recovery audit resolves 99 patients and could not resolve 18 examinations [AUTHOR: reconcile from the identity registry]. Patient demographics and clinical diagnoses are [AUTHOR: to be added from the clinical records].

### MRI acquisition and image characteristics

SWI or T2\*-GRE examinations acquired in routine care on [AUTHOR: scanners, field strengths, sequences, echo times, voxel sizes] were used without re-acquisition. Because darkness and apparent lesion size depend on field strength, echo time and voxel size, six descriptors of each acquisition are recorded and given to the characterization model (below), and all spatial thresholds are specified in millimetres rather than voxels.

### Image preprocessing

Images are analysed on their original voxel grid without resampling, so that thin lesions are not blurred. Examinations whose voxel array is not axial are not analysed, and a tilt above 20° lowers the image-quality rating. When a same-session T1-weighted image is available, it is segmented with SynthSeg^16^ or FreeSurfer^17^ (which also provides the Destrieux cortical atlas^18^), registered to the susceptibility image, and its labels are transferred by nearest-neighbour interpolation; otherwise the susceptibility image is skull-stripped with SynthStrip^19^ and segmented directly. From the tissue labels, Percival computes for every voxel the signed distance to the pial surface $d_p$ (negative inside the brain, zero on the surface, positive in the CSF, in millimetres) and the direction pointing out of the brain. Because the search for cSS is defined relative to this surface, the residual offset between the anatomical surface and the intensity edge of the susceptibility image is measured on every examination; an offset above 1.5 mm marks the examination as low-confidence, and a failed registration stops the analysis.

### Physical and mathematical basis of candidate detection

On a GRE acquisition at echo time TE, the signal of a voxel decays approximately as

EQSTART${\displaystyle S(\mathrm{TE}) \propto e^{-\mathrm{TE}/T_2^{*}}}$EQNUM(1)

Hemosiderin shortens $T_2^{*}$, so its voxels are dark. Four consequences shape detection: darkness must be measured relative to nearby tissue, because absolute intensity varies with coil, field and position; cSS is a thin sheet on the surface, so it is sought as a thin dark line near the pial surface; apparent size depends on the acquisition; and veins share the same contrast, so shape and position must separate them. Supplement S1 gives every equation with worked numerical examples. Figure 1 shows the architecture and Figure 2 the generation steps on a synthetic image.

![](/home/user/cSS/research/manuscript_v3_audit/figures/Figure1_architecture.png){width=100%}

**Figure 1. Architecture of Percival.** Preprocessing places the anatomy on the susceptibility image grid and computes the signed pial distance. ALBUS proposes candidates and gives each a definition score $s_4$. For each candidate, the recalibrated detector score and the NOX log-odds enter the integration model, which is trained on out-of-fold component outputs and calibrated to the Percival Score. LUMOS (dashed) is implemented and evaluated but is not an input in the current configuration. A lesion that ALBUS does not propose receives no score. Thumbnails are from a synthetic phantom; no patient data are shown.

### Candidate generation (ALBUS)

ALBUS is a deterministic rule-based detector: it has no trained parameters, and the same image always yields the same candidates. It adapts to each image only through normalization, namely a local intensity reference, percentile thresholds computed within each examination and smoothing scales converted from millimetres to the voxel size; its thresholds and score weights are fixed. It proceeds in four steps.

*Relative darkness.* Each voxel's darkness is expressed as a robust z-score against cortex within about 10 mm:

EQSTART${\displaystyle z(\bm x)=\frac{I_c(\bm x)-\mathrm{ref}(\bm x)}{s},\qquad s=1.4826\,\mathrm{MAD}(\text{cortex})}$EQNUM(2)

where $I_c$ is the image with the brightest 0.5% capped, $\mathrm{ref}$ is a Gaussian-weighted average of nearby cortical intensity and MAD is the median absolute deviation. The median-based spread is insensitive to the dark lesions themselves, and the reference is computed twice, the second time excluding cortex that was already clearly dark, so that extensive cSS does not hide itself by lowering its own reference. For example, with a cortical MAD of 10 ($s\approx14.8$), a voxel of intensity 60 in cortex averaging 100 has $z\approx-2.7$.

*Thin-line enhancement.* In each axial slice, a Hessian-based line filter^20^ at scales of 0.6, 1.2 and 1.8 mm responds to intensity that dips across a structure but not along it; these scales respond best to lines about 1–2.5 mm wide.

*Search band and hysteresis.* Voxels are considered only from 3.5 mm inside to 4 mm outside the pial surface, excluding white matter, deep grey matter and the outer 3 mm of the brain mask. A connected group of voxels with $z<-2.0$ and a line response above the 80th percentile is kept only if it contains a voxel with $z<-2.5$ and a line response above the 85th percentile. Nearby fragments are merged, and objects smaller than 25 mm³, thinner than 2.4 mm through-plane, not elongated, or without nearby cortex are removed. Of the further definition rules (Supplementary Table S3), only an infratentorial location of most of the core and contact with the ventricles remove a candidate; all others lower its rank and add a flag for the reader.

*Definition score.* Each candidate receives a score that reflects agreement with the radiological description of cSS:

EQSTART${\displaystyle s_4=\sqrt{\max(\mathrm{depth},0)}\,(0.25+\mathrm{surf})(0.25+\mathrm{sheet})(0.5+\alpha)(1+\mathrm{tram})\prod_k\pi_k}$EQNUM(3)

where depth is mean darkness, surf is closeness to 0.5 mm below the pial surface, sheet is three-dimensional flatness, $\alpha$ is alignment with the surface, tram is the fraction of probes finding a matching line on the opposite sulcal bank, and $\pi_k$ are fixed penalties (artefact zone 0.5, within 5 mm of the midline 0.7, through-plane extent above 40 mm 0.5, infratentorial 0.3). The added constants ensure that no single weak feature sets the score to zero. In an illustrative example, a cSS-like candidate scores 5.5 and a darker vein in the sulcal CSF 0.34 (Supplement S1). The score $s_4$ is a ranking, not a probability. ALBUS proposes candidates; it does not classify them.

![](/home/user/cSS/research/manuscript_v3_audit/figures/Figure2_pipeline_on_phantom.png){width=100%}

**Figure 2. Candidate generation on a synthetic image (0.5 mm pixels).** (a) Image with cSS lining both banks of a sulcus, a surface vein and a vein cross-section. (b) Signed pial distance. (c) Search band. (d) Darkness z-score. (e) Line response. (f) Hysteresis: strong (yellow) and weak (blue) voxels. (g) Candidates: both veins are proposed together with the cSS, which is why candidate characterization is needed. (h) Surface term of the definition score. (i) Detector-score recalibration for three slopes. Panels a–g use simplified two-dimensional versions of the equations; the phantom contains no patient data.

### Quantitative characterization (NOX)

NOX describes each candidate with 35 inputs: 29 measurements computed directly from the image and masks, in five groups (darkness, position relative to the surface, local shape, overall shape and size, and vascular context; Supplementary Table S4), and six acquisition descriptors. Missing values are replaced by the training median, inputs are standardized, and an L2-penalized logistic regression gives the log-odds that the candidate is cSS:

EQSTART${\displaystyle \ell_N(c)=\beta_0+\sum_{j=1}^{35}\beta_j\,\tilde\varphi_j(c)}$EQNUM(4)

Training weights balance the two classes, cap each patient's total contribution at 20 candidates, and correct for the probability of selection for labelling. The penalty is chosen from a logarithmic grid between 0.01 and 1,000 by patient-grouped five-fold cross-validation. Because several inputs are correlated by construction, the coefficients are not interpreted as independent effects. The software also implements tree-based alternatives selectable by cross-validation; the current configuration fixes the logistic model.

### Image appearance analysis (LUMOS)

LUMOS is a small convolutional neural network that classifies candidates from the image around them; it is a candidate classifier, not a segmentation model. For each candidate, a patch is resampled at 0.5 mm in a frame aligned to the brain surface (along the candidate, out of the brain, and across), so that cSS appears at a fixed position just inside the surface whatever its orientation in the scanner. The current variant uses seven channels of $49\times17$ samples (24.5 × 8.5 mm): minimum and mean local z-score across a 3 mm slab, minimum in the perpendicular plane, cortex, CSF and white-matter fractions, and signed surface distance. The network has two convolutional layers (8 and 16 filters of 3×3, with max-pooling), global average and maximum pooling and a linear output, 1,713 parameters in total. It is trained with class-balanced cross-entropy and weight decay ($10^{-4}$) using Adam (learning rate $3\times10^{-3}$, batch 64, at most 40 epochs, early stopping after six epochs without improvement on 20% of training patients held aside), with flips, rotations up to 15°, intensity changes and simulated coarser sampling. Three networks from different random seeds are applied to each patch and to its mirror image, and the six outputs are averaged to give the log-odds $\ell_L$.

*Current status.* LUMOS is implemented, trained and evaluated by cross-validation, but in the current configuration ("frozen-v1") it is **not** an input to the Percival Score. It will be added only if it passes a pre-specified diagnostic and a paired re-admission test showing that it improves on NOX in the same patient folds.

### Integration and Percival Score

The detector score is converted to the log-odds scale by a monotone recalibration, $g(s_4)=a_0+\beta\log(s_4+0.05)$ with $\beta\ge10^{-3}$, so that the ALBUS ordering is never reversed. The combining model is a penalized logistic regression ("stacking"^21^) whose inputs are the available component log-odds, indicators of missing components, and two measures of disagreement between components (their standard deviation and range):

EQSTART${\displaystyle u(c)=m\big(g(s_4),\ \ell_N,\ [\ell_L],\ \delta,\ \mathrm{SD}(\bm\ell),\ \max\bm\ell-\min\bm\ell\big)}$EQNUM(5)

where $[\ell_L]$ enters only when LUMOS is admitted. To avoid optimistic inputs, the combining model is trained on out-of-fold component outputs, each produced by a component trained without the patient concerned, averaged over five fold seeds. A missing component is not imputed; its effect is the learned coefficient of its indicator. The combined output is calibrated with a slope shared across folds and a refitted intercept, and the **Percival Score** is

EQSTART${\displaystyle \mathrm{PS}(c)=100\times\sigma\big(a+b\,u(c)\big),\qquad \sigma(t)=\frac{1}{1+e^{-t}}}$EQNUM(6)

The Percival Score is a candidate-level score from 0 to 100, intended to approximate the probability that a proposed object is cSS. Its calibration has so far been assessed only within the development data; it is not an examination-level diagnosis. A candidate with no learned evidence receives no score (status "insufficient evidence"), and a candidate in an examination of insufficient image quality is marked for expert review. Spread across a 20-member patient-bootstrap ensemble of the combining model is reported as uncertainty.

Two review thresholds divide candidates into low, intermediate and high bands: the lower threshold keeps sensitivity at or above 0.95 and the upper threshold keeps specificity at or above 0.90 in development out-of-fold scores. Each is re-estimated in 200 patient-level bootstrap resamples, and the more cautious of the point estimate and the 10th (lower) or 90th (upper) bootstrap percentile is used. These thresholds have no independent validation yet.

### Candidate localization and segmentation

Percival produces four distinct spatial outputs, which are not equivalent. (1) *Localization*: each candidate's position, hemisphere and atlas region. (2) *Core outline*: the voxels retained by hysteresis. (3) *Extent outline*: the core grown, in order of reach, into voxels with $z<-1.5$ within 5 mm of the core. (4) *Hemispheric grading*: a multifocality grade derived from the sulci touched by candidates [AUTHOR: confirm whether all candidates or only reader-accepted candidates are used]. Expert-corrected outlines exist for a subset of candidates but were edited from the extent outline and therefore cannot validate it. A three-dimensional lesion-tracking module exists as research code only. No segmentation output of Percival has been validated against independent expert outlines.

### Expert annotation and review

Two reference sources are used, and they are kept separate. *Reader 1* reviewed each examination in the study software, labelled every candidate as cSS or not, and marked cSS that no candidate covered [AUTHOR: identity, qualification and experience]. The review was blinded to scores but showed candidate outlines, so it is not independent of the detector. *Reader 2*, a radiologist [AUTHOR: qualification], performed a free read without candidate display on a stratified, weighted subsample of 55 examinations; inverse-probability weights correct for the sampling design. Candidates that were not read are excluded from training and evaluation and are never treated as negative. Interobserver agreement between Reader 1 and Reader 2 is [AUTHOR/planned].

### Model training and optimization

All learned components are trained only on development data with folds grouped by patient, so no patient contributes to both training and testing within a fold. The penalty strength, the out-of-fold stacking inputs and the calibration are fitted inside this patient-grouped scheme. Model types, input lists and the combiner are fixed by the frozen-v1 recipe and changed only by an explicit, logged decision; weights are relearned in each development cycle.

### Validation strategy

Percival is evaluated at two levels that answer different questions. *Candidate ranking* is evaluated on labelled candidates by patient-grouped five-fold cross-validation repeated over five seeds; because it is conditional on the candidates generated, it says nothing about lesions that were never proposed. *Lesion detection* is evaluated against the Reader 2 free read, recording for each reference lesion the step at which it was lost (never generated, removed by a rule or gate, or shown with an incomplete outline). The current evaluations are internal. A previously designated held-out test group has been consulted during development and is therefore treated as validation data, not as an independent test set. Planned validation comprises a sealed consecutive cohort opened once per milestone, a second independent free reader, an independent outline study for segmentation, and external data [AUTHOR: confirm].

### Statistical analysis

Candidate-level discrimination is summarized by the area under the receiver operating characteristic curve with patient-level bootstrap confidence intervals; calibration by the calibration slope and intercept and the Brier score; and lesion-level detection by weighted sensitivity with patient-level bootstrap confidence intervals, together with false-positive candidates per examination. Comparisons between models use paired analyses on identical patient folds. [AUTHOR: confirm the pre-specified primary end point.]

### Reproducibility and software implementation

Percival is implemented in Python; learned components use NumPy without external machine-learning libraries, and anatomical processing uses FreeSurfer 8.2.0. Every run writes a record of input checksums, parameters, software versions and the detector file's SHA-256 checksum. An archive module stores processed studies with checksum-verified copies, and a separately labelled experimental environment ("shadow mode") runs research models without affecting clinical outputs. [AUTHOR: code- and data-availability statement.]


## Results

[To be added after model development is complete; see the Results readiness checklist.]

## Discussion

[To be added.]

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
