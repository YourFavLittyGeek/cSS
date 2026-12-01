"""Independent-reference experiment: expansion strategies vs independent expert outlines (2026-12-01). READ-ONLY analysis.

It reads the outline study (uengine/imaging/outline_study.py: two blinded readers, a prespecified repeat subset, immutable versions) and the
project's images, recomputes every expansion strategy in memory, and writes ONE immutable record <store>/experiments/outline_ref_runNNN.json
(indexed in Pensieve). Nothing in the pipeline changes: the production 5 mm rule stays until this evidence supports a replacement.

Reference: each reader's LATEST first-session version per item. Strategies (all from the same ridge core and dark map as production):
  fixed_{0..8}mm       straight-line (Euclidean) limit - fixed_5mm = production (reproduced exactly)
  geo_{3,5,7}mm        geodesic limit: path length through the dark voxels from the core (skimage MCP_Geometric, physical spacing)
  thick_x{1.5,2,3}     limit = k x core thickness, clipped to [1, 8] mm
  knee_{0.05,0.1}      stop where growth per mm falls below f x core volume
  track3d_all          the research 3-D tracker (uengine/imaging/track3d.py: three equal planes); track3d_<plane>_only = per-plane ablations
Endpoints (per lesion, patient-clustered bootstrap over patients):
  boundary accuracy    Dice, HD95, ASSD, boundary F1 against each reader; primary = mean over readers of Dice(strategy, reader) minus the
                       readers' own agreement Dice(A, B): non-inferior when the lower CI > -MARGIN
  volume agreement     log volume ratio (bias + 95 % limits), ICC(A,1) of volume against the readers' mean
  reproducibility      inter-reader Dice / ICC (A vs B), intra-reader Dice / ICC (first vs repeat, per reader) - the ceiling any rule is held to
  adjacent structures  share of the strategy's voxels outside BOTH readers' outlines lying in the vessel map, in sulcal CSF, in white matter
Classes are reported separately (cSS, mimic) and by stratum (anatomy route x field strength); the sample-size assumptions are re-estimated
(SD of the per-lesion difference, within-patient correlation)."""
import glob
import hashlib
import json
import os
import time

import numpy as np
from scipy import ndimage as ndi

from . import outline_study as OSM
from . import refine as RF
from . import seg_metrics as SM

SCHEMA = "outline-reference-experiment/1.0"
MARGIN = 0.05
S6 = ndi.generate_binary_structure(3, 1)
FIXED = (0.0, 1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0)
GEO = (3.0, 5.0, 7.0)
THICK = (1.5, 2.0, 3.0)
KNEE = (0.05, 0.1)


class ExperimentError(ValueError):
    pass


# ------------------------------------------------------------------ strategies
class Field:
    def __init__(self, lab, dark, vox):
        self.lab = np.asarray(lab).astype(np.int32); self.dark = np.asarray(dark, bool); self.vox = np.asarray(vox, float)[:3]; self.cores = self.lab > 0
        self.dist, ind = ndi.distance_transform_edt(~self.cores, sampling=self.vox, return_indices=True); self.nearest = self.lab[tuple(ind)]

    def _keep_connected(self, ext):
        out = np.zeros_like(ext)
        for i, sl in enumerate(ndi.find_objects(ext), start=1):
            if sl is None: continue
            e = ext[sl] == i; c = self.lab[sl] == i
            if not c.any(): continue
            L_, _ = ndi.label(e, structure=S6); k = np.unique(L_[c & e]); k = k[k > 0]; out[sl][np.isin(L_, k) | c] = i
        return out

    def grow(self, limit):
        if isinstance(limit, dict):
            L = np.zeros(int(self.lab.max()) + 1); [L.__setitem__(i, float(v)) for i, v in limit.items()]; lim = L[self.nearest]
        else: lim = float(limit)
        allowed = (self.dark & (self.dist <= lim)) | self.cores
        g = ndi.binary_propagation(self.cores, structure=S6, mask=allowed)
        return self._keep_connected(np.where(g, self.nearest, 0).astype(np.int32))

    def geodesic(self, limit):
        """growth limited by the path length through the dark voxels (and cores) from the nearest core"""
        from skimage.graph import MCP_Geometric
        cost = np.where(self.dark | self.cores, 1.0, np.inf)
        m = MCP_Geometric(cost, sampling=tuple(self.vox)); D, _ = m.find_costs([tuple(p) for p in np.argwhere(self.cores)])
        grown = np.isfinite(D) & (D <= float(limit) + 1e-6) & (self.dark | self.cores)
        g = ndi.binary_propagation(self.cores, structure=S6, mask=grown)
        return self._keep_connected(np.where(g, self.nearest, 0).astype(np.int32))

    def thickness(self):
        out = {}
        for i, sl in enumerate(ndi.find_objects(self.lab), start=1):
            if sl is None: continue
            c = np.pad(self.lab[sl] == i, 1)
            if c.any(): out[i] = float(2 * np.median(ndi.distance_transform_edt(c, sampling=self.vox)[c]))
        return out

    def knee(self, ext8, f, gmax=8.0, step=0.5):
        out = {}
        for i, sl in enumerate(ndi.find_objects(ext8), start=1):
            if sl is None: continue
            d = self.dist[sl][ext8[sl] == i]; nc = max(int((self.lab[sl] == i).sum()), 1); g = step
            while g < gmax and ((d > g) & (d <= g + 1.0)).sum() >= f * nc: g += step
            out[i] = g
        return out


def strategies(F):
    R = {f"fixed_{g:g}mm": F.grow(g) for g in FIXED}
    for g in GEO: R[f"geo_{g:g}mm"] = F.geodesic(g)
    th = F.thickness()
    for k in THICK: R[f"thick_x{k:g}"] = F.grow({i: float(np.clip(k * t, 1.0, 8.0)) for i, t in th.items()})
    for f in KNEE: R[f"knee_{f:g}"] = F.grow(F.knee(R["fixed_8mm"], f))
    return R


# ------------------------------------------------------------------ statistics
def icc_a1(a, b):
    a = np.asarray(a, float); b = np.asarray(b, float); m = np.isfinite(a) & np.isfinite(b); Y = np.c_[a[m], b[m]]; n = len(Y)
    if n < 5: return None
    gm = Y.mean(); msr = 2 * ((Y.mean(1) - gm) ** 2).sum() / (n - 1); msc = n * ((Y.mean(0) - gm) ** 2).sum()
    mse = ((Y - Y.mean(1, keepdims=True) - Y.mean(0, keepdims=True) + gm) ** 2).sum() / (n - 1); d = msr + mse + 2 * (msc - mse) / n
    return None if d <= 0 else float((msr - mse) / d)


def cluster_boot(vals, groups, stat=np.mean, n=2000, seed=0):
    v = np.asarray(vals, float); g = np.asarray(groups).astype(str); ok = np.isfinite(v); v, g = v[ok], g[ok]; u = np.unique(g)
    if len(u) < 3: return dict(estimate=float(stat(v)) if len(v) else None, ci95=None, n=int(len(v)), patients=int(len(u)))
    idx = {q: np.where(g == q)[0] for q in u}; rng = np.random.default_rng(seed)
    B = [stat(v[np.concatenate([idx[q] for q in rng.choice(u, len(u))])]) for _ in range(n)]
    return dict(estimate=float(stat(v)), ci95=[float(np.percentile(B, 2.5)), float(np.percentile(B, 97.5))], n=int(len(v)), patients=int(len(u)))


def within_patient_icc(vals, groups):
    """one-way ICC of a per-lesion quantity within patients (the clustering correlation used in the design effect)"""
    v = np.asarray(vals, float); g = np.asarray(groups).astype(str); ok = np.isfinite(v); v, g = v[ok], g[ok]; u = np.unique(g)
    if len(u) < 3 or len(v) <= len(u): return None
    k0 = (len(v) - sum((g == q).sum() ** 2 for q in u) / len(v)) / (len(u) - 1); gm = v.mean()
    msb = sum((g == q).sum() * (v[g == q].mean() - gm) ** 2 for q in u) / (len(u) - 1)
    msw = sum(((v[g == q] - v[g == q].mean()) ** 2).sum() for q in u) / (len(v) - len(u))
    return float((msb - msw) / (msb + (k0 - 1) * msw)) if msb + (k0 - 1) * msw > 0 else None


# ------------------------------------------------------------------ the experiment
def _mask_native(store, pid, meta, shape):
    v = OSM.load_voxels(store, pid, meta); m = np.zeros(int(np.prod(shape)), bool); m[v] = True; return m.reshape(shape, order="F")


TRACK_VARIANTS = {"track3d_all": ("axial", "coronal", "sagittal"), "track3d_axial_only": ("axial",), "track3d_coronal_only": ("coronal",),
                  "track3d_sagittal_only": ("sagittal",)}


def run(store, B, pid, n_boot=2000, seed=0, actor="PERCIVAL", track3d=True):
    import nibabel as nib
    P = OSM.load(store, pid); V = OSM.versions(store, pid)
    latest = {}
    for m in V: latest[(m["slot"], m["item"], m["session"])] = m             # versions are listed in order: the last one per key wins
    items = [it for it in P["items"] if ("A", it["item"], "first") in latest and ("B", it["item"], "first") in latest]
    if not items: raise ExperimentError("no item has a first outline from both readers yet")
    rows, repro = [], []
    for sid in sorted({it["study"] for it in items}):
        S = nib.load(os.path.join(B, "data", f"{sid}_swi.nii")); vox = np.asarray(S.header.get_zooms()[:3], float); shp = S.shape[:3]
        lab = np.asarray(nib.load(os.path.join(B, "review", f"{sid}_candidates.nii.gz")).dataobj).astype(np.int32)
        dark = np.asarray(nib.load(os.path.join(B, "work", f"{sid}_dark.nii.gz")).dataobj) > 0
        seg = nib.load(os.path.join(B, "work", f"{sid}_seg_swispace.nii.gz")).get_fdata().astype(np.int32) if os.path.exists(os.path.join(B, "work", f"{sid}_seg_swispace.nii.gz")) else None
        ves = (np.asarray(nib.load(os.path.join(B, "work", f"{sid}_vessels.nii.gz")).dataobj) > 0) if os.path.exists(os.path.join(B, "work", f"{sid}_vessels.nii.gz")) else None
        Pz = np.argwhere(dark | (lab > 0)); lo = np.maximum(Pz.min(0) - 12, 0); hi = Pz.max(0) + 13; sl = tuple(slice(a, b) for a, b in zip(lo, hi))
        F = Field(lab[sl], dark[sl], vox); R = strategies(F)
        if track3d:                                                       # 2026-12-01: the research 3-D tracker, all planes + per-plane ablations
            from . import track3d as T3
            D3 = T3.load(B, sid); musd = T3.cortex_stats(D3["swi"], D3["seg"], D3["brain"])
            for name, planes in TRACK_VARIANTS.items():
                Lt = np.zeros(lab.shape, np.int32)
                for it in [x for x in items if x["study"] == sid]:
                    r = T3.track_candidate(D3, it["cand_id"], planes, mu_sd=musd); ii = r["idx"][r["prob"] >= 0.5]
                    Lt[tuple(ii.T)] = it["cand_id"]; Lt[lab == it["cand_id"]] = it["cand_id"]
                R[name] = Lt[sl]
        prod = RF.refine(lab[sl], dark[sl], np.zeros(lab[sl].shape, np.float32), vox)[0]
        if not (prod == R["fixed_5mm"]).all(): raise ExperimentError(f"{sid}: fixed_5mm does not reproduce the production extent - refused")
        csf = ((seg == 24) | (seg == 0))[sl] if seg is not None else None; wm = np.isin(seg, (2, 41, 7, 46))[sl] if seg is not None else None
        for it in [x for x in items if x["study"] == sid]:
            cid = it["cand_id"]; A = _mask_native(store, pid, latest[("A", it["item"], "first")], shp)[sl]; Bm = _mask_native(store, pid, latest[("B", it["item"], "first")], shp)[sl]
            core = F.lab == cid; both = A & Bm; either = A | Bm
            cs = None
            def crop(*ms):
                Q = np.argwhere(np.logical_or.reduce(ms)); l2 = np.maximum(Q.min(0) - 4, 0); h2 = np.minimum(Q.max(0) + 5, A.shape)
                return tuple(slice(a, b) for a, b in zip(l2, h2))
            ab = SM.overlap(A[crop(A, Bm)], Bm[crop(A, Bm)], vox) if A.any() and Bm.any() else None
            rr = dict(item=it["item"], study=sid, cand_id=cid, patient=it["patient"], cls=it["cls"], stratum=it["stratum"], exposure=bool(any(it["exposure"].values())),
                      readers_dice=None if ab is None else ab["dice"], vol_A=float(A.sum() * np.prod(vox)), vol_B=float(Bm.sum() * np.prod(vox)), strategies={})
            for name, ext in R.items():
                e = ext == cid; out = {}
                for r_, M_ in (("A", A), ("B", Bm)):
                    if not M_.any() or not e.any(): out[r_] = None; continue
                    c2 = crop(M_, e); o = SM.overlap(M_[c2], e[c2], vox); out[r_] = {k: o.get(k) for k in ("dice", "hd95_mm", "assd_mm", "boundary_f1")}
                extra = e & ~either; ne = int(extra.sum())
                rr["strategies"][name] = dict(vs=out, vol=float(e.sum() * np.prod(vox)), outside_both=ne,
                                              outside_in_vessel=(float(ves[sl][extra].mean()) if ne and ves is not None else None),
                                              outside_in_csf=(float(csf[extra].mean()) if ne and csf is not None else None),
                                              outside_in_wm=(float(wm[extra].mean()) if ne and wm is not None else None))
            rows.append(rr)
            for slot in "AB":                                                 # intra-reader (repeat subset)
                if (slot, it["item"], "repeat") in latest:
                    M1 = _mask_native(store, pid, latest[(slot, it["item"], "first")], shp)[sl]; M2 = _mask_native(store, pid, latest[(slot, it["item"], "repeat")], shp)[sl]
                    if M1.any() and M2.any():
                        c2 = crop(M1, M2); o = SM.overlap(M1[c2], M2[c2], vox)
                        repro.append(dict(item=it["item"], slot=slot, patient=it["patient"], cls=it["cls"], dice=o["dice"], vol1=float(M1.sum() * np.prod(vox)), vol2=float(M2.sum() * np.prod(vox))))
    res = summarise(rows, repro, n_boot, seed)
    d = os.path.join(store, "experiments"); os.makedirs(d, exist_ok=True)
    rid = f"outline_ref_run{len(glob.glob(os.path.join(d, 'outline_ref_run*.json'))) + 1:03d}"
    rec = dict(schema=SCHEMA, id=rid, kind="outline_reference", created=time.strftime("%Y-%m-%d %H:%M:%S"), actor=actor, protocol=pid,
               protocol_sha256=P["protocol_sha256"], production_rule=dict(version=RF.VERSION, grow_mm=RF.GROW_MM), margin=MARGIN, n_boot=n_boot, seed=seed,
               versions_used={f"{k[0]}|{k[1]}|{k[2]}": m["file"] for k, m in latest.items()},
               data_hash=hashlib.sha256(json.dumps(sorted((m["file"], m["voxels_sha256"]) for m in latest.values())).encode()).hexdigest()[:16],
               lesions=rows, reproducibility=repro, results=res,
               decision_rule=f"a strategy is non-inferior to the readers when the lower 95 % CI of mean(Dice(strategy, reader)) - Dice(A, B) is > -{MARGIN}; "
                             "no production change follows from this record - a replacement needs approval")
    p = os.path.join(d, f"{rid}.json")
    if os.path.exists(p): raise ExperimentError(f"{rid} exists - records are immutable")
    with open(p + ".tmp", "w") as f: json.dump(rec, f, indent=1, default=lambda o: o.item() if hasattr(o, "item") else str(o))
    try: os.link(p + ".tmp", p)
    finally: os.remove(p + ".tmp")
    return rec


def summarise(rows, repro, n_boot=2000, seed=0):
    out = dict(classes={}, reproducibility={})
    names = list(rows[0]["strategies"]) if rows else []
    for cls in sorted({r["cls"] for r in rows}):
        rr = [r for r in rows if r["cls"] == cls]; g = [r["patient"] for r in rr]
        rd = [np.nan if r["readers_dice"] is None else r["readers_dice"] for r in rr]
        C = dict(lesions=len(rr), patients=len(set(g)), readers_dice=cluster_boot(rd, g, n=n_boot, seed=seed),
                 readers_volume_icc=icc_a1([r["vol_A"] for r in rr], [r["vol_B"] for r in rr]), strategies={})
        for n in names:
            md = [np.nanmean([np.nan if (r["strategies"][n]["vs"].get(x) or {}).get("dice") is None else r["strategies"][n]["vs"][x]["dice"] for x in "AB"]) for r in rr]
            gap = [a - b for a, b in zip(md, rd)]
            hd = [np.nanmean([np.nan if (r["strategies"][n]["vs"].get(x) or {}).get("hd95_mm") is None else r["strategies"][n]["vs"][x]["hd95_mm"] for x in "AB"]) for r in rr]
            ref_v = [(r["vol_A"] + r["vol_B"]) / 2 for r in rr]; sv = [r["strategies"][n]["vol"] for r in rr]
            lr = np.log(np.maximum(sv, 1e-3)) - np.log(np.maximum(ref_v, 1e-3))
            G = cluster_boot(gap, g, n=n_boot, seed=seed)
            C["strategies"][n] = dict(dice_vs_readers=cluster_boot(md, g, n=n_boot, seed=seed), gap_to_reader_agreement=G,
                                      noninferior=bool(G["ci95"] is not None and G["ci95"][0] > -MARGIN), hd95_mm=cluster_boot(hd, g, np.nanmedian, n=n_boot, seed=seed),
                                      log_volume_ratio=dict(bias=float(np.mean(lr)), loa95=[float(np.mean(lr) - 1.96 * np.std(lr, ddof=1)), float(np.mean(lr) + 1.96 * np.std(lr, ddof=1))] if len(lr) > 1 else None),
                                      volume_icc=icc_a1(sv, ref_v),
                                      outside_readers_in_vessel=float(np.nanmean([np.nan if r["strategies"][n]["outside_in_vessel"] is None else r["strategies"][n]["outside_in_vessel"] for r in rr])),
                                      outside_readers_in_csf=float(np.nanmean([np.nan if r["strategies"][n]["outside_in_csf"] is None else r["strategies"][n]["outside_in_csf"] for r in rr])),
                                      outside_readers_in_wm=float(np.nanmean([np.nan if r["strategies"][n]["outside_in_wm"] is None else r["strategies"][n]["outside_in_wm"] for r in rr])),
                                      within_patient_icc=within_patient_icc(gap, g), sd_gap=float(np.nanstd(gap, ddof=1)) if len(gap) > 1 else None)
        out["classes"][cls] = C
    for slot in "AB":
        rp = [r for r in repro if r["slot"] == slot]
        out["reproducibility"][slot] = dict(n=len(rp), intra_dice=cluster_boot([r["dice"] for r in rp], [r["patient"] for r in rp], n=n_boot, seed=seed) if rp else None,
                                            intra_volume_icc=icc_a1([r["vol1"] for r in rp], [r["vol2"] for r in rp]) if rp else None)
    prod = (out["classes"].get("cSS") or {}).get("strategies", {}).get("fixed_5mm") or {}
    m_ = [r["patient"] for r in rows]; per = len(rows) / max(len(set(m_)), 1)
    out["sample_size_reestimate"] = OSM.sample_size(sd_diff=prod.get("sd_gap") or 0.15, icc_cluster=max(0.0, prod.get("within_patient_icc") or 0.3), per_patient=per)
    return out
