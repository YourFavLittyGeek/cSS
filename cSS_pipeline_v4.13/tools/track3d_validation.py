#!/usr/bin/env python3
"""Validation of the research 3-D tracker (docs/percival_app/DESIGN_3D_LESION_TRACKING.md section 7). READ ONLY for any project.

usage: track3d_validation.py OUT_DIR [--project PROJECT]
  SYNTHETIC (mechanism / implementation only): Dice and HD95 to the known truth vs the ridge core over voxel size x rotation x thickness x
            vessel distance; equivariance (axis relabelling, rigid rotation); no double counting; plane dropout; vessel-bridge flagging
  REAL, SECONDARY (--project): the tracker vs the EXISTING corrected outlines (review/ID_refmask_by_*) - these are anchored to the 5 mm
            extent (segmentation geometry audit), so this is a sanity check, never the independent reference
Writes OUT_DIR/track3d_validation.json + CSVs (OUT_DIR must lie outside the project)."""
import csv
import glob
import json
import os
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "unified_engine"))
from uengine.imaging import track3d as T3, track3d_phantoms as PH, seg_metrics as SM   # noqa: E402


def native_mask(D, r):
    m = np.zeros(D["shape"], bool); m[tuple(r["idx"][r["prob"] >= 0.5].T)] = True; return m | (D["cand"] > 0)


def synthetic(out):
    rows = []
    for vox in ((0.5, 0.5, 0.5), (0.5, 0.5, 2.0), (0.86, 0.86, 2.0)):
        for rot in ((0, 0, 0), (20, 0, 15)):
            for thick in (1.0, 2.0, 3.0):
                for gap in (None, 0.0, 2.0):
                    D = PH.phantom(vox=vox, rot_deg=rot, thick=thick, vessel_gap=gap); r = T3.track_candidate(D, 1); m = native_mask(D, r)
                    o = SM.overlap(D["truth"], m, D["vox"]); oc = SM.overlap(D["truth"], D["cand"] > 0, D["vox"])
                    rows.append(dict(evidence="SYNTHETIC", vox="x".join(f"{v:g}" for v in vox), rot="/".join(map(str, rot)), thick_mm=thick, vessel_gap_mm=gap,
                                     dice=o["dice"], hd95_mm=o["hd95_mm"], core_dice=oc["dice"], vessel_captured=float((m & D["vessel"]).sum() / max(D["vessel"].sum(), 1)),
                                     flags=";".join(f["kind"] for f in r["summary"]["flags"]), uncertain_share=r["summary"]["uncertain_share"]))
    _csv(os.path.join(out, "synthetic_matrix.csv"), rows)
    eq = []
    for vox in ((0.7, 0.7, 0.7), (0.86, 0.86, 2.0)):
        D0 = PH.phantom(vox=vox); P0 = PH.to_patient_mask(native_mask(D0, T3.track_candidate(D0, 1)), D0["A"])
        for perm in ((2, 0, 1), (1, 2, 0), (0, 2, 1)):
            D1 = PH.phantom(vox=vox, perm=perm); eq.append(dict(test="axis relabelling", vox=str(vox), perm=str(perm),
                                                               dice=PH.dice(P0, PH.to_patient_mask(native_mask(D1, T3.track_candidate(D1, 1)), D1["A"]))))
    # rigid rotation of the ACQUISITION (object fixed in patient space): results compared in patient space
    D0 = PH.phantom(vox=(0.7, 0.7, 0.7)); P0 = PH.to_patient_mask(native_mask(D0, T3.track_candidate(D0, 1)), D0["A"])
    for rot in ((10, 0, 0), (0, 20, 0), (15, 10, 25)):
        D1 = PH.phantom(vox=(0.7, 0.7, 0.7), rot_deg=rot)
        eq.append(dict(test="rotated acquisition", vox="0.7 iso", perm=str(rot), dice=PH.dice(P0, PH.to_patient_mask(native_mask(D1, T3.track_candidate(D1, 1)), D1["A"]))))
    # no double counting: duplicating one plane family's evidence leaves the fused evidence and uncertainty unchanged
    rng = np.random.default_rng(0); E = {p: rng.random((6, 6, 6)) for p in T3.PLANES}; W = {p: rng.random((6, 6, 6)) for p in T3.PLANES}
    e1, u1 = T3.fuse(E, W); E2 = dict(E, axial_copy=E["axial"]); W2 = dict(W, axial_copy=W["axial"]); W2["axial"] = W["axial"] / 2; W2["axial_copy"] = W["axial"] / 2
    e2, u2 = T3.fuse(E2, W2)
    dc = dict(max_abs_change_e=float(np.abs(e1 - e2).max()), max_abs_change_u=float(np.abs(u1 - u2).max()),
              note="the same plane observed twice with its weight split: identical fusion (a weighted average cannot gain confidence from redundancy)")
    # plane dropout
    drop = []
    D = PH.phantom(vox=(0.86, 0.86, 2.0))
    for planes in (T3.PLANES, ("axial", "coronal"), ("axial",), ("coronal",), ("sagittal",)):
        r = T3.track_candidate(D, 1, planes); m = native_mask(D, r)
        drop.append(dict(planes="+".join(planes), dice=SM.overlap(D["truth"], m, D["vox"])["dice"], uncertain_share=r["summary"]["uncertain_share"]))
    summ = dict(evidence="SYNTHETIC - mechanism only, not evidence about real lesions", n=len(rows),
                dice_median=float(np.median([r["dice"] for r in rows])), core_dice_median=float(np.median([r["core_dice"] for r in rows])),
                better_than_core=float(np.mean([r["dice"] > r["core_dice"] for r in rows])),
                touching_vessel_flagged=float(np.mean([bool(r["flags"]) for r in rows if r["vessel_gap_mm"] == 0.0])),
                distant_vessel_flagged=float(np.mean([("vessel" in r["flags"]) for r in rows if r["vessel_gap_mm"] == 2.0])),
                by_thickness={t: float(np.median([r["dice"] for r in rows if r["thick_mm"] == t])) for t in (1.0, 2.0, 3.0)},
                equivariance=eq, equivariance_min_dice=float(min(e["dice"] for e in eq)), double_counting=dc, plane_dropout=drop)
    return summ


def real_secondary(B, out):
    import nibabel as nib
    rows = []
    for rp in sorted(glob.glob(os.path.join(B, "review", "*_refmask_by_*.nii.gz"))):
        sid = os.path.basename(rp).split("_refmask_by_")[0]
        if not os.path.exists(os.path.join(B, "work", f"{sid}_dark.nii.gz")): continue
        try: D = T3.load(B, sid)
        except Exception: continue
        REF = np.asarray(nib.load(rp).dataobj).astype(np.int32); musd = T3.cortex_stats(D["swi"], D["seg"], D["brain"]); vox = [float(np.linalg.norm(D["A"][:3, c])) for c in range(3)]
        X = None
        try:
            from uengine.imaging import refine as RF
            rec = RF.current(B, sid); X = np.asarray(nib.load(rec["path"]).dataobj) if rec else None
        except Exception: pass
        for cid in sorted(int(i) for i in np.unique(REF) if i > 0):
            if not (D["cand"] == cid).any(): continue
            t0 = time.time(); r = T3.track_candidate(D, cid, mu_sd=musd); dt = time.time() - t0
            ref = REF == cid; m = np.zeros(D["shape"], bool); m[tuple(r["idx"][r["prob"] >= 0.5].T)] = True; m |= D["cand"] == cid
            row = dict(evidence="REAL (anchored references - secondary)", study=sid, cand_id=cid, seconds=round(dt, 2), track3d_dice=SM.overlap(ref, m, vox)["dice"],
                       core_dice=SM.overlap(ref, D["cand"] == cid, vox)["dice"], extent5_dice=SM.overlap(ref, X == cid, vox)["dice"] if X is not None else None,
                       flags=";".join(f["kind"] for f in r["summary"]["flags"]), uncertain_share=r["summary"]["uncertain_share"], length_mm=r["summary"]["trajectory"]["length_mm"])
            rows.append(row)
    _csv(os.path.join(out, "real_secondary_anchored.csv"), rows)
    med = lambda k: float(np.median([r[k] for r in rows if r[k] is not None])) if rows else None
    return dict(evidence="REAL MRI, anchored references (15/20 drawn from the 5 mm extent) - a sanity check, not the independent reference",
                candidates=len(rows), track3d_dice_median=med("track3d_dice"), extent5_dice_median=med("extent5_dice"), core_dice_median=med("core_dice"),
                seconds_median=med("seconds"), flagged=sum(1 for r in rows if r["flags"]))


def _csv(p, rows):
    if not rows: return
    cols = list(dict.fromkeys(k for r in rows for k in r))
    with open(p, "w", newline="") as f: w = csv.DictWriter(f, fieldnames=cols); w.writeheader(); [w.writerow(r) for r in rows]


if __name__ == "__main__":
    a = sys.argv[1:]
    if not a: sys.exit(__doc__)
    out = os.path.abspath(a[0]); proj = os.path.abspath(a[a.index("--project") + 1]) if "--project" in a else None
    if proj and (out == proj or out.startswith(proj + os.sep)): sys.exit("OUT_DIR must lie outside the project (read only)")
    os.makedirs(out, exist_ok=True); t = time.time()
    res = dict(tool="track3d_validation", tracker=T3.VERSION, created=time.strftime("%Y-%m-%d %H:%M:%S"), synthetic=synthetic(out))
    if proj: res["real_secondary"] = real_secondary(proj, out)
    res["seconds"] = round(time.time() - t, 1)
    json.dump(res, open(os.path.join(out, "track3d_validation.json"), "w"), indent=1, default=lambda o: o.item() if hasattr(o, "item") else str(o))
    print(json.dumps({k: v for k, v in res["synthetic"].items() if k not in ("equivariance", "plane_dropout", "double_counting")}, indent=1))
    print("equivariance min Dice", res["synthetic"]["equivariance_min_dice"], "| double counting", res["synthetic"]["double_counting"]["max_abs_change_e"])
    print("plane dropout", [(d["planes"], round(d["dice"], 3)) for d in res["synthetic"]["plane_dropout"]])
    if proj: print("REAL (anchored, secondary):", res["real_secondary"])
    print(f"done in {res['seconds']} s -> {out}")
