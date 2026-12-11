# A modular computational framework for candidate detection, quantitative characterization and prioritization of cortical superficial siderosis on susceptibility-sensitive MRI: development methodology

*Provisional title. Draft of the Introduction and Materials and Methods only. The Results, Discussion, Abstract and Conclusion are deliberately not written.*

Draft status: written 2026-12-11 against repository commit 43f4578 (branch `claude/inspiring-rubin-bcw8ef`); detector file SHA-256 prefix 7077663dffb1. Percival is under active development, and the configuration described here is the development configuration current at that commit. It is not a frozen or released clinical tool.

Items that need author input are marked **[AUTHOR CONFIRMATION REQUIRED: …]**.

---

## Introduction

**What cSS is and why it matters.** Superficial siderosis is the deposition of hemosiderin, a blood-breakdown product, in the superficial layers of the central nervous system after bleeding into the subarachnoid space, whether that bleeding is chronic, recurrent or single.<sup>1</sup> Cortical superficial siderosis (cSS) is a distinct pattern of this deposition that is restricted to cortical sulci over the convexities of the cerebral hemispheres and spares the brainstem, cerebellum and spinal cord.<sup>2</sup> It is thought to be the residue of previous, often clinically silent, bleeding from fragile superficial cortical or leptomeningeal vessels, of which acute convexity subarachnoid haemorrhage is one recognized manifestation.<sup>2</sup> cSS has several possible causes, but it has emerged as a key haemorrhagic marker of cerebral amyloid angiopathy (CAA).<sup>2</sup>

- In a histopathologically confirmed series, superficial siderosis was found on T2\*-weighted MRI in 60.5 % of patients with CAA and in none of the controls with non-CAA intracerebral haemorrhage.<sup>3</sup>
- cSS is a component of the Boston criteria version 2.0 for CAA.<sup>4</sup>
- In symptomatic CAA, cSS has been associated with transient focal neurological episodes,<sup>2</sup> and with a higher risk of future intracerebral haemorrhage. In a pooled analysis of 1,239 patients the adjusted hazard ratio was 2.14, and the incidence rose further when cSS was disseminated rather than focal.<sup>5</sup>
- In community-dwelling older adults, cSS is uncommon but present (26 of 6,049 participants in pooled population cohorts).<sup>6</sup>

Accurate recognition and description of cSS therefore bear on CAA diagnosis, on estimates of bleeding risk and on research into small vessel disease. Consensus standards treat it as a distinct imaging marker with its own definition and rating conventions.<sup>7,8</sup>

**How cSS appears on MRI, and why it is hard to read.** cSS is seen on blood-sensitive sequences, T2\*-weighted gradient-recalled echo (T2\*-GRE) and susceptibility-weighted imaging (SWI), as curvilinear hypointensity that follows the cortical surface. When both banks of a sulcus are involved, it often has a bilinear, "track-like" appearance.<sup>2</sup> The signal loss arises because paramagnetic hemosiderin perturbs the local magnetic field and accelerates transverse signal decay. SWI accentuates this contrast by combining magnitude and phase information.<sup>9</sup>

Several features of the imaging make cSS difficult to detect and characterize reproducibly:

- **Acquisition dependence.** The conspicuity of susceptibility lesions depends on sequence type, section thickness and field strength. For cerebral microbleeds, thin-section SWI identified roughly three times as many lesions as conventional thick-section GRE.<sup>10</sup> The apparent size of a susceptibility lesion is also partly an acquisition-dependent "blooming" effect, not a fixed tissue property.<sup>11</sup>
- **Thin, variable deposits.** cSS deposits are thin, follow the folded cortex and vary from a single sulcus to many, so a visible line may span only a few voxels or slices on clinical protocols.
- **Mimics.** On the same images, cortical and sulcal veins, susceptibility artefacts at air–bone interfaces, vascular flow voids and haemorrhage of other types can resemble cSS.<sup>2,7,11</sup>
- **Change over time.** Because cSS can evolve over time,<sup>12,13</sup> a reproducible description of its extent is of interest, not only its presence.

**Current assessment and its limits.** cSS is assessed visually and graded categorically. The commonly used multifocality scale classifies each hemisphere as having no cSS, focal cSS (three or fewer sulci) or disseminated cSS (more than three sulci), which yields a total score.<sup>2</sup> Analogous structured rating instruments exist for cerebral microbleeds.<sup>14</sup>

Such categorical scales are practical, but they compress lesion burden into a few classes and saturate in severe disease. Quantitative measurement has therefore been proposed: a semi-automated method for segmenting cSS showed high inter- and intra-observer reproducibility in 20 patients with CAA, and revealed a wide spread of burden within the highest multifocality category.<sup>15</sup>

Automated detection is far more developed for cerebral microbleeds. Convolutional neural networks and segmentation-based detectors trained on SWI have been described,<sup>16,17</sup> and commercial assistive software for amyloid-related imaging abnormalities includes detection of the haemosiderin-related category (microhaemorrhage and superficial siderosis).<sup>18</sup>

A focused PubMed search performed for this draft (December 2026; search terms in Supplementary Methods S9) identified the semi-automated and assistive methods cited above. That search was not systematic, and no statement about the existence or absence of other automated cSS methods is made here. [AUTHOR CONFIRMATION REQUIRED: a systematic search, including conference proceedings and the engineering literature, before any priority claim is made.]

Two methodological needs motivate this work:

1. a computational pipeline in which cSS candidates are proposed, measured and ranked in separately inspectable steps;
2. an evaluation design that can tell lesions the method never proposed apart from lesions it proposed but ranked or filtered poorly.

**Why the problem should be divided into separate tasks.** A computer-assisted approach to cSS contains several logically distinct tasks:

1. **Candidate generation:** proposing image regions that might represent cSS.
2. **Candidate characterization:** measuring each region's intensity, position relative to the cortical surface, shape and vascular context.
3. **Image-based analysis:** where implemented, learning visual patterns directly from image patches.
4. **Integration and prioritization:** combining this evidence into an ordering of candidates for review.
5. **Expert evaluation:** in which a reader accepts, rejects or adds findings.

These tasks fail in different ways and must be evaluated with different units and denominators. The most consequential distinction is between generation and ranking. **A model that classifies or ranks candidates can only act on the candidates it is given: a lesion that the generation stage never proposed cannot be recovered by any downstream model, however accurate.** Candidate-level discrimination statistics, such as the area under the receiver operating characteristic curve (AUROC) computed over generated candidates, are therefore conditional on generation and cannot by themselves describe lesion-level sensitivity. A design that keeps these stages separate makes it possible to attribute each missed lesion to the stage at which it was lost, and to target methodological improvement accordingly.

**The Percival framework.** We developed Percival, a modular research framework that implements this separation for cSS on SWI and T2\*-GRE. Its internal component names are used below only as labels for formally defined methods:

- **Candidate generation (ALBUS)** is a deterministic, rule-based detector. It identifies thin, dark, ridge-like structures in a band around the pial surface defined from co-registered anatomical labels, and applies explicit anatomical and morphological rules.
- **Candidate characterization (NOX)** computes a set of quantitative measurements for each candidate and fits a penalized logistic regression to them.
- **Image-based analysis (LUMOS)** consists of small convolutional networks operating on surface-aligned image patches. LUMOS is implemented and has been evaluated experimentally, but **it is disabled in the integration configuration described here** and contributes nothing to the candidate score.
- **Integration (Percival)** combines out-of-fold component outputs in a stacked logistic model, followed by a candidate-level calibration step.

Two further software elements support the research workflow but perform no image analysis:

- *Pensieve*, a store of examination, candidate, review and provenance records;
- an exploratory feature-development facility (*Shadow*), which contributes to no model described here.

**Objective.** The objective of this study was to develop a modular computational framework for generating, quantitatively characterizing and prioritizing candidate cortical superficial siderosis findings on clinical susceptibility-sensitive brain MRI. A second objective was to establish a reproducible, expert-referenced evaluation methodology that assesses candidate generation and candidate prioritization separately: generation against lesions marked by a reader who had no access to the software output, and prioritization against a reader's classifications of the generated candidates.

The study is a single-centre development study. It is not designed to establish diagnostic accuracy, clinical benefit or generalizability to other settings.

---
## Materials and Methods

Throughout, *examination* means one MRI study; *patient* means one person, who may have more than one examination; *lesion* means a cSS deposit identified by a reader; and *candidate* means a connected image object proposed by the software. These four units are never interchanged in this work.

**Status of components.** The Methods describe components with different maturity. Each is labelled as follows:

| Component | Status at the described commit | Contributes to the candidate score described here? |
|---|---|---|
| Preprocessing and quality control | implemented, in use | yes (inputs) |
| ALBUS candidate generation, app-default switches | implemented, in use; development configuration, not frozen | yes |
| ALBUS mimic layer (`CSS_USE_MIMIC`), confidence exclusion (E30), soft generation gates | implemented, disabled | no |
| NOX characterization model | implemented, in use (development training, not final) | yes |
| LUMOS image networks | implemented, evaluated experimentally, disabled in `frozen-v1` | no |
| Percival integration, recipe `frozen-v1` | implemented, in use | yes |
| Experimental combiners (`final_l` L6 and related comparisons) | experimental; single-level stacking (see *Known leakage pathways*) | no |
| Fully nested evaluation (`nested.py`) | implemented, not yet run | no |
| Shadow feature facility | implemented, disabled | no |
| Privacy-preserving identity verification (Supplement S8) | planned | no |
| Independent held-out test cohort | planned; does not exist | — |

### Study design and setting

This is a retrospective, single-centre methodological development study of clinical brain MRI examinations, assembled in one research project for the development of computer-assisted cSS assessment.

[AUTHOR CONFIRMATION REQUIRED: the following are not recorded in the repository and must be provided:
- the institution and department (project documentation names Mayo Clinic, Jacksonville, as the setting — please confirm);
- the study period and the dates of the examinations;
- the clinical source population and referral indications;
- the criteria by which examinations were selected for the project;
- age and sex distribution and CAA diagnostic status (for example, Boston criteria v2.0 category);
- the number of scanners.]

**Development dataset.** At the repository commit described here, the development dataset comprised 117 examinations with a completed candidate review.

- A read-only recovery audit resolved 99 of these examinations one-to-one to pseudonymized patient keys. In this audit no patient had more than one examination.
- The patient key of the remaining 18 examinations is held only in an access-controlled identity store and was not accessed for this work.
- The model-evaluation software groups examinations by the application's own pseudonymous patient registry. That registry assigns the 116 examinations used in model evaluation to 106 patient identifiers.
- The two identity sources therefore disagree for at least 10 examinations. This discrepancy is unresolved (see *Validation*).

One examination (Study-020) was excluded from all model development and evaluation by a data-owner decision recorded on 2026-12-07. Its SWI matrix (1,072 × 1,272 × 120 at 0.17 mm in-plane; about 164 million voxels) made each detector run take about 25 minutes and 7 GB of memory. It was excluded for processing reasons, not for clinical or image-content reasons.

The dataset is not frozen. Examinations, reader labels and model configurations continue to be added and revised as development proceeds. Every analysis is tied to a code commit and to content-hashed dataset and fold manifests (see *Software and reproducibility*).

**Inclusion and exclusion criteria.**
- *Required for processing:* a susceptibility-sensitive magnitude series (processed SWI or T2\*-GRE magnitude). Minimum-intensity projections and phase series are explicitly not accepted as detector input.
- *Excluded from evaluation:* examinations that failed the registration-quality gate on the T1-assisted route (detector exit status 5, described below), and Study-020 (above).
- [AUTHOR CONFIRMATION REQUIRED: any clinical exclusion criteria, for example acute haemorrhage, prior neurosurgery or motion beyond a defined degree.]

### Ethics and data governance

[AUTHOR CONFIRMATION REQUIRED: the approving institutional review board and its reference number; whether informed consent was waived and on what basis; the applicable data-protection framework.]

**Identifiers.**
- Examinations are referred to throughout by study codes (Study-001 to Study-126).
- Patient identity within the research software is represented by salted hashes of pseudonymous identifiers. The mapping to clinical identity is kept in an encrypted identity store (AES-256-GCM, `cryptography` library) that is separate from the analysis data.
- No names, medical record numbers, accession numbers or dates of birth are used in analysis outputs.

**Processing location.**
- All image processing and model fitting were performed locally on a single workstation. No MRI data or patient information were sent to external or cloud services.
- Analysis outputs committed to the code repository contain study codes, counts and derived measurements only. MRI-derived intermediate files created during evaluation runs are deleted after the run.

### MRI data

**Sequences.** Detection operates on one susceptibility-sensitive series per examination: either processed SWI or a T2\*-weighted GRE magnitude image. When available, a three-dimensional T1-weighted image is used for anatomical labelling, and a FLAIR image may be used in one optional check (see *Rank score*).

**Recorded acquisition parameters.** The following are read from the DICOM-derived image headers and sidecar files and stored per examination (`review/<ID>_qc.json`):
- sequence type (SWI or other T2\*-weighted);
- echo time (TE);
- repetition time;
- field strength;
- manufacturer;
- voxel dimensions;
- slice thickness.

Missing TE or field strength is recorded as missing, not imputed at this stage.

**Protocol groups.** Among the candidates used in model development, examinations fell into the following protocol groups:
- 3 T;
- 1.5 T with 3 mm sections;
- 3 T with 3 mm sections;
- 1.5 T with thinner sections.

[AUTHOR CONFIRMATION REQUIRED: per-examination distributions of TE, in-plane resolution and slice thickness; SWI versus T2\*-GRE counts; scanner manufacturers and models. These can be exported from the per-examination QC records without identifiers.]

**Format and orientation.**
- DICOM series are converted to NIfTI by FreeSurfer `mri_convert` (series selection and decoding via the project's cohort import tool, using pydicom and DCMTK for compressed transfer syntaxes).
- The susceptibility image is analysed **on its native acquisition grid**. It is never resampled before detection; all other inputs are brought onto that grid.
- The detector requires an axial array orientation and stops (exit status 2) for non-axial arrays unless explicitly overridden.
- Image obliquity greater than 20° lowers the examination's quality status.

[AUTHOR CONFIRMATION REQUIRED: the DICOM-to-NIfTI converter and version used for the existing dataset (`mri_convert` or dcm2niix); project notes mention both.]

### Image preprocessing

Each operation below is listed with its purpose, its implementation, whether it is mandatory or conditional, and which later step uses its output.

1. **Skull stripping and brain mask** (mandatory).
   - *Purpose:* restrict analysis to the intracranial compartment.
   - *T1-assisted route:* the susceptibility image is imported whole-head, registered, and masked with the T1-derived brain labels dilated by 5 mm, so that subarachnoid CSF is retained.
   - *Susceptibility-only route:* SynthStrip is used.
   - *Output:* the brain mask *B*, used by every later step.

2. **Anatomical labelling** (mandatory; one of two routes).
   - *T1-assisted route:*
     - the T1 image is segmented with SynthSeg (`--parc --robust`), a contrast-agnostic deep-learning segmentation that provides subcortical and Desikan–Killiany cortical labels.<sup>19</sup> Alternatively, full FreeSurfer `recon-all` is used,<sup>20</sup> which additionally provides Destrieux sulcal labels;<sup>21</sup>
     - the susceptibility image is registered rigidly to the T1 image: by default `mri_coreg` (6 degrees of freedom, mutual information); `bbregister` (boundary-based) when `recon-all` surfaces exist; or `mri_synthmorph` (rigid) as an option.
   - *Susceptibility-only route:* SynthSeg is run directly on the susceptibility image.
   - *Resampling:* labels are resampled to the susceptibility grid with nearest-neighbour interpolation and restricted to the filled susceptibility-image support (`align_seg.py`).
   - *Use:* the labels *L* define cortex, white matter (WM), deep nuclei, CSF, ventricles and infratentorial structures for the search zone, the rules and the features.
   - [AUTHOR CONFIRMATION REQUIRED: the number of examinations on each route at the analysis commit. Earlier project records give 94 T1-assisted and 23 susceptibility-only examinations of 117.]

3. **Registration and label-alignment quality control** (mandatory on the T1-assisted route).
   - The quality-control module estimates the residual offset between the label-derived pial boundary and the intensity edge of the susceptibility image, using an iterative robust rigid fit (outliers beyond 1.5 mm removed). It records the shift, bias and scatter, and also the registration cost where available.
   - An estimated shift or bias greater than 1.5 mm sets the examination status to "low confidence".
   - A failed registration gate stops the detector (exit status 5) before any candidate list is written.
   - *Purpose:* label misregistration displaces the cortical search band (see below), so it can cause missed lesions and false candidates.

4. **Tissue, cortex and white-matter masks** (mandatory).
   - Tissue: *T* = fill_holes(*B* ∩ {*L* > 0} ∩ ¬CSF).
   - Cortex: *C*<sub>x</sub> = cortical labels (codes ≥ 1000, plus the generic cortex labels 3 and 42).
   - *W*: WM and deep-nucleus labels.
   - CSF: brain-mask voxels outside tissue.

5. **Signed distance to the pial surface** (mandatory).
   - *d*<sub>p</sub>(**x**) = EDT(**x**; *T*) − EDT(**x**; ¬*T*), in millimetres, using the anisotropic voxel spacing. EDT is the Euclidean distance transform. *d*<sub>p</sub> is negative in tissue and positive in CSF.
   - The outward surface normal is **n** = ∇(*G*<sub>1 mm</sub> ∗ *d*<sub>p</sub>)/‖·‖, where *G*<sub>1 mm</sub> is a Gaussian filter of 1 mm standard deviation.
   - *Use:* the search zone, the surface features and the patch frames.

6. **Intensity normalization** (mandatory; described with ALBUS below).
   - No global intensity standardization or bias-field correction is applied to the image. Instead, darkness is expressed as a robust z-score relative to the local cortex.

---
### Candidate generation (ALBUS)

**Overview and configuration.** ALBUS is implemented in `scripts/detect_css.py` (ruleset v4.18/v4.19; file SHA-256 prefix 7077663dffb1). It is deterministic and contains **no fitted parameters**: every constant below is fixed in the code, and was chosen by the developers during iterative development on phantoms and on the development examinations. The constants have not been optimized against a held-out set.

Results depend on several run-time switches. The configuration described here is the application's default at the stated commit (`app/css_app.py`):

| Switch | Setting |
|---|---|
| V53 | on |
| ZONE2 | on |
| E12_INPUTS | on |
| SOFT_RULES and SOFT_RULES_ORDER | on |
| ZONE_WM_MM | 4 |
| SOFT_E1_CORE | on |
| Confidence-based exclusion (CONF/E30) | off |
| Soft generation gates | off |

**Detector version described, and the historical configuration.** Two commits appear in the project records:
- *43f4578* is the repository commit at which this draft was written. The detector file at this commit (SHA-256 prefix 7077663dffb1) was last changed in commit 71c4b16 (merge of development stage P2.1). This file, run with the app-default switches above, is the implementation described in this section.
- *d631e66* is a merge commit of the production branch, recorded as carrying the detector file pinned as c2add886. That file was run without the 4 mm generation tolerance and without the soft E1 core (CONF off, E12_INPUTS, SOFT_RULES and SOFT_RULES_ORDER on). It produced the candidate lists used in an earlier free-read analysis. **Commit d631e66 is not present in the repository copy examined, so that implementation cannot be inspected or rebuilt here.** That the current file reproduces c2add886 when the newer switches are off rests on a recorded byte-identity report and has not been re-verified for this draft.
- *Recommendation for the primary analysis:* the current detector (7077663dffb1, app-default switches) should be the primary version, because it is present, inspectable and rebuildable, and detection analyses should be recomputed on it. The d631e66/c2add886 configuration should be reported only as historical, and only if that commit is recovered.

**Version history.** Earlier configurations differ:
- The candidate lists originally reviewed by the reader were produced by an earlier production configuration, in which confidence exclusion was on and all rules removed objects.
- A historical development configuration ("P1") lacked the 4 mm white-matter generation tolerance and the soft E1 core.

The method remains under development, and the configuration that will be evaluated in the final study is to be fixed before that evaluation. [AUTHOR CONFIRMATION REQUIRED: which detector configuration and commit will be designated for the primary evaluation.]

**Darkness normalization.** cSS is hypointense relative to adjacent cortex, but absolute SWI intensities are not comparable between scanners or across the field of view. Darkness is therefore measured relative to a local cortical reference, in four steps:

1. Bright outliers are clipped: *I*<sub>c</sub> = min(*I*, *P*<sub>99.5</sub>(*I* | *B*)).
2. Over cortical voxels with signal, c = {*I*<sub>c</sub>(**x**) : **x** ∈ *C*<sub>x</sub>, *I*(**x**) > 0}, a global robust centre and scale are computed:

   *μ* = median(c), *s* = 1.4826 · median|c − *μ*| + 10<sup>−6</sup>  (1)

3. A local reference is computed by normalized Gaussian convolution over a reference mask *R*, with *G* a Gaussian of 10 mm standard deviation (anisotropic in voxel units):

   ref(**x**) = [*G* ∗ (*I*<sub>c</sub> · 𝟙<sub>*R*</sub>)](**x**) / [*G* ∗ 𝟙<sub>*R*</sub>](**x**)  if the denominator exceeds 0.05, otherwise *μ*  (2)

4. The darkness z-score is computed in two passes:

   *z*(**x**) = (*I*<sub>c</sub>(**x**) − ref<sub>2</sub>(**x**)) / *s*  (3)

   - In the first pass, *R* = *C*<sub>x</sub> (minus a 4 mm margin around any reader-drawn intracerebral haemorrhage), giving *z*<sub>1</sub>.
   - In the second pass, *R* = *C*<sub>x</sub> ∩ {*z*<sub>1</sub> > −2}.
   - The second pass removes markedly dark cortex, including extensive cSS itself, from its own reference, which would otherwise make lesions appear less dark.

The scale *s* is global and only the centre is local; *z* is dimensionless (robust standard-deviation units). Sources: `detect_css.py`, lines 327–330 and the following reference computation.

**Search zone.**
- *Pial shell:* *Z*<sub>s</sub> = *B* ∩ {−3.5 mm ≤ *d*<sub>p</sub> ≤ +4.0 mm} ∩ ¬*W*, extended at the brain-mask edge.
- *Rim exclusion:* a 3 mm rim at the brain-mask boundary, where air–bone susceptibility artefacts dominate, is removed: *Z* = *Z*<sub>s</sub> ∖ {**x** ∈ *B* : EDT(**x**; ¬*B*) < 3 mm}.
- *Generation zone:* in the configuration described here, white-matter or deep-nucleus voxels within 4 mm of *Z* are also admitted:

  *Z*<sub>g</sub> = *Z* ∪ (*B* ∩ ¬rim ∩ *W* ∩ {EDT(**x**; *Z*) ≤ 4 mm})  (4)

  This allows lesions to be generated whose labels fall slightly on the WM side of the label boundary (`detect_css.py`, lines 395–397).
- *Consequence:* a deposit lying outside *Z*<sub>g</sub> cannot be generated.

**Ridge enhancement.**
- Thin dark lines are enhanced slice by slice with the two-dimensional multiscale Sato line filter<sup>22</sup> as implemented in scikit-image (`sato`, `black_ridges=True`).
- Scales are fixed in millimetres, *σ* ∈ {0.6, 1.2, 1.8} mm, and converted to in-plane pixels as *σ*<sub>px</sub> = max(0.5, *σ*<sub>mm</sub> / √(*v*<sub>x</sub>*v*<sub>y</sub>)), where *v*<sub>x</sub> and *v*<sub>y</sub> are the in-plane voxel sizes.
- The filter is applied in two dimensions because most examinations have through-plane spacing several times the in-plane spacing.
- The response *R* is unitless.
- [AUTHOR CONFIRMATION REQUIRED: the scikit-image version used for the analysed runs, which is recorded in each examination's manifest. The exact eigenvalue combination of the Sato filter is that of the installed version.]

**Seeds and hysteresis.** Percentile thresholds of the ridge response are taken over the pial shell:

*r*<sub>hi</sub> = *P*<sub>85</sub>(*R* | *Z*<sub>s</sub>), *r*<sub>lo</sub> = *P*<sub>80</sub>(*R* | *Z*<sub>s</sub>)  (5)

Two voxel sets are defined:

Strong = *Z*<sub>g</sub> ∩ {*z* < −2.5} ∩ {*R* > *r*<sub>hi</sub>}; Weak = *Z*<sub>g</sub> ∩ {*z* < −2.0} ∩ {*R* > *r*<sub>lo</sub>}  (6)

- Voxels are assigned to the left or right hemisphere by the nearer hemisphere label.
- Within each hemisphere, Weak is labelled into 26-connected components, and a component is retained only if it contains at least one Strong voxel (hysteresis).
- The darkness thresholds (−2.5, −2.0) and percentiles (85, 80) are fixed defaults (`detect_css.py`, lines 80–81 and 424–425).
- *Rationale:* a cSS line typically has a dark ridge-like core with fainter extensions. Hysteresis keeps an extension only when it is connected to a convincing core.

Every voxel also carries a bit code recording which generation criteria it met: in zone, in rim, WM or deep label, *z* < −2, *z* < −2.5, *R* > *r*<sub>lo</sub>, *R* > *r*<sub>hi</sub>, kept. This code is used to determine why a reader-marked lesion was not generated.

**Merging and fragmentation.**
- *Gap merge:* retained components closer than *g*/2 are merged, with *g* = min(max(3, 2*v*<sub>z</sub>), 4) mm and *v*<sub>z</sub> the slice spacing. A merged group whose bounding-box diagonal exceeds 40 mm is split back into its original pieces, to prevent chains of vessels from merging.
- *Second merge:* objects are joined when all of the following hold:
  - they share the same majority cortical label;
  - their gap is ≤ 5 mm;
  - the path between them does not cross WM;
  - the merged extent remains ≤ 80 mm.
- *Fragmentation:* a single deposit may be represented by several candidates, and several deposits by one candidate. Reader marks are therefore grouped into lesions before matching (see *Lesion matching*).

**Generation gates.** In the described configuration these hard gates always remove an object:

| Gate | Object removed if |
|---|---|
| G1 | volume < 25 mm³ |
| G2 | fewer than two slices and through-plane extent < 2.4 mm |
| G3 | elongation (major/minor principal-axis ratio) < 2, for single-piece objects |
| G4 | no cortical label within a two-voxel dilation (except infratentorial objects) |

**Per-object measurements, rules and outlines.**
- Each object receives geometric, intensity and contextual measurements; their definitions are given in Supplementary Table S2.
- Three-dimensional Hessian measures are computed at *σ* ∈ {0.8, 1.6} mm: tube ratio |*λ*<sub>2</sub>|/|*λ*<sub>3</sub>| and surface alignment |**e**<sub>3</sub> · **n**|.
- A catalogue of anatomical and morphological rules targets veins, skull-base and air-interface artefacts, interhemispheric and falcine structures, ventricular structures and infratentorial objects (Supplementary Table S3).
- With soft rules enabled, only two rules remove objects. All other rules only *flag* an object, and flagged objects are ordered after unflagged ones in the candidate list.
  - *E1 (infratentorial):* removal only when at least 50 % of the object's voxels carry infratentorial labels.
  - *E16:* ventricular contact fraction ≥ 0.3.
- The candidate outline is the detected object's voxel set (the "core").
- An extended outline is obtained by constrained growth from the core through dark voxels (*z* < −1.5) within 5 mm. It is used for display, for outline correction by the reader and for downstream measurement. It is not used to generate candidates.

**Rank score.** Candidates within an examination are ordered by a fixed, untrained multiplicative score:

*s*<sub>4</sub> = √max(depth, 0) · (0.25 + on_surf) · (0.25 + sheet) · (0.5 + *α*) · (1 + tram) · Π penalties  (7)

| Term | Definition | Default if undefined |
|---|---|---|
| depth | −mean<sub>**x**∈c</sub> *z*(**x**) (robust SD units) | — |
| on_surf | exp(−((*d*̃<sub>p</sub> + 0.5)/1.5)²), with *d*̃<sub>p</sub> the median signed pial distance (mm); maximal for objects about 0.5 mm beneath the surface | — |
| sheet | 1 − median tube ratio | 0.5 |
| *α* | median surface alignment | 0.5 |
| tram | fraction of surface-normal walks from the object that cross a sulcus and meet a dark opposite bank with brighter intervening CSF | 0 |

- *Penalty factors:*
  - artefact zone ×0.5;
  - median distance to the midline < 5 mm ×0.7;
  - through-plane extent > 40 mm ×0.5;
  - infratentorial ×0.3;
  - FLAIR evidence of an acute or thrombotic mimic ×0.5, applied only when the mimic layer is enabled (`CSS_USE_MIMIC=1`; disabled in the described configuration).
- *s*<sub>4</sub> is an ordering score with all weights fixed a priori. It is **not a probability** (`detect_css.py`, lines 1067–1078).
- The candidate identifier equals the rank, which is used as the reading order.

### Quantitative candidate characterization (NOX)

**Features.** For each candidate a fixed feature vector is assembled (`unified_engine/uengine/percival/meta.py`, lines 47–66; feature set `v000-p22`, 35 inputs). The features are grouped by what they describe; Supplementary Table S4 gives every definition, unit, mask and acquisition sensitivity.

| Group | Features |
|---|---|
| Darkness (signal) | darkness_z, darkness_z_p10, dark_frac_z3, edge_contrast, region_z, dark_cv |
| Relation to the brain surface and position | pial_dist_mm, bank_frac, surface_contact_frac_1mm, csf_adjacent_frac, sulcal_depth_mm, cortex_frac, dual_contact_frac, skull_frac, rel_height, tram_frac |
| Local shape | tube_ratio |
| Global shape and size | log_volume_mm3, elongation_3d, flatness_3d, sphericity, tortuosity, struct_thick_mm, cand_radius_med_mm |
| Vascular context | local_cont_max_mm, local_branch_points, vessel_wm_mm, x1_vessel_continuity_mm, x5_extracranial_mm |
| Acquisition descriptors | TE (ms), field strength (T), slice thickness (mm), an SWI indicator, and missingness indicators for TE and field strength |

- The acquisition descriptors are not lesion properties. They are included so that the model can condition on protocol, which is a known source of contrast differences.<sup>10</sup>
- A further candidate measure (x2, core contrast) was removed from the feature set before the described model because its intraclass correlation under image perturbation was 0.19.
- **Feature reliability has not been established.** Per-feature test–retest reliability has not been measured for the other features, and none is presented here as a validated quantitative biomarker.
- Several features are collinear by construction, for example the three darkness summaries and the four surface-relation fractions.

**Model.** The characterization model is an L2-penalized logistic regression:

logit *P*(*y* = 1 | **f**) = *β*<sub>0</sub> + **β**<sup>T</sup>**f̃**,  with  **f̃** = (**f**<sub>imp</sub> − **m**) / **s**  (8)

- *Imputation:* missing feature values are replaced by the training-set median (**f**<sub>imp</sub>).
- *Standardization:* **m** and **s** are the training-set means and standard deviations of the imputed features.
- *Fitting:* the coefficients maximize the weighted, penalized log-likelihood

  Σ<sub>*i*</sub> *w*<sub>*i*</sub> [*y*<sub>*i*</sub>*η*<sub>*i*</sub> − log(1 + e<sup>*η*<sub>*i*</sub></sup>)] − (*λ*/2)‖**β**‖²  (9)

  by iteratively reweighted least squares with step halving. The intercept is not penalized (`ml_component.py`, `irls`).
- *Weights:* *w*<sub>*i*</sub> is the product of three factors:
  - a class-balancing weight, 0.5/*π* for positives and 0.5/(1 − *π*) for negatives, where *π* is the weighted training prevalence;
  - a patient weight min(1, 20/*n*<sub>*g*</sub>), where *n*<sub>*g*</sub> is the number of candidates of the patient, which limits the influence of examinations with many candidates;
  - an inverse inclusion-probability weight where labels were sampled. This weight equals 1 for the labels used here.
- *Penalty selection:* *λ* is chosen from nine values log-spaced between 10<sup>−2</sup> and 10<sup>3</sup>, by minimum mean weighted log loss over five patient-grouped inner folds of the training data. The model is then refitted on all training rows. A choice at the edge of the grid is recorded.
- *Feature selection:* none. All 35 inputs are used, and the penalty provides shrinkage.
- *Output:* the model's log-odds *ℓ*<sub>char</sub> is the NOX component output.

### Image-based analysis (LUMOS) — implemented, not active

LUMOS comprises small convolutional networks implemented in NumPy (`uengine/percival/cnn.py`, `lumos_depth.py`). **The integration configuration described here (recipe `frozen-v1`) contains no image component (`image_kinds = []`). LUMOS therefore contributes nothing to the candidate score, and its description is provided for completeness and for the planned experimental comparison** (Supplementary Methods S5).

**Input patches.**
- Patches are resampled at 0.5 mm in a candidate-centred frame: along the candidate, across it within the surface plane, and along the outward normal.
- In the "depth1" input, seven 49 × 17 maps on the along-candidate × normal plane encode:
  - darkness z-scores (clipped to [−8, 4], relative to the patch's own cortex);
  - cortex, CSF and WM label fractions;
  - the signed tissue-boundary distance.
- An earlier three-channel input used normal-projected intensity maps (3 × 49 × 25).

**Architecture.**
- Two 3 × 3 convolutional layers (8 and 16 filters, ReLU), with 2 × 2 max pooling between them.
- Concatenated global average and global maximum pooling, followed by a single linear output.
- 1,713 parameters with seven input channels (1,425 with three).

**Training.**
- Loss: class-balanced binary cross-entropy with L2 penalty 10<sup>−4</sup>.
- Optimizer: Adam, learning rate 3 × 10<sup>−3</sup>, batch size 64, at most 40 epochs.
- Early stopping: after six epochs without improvement on a validation set of 20 % of training patients.
- Augmentation: flip, ±15° in-plane rotation, intensity gain and gradient perturbation, and simulated coarser sampling.
- Ensemble: three members with different seeds, averaged with flip test-time augmentation.

### Integration and candidate score (Percival)

**Stacked model.** In recipe `frozen-v1`, two component outputs are combined:
- the ALBUS rank score, recalibrated monotonically: *ℓ*<sub>math</sub> = *a* + *b* log(*s*<sub>4</sub> + 0.05), with *b* ≥ 10<sup>−3</sup> so that the ALBUS order cannot be reversed;
- the NOX log-odds *ℓ*<sub>char</sub>.

Both enter as **out-of-fold** predictions, as in stacked generalization.<sup>23</sup> For the training rows they are averaged over five inner patient-grouped fold seeds, and the components are refitted on all training rows to score new rows.

The meta-model (`stack_reg`) is a penalized logistic regression on the vector

**x**<sub>meta</sub> = [*ℓ*<sub>math</sub>, *ℓ*<sub>char</sub>, *ℓ*<sub>image</sub>, *m*<sub>char</sub>, *m*<sub>image</sub>, SD(*ℓ*), max(*ℓ*) − min(*ℓ*)]  (10)

- *m*<sub>k</sub> indicates a missing component output.
- The last two terms measure disagreement between the components.
- The same imputation, standardization and penalty-selection procedure as for NOX is used (`meta.py`, `meta_inputs`).

Because the image component is absent in `frozen-v1`:
- *ℓ*<sub>image</sub> and *m*<sub>image</sub> are constant and carry no information;
- with two components, the two disagreement terms are proportional (max − min = 2 × SD), so only their combined coefficient is identified.

**Calibration and display.** In the application, the meta-model log-odds *z* are mapped to a candidate probability by Platt-type logistic calibration, fitted on development out-of-fold predictions (`validation.calibrate`):

1. A common slope *b* is estimated *within* folds (one intercept per fold), with a ridge penalty of 1 on the slope.
2. A slope below 10<sup>−3</sup> is held at that value and flagged as not calibratable.
3. A single intercept *a* is then refitted on all candidates with *b* fixed.

The displayed score is *S* = 100 · σ(*a* + *bz*), on a 0–100 scale.

**Review thresholds.** Two thresholds divide candidates into three review bands. Both are derived from development out-of-fold calibrated probabilities and a 200-replicate patient bootstrap:
- the lower threshold is the 10th percentile of the highest threshold that keeps sensitivity ≥ 0.95;
- the upper threshold is the 90th percentile of the lowest threshold that achieves specificity ≥ 0.90.

These are development operating points with no performance guarantee on new data.

**Interpretation of the score.** The Percival score is a **candidate-level** quantity: a development-set estimate of how often a candidate with a similar meta-model output was classified as cSS by the reference reader (R1, below). It is not a patient's probability of having cSS, it is not calibrated to any clinical population, and it is not transportable to other sites or protocols without recalibration.<sup>24</sup>

Where an examination- or patient-level summary is needed, the software takes the maximum candidate score. This is an ordering summary, not a probability. The present work does not evaluate it as a diagnostic quantity.

### Supporting software (no analytical contribution)

- **Pensieve** stores examination, candidate, review and provenance records, including content hashes of inputs and versions of the code that produced each list. It performs no image analysis.
- **Shadow** is an exploratory feature-development facility in the training software. It is disabled by default (`features.shadow_engine = False`) and contributes to no model or result described here.

---
### Expert annotation and reference standards

Two reference processes exist. They are kept separate because they answer different questions and have different limitations.

**R1 — candidate-assisted classification.**
- *Reader:* one designated reader.
- *Task:* for each examination, the reader classified every candidate on the list produced by the then-current detector configuration, in the project's browser-based reviewer. Each candidate was assigned one of the following:
  - cSS;
  - normal;
  - vessel;
  - artefact;
  - microbleed;
  - near haemorrhage;
  - uncertain.
- *Labels:* candidate-level labels for model development are taken from these classifications through the call ledger. A candidate is positive if it is classified as cSS and negative if it is classified as anything else except uncertain. The dataset contains 1,770 classifications with no unreviewed candidate.
- *Additional annotations:*
  - the reader could draw marks for lesions judged to have been missed by the detector (88 active marks in 26 examinations, drawn during candidate review);
  - the reader could correct candidate outlines (71 corrected outlines).
- *Display conditions:* review records indicate that the Percival score was not displayed during these reads (`ai_visible = false`, `read_phase = initial`), whereas candidate outlines were shown.
- *Limitations:*
  - missed-lesion marking was not a systematic whole-brain search, so **an examination without marks is not evidence that no lesion was missed**;
  - unread candidates are not treated as negatives;
  - because R1's reads were candidate-assisted, R1 provides no unbiased denominator of lesions.
- [AUTHOR CONFIRMATION REQUIRED: R1's qualifications and experience; the exact display settings during review; whether R1 contributed to setting detector thresholds. Project records indicate that the same person both reviewed and tuned rules.]

**R2 — aid-free free read.**
- *Reader:* a second reader.
- *Task:* the reader read examinations with all software output hidden (no candidates, outlines or scores; 55 of 55 reads recorded as aid-free), marked every perceived cSS deposit and graded each hemisphere.
- *Selection of examinations:* examinations were selected by a pre-specified stratified design from the 117:
  - tier A1: all 35 examinations in which R1's candidate-based assessment and an earlier recorded radiologist grade disagreed (a census);
  - tier A3: simple random samples of 10 from 25 concordant-positive examinations and 10 from 31 concordant-negative examinations (seeded sampling, seed string `percival-p0-phaseA-sample-v1`);
  - tier A2: the 26 examinations in this tier were not read, so the free-read sample represents tiers A1 and A3 (91 of 117 examinations).
- *Reading order:* the reading list was shuffled across tiers so that the reader could not infer the tier.
- *Lesion definition:* R2 marks (points, rectangles or freehand outlines on one slice) were grouped into lesions when they matched the same detector object or touched after one dilation within the same sulcal territory (`p1_analysis.group_lesions`).
- *Use:* R2 lesions are the reference for candidate-generation and lesion-detection analyses.
- *Overlap with the stratification:* R2 is recorded as the source of the earlier radiologist grades that define tier A1, so R2 contributed to the variable used for stratification.
- [AUTHOR CONFIRMATION REQUIRED: R2's qualifications; the provenance of the earlier radiologist grades (`radiologist_grades.csv`: who graded, when, on what images, blinded or not); the grading scale.]

**Adjudication.** No consensus reading or third-reader adjudication was performed for either reference process. Neither R1 nor R2 is described as an independent or adjudicated reference standard.

A separate, rapid owner tagging of reader lesions not shown by the detector (82 tags in about 8 minutes) exists in the records. It is a screening annotation, not an adjudication, and is not used as a reference here.

**Distinguishing outputs from references.**

| Item | Source | Status |
|---|---|---|
| Candidates and their core outlines | ALBUS | Software output |
| Candidate scores | NOX and Percival | Software output |
| Extended outlines | Constrained growth from the core | Software output |
| Expert-corrected outlines | R1's edits to an AI outline | Expert-modified, anchored on the AI outline; not independent segmentations |
| Candidate classifications and missed-lesion marks | R1 | Expert annotation |
| Lesion marks and hemisphere grades | R2 | Expert annotation |

**Lesion matching.** A reader lesion is counted as *shown* by a candidate list if any of its marks matches a listed object. Matching is done in the reviewer's canonical image grid:

1. The mark footprint *F* is computed:
   - a rectangle is all voxels in the box spanned by its corners;
   - a freehand outline with three or more points is the rasterized closed polygon and its filled interior on the drawn slice;
   - otherwise, the marked points.
2. *F* is dilated once with the six-connected structuring element, giving *D*.
3. An object *O* matches if |*O* ∩ *D*| ≥ 1 voxel, or if the distance between the world-coordinate centroids of *O* and *F* is ≤ 5 mm.

Matches that rest only on the centroid criterion are counted separately.

**Lesion fates.** A lesion that is not shown is assigned the furthest pipeline stage it reached:
- *outline incomplete:* generated, but the matching object does not cover the mark;
- *removed by rule;*
- *removed by gate;*
- *never generated.* For lesions never generated, the first failing generation criterion is recorded from the voxel bit code:
  - outside the generation zone;
  - not dark enough;
  - no ridge response;
  - no strong seed.

### Model development and training

**Training data.**
- *Training population:* the development examinations with a resolvable patient identifier in the application registry. Study-020 is excluded, and examinations sealed in a lockbox are refused. No examination was sealed at the described commit.
- *Training rows:* the read candidates, with their R1 labels.
- *Unread candidates:* candidates without a valid label are not used for fitting. They are scored by the fold model of their patient.
- *Drawn marks:* R1's drawn missed-lesion marks are not used as NOX or Percival training rows. They enter only as positives in the top-ranked recall denominators (below), and as candidate examples for the experimental LUMOS training.

**Training procedure.**
- *Fitting:* all learned quantities are fitted inside training data only: imputation medians, standardization, the penalty, the ALBUS recalibration, the stack coefficients and the calibration.
- *Randomness:* the components are deterministic given their data. The fold assignments, the inner fold seeds (seed offsets per outer fold and repeat) and the CNN initializations are seeded.

**Versioning and change control.**
- Models are versioned in a local registry with content-hashed dataset manifests.
- No model is promoted to use automatically. Promotion requires explicit approval in the application's model centre.
- Development is iterative: new reads, new examinations and new detector settings are added in recorded runs, and previous datasets remain reproducible from their manifests.
- **Model training is not complete.** The configuration described here is the current development configuration.

### Validation design and prevention of data leakage

**Patient-grouped cross-validation.**
- All model estimates are internal, obtained by five-fold patient-grouped cross-validation (`uengine/percival/validation.folds`).
- Folds partition patient identifiers, never candidates or examinations, so all candidates of all examinations of a patient fall in the same fold.
- Folds are stratified: patients with at least one positive candidate are dealt first to the fold with the fewest positives, then the remaining patients to the fold with the fewest patients.
- Rows without a patient identifier refuse the validation (`meta.check_partitions`).
- The benchmark uses a frozen fold file written once (SHA-256 prefix 782050580c83b99d) and five repetitions with different fold seeds. Other analyses build folds deterministically from a stated seed.

**Fitting boundaries.** Within each outer fold, all learned transformations are fitted on the outer-training patients only and applied unchanged to the held-out patients:
- imputation;
- standardization;
- penalty selection by inner patient-grouped folds;
- component fitting;
- ALBUS recalibration.

For the `frozen-v1` benchmark, the stack's training inputs are inner out-of-fold component predictions generated from outer-training patients only, so held-out patients influence neither the components nor the stack that scores them.

**Known leakage pathways.**
1. *Single-level stacking in the experimental combiner comparisons (`final_l` L6 and related comparisons involving LUMOS).* **This pathway applies to these experimental comparisons only, not to the `frozen-v1` benchmark, whose stack is trained on inner out-of-fold predictions from outer-training patients (see above).** The experimental comparisons used a cross-fitted combiner on a single out-of-fold table. The combiner for a fold is then trained on other patients' out-of-fold predictions, which were produced by component models fitted with the held-out patients. This is an indirect influence that is usually optimistic.<sup>25,26</sup> A fully nested procedure (`uengine/percival/nested.py`) is implemented: in it, component choice, meta-model, calibration and thresholds are all refitted inside each outer fold, with three inner folds. It has not yet been run for the comparisons planned in this study.
2. *Calibration and thresholds (applies to `frozen-v1` as used in the application).* In the application these are fitted on development out-of-fold predictions. Any calibration statistic computed on the same predictions is an apparent, not a validated, estimate.
3. *Prior use of the development data.* The same examinations and R1 labels were used over many development cycles to set detector rules and thresholds and to choose features and recipes. All estimates are therefore subject to selection optimism.<sup>25,27</sup>
4. *Patient identity.* Grouping relies on the application's patient registry. As described above, the registry and the recovery audit disagree for at least 10 examinations, and the registry has not been verified against the identity store. **Patient-level independence of folds is therefore assumed, not verified.** A privacy-preserving verification is planned (Supplementary Methods S8).
5. *Absence of a held-out test cohort.* Fourteen examinations carry a historical "test" partition label. They were included in development cross-validation and are not an untouched test set. **No independent held-out or external test cohort exists at present.**

**Shortcut checks.** The following checks are implemented to detect reliance on acquisition rather than lesion properties:
- a model using acquisition descriptors only, predicting patient status;
- NOX ablation without acquisition descriptors;
- protocol hold-out, training on the other protocols and testing on the held-out one.

### Statistical analysis

No performance results are reported in this section. The analyses below are those implemented in the repository and planned for the final evaluation; items requiring a statistical decision are identified.

**Estimands and units.**

| Estimand | Unit | Reference | Population |
|---|---|---|---|
| Candidate-level discrimination | Candidate | R1 classification | Read candidates in patient-grouped out-of-fold predictions |
| Top-ranked recall | Patient and lesion | R1 positive candidates plus R1 drawn marks | Count of cSS patients (and lesions) with at least one positive among the 30 highest-ranked candidates of the examination, scored over all candidates; with false positives per examination within the top 30 |
| Candidate-generation sensitivity | R2 lesion | R2 marks | Proportion of R2 lesions matched by any generated object, before gates and rules |
| Lesion detection sensitivity | R2 lesion | R2 marks | Proportion matched by a shown candidate |
| Hemisphere- and patient-level detection | R2-positive hemisphere or patient | R2 | Detected if at least one of its R2 lesions is shown |
| Lesion-fate distribution | R2 lesion not shown | R2 | — |
| Agreement | Hemisphere | R1 vs R2 grades | Weighted κ |

- *Specificity* is defined only at the candidate level (non-cSS candidates below a threshold).
- *Precision* is the proportion of cSS among candidates above a threshold.
- *Lesion-level specificity* is not defined, because there is no enumerable set of non-lesions.

**Candidate-level discrimination.**
- *AUROC:* computed on pooled out-of-fold scores, and additionally as the mean of within-fold AUROCs, because pooling combines five fold models.
- *Uncertainty:* the implemented software computes percentile intervals from a patient-cluster bootstrap (patients resampled with replacement, fixed seed). Its defaults are 200 replicates (`meta.metrics`) and 300 replicates for paired fold-stratified comparisons (`validation.N_BOOT`); replicates containing a single class are dropped without being counted, and no interval is reported when fewer than 21 replicates are valid. [AUTHOR/STATISTICAL-REVIEW DECISION: the number of replicates for the final analysis (for example 2,000), and reporting the number of dropped replicates.]
- *Paired comparisons* between models use the same resampled patients for both models.
- *Variability across fold seeds* is reported separately as a range. **It is not a confidence interval.**
- *Choice of statistic for paired multi-seed comparisons:* [AUTHOR/STATISTICAL-REVIEW DECISION: (a) the interval for a designated primary fold seed, or (b) an interval from the seed-averaged score per candidate. The mean of per-seed interval bounds will not be reported as an interval.]

**Lesion detection under the stratified free-read design.** Because the free-read examinations were sampled by tier, lesion-level sensitivity is estimated with design weights:
- tier A1 (census): weight 1;
- tier A3-positive: 25/10 = 2.5;
- tier A3-negative: 31/10 = 3.1.

The weighted sensitivity is a ratio estimator:

*Ŝ* = Σ<sub>*e*</sub> *w*<sub>*e*</sub> *k*<sub>*e*</sub> / Σ<sub>*e*</sub> *w*<sub>*e*</sub> *n*<sub>*e*</sub>  (11)

where *k*<sub>*e*</sub> and *n*<sub>*e*</sub> are the shown and total R2 lesions of examination *e*, summed over examinations with at least one R2 lesion (`p1_free_read_analysis.py`, `ratio`). Unweighted proportions are reported alongside.

**Interval procedure: unresolved.** No confidence-interval procedure for this estimator is established for the manuscript. The existing analysis script computes intervals by a study-clustered bootstrap (2,000 replicates, seed 20261206):
- whole examinations are resampled with replacement within each stratum;
- the percentile interval is used.

This procedure respects the stratification and the clustering of lesions within examinations. However, it does not represent the sampling design exactly, for three reasons:

1. *A1 is a census.* Resampling it adds between-examination variance that is not design variance. This is appropriate under a superpopulation interpretation but not under a strictly design-based one.
2. *A3 samples were drawn without replacement* from small finite pools (10 of 25 and 10 of 31). The finite-population correction (1 − *n*/*N* = 0.60 and 0.68) is not applied.
3. *Only lesion-bearing examinations enter the ratio,* so the effective number of resampled clusters per A3 stratum is small, and percentile intervals may be unstable.

The weights are treated as fixed. Until the decision below is made, intervals from this script are provisional and will not be presented as the study's inferential method. [AUTHOR/STATISTICAL-REVIEW DECISION: confirm the inferential target (design-based for the 91 represented examinations versus superpopulation), and accordingly whether to retain this bootstrap, apply finite-population-corrected linearization variance for the ratio estimator, or report both.]

The free-read sample represents tiers A1 and A3 only. The 26 tier-A2 examinations are not represented.

**Detector configuration for detection analyses.** Lesion-detection estimates are configuration-specific. Each estimate will state the detector commit and switches. [AUTHOR CONFIRMATION REQUIRED: the configuration designated as primary.]

**Influential examinations and sensitivity analyses.** Pre-specified sensitivity analyses will report detection with and without examinations that contribute a disproportionate share of reader lesions. In the development data one examination contributed 43 of 139 R2 lesions. Such exclusions will be reported as sensitivity analyses alongside, never instead of, the all-examination analysis. [AUTHOR CONFIRMATION REQUIRED: the rule for designating influential examinations, fixed before the final evaluation, and whether an independent re-read of that examination's marks will be obtained.]

**Missing data.**
- *Features:* missing values are imputed with training-fold medians, and the acquisition fields have explicit missingness indicators.
- *Component outputs:* a missing component output is represented by an indicator, never by a negative value.
- *Labels:* unread candidates and unmarked examinations are not treated as negatives.
- *Excluded examinations:* examinations that cannot be processed are reported with their reasons.

**Repeated examinations.** All inference treats the patient as the independent unit for candidate-level analyses and the examination as the sampling unit for the free-read design. In the recovery audit no patient had more than one free-read examination. [AUTHOR CONFIRMATION REQUIRED: confirm using the identity store.]

**Multiplicity.** The study is descriptive and developmental. No formal hypothesis tests are planned, and no correction for multiple comparisons is applied. Subgroup and ablation analyses are exploratory.

**Reporting.** Reporting will follow TRIPOD+AI<sup>28</sup> and CLAIM 2024,<sup>29</sup> with image-analysis metrics chosen according to Metrics Reloaded.<sup>30</sup> Diagnostic-accuracy reporting (STARD 2015<sup>31</sup>) would apply only to a future evaluation with an independent reference standard.

### Software and reproducibility

**Software.**
- Python 3.11 (conda environment `css`) with NumPy, SciPy, nibabel, scikit-image, pandas, pydicom and DCMTK. The release notes state that the code was tested with Python 3.13.16, NumPy 2.5.4, SciPy 1.18.1, nibabel 5.4.2 and scikit-image 0.26.0.
- FreeSurfer 8.2.0 for SynthSeg, SynthStrip, `recon-all`, `mri_coreg` and `bbregister`.
- All learning code is implemented in NumPy without external machine-learning libraries.
- Processing ran on a single Apple M3 workstation (36 GB memory) running macOS, on CPU only.
- [AUTHOR CONFIRMATION REQUIRED: the exact package versions used for the analysed runs, which are recorded per examination in `review/<ID>_manifest.json`.]

**Provenance controls.**
- Every detector run writes a manifest containing input hashes, parameters, switch settings, the detector build and the software versions.
- Evaluation runs are performed on file-system clones of the project, with fingerprints of the live project checked before and after each run.
- Fold files and datasets are content-hashed.
- The code commit for this draft is 43f457895cb10aaa55d9c0a299a9d53abd860ce7. The benchmark script was run at commit 342ddbe.
- Commit d631e66 (production merge carrying detector pin c2add886, used for an earlier free-read analysis) is not present in the repository copy examined; see *Candidate generation*.

[AUTHOR CONFIRMATION REQUIRED: code- and data-availability statements.]

---

## References

Every reference was checked against PubMed (NCBI E-utilities) or Crossref on 2026-12-11; see Reference_Register.md. The style is numbered, in Vancouver/Neurology form. [AUTHOR CONFIRMATION REQUIRED: the target journal's reference style.]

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
12. Charidimou A, Boulouis G, Xiong L, et al. Cortical superficial siderosis evolution. Stroke. 2019;50:954-962. doi:10.1161/STROKEAHA.118.023368
13. Pongpitakmetha T, Fotiadis P, Pasi M, et al. Cortical superficial siderosis progression in cerebral amyloid angiopathy: prospective MRI study. Neurology. 2020;94:e1853-e1865. doi:10.1212/WNL.0000000000009321
14. Gregoire SM, Chaudhary UJ, Brown MM, et al. The Microbleed Anatomical Rating Scale (MARS): reliability of a tool to map brain microbleeds. Neurology. 2009;73:1759-1766. doi:10.1212/WNL.0b013e3181c34a7d
15. van Harten TW, Koemans EA, Voigt S, et al. Quantitative measurement of cortical superficial siderosis in cerebral amyloid angiopathy. Neuroimage Clin. 2023;38:103447. doi:10.1016/j.nicl.2023.103447
16. Dou Q, Chen H, Yu L, et al. Automatic detection of cerebral microbleeds from MR images via 3D convolutional neural networks. IEEE Trans Med Imaging. 2016;35:1182-1195. doi:10.1109/TMI.2016.2528129
17. Koschmieder K, Paul MM, van den Heuvel TLA, et al. Automated detection of cerebral microbleeds via segmentation in susceptibility-weighted images of patients with traumatic brain injury. Neuroimage Clin. 2022;35:103027. doi:10.1016/j.nicl.2022.103027
18. Sima DM, Phan TV, Van Eyndhoven S, et al. Artificial intelligence assistive software tool for automated detection and quantification of amyloid-related imaging abnormalities. JAMA Netw Open. 2024;7:e2355800. doi:10.1001/jamanetworkopen.2023.55800
19. Billot B, Greve DN, Puonti O, et al. SynthSeg: segmentation of brain MRI scans of any contrast and resolution without retraining. Med Image Anal. 2023;86:102789. doi:10.1016/j.media.2023.102789
20. Fischl B. FreeSurfer. Neuroimage. 2012;62:774-781. doi:10.1016/j.neuroimage.2012.01.021
21. Destrieux C, Fischl B, Dale A, Halgren E. Automatic parcellation of human cortical gyri and sulci using standard anatomical nomenclature. Neuroimage. 2010;53:1-15. doi:10.1016/j.neuroimage.2010.06.010
22. Sato Y, Nakajima S, Shiraga N, et al. Three-dimensional multi-scale line filter for segmentation and visualization of curvilinear structures in medical images. Med Image Anal. 1998;2:143-168. doi:10.1016/s1361-8415(98)80009-1
23. Wolpert DH. Stacked generalization. Neural Netw. 1992;5:241-259. doi:10.1016/S0893-6080(05)80023-1
24. Van Calster B, McLernon DJ, van Smeden M, et al. Calibration: the Achilles heel of predictive analytics. BMC Med. 2019;17:230. doi:10.1186/s12916-019-1466-7
25. Varma S, Simon R. Bias in error estimation when using cross-validation for model selection. BMC Bioinformatics. 2006;7:91. doi:10.1186/1471-2105-7-91
26. Kapoor S, Narayanan A. Leakage and the reproducibility crisis in machine-learning-based science. Patterns (N Y). 2023;4:100804. doi:10.1016/j.patter.2023.100804
27. Roberts M, Driggs D, Thorpe M, et al. Common pitfalls and recommendations for using machine learning to detect and prognosticate for COVID-19 using chest radiographs and CT scans. Nat Mach Intell. 2021;3:199-217. doi:10.1038/s42256-021-00307-0
28. Collins GS, Moons KGM, Dhiman P, et al. TRIPOD+AI statement: updated guidance for reporting clinical prediction models that use regression or machine learning methods. BMJ. 2024;385:e078378. doi:10.1136/bmj-2023-078378
29. Tejani AS, Klontzas ME, Gatti AA, et al. Checklist for Artificial Intelligence in Medical Imaging (CLAIM): 2024 update. Radiol Artif Intell. 2024;6:e240300. doi:10.1148/ryai.240300
30. Maier-Hein L, Reinke A, Godau P, et al. Metrics reloaded: recommendations for image analysis validation. Nat Methods. 2024;21:195-212. doi:10.1038/s41592-023-02151-z
31. Bossuyt PM, Reitsma JB, Bruns DE, et al. STARD 2015: an updated list of essential items for reporting diagnostic accuracy studies. BMJ. 2015;351:h5527. doi:10.1136/bmj.h5527
