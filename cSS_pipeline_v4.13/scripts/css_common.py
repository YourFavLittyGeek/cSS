"""Shared helpers for the cSS pipeline scripts (imported from the same folder)."""
import os, sys, numpy as np, pandas as pd

LABEL_SCHEMA = "css-labels/1.0"   # v5.1.1: expert label table schema (fine code + label + coarse class + confidence)
FP = ["vox_i", "vox_j", "vox_k", "volume_mm3"]      # candidate fingerprint stored with each call


def base():
    return os.environ.get("CSS_BASE", os.path.expanduser("~/css_project"))


def load_lut():
    lut = {}
    p = os.path.join(os.environ.get("FREESURFER_HOME", ""), "FreeSurferColorLUT.txt")
    if os.path.exists(p):
        for line in open(p):
            t = line.split()
            if len(t) > 2 and t[0].isdigit():
                lut[int(t[0])] = t[1]
    return lut


def norm_call(c):
    """v5.9: the call class 'Vein' is now 'Vessel'; old files are read as Vessel (files are not rewritten)"""
    return "Vessel" if isinstance(c, str) and c.strip() == "Vein" else c


TOL_MM, MARGIN_MM = 1.5, 0.4        # Stage 4: resolution-independent matching tolerances (millimetres), used when the voxel size is known


def voxel_size_mm(base, sid):
    """voxel size (mm) of the study's SWI grid (data/ID_swi.nii[.gz] header), or None when it cannot be read"""
    import glob as _g
    for p in sorted(_g.glob(os.path.join(base, "data", f"{sid}_swi.nii*"))):
        try:
            import nibabel as _nb
            z = _nb.load(p).header.get_zooms()[:3]
            if len(z) == 3 and all(float(v) > 0 for v in z): return [float(v) for v in z]
        except Exception: pass
    return None


def match_one_to_one(cand, rows, tol_vox=2.0, tol_vol=0.15, margin_vox=0.5, voxel_mm=None, tol_mm=None, margin_mm=None):
    """Phase 3B: the ONE matcher that re-attaches recorded annotations (calls, adjudications, verified records) to the CURRENT candidates.
    A record matches a candidate only if its centroid is within tol_vox voxels, its volume within tol_vol, and - when both carry one - the
    hemisphere is the same. It stays UNRESOLVED (never silently moved) when:
      no_candidate  nothing within tolerance (the lesion is gone, shrank / grew beyond tolerance, split or merged)
      ambiguous     a second candidate is almost as close (within margin_vox of the best) - proximity is not proof of identity
      contested     two or more records choose the same candidate (a merge, or duplicates): none of them is attached
    -> [dict(row, cand_id or None, status, distance_vox, candidates_in_tolerance)] in row order. Rows are DataFrame rows or dicts.
    Stage 4: with voxel_mm (the SWI voxel size) distances are measured in MILLIMETRES (tol_mm, margin_mm; defaults TOL_MM / MARGIN_MM),
    so the same physical displacement gives the same decision at 0.5 mm and 1.2 mm resolution; distance_mm is reported as well."""
    import pandas as _pd
    R = rows.to_dict("records") if isinstance(rows, _pd.DataFrame) else list(rows)
    out = []
    if not len(cand): return [dict(row=i, cand_id=None, status="no_candidate", distance_vox=None, candidates_in_tolerance=0) for i in range(len(R))]
    C = cand[["cand_id"] + FP].to_numpy(float)
    ch = cand["hemi"].astype(str).to_numpy() if "hemi" in cand.columns else None
    sc = np.ones(3) if voxel_mm is None else np.asarray(voxel_mm, float)[:3]
    tol = tol_vox if voxel_mm is None else (TOL_MM if tol_mm is None else float(tol_mm))
    marg = margin_vox if voxel_mm is None else (MARGIN_MM if margin_mm is None else float(margin_mm))
    for i, r in enumerate(R):
        try: p = np.array([float(r[f]) for f in FP])
        except (KeyError, TypeError, ValueError):
            out.append(dict(row=i, cand_id=None, status="no_fingerprint", distance_vox=None, candidates_in_tolerance=0)); continue
        d = np.sqrt((((C[:, 1:4] - p[:3]) * sc) ** 2).sum(1)); dv = np.abs(C[:, 4] - p[3]) / max(p[3], 1.0)
        ok = (d <= tol) & (dv <= tol_vol)
        h = r.get("hemi")
        if ch is not None and isinstance(h, str) and h.strip(): ok &= (ch == h)
        idx = np.where(ok)[0]
        if not len(idx): out.append(dict(row=i, cand_id=None, status="no_candidate", distance_vox=None, candidates_in_tolerance=0)); continue
        o = idx[np.argsort(d[idx])]
        if len(o) > 1 and d[o[1]] - d[o[0]] < marg:
            out.append(dict(row=i, cand_id=None, status="ambiguous", distance_vox=round(float(d[o[0]]), 3), candidates_in_tolerance=int(len(o)))); continue
        out.append(dict(row=i, cand_id=int(C[o[0], 0]), status="matched", distance_vox=round(float(d[o[0]]), 3) if voxel_mm is None else None,
                        distance_mm=round(float(d[o[0]]), 3) if voxel_mm is not None else None, candidates_in_tolerance=int(len(o))))
    by = {}
    for x in out:
        if x["status"] == "matched": by.setdefault(x["cand_id"], []).append(x)
    for cid, xs in by.items():
        if len(xs) > 1:
            for x in xs: x.update(status="contested", contested_cand_id=cid, cand_id=None)
    return out


def match_calls(cand, calls, tol_vox=2.0, tol_vol=0.15, ambiguity_margin_vox=0.5):
    """Re-attach reader calls to the CURRENT candidate list by fingerprint (match_one_to_one: one-to-one, hemisphere, ambiguity and
    contest checks), so re-running the detector can never move a call onto a different lesion. Returns ({cand_id: call}, n_dropped), or
    (None, n) for a legacy calls file that has no fingerprint columns. Phase 3B: replaces both the production rule (nearest within
    tolerance - two calls could land on one candidate) and the v5.25 rule (row-by-row; identical calls merged silently)."""
    if not all(c in calls.columns for c in FP):
        return None, len(calls)
    out, dropped = {}, 0
    rows = calls.to_dict("records")
    for x in match_one_to_one(cand, calls, tol_vox, tol_vol, ambiguity_margin_vox):
        if x["status"] == "matched": out[x["cand_id"]] = norm_call(rows[x["row"]].get("call"))
        else: dropped += 1
    return out, dropped


def load_calls(b, subj, cand):
    """Reader calls for subj mapped onto the current candidates. Returns (dict, warning)."""
    p = f"{b}/review/{subj}_calls.csv"
    if not os.path.exists(p) or not len(cand):
        return {}, ""
    calls = pd.read_csv(p)
    if not len(calls):
        return {}, ""
    m, dropped = match_calls(cand, calls)
    if m is None:
        # v3 file (cand_id only): trust it only if the detector has not been re-run since.
        # candidates.nii.gz is written by detect_css.py only (mark_css.py rewrites the csv).
        if os.path.getmtime(f"{b}/review/{subj}_candidates.nii.gz") > os.path.getmtime(p):
            return {}, (f"{subj}: old-format calls IGNORED - candidates were re-detected after "
                        f"they were made, so cand_ids may point to different lesions")
        valid = set(cand.cand_id.astype(int))
        return {int(c): norm_call(v) for c, v in zip(calls.cand_id, calls.call) if int(c) in valid}, ""
    return m, (f"{subj}: {dropped} earlier call(s) match no current candidate (detector re-run) "
               f"- dropped" if dropped else "")


def save_calls(b, subj, cand, calls):
    c = cand.set_index("cand_id")
    rows = [dict(cand_id=k, call=v, **{f: c.loc[k, f] for f in FP}) for k, v in sorted(calls.items())]
    pd.DataFrame(rows, columns=["cand_id", "call"] + FP).to_csv(f"{b}/review/{subj}_calls.csv", index=False)


# ---- v4.15 expert label vocabulary (docs/AUDIT_v4.13_and_FP_plan.md section 4)
# sheet code -> (fine label, coarse call). The coarse call is what review_css.py / feature_report.py /
# mark_css.py already understand, so old single letters (C V N H U) keep their meaning.
LABELS = {
    "C":   ("cSS", "cSS"),
    "V":   ("vein_unspecified", "Vessel"),
    "VS":  ("vein_surface", "Vessel"),            # cortical vein running ALONG the pial surface (hard negative)
    "VC":  ("vein_sulcal", "Vessel"),             # vein in the middle of the sulcal CSF
    "VT":  ("vein_transcortical", "Vessel"),      # medullary / transcortical, perpendicular to the cortex
    "VX":  ("vein_sinus_adjacent", "Vessel"),     # vein joining / next to a dural sinus
    "TV":  ("thrombosed_vein", "Vessel"),
    "PV":  ("prominent_vessel", "Vessel"),
    "VF":  ("vascular_flow_signal", "Vessel"),
    "OV":  ("other_vascular_structure", "Vessel"),
    "A":   ("artifact_airbone", "Artifact"),    # skull base / orbitofrontal / temporal pole susceptibility
    "AM":  ("artifact_motion", "Artifact"),     # motion, ghosting, Gibbs, registration
    "SU":  ("susceptibility_artifact", "Artifact"),
    "N":   ("normal_other", "Normal"),
    "NI":  ("normal_iron_cortex", "Normal"),    # e.g. iron-rich motor cortex
    "MB":  ("microbleed", "Normal"),
    "CA":  ("calcification", "Normal"),
    "SAH": ("acute_cSAH", "Normal"),
    "LN":  ("laminar_necrosis", "Normal"),
    "HI":  ("haemorrhagic_infarct", "Normal"),
    "OH":  ("other_hemorrhagic_finding", "Normal"),
    "OA":  ("other_imaging_abnormality", "Normal"),
    "OT":  ("other_specified", "Normal"),
    "IS":  ("infratentorial_SS", "Normal"),
    "H":   ("ICH_related", "Near ICH"),
    "U":   ("uncertain", "Unsure"),
}
LABEL_HELP = [("C", "cortical superficial siderosis"),
              ("V / VS / VC / VT / VX", "vessel: any / along surface / mid-sulcus / transcortical / at sinus"),
              ("TV", "thrombosed vessel"),
              ("A / AM", "artifact: air-bone susceptibility / motion, ghosting"),
              ("N / NI", "normal or other / normal iron-rich cortex"),
              ("MB / CA", "microbleed / calcification"),
              ("SAH", "acute convexity SAH (FLAIR-bright sulcus)"),
              ("LN / HI", "laminar necrosis / haemorrhagic infarct"),
              ("IS", "infratentorial (classical) superficial siderosis"),
              ("H", "siderosis contiguous with a lobar ICH"),
              ("U", "uncertain")]


def parse_answer(tok):
    """'12VS' or '12VS:4' -> (12, code, confidence or None); raises ValueError"""
    import re
    m = re.fullmatch(r"(\d+)([A-Z]+)(?::([1-5]))?", tok.strip().upper())
    if not m or m.group(2) not in LABELS:
        raise ValueError(f"cannot read '{tok}' (e.g. 12C, 12VS, 12VS:4; codes {', '.join(LABELS)})")
    return int(m.group(1)), m.group(2), (int(m.group(3)) if m.group(3) else None)


def cand_uid(subj, r):
    """stable candidate identity across detector re-runs (same fingerprint as match_calls)"""
    return f"{subj}:{int(r['vox_i'])}:{int(r['vox_j'])}:{int(r['vox_k'])}:{float(r['volume_mm3']):g}"


def append_rows(path, rows, key):
    """append rows to a CSV table, replacing earlier rows with the same key columns"""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    new = pd.DataFrame(rows)
    if os.path.exists(path):
        old = pd.read_csv(path)
        if len(new):
            k_old = old[key].astype(str).agg("|".join, axis=1)
            k_new = set(new[key].astype(str).agg("|".join, axis=1))
            old = old[~k_old.isin(k_new)]
        new = pd.concat([old, new], ignore_index=True)
    new.to_csv(path, index=False)
    return new


# ---- v4.17 provenance helpers
def stale_against(path, sources):
    """v5.1: the existing sources that are NEWER than path (empty list = path is fresh; path missing = all of them)"""
    if not os.path.exists(path): return [s for s in sources if os.path.exists(s)]
    t = os.path.getmtime(path)
    return [s for s in sources if os.path.exists(s) and os.path.getmtime(s) > t]


def use_derived(path, sources, what):
    """v5.1 freshness gate for a derived file: True = use it. Stale -> ignored with a message, or (CSS_QC_STRICT=1)
    stop. Missing -> False, silently (callers decide whether it is required)."""
    if not os.path.exists(path): return False
    newer = stale_against(path, sources)
    if not newer: return True
    msg = f"{what} ({os.path.basename(path)}) is older than {', '.join(os.path.basename(s) for s in newer)}"
    if os.environ.get("CSS_QC_STRICT") == "1": sys.exit(f"ERROR: {msg} - CSS_QC_STRICT=1 stops (re-run the step that makes it)")
    print(f"warning: {msg} - ignored"); return False


def fresh(path, ref):
    """True if path exists and is not older than ref (a derived file made after its source was imported)"""
    return os.path.exists(path) and (not os.path.exists(ref) or os.path.getmtime(path) >= os.path.getmtime(ref))


def sha256(path, block=1 << 20):
    import hashlib
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(block), b""):
            h.update(chunk)
    return h.hexdigest()


MANIFEST_SCHEMA = "css-manifest/1.0"


def build_id():
    """v5.1: the package build. git archive fills scripts/BUILD (export-subst); a source checkout asks git"""
    p = os.path.join(os.path.dirname(os.path.abspath(__file__)), "BUILD")
    if os.path.exists(p):
        t = open(p).read().strip()
        if t and "$Format" not in t: return t
    try:
        import subprocess
        r = subprocess.run(["git", "-C", os.path.dirname(os.path.abspath(__file__)), "rev-parse", "HEAD"],
                           capture_output=True, text=True, timeout=5)
        if r.returncode == 0: return r.stdout.strip() + " (source checkout)"
    except Exception:
        pass
    return "unknown"


# P2.2 addendum item 13 (2026-12-08): acquisition parameters from the sidecar of the SWI NIfTI that was actually imported.
# Before P2.2 css_qc.read_acq and score_css took the FIRST non-phase JSON in raw/ID/SWI in alphabetical order, which can belong to
# another series. run_css.sh (via swi_resample.py) now records the chosen NIfTI + its sidecar in the manifest ("swi_source").
# Exams without that record (every exam processed before P2.2) keep the old rule unchanged, so their outputs do not change.
SWI_SEQ_PAT = r"swi|swan|swip|susc"
def _is_phase_json(js):
    it = " ".join(js.get("ImageType", []) or []).upper()
    return "PHASE" in it or " P " in f" {it} "
def swi_sidecar(b, subj):
    """-> (json dict or None, mode, relative sidecar path or None); mode 'chosen' (manifest record) / 'legacy' (old rule) / None"""
    import json, glob
    mp = f"{b}/review/{subj}_manifest.json"
    try:
        src = (json.load(open(mp)).get("swi_source") or {}) if os.path.exists(mp) else {}
    except Exception:
        src = {}
    if src:
        sc = src.get("sidecar")
        if sc and os.path.exists(os.path.join(b, sc)):
            try:
                return json.load(open(os.path.join(b, sc))), "chosen", sc
            except Exception:
                pass
        return None, "chosen", None
    for jp in sorted(glob.glob(f"{b}/raw/{subj}/SWI/*.json")):
        try:
            js = json.load(open(jp))
        except Exception:
            continue
        if _is_phase_json(js):
            continue
        return js, "legacy", os.path.relpath(jp, b)
    return None, None, None
def swi_sequence(js):
    """'SWI' when ImageType OR SeriesDescription / ProtocolName names SWI / SWAN / SWIp / susceptibility; 'T2*-GRE' otherwise; 'unknown' without a sidecar"""
    import re
    if not js:
        return "unknown"
    txt = " ".join([" ".join(js.get("ImageType", []) or []), str(js.get("SeriesDescription", "") or ""), str(js.get("ProtocolName", "") or "")])
    return "SWI" if re.search(SWI_SEQ_PAT, txt, re.I) else "T2*-GRE"
def nifti_slice_mm(b, subj):
    """slice spacing of data/ID_swi.nii (the largest voxel side of an axial scan), or None"""
    try:
        import nibabel as nib
        z = nib.load(f"{b}/data/{subj}_swi.nii").header.get_zooms()[:3]
        return round(float(z[2]), 4)
    except Exception:
        return None


def update_manifest(b, subj, section, data):
    """merge {section: data} into review/ID_manifest.json (one machine-readable provenance record per case)"""
    import json
    p = f"{b}/review/{subj}_manifest.json"
    m = json.load(open(p)) if os.path.exists(p) else {"subject": subj}
    m["schema_version"] = MANIFEST_SCHEMA            # v5.1: machine-readable schema id (docs/CHANGELOG_v5.1.md)
    m[section] = data
    os.makedirs(os.path.dirname(p), exist_ok=True)
    json.dump(m, open(p, "w"), indent=2, default=str)


def environment_record():
    """python / package / FreeSurfer versions for the manifest"""
    import platform, importlib
    rec = {"python": platform.python_version(), "platform": platform.platform(), "build": build_id()}
    for mod in ("numpy", "scipy", "nibabel", "pandas", "skimage", "matplotlib"):
        try:
            rec[mod] = importlib.import_module(mod).__version__
        except Exception:
            rec[mod] = None
    fs = os.environ.get("FREESURFER_HOME", "")
    stamp = os.path.join(fs, "build-stamp.txt")
    rec["freesurfer"] = open(stamp).read().strip() if os.path.exists(stamp) else (fs or None)
    return rec


def label_class(label):
    """fine expert label -> display / agreement class (shared by surface_overlay.py and consensus.py)"""
    if label == "cSS": return "cSS"
    if label == "uncertain": return "uncertain"
    if label == "vein_surface": return "surface_vein"
    if label.startswith("vein_") or label == "thrombosed_vein": return "other_vein"
    if label.startswith("artifact"): return "artifact"
    return "other_normal"


def cohen_kappa(a, b, categories=None, weights=None):
    """Cohen's kappa for two raters; weights=None (unweighted), 'linear' or 'quadratic' (ordered categories)"""
    a, b = list(a), list(b)
    cats = list(categories) if categories is not None else sorted(set(a) | set(b))
    if len(a) == 0 or len(cats) < 2:
        return float("nan")
    k = {c: i for i, c in enumerate(cats)}; n = len(cats)
    O = np.zeros((n, n))
    for x, y in zip(a, b):
        O[k[x], k[y]] += 1
    O /= O.sum()
    E = np.outer(O.sum(1), O.sum(0))
    i, j = np.meshgrid(np.arange(n), np.arange(n), indexing="ij")
    W = np.where(i == j, 0.0, 1.0) if weights is None else (np.abs(i - j) / (n - 1)) ** (2 if weights == "quadratic" else 1)
    den = (W * E).sum()
    return float(1 - (W * O).sum() / den) if den > 0 else float("nan")


def skeleton_length(sk, vox):
    """v4.18: centre-line length (mm) of a 2-D skeleton from its steps (detect_css used pixels x vox[0], which
    undercounts diagonals): orthogonal steps vox[0] / vox[1], diagonal steps their hypotenuse; a diagonal is
    skipped where an orthogonal corner already joins the two pixels"""
    import numpy as np
    sk = np.asarray(sk, bool); a, b = float(vox[0]), float(vox[1]); d = float(np.hypot(a, b))
    h = sk[1:, :] & sk[:-1, :]; v = sk[:, 1:] & sk[:, :-1]
    d1 = sk[1:, 1:] & sk[:-1, :-1] & ~(sk[1:, :-1] | sk[:-1, 1:])
    d2 = sk[1:, :-1] & sk[:-1, 1:] & ~(sk[1:, 1:] | sk[:-1, :-1])
    return float(h.sum() * a + v.sum() * b + (d1.sum() + d2.sum()) * d)


def radius_profile(mask, vox, sample=None):
    """v4.18: in-plane half-width (mm) along the 2-D centre line, slice by slice (cf. Avadiappan 2020: radius from a
    Euclidean distance transform). Distance to the nearest outside voxel (sampling vox[0], vox[1]) minus half a voxel,
    read on the skeleton of `sample` (default: the mask itself), so a 1-voxel-wide line reads half a voxel and a
    3-voxel-wide band 1.5 voxels. Quantised at the in-plane voxel size: compare only within one protocol."""
    import numpy as np
    from scipy import ndimage as ndi
    from skimage.morphology import skeletonize
    mask = np.asarray(mask, bool); sample = mask if sample is None else np.asarray(sample, bool)
    half = 0.5 * float(np.sqrt(vox[0] * vox[1])); out = []
    for k in range(mask.shape[2]):
        s = sample[:, :, k] & mask[:, :, k]
        if not s.any(): continue
        e = ndi.distance_transform_edt(np.pad(mask[:, :, k], 1), sampling=vox[:2])[1:-1, 1:-1]
        sk = skeletonize(s) & s
        out.append(e[sk] - half)
    return np.concatenate(out) if out else np.zeros(0)


GAMMA_HZ_T = 42.577e6       # proton gyromagnetic ratio / 2 pi


def susceptibility_signal(chi_ppm, vox, affine, b0_t=3.0, te_s=0.020, pad=16):
    """v4.18 susceptibility forward model for synthetic lesions (cf. CenSynCMB 2026: dipole kernel + static dephasing).
    chi_ppm: susceptibility DIFFERENCE map (ppm, 0 = host tissue). The field perturbation (ppm of B0) is the
    convolution with the unit dipole, done in k-space: D(k) = 1/3 - (k.b0)^2 / |k|^2, with b0 the scanner z axis
    expressed in the array axes (oblique acquisitions handled through the affine). Phase = 2 pi gamma B0 TE field.
    Intravoxel dephasing for a field that varies linearly across the voxel: |sinc| along each axis of the local
    phase gradient x voxel size. Returns (phase_rad, dephasing_attenuation 0-1). An approximation for
    augmentation and stress tests - not a full GRE / SWI / QSM simulator."""
    import numpy as np
    chi = np.pad(np.asarray(chi_ppm, np.float64), pad)
    vox = np.asarray(vox, float)
    R = np.asarray(affine, float)[:3, :3] / vox[None, :]
    b0 = R.T @ np.array([0.0, 0.0, 1.0]); b0 /= np.linalg.norm(b0)          # B0 (world z) in array axes
    k = np.meshgrid(*[np.fft.fftfreq(n, d=v) for n, v in zip(chi.shape, vox)], indexing="ij")
    k2 = k[0] ** 2 + k[1] ** 2 + k[2] ** 2
    kb = k[0] * b0[0] + k[1] * b0[1] + k[2] * b0[2]
    with np.errstate(invalid="ignore", divide="ignore"):
        D = 1.0 / 3.0 - np.where(k2 > 0, kb ** 2 / k2, 0.0)
    D[0, 0, 0] = 0.0
    field = np.real(np.fft.ifftn(np.fft.fftn(chi) * D))[pad:-pad, pad:-pad, pad:-pad]       # ppm
    phase = 2 * np.pi * GAMMA_HZ_T * b0_t * te_s * field * 1e-6
    att = np.ones_like(phase)
    for ax in range(3):
        g = np.gradient(phase, vox[ax], axis=ax)                                # rad / mm
        att *= np.abs(np.sinc(g * vox[ax] / (2 * np.pi)))
    return phase.astype(np.float32), att.astype(np.float32)


# ---- v5.0 phase helpers (moved unchanged from make_swi.py so the detector's mimic layer uses the same filter)
def phase_to_radians(P):
    """phase image -> (radians float32, description). Scanner units (range wider than 2 pi + 0.5, e.g.
    -4096..4095 or 0..4095) are rescaled linearly to -pi..pi; anything else is taken to be radians already."""
    import numpy as np
    P = np.asarray(P, np.float32)
    lo, hi = float(np.nanmin(P)), float(np.nanmax(P))
    if hi - lo > 2 * np.pi + 0.5:
        return (P - lo) / (hi - lo) * 2 * np.pi - np.pi, f"scanner units {lo:g}..{hi:g} -> radians"
    return P, "radians"


def homodyne_highpass(P_rad, vox, si, sigma_mm=4.0):
    """wrap-safe homodyne high-pass, slice by slice in the plane perpendicular to array axis `si` (the S-I axis):
    angle(z * conj(lowpass z)), Gaussian low-pass sigma_mm in-plane, 0 along si (as in make_swi.py since v4.18)"""
    import numpy as np
    from scipy import ndimage as ndi
    z = np.exp(1j * np.asarray(P_rad).astype(np.float64))
    sig = [0.0, 0.0, 0.0]
    for ax in range(3):
        if ax != si: sig[ax] = sigma_mm / vox[ax]
    lp = ndi.gaussian_filter(z.real, sig) + 1j * ndi.gaussian_filter(z.imag, sig)
    return np.angle(z * np.conj(lp)).astype(np.float32)

