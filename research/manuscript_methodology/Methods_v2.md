# Methods

*Draft v2 of the Methods for the Percival methodology article (Neurology format). Equations are numbered in the order they appear. No results are reported.*

---

## Physical basis of the method

Every design choice in Percival follows from how hemosiderin appears on susceptibility-sensitive MRI. Hemosiderin is paramagnetic. Its positive susceptibility difference relative to the surrounding tissue distorts the static magnetic field in and around the deposit. Within a voxel, this produces a spread of precession frequencies, so the transverse magnetization dephases faster and the effective relaxation time T2\* shortens. On a gradient-recalled echo acquired at echo time TE, the voxel signal therefore falls approximately as *S* ∝ e<sup>−TE/T2\*</sup>, and the deposit appears dark. The same field perturbation shifts the phase of the signal, and susceptibility-weighted imaging combines the magnitude image with a high-pass-filtered phase mask to accentuate the darkening.<sup>9</sup>

Four consequences shape the method:

- **Darkness is relative, not absolute.** Signal intensity depends on coil sensitivity, field strength, echo time and position in the field of view. A deposit is therefore defined as darker than the cortex around it, not darker than a fixed value, and Percival measures darkness against a local cortical reference.
- **cSS is a thin subpial sheet.** The deposits line the pial surface of the sulci, so in any single slice they appear as a thin curvilinear line that follows the cortical boundary. When both banks of a sulcus are involved, the line is doubled ("tram-track").<sup>2</sup> Percival therefore searches for thin, ridge-like dark structures, and only within a band around the pial surface.
- **Apparent size depends on the acquisition.** The field perturbation extends beyond the deposit itself ("blooming"), and its visible extent grows with field strength, echo time and voxel size.<sup>10,11</sup> Absolute size thresholds are therefore expressed in millimetres and kept permissive, and acquisition descriptors are made available to the learned components.
- **Veins share the contrast.** Deoxyhaemoglobin in cortical and sulcal veins is also paramagnetic, so veins are dark on the same images.<sup>2,11</sup> Darkness alone cannot separate cSS from veins. The two differ in geometry and position: veins are tubular, run in the CSF or across the cortex and continue as branching networks, whereas cSS is a sheet applied to the cortical surface. Percival encodes these differences as explicit measurements (characterization) and learns them from the image (image analysis).

## Overview of the architecture

Percival takes one susceptibility-sensitive series (SWI or T2\*-GRE) per examination, together with a T1-weighted image of the same session where available, and returns a ranked list of candidate findings for a reader (Figure 1). Processing has five stages:

1. **Preprocessing** places anatomical labels on the native susceptibility grid and computes the signed distance of every voxel to the pial surface.
2. **Candidate generation (ALBUS)** proposes connected image objects that may represent cSS, and gives each a fixed score derived from the radiological definition.
3. **Candidate characterization (NOX)** measures each candidate and converts the measurements into a log-odds of cSS.
4. **Image analysis (LUMOS)** learns visual patterns from a small image patch aligned with the local cortical surface around each candidate, and returns a second log-odds.
5. **Integration (Percival)** combines the three candidate-level outputs and calibrates them to a probability that orders the list.

Formally, let *I* be the susceptibility image and *A* the co-registered anatomy. Generation maps the image to a finite set of candidates, *G*(*I*, *A*) = {*c*<sub>1</sub>, …, *c*<sub>*K*</sub>}, each a set of voxels. For a candidate *c*, the three components produce the detector score *s*<sub>4</sub>(*c*), the characterization log-odds *ℓ*<sub>N</sub>(*c*) and the image log-odds *ℓ*<sub>L</sub>(*c*). The candidate score is

$$S(c)=\sigma\big(a+b\,m\big(g(s_4(c)),\,\ell_N(c),\,\ell_L(c)\big)\big),\qquad c\in G(I,A),\tag{1}$$

where *g* is a monotone recalibration of the detector score, *m* is the integration meta-model, *a* and *b* are calibration constants, and *σ*(*u*) = 1/(1 + e<sup>−*u*</sup>).

Equation 1 makes two properties explicit:

- *S* is defined only on *G*(*I*, *A*). A lesion that generation does not propose receives no score, whatever the downstream models, so candidate-level performance is always conditional on generation.
- Each argument of *m* can be computed and inspected separately, so the contribution of every component to a candidate's score can be traced back to the image.

Figure 2 illustrates each computation on a synthetic image.

## Preprocessing

**Images and orientation.** Images are converted from DICOM with their geometry preserved and are analysed on the native grid of the susceptibility series, without resampling. Because ridge enhancement is performed in axial slices, an examination whose voxel array is not axial is not analysed, and an obliquity above 20° lowers its quality status. Minimum-intensity projections are never used as input.

**Anatomy and registration.** On the reference route, the T1-weighted image is segmented with SynthSeg<sup>20</sup> or FreeSurfer `recon-all`,<sup>21</sup> which also provides the Destrieux sulcal and gyral parcellation used to report lesion location.<sup>22</sup> The image is registered to the susceptibility image rigidly, or by boundary-based registration when cortical surfaces are available, and the labels are transferred to the susceptibility grid with nearest-neighbour interpolation. The brain mask is the label mask dilated by 5 mm, which retains the CSF over the convexity. When no T1-weighted image is available, the susceptibility image is skull-stripped with SynthStrip<sup>19</sup> and segmented directly with SynthSeg; this fallback route gives coarser anatomy and is recorded.

**Tissue mask and pial geometry.** From the labels *L* and the brain mask *B*, we define the cortex *C*<sub>x</sub>, the set *W* of white-matter and deep-nucleus labels, CSF as brain-mask voxels outside labelled tissue, and the tissue mask

$$T=\operatorname{fill}\big(B\cap\{L>0\}\cap\neg\mathrm{CSF}\big),\tag{2}$$

where fill denotes three-dimensional hole filling. The boundary of *T* approximates the pial surface. For every voxel **x**, the signed distance to it is

$$d_p(\mathbf{x})=\operatorname{EDT}(\mathbf{x};T)-\operatorname{EDT}(\mathbf{x};\neg T),\tag{3}$$

where EDT(**x**; *M*) is the Euclidean distance in millimetres from **x** to the nearest voxel of *M*, computed with the anisotropic voxel spacing. *d*<sub>p</sub> is negative in tissue, positive in CSF and zero on the boundary (Figure 2b). The outward surface normal is

$$\mathbf{n}(\mathbf{x})=\frac{\nabla(G_{1\,\mathrm{mm}}*d_p)(\mathbf{x})}{\lVert\nabla(G_{1\,\mathrm{mm}}*d_p)(\mathbf{x})\rVert},\tag{4}$$

where *G*<sub>1 mm</sub> is a Gaussian kernel with a standard deviation of 1 mm.

**Registration quality.** Because the search band is defined relative to the labelled boundary, a registration error moves the band itself. The residual offset between the label boundary and the intensity edge of the susceptibility image is therefore estimated on every examination by an iterative robust rigid fit. An offset greater than 1.5 mm marks the examination as low confidence, and a failed registration stops the analysis before any candidate is produced.

## Candidate generation (ALBUS)

Candidate generation is deterministic and has no fitted parameters. Every constant below is fixed in the software.

**Step 1 — darkness relative to the local cortex.** Bright outliers are clipped at the 99.5th percentile of the brain, giving *I*<sub>c</sub>. Over cortical voxels with signal, *c* = {*I*<sub>c</sub>(**x**) : **x** ∈ *C*<sub>x</sub>, *I*(**x**) > 0}, a robust centre and scale are computed:

$$\mu=\operatorname{median}(c),\qquad s=1.4826\cdot\operatorname{median}\lvert c-\mu\rvert+10^{-6}.\tag{5}$$

The factor 1.4826 makes *s* a consistent estimate of the standard deviation for normally distributed intensities, while remaining insensitive to the dark tail produced by lesions. Because absolute intensity varies across the field of view, the centre is estimated locally by normalized Gaussian convolution over a reference mask *R*:

$$\operatorname{ref}_R(\mathbf{x})=\frac{\big[G_{10\,\mathrm{mm}}*(I_c\,\mathbb{1}_R)\big](\mathbf{x})}{\big[G_{10\,\mathrm{mm}}*\mathbb{1}_R\big](\mathbf{x})},\tag{6}$$

with the global median *μ* used wherever the denominator is 0.05 or less. Darkness is then expressed as a robust z-score in two passes:

$$z_1=\frac{I_c-\operatorname{ref}_{C_x}}{s},\qquad z=\frac{I_c-\operatorname{ref}_{C_x\cap\{z_1>-2\}}}{s}.\tag{7}$$

The second pass removes markedly dark cortex, including extensive cSS itself, from its own reference, which would otherwise raise the reference and make the lesion appear less dark. Naturally dark but regionally uniform cortex, such as the iron-rich motor strip, is not locally dark and remains in the reference. *z* is dimensionless and measured in robust standard deviations (Figure 2d).

**Step 2 — enhancement of thin dark lines.** A dark line is a valley of the intensity surface. Its local second-order structure is described by the scale-normalized Hessian

$$\mathbf{H}_\sigma(\mathbf{x})=\sigma^2\begin{pmatrix}\partial_{uu}&\partial_{uv}\\ \partial_{uv}&\partial_{vv}\end{pmatrix}(G_\sigma*I)(\mathbf{x}),\tag{8}$$

computed in each axial slice with eigenvalues *λ*<sub>1</sub> ≤ *λ*<sub>2</sub>. Across a dark line, intensity curves upward, so the eigenvalue across the line is large and positive. Along the line, intensity barely changes, so the other eigenvalue is close to zero. A blob gives two large eigenvalues, and a uniform region gives two small ones. The line measure of Sato and colleagues<sup>23</sup> exploits this pattern. Its multiscale response is the maximum over scales:

$$R(\mathbf{x})=\max_{\sigma\in\Sigma}\ \max\big(\lambda_2(\mathbf{H}_\sigma(\mathbf{x})),\,0\big),\qquad \Sigma=\{0.6,\,1.2,\,1.8\}\ \mathrm{mm},\tag{9}$$

with scales converted to pixels as *σ*<sub>px</sub> = max(0.5, *σ*<sub>mm</sub>/√(*v*<sub>x</sub>*v*<sub>y</sub>)) for in-plane voxel sizes *v*<sub>x</sub>, *v*<sub>y</sub>. Scales fixed in millimetres make the filter respond to the same physical line widths at every resolution. The filter is applied in two dimensions because the through-plane spacing of clinical susceptibility images is usually several times the in-plane spacing (Figure 2e). We use the scikit-image implementation, in which the exact eigenvalue normalization is that of the installed version.

**Step 3 — the pial search band.** cSS lies on the pial surface, so candidates are sought only in the band

$$Z_s=B\cap\{-3.5\ \mathrm{mm}\le d_p\le+4.0\ \mathrm{mm}\}\cap\neg W,\qquad Z=Z_s\setminus\mathrm{rim}_{3\,\mathrm{mm}},\tag{10}$$

where rim<sub>3 mm</sub> is the 3 mm layer at the brain-mask boundary, in which air–bone susceptibility artefacts dominate (Figure 2c). The band extends into the CSF to accommodate blooming and small registration offsets. To allow for labels that fall slightly on the white-matter side of the true boundary, generation also admits white-matter and deep-nucleus voxels within 4 mm of *Z*.

**Step 4 — hysteresis.** A cSS line typically has a very dark, ridge-like core with fainter extensions. Two voxel sets are therefore defined, using percentiles of the ridge response over the band:

$$\mathcal{S}=Z\cap\{z<-2.5\}\cap\{R>P_{85}(R\mid Z_s)\},\qquad \mathcal{W}=Z\cap\{z<-2.0\}\cap\{R>P_{80}(R\mid Z_s)\}.\tag{11}$$

Within each hemisphere, 𝒲 is divided into 26-connected components, and a component is retained only if it contains at least one voxel of 𝒮 (Figure 2f). Hysteresis thus keeps faint extensions only when they connect to a convincing core.

**Step 5 — objects, gates and definition rules.** Retained components closer than a gap *g* = min(max(3, 2*v*<sub>z</sub>), 4) mm are merged, where *v*<sub>z</sub> is the slice spacing. Groups larger than 40 mm are split back into their pieces, to prevent chains of vessels. Fragments of the same deposit are joined in a second pass when they share the same cortical region and lie within 5 mm.

Four generation gates then remove objects that cannot represent cSS:
- a volume below 25 mm³;
- a through-plane extent below two slices and below 2.4 mm;
- an elongation (ratio of the largest to the smallest principal axis) below 2 for single-piece objects;
- no cortical label nearby.

A catalogue of definition rules targets known mimics: veins, skull-base and air-interface artefacts, interhemispheric and falcine structures, ventricular structures and infratentorial objects (Supplementary Table S3). Only two rules remove objects: an object at least half of whose core is infratentorial (cSS is supratentorial by definition), and an object in contact with the ventricles. All other rules flag an object and move it later in the reading order, so that a possible lesion is never silently discarded by a heuristic. The surviving objects form the candidate set *G*(*I*, *A*) (Figure 2g).

**Step 6 — the definition score.** Candidates are ordered by a fixed multiplicative score that encodes the radiological definition of cSS:

$$s_4=\sqrt{\max(\mathrm{depth},0)}\cdot\big(0.25+\mathrm{surf}\big)\cdot\big(0.25+\mathrm{sheet}\big)\cdot\big(0.5+\alpha\big)\cdot\big(1+\mathrm{tram}\big)\cdot\prod_k\pi_k,\qquad \mathrm{surf}=\exp\!\Big[-\Big(\tfrac{\tilde d_p+0.5}{1.5}\Big)^{2}\Big].\tag{12}$$

Each factor corresponds to one element of the definition:
- *depth* = −mean<sub>**x**∈*c*</sub> *z*(**x**) is the darkness. Its square root damps its influence, because veins can be darker than cSS.
- *surf* is maximal for a median pial distance d̃<sub>p</sub> of −0.5 mm, that is, for an object just beneath the pial surface, and decays for objects deep in tissue or out in the CSF (Figure 2h).
- *sheet* = 1 − median |*λ*<sub>2</sub>|/|*λ*<sub>3</sub>| of the three-dimensional Hessian at scales of 0.8 and 1.6 mm. It is 0 for a tube and 1 for a sheet.
- *α* is the median alignment |**e**<sub>3</sub> · **n**| between the object's surface direction and the pial normal.
- *tram* is the fraction of normal walks from the object that cross the sulcus and find a dark opposite bank with brighter CSF in between.
- The *π*<sub>k</sub> are penalty factors: 0.5 in artefact-prone zones, 0.7 within 5 mm of the midline, 0.5 for objects extending more than 40 mm through-plane, and 0.3 for infratentorial objects.

Undefined terms take neutral values (*sheet* = *α* = 0.5, *tram* = 0). The additive constants keep any single factor from setting the score to zero, so a candidate that fails one element of the definition is ranked lower but not removed. *s*<sub>4</sub> is an ordering, not a probability.

## Candidate characterization (NOX)

**Measurements.** Each candidate is described by a vector **φ**(*c*) of 35 inputs: 29 image measurements in five domains and six acquisition descriptors (Supplementary Table S4). The image measurements are:
- *darkness*: mean and 10th-percentile *z*, the fraction with *z* < −3, contrast against a two-voxel ring, darkness relative to the same anatomical region, and uniformity along the long axis;
- *position relative to the surface*: median *d*<sub>p</sub>, the fractions on a sulcal bank, touching the surface and adjacent to CSF, sulcal depth, cortical fraction, contact with both hemispheres, skull proximity, craniocaudal position, and the tram-track fraction;
- *local shape*: the three-dimensional Hessian tube ratio;
- *global shape and size*: log volume, elongation, flatness, sphericity, tortuosity, layer thickness and line half-width;
- *vascular context*: continuation of the object as a vessel beyond its ends, branching of the connected vessel network, connection to medullary veins, and continuation outside the brain.

The acquisition descriptors (echo time, field strength, slice thickness and sequence type, with missingness indicators for echo time and field strength) are included so that the model can account for acquisition-dependent darkness and blooming. Each measurement is a closed-form function of the image, the labels and *d*<sub>p</sub>.

**Model.** The measurements are combined by L2-penalized logistic regression:

$$\ell_N(c)=\operatorname{logit}P(y=1\mid c)=\beta_0+\boldsymbol\beta^{\top}\tilde{\boldsymbol\varphi}(c),\qquad \tilde{\boldsymbol\varphi}=\frac{\boldsymbol\varphi_{\mathrm{imp}}-\mathbf{m}}{\mathbf{s}},\tag{13}$$

where missing values are replaced by training-set medians (**φ**<sub>imp</sub>), and **m** and **s** are training-set means and standard deviations. The coefficients maximize the weighted penalized log-likelihood

$$\mathcal{L}(\beta_0,\boldsymbol\beta)=\sum_i w_i\big[y_i\eta_i-\log(1+e^{\eta_i})\big]-\frac{\lambda}{2}\lVert\boldsymbol\beta\rVert^2,\qquad \eta_i=\beta_0+\boldsymbol\beta^{\top}\tilde{\boldsymbol\varphi}_i,\tag{14}$$

with the intercept unpenalized. The weight *w*<sub>i</sub> is the product of three factors:
- a class-balancing factor, 0.5/*π* for positives and 0.5/(1 − *π*) for negatives, where *π* is the training prevalence;
- a patient factor min(1, 20/*n*<sub>g</sub>), where *n*<sub>g</sub> is the patient's number of candidates, which limits the influence of examinations with many candidates;
- an inverse inclusion-probability factor where labels were sampled.

Equation 14 is concave and is maximized by iteratively reweighted least squares. With design matrix **A**, *μ*<sub>i</sub> = *σ*(*η*<sub>i</sub>), **V** = diag(*w*<sub>i</sub>*μ*<sub>i</sub>(1 − *μ*<sub>i</sub>)) and penalty matrix **P** = *λ* diag(0, 1, …, 1), each iteration solves

$$\big(\mathbf{A}^{\top}\mathbf{V}\mathbf{A}+\mathbf{P}\big)\,\boldsymbol\delta=\mathbf{A}^{\top}\mathbf{w}\odot(\mathbf{y}-\boldsymbol\mu)-\mathbf{P}\boldsymbol\theta,\qquad \boldsymbol\theta\leftarrow\boldsymbol\theta+t\,\boldsymbol\delta,\tag{15}$$

where the step *t* is halved until the objective does not decrease. The penalty *λ* is selected from nine values log-spaced between 10<sup>−2</sup> and 10<sup>3</sup> by the minimum mean weighted log loss over five patient-grouped inner folds of the training data, and the model is then refitted on all training rows. Because several measurements are correlated by construction, individual coefficients are not interpreted as independent effects.

## Image analysis (LUMOS)

**Surface-aligned patches.** The measurements of NOX are chosen by hand. LUMOS complements them by learning visual patterns directly from the image. For each candidate, a patch is resampled at 0.5 mm in a local frame defined by the candidate and the pial geometry:
- *u* runs along the candidate;
- *n* is the outward surface normal (Equation 4);
- *v* completes the frame within the surface.

Because the frame is anchored to the cortical surface, a subpial sheet and a vein in the CSF fall at different positions along *n* in every patch, whatever their orientation in the scanner.

Within the patch, intensity is expressed as *z* = clip((*I* − ref)/*s*, −8, 4), where ref is the median of the patch's cortical voxels outside the object and *s* is the cortical scale of Equation 5. From this, seven maps of 49 × 17 samples are formed on the (*u*, *n*) plane (24.5 × 8.5 mm):
- the minimum and the mean of *z* over the central band |*v*| ≤ 1.5 mm;
- the minimum over the central band |*u*| ≤ 4 mm on the (*v*, *n*) plane;
- the local fractions of cortex, CSF and white matter;
- the signed tissue-boundary distance along *n*.

Each intensity map is scaled by 1/4. The input **P**(*c*) therefore represents how darkness is distributed relative to the surface, which is the property that separates cSS from veins.

**Network.** Each network is a small convolutional network:

$$\mathbf{A}^{(1)}=\operatorname{ReLU}\big(\mathbf{W}^{(1)}*\mathbf{P}+\mathbf{b}^{(1)}\big),\quad \mathbf{Q}=\operatorname{maxpool}_{2\times2}\big(\mathbf{A}^{(1)}\big),\quad \mathbf{A}^{(2)}=\operatorname{ReLU}\big(\mathbf{W}^{(2)}*\mathbf{Q}+\mathbf{b}^{(2)}\big),\tag{16}$$

with 8 and 16 filters of size 3 × 3. Global average and global maximum pooling over the spatial positions give a 32-element vector **f** = [mean<sub>*u*,*n*</sub> **A**<sup>(2)</sup>, max<sub>*u*,*n*</sub> **A**<sup>(2)</sup>], and a linear layer gives the logit *ℓ* = **w**<sup>(3)⊤</sup>**f** + *b*<sup>(3)</sup>. The network has 1,713 parameters. Its receptive field after the second convolution is about 4 mm, and global maximum pooling lets it respond to the most cSS-like 4 mm sub-region anywhere in the patch. The small size is deliberate, given the number of labelled examinations available for training.

**Training.** The parameters minimize class-balanced binary cross-entropy with weight decay,

$$\mathcal{J}=-\frac{\sum_i w_i\big[y_i\log p_i+(1-y_i)\log(1-p_i)\big]}{\sum_i w_i}+\frac{\lambda}{2}\sum\lVert\mathbf{W}\rVert^2,\qquad p_i=\sigma(\ell_i),\ \lambda=10^{-4},\tag{17}$$

with Adam optimization (learning rate 3 × 10<sup>−3</sup>, batch size 64, at most 40 epochs). Early stopping is applied after six epochs without improvement on a validation set formed by 20 % of the training *patients*. During training, patches are augmented by flips along *u*, in-plane rotations within ±15°, smooth intensity gain variation and, with probability 0.3, simulated coarser sampling.

**Ensemble.** Three networks are trained with different random seeds. The image log-odds is the mean over the members and their flips along *u*:

$$\ell_L(c)=\frac{1}{2K}\sum_{k=1}^{K}\big[f_k(\mathbf{P}(c))+f_k(\mathbf{P}^{\leftrightarrow u}(c))\big],\qquad K=3,\tag{18}$$

and the standard deviation over these 2*K* logits is recorded as a measure of uncertainty.

## Integration (Percival)

**Out-of-fold inputs.** If a component's own predictions on its training data were used to train the meta-model, the meta-model would learn the component's overfitting. Integration therefore uses stacked generalization.<sup>24</sup> For every training candidate, the component outputs entering the meta-model are out-of-fold predictions: they are produced by component models fitted on patient-grouped folds that exclude the candidate's patient, and averaged over five fold seeds. For new examinations, the components are refitted on all training data.

**Monotone recalibration of the detector score.** The fixed score *s*<sub>4</sub> is placed on the log-odds scale by

$$g(s_4)=\alpha+\beta\log(s_4+0.05),\qquad \beta\ge10^{-3},\tag{19}$$

fitted by logistic regression with the slope constrained to be positive. The constraint guarantees that recalibration cannot reverse the ordering produced by the detector (Figure 2i).

**Meta-model.** The meta-model *m* is a penalized logistic regression, fitted exactly as in Equations 13–15, on the vector

$$\mathbf{x}=\big[\,g(s_4),\ \ell_N,\ \ell_L,\ \delta_N,\ \delta_L,\ \operatorname{SD}(\boldsymbol\ell),\ \max\boldsymbol\ell-\min\boldsymbol\ell\,\big],\tag{20}$$

where **ℓ** is the vector of available component log-odds, and *δ*<sub>N</sub> and *δ*<sub>L</sub> indicate that a component's output is missing. The indicators let a missing output be treated as absent evidence, never as negative evidence. The two disagreement terms let the meta-model lower its confidence when the components disagree.

**Calibration.** The meta-model log-odds *u* = *m*(**x**) is mapped to a probability by logistic calibration fitted on out-of-fold predictions:

$$S(c)=\sigma(a+b\,u),\tag{21}$$

where a common slope *b* is estimated across folds with one intercept per fold and a ridge penalty of 1 on the slope, and the intercept *a* is then refitted with *b* fixed. *S* is the score that orders the reading list.

**Review thresholds.** Two thresholds divide the list into review bands. They are chosen by patient-level bootstrap (200 replicates):
- the lower threshold is the more conservative of the point estimate and the 10th bootstrap percentile of the highest threshold that keeps sensitivity at 0.95 or above;
- the upper threshold is the more conservative of the point estimate and the 90th percentile of the lowest threshold that keeps specificity at 0.90 or above.

## Theoretical properties of the score

Composing Equations 1–21 gives the following properties, which hold by construction and do not depend on data:

1. **Conditioning on generation.** *S* exists only for *c* ∈ *G*(*I*, *A*). Lesion-level sensitivity is bounded above by the generation sensitivity, and no downstream component can raise that bound.
2. **Order preservation for the detector.** If ℓ<sub>N</sub> and ℓ<sub>L</sub> are held fixed, *S* is monotone in *s*<sub>4</sub> whenever the meta-model coefficient on *g*(*s*<sub>4</sub>) is positive, because *g* is increasing (Equation 19) and *σ* is increasing.
3. **Explicit treatment of absence.** A missing component output enters through its own indicator, not through an imputed negative log-odds. The effect of absence is therefore learned through a separate coefficient, rather than being imposed as negative evidence.
4. **Locality.** Every input to *S* is computed from the candidate and its neighbourhood (Equations 7, 12, 13 and 16). The score of one candidate does not depend on the other candidates of the examination, except through the examination-level cortical scale *s* and the band percentiles of Equation 11.
5. **Meaning of the score.** *S* is a calibrated, candidate-level probability that a proposed object is cSS. It is not an examination-level diagnosis and not a multifocality grade. Examination-level summaries, such as the maximum candidate score, are orderings, not probabilities.
6. **Explicit acquisition dependence.** Through Equation 7, *z* depends on the cortical scale of the examination. Through blooming, volume and darkness depend on field strength and echo time. These dependencies are made explicit to NOX through the acquisition descriptors, and they remain a source of between-scanner variation.

## Implementation

Percival is implemented in Python. The learning components use NumPy without external machine-learning libraries, and anatomical processing uses FreeSurfer 8.2.0. Every run writes a manifest with input hashes, parameters, software versions and the detector build, and models are versioned with content-hashed dataset manifests. [AUTHOR CONFIRMATION REQUIRED: code- and data-availability statement.]

---

## Figure legends

**Figure 1. Architecture of Percival.** For each examination, the susceptibility image (SWI or T2\*-GRE) and the T1-weighted image are preprocessed to place anatomical labels on the native susceptibility grid and to compute the signed pial distance *d*<sub>p</sub> and the surface normal **n** (Equations 2–4). Candidate generation (ALBUS) is deterministic and proposes candidates *c*<sub>1</sub>, …, *c*<sub>K</sub>, each with a definition score *s*<sub>4</sub> (Equations 5–12). For every candidate, three outputs are computed: the monotonically recalibrated detector score *g*(*s*<sub>4</sub>) (Equation 19), the characterization log-odds *ℓ*<sub>N</sub> from 35 inputs (NOX; Equations 13–15) and the image log-odds *ℓ*<sub>L</sub> from a surface-aligned patch (LUMOS; Equations 16–18). Integration (Percival) combines them, using out-of-fold predictions, in a stacked logistic meta-model with missingness and disagreement terms, and calibrates the result to the candidate score *S* (Equations 20–21), which orders the list presented to the reader. A lesion that is not proposed by candidate generation receives no score. Images are from a synthetic phantom.

**Figure 2. The computations of candidate generation and scoring, illustrated on a synthetic image.** (a) Synthetic susceptibility image (0.5 mm pixels) containing cortical superficial siderosis lining both banks of a sulcus (tram-track), a surface vein in the CSF and a vein cross-section in a neighbouring sulcus. (b) Signed pial distance *d*<sub>p</sub>, with the pial boundary in black (Equation 3). (c) Search band, with the 3 mm rim excluded (Equation 10). (d) Darkness z-score within the band (Equations 5–7). (e) Multiscale Hessian ridge response (Equations 8–9). (f) Hysteresis: strong seeds in yellow and weak voxels in blue (Equation 11). (g) The resulting candidates. Both veins are proposed together with the cSS, which illustrates why characterization and image analysis are needed to rank them. (h) The surface term of the definition score as a function of the median pial distance (Equation 12). (i) Monotone recalibration of the detector score for three slopes (Equation 19). The phantom is synthetic and contains no patient data; panels a–g were computed with simplified two-dimensional versions of the equations, for illustration only.

---

## References (new in the Methods; numbering continues from the Introduction)

19. Hoopes A, Mora JS, Dalca AV, Fischl B, Hoffmann M. SynthStrip: skull-stripping for any brain image. Neuroimage. 2022;260:119474. doi:10.1016/j.neuroimage.2022.119474
20. Billot B, Greve DN, Puonti O, et al. SynthSeg: segmentation of brain MRI scans of any contrast and resolution without retraining. Med Image Anal. 2023;86:102789. doi:10.1016/j.media.2023.102789
21. Fischl B. FreeSurfer. Neuroimage. 2012;62:774-781. doi:10.1016/j.neuroimage.2012.01.021
22. Destrieux C, Fischl B, Dale A, Halgren E. Automatic parcellation of human cortical gyri and sulci using standard neuroanatomical nomenclature. Neuroimage. 2010;53:1-15. doi:10.1016/j.neuroimage.2010.06.010
23. Sato Y, Nakajima S, Shiraga N, et al. Three-dimensional multi-scale line filter for segmentation and visualization of curvilinear structures in medical images. Med Image Anal. 1998;2:143-168. doi:10.1016/s1361-8415(98)80009-1
24. Wolpert DH. Stacked generalization. Neural Netw. 1992;5:241-259. doi:10.1016/S0893-6080(05)80023-1
