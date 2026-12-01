# Adaptive learning report (TAL-R2-10)

## Setup

- **Registry:** `revision_2/results/registry`. This is a research registry, **not** connected to the production
  registry.
- **Champion:** Revision 1 GAM (R0v).
- **Challenger:** A_gam_validated. This is exploratory only, because there was no pre-registered winner.
- **New expert-verified batches:** v1_approval (in-domain) and v2_dev / v3_dev (transport).

## Challenger vs champion

| evaluation | Δ AUC [95% CI] | Brier challenger / champion |
|---|---|---|
| approval batch (v1) | +0.004 [−0.001, +0.009] | 0.030 / 0.033 |
| transport v2_dev | **−0.018 [−0.030, −0.008]** | 0.069 / 0.055 |
| transport v3_dev | **+0.033 [+0.011, +0.059]** | 0.101 / 0.089 |

## Gates

| gate | normal | human approved | unvalidated features | self-training | test leak |
|---|---|---|---|---|---|
| G1 label provenance | ✓ | ✓ | ✓ | **✗** | ✓ |
| G2 test lock | ✓ | ✓ | ✓ | ✓ | **✗** |
| G3 discrimination | ✓ | ✓ | ✓ | ✓ | ✓ |
| G4 calibration | ✓ | ✓ | ✓ | ✓ | ✓ |
| G7 transport (no significant loss on any generator) | **✗** | ✗ | ✗ | ✗ | ✗ |
| G8 measurement-validated | ✓ | ✓ | **✗** | ✓ | ✓ |
| G9 post-audit calibration | **✗** | ✗ | ✗ | ✗ | ✗ |
| G6 human approval | ✗ | ✓ | ✓ | ✓ | ✓ |
| **promote** | no | **no** | no | no | no |

## Findings

- **No promotion.** Even with human approval, the challenger is blocked by G7 (a significant loss on v2) and G9.
- **All three negative controls were blocked by the intended gate:** unvalidated features (G8), self-training on
  unverified predictions (G1) and a test-set leak (G2).
- **Rollback is bit-identical.** The prediction hash f60bb7f6bbb349af matches before and after.
- **The registry was preserved:** 3 entries, none deleted.

**Insight.** The challenger is better on one shifted generator and worse on another. Champion–challenger on aggregate
AUC would have hidden this. Per-generator transport gates are necessary.
