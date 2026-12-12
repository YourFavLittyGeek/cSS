# Percival: from physics to probability — an AI framework for detecting cortical superficial siderosis on MRI

*Version 3.1, formatted for NeuroImage: Clinical. Working draft for co-author review: Introduction and Methods. Results and Discussion will be added after model development is complete. Items marked [AUTHOR] need information that is not in the repository.*

[Author names] · [Institution] · [Corresponding author]

## Abstract

Cortical superficial siderosis (cSS) is a haemorrhagic marker of cerebral amyloid angiopathy that is associated with future intracerebral haemorrhage and is part of the Boston criteria version 2.0. It is graded visually on susceptibility-weighted MRI, and reading is difficult because the deposits are thin, follow the folded cortex and share their contrast with veins and artefacts. We describe Percival, a research framework for computer-assisted detection and ranking of cSS candidates in which every step is an explicit function of the image. A deterministic detector (ALBUS) expresses darkness as a robust z-score against the local cortex, enhances thin dark lines with a multiscale Hessian filter, retains them by hysteresis in a band around the pial surface and orders them with a definition-based score. A penalized logistic model (NOX) characterizes each candidate from 35 quantitative measurements and acquisition descriptors. A small surface-aligned convolutional network (LUMOS) has been implemented and evaluated but is not yet part of the score. An integration model, trained on patient-grouped out-of-fold component outputs with explicit missingness and disagreement terms, is calibrated to a candidate-level Percival Score from 0 to 100. We derive each equation with plain-language explanations and worked examples, state the properties of the score, and describe the reference standard and the validation framework. [Results to be added.] Percival is research software and has not been clinically validated.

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

### 2.4 Physical basis

Hemosiderin, the iron-storage product left after bleeding, is paramagnetic: it is slightly magnetized by the scanner's main field $B_0$ and distorts that field in and around the deposit. Protons in a distorted field precess at slightly different speeds, fall out of step, and the voxel loses signal faster. On a gradient-echo acquisition at echo time $\mathrm{TE}$, the signal of a voxel decays approximately as

EQSTART${\displaystyle S(\mathrm{TE}) \;\propto\; e^{-\mathrm{TE}/T_2^{*}},}$EQNUM(1)

where $T_2^{*}$ is the effective transverse relaxation time. Iron shortens $T_2^{*}$, so the signal falls and the deposit looks dark. Susceptibility-weighted imaging (SWI) adds the phase of the signal, which the same iron also shifts, to make the darkness more conspicuous^9^.

*In plain words:* the longer we wait before reading the signal (longer $\mathrm{TE}$), and the more iron there is (shorter $T_2^{*}$), the darker the voxel. For example, if $\mathrm{TE}=20$ ms, a voxel with $T_2^{*}=40$ ms keeps $e^{-0.5}\approx61\%$ of its signal, whereas a voxel with $T_2^{*}=10$ ms keeps only $e^{-2}\approx14\%$.

Four practical consequences shaped the design of Percival.

1.  *Darkness is relative.* The brightness of a voxel also depends on coil position, field strength and echo time, so a fixed intensity cut-off cannot work. Percival measures darkness against the surrounding cortex of the same patient (Section 2.7.1).

2.  *cSS is a thin sheet on the brain surface*^2^. In a single slice it appears as a thin curved line along a sulcus, and as a double line ("tram-track") when both banks of the sulcus are coated. Percival therefore looks for thin dark lines in a band around the pial surface (Sections 2.7.2–2.7.3).

3.  *Apparent size depends on the scanner.* The field distortion extends beyond the deposit ("blooming") and grows with field strength, echo time and voxel size^11,10^. Distances in Percival are therefore set in millimetres, and scanner settings are given to the learned components.

4.  *Veins are dark too.* Deoxygenated blood is also paramagnetic^2,11^. Veins differ from cSS mainly in shape and position: they are tubes running in the CSF or crossing the cortex and connect into networks. These differences are measured (Section 2.8) and learned from the image (Section 2.9).

### 2.5 Architecture

Percival works in two stages. The first stage proposes a list of suspicious objects ("candidates"); the second stage gives each candidate a probability of being cSS.

Let $I$ be the susceptibility image on its original voxel grid $\Omega$, and $A$ the anatomy (brain regions) aligned to it. The first stage is a function

$$G:(I,A)\longmapsto\{c_1,\dots,c_K\},\qquad c_k\subset\Omega ,$$

which returns $K$ candidates, each a connected group of voxels. Each candidate then receives three numbers from three independent components: a rule-based detector score $s_4(c)$ (ALBUS, Section 2.7), and two log-odds, $\ell_N(c)$ from a measurement-based model (NOX, Section 2.8) and $\ell_L(c)$ from a small image network (LUMOS, Section 2.9). In the current configuration LUMOS is computed but not yet used by the score (Section 2.9), so $\ell_L$ is absent from equation 2 until it is admitted. The outputs are combined into one probability:

EQSTART${\displaystyle S(c)=\sigma\left(a+b\,m\left(g(s_4(c)),\,\ell_N(c),\,\ell_L(c)\right)\right),\qquad \sigma(u)=\frac{1}{1+e^{-u}},}$EQNUM(2)

where $g$ puts the detector score on a log-odds scale (equation 23), $m$ is the combining model (equation 24), and $a,b$ are calibration constants (equation 25).

*In plain words:* each component gives an opinion on the log-odds scale; the combining model weighs the three opinions; and the logistic function $\sigma$ converts the result into a probability between 0 and 1. Log-odds are used because they add naturally: $\sigma(0)=0.50$, $\sigma(1)=0.73$, $\sigma(2)=0.88$ and $\sigma(3)=0.95$, so each extra unit of agreeing evidence pushes the probability further towards certainty, while a negative value pushes it down ($\sigma(-2)=0.12$).

Figure 1 summarizes the architecture, and Figure 2 shows the computations of Section 2.7 on a synthetic image.

![](/home/user/cSS/research/manuscript_v3_audit/figures/Figure1_architecture.png){width=100%}

**Figure 1. Architecture of Percival.** Preprocessing places the anatomy on the susceptibility image grid and computes the signed pial distance. ALBUS proposes candidates and gives each a definition score $s_4$. For each candidate, the recalibrated detector score and the NOX log-odds enter the integration model, which is trained on out-of-fold component outputs and calibrated to the Percival Score. LUMOS (dashed) is implemented and evaluated but is not an input in the current configuration. A lesion that ALBUS does not propose receives no score. Thumbnails are from a synthetic phantom; no patient data are shown.

### 2.6 Preprocessing

The image is analysed on its original grid without resampling, so that thin lesions are not blurred. Examinations whose slices are not axial are not analysed, and a tilt of more than $20^\circ$ lowers the quality rating. When a T1-weighted image from the same session is available, it is segmented with SynthSeg^16^ or FreeSurfer^17^ (FreeSurfer also provides the Destrieux atlas of cortical regions^18^), aligned to the susceptibility image, and its labels $L$ are copied onto the susceptibility grid. The brain mask $B$ is the labelled brain enlarged by 5 mm. Without a T1 image, the susceptibility image is skull-stripped with SynthStrip^19^ and segmented directly.

Percival then needs to know, for every voxel, how far it lies from the brain surface. Let $C_x$ be the cortical labels, $W$ the white-matter and deep-grey labels, and $\mathrm{CSF}$ the part of the brain mask without a tissue label. The tissue mask is

EQSTART${\displaystyle T=\mathop{\mathrm{fill}}\left(B\cap\{L>0\}\cap\neg\mathrm{CSF}\right),}$EQNUM(3)

that is, all labelled tissue with holes filled. Writing $\mathop{\mathrm{EDT}}(\bm x;M)$ for the distance in millimetres from voxel $\bm x$ to the nearest voxel of a mask $M$, the *signed pial distance* is

EQSTART${\displaystyle d_p(\bm x)=\mathop{\mathrm{EDT}}(\bm x;T)-\mathop{\mathrm{EDT}}(\bm x;\neg T),}$EQNUM(4)

and the direction pointing out of the brain at each voxel is

EQSTART${\displaystyle \bm n(\bm x)=\frac{\nabla(G_{1\,\mathrm{mm}}*d_p)(\bm x)}{\lVert\nabla(G_{1\,\mathrm{mm}}*d_p)(\bm x)\rVert}.}$EQNUM(5)

*In plain words:* $d_p$ is a ruler laid across the cortical surface. It is negative inside the brain, zero on the pial surface and positive in the CSF. For example, $d_p=-2$ mm means "2 mm deep to the surface" and $d_p=+1$ mm means "1 mm out in the sulcal CSF". The vector $\bm n$ is the arrow pointing from the brain towards the CSF, computed after light smoothing ($G_{1\,\mathrm{mm}}$) so that it does not jump from voxel to voxel.

Because the search band of Section 2.7.3 is defined by this ruler, a misaligned T1 image would shift the band itself. Percival therefore checks, on every examination, how far the anatomical surface lies from the intensity edge in the susceptibility image. A residual offset above 1.5 mm marks the examination as low-confidence, and a failed alignment stops the analysis before any candidate is produced.

### 2.7 Candidate generation (ALBUS)

ALBUS is a fixed set of rules with no training: the same image always gives the same candidates. It asks three questions of each voxel: is it dark compared with nearby cortex, is it part of a thin line, and is it near the surface?

#### 2.7.1 Darkness relative to the local cortex

First, very bright outliers are capped at the 99.5th percentile of the brain, giving the image $I_c$. From all cortical voxels, Percival computes a typical cortical intensity $\mu$ and a typical spread $s$:

EQSTART${\displaystyle \mu=\mathop{\mathrm{median}}(c),\qquad s=1.4826\,\mathop{\mathrm{median}}\lvert c-\mu\rvert+10^{-6}.}$EQNUM(6)

The median and the median absolute deviation (MAD) are used instead of the mean and standard deviation because they ignore extreme values: even if up to half of the cortical voxels were dark lesions, $\mu$ and $s$ would still describe normal cortex. The factor 1.4826 makes $s$ equal to the ordinary standard deviation when the data are normally distributed (for normal data, half of all values lie within 0.6745 standard deviations of the median, and $1/0.6745\approx1.4826$).

Brightness varies across the head, so each voxel is compared with the cortex *near it* rather than with the whole brain. The local reference is a weighted average of cortical intensity within roughly 10 mm:

EQSTART${\displaystyle \mathrm{ref}_R(\bm x)=
\begin{cases}
\dfrac{[G_{10\,\mathrm{mm}}*(I_c\mathbb{1}_R)](\bm x)}{[G_{10\,\mathrm{mm}}*\mathbb{1}_R](\bm x)}, & [G_{10\,\mathrm{mm}}*\mathbb{1}_R](\bm x)>0.05,\\[8pt]
\mu, & \text{otherwise}.
\end{cases}}$EQNUM(7)

Here $R$ is the set of reference voxels, and the division ensures that only reference voxels contribute to the average; where there is too little nearby cortex, the global value $\mu$ is used instead. The darkness of each voxel is then expressed as a $z$-score, in two passes:

EQSTART${\displaystyle z_1=\frac{I_c-\mathrm{ref}_{C_x}}{s},\qquad
z=\frac{I_c-\mathrm{ref}_{C_x\cap\{z_1>-2\}}}{s}.}$EQNUM(8)

*In plain words:* $z$ says how many "typical spreads" a voxel is darker than the cortex around it. The second pass recomputes the reference after removing cortex that was already clearly dark ($z_1\le-2$). This matters in patients with extensive cSS: without it, the dark lesions would pull down their own reference and hide themselves.

*Example.* Suppose cortical intensities have median $\mu=100$ and MAD $10$. Then $s=1.4826\times10\approx14.8$. A voxel of intensity 60 in a region whose local cortex averages 100 has $z=(60-100)/14.8\approx-2.7$: it is 2.7 typical spreads darker than its neighbourhood. A region of uniformly darker cortex, such as the iron-rich motor strip, is dark everywhere locally, so its voxels are compared with similar neighbours and do not stand out.

#### 2.7.2 Enhancement of thin dark lines

Darkness alone also picks up blobs (microbleeds) and broad shading. To favour thin lines, Percival measures the local curvature of the intensity in each axial slice. With in-plane coordinates $(u,v)$ and the image smoothed at scale $\sigma$ ($G_\sigma*I$), the matrix of second derivatives (the Hessian) is

EQSTART${\displaystyle \bm H_\sigma(\bm x)=\sigma^2\begin{pmatrix}\partial_{uu}&\partial_{uv}\\ \partial_{uv}&\partial_{vv}\end{pmatrix}(G_\sigma*I)(\bm x),}$EQNUM(9)

with eigenvalues $\lambda_1\le\lambda_2$. The line response^20^ is

EQSTART${\displaystyle R(\bm x)=\max_{\sigma\in\Sigma}\ \max\left(\lambda_2(\bm H_\sigma(\bm x)),0\right),\qquad \Sigma=\{0.6,\,1.2,\,1.8\}\ \mathrm{mm}.}$EQNUM(10)

On images with large voxels the smoothing is never allowed to fall below half a voxel ($\sigma_{\mathrm{px}}=\max(0.5,\sigma_{\mathrm{mm}}/\sqrt{v_xv_y})$ for in-plane voxel sizes $v_x,v_y$).

*In plain words:* the two eigenvalues describe how sharply the intensity bends in the two directions. Across a dark line the intensity dips and rises again (strong bending, large $\lambda_2$); along the line it barely changes ($\lambda_1\approx0$). A round blob bends strongly in both directions, and flat tissue in neither, so $R$ is high mainly on line-like structures.

*Why three scales.* For a dark line of depth $D$ and half-width $w$, the response at the centre of the line can be worked out exactly: $\lambda_2(\sigma)=D\,w\,\sigma^2/(\sigma^2+w^2)^{3/2}$, which is largest when $\sigma=\sqrt2\,w$. The three scales therefore "tune in" to lines of half-width about 0.42, 0.85 and 1.27 mm, i.e. lines roughly 1, 2 and 2.5 mm wide. A cSS line 1 mm wide (half-width 0.5 mm) is best matched by $\sigma=\sqrt2\times0.5\approx0.71$ mm, close to the smallest scale. Because the scales are fixed in millimetres, the same physical widths are targeted on every scanner.

#### 2.7.3 Search band and hysteresis

cSS lies on the brain surface, so the search is limited to a band around it:

EQSTART${\displaystyle Z_s=B\cap\{-3.5\ \mathrm{mm}\le d_p\le4.0\ \mathrm{mm}\}\cap\neg W,\qquad
Z=Z_s\setminus\{\bm x\in B:\mathop{\mathrm{EDT}}(\bm x;\neg B)<3\ \mathrm{mm}\}.}$EQNUM(11)

*In plain words:* the band runs from 3.5 mm inside the pial surface to 4 mm out into the CSF, excludes white matter and deep grey matter, and excludes the outer 3 mm rim of the brain mask, where skull and air cause artefacts. Voxels of white matter within 4 mm of the band may still join a candidate, so that a lesion touching white matter is not cut in half.

Within the band, voxels must be both dark and line-like. Two thresholds are used, a strict one and a lenient one:

EQSTART${\displaystyle \mathcal S=Z\cap\{z<-2.5\}\cap\{R>P_{85}\},\qquad
\mathcal W=Z\cap\{z<-2.0\}\cap\{R>P_{80}\},}$EQNUM(12)

where $P_{85}$ and $P_{80}$ are the 85th and 80th percentiles of the line response within the band. A connected group of lenient ("weak") voxels is kept only if it contains at least one strict ("strong") voxel; groups are formed separately in each hemisphere.

*In plain words:* this "hysteresis" rule is like tracing a faint line on paper: you start from a point you are sure of and follow the line while it remains reasonably visible. A faint stretch of cSS is kept because it is attached to a convincing part; an isolated faint dark spot is discarded.

Neighbouring pieces closer than 3–4 mm (depending on slice spacing) are merged, merges that would create an object longer than 40 mm are undone, and fragments in the same cortical region within 5 mm are joined. Objects are removed if they are smaller than 25 mm$^3$, cover fewer than two slices or 2.4 mm through-plane, are not elongated (single pieces), or have no cortex nearby. Of the remaining rules of the cSS definition (Supplementary Table S3), only two remove objects: at least 50% of the core lying below the tentorium, and contact with the ventricles. All other rules only flag the candidate and move it down the list.

#### 2.7.4 Definition score

Each candidate receives a score that reflects how well it fits the radiological definition of cSS:

EQSTART${\displaystyle s_4=\sqrt{\max(\mathrm{depth},0)}\,\left(0.25+\mathrm{surf}\right)\left(0.25+\mathrm{sheet}\right)\left(0.5+\alpha\right)\left(1+\mathrm{tram}\right)\prod_k\pi_k.}$EQNUM(13)

The terms are:

-   $\mathrm{depth}$: the average darkness $-z$ of the candidate. The square root damps it, because veins are often darker than cSS and darkness alone should not dominate.
-   $\mathrm{surf}$: closeness to the brain surface (equation 14).
-   $\mathrm{sheet}$: how sheet-like the object is in three dimensions (0 = tube or blob, 1 = flat sheet).
-   $\alpha$: how well the sheet lies parallel to the surface (0 = perpendicular, 1 = parallel).
-   $\mathrm{tram}$: the fraction of probe lines, drawn along the surface normal, that find a matching dark line on the opposite bank of the sulcus with brighter CSF in between, i.e. a tram-track.
-   $\pi_k$: penalties of 0.5 near artefacts, 0.7 within 5 mm of the midline, 0.5 for a through-plane extent above 40 mm, and 0.3 below the tentorium.

When a term cannot be computed, a neutral value is used ($\mathrm{sheet}=\alpha=0.5$, $\mathrm{tram}=0$). The surface term is

EQSTART${\displaystyle \mathrm{surf}=\exp\!\left[-\left(\frac{\tilde d_p+0.5}{1.5}\right)^{2}\right],}$EQNUM(14)

where $\tilde d_p$ is the median signed pial distance of the candidate. It equals 1 for a candidate centred 0.5 mm below the surface, where cSS is expected; it falls to one half at 1.25 mm from that point (for example, 0.75 mm out in the CSF), and to about 0.06 at 2.5 mm from it (3 mm deep in the cortex, or 2 mm out in the CSF).

The constants 0.25, 0.5 and 1 added to each term mean that no single weak feature can bring the score to zero: a candidate that fails one part of the definition is ranked lower, not discarded.

*Example.* A cSS-like candidate with depth 4, centred at the expected depth ($\mathrm{surf}=1$), sheet-like ($\mathrm{sheet}=0.8$), parallel to the surface ($\alpha=0.9$), with a tram-track found in half the directions ($\mathrm{tram}=0.5$) and no penalties scores $s_4=2\times1.25\times1.05\times1.4\times1.5\approx5.5$. A darker vein (depth 6) running 2 mm out in the CSF ($\mathrm{surf}\approx0.06$), tube-like ($\mathrm{sheet}=0.3$), oblique ($\alpha=0.3$) and without a tram-track scores $s_4=2.45\times0.31\times0.55\times0.8\times1\approx0.34$. Although the vein is darker, the cSS-like candidate ranks about 16 times higher. The score $s_4$ is a ranking, not a probability; it is converted to a probability in Section 2.10.

![](/home/user/cSS/research/manuscript_v3_audit/figures/Figure2_pipeline_on_phantom.png){width=100%}

**Figure 2. Candidate generation on a synthetic image (0.5 mm pixels).** (a) Image with cSS lining both banks of a sulcus, a surface vein and a vein cross-section. (b) Signed pial distance. (c) Search band. (d) Darkness z-score. (e) Line response. (f) Hysteresis: strong (yellow) and weak (blue) voxels. (g) Candidates: both veins are proposed together with the cSS, which is why candidate characterization is needed. (h) Surface term of the definition score. (i) Detector-score recalibration for three slopes. Panels a–g use simplified two-dimensional versions of the equations; the phantom contains no patient data.

### 2.8 Candidate characterization (NOX)

NOX describes each candidate with numbers a radiologist would recognize and learns from labelled examples how much each number counts. Each candidate has 35 inputs: 29 image measurements in five groups (darkness, position relative to the surface, local shape, overall shape and size, and relation to veins; Supplementary Table S4) and six descriptors of the acquisition. Missing values are replaced by the training median, and each input is standardized ($\tilde{\bm\varphi}$: training mean subtracted, divided by training standard deviation), so that all inputs are on a comparable scale. The model is a logistic regression:

EQSTART${\displaystyle \ell_N(c)=\mathop{\mathrm{logit}}P(y=1\mid c)=\beta_0+\bm\beta^{\top}\tilde{\bm\varphi}(c),\qquad\tilde{\bm\varphi}=(\bm\varphi_{\mathrm{imp}}-\bm m)\oslash\bm s .}$EQNUM(15)

*In plain words:* the log-odds that a candidate is cSS is a weighted sum of its standardized measurements. A positive weight $\beta_j$ means that a higher value of measurement $j$ makes cSS more likely. For example, if the only non-zero weight were 0.8 for "parallel to the surface", a candidate one standard deviation above average on that measurement would have its odds multiplied by $e^{0.8}\approx2.2$.

The weights are chosen to maximize

EQSTART${\displaystyle \mathcal L(\bm\theta)=\sum_i w_i\left[y_i\eta_i-\log(1+e^{\eta_i})\right]-\frac\lambda2\lVert\bm\beta\rVert^2,\qquad \eta_i=\bm a_i^{\top}\bm\theta,\ \bm\theta=(\beta_0,\bm\beta).}$EQNUM(16)

The first part rewards weights that give high probability to true cSS ($y_i=1$) and low probability to other candidates ($y_i=0$). The second part, the penalty, discourages large weights; with 35 correlated inputs this prevents the model from over-fitting the training data. Each training candidate has a weight $w_i$ made of three parts:

-   *Class balance*, $0.5/\pi$ for cSS and $0.5/(1-\pi)$ for other candidates, where $\pi$ is the proportion of cSS. If 10% of candidates are cSS, each cSS candidate counts $0.5/0.1=5$ times and each other candidate $0.5/0.9\approx0.56$ times, so that both groups contribute equally.
-   *Patient cap*, $\min(1,20/n_g)$ for a patient with $n_g$ candidates, so that no single patient dominates. A patient with 100 candidates has each one counted 0.2 times, i.e. 20 in total.
-   *Sampling correction* $\omega_i$, the inverse probability that the candidate was selected for labelling.

With a positive penalty and enough varied training data containing both classes, this objective has exactly one best solution, so the result does not depend on where the fitting starts. It is found by Newton's method (iteratively reweighted least squares):

EQSTART${\displaystyle (\bm A^\top\bm V\bm A+\bm P)\,\bm\delta=\bm A^\top\left(\bm w\odot(\bm y-\bm\mu)\right)-\bm P\bm\theta,\qquad \bm\theta\leftarrow\bm\theta+t\,\bm\delta,}$EQNUM(17)

where each step $\bm\delta$ moves the weights towards the best solution, and the step length $t$ is halved whenever a full step would make the fit worse.

The strength of the penalty $\lambda$ is chosen by cross-validation, keeping all candidates of a patient in the same fold:

EQSTART${\displaystyle \lambda^\star=\arg\min_{\lambda\in\Lambda}\ \frac15\sum_{f=1}^{5}\frac{-\sum_{i\in f}w_i\left[y_i\log\hat p_i^{(-f)}+(1-y_i)\log(1-\hat p_i^{(-f)})\right]}{\sum_{i\in f}w_i}.}$EQNUM(18)

*In plain words:* the training patients are split into five groups. For each penalty value on a logarithmic grid between 0.01 and 1000, the model is fitted on four groups and tested on the fifth, in turn; the penalty that predicts the held-out patients best (lowest log loss) is kept, and the model is refitted on all training patients. Because many inputs are related by construction, the individual weights are not interpreted as independent effects.

### 2.9 Image analysis (LUMOS)

*Status: implemented, trained and evaluated by cross-validation; not an input to the Percival Score in the current configuration (frozen-v1) until it passes a paired re-admission test. The software also contains a three-channel variant (1,425 parameters).*


LUMOS looks at the image around each candidate directly, rather than at pre-defined measurements, and can therefore learn patterns that are hard to describe in words.

*The image patch.* For each candidate, a small image patch is resampled at 0.5 mm in a frame attached to the brain surface: $u$ runs along the candidate, $n$ points out of the brain (equation 5), and $v$ completes the frame. Intensities are converted into local $z$-scores (as in Section 2.7.1, limited to $-8$ to $+4$). The patch covers $24.5\times8.5$ mm on the $(u,n)$ plane and has seven channels: the darkest and mean $z$ across a 3 mm slab; the darkest $z$ in the perpendicular plane; the proportions of cortex, CSF and white matter; and the signed distance to the surface. The input is thus $\bm P(c)\in\mathbb{R}^{7\times49\times17}$.

*Why this frame matters.* Because the patch is aligned to the surface, cSS always appears as a horizontal band at the same height in the patch, just inside the surface, whatever its orientation in the scanner. A vein in the CSF appears higher up, and a vein crossing the cortex appears as a vertical streak. The network only has to learn these positions once.

*The network.* LUMOS is a deliberately small convolutional neural network:

EQSTART${\displaystyle \bm A^{(1)}=\mathop{\mathrm{ReLU}}\left(\bm W^{(1)}*\bm P+\bm b^{(1)}\right),\quad
\bm Q=\mathrm{maxpool}_{2\times2}\left(\bm A^{(1)}\right),\quad
\bm A^{(2)}=\mathop{\mathrm{ReLU}}\left(\bm W^{(2)}*\bm Q+\bm b^{(2)}\right).}$EQNUM(19)

*In plain words:* the first layer slides 8 small $3\times3$ filters over the patch, each detecting a simple local pattern such as an edge or a dark spot; $\mathrm{ReLU}$ keeps only positive responses. Max-pooling halves the resolution by keeping the strongest response in each $2\times2$ block. The second layer combines these into 16 more complex patterns, each covering $4\times4$ mm of the patch. For each of the 16 patterns, the average and the maximum over the patch are taken (32 numbers), and a weighted sum of these gives the output log-odds $f(\bm P)$. Taking the maximum lets the network respond to the most cSS-like 4 mm region anywhere in the patch. The whole network has 1,713 adjustable numbers ($7\times9\times8+8=512$ in the first layer, $8\times9\times16+16=1{,}168$ in the second and $33$ in the output), far fewer than typical imaging networks, which limits over-fitting.

*Training.* The network is trained to minimize

EQSTART${\displaystyle \mathcal J=-\frac{\sum_i w_i\left[y_i\log p_i+(1-y_i)\log(1-p_i)\right]}{\sum_iw_i}+\frac{\lambda}{2}\sum\lVert\bm W\rVert^2,\qquad p_i=\sigma(f(\bm P_i)),\ \lambda=10^{-4}.}$EQNUM(20)

This is the same idea as equation 16: penalize confident wrong answers, weight the two classes equally, and keep the filter weights small. Training uses the Adam optimizer (learning rate $3\times10^{-3}$, batches of 64 patches, at most 40 passes through the data) and stops early when performance on 20% of the training *patients*, held aside, has not improved for six passes. During training, patches are randomly flipped, rotated by up to $15^\circ$, made slightly brighter or darker, and blurred to imitate coarser scanners, so that the network does not rely on these incidental differences.

*Averaging.* Three networks are trained from different random starting points. Each looks at the patch and at its mirror image along $u$, and the six outputs are averaged:

EQSTART${\displaystyle \ell_L(c)=\frac1{2K}\sum_{k=1}^{K}\left[f_k\left(\bm P(c)\right)+f_k\left(\bm P^{\leftrightarrow u}(c)\right)\right],\qquad K=3.}$EQNUM(21)

Averaging several opinions is more stable than relying on one, and the spread of the six outputs is recorded as a measure of uncertainty.

### 2.10 Integration and Percival Score

The final step combines the three opinions into one calibrated probability.

*Honest training inputs.* A component evaluated on its own training data looks better than it really is. The combining model must therefore learn from component outputs on patients that the component did *not* see during training. For training candidate $i$:

EQSTART${\displaystyle \hat\ell_i=\frac15\sum_{r=1}^{5}h^{(-f_r(i))}(x_i),}$EQNUM(22)

where $h^{(-f)}$ is the component trained without the fold containing patient $i$, and the result is averaged over five different random splits into folds^21^. This is known as stacking. For new examinations, each component is retrained on all training data.

*Putting the detector score on the log-odds scale.* The ALBUS score $s_4$ is a ranking rather than a log-odds, so it is transformed:

EQSTART${\displaystyle g(s_4)=\alpha+\beta\log(s_4+0.05),\qquad\beta\ge10^{-3}.}$EQNUM(23)

The logarithm compresses large scores (going from 1 to 10 counts as much as going from 0.1 to 1), and the constraint $\beta>0$ guarantees that a higher ALBUS score always means higher log-odds. The small constant 0.05 avoids the logarithm of zero.

*Combining.* The combining model is a penalized logistic regression, fitted as in equations 15–S18, applied to seven inputs:

EQSTART${\displaystyle \bm x=\left[\,g(s_4),\ \ell_N,\ \ell_L,\ \delta_N,\ \delta_L,\ \mathop{\mathrm{SD}}(\bm\ell),\ \max\bm\ell-\min\bm\ell\,\right].}$EQNUM(24)

In the current configuration LUMOS is not admitted, so $\ell_L$ and $\delta_L$ are absent. The inputs are the available opinions; two indicators $\delta_N,\delta_L$ that equal 1 when NOX or LUMOS could not produce an output; and two measures of how much the available opinions disagree (their standard deviation and range). When a component is missing, its opinion is not replaced by a guessed value: it is left out, and the model uses the learned effect of "this information is missing" instead. Strong disagreement between components can thus lower confidence even when one component is very positive.

*Calibration.* A probability is useful only if it is honest: among candidates given 70%, about 70% should be cSS. With $u=m(\bm x)$ the combining model's output, a common slope $b$ is estimated across the cross-validation folds:

EQSTART${\displaystyle (\hat b,\{\hat a_f\})=\arg\max\ \sum_f\sum_{i\in f}\left[y_i(a_f+bu_i)-\log\left(1+e^{a_f+bu_i}\right)\right]-\frac12b^2,\qquad b\ge10^{-3}.}$EQNUM(25)

The intercept $a$ is then refitted with the slope fixed, and the final probability is $S=\sigma(a+\hat b\,u)$; the Percival Score displayed to the reader is $100\,S$. *In plain words:* if the combining model is over-confident, the slope $b$ is below 1 and pulls the probabilities towards the middle; if it is under-confident, $b$ is above 1 and spreads them out.

*Review thresholds.* For reading, candidates are sorted into three groups using two cut-offs. The lower cut-off $t_{\mathrm{lo}}$ is set so that at least 95% of cSS candidates lie above it; the upper cut-off $t_{\mathrm{hi}}$ so that at least 90% of non-cSS candidates lie below it. To allow for sampling variation, both are re-estimated on 200 bootstrap resamples of the training patients, and the more cautious value is kept:

EQSTART${\displaystyle t_{\mathrm{lo}}=\min\left(\hat t^{\mathrm{lo}},\,P_{10}\{t^{\mathrm{lo}}_b\}\right),\qquad
t_{\mathrm{hi}}=\max\left(\hat t^{\mathrm{hi}},\,P_{90}\{t^{\mathrm{hi}}_b\}\right).}$EQNUM(26)

*In plain words:* the lower cut-off is moved down (to the 10th percentile of the bootstrap values) if the data suggest it might otherwise miss cases, and the upper cut-off is moved up (to the 90th percentile) if it might otherwise include too many non-cases. Candidates below $t_{\mathrm{lo}}$ are unlikely, those above $t_{\mathrm{hi}}$ likely, and those in between are flagged for careful review.

A candidate with no learned evidence receives no score (status "insufficient evidence"), and a candidate in an examination of insufficient image quality is marked for expert review. Spread across a 20-member patient-bootstrap ensemble of the combining model is reported as uncertainty.

### 2.11 Properties of the score

The equations above have four consequences that matter when interpreting the output.

*A missed candidate cannot be recovered.* Percival only scores objects that ALBUS has proposed. If ALBUS does not propose a lesion, no later step can find it, whatever the threshold or model. The proportion of true lesions found at any threshold can therefore never exceed the proportion found by ALBUS. This is why candidate generation (sensitivity of the proposal stage) and ranking (quality of the order) must be evaluated separately.

*Higher detector scores usually mean higher probabilities.* Each link in the chain from $s_4$ to $S$ is increasing: $g$ because $\beta>0$, the calibration because $b>0$, and the logistic function always. The combining model $m$ is increasing in the detector input only if its fitted weights make it so. Because the disagreement terms also depend on the detector score, this is not guaranteed in advance; it must be checked and reported for each fitted model.

*Missing information is handled openly.* When NOX or LUMOS cannot produce an output, the effect on $S$ is the learned weight of the corresponding indicator, not an invented negative opinion.

*What the score means.* $S$ is intended to approximate the probability that one proposed object is cSS; its calibration has so far been assessed only in development data. It is not a diagnosis for the whole examination and not a grade of focal versus disseminated cSS; examination summaries such as the highest $S$ are orderings for the reader. Darkness and apparent size depend on field strength, echo time and voxel size (equations 1 and 8). These dependencies are given to NOX through the scanner descriptors but remain a possible source of differences between scanners.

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
