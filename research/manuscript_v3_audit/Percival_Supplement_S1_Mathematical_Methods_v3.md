# Supplement S1. Mathematical methods with worked examples

*Companion to Percival_Intro_Methods_v3 (version 3.0). Equation numbers in this supplement are S1–S26. Reference numbers refer to the main-text reference list.*

This section describes how Percival turns a susceptibility-weighted image into a ranked list of possible cSS lesions. Each step is given as an equation, followed by an explanation in plain words and, where it helps, a worked example. Numbers in the examples are illustrative and chosen for easy arithmetic; they are not patient data.

### 1 Physical Basis

Hemosiderin, the iron-storage product left after bleeding, is paramagnetic: it is slightly magnetized by the scanner's main field $B_0$ and distorts that field in and around the deposit. Protons in a distorted field precess at slightly different speeds, fall out of step, and the voxel loses signal faster. On a gradient-echo acquisition at echo time $\mathrm{TE}$, the signal of a voxel decays approximately as

EQSTART${\displaystyle S(\mathrm{TE}) \;\propto\; e^{-\mathrm{TE}/T_2^{*}},}$EQNUM(S1)

where $T_2^{*}$ is the effective transverse relaxation time. Iron shortens $T_2^{*}$, so the signal falls and the deposit looks dark. Susceptibility-weighted imaging (SWI) adds the phase of the signal, which the same iron also shifts, to make the darkness more conspicuous^9^.

*In plain words:* the longer we wait before reading the signal (longer $\mathrm{TE}$), and the more iron there is (shorter $T_2^{*}$), the darker the voxel. For example, if $\mathrm{TE}=20$ ms, a voxel with $T_2^{*}=40$ ms keeps $e^{-0.5}\approx61\%$ of its signal, whereas a voxel with $T_2^{*}=10$ ms keeps only $e^{-2}\approx14\%$.

Four practical consequences shaped the design of Percival.

1.  *Darkness is relative.* The brightness of a voxel also depends on coil position, field strength and echo time, so a fixed intensity cut-off cannot work. Percival measures darkness against the surrounding cortex of the same patient (Section 4.1).

2.  *cSS is a thin sheet on the brain surface*^2^. In a single slice it appears as a thin curved line along a sulcus, and as a double line ("tram-track") when both banks of the sulcus are coated. Percival therefore looks for thin dark lines in a band around the pial surface (Sections 4.2–4.3).

3.  *Apparent size depends on the scanner.* The field distortion extends beyond the deposit ("blooming") and grows with field strength, echo time and voxel size^11,10^. Distances in Percival are therefore set in millimetres, and scanner settings are given to the learned components.

4.  *Veins are dark too.* Deoxygenated blood is also paramagnetic^2,11^. Veins differ from cSS mainly in shape and position: they are tubes running in the CSF or crossing the cortex and connect into networks. These differences are measured (Section 5) and learned from the image (Section 6).

### 2 Architecture

Percival works in two stages. The first stage proposes a list of suspicious objects ("candidates"); the second stage gives each candidate a probability of being cSS.

Let $I$ be the susceptibility image on its original voxel grid $\Omega$, and $A$ the anatomy (brain regions) aligned to it. The first stage is a function

$$G:(I,A)\longmapsto\{c_1,\dots,c_K\},\qquad c_k\subset\Omega ,$$

which returns $K$ candidates, each a connected group of voxels. Each candidate then receives three numbers from three independent components: a rule-based detector score $s_4(c)$ (ALBUS, Section 4), and two log-odds, $\ell_N(c)$ from a measurement-based model (NOX, Section 5) and $\ell_L(c)$ from a small image network (LUMOS, Section 6). These are combined into one probability:

EQSTART${\displaystyle S(c)=\sigma\left(a+b\,m\left(g(s_4(c)),\,\ell_N(c),\,\ell_L(c)\right)\right),\qquad \sigma(u)=\frac{1}{1+e^{-u}},}$EQNUM(S2)

where $g$ puts the detector score on a log-odds scale (equation S23), $m$ is the combining model (equation S24), and $a,b$ are calibration constants (equation S25).

*In plain words:* each component gives an opinion on the log-odds scale; the combining model weighs the three opinions; and the logistic function $\sigma$ converts the result into a probability between 0 and 1. Log-odds are used because they add naturally: $\sigma(0)=0.50$, $\sigma(1)=0.73$, $\sigma(2)=0.88$ and $\sigma(3)=0.95$, so each extra unit of agreeing evidence pushes the probability further towards certainty, while a negative value pushes it down ($\sigma(-2)=0.12$).

Main-text Figures 1 and 2 show the architecture and the computations of Section 4.


### 3 Preprocessing

The image is analysed on its original grid without resampling, so that thin lesions are not blurred. Examinations whose slices are not axial are not analysed, and a tilt of more than $20^\circ$ lowers the quality rating. When a T1-weighted image from the same session is available, it is segmented with SynthSeg^16^ or FreeSurfer^17^ (FreeSurfer also provides the Destrieux atlas of cortical regions^18^), aligned to the susceptibility image, and its labels $L$ are copied onto the susceptibility grid. The brain mask $B$ is the labelled brain enlarged by 5 mm. Without a T1 image, the susceptibility image is skull-stripped with SynthStrip^19^ and segmented directly.

Percival then needs to know, for every voxel, how far it lies from the brain surface. Let $C_x$ be the cortical labels, $W$ the white-matter and deep-grey labels, and $\mathrm{CSF}$ the part of the brain mask without a tissue label. The tissue mask is

EQSTART${\displaystyle T=\mathop{\mathrm{fill}}\left(B\cap\{L>0\}\cap\neg\mathrm{CSF}\right),}$EQNUM(S3)

that is, all labelled tissue with holes filled. Writing $\mathop{\mathrm{EDT}}(\bm x;M)$ for the distance in millimetres from voxel $\bm x$ to the nearest voxel of a mask $M$, the *signed pial distance* is

EQSTART${\displaystyle d_p(\bm x)=\mathop{\mathrm{EDT}}(\bm x;T)-\mathop{\mathrm{EDT}}(\bm x;\neg T),}$EQNUM(S4)

and the direction pointing out of the brain at each voxel is

EQSTART${\displaystyle \bm n(\bm x)=\frac{\nabla(G_{1\,\mathrm{mm}}*d_p)(\bm x)}{\lVert\nabla(G_{1\,\mathrm{mm}}*d_p)(\bm x)\rVert}.}$EQNUM(S5)

*In plain words:* $d_p$ is a ruler laid across the cortical surface. It is negative inside the brain, zero on the pial surface and positive in the CSF. For example, $d_p=-2$ mm means "2 mm deep to the surface" and $d_p=+1$ mm means "1 mm out in the sulcal CSF". The vector $\bm n$ is the arrow pointing from the brain towards the CSF, computed after light smoothing ($G_{1\,\mathrm{mm}}$) so that it does not jump from voxel to voxel.

Because the search band of Section 4.3 is defined by this ruler, a misaligned T1 image would shift the band itself. Percival therefore checks, on every examination, how far the anatomical surface lies from the intensity edge in the susceptibility image. A residual offset above 1.5 mm marks the examination as low-confidence, and a failed alignment stops the analysis before any candidate is produced.

### 4 Candidate Generation (ALBUS)

ALBUS is a fixed set of rules with no training: the same image always gives the same candidates. It asks three questions of each voxel: is it dark compared with nearby cortex, is it part of a thin line, and is it near the surface?

#### 4.1 Darkness relative to the local cortex

First, very bright outliers are capped at the 99.5th percentile of the brain, giving the image $I_c$. From all cortical voxels, Percival computes a typical cortical intensity $\mu$ and a typical spread $s$:

EQSTART${\displaystyle \mu=\mathop{\mathrm{median}}(c),\qquad s=1.4826\,\mathop{\mathrm{median}}\lvert c-\mu\rvert+10^{-6}.}$EQNUM(S6)

The median and the median absolute deviation (MAD) are used instead of the mean and standard deviation because they ignore extreme values: even if up to half of the cortical voxels were dark lesions, $\mu$ and $s$ would still describe normal cortex. The factor 1.4826 makes $s$ equal to the ordinary standard deviation when the data are normally distributed (for normal data, half of all values lie within 0.6745 standard deviations of the median, and $1/0.6745\approx1.4826$).

Brightness varies across the head, so each voxel is compared with the cortex *near it* rather than with the whole brain. The local reference is a weighted average of cortical intensity within roughly 10 mm:

EQSTART${\displaystyle \mathrm{ref}_R(\bm x)=
\begin{cases}
\dfrac{[G_{10\,\mathrm{mm}}*(I_c\mathbb{1}_R)](\bm x)}{[G_{10\,\mathrm{mm}}*\mathbb{1}_R](\bm x)}, & [G_{10\,\mathrm{mm}}*\mathbb{1}_R](\bm x)>0.05,\\[8pt]
\mu, & \text{otherwise}.
\end{cases}}$EQNUM(S7)

Here $R$ is the set of reference voxels, and the division ensures that only reference voxels contribute to the average; where there is too little nearby cortex, the global value $\mu$ is used instead. The darkness of each voxel is then expressed as a $z$-score, in two passes:

EQSTART${\displaystyle z_1=\frac{I_c-\mathrm{ref}_{C_x}}{s},\qquad
z=\frac{I_c-\mathrm{ref}_{C_x\cap\{z_1>-2\}}}{s}.}$EQNUM(S8)

*In plain words:* $z$ says how many "typical spreads" a voxel is darker than the cortex around it. The second pass recomputes the reference after removing cortex that was already clearly dark ($z_1\le-2$). This matters in patients with extensive cSS: without it, the dark lesions would pull down their own reference and hide themselves.

*Example.* Suppose cortical intensities have median $\mu=100$ and MAD $10$. Then $s=1.4826\times10\approx14.8$. A voxel of intensity 60 in a region whose local cortex averages 100 has $z=(60-100)/14.8\approx-2.7$: it is 2.7 typical spreads darker than its neighbourhood. A region of uniformly darker cortex, such as the iron-rich motor strip, is dark everywhere locally, so its voxels are compared with similar neighbours and do not stand out.

#### 4.2 Enhancement of thin dark lines

Darkness alone also picks up blobs (microbleeds) and broad shading. To favour thin lines, Percival measures the local curvature of the intensity in each axial slice. With in-plane coordinates $(u,v)$ and the image smoothed at scale $\sigma$ ($G_\sigma*I$), the matrix of second derivatives (the Hessian) is

EQSTART${\displaystyle \bm H_\sigma(\bm x)=\sigma^2\begin{pmatrix}\partial_{uu}&\partial_{uv}\\ \partial_{uv}&\partial_{vv}\end{pmatrix}(G_\sigma*I)(\bm x),}$EQNUM(S9)

with eigenvalues $\lambda_1\le\lambda_2$. The line response^20^ is

EQSTART${\displaystyle R(\bm x)=\max_{\sigma\in\Sigma}\ \max\left(\lambda_2(\bm H_\sigma(\bm x)),0\right),\qquad \Sigma=\{0.6,\,1.2,\,1.8\}\ \mathrm{mm}.}$EQNUM(S10)

On images with large voxels the smoothing is never allowed to fall below half a voxel ($\sigma_{\mathrm{px}}=\max(0.5,\sigma_{\mathrm{mm}}/\sqrt{v_xv_y})$ for in-plane voxel sizes $v_x,v_y$).

*In plain words:* the two eigenvalues describe how sharply the intensity bends in the two directions. Across a dark line the intensity dips and rises again (strong bending, large $\lambda_2$); along the line it barely changes ($\lambda_1\approx0$). A round blob bends strongly in both directions, and flat tissue in neither, so $R$ is high mainly on line-like structures.

*Why three scales.* For a dark line of depth $D$ and half-width $w$, the response at the centre of the line can be worked out exactly: $\lambda_2(\sigma)=D\,w\,\sigma^2/(\sigma^2+w^2)^{3/2}$, which is largest when $\sigma=\sqrt2\,w$. The three scales therefore "tune in" to lines of half-width about 0.42, 0.85 and 1.27 mm, i.e. lines roughly 1, 2 and 2.5 mm wide. A cSS line 1 mm wide (half-width 0.5 mm) is best matched by $\sigma=\sqrt2\times0.5\approx0.71$ mm, close to the smallest scale. Because the scales are fixed in millimetres, the same physical widths are targeted on every scanner.

#### 4.3 Search band and hysteresis

cSS lies on the brain surface, so the search is limited to a band around it:

EQSTART${\displaystyle Z_s=B\cap\{-3.5\ \mathrm{mm}\le d_p\le4.0\ \mathrm{mm}\}\cap\neg W,\qquad
Z=Z_s\setminus\{\bm x\in B:\mathop{\mathrm{EDT}}(\bm x;\neg B)<3\ \mathrm{mm}\}.}$EQNUM(S11)

*In plain words:* the band runs from 3.5 mm inside the pial surface to 4 mm out into the CSF, excludes white matter and deep grey matter, and excludes the outer 3 mm rim of the brain mask, where skull and air cause artefacts. Voxels of white matter within 4 mm of the band may still join a candidate, so that a lesion touching white matter is not cut in half.

Within the band, voxels must be both dark and line-like. Two thresholds are used, a strict one and a lenient one:

EQSTART${\displaystyle \mathcal S=Z\cap\{z<-2.5\}\cap\{R>P_{85}\},\qquad
\mathcal W=Z\cap\{z<-2.0\}\cap\{R>P_{80}\},}$EQNUM(S12)

where $P_{85}$ and $P_{80}$ are the 85th and 80th percentiles of the line response within the band. A connected group of lenient ("weak") voxels is kept only if it contains at least one strict ("strong") voxel; groups are formed separately in each hemisphere.

*In plain words:* this "hysteresis" rule is like tracing a faint line on paper: you start from a point you are sure of and follow the line while it remains reasonably visible. A faint stretch of cSS is kept because it is attached to a convincing part; an isolated faint dark spot is discarded.

Neighbouring pieces closer than 3–4 mm (depending on slice spacing) are merged, merges that would create an object longer than 40 mm are undone, and fragments in the same cortical region within 5 mm are joined. Objects are removed if they are smaller than 25 mm$^3$, cover fewer than two slices or 2.4 mm through-plane, are not elongated (single pieces), or have no cortex nearby. Of the remaining rules of the cSS definition (Supplementary Table S3), only two remove objects: at least 50% of the core lying below the tentorium, and contact with the ventricles. All other rules only flag the candidate and move it down the list.

#### 4.4 Definition score

Each candidate receives a score that reflects how well it fits the radiological definition of cSS:

EQSTART${\displaystyle s_4=\sqrt{\max(\mathrm{depth},0)}\,\left(0.25+\mathrm{surf}\right)\left(0.25+\mathrm{sheet}\right)\left(0.5+\alpha\right)\left(1+\mathrm{tram}\right)\prod_k\pi_k.}$EQNUM(S13)

The terms are:

-   $\mathrm{depth}$: the average darkness $-z$ of the candidate. The square root damps it, because veins are often darker than cSS and darkness alone should not dominate.
-   $\mathrm{surf}$: closeness to the brain surface (equation S14).
-   $\mathrm{sheet}$: how sheet-like the object is in three dimensions (0 = tube or blob, 1 = flat sheet).
-   $\alpha$: how well the sheet lies parallel to the surface (0 = perpendicular, 1 = parallel).
-   $\mathrm{tram}$: the fraction of probe lines, drawn along the surface normal, that find a matching dark line on the opposite bank of the sulcus with brighter CSF in between, i.e. a tram-track.
-   $\pi_k$: penalties of 0.5 near artefacts, 0.7 within 5 mm of the midline, 0.5 for a through-plane extent above 40 mm, and 0.3 below the tentorium.

When a term cannot be computed, a neutral value is used ($\mathrm{sheet}=\alpha=0.5$, $\mathrm{tram}=0$). The surface term is

EQSTART${\displaystyle \mathrm{surf}=\exp\!\left[-\left(\frac{\tilde d_p+0.5}{1.5}\right)^{2}\right],}$EQNUM(S14)

where $\tilde d_p$ is the median signed pial distance of the candidate. It equals 1 for a candidate centred 0.5 mm below the surface, where cSS is expected; it falls to one half at 1.25 mm from that point (for example, 0.75 mm out in the CSF), and to about 0.06 at 2.5 mm from it (3 mm deep in the cortex, or 2 mm out in the CSF).

The constants 0.25, 0.5 and 1 added to each term mean that no single weak feature can bring the score to zero: a candidate that fails one part of the definition is ranked lower, not discarded.

*Example.* A cSS-like candidate with depth 4, centred at the expected depth ($\mathrm{surf}=1$), sheet-like ($\mathrm{sheet}=0.8$), parallel to the surface ($\alpha=0.9$), with a tram-track found in half the directions ($\mathrm{tram}=0.5$) and no penalties scores $s_4=2\times1.25\times1.05\times1.4\times1.5\approx5.5$. A darker vein (depth 6) running 2 mm out in the CSF ($\mathrm{surf}\approx0.06$), tube-like ($\mathrm{sheet}=0.3$), oblique ($\alpha=0.3$) and without a tram-track scores $s_4=2.45\times0.31\times0.55\times0.8\times1\approx0.34$. Although the vein is darker, the cSS-like candidate ranks about 16 times higher. The score $s_4$ is a ranking, not a probability; it is converted to a probability in Section 7.

### 5 Candidate Characterization (NOX)

NOX describes each candidate with numbers a radiologist would recognize and learns from labelled examples how much each number counts. Each candidate has 35 inputs: 29 image measurements in five groups (darkness, position relative to the surface, local shape, overall shape and size, and relation to veins; Supplementary Table S4) and six descriptors of the acquisition. Missing values are replaced by the training median, and each input is standardized ($\tilde{\bm\varphi}$: training mean subtracted, divided by training standard deviation), so that all inputs are on a comparable scale. The model is a logistic regression:

EQSTART${\displaystyle \ell_N(c)=\mathop{\mathrm{logit}}P(y=1\mid c)=\beta_0+\bm\beta^{\top}\tilde{\bm\varphi}(c),\qquad\tilde{\bm\varphi}=(\bm\varphi_{\mathrm{imp}}-\bm m)\oslash\bm s .}$EQNUM(S15)

*In plain words:* the log-odds that a candidate is cSS is a weighted sum of its standardized measurements. A positive weight $\beta_j$ means that a higher value of measurement $j$ makes cSS more likely. For example, if the only non-zero weight were 0.8 for "parallel to the surface", a candidate one standard deviation above average on that measurement would have its odds multiplied by $e^{0.8}\approx2.2$.

The weights are chosen to maximize

EQSTART${\displaystyle \mathcal L(\bm\theta)=\sum_i w_i\left[y_i\eta_i-\log(1+e^{\eta_i})\right]-\frac\lambda2\lVert\bm\beta\rVert^2,\qquad \eta_i=\bm a_i^{\top}\bm\theta,\ \bm\theta=(\beta_0,\bm\beta).}$EQNUM(S16)

The first part rewards weights that give high probability to true cSS ($y_i=1$) and low probability to other candidates ($y_i=0$). The second part, the penalty, discourages large weights; with 35 correlated inputs this prevents the model from over-fitting the training data. Each training candidate has a weight $w_i$ made of three parts:

-   *Class balance*, $0.5/\pi$ for cSS and $0.5/(1-\pi)$ for other candidates, where $\pi$ is the proportion of cSS. If 10% of candidates are cSS, each cSS candidate counts $0.5/0.1=5$ times and each other candidate $0.5/0.9\approx0.56$ times, so that both groups contribute equally.
-   *Patient cap*, $\min(1,20/n_g)$ for a patient with $n_g$ candidates, so that no single patient dominates. A patient with 100 candidates has each one counted 0.2 times, i.e. 20 in total.
-   *Sampling correction* $\omega_i$, the inverse probability that the candidate was selected for labelling.

With a positive penalty and enough varied training data containing both classes, this objective has exactly one best solution, so the result does not depend on where the fitting starts. It is found by Newton's method (iteratively reweighted least squares):

EQSTART${\displaystyle (\bm A^\top\bm V\bm A+\bm P)\,\bm\delta=\bm A^\top\left(\bm w\odot(\bm y-\bm\mu)\right)-\bm P\bm\theta,\qquad \bm\theta\leftarrow\bm\theta+t\,\bm\delta,}$EQNUM(S17)

where each step $\bm\delta$ moves the weights towards the best solution, and the step length $t$ is halved whenever a full step would make the fit worse.

The strength of the penalty $\lambda$ is chosen by cross-validation, keeping all candidates of a patient in the same fold:

EQSTART${\displaystyle \lambda^\star=\arg\min_{\lambda\in\Lambda}\ \frac15\sum_{f=1}^{5}\frac{-\sum_{i\in f}w_i\left[y_i\log\hat p_i^{(-f)}+(1-y_i)\log(1-\hat p_i^{(-f)})\right]}{\sum_{i\in f}w_i}.}$EQNUM(S18)

*In plain words:* the training patients are split into five groups. For each penalty value on a logarithmic grid between 0.01 and 1000, the model is fitted on four groups and tested on the fifth, in turn; the penalty that predicts the held-out patients best (lowest log loss) is kept, and the model is refitted on all training patients. Because many inputs are related by construction, the individual weights are not interpreted as independent effects.

### 6 Image Analysis (LUMOS)

*Status: implemented, trained and evaluated by cross-validation; not an input to the Percival Score in the current configuration (frozen-v1) until it passes a paired re-admission test. The software also contains a three-channel variant (1,425 parameters).*


LUMOS looks at the image around each candidate directly, rather than at pre-defined measurements, and can therefore learn patterns that are hard to describe in words.

*The image patch.* For each candidate, a small image patch is resampled at 0.5 mm in a frame attached to the brain surface: $u$ runs along the candidate, $n$ points out of the brain (equation S5), and $v$ completes the frame. Intensities are converted into local $z$-scores (as in Section 4.1, limited to $-8$ to $+4$). The patch covers $24.5\times8.5$ mm on the $(u,n)$ plane and has seven channels: the darkest and mean $z$ across a 3 mm slab; the darkest $z$ in the perpendicular plane; the proportions of cortex, CSF and white matter; and the signed distance to the surface. The input is thus $\bm P(c)\in\mathbb{R}^{7\times49\times17}$.

*Why this frame matters.* Because the patch is aligned to the surface, cSS always appears as a horizontal band at the same height in the patch, just inside the surface, whatever its orientation in the scanner. A vein in the CSF appears higher up, and a vein crossing the cortex appears as a vertical streak. The network only has to learn these positions once.

*The network.* LUMOS is a deliberately small convolutional neural network:

EQSTART${\displaystyle \bm A^{(1)}=\mathop{\mathrm{ReLU}}\left(\bm W^{(1)}*\bm P+\bm b^{(1)}\right),\quad
\bm Q=\mathrm{maxpool}_{2\times2}\left(\bm A^{(1)}\right),\quad
\bm A^{(2)}=\mathop{\mathrm{ReLU}}\left(\bm W^{(2)}*\bm Q+\bm b^{(2)}\right).}$EQNUM(S19)

*In plain words:* the first layer slides 8 small $3\times3$ filters over the patch, each detecting a simple local pattern such as an edge or a dark spot; $\mathrm{ReLU}$ keeps only positive responses. Max-pooling halves the resolution by keeping the strongest response in each $2\times2$ block. The second layer combines these into 16 more complex patterns, each covering $4\times4$ mm of the patch. For each of the 16 patterns, the average and the maximum over the patch are taken (32 numbers), and a weighted sum of these gives the output log-odds $f(\bm P)$. Taking the maximum lets the network respond to the most cSS-like 4 mm region anywhere in the patch. The whole network has 1,713 adjustable numbers ($7\times9\times8+8=512$ in the first layer, $8\times9\times16+16=1{,}168$ in the second and $33$ in the output), far fewer than typical imaging networks, which limits over-fitting.

*Training.* The network is trained to minimize

EQSTART${\displaystyle \mathcal J=-\frac{\sum_i w_i\left[y_i\log p_i+(1-y_i)\log(1-p_i)\right]}{\sum_iw_i}+\frac{\lambda}{2}\sum\lVert\bm W\rVert^2,\qquad p_i=\sigma(f(\bm P_i)),\ \lambda=10^{-4}.}$EQNUM(S20)

This is the same idea as equation S16: penalize confident wrong answers, weight the two classes equally, and keep the filter weights small. Training uses the Adam optimizer (learning rate $3\times10^{-3}$, batches of 64 patches, at most 40 passes through the data) and stops early when performance on 20% of the training *patients*, held aside, has not improved for six passes. During training, patches are randomly flipped, rotated by up to $15^\circ$, made slightly brighter or darker, and blurred to imitate coarser scanners, so that the network does not rely on these incidental differences.

*Averaging.* Three networks are trained from different random starting points. Each looks at the patch and at its mirror image along $u$, and the six outputs are averaged:

EQSTART${\displaystyle \ell_L(c)=\frac1{2K}\sum_{k=1}^{K}\left[f_k\left(\bm P(c)\right)+f_k\left(\bm P^{\leftrightarrow u}(c)\right)\right],\qquad K=3.}$EQNUM(S21)

Averaging several opinions is more stable than relying on one, and the spread of the six outputs is recorded as a measure of uncertainty.

### 7 Integration (Percival)

The final step combines the three opinions into one calibrated probability.

*Honest training inputs.* A component evaluated on its own training data looks better than it really is. The combining model must therefore learn from component outputs on patients that the component did *not* see during training. For training candidate $i$:

EQSTART${\displaystyle \hat\ell_i=\frac15\sum_{r=1}^{5}h^{(-f_r(i))}(x_i),}$EQNUM(S22)

where $h^{(-f)}$ is the component trained without the fold containing patient $i$, and the result is averaged over five different random splits into folds^21^. This is known as stacking. For new examinations, each component is retrained on all training data.

*Putting the detector score on the log-odds scale.* The ALBUS score $s_4$ is a ranking rather than a log-odds, so it is transformed:

EQSTART${\displaystyle g(s_4)=\alpha+\beta\log(s_4+0.05),\qquad\beta\ge10^{-3}.}$EQNUM(S23)

The logarithm compresses large scores (going from 1 to 10 counts as much as going from 0.1 to 1), and the constraint $\beta>0$ guarantees that a higher ALBUS score always means higher log-odds. The small constant 0.05 avoids the logarithm of zero.

*Combining.* The combining model is a penalized logistic regression, fitted as in equations S15–S18, applied to seven inputs:

EQSTART${\displaystyle \bm x=\left[\,g(s_4),\ \ell_N,\ \ell_L,\ \delta_N,\ \delta_L,\ \mathop{\mathrm{SD}}(\bm\ell),\ \max\bm\ell-\min\bm\ell\,\right].}$EQNUM(S24)

In the current configuration LUMOS is not admitted, so $\ell_L$ and $\delta_L$ are absent. The inputs are the available opinions; two indicators $\delta_N,\delta_L$ that equal 1 when NOX or LUMOS could not produce an output; and two measures of how much the available opinions disagree (their standard deviation and range). When a component is missing, its opinion is not replaced by a guessed value: it is left out, and the model uses the learned effect of "this information is missing" instead. Strong disagreement between components can thus lower confidence even when one component is very positive.

*Calibration.* A probability is useful only if it is honest: among candidates given 70%, about 70% should be cSS. With $u=m(\bm x)$ the combining model's output, a common slope $b$ is estimated across the cross-validation folds:

EQSTART${\displaystyle (\hat b,\{\hat a_f\})=\arg\max\ \sum_f\sum_{i\in f}\left[y_i(a_f+bu_i)-\log\left(1+e^{a_f+bu_i}\right)\right]-\frac12b^2,\qquad b\ge10^{-3}.}$EQNUM(S25)

The intercept $a$ is then refitted with the slope fixed, and the final probability is $S=\sigma(a+\hat b\,u)$; the Percival Score displayed to the reader is $100\,S$. *In plain words:* if the combining model is over-confident, the slope $b$ is below 1 and pulls the probabilities towards the middle; if it is under-confident, $b$ is above 1 and spreads them out.

*Review thresholds.* For reading, candidates are sorted into three groups using two cut-offs. The lower cut-off $t_{\mathrm{lo}}$ is set so that at least 95% of cSS candidates lie above it; the upper cut-off $t_{\mathrm{hi}}$ so that at least 90% of non-cSS candidates lie below it. To allow for sampling variation, both are re-estimated on 200 bootstrap resamples of the training patients, and the more cautious value is kept:

EQSTART${\displaystyle t_{\mathrm{lo}}=\min\left(\hat t^{\mathrm{lo}},\,P_{10}\{t^{\mathrm{lo}}_b\}\right),\qquad
t_{\mathrm{hi}}=\max\left(\hat t^{\mathrm{hi}},\,P_{90}\{t^{\mathrm{hi}}_b\}\right).}$EQNUM(S26)

*In plain words:* the lower cut-off is moved down (to the 10th percentile of the bootstrap values) if the data suggest it might otherwise miss cases, and the upper cut-off is moved up (to the 90th percentile) if it might otherwise include too many non-cases. Candidates below $t_{\mathrm{lo}}$ are unlikely, those above $t_{\mathrm{hi}}$ likely, and those in between are flagged for careful review.

### 8 Properties of the Score

The equations above have four consequences that matter when interpreting the output.

*A missed candidate cannot be recovered.* Percival only scores objects that ALBUS has proposed. If ALBUS does not propose a lesion, no later step can find it, whatever the threshold or model. The proportion of true lesions found at any threshold can therefore never exceed the proportion found by ALBUS. This is why candidate generation (sensitivity of the proposal stage) and ranking (quality of the order) must be evaluated separately.

*Higher detector scores usually mean higher probabilities.* Each link in the chain from $s_4$ to $S$ is increasing: $g$ because $\beta>0$, the calibration because $b>0$, and the logistic function always. The combining model $m$ is increasing in the detector input only if its fitted weights make it so. Because the disagreement terms also depend on the detector score, this is not guaranteed in advance; it must be checked and reported for each fitted model.

*Missing information is handled openly.* When NOX or LUMOS cannot produce an output, the effect on $S$ is the learned weight of the corresponding indicator, not an invented negative opinion.

*What the score means.* $S$ is intended to approximate the probability that one proposed object is cSS; its calibration has so far been assessed only in development data. It is not a diagnosis for the whole examination and not a grade of focal versus disseminated cSS; examination summaries such as the highest $S$ are orderings for the reader. Darkness and apparent size depend on field strength, echo time and voxel size (equations S1 and S8). These dependencies are given to NOX through the scanner descriptors but remain a possible source of differences between scanners.


