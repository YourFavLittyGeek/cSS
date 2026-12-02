#!/usr/bin/env python3
"""Segmentation geometry audit of the ALBUS full extent (2026-12-01, user's audit request). READ ONLY.

usage: segmentation_geometry_audit.py PROJECT OUT_DIR [--studies S1,S2] [--robust-max 20] [--synthetic-only]
PROJECT is only read: nothing in it is written, moved or overwritten (no mask, no measurement, no record). OUT_DIR must lie outside PROJECT.
Every extent here is recomputed in memory with the albus-extent/1.0 rule (uengine/imaging/refine.py refine_v10, the rule this audit documented) or a candidate alternative.

Parts (synthetic evidence is kept apart from real MRI evidence in every output):
  S   SYNTHETIC phantoms with a known lesion: which growth rule recovers the lesion, and how often it captures an adjacent vessel or CSF
  R1  REAL: expert-corrected outlines (review/ID_refmask_by_*.nii.gz) vs the core, fixed growth limits 0-8 mm and adaptive rules
  R2  REAL: what the growth shell (extent minus core) is made of - cortex / CSF / white matter / other labels / vessel map - by expert call;
      for corrected candidates also what the extent added that the expert removed, and what the expert added that the extent missed
  R3  REAL: repeatability and spatial stability of the 7 extent measures (exact repeat, translation, dark map +-1 voxel, core +-1 voxel,
      every second slice, growth limit 4 / 6 mm): ICC(A,1), Spearman, median relative change
  R4  REAL: the 7 measures from the extent vs the same measures from the expert outline (validity)
  R5  REAL: traceability - core / extent / reference / anatomy provenance, staleness
"""
import csv
import glob
import hashlib
import json
import os
import sys
import time

import numpy as np
from scipy import ndimage as ndi

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "unified_engine"))
from uengine.imaging import refine as RF                      # noqa: E402
from uengine.imaging import seg_metrics as SM                 # noqa: E402

FIXED = [0.0, 1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0]
THICK_K = [1.0, 1.5, 2.0, 3.0]                                 # adaptive: limit = k x core thickness, clipped to [1, 8] mm
KNEE_F = [0.05, 0.1, 0.2]                                      # adaptive: stop where growth per mm < f x core volume
MEAS = ["extent_mm3", "growth_ratio", "thickness_mm", "contrast_in_out", "extent_slices", "extent_mm", "cap_frac"]
S6 = ndi.generate_binary_structure(3, 1)


# ------------------------------------------------------------------ growth rules (production rule reproduced, then generalised)
class Field:
    """per-study geometry shared by every rule: nearest core (Voronoi in mm) and the distance to it"""
    def __init__(self, lab, dark, vox):
        self.lab = np.asarray(lab).astype(np.int32); self.dark = np.asarray(dark, bool); self.vox = np.asarray(vox, float)[:3]
        self.cores = self.lab > 0
        self.dist, ind = ndi.distance_transform_edt(~self.cores, sampling=self.vox, return_indices=True)
        self.nearest = self.lab[tuple(ind)]; self.ids = [int(i) for i in np.unique(self.lab) if i > 0]

    def grow(self, limit):
        """limit: mm (scalar) or {id: mm} -> extent label map (same rule as refine.refine: 6-connected propagation from the cores through
        the dark map within the limit, nearest core wins, pieces not connected to their own core dropped)"""
        if isinstance(limit, dict):
            L = np.zeros(int(self.lab.max()) + 1); [L.__setitem__(i, float(v)) for i, v in limit.items()]; lim = L[self.nearest]
        else: lim = float(limit)
        allowed = (self.dark & (self.dist <= lim)) | self.cores
        grown = ndi.binary_propagation(self.cores, structure=S6, mask=allowed)
        ext = np.where(grown, self.nearest, 0).astype(np.int32); out = np.zeros_like(ext)
        for i, sl in enumerate(ndi.find_objects(ext), start=1):
            if sl is None: continue
            e = ext[sl] == i; c = self.lab[sl] == i
            if not c.any(): continue
            L_, _ = ndi.label(e, structure=S6); keep_ids = np.unique(L_[c & e]); keep_ids = keep_ids[keep_ids > 0]
            out[sl][np.isin(L_, keep_ids) | c] = i
        return out

    def core_thickness(self):
        """2 x median inscribed radius of each core (mm)"""
        out = {}
        for i, sl in enumerate(ndi.find_objects(self.lab), start=1):
            if sl is None: continue
            c = np.pad(self.lab[sl] == i, 1)
            if not c.any(): continue
            out[i] = float(2 * np.median(ndi.distance_transform_edt(c, sampling=self.vox)[c]))
        return out

    def knee_limits(self, ext8, f, gmax=8.0, step=0.5):
        """per candidate: the smallest g where the extent within g mm stops growing by >= f x core volume per mm (from the 8 mm extent)"""
        out = {}
        for i, sl in enumerate(ndi.find_objects(ext8), start=1):
            if sl is None: continue
            m = ext8[sl] == i; d = self.dist[sl][m]; nc = max(int((self.lab[sl] == i).sum()), 1); g = step
            while g < gmax:
                if ((d > g) & (d <= g + 1.0)).sum() < f * nc: break
                g += step
            out[i] = g
        return out


def rules(F):
    """-> {rule name: extent label map}"""
    R = {f"fixed_{g:g}mm": F.grow(g) for g in FIXED}
    th = F.core_thickness()
    for k in THICK_K: R[f"thick_x{k:g}"] = F.grow({i: float(np.clip(k * t, 1.0, 8.0)) for i, t in th.items()})
    for f in KNEE_F: R[f"knee_{f:g}"] = F.grow(F.knee_limits(R["fixed_8mm"], f))
    return R


# ------------------------------------------------------------------ measures (refine.refine's formulas, for any mask)
def measures(mask, core, swi, vox, dist=None, grow_mm=RF.GROW_MM):
    vox = np.asarray(vox, float); v3 = float(np.prod(vox)); cz = np.argwhere(mask)
    if not len(cz): return None
    ins = ndi.distance_transform_edt(np.pad(mask, 1), sampling=vox)[1:-1, 1:-1, 1:-1][mask]
    dout = ndi.distance_transform_edt(~mask, sampling=vox); ring = (dout <= 2.0) & (dout > 1.0)
    mi = float(np.median(swi[mask])); mo = float(np.median(swi[ring])) if ring.any() else None
    m = dict(extent_mm3=round(float(mask.sum() * v3), 1), growth_ratio=round(float(mask.sum() / max(core.sum(), 1)), 2),
             thickness_mm=round(float(2 * np.median(ins)), 2), contrast_in_out=round(mi / mo, 3) if mo else None,
             extent_slices=int(len(np.unique(cz[:, 2]))), extent_mm=round(float(np.linalg.norm(np.ptp(cz, axis=0) * vox)), 1))
    m["cap_frac"] = round(float((dist[mask] > grow_mm - vox.max()).mean()), 3) if dist is not None else None
    return m


def crop_of(*masks, pad=4, shape=None):
    P = np.argwhere(np.logical_or.reduce(masks)); lo = np.maximum(P.min(0) - pad, 0); hi = P.max(0) + pad + 1
    if shape is not None: hi = np.minimum(hi, shape)
    return tuple(slice(a, b) for a, b in zip(lo, hi))


# ------------------------------------------------------------------ statistics
def icc_a1(a, b):
    """ICC(A,1), two-way, absolute agreement, single measure (McGraw & Wong 1996)"""
    a = np.asarray(a, float); b = np.asarray(b, float); m = np.isfinite(a) & np.isfinite(b); Y = np.c_[a[m], b[m]]; n = len(Y)
    if n < 5: return None
    gm = Y.mean(); msr = 2 * ((Y.mean(1) - gm) ** 2).sum() / (n - 1); msc = n * ((Y.mean(0) - gm) ** 2).sum()
    mse = ((Y - Y.mean(1, keepdims=True) - Y.mean(0, keepdims=True) + gm) ** 2).sum() / (n - 1)
    d = msr + mse + 2 * (msc - mse) / n
    return None if d <= 0 else float((msr - mse) / d)


def spearman(a, b):
    a = np.asarray(a, float); b = np.asarray(b, float); m = np.isfinite(a) & np.isfinite(b)
    if m.sum() < 5 or np.std(a[m]) == 0 or np.std(b[m]) == 0: return None
    r = lambda x: np.argsort(np.argsort(x, kind="mergesort"), kind="mergesort")
    return float(np.corrcoef(r(a[m]), r(b[m]))[0, 1])


def boot_ci(vals, groups, stat=np.median, n=2000, seed=0):
    v = np.asarray(vals, float); g = np.asarray(groups).astype(str); u = np.unique(g); idx = {q: np.where(g == q)[0] for q in u}
    if len(u) < 3: return None
    rng = np.random.default_rng(seed); out = [stat(v[np.concatenate([idx[q] for q in rng.choice(u, len(u))])]) for _ in range(n)]
    return [float(np.percentile(out, 2.5)), float(np.percentile(out, 97.5))]


def q(v):
    v = np.asarray([x for x in v if x is not None and np.isfinite(x)], float)
    return None if not len(v) else dict(n=len(v), median=float(np.median(v)), p25=float(np.percentile(v, 25)), p75=float(np.percentile(v, 75)))


# ------------------------------------------------------------------ study I/O (read only)
def load_study(B, sid):
    import nibabel as nib
    S = nib.load(os.path.join(B, "data", f"{sid}_swi.nii"))
    out = dict(swi=np.asarray(S.dataobj, np.float32), vox=np.asarray(S.header.get_zooms()[:3], float),
               lab=np.asarray(nib.load(os.path.join(B, "review", f"{sid}_candidates.nii.gz")).dataobj).astype(np.int32),
               dark=np.asarray(nib.load(os.path.join(B, "work", f"{sid}_dark.nii.gz")).dataobj) > 0)
    for k, f in (("seg", f"work/{sid}_seg_swispace.nii.gz"), ("ves", f"work/{sid}_vessels.nii.gz"), ("brain", f"work/{sid}_brainmask.nii.gz")):
        p = os.path.join(B, f); out[k] = np.asarray(nib.load(p).dataobj) if os.path.exists(p) else None
    return out


def calls_of(B, sid):
    p = os.path.join(B, "review", f"{sid}_calls.csv"); out = {}
    if os.path.exists(p):
        for r in csv.DictReader(open(p)):
            c = (r.get("call") or "").strip(); c = "Vessel" if c == "Vein" else c
            if c: out[int(r["cand_id"])] = c
    return out


def anatomy_class(seg, brain):
    """per voxel: 1 cortex, 2 CSF, 3 white matter, 4 other labelled tissue, 0 outside (SynthSeg / aseg+aparc codes)"""
    s = seg.astype(np.int32); C = np.zeros(s.shape, np.int8)
    C[(s >= 1000) | np.isin(s, (3, 42))] = 1
    C[(s == 24) | ((s == 0) & (brain > 0 if brain is not None else False))] = 2
    C[np.isin(s, (2, 41, 7, 46, 77, 251, 252, 253, 254, 255))] = 3
    C[(C == 0) & (s > 0)] = 4
    return C


# ------------------------------------------------------------------ S: synthetic phantoms (known lesion)
def phantom(thick_mm, vessel_gap_mm, vox, seed):
    """a curved cortical cSS band of known thickness (truth); the detector-like 'dark map' = truth + a 0.5 mm partial-volume rim + a vessel
    tube running parallel at vessel_gap_mm (touching when gap <= 0) + a CSF dark patch; the 'core' = the central ridge of the band with
    30 % of its voxels dropped (fragmented, as on real SWI)"""
    rng = np.random.default_rng(seed); vox = np.asarray(vox, float); shp = tuple(int(x) for x in np.ceil(np.array([40, 40, 24]) / vox))
    Z = np.indices(shp).transpose(1, 2, 3, 0) * vox; x, y, z = Z[..., 0], Z[..., 1], Z[..., 2]
    surf = 14 + 3 * np.sin(y / 7.0)                                                   # curved pial surface along x
    depth = x - surf
    truth = (depth >= 0) & (depth <= thick_mm) & (np.abs(y - 20) <= 12) & (np.abs(z - 12) <= 6)
    rim = (depth >= -0.5) & (depth <= thick_mm + 0.5) & (np.abs(y - 20) <= 12.5) & (np.abs(z - 12) <= 6.5)
    vc = surf - vessel_gap_mm - 1.0                                                   # vessel axis outside the cortex, in the sulcal CSF
    vessel = ((x - vc) ** 2 + (z - 12) ** 2 <= 1.0) & (np.abs(y - 20) <= 18)
    csf = ((x - 8) ** 2 + (y - 32) ** 2 + (z - 12) ** 2) <= 4.0
    mid = np.abs(depth - thick_mm / 2) <= max(vox[0] * 0.6, thick_mm * 0.2)
    core = truth & mid & (rng.random(shp) > 0.3)
    L, n = ndi.label(core, structure=S6)
    if n > 1: core = L == (np.argmax(np.bincount(L.ravel())[1:]) + 1)                # one candidate (largest ridge piece)
    dark = rim | vessel | csf | core
    return core.astype(np.int32), dark, truth, vessel, vox


def synthetic(out):
    rows = []
    for vox in ((0.5, 0.5, 0.5), (0.5, 0.5, 2.0), (0.86, 0.86, 2.0)):
        for t in (1.0, 2.0, 3.0):
            for gap in (0.0, 1.0, 2.0, 4.0, 6.0):
                for seed in (0, 1):
                    core, dark, truth, vessel, vx = phantom(t, gap, vox, seed)
                    if not core.any(): continue
                    F = Field(core, dark, vx); R = rules(F)
                    for name, ext in R.items():
                        e = ext == 1; o = SM.overlap(truth, e, vx)
                        rows.append(dict(evidence="SYNTHETIC", vox="x".join(f"{v:g}" for v in vox), thick_mm=t, vessel_gap_mm=gap, seed=seed, rule=name,
                                         dice=o["dice"], sensitivity=o["sensitivity"], precision=o["precision"], hd95_mm=o["hd95_mm"],
                                         vessel_captured=float((e & vessel).sum() / max(vessel.sum(), 1)), core_dice=SM.overlap(truth, core > 0, vx)["dice"]))
    _csv(os.path.join(out, "S_synthetic_phantoms.csv"), rows)
    summ = {}
    for name in sorted({r["rule"] for r in rows}, key=_rule_order):
        rr = [r for r in rows if r["rule"] == name]
        summ[name] = dict(dice=q([r["dice"] for r in rr]), vessel_captured_share=float(np.mean([r["vessel_captured"] > 0.05 for r in rr])),
                          dice_thin_1mm=q([r["dice"] for r in rr if r["thick_mm"] == 1.0]), dice_thick_3mm=q([r["dice"] for r in rr if r["thick_mm"] == 3.0]),
                          vessel_when_gap_le_2mm=float(np.mean([r["vessel_captured"] > 0.05 for r in rr if r["vessel_gap_mm"] <= 2.0])))
    return dict(evidence="SYNTHETIC - mechanism only, not evidence about real lesions", n_phantoms=len(rows) // max(len(summ), 1), rules=summ)


def _rule_order(n):
    k = n.split("_")[0]; v = float(n.split("_")[1].rstrip("mm").lstrip("x")) if k != "knee" else float(n.split("_")[1])
    return ({"fixed": 0, "thick": 1, "knee": 2}[k], v)


def _csv(p, rows):
    if not rows: return
    cols = list(dict.fromkeys(k for r in rows for k in r))
    with open(p, "w", newline="") as f: w = csv.DictWriter(f, fieldnames=cols); w.writeheader(); [w.writerow(r) for r in rows]


# ------------------------------------------------------------------ R1 / R2 / R4: expert-corrected outlines
def ref_records(B, sid):
    recs = []
    for f in sorted(glob.glob(os.path.join(B, "review", f"{sid}_refmask_by_*.jsonl"))):
        for l in open(f):
            if l.strip(): recs.append(json.loads(l))
    last = {}
    for r in recs: last[int(r["cand_id"])] = r                             # the saved mask is the latest outline per candidate
    return last, len(recs)


def reference_part(B, sids, out):
    import nibabel as nib
    rows, comp_rows, valid_rows, trace = [], [], [], []
    for sid in sids:
        refp = sorted(glob.glob(os.path.join(B, "review", f"{sid}_refmask_by_*.nii.gz")))
        if not refp: continue
        D = load_study(B, sid); REF = np.asarray(nib.load(refp[0]).dataobj).astype(np.int32); last, n_rec = ref_records(B, sid)
        cand_sha = RF._sha(os.path.join(B, "review", f"{sid}_candidates.nii.gz"))
        P = np.argwhere(D["dark"] | (D["lab"] > 0) | (REF > 0)); lo = np.maximum(P.min(0) - 12, 0); hi = P.max(0) + 13
        sl = tuple(slice(a, b) for a, b in zip(lo, hi))
        lab, dark, swi, ref = D["lab"][sl], D["dark"][sl], D["swi"][sl], REF[sl]
        AC = anatomy_class(D["seg"][sl], D["brain"][sl] if D["brain"] is not None else None) if D["seg"] is not None else None
        ves = (D["ves"][sl] > 0) if D["ves"] is not None else None
        F = Field(lab, dark, D["vox"]); R = rules(F); E5 = R["fixed_5mm"]
        stored = RF.current(B, sid)
        same = None
        if stored:
            X = np.asarray(nib.load(stored["path"]).dataobj)[sl]; same = bool((X == E5).all())
        calls = calls_of(B, sid)
        for cid in sorted(int(i) for i in np.unique(ref) if i > 0):
            rec = last.get(cid, {}); stale = (rec.get("extent_inputs") or {}).get("cand") not in (None, cand_sha)
            trace.append(dict(study=sid, cand_id=cid, record=bool(rec), stale_candidate_list=stale, start=rec.get("start"), ai_visible=rec.get("ai_visible"),
                              read_phase=rec.get("read_phase"), extent_version=rec.get("extent_version")))
            if stale or not (lab == cid).any(): continue
            r_ = ref == cid; core = lab == cid
            for name, ext in R.items():
                e = ext == cid; cs = crop_of(r_, e, core, shape=r_.shape); o = SM.overlap(r_[cs], e[cs], D["vox"])
                rows.append(dict(evidence="REAL", study=sid, cand_id=cid, call=calls.get(cid, ""), start=rec.get("start"), rule=name, dice=o["dice"],
                                 sensitivity=o["sensitivity"], precision=o["precision"], hd95_mm=o["hd95_mm"], assd_mm=o["assd_mm"], volume_ratio=o["volume_ratio"],
                                 ref_mm3=o["ref_mm3"], pred_mm3=o["pred_mm3"]))
            e = E5 == cid
            if AC is not None:
                for part, m in (("extent_minus_ref", e & ~r_), ("ref_minus_extent", r_ & ~e), ("ref_minus_core", r_ & ~core), ("agreed_growth", e & r_ & ~core)):
                    n = int(m.sum())
                    comp_rows.append(dict(evidence="REAL", study=sid, cand_id=cid, part=part, n_vox=n,
                                          **{k: (float((AC[m] == v).mean()) if n else None) for k, v in (("cortex", 1), ("csf", 2), ("white_matter", 3), ("other_label", 4), ("outside", 0))},
                                          vessel_map=(float(ves[m].mean()) if n and ves is not None else None), dark_map=float(dark[m].mean()) if n else None))
            me = measures(e, core, swi, D["vox"], F.dist); mr = measures(r_, core, swi, D["vox"], None)
            if me and mr: valid_rows.append(dict(evidence="REAL", study=sid, cand_id=cid, **{f"ext_{k}": me[k] for k in MEAS}, **{f"ref_{k}": mr[k] for k in MEAS if k != "cap_frac"}))
        trace.append(dict(study=sid, cand_id="(study)", stored_extent_current=bool(stored), recomputed_equals_stored=same, n_ref_records=n_rec,
                          extent_records_anatomy_hash="labels" in ((stored or {}).get("inputs") or {}), candidate_list_sha=cand_sha))
    _csv(os.path.join(out, "R1_reference_agreement.csv"), rows); _csv(os.path.join(out, "R2_reference_composition.csv"), comp_rows)
    _csv(os.path.join(out, "R4_measure_validity.csv"), valid_rows); _csv(os.path.join(out, "R5_traceability_refs.csv"), trace)
    # summaries
    S = {}
    names = sorted({r["rule"] for r in rows}, key=_rule_order)
    base = {(r["study"], r["cand_id"]): r for r in rows if r["rule"] == "fixed_5mm"}
    for n in names:
        rr = [r for r in rows if r["rule"] == n]; d = [r["dice"] for r in rr]; g = [r["study"] for r in rr]
        diff = [r["dice"] - base[(r["study"], r["cand_id"])]["dice"] for r in rr if (r["study"], r["cand_id"]) in base]
        S[n] = dict(n=len(rr), dice=q(d), dice_median_ci=boot_ci(d, g), hd95_mm=q([r["hd95_mm"] for r in rr]), volume_ratio=q([r["volume_ratio"] for r in rr]),
                    sensitivity=q([r["sensitivity"] for r in rr]), precision=q([r["precision"] for r in rr]),
                    dice_minus_5mm=q(diff), dice_minus_5mm_mean_ci=boot_ci(diff, g, np.mean),
                    by_start={s: q([r["dice"] for r in rr if r["start"] == s]) for s in sorted({str(r["start"]) for r in rr})},
                    by_call={c: q([r["dice"] for r in rr if r["call"] == c]) for c in sorted({r["call"] for r in rr if r["call"]})})
    best = {}
    for (s_, c_) in {(r["study"], r["cand_id"]) for r in rows}:
        rr = [r for r in rows if (r["study"], r["cand_id"]) == (s_, c_) and r["rule"].startswith("fixed_")]
        best[f"{s_}#{c_}"] = max(rr, key=lambda r: r["dice"])["rule"]
    five = [r for r in rows if r["rule"] == "fixed_5mm"]
    anch = dict(ref_inside_extent=sum(1 for r in five if r["precision"] is not None and r["sensitivity"] is not None and r["sensitivity"] >= 0.999),
                extent_inside_ref=sum(1 for r in five if r["precision"] is not None and r["precision"] >= 0.999),
                identical=sum(1 for r in five if r["dice"] >= 0.999), n=len(five),
                started_from_extent=sum(1 for r in five if r["start"] == "extent"), started_from_saved=sum(1 for r in five if r["start"] == "saved"))
    comp = {}
    for part in ("agreed_growth", "extent_minus_ref", "ref_minus_extent", "ref_minus_core"):
        cr = [r for r in comp_rows if r["part"] == part and r["n_vox"]]
        comp[part] = dict(candidates=len(cr), voxels=sum(r["n_vox"] for r in cr),
                          **{k: (float(np.average([r[k] for r in cr], weights=[r["n_vox"] for r in cr])) if cr and all(r[k] is not None for r in cr) else None)
                             for k in ("cortex", "csf", "white_matter", "other_label", "outside", "vessel_map", "dark_map")})
    val = {}
    for k in MEAS:
        if k == "cap_frac": continue
        a = [r[f"ext_{k}"] for r in valid_rows]; b = [r[f"ref_{k}"] for r in valid_rows]
        a_, b_ = np.array([np.nan if x is None else x for x in a], float), np.array([np.nan if x is None else x for x in b], float)
        val[k] = dict(n=int((np.isfinite(a_) & np.isfinite(b_)).sum()), icc_a1=icc_a1(a_, b_), spearman=spearman(a_, b_),
                      median_ratio_ext_over_ref=float(np.nanmedian(a_ / np.where(b_ == 0, np.nan, b_))) if len(a_) else None)
    return dict(evidence="REAL MRI - expert-corrected outlines", studies=sorted({r["study"] for r in rows}), candidates=len(five), rules=S,
                best_fixed_rule_counts={k: list(best.values()).count(k) for k in sorted(set(best.values()), key=_rule_order)}, anchoring=anch,
                composition=comp, measure_validity=val, calls={c: sum(1 for r in five if r["call"] == c) for c in sorted({r["call"] for r in five})})


# ------------------------------------------------------------------ R2 (all candidates) + R3 + R5 (all studies)
def shell_part(B, sids, out, robust_max):
    shell_rows, rob, trace = [], {}, []
    pert_names = ["repeat", "translation", "dark_shift", "core_dilate", "core_erode", "every_2nd_slice", "limit_4mm", "limit_6mm"]
    R3 = {p: {k: ([], []) for k in MEAS} for p in pert_names}; n_rob = 0
    for sid in sids:
        try: D = load_study(B, sid)
        except Exception as e: trace.append(dict(study=sid, error=f"{type(e).__name__}")); continue
        if not (D["lab"] > 0).any(): continue
        stored = RF.current(B, sid)
        P = np.argwhere(D["dark"] | (D["lab"] > 0)); lo = np.maximum(P.min(0) - 12, 0); hi = P.max(0) + 13; sl = tuple(slice(a, b) for a, b in zip(lo, hi))
        lab, dark, swi, vox = D["lab"][sl], D["dark"][sl], D["swi"][sl], D["vox"]
        ext, M = RF.refine_v10(lab, dark, swi, vox)
        trace.append(dict(study=sid, stored_extent_current=bool(stored), stored_version=(stored or {}).get("version"), candidates=len(M),
                          anatomy_file=D["seg"] is not None, vessel_map=D["ves"] is not None, extent_inputs=",".join(sorted(((stored or {}).get("inputs") or {}).keys()))))
        AC = anatomy_class(D["seg"][sl], D["brain"][sl] if D["brain"] is not None else None) if D["seg"] is not None else None
        ves = (D["ves"][sl] > 0) if D["ves"] is not None else None; calls = calls_of(B, sid)
        dist = ndi.distance_transform_edt(lab == 0, sampling=vox)
        for i, m in M.items():
            sh = (ext == i) & (lab != i); n = int(sh.sum())
            row = dict(evidence="REAL", study=sid, cand_id=i, call=calls.get(i, ""), core_vox=m["core_vox"], shell_vox=n, growth_ratio=m["growth_ratio"],
                       cap_frac=m["cap_frac"], leak_warning=m["leak_warning"])
            if AC is not None and n:
                for k, v in (("cortex", 1), ("csf", 2), ("white_matter", 3), ("other_label", 4), ("outside", 0)): row[k] = float((AC[sh] == v).mean())
            if ves is not None and n: row["vessel_map"] = float(ves[sh].mean())
            if n:
                e_i = ext == i; ii = ndi.binary_dilation(e_i, structure=S6) & ~e_i
                row["touches_other_extent"] = bool(((ext[ii] > 0) & (ext[ii] != i)).any())
            shell_rows.append(row)
        if n_rob >= robust_max: continue
        n_rob += 1
        def add(pname, M2, remap=None):
            for i, m in M.items():
                j = remap.get(i) if remap else i
                if j in M2:
                    for k in MEAS:
                        a, b = m.get(k), M2[j].get(k)
                        if a is not None and b is not None: R3[pname][k][0].append(float(a)); R3[pname][k][1].append(float(b))
        add("repeat", RF.refine_v10(lab, dark, swi, vox)[1])
        sh_ = lambda a: np.roll(a, 1, axis=0)
        add("translation", RF.refine_v10(sh_(lab), sh_(dark), sh_(swi), vox)[1])
        for ax in range(3):
            for d in (1, -1): add("dark_shift", RF.refine_v10(lab, np.roll(dark, d, axis=ax), swi, vox)[1])
        dil = ndi.grey_dilation(lab, footprint=S6); dil = np.where((lab == 0) & dark, dil, lab)        # cores grow 1 voxel into dark voxels
        add("core_dilate", RF.refine_v10(dil, dark, swi, vox)[1])
        ero = np.where(ndi.grey_erosion(lab, footprint=S6) == lab, lab, 0)
        ero = np.where(np.isin(lab, [i for i in M if not (ero == i).any()]), lab, ero)                # a core eroded away keeps its voxels
        add("core_erode", RF.refine_v10(ero, dark, swi, vox)[1])
        add("every_2nd_slice", RF.refine_v10(lab[:, :, ::2], dark[:, :, ::2], swi[:, :, ::2], (vox[0], vox[1], vox[2] * 2))[1])
        for g in (4.0, 6.0): add(f"limit_{g:g}mm", RF.refine_v10(lab, dark, swi, vox, grow_mm=g)[1])
    _csv(os.path.join(out, "R2_shell_composition_all.csv"), shell_rows); _csv(os.path.join(out, "R5_traceability_studies.csv"), trace)
    for p, d in R3.items():
        rob[p] = {k: dict(n=len(a), icc_a1=icc_a1(a, b), spearman=spearman(a, b),
                          median_rel_change=float(np.median(np.abs(np.array(b) - np.array(a)) / np.maximum(np.abs(np.array(a)), 1e-6))) if a else None)
                  for k, (a, b) in d.items()}
    by_call = {}
    for c in sorted({r["call"] for r in shell_rows}):
        rr = [r for r in shell_rows if r["call"] == c and r.get("shell_vox")]
        by_call[c or "(not called)"] = dict(candidates=len(rr), growth_ratio=q([r["growth_ratio"] for r in rr]), leak_warning_share=float(np.mean([r["leak_warning"] for r in rr])) if rr else None,
                                            touches_other_extent_share=float(np.mean([r.get("touches_other_extent", False) for r in rr])) if rr else None,
                                            **{k: q([r.get(k) for r in rr]) for k in ("cortex", "csf", "white_matter", "other_label", "outside", "vessel_map")})
    return dict(evidence="REAL MRI - all candidates (expert calls where present)", studies=len({r["study"] for r in shell_rows}), candidates=len(shell_rows),
                no_growth=sum(1 for r in shell_rows if not r["shell_vox"]), by_call=by_call, robustness_studies=n_rob, robustness=rob,
                traceability=dict(studies=len(trace), stored_extent_current=sum(1 for t in trace if t.get("stored_extent_current")),
                                  with_anatomy=sum(1 for t in trace if t.get("anatomy_file")), with_vessel_map=sum(1 for t in trace if t.get("vessel_map")),
                                  extent_inputs_recorded=sorted({t.get("extent_inputs") for t in trace if t.get("extent_inputs")})))


def main():
    a = sys.argv[1:]
    if len(a) < 2: sys.exit(__doc__)
    B, out = os.path.abspath(a[0]), os.path.abspath(a[1])
    if out == B or out.startswith(B + os.sep): sys.exit("OUT_DIR must lie outside the project (the project is read only)")
    os.makedirs(out, exist_ok=True)
    opt = lambda k, d=None: a[a.index(k) + 1] if k in a else d
    t0 = time.time(); res = dict(tool="segmentation_geometry_audit", version="1.0", created=time.strftime("%Y-%m-%d %H:%M:%S"), project=os.path.basename(B),
                                 production_rule=dict(version="albus-extent/1.0", grow_mm=RF.GROW_MM), read_only=True)   # this audit documents 1.0 (refine_v10)
    print("S  synthetic phantoms ..."); res["synthetic"] = synthetic(out)
    if "--synthetic-only" not in a:
        sids = opt("--studies"); sids = sids.split(",") if sids else sorted(os.path.basename(p)[:-len("_candidates.nii.gz")] for p in glob.glob(os.path.join(B, "review", "*_candidates.nii.gz"))
                                                                              if os.path.exists(os.path.join(B, "work", os.path.basename(p)[:-len("_candidates.nii.gz")] + "_dark.nii.gz")))
        refs = sorted({os.path.basename(p).split("_refmask_by_")[0] for p in glob.glob(os.path.join(B, "review", "*_refmask_by_*.nii.gz"))} & set(sids))
        print(f"R1/R2/R4 expert-corrected outlines: {len(refs)} studies ..."); res["reference"] = reference_part(B, refs, out)
        order = refs + [s for s in sids if s not in refs]
        print(f"R2/R3/R5 all studies: {len(order)} (robustness on up to {opt('--robust-max', '20')}) ..."); res["all"] = shell_part(B, order, out, int(opt("--robust-max", "20")))
    res["seconds"] = round(time.time() - t0, 1)
    with open(os.path.join(out, "audit_results.json"), "w") as f: json.dump(res, f, indent=1, default=lambda o: o.item() if hasattr(o, "item") else str(o))
    print(f"done in {res['seconds']} s -> {out}")


if __name__ == "__main__":
    main()
