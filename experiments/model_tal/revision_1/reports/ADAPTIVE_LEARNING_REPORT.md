# Controlled adaptive evolution (TAL-R9)

Sources: `results/r9_adaptive.json`, `results/registry/registry_log.json`, and experiment record `R9-adaptive`.

- **Registry:** the rev-0 `models/registry.py` is reused unchanged and instantiated on a separate root,
  `revision_1/results/registry/`.
- **Append-only:** revision 1 never clears it. The rev-0 registry is untouched.

## Gates

Gates G1–G6 are carried over from rev 0. G7 and G8 are new.

| Gate | Rule |
|---|---|
| G1 | every label is `expert_verified` |
| G2 | no candidate from v1_test or v2_test in training |
| G3 | approval-set ΔAUC > 0 and lower 95% bound > −0.005 |
| G4 | Brier no worse than the champion + 0.002 |
| G5 | no mimic-class FPR worse by more than 0.03 (each at its own 90%-sensitivity threshold) |
| G6 | explicit human approver |
| **G7 (new)** | **transport non-inferiority** on an independent-generator approval set (v2_dev): ΔAUC lower bound > −0.01 |
| **G8 (new)** | **measurement validation**: every feature has an R3 verdict of KEEP or RESTRICT |

## Simulation

| Step | Result |
|---|---|
| Champion | Rev-0 TAL additive (R0 linear) refitted on v1_dev. |
| Challenger | R0v:boost_d3, trained on v1_dev + v1_batch2 (verified labels). |
| Challenger vs champion | Approval-set ΔAUC +0.015 [+0.005, ·]. Transport ΔAUC on v2_dev +0.033 [+0.020, ·]. G1–G5, G7 and G8 pass. **Blocked until G6 approval.** Promoted once a simulated approver was supplied. |
| Negative control | Boosting on **unvalidated** R1 features. **Blocked** by G8, and also by G3, G4, G5 and G7. |
| Rollback drill | After promotion, rollback restored the rev-0 champion. Approval-set predictions were **bit-identical** (hash `511f95506052b2a5` before and after). The approved challenger was then reinstated. |
| History | 3 registry entries, all kept. Nothing is deleted. |

## What the system may propose, and how

The system may propose new features, transformations, equations, model families, measurement methods or calibration
maps. Each proposal travels as a registered experiment, `results/experiments/<ID>.json`, which records:
- hypothesis and specification;
- features and dataset hashes;
- partition and seed;
- environment;
- metrics, limitations and conclusion.

This revision produced 29 such records.

**A new feature** must pass R3 (G8) before any model may use it. That order is what blocked thickness, Hessian,
alignment and A = δ·t in this revision.

**A new calibration map** is site- and protocol-specific. It is fitted only on that site's expert-labelled audit
sample, never on test data, and is versioned with the model.

**What the system may not do:**
- self-train;
- promote automatically;
- tune on the test set;
- change thresholds silently, since the threshold is part of the versioned model;
- delete history.

## Limitations

- Approval is simulated.
- v1_approval and v2_dev are reused across challengers. Repeated looks inflate false promotion, so a real system needs
  fresh approval data or an alpha-spending rule.
- The G7 transport set is synthetic. Its real-world analogue is a held-out *site*.
