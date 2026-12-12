#!/usr/bin/env python3
"""css_missing.py - the missing-input indicator columns used by rank_candidates.py (moved from the retired train_ranker.py on 2026-12-12)."""


def add_missing(d):
    """v5.1.1: missing-input indicators (added BEFORE median imputation). detect_css.py writes the T1 / FLAIR / phase
    ones; older outputs and the surface family are derived here from the feature values themselves."""
    d = d.copy()
    surf = [c for c in d.columns if c.startswith("surf_") or c.startswith("geo_")]
    d["missing_surface_features"] = (d[surf].isna().all(axis=1).astype(int) if surf else 1)
    if "missing_phase_features" not in d.columns:
        d["missing_phase_features"] = (d["phase_z"].isna().astype(int) if "phase_z" in d.columns else 1)
    if "missing_flair_features" not in d.columns:
        fl = [c for c in ("flair_csf_z", "flair_ctx_z") if c in d.columns]
        d["missing_flair_features"] = (d[fl].isna().all(axis=1).astype(int) if fl else 1)
    return d
