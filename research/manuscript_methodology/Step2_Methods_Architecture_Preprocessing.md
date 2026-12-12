# Methods: architecture overview and image preprocessing

*Step 2 of the step-by-step draft. Equation numbers continue through the Methods.*

---

## Methods

### Standard protocol approvals, registrations, and patient consents

[AUTHOR CONFIRMATION REQUIRED: approving institutional review board, reference number, and whether informed consent was waived. Neurology requires this section.]

### Overview of the framework

Percival takes one susceptibility-sensitive series (SWI or T2\*-GRE) per examination, optionally with a T1-weighted image of the same session, and returns an ordered list of candidate findings for review by a reader, each with a score. It is organized as five stages, of which the first prepares the image and the remaining four are the analytical components (Figure 1); the mathematical sequence for a single candidate is summarized in Figure 2.

*Preprocessing* places anatomical labels on the native grid of the susceptibility image and computes, for every voxel, its signed distance to the pial surface. All later stages use this geometry, because cSS is defined by its relation to the cortical surface.

*Candidate generation (ALBUS)* proposes connected image objects that may represent cSS. It is deterministic and contains no fitted parameters: it finds voxels that are darker than the surrounding cortex, lie on a thin ridge-like structure and fall within a band around the pial surface, groups them into objects, removes objects that cannot represent cSS by definition, and orders the remainder by a fixed score that encodes the radiological definition.

*Candidate characterization (NOX)* describes each candidate by quantitative measurements of darkness, position relative to the pial surface, shape and vascular context, and converts them into a log-odds of cSS with a penalized logistic regression.

*Image analysis (LUMOS)* learns visual patterns directly from small image patches sampled in a coordinate system aligned with the local cortical surface, using small convolutional neural networks, and returns a second, image-derived log-odds.

*Integration (Percival)* combines the component outputs in a stacked logistic model that also receives indicators of missing components and measures of disagreement between them, and calibrates the result to a candidate-level probability that orders the reading list.

Formally, let *I* denote the susceptibility image and *A* the co-registered anatomy. Generation is a mapping *G*(*I*, *A*) = {*c*<sub>1</sub>, …, *c*<sub>*K*</sub>} from the image to a finite set of candidates, each a set of voxels. For a candidate *c*, the three components produce scalar outputs: the detector score *s*<sub>4</sub>(*c*), the characterization log-odds *ℓ*<sub>N</sub>(*c*) = *h*<sub>N</sub>(**φ**(*c*)), where **φ** is the vector of measurements, and the image log-odds *ℓ*<sub>L</sub>(*c*) = *h*<sub>L</sub>(**P**(*c*)), where **P** is the surface-aligned patch. The candidate score is

*S*(*c*) = *σ*( *a* + *b* · *m*( *g*(*s*<sub>4</sub>(*c*)), *ℓ*<sub>N</sub>(*c*), *ℓ*<sub>L</sub>(*c*) ) ),  *c* ∈ *G*(*I*, *A*)  (1)

where *g* is a monotone recalibration of the detector score, *m* is the stacked meta-model, *a* and *b* are calibration constants, and *σ*(*u*) = 1/(1 + e<sup>−*u*</sup>). Two properties follow directly from Equation 1. First, *S* is defined only for candidates in *G*(*I*, *A*): a lesion that generation does not propose receives no score, whatever the downstream models. Second, each term can be computed and inspected separately, so the contribution of every component to a candidate's score is explicit. The components are specified in the following sections, and the properties of *S* are derived in *Score theory*.

### Image preprocessing

Preprocessing has two routes. The reference route uses a T1-weighted image of the same session to provide anatomy; a fallback route segments the susceptibility image itself when no T1 image is available. Coarser anatomy on the fallback route makes the pial geometry less precise, and the route is recorded for every examination.

**Conversion and orientation.** Images are converted from DICOM to NIfTI with their geometry preserved. Processing is performed on the native grid of the susceptibility image; the image is never resampled for detection. Because ridge enhancement is applied within axial slices (see *Candidate generation*), examinations whose voxel array is not axial are stopped, and an obliquity above 20° lowers the examination's quality status. A minimum-intensity projection is never used as input.

**Brain mask.** On the reference route, the brain mask is derived from the T1 anatomical labels, transformed to the susceptibility grid and dilated by 5 mm, so that a margin of cerebrospinal fluid (CSF) over the convexity is retained. On the fallback route, the mask is obtained by skull stripping of the susceptibility image with SynthStrip, retaining CSF.<sup>19</sup>

**Anatomical labels.** On the reference route, the T1 image is segmented either with SynthSeg (cortical parcellation, robust mode),<sup>20</sup> a contrast-agnostic segmentation, or with FreeSurfer `recon-all`,<sup>21</sup> which additionally provides the Destrieux sulcal and gyral parcellation used for describing lesion location.<sup>22</sup> On the fallback route, SynthSeg is applied to the susceptibility image.

**Registration.** The T1 image is registered to the susceptibility image by rigid (six degrees of freedom) registration (`mri_coreg`), or by boundary-based registration (`bbregister`) when cortical surfaces from `recon-all` are available. The labels are then transferred to the native susceptibility grid with nearest-neighbour interpolation, so that no label values are mixed. Because the search zone is defined relative to the labelled pial boundary, a registration error shifts the zone itself; residual misregistration therefore propagates directly into missed lesions and false candidates. For this reason, registration quality is measured on every examination (below).

**Tissue classes.** From the labels *L* and the brain mask *B*, we define on the susceptibility grid the cortex *C*<sub>x</sub> (cortical labels), the set *W* of white-matter and deep-nucleus labels, cerebrospinal fluid as brain-mask voxels outside labelled tissue, and the tissue mask

*T* = fill( *B* ∩ {*L* > 0} ∩ ¬CSF )  (2)

where fill denotes three-dimensional hole filling.

**Signed distance to the pial surface.** The boundary of *T* approximates the pial surface. For every voxel **x** we compute the signed distance

*d*<sub>p</sub>(**x**) = EDT(**x**; *T*) − EDT(**x**; ¬*T*)  (3)

where EDT(**x**; *M*) is the Euclidean distance from **x** to the nearest voxel of the set *M*, computed in millimetres with the anisotropic voxel spacing. By construction, *d*<sub>p</sub> is negative inside tissue, positive in CSF and zero at the boundary, so that a value of −0.5 mm denotes a voxel half a millimetre beneath the pial surface. The outward surface normal is the normalized gradient of the smoothed distance,

**n**(**x**) = ∇(*G*<sub>1 mm</sub> ∗ *d*<sub>p</sub>)(**x**) / ‖∇(*G*<sub>1 mm</sub> ∗ *d*<sub>p</sub>)(**x**)‖  (4)

where *G*<sub>1 mm</sub> is a Gaussian kernel with a standard deviation of 1 mm. The pair (*d*<sub>p</sub>, **n**) gives every voxel a position and an orientation relative to the cortical surface. Candidate generation uses *d*<sub>p</sub> to define its search band; characterization uses both to measure whether a candidate lies on, beneath or away from the surface and whether it is aligned with it; and image analysis uses **n** to sample patches in surface-aligned coordinates.

**Registration quality control.** The residual offset between the label-derived pial boundary and the intensity edge of the susceptibility image is estimated with an iterative robust rigid fit, in which points with residuals above 1.5 mm are discarded and the search window is re-centred on the current estimate. An estimated shift or systematic boundary offset greater than 1.5 mm sets the examination's status to "low confidence", and a failed registration stops the analysis before any candidate is produced.

**Intensity.** No global intensity standardization or bias-field correction is applied. Instead, darkness is expressed relative to the local cortex, as described in *Candidate generation*. This choice avoids assuming that absolute intensities are comparable across scanners, protocols or positions within the field of view.

---

![](figures/Figure1_Percival_architecture.png){width=95%}

**Figure 1. Architecture of Percival.** The susceptibility image (SWI or T2\*-GRE) and an optional T1-weighted image of the same session are preprocessed to place anatomical labels on the native susceptibility grid and to compute the signed distance to the pial surface *d*<sub>p</sub> and the surface normal **n** (Equations 2–4). Candidate generation (ALBUS) is deterministic and proposes a set of candidates *G*(*I*, *A*), each with a fixed definition score *s*<sub>4</sub>. For every candidate, three components produce outputs: the monotonically recalibrated detector score *g*(*s*<sub>4</sub>), the characterization log-odds *ℓ*<sub>N</sub> (NOX) and the image log-odds *ℓ*<sub>L</sub> (LUMOS; dashed because it is optional and not included in the current integration recipe). Integration (Percival) combines them in a stacked logistic meta-model with missingness and disagreement terms and calibrates the result to the candidate score *S*(*c*) (Equation 1), which orders the list presented to the reader. A lesion that is not proposed by candidate generation receives no score from any later component.

![](figures/Figure2_Math_flow.png){width=95%}

**Figure 2. From image to score: the mathematical sequence for one candidate.** Each step is a deterministic or fitted function of the previous one: (1) the native image; (2) the pial geometry (Equations 3–4); (3) the darkness z-score relative to a local cortical reference; (4) the multiscale Hessian ridge response; (5) hysteresis with strong and weak seeds; (6) the candidate after generation gates and definition rules, with its fixed score *s*<sub>4</sub>; (7) the component outputs; (8) the stacked meta-model; and (9) the calibrated candidate score *S*(*c*). Steps 3–9 are specified in the following sections.

---

### References (new in this step; numbering continues from step 1)

19. Hoopes A, Mora JS, Dalca AV, Fischl B, Hoffmann M. SynthStrip: skull-stripping for any brain image. Neuroimage. 2022;260:119474. doi:10.1016/j.neuroimage.2022.119474 (PMID 35842095, verified on PubMed)
20. Billot B, Greve DN, Puonti O, et al. SynthSeg: segmentation of brain MRI scans of any contrast and resolution without retraining. Med Image Anal. 2023;86:102789. doi:10.1016/j.media.2023.102789
21. Fischl B. FreeSurfer. Neuroimage. 2012;62:774-781. doi:10.1016/j.neuroimage.2012.01.021
22. Destrieux C, Fischl B, Dale A, Halgren E. Automatic parcellation of human cortical gyri and sulci using standard neuroanatomical nomenclature. Neuroimage. 2010;53:1-15. doi:10.1016/j.neuroimage.2010.06.010

