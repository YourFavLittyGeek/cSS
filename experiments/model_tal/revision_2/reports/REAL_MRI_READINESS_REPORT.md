# Real-MRI readiness plan (no real data was used in Revision 2)

This plan applies to any Model TAL successor before it may touch expert-reviewed patient MRI. **Synthetic validation
is not clinical validation.** Every step below is *not yet testable* **[N]** until the data and authorization exist.

## 1. Governance first

- **Institutional authorization:** IRB or equivalent, a data-use agreement and de-identification, under the existing
  project rules: study codes only, no names or MRNs, and patient data never in the repository.
- **Cohort manifest enforcement**, re-using the `unified_score` rules:
  - M-only eligible studies;
  - patient-level separation;
  - T/M twin and duplicate-scan exclusion;
  - held-out studies locked;
  - code that refuses any identifier not marked `include`.
- No TAL model reads real data until the manifest reports no problems.

## 2. Ground truth

| Element | Requirement |
|---|---|
| Unit | the **candidate**: a detector output region with a fingerprint (voxel centroid and volume) |
| Categories | cSS; deep vessel; cortical surface vessel; microbleed; susceptibility artifact (with subtype: air–tissue, motion, Gibbs); partial-volume sheet; other hypointense structure (calcification, dural or sinus edge); normal anatomy; **ambiguous** (kept as its own category, never forced to cSS or not-cSS) |
| Readers | ≥ 2 independent expert neuroradiologists, blinded to model output and to each other |
| Adjudication | a third expert for disagreements; record the pre-adjudication labels |
| Agreement | Cohen/Fleiss κ per category, and a candidate-level confusion matrix between readers. The model's ceiling is bounded by reader agreement. |
| Examination level | expert examination-level cSS present or absent, plus the multifocality score (the existing 0–4 scale), labelled **independently** of the candidate review (not derived from it) |
| Provenance | reader ID (pseudonymised), date, software version, and the image version reviewed. Only labels with `expert_verified` provenance enter training (gate G1). |

## 3. Measurement validation on real data (repeat R2-01 on patients)

The phantom ICCs carry no weight for real anatomy. They must be re-established:

| Design | Purpose |
|---|---|
| **Test–retest**: same session, repositioned, same protocol | test–retest ICC (≥ 0.90 to KEEP) |
| **Multi-protocol**: same subject, e.g. 1 mm vs thick-slice SWI, or 1.5 T vs 3 T where possible | cross-protocol ICC (≥ 0.75), the per-feature acquisition domain, and *real* harmonisation maps |
| **Per-candidate uncertainty check** | coverage of the noise-resampling uncertainty û against real test–retest differences (the H1 analogue) |

Sample size: for ICC ≈ 0.9, with a 95% CI half-width of 0.05 and two measurements, about 50–60 candidates per feature
per protocol pair (Bonett 2002). Spread them across categories so that the ICC is not dominated by one class.

## 4. Acquisition-domain validation

- **Header descriptors:** voxel size, slice thickness, field strength, TE, vendor and reconstruction.
- **Image-estimated descriptors:** noise, edge width, ringing and ghosting.
- **Validated domain:** the set of acquisitions for which every used feature passed real-data R2-01. Outside it,
  State 3.

## 5. Site-specific calibration

- **State 1 at a site needs a local audit:** an expert-labelled audit sample from that site and protocol. Re-estimate
  the recalibration σ(a_site + c_site·η) and test weak calibration: the slope CI contains 1, and |CITL| < 0.2.
- **Audit size:** follow Riley et al. (2020/2021) criteria for calibration-slope precision. As a planning figure,
  ≥ 200 candidates with ≥ 40 cSS candidates per site and protocol. In synthetic simulation, R2-05 audits of 200 were
  evaluated.
- **Re-audit triggers:** a protocol change, a scanner software upgrade, a drift in the acquisition descriptors, or a
  prevalence change.

## 6. Partitioning and evaluation

- **Patient-level partitions throughout.** Nested CV inside development, and one untouched held-out set, opened once.
- **Site-held-out evaluation** once there are ≥ 2 sites. It is the real analogue of the cross-generator tests.
- **Reporting:** candidate-level and examination-level separately; per category; per protocol; with patient-cluster
  bootstrap CIs.

## 7. Sample-size considerations (planning only)

| Target | Planning figure | Basis |
|---|---|---|
| Candidate-level discrimination | ≥ 100 cSS candidates and ≥ 400 mimics in development, about 30–50 patients depending on burden | Penalised GAM with ~20 features × 4 spline df: about 10 events per effective parameter |
| Examination-level model | ≥ 100 examinations per outcome class | The examination model has ~9 inputs; with fewer, report only calibrated-max aggregation |
| Measurement | §3 | — |
| Calibration audit | §5 | — |

## 8. Exit criteria before any clinical-facing discussion

All of these are required, plus a separate review and explicit authorization:
- the real-data R2-01 passes for the used features;
- held-out and site-held-out results are acceptable at both levels;
- a local calibration audit passes at each deployment site;
- a failure-mode review per mimic category.
