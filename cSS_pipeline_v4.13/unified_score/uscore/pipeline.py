"""pipeline.py - study loading and per-candidate extraction (the x1-x5 measurements that NOX uses).
Reads production outputs READ-ONLY from $CSS_BASE; writes only under <base>/uscore/ (or the folder given). Never touches review/, work/, data/.
  extract  features, decomposition, detectors, perturbation rows of one study. No labels.
The separate uScore scorer (train / freeze / score / held-out evaluation, run_unified.py, model.py, report.py) was retired on
2026-12-12; the PERCIVAL Decision Engine (uengine/percival/meta.py) replaces it."""
import os, json, glob
import numpy as np
from .common import (registration_state, versions, sha256_file, CohortError)
from . import features as fe, detectors as dt, perturb as pt, decision as dc

MARGIN_MM = 20.0


def _load(p):
    import nibabel as nib
    return nib.load(p) if os.path.exists(p) else None


def load_study(base, sid):
    import nibabel as nib, pandas as pd
    S = dict(sid=sid)
    lab = _load(f"{base}/review/{sid}_candidates.nii.gz")
    swi = _load(f"{base}/data/{sid}_swi.nii") or _load(f"{base}/data/{sid}_swi.nii.gz")
    if lab is None or swi is None: raise FileNotFoundError(f"{sid}: candidates or SWI missing")
    S["lab"] = np.asarray(lab.dataobj).astype(np.int32); S["img"] = swi.get_fdata(dtype=np.float32)
    S["vox"] = tuple(float(v) for v in swi.header.get_zooms()[:3]); S["brain"] = S["img"] != 0
    S["cand_table"] = pd.read_csv(f"{base}/review/{sid}_candidates.csv")
    v = _load(f"{base}/work/{sid}_vessels.nii.gz"); S["ves"] = None if v is None else np.asarray(v.dataobj) > 0
    p = _load(f"{base}/work/{sid}_pial_sd.nii.gz"); S["psd"] = None if p is None else p.get_fdata(dtype=np.float32)
    S["raw"] = None; S["raw_note"] = "no unmasked SWI in raw/"
    for f in sorted(glob.glob(f"{base}/raw/{sid}/SWI/*.nii*")):
        r = nib.load(f)
        if r.shape[:3] != S["img"].shape: continue
        a = r.get_fdata(dtype=np.float32); a = a[..., 0] if a.ndim == 4 else a
        m = S["brain"]; cc = np.corrcoef(a[m][::50], S["img"][m][::50])[0, 1] if m.any() else 0
        if cc > 0.95: S["raw"], S["raw_note"] = a, f"{os.path.basename(f)} (r={cc:.3f} inside the brain)"; break
        S["raw_note"] = f"raw SWI found but not the same image as data/ (r={cc:.2f})"
    try: S["qc"] = json.load(open(f"{base}/review/{sid}_qc.json"))
    except Exception: S["qc"] = {}
    S["reg"] = registration_state(S["qc"])
    S["input_hash"] = sha256_file(f"{base}/review/{sid}_candidates.nii.gz")[:16] + ":" + (
        sha256_file(f"{base}/data/{sid}_swi.nii", 1 << 22)[:16] if os.path.exists(f"{base}/data/{sid}_swi.nii") else "gz")
    return S


def crop(S, cid):
    m = S["lab"] == cid; P = np.argwhere(m)
    mg = np.ceil(MARGIN_MM / np.array(S["vox"])).astype(int)
    lo = np.maximum(P.min(0) - mg, 0); hi = np.minimum(P.max(0) + mg + 1, m.shape); sl = tuple(slice(a, b) for a, b in zip(lo, hi))
    g = lambda a: None if a is None else a[sl]
    edge = np.zeros(m[sl].shape, bool); edge[[0, -1]] = edge[:, [0, -1]] = edge[:, :, [0, -1]] = True
    return dict(cand=m[sl], img=S["img"][sl], raw=g(S["raw"]), ves=g(S["ves"]), psd=g(S["psd"]), brain=S["brain"][sl], edge=edge,
                origin=lo.tolist())


def _lite(F): return {k: (v if k == "_meta" else dict(value=v["value"], unit=v["unit"], status=v["status"], reasons=v["reasons"], extra=v["extra"]))
                      for k, v in F.items()}


def _clean(v):
    """NaN / numpy scalars -> JSON-safe values (NaN is not valid JSON and breaks the app's pages)"""
    try:
        if v is None: return None
        if isinstance(v, (float, np.floating)) and not np.isfinite(v): return None
        if isinstance(v, np.generic): return v.item()
    except Exception: pass
    return v


def candidate_record(S, cid, do_perturb=True):
    C = crop(S, cid)
    F, D = fe.extract(C["cand"], C["img"], S["vox"], raw=C["raw"], ves=C["ves"], psd=C["psd"], brain=C["brain"], reg=S["reg"], crop_edge=C["edge"])
    stab, rows = (pt.stability(C["cand"], C["img"], S["vox"], C["raw"], C["ves"], C["psd"], C["brain"], S["reg"], C["edge"], F, D)
                  if do_perturb else (None, []))
    det = dt.run_all(F, D, C["cand"], C["ves"], C["raw"], C["brain"], S["vox"], stab)
    row = S["cand_table"].set_index("cand_id").loc[cid].to_dict() if cid in set(S["cand_table"].cand_id) else {}
    flags = dc.protective_flags(F, D, det, stab, S["reg"], row)
    return dict(study=S["sid"], cand_id=int(cid), F=_lite(F), detectors=det, stability=stab, perturbation_rows=rows,
                protective_flags_pre=flags, registration=S["reg"], raw_note=S["raw_note"], input_hash=S["input_hash"],
                v510_confidence_pct=_clean(row.get("confidence_pct")), cand_row={k: _clean(row.get(k)) for k in ("infra_frac", "infratentorial", "near_ich_suggest", "region")},
                voxel_mm=list(S["vox"]), versions=versions())


def extract_study(base, sid, cohort, out, do_perturb=True, application=False):
    """application=True (the app, any patient): features only, for display; the study is NOT added to any cohort, labels are
    never read, and train() / reports use manifest roles only. Otherwise refuses non-M / excluded / unknown studies."""
    if application:
        try: role = cohort.role(sid)
        except CohortError: role = "application (not in the study cohort)"
    else: role = cohort.role(sid)
    S = load_study(base, sid)
    ids = [int(i) for i in S["cand_table"].cand_id] if len(S["cand_table"]) else []
    recs = [candidate_record(S, i, do_perturb) for i in ids if (S["lab"] == i).any()]
    os.makedirs(f"{out}/features", exist_ok=True)
    json.dump(dict(study=sid, role=role, n=len(recs), registration=S["reg"], raw_note=S["raw_note"], records=recs),
              open(f"{out}/features/{sid}.json", "w"), default=_np)
    return recs


def _np(o):
    if isinstance(o, (np.integer,)): return int(o)
    if isinstance(o, (np.floating,)): return float(o)
    if isinstance(o, np.ndarray): return o.tolist()
    if isinstance(o, (np.bool_,)): return bool(o)
    return str(o)


def load_records(out, sids):
    R = []
    for s in sids:
        p = f"{out}/features/{s}.json"
        if not os.path.exists(p): raise FileNotFoundError(f"features of {s} not extracted ({p})")
        R += json.load(open(p))["records"]
    return R

