# WP1 and WP2: susceptibility forward model and Cramér–Rao identifiability

**Sources:**
- code: `forward_chi.py`, `identifiability.py`, `explore_nuisance.py` (exploratory);
- results: `results/r3_02_*.json`;
- tests: `tests/test_r3.py` (6 pass).

Everything is synthetic, and the plan was pre-registered in commit 452e239 before any results existed.

## WP1: forward model validated

| check | result |
|---|---|
| Sphere exterior field vs the analytic dipole Δχ/3·(R/r)³·(3cos²α − 1) | median relative error < 5% at 2R–3.2R (test passes) |
| Field linear in χ | exact |
| Geometry continuous in t (partial-volume edges) | yes; needed for finite-difference Fisher information |
| Analytic Jacobian (chain rule) vs numerical finite difference of the full simulation | agreement within 2% |
| Fisher matrices symmetric and positive semi-definite | yes |
| Blooming (signal loss beyond the lesion volume) | present at 1 mm and 2 mm voxels |

## WP2: pre-registered hypotheses

Reference point: 1 mm isotropic voxel, SNR 20, 4 echoes, complex data, sheet normal at 45° to B0. Nominal sheet:
Δχ = 0.5 ppm, t = 0.6 mm, L = 8 mm.

| ID | hypothesis | value | criterion | result |
|---|---|---|---|---|
| P1 | Δχ and t not separable below the voxel size | corr(Δχ, t) = **−0.92** at 1 mm (−0.96 at 2 mm) | \|corr\| ≥ 0.95 at 1 mm | **FAIL** |
| P2 | The moment m = Δχ·t is identifiable | rel. CRLB(m) = **1.4%** (6.4% at 2 mm) | ≤ 20% | PASS |
| P3 | Multi-echo halves the CRLB of m | ratio 0.53 | ≤ 0.5 | **FAIL** (narrowly) |
| P4 | Phase carries most of the information | complex / magnitude = **0.25** | ≤ 0.5 | PASS |
| P5 | Strong orientation dependence | rel. CRLB(m): 0.4% at 0°, 1.4% at 45°, 0.75% at 90°; ratio **3.3** | ≥ 2 | PASS |
| P6 | Length identifiable | 0.26% | ≤ 10% | PASS |

Two of the six hypotheses failed, and they are reported as failed. Their thresholds were not moved.

**Consequence rule.** At the reference point, no parameter exceeds a relative CRLB of 0.5, so none is declared
non-identifiable. The restriction "thickness only through m" therefore **does not apply**.

## What this means

1. **Revision 1's conclusion was specific to magnitude imaging, not to the physics.** In Revision 1, thickness was not
   identifiable from the *magnitude intensity deficit*.
   - With the *phase/field* signal, the dipole field spreads far beyond the lesion, so many voxels carry information
     about its shape. Thickness then becomes identifiable in principle: relative CRLB 2.9% at 1 mm, and 14% at 2 mm and
     SNR 20.
   - At 45° the trade-off between Δχ and t is strong (corr −0.92 to −0.96). At 0° and 90° it is weaker (−0.27 to
     −0.58).
2. **Phase is the main information source.** Complex data gives a CRLB four times smaller than magnitude data.
   Features built only from magnitude intensity, as in Revisions 0–2, discard most of the available information.
3. **Orientation matters.** The precision of m varies by a factor of 3.3 with the angle of the sheet to B0. Any χ-based
   feature must use the local cortical orientation relative to B0, which is known from the surface normal and the
   scanner geometry.
4. **Exploratory result (not pre-registered).** Adding realistic nuisance unknowns barely changes the bounds. The
   nuisances were the width W, orientation θ, tissue R2\*, M0 gain and a linear background field gradient. At 1 mm the
   relative CRLB of t goes from 2.8% to 3.1%, and at 2 mm from 13.8% to 15.8%.

## Critical limitation

The Cramér–Rao bound is a *lower bound on variance for an unbiased estimator under a correctly specified model*. It says
**nothing about bias from model mismatch**. Real cortex is not a flat slab with known R2\*. It also has:
- background fields after imperfect removal;
- neighbouring veins with their own dipoles;
- flow and motion.

These are the conditions that broke Revisions 0–2. The bounds here establish that the information *exists* in the
signal. They do not establish that any practical estimator reaches them.

## Deviation (recorded)

- **D1:** the plan names a 0.5 mm voxel. It is not an integer multiple of the 0.2 mm fine grid, so 0.6 mm was used
  (design-point label "0.5iso"). The pre-registered tests use only the 1 mm and 2 mm points, so they are unaffected.

## Next (WP3 onward, per plan)

1. Add the χ forward model to the v3 anatomy (generator v4).
2. Build a model-based estimator: fit (m or Δχ, t, L, θ-normalised) by nonlinear least squares on complex multi-echo
   data, and compare its empirical variance and **bias** with these bounds.
3. Then proceed to the causal graph, the sparse model with Sobol indices, and the conformal gate.
