# 08 — Publication Readiness

## Overall verdict

| Paper type | Readiness | Blocking items |
|---|---|---|
| Methodology / technical development, single-site, development data only | **Near-ready once 07 C1–C4 are resolved**: weeks of analysis, no new patients | patient mapping, reader roles, adjudication of free-read lesions, nested estimates |
| Detection performance (lesion/patient sensitivity) | Not ready | adjudicated free-read reference, specificity on attested negatives, stratification |
| Diagnostic accuracy / clinical utility | **Not ready** | sealed consecutive cohort, ≥ 2 independent readers, single opening, external site |
| Segmentation / burden | Not ready | independent two-reader outline study |
| TAL physics (separate paper) | Not ready | real phase / multi-echo subset |

## What can legitimately be published today

- The fully specified methodology: generation, measurements, governance, provenance.
- Development-stage candidate discrimination, stated as conditional on generation and reader.
- The loss analysis: where reader-identified lesions are lost, with the IPW free-read design.
- The negative results: LUMOS adds nothing over NOX; integration adds nothing over NOX; detector variants that were not adopted.

## What belongs in future work

Sealed lockbox validation, FROC-tuned generation, patient- and hemisphere-level calibrated models, 3-D learned morphology, susceptibility/QSM physics, external validation.

## Recommended journal categories

1. Medical imaging methodology with a neuro focus, for example *NeuroImage: Clinical*, *Journal of Neuroimaging*, or *Frontiers in Neuroscience: Brain Imaging Methods*.
2. Imaging-AI journals that accept development studies under CLAIM, for example *Radiology: Artificial Intelligence* (technical development), provided the paper is framed honestly.
3. The validation paper, later: *Stroke*, *Neurology* or *AJNR*, once a sealed multi-reader cohort exists.

## Outstanding requirements before submission

1. Resolve 07 C1–C4.
2. Complete the acquisition table, the S3 rule catalogue and the reason for the Study-020 exclusion.
3. Verify every reference against Crossref/PubMed (06).
4. Run a literature search for prior automated cSS work and position the paper against it.
5. Get IRB and institutional approval for the publication and for any image panel. Use phantoms otherwise.
6. Agree author roles. Disclose AI-assisted manuscript drafting according to the journal's policy.
7. Freeze the code release (tag + commit hash) cited in the paper.
