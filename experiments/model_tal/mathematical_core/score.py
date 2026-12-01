"""TAL-09: one visible Percival Score.

Rule: exactly one number is ever shown.  Its LABEL depends on what has been established:
  * calibrated + validated + QC ok + inside validated domain -> "Percival Score" = round(100 * P_calibrated)
  * model fitted but calibration not established (or domain shift detected) -> "Experimental evidence score"
    = round(100 * sigmoid(eta)), explicitly NOT a probability
  * critical QC failure / withheld -> no number ("Score withheld: <reason>")
eta, contributions, versions, QC and limitations live only in the audit record.
"""
from __future__ import annotations
import numpy as np
from .tal import sigmoid


def present(eta, p_cal, qc_ok, calibration_validated, in_domain, model_version, calibration_version,
            contributions=None, provenance=None):
    audit = dict(eta=None if eta is None or np.isnan(eta) else float(eta),
                 p_calibrated=None if p_cal is None or np.isnan(p_cal) else float(p_cal),
                 model_version=model_version, calibration_version=calibration_version, qc_ok=bool(qc_ok),
                 calibration_validated=bool(calibration_validated), in_domain=bool(in_domain),
                 contributions=contributions, provenance=provenance,
                 limitations="Synthetic-data research model; conditional on study population, annotation "
                             "protocol and model version; not a clinical probability.")
    if not qc_ok or audit["eta"] is None:
        return dict(display=None, label="Score withheld: critical QC failure", audit=audit)
    if calibration_validated and in_domain and audit["p_calibrated"] is not None:
        return dict(display=int(round(100 * audit["p_calibrated"])),
                    label="Percival Score (calibrated probability, research)", audit=audit)
    return dict(display=int(round(100 * float(sigmoid(np.array([eta]))[0]))),
                label="Experimental evidence score (uncalibrated, not a probability)", audit=audit)
