"""ALBUS outline refinement (2026-11-28, audit 2026-11-27 Doc 4 / Milestone 3): a deterministic, interpretable extent for every candidate.

Why: the detector's candidate mask (and the outline the reviewer sees) is the RIDGE CORE - voxels that are dark (z < -2) AND among the top
20 % of a 2-D Sato ridge response. Blooming margins and the flat centre of wide bands drop out, so the outline is narrower and more
fragmented than the visible lesion. The full extent already existed only for ACCEPTED candidates at scoring (score_css.py: grown into the
detector's dark map, <= 5 mm), and was never shown.

What (one rule, the same as score_css's grading mask, applied to EVERY candidate):
  extent_i = 6-connected propagation from candidate i's core through the detector's dark map work/ID_dark.nii.gz (= detector search zone AND
             darkness z < -1.5: pial band, minus white matter / deep nuclei / the skull-strip rim), limited to GROW_MM (5 mm) from the core;
             a voxel reachable from two candidates goes to the core whose growth reaches it first (no overlapping outlines; 1.1);
  measures   core / extent volume, growth ratio, slices, extent (mm), thickness (sheet thickness 2 x volume / surface area, mm; 1.1), inside / outside contrast
             (median SWI inside vs a 1-2 mm ring), and 'cap_frac' = share of the extent's boundary where the 5 mm limit stopped growth into further dark voxels (a leak warning: the growth was
             stopped by the limit, not by the image).
It never decides that something is cSS: it outlines, it measures. Outputs (derived, versioned): review/ID_candidates_extent.nii.gz (int16,
candidate ids, SWI grid) + review/ID_extent.csv + review/ID_extent.json (version, inputs sha256)."""
import hashlib, json, os
import numpy as np
from scipy import ndimage as ndi

VERSION = "albus-extent/1.2"   # 1.2 (2026-12-03, P1 merge review): soft-flagged candidates (soft_rule_first) never change a non-flagged extent -
#   pass 1 grows the non-flagged cores exactly as production (flagged cores are barriers, like excluded objects); pass 2 gives each flagged
#   object its own extent with the non-flagged cores + extents and the barrier set as walls. No flagged objects -> byte-identical to 1.1.
#   Reason: under 1.1, 102 of 532 production objects on the 26 marked exams changed extent (Dice < 0.95) when soft rules were on.
COMPATIBLE = ("albus-extent/1.1",)    # stored 1.1 extents stay current for lists without flagged objects (identical output by construction)
# 1.1 (2026-12-02): reach-order assignment, own-core limit, excluded objects as barriers, thickness 2V/A, cap = stopped by the limit, extent_mm +1 voxel
GROW_MM = 5.0                       # = score_css.GROW_MM (the grading mask)
CAP_WARN = 0.2


def _sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""): h.update(b)
    return h.hexdigest()[:16]


def _sheet_thickness(sub, vox):
    """2 x volume / surface area of the voxel object (marching-cubes surface at the voxel faces): the thickness of a sheet, continuous
    and not quantised to voxel steps (a slab of thickness t reads t, minus a small edge term t / (1 + 2t / L)); a tube of diameter d
    reads d / 2 - a sheet-equivalent thickness, documented as such."""
    from skimage import measure
    if sub.sum() < 2: return float(np.min(vox))
    try:
        v, f, _, _ = measure.marching_cubes(np.pad(sub, 1).astype(np.float32), 0.5, spacing=tuple(float(x) for x in vox))
        A = float(measure.mesh_surface_area(v, f))
    except Exception: return None
    return 2.0 * float(sub.sum() * np.prod(vox)) / A if A > 0 else None


def refine(lab, dark, swi, vox, grow_mm=GROW_MM, barrier=None, flagged=None):
    """1.2: flagged = ids of soft-flagged candidates (soft_rule_first non-empty). None / empty -> the 1.1 rule unchanged (_grow). Otherwise:
    pass 1 = _grow(non-flagged cores, barrier | flagged cores) - the production input, so non-flagged extents equal production; pass 2 =
    _grow(flagged cores, barrier | non-flagged cores | pass-1 extents): a flagged object never takes a voxel a non-flagged one gets."""
    fl = sorted({int(x) for x in (flagged or ())})
    if not fl:
        return _grow(lab, dark, swi, vox, grow_mm, barrier)
    lab = np.ascontiguousarray(lab, dtype=np.int32)
    isf = np.isin(lab, fl)
    base_bar = np.zeros(lab.shape, bool) if barrier is None else np.asarray(barrier, bool)
    labN = np.where(isf, 0, lab)
    outN, MN = _grow(labN, dark, swi, vox, grow_mm, base_bar | isf)
    labF = np.where(isf, lab, 0)
    outF, MF = _grow(labF, dark, swi, vox, grow_mm, base_bar | (labN > 0) | (outN > 0))
    out = outN.copy(); out[outF > 0] = outF[outF > 0]
    M = {}
    for k, v in MN.items(): M[k] = dict(v, flagged=False)
    for k, v in MF.items(): M[k] = dict(v, flagged=True)
    return out, dict(sorted(M.items()))


def _grow(lab, dark, swi, vox, grow_mm=GROW_MM, barrier=None):
    """lab: int candidate label map (core), dark: bool dark map, swi: float image, vox: voxel size mm, barrier: bool map growth may not
    enter (the detector's EXCLUDED objects) -> (extent label map, {id: measures}).
    1.1 (2026-12-02 ALBUS audit): voxels are given to the core whose growth reaches them first through the dark map (watershed on the
    distance to the cores, 6-connected) instead of the straight-line-nearest core (1.0 dropped voxels reachable only from one core but
    nearer another across a gap); each extent is limited to grow_mm from ITS OWN core; excluded objects are barriers; thickness = 2 V / A;
    cap_frac = share of the extent's boundary where growth was stopped by the limit (a dark, allowed neighbour beyond grow_mm), not the
    share of voxels further out than grow_mm - max(voxel) (which rose with slice thickness); extent_mm counts the end voxels (+1 per axis)."""
    from skimage.segmentation import watershed
    # C order everywhere: NIfTI arrays arrive Fortran-ordered and skimage's watershed silently mis-reads mixed memory layouts (found on real
    # data 2026-12-02: growth collapsed to the core)
    lab = np.ascontiguousarray(lab, dtype=np.int32); dark = np.ascontiguousarray(dark, dtype=bool); vox = np.asarray(vox, float)[:3]
    bar = np.zeros(lab.shape, bool) if barrier is None else np.ascontiguousarray(np.asarray(barrier, bool) & (lab == 0))
    cores = lab > 0
    if not cores.any(): return np.zeros(lab.shape, np.int16), {}
    # work inside the bounding box of everything growth can touch (memory: the whole-volume watershed is not needed)
    mgv = np.ceil(grow_mm / vox).astype(int) + 1; nz_ = np.argwhere(cores); lo = np.maximum(nz_.min(0) - mgv, 0); hi = np.minimum(nz_.max(0) + mgv + 1, lab.shape)
    B = tuple(slice(a, b) for a, b in zip(lo, hi)); lb = lab[B]; cb = lb > 0
    dist = ndi.distance_transform_edt(~cb, sampling=vox)
    allowed = (dark[B] & ~bar[B] & (dist <= grow_mm)) | cb
    ws = np.zeros(lab.shape, np.int32); ws[B] = watershed(np.ascontiguousarray(dist), markers=np.ascontiguousarray(lb), mask=np.ascontiguousarray(allowed), connectivity=1)
    S6 = ndi.generate_binary_structure(3, 1)
    out = np.zeros(lab.shape, np.int16); M = {}
    objs = ndi.find_objects(ws); mg = np.ceil((3.0 + grow_mm) / vox).astype(int) + 1             # margin: own-core limit + 1-2 mm contrast ring
    for i, sl in enumerate(objs, start=1):
        if sl is None: continue
        pad = tuple(slice(max(s.start - m_, 0), min(s.stop + m_, n)) for s, m_, n in zip(sl, mg, lab.shape))
        c = lab[pad] == i
        if not c.any(): continue
        own = ndi.distance_transform_edt(~c, sampling=vox)
        e = (ws[pad] == i) & (own <= grow_mm + 1e-6)
        L_, _ = ndi.label(e | c, structure=S6); ids = np.unique(L_[c]); keep = np.isin(L_, ids[ids > 0]) | c
        out[pad][keep] = i
        sub = keep; v3 = float(np.prod(vox)); cz = np.argwhere(sub)
        dout = ndi.distance_transform_edt(~sub, sampling=vox); ring = (dout <= 2.0) & (dout > 1.0)
        si = np.asarray(swi[pad], float)
        med_in = float(np.median(si[sub])) if sub.any() else None; med_out = float(np.median(si[ring])) if ring.any() else None
        edge = sub & ~ndi.binary_erosion(sub, S6, border_value=0)
        blocked = dark[pad] & ~bar[pad] & ~sub & (lab[pad] == 0) & (own > grow_mm)                  # growth would have continued here
        capb = edge & ndi.binary_dilation(blocked, S6)
        th = _sheet_thickness(sub, vox)
        M[i] = dict(core_vox=int(c.sum()), extent_vox=int(sub.sum()), core_mm3=round(float(c.sum() * v3), 1), extent_mm3=round(float(sub.sum() * v3), 1),
                    growth_ratio=round(float(sub.sum() / max(c.sum(), 1)), 2), core_slices=int(len(np.unique(np.argwhere(c)[:, 2]))),
                    extent_slices=int(len(np.unique(cz[:, 2]))), extent_mm=round(float(np.linalg.norm((np.ptp(cz, axis=0) + 1) * vox)), 1),
                    thickness_mm=round(th, 2) if th is not None else None,
                    contrast_in_out=round(med_in / med_out, 3) if med_in is not None and med_out else None,
                    cap_frac=round(float(capb.sum() / max(edge.sum(), 1)), 3))
        M[i]["leak_warning"] = bool(M[i]["cap_frac"] > CAP_WARN)
    return out, M


def refine_v10(lab, dark, swi, vox, grow_mm=GROW_MM):
    """albus-extent/1.0, kept verbatim for the archived geometry audit and for 1.0 vs 1.1 comparisons (never used for display)"""
    """lab: int candidate label map (core), dark: bool dark map, swi: float image, vox: voxel size mm -> (extent label map, {id: measures})"""
    lab = np.asarray(lab).astype(np.int32); dark = np.asarray(dark, bool); vox = np.asarray(vox, float)[:3]
    cores = lab > 0
    if not cores.any(): return np.zeros(lab.shape, np.int16), {}
    dist, (ii, jj, kk) = ndi.distance_transform_edt(~cores, sampling=vox, return_indices=True)
    nearest = lab[ii, jj, kk]                                            # id of the nearest core (Voronoi in mm)
    allowed = (dark & (dist <= grow_mm)) | cores
    grown = ndi.binary_propagation(cores, structure=ndi.generate_binary_structure(3, 1), mask=allowed)
    ext = np.where(grown, nearest, 0).astype(np.int16)
    # a voxel assigned to a core it is not connected to (through the Voronoi split) is dropped
    out = np.zeros(lab.shape, np.int16); M = {}
    objs = ndi.find_objects(ext); mg = np.ceil(3.0 / vox).astype(int) + 1             # margin for the 1-2 mm contrast ring
    for i, sl in enumerate(objs, start=1):
        if sl is None: continue
        pad = tuple(slice(max(s.start - m_, 0), min(s.stop + m_, n)) for s, m_, n in zip(sl, mg, lab.shape))
        e = ext[pad] == i; c = lab[pad] == i
        if not c.any(): continue
        L_, _ = ndi.label(e, structure=ndi.generate_binary_structure(3, 1)); keep = np.isin(L_, np.unique(L_[c & e])[np.unique(L_[c & e]) > 0]) | c
        out[pad][keep] = i
        sub = keep; v3 = float(np.prod(vox)); cz = np.argwhere(sub)
        ins = ndi.distance_transform_edt(np.pad(sub, 1), sampling=vox)[1:-1, 1:-1, 1:-1][sub]
        ring = (ndi.distance_transform_edt(~sub, sampling=vox) <= 2.0) & (ndi.distance_transform_edt(~sub, sampling=vox) > 1.0)
        si = np.asarray(swi[pad], float)
        med_in = float(np.median(si[sub])) if sub.any() else None; med_out = float(np.median(si[ring])) if ring.any() else None
        dcore = dist[pad][sub]
        M[i] = dict(core_vox=int(c.sum()), extent_vox=int(sub.sum()), core_mm3=round(float(c.sum() * v3), 1), extent_mm3=round(float(sub.sum() * v3), 1),
                    growth_ratio=round(float(sub.sum() / max(c.sum(), 1)), 2), core_slices=int(len(np.unique(np.argwhere(c)[:, 2]))),
                    extent_slices=int(len(np.unique(cz[:, 2]))), extent_mm=round(float(np.linalg.norm(np.ptp(cz, axis=0) * vox)), 1),
                    thickness_mm=round(float(2 * np.median(ins)), 2) if len(ins) else None,
                    contrast_in_out=round(med_in / med_out, 3) if med_in is not None and med_out else None,
                    cap_frac=round(float((dcore > grow_mm - max(vox)).mean()), 3) if len(dcore) else 0.0)
        M[i]["leak_warning"] = bool(M[i]["cap_frac"] > CAP_WARN)
    return out, M


def run(base, sid, write=True):
    """-> dict(version, inputs, measures {id: ...}, path) for one study; reads data/ID_swi.nii, review/ID_candidates.nii.gz, work/ID_dark.nii.gz"""
    import nibabel as nib
    p = dict(swi=os.path.join(base, "data", f"{sid}_swi.nii"), cand=os.path.join(base, "review", f"{sid}_candidates.nii.gz"),
             dark=os.path.join(base, "work", f"{sid}_dark.nii.gz"))
    miss = [k for k, v in p.items() if not os.path.exists(v)]
    if miss: raise FileNotFoundError(f"{sid}: missing {', '.join(miss)} - the extent needs the detector's outputs")
    xp = os.path.join(base, "review", f"{sid}_excluded.nii.gz")
    if os.path.exists(xp): p["excl"] = xp                                                       # the detector's excluded objects: growth barrier (1.1)
    S = nib.load(p["swi"]); C = nib.load(p["cand"]); D = nib.load(p["dark"])
    if C.shape[:3] != S.shape[:3] or D.shape[:3] != S.shape[:3]: raise ValueError(f"{sid}: candidate / dark map not on the SWI grid")
    X = None
    if "excl" in p:
        XI = nib.load(p["excl"]); X = np.asarray(XI.dataobj) > 0 if XI.shape[:3] == S.shape[:3] else None
    fl = flagged_ids(base, sid)
    ext, M = refine(np.asarray(C.dataobj), np.asarray(D.dataobj) > 0, np.asarray(S.dataobj, np.float32), S.header.get_zooms()[:3], barrier=X, flagged=fl)
    rec = dict(version=VERSION, study=sid, grow_mm=GROW_MM, inputs={k: _sha(v) for k, v in p.items()},
               rule="6-connected growth of each candidate core through the detector dark map (zone AND z < -1.5), within 5 mm of its own core, excluded objects as barriers; the core whose growth reaches a voxel first keeps it",
               note="derived outline for display and measurement; never a label and never a decision", measures={str(k): v for k, v in M.items()})
    if fl: rec.update(flagged=fl, flagged_rule="soft-flagged candidates grow second, walled by the non-flagged cores and extents and the excluded objects (1.2)")
    if write:
        rd = os.path.join(base, "review"); out = os.path.join(rd, f"{sid}_candidates_extent.nii.gz")
        nib.save(nib.Nifti1Image(ext, S.affine), out + ".tmp.nii.gz"); os.replace(out + ".tmp.nii.gz", out)
        import csv
        cols = ["cand_id"] + list(next(iter(M.values())).keys()) if M else ["cand_id"]
        with open(os.path.join(rd, f"{sid}_extent.csv.tmp"), "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=cols); w.writeheader(); [w.writerow(dict(cand_id=k, **v)) for k, v in sorted(M.items())]
        os.replace(os.path.join(rd, f"{sid}_extent.csv.tmp"), os.path.join(rd, f"{sid}_extent.csv"))
        with open(os.path.join(rd, f"{sid}_extent.json.tmp"), "w") as f: json.dump(rec, f, indent=1)
        os.replace(os.path.join(rd, f"{sid}_extent.json.tmp"), os.path.join(rd, f"{sid}_extent.json")); rec["path"] = out
    return rec


def flagged_ids(base, sid):
    """ids of soft-flagged candidates (soft_rule_first non-empty) in review/ID_candidates.csv; [] for production lists (no such column)"""
    import csv
    p = os.path.join(base, "review", f"{sid}_candidates.csv")
    if not os.path.exists(p): return []
    with open(p, newline="") as f:
        return sorted(int(float(r["cand_id"])) for r in csv.DictReader(f) if (r.get("soft_rule_first") or "").strip())


def current(base, sid):
    """the stored extent when its inputs are unchanged, else None (stale outputs are never shown)"""
    jp = os.path.join(base, "review", f"{sid}_extent.json"); xp = os.path.join(base, "review", f"{sid}_candidates_extent.nii.gz")
    if not (os.path.exists(jp) and os.path.exists(xp)): return None
    try:
        rec = json.load(open(jp))
        if rec.get("version") != VERSION and not (rec.get("version") in COMPATIBLE and not flagged_ids(base, sid)): return None
        ep = os.path.join(base, "review", f"{sid}_excluded.nii.gz")
        if os.path.exists(ep) != ("excl" in rec["inputs"]): return None                               # excluded objects appeared / vanished
        for k, rel in (("swi", f"data/{sid}_swi.nii"), ("cand", f"review/{sid}_candidates.nii.gz"), ("dark", f"work/{sid}_dark.nii.gz"), ("excl", f"review/{sid}_excluded.nii.gz")):
            if k not in rec["inputs"] and k == "excl": continue
            if _sha(os.path.join(base, rel)) != rec["inputs"].get(k): return None
        return dict(rec, path=xp)
    except Exception: return None
