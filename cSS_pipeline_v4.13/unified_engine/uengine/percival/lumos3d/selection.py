"""lumos3d/selection.py - Part B3: Nested CV selection with an AUC lower-bound floor.

Fixes the bug where meta.py could fall back to a model that learns nothing:
- Chooses among LUMOS-3D variants by inner-fold held-out AUC (using validation.select_kind).
- Requires the chosen variant's 95 % bootstrap lower bound to exceed `auc_floor` (default 0.60).
- If no variant passes the floor, returns (None, report, False) -> LUMOS outputs 'no signal' and the combiner gets nothing.
"""
import numpy as np

from .. import validation as V


AUC_FLOOR_DEFAULT = 0.60


def select_with_floor(scores_by_variant, y, fid, g, order, auc_floor=AUC_FLOOR_DEFAULT, n_boot=500, seed=0):
    """Select the best LUMOS-3D variant on inner folds, enforcing an AUC lower-bound floor.

    Parameters
    ----------
    scores_by_variant : dict[str, ndarray] - inner-fold out-of-fold logits per variant
    y : ndarray - binary labels
    fid : ndarray - inner fold IDs per sample
    g : ndarray - patient IDs per sample
    order : list[str] - simplicity order of variant names
    auc_floor : float - minimum required 2.5th percentile bootstrap AUC (default 0.60)

    Returns
    -------
    (chosen_name_or_None, report_dict, passed_floor_bool)
    """
    chosen, rep, informative = V.select_kind(scores_by_variant, y, fid, g, order, n=n_boot, seed=seed)
    if chosen is None:
        return None, dict(report=rep, reason="no_valid_variants", auc_floor=auc_floor), False

    # Check if the chosen model (or any model in order) passes the floor
    ci = (rep.get(chosen) or {}).get("ci")
    if ci is not None and ci[0] > float(auc_floor):
        return chosen, dict(report=rep, chosen=chosen, ci=ci, auc_floor=auc_floor, passed=True), True

    # Even if chosen failed, check if a higher-AUC variant passed the floor (e.g. simpler variant within 1 SE dipped below 0.60)
    passing = [
        k for k in order
        if k in rep and (rep[k].get("ci") or [0.0])[0] > float(auc_floor)
    ]
    if passing:
        best_pass = max(passing, key=lambda k: rep[k]["fold_auc"])
        return best_pass, dict(report=rep, chosen=best_pass, ci=rep[best_pass]["ci"], auc_floor=auc_floor, passed=True), True

    return None, dict(report=rep, chosen=None, best_candidate=chosen, ci=ci, auc_floor=auc_floor,
                      reason="below_auc_floor", passed=False), False
