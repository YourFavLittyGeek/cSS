# Report 6: Controlled adaptive learning (TAL-08)

Sources: `models/registry.py`, `results/tal08_adaptive.json`, `results/registry/registry_log.json`.

## Workflow

The workflow is implemented as an experimental registry. It is not connected to the Percival registry.

```
verified labels (provenance) -> dataset version -> fit (nested CV for C) -> register as "proposed"
  -> evaluate on the approval set (never the test set) -> gates G1-G6 -> human approver -> champion
  -> any time: rollback (bit-identical predictions verified)
```

The gates:

| Gate | Requirement |
|---|---|
| G1 | every training label is `expert_verified` (no self-training on AI output) |
| G2 | no candidate from the locked independent test set is in the training data |
| G3 | paired-bootstrap ΔAUC point estimate > 0 and lower bound > −0.005 (non-inferiority) |
| G4 | Brier no worse than the champion + 0.002 |
| G5 | no mimic-class false-positive rate worse by more than 0.03 |
| G6 | an explicit human approver; without one the model stays `proposed` |

Thresholds and calibration are part of the versioned model, so they cannot change silently.

## Simulation results

| Challenger | Data | Result |
|---|---|---|
| A: TAL with interactions | dev + verified batch 2 | ΔAUC +0.003 [−0.0001, +0.006]. G1–G5 pass. **Blocked until G6 approval**; promoted once a simulated approver was supplied. |
| B: self-training on the champion's own predictions | dev + pseudo-labels | AUC 0.981. It is *not* worse on the approval set, which shows why metrics alone cannot catch this. **Blocked by G1 (provenance).** |
| C: test set leaked into training | dev + test | **Blocked by G2.** |

- **Rollback:** after promotion and rollback, the predictions on the approval set are bit-identical to the original
  champion (`rollback_bit_identical = true`).
- **Reproducibility:** refitting the champion from the same data gives an identical fingerprint.

## Limitations

- Human approval was simulated with a string. A real deployment needs authenticated sign-off, an immutable log and
  storage that is protected from tampering.
- The approval set is reused across challengers. Repeated comparisons on one set inflate false promotions, so it needs
  periodic refresh or an alpha-spending rule.
- The gates test non-inferiority on average. Subgroup safety (site, scanner) needs real multi-site data.
