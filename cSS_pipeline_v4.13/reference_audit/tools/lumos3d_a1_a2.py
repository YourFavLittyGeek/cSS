#!/usr/bin/env python3
"""lumos3d_a1_a2.py - Part A1 (measure extent gap) & Part A2 (evaluate LUMOS-trace in 3-D) on clones.

Read-only on ~/Percival_project (fingerprinted before and after); works only on ~/PERCIVAL_LUMOS/project.
Outputs study codes, counts, and metrics only to audit/lumos3d_results/.
"""
import argparse
import glob
import json
import os
import sys
import time

import nibabel as nib
import numpy as np
import pandas as pd
from scipy import ndimage as ndi

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
for p in (HERE, os.path.join(ROOT, "app"), os.path.join(ROOT, "scripts"), os.path.join(ROOT, "unified_engine")):
    if p not in sys.path:
        sys.path.insert(0, p)

import p22_v1 as V1  # noqa: E402
from uengine.percival import lumos_depth as LD  # noqa: E402
from uengine.percival.lumos3d import trace as LT  # noqa: E402


def _slice_bucket(v):
    if v <= 1.5:
        return "<=1.5"
    if v <= 2.5:
        return "<=2.5"
    if v <= 3.0:
        return "<=3.0"
    return ">3.0"


def _angle_bucket(ang):
    if ang is None or not np.isfinite(ang):
        return "unknown"
    if ang < 30.0:
        return "<30_inplane"
    if ang <= 60.0:
        return "30_60_oblique"
    return ">60_throughplane"


def _compute_z_map(swi_arr, seg_arr):
    """Compute scan-MAD darkness z-score map on the SWI grid."""
    sc = LD.scan_scale(swi_arr, seg_arr)
    if sc is None:
        pos = swi_arr > 0
        mu = float(np.median(swi_arr[pos])) if pos.any() else 0.0
        sd = float(1.4826 * np.median(np.abs(swi_arr[pos] - mu)) + 1e-6) if pos.any() else 1.0
        return (swi_arr - mu) / sd
    I = np.minimum(swi_arr, sc["clip"])
    return (I - sc["mu"]) / sc["sd"]


def _inplane_len_mm(mask, vox):
    coords = np.argwhere(mask)
    if len(coords) < 2:
        return 0.0
    xy = coords[:, :2] * np.asarray(vox[:2], float)
    c = xy - xy.mean(0)
    w, _ = np.linalg.eigh(np.cov(c.T)) if len(xy) >= 3 else (np.array([0.0, 0.0]), None)
    return float(2.0 * np.sqrt(max(float(np.max(w)), 0.0)))


def _dice(a, b):
    denom = int(a.sum() + b.sum())
    return float(2.0 * (a & b).sum() / denom) if denom > 0 else 0.0


def _summarize_rows(rows):
    if not rows:
        return {}
    keys = [
        "dice", "vol_ratio", "reader_in_frac", "slices_missed_above", "slices_missed_below",
        "inplane_len_missed_mm", "missed_share_z_lt_1_5", "missed_share_z_lt_2_0",
        "missed_share_in_zone", "missed_share_cortex", "missed_share_csf", "missed_share_wm",
        "missed_share_conn_dark_zone",
    ]
    out = {"n": len(rows)}
    for k in keys:
        vals = [r[k] for r in rows if r.get(k) is not None and np.isfinite(r[k])]
        if vals:
            out[k] = {
                "median": round(float(np.median(vals)), 4),
                "iqr": [round(float(np.percentile(vals, 25)), 4), round(float(np.percentile(vals, 75)), 4)],
                "mean": round(float(np.mean(vals)), 4),
            }
    return out


def cmd_a1(a):
    T = os.path.join(a.work, "project")
    PG = V1.init_pg(T)
    s26 = ndi.generate_binary_structure(3, 3)
    rows = []

    for s in V1.exams(T):
        if PG.lockbox_blocked(s):
            continue
        refs = sorted(glob.glob(os.path.join(T, "review", f"{s}_refmask_by_*.nii.gz")))
        if not refs:
            continue
        swi_p = os.path.join(T, "data", f"{s}_swi.nii")
        cand_p = os.path.join(T, "review", f"{s}_candidates.nii.gz")
        seg_p = os.path.join(T, "work", f"{s}_seg_swispace.nii.gz")
        gen_p = os.path.join(T, "work", f"{s}_gen.nii.gz")
        dark_p = os.path.join(T, "work", f"{s}_dark.nii.gz")
        csv_p = os.path.join(T, "review", f"{s}_candidates.csv")
        if not (os.path.exists(swi_p) and os.path.exists(cand_p) and os.path.exists(seg_p)):
            continue

        swi_img = nib.load(swi_p)
        vox = np.array(swi_img.header.get_zooms()[:3], float)
        swi_arr = np.asarray(swi_img.dataobj, np.float32)
        cand_arr = np.asarray(nib.load(cand_p).dataobj, np.int32)
        ref_arr = np.asarray(nib.load(refs[0]).dataobj, np.int32)
        seg_arr = np.asarray(nib.load(seg_p).dataobj, np.int32)
        zone_arr = (np.asarray(nib.load(gen_p).dataobj) > 0) if os.path.exists(gen_p) else np.ones(swi_arr.shape, bool)
        dark_arr = (np.asarray(nib.load(dark_p).dataobj) > 0) if os.path.exists(dark_p) else None
        z_map = _compute_z_map(swi_arr, seg_arr)

        ang_map = {}
        if os.path.exists(csv_p):
            df = pd.read_csv(csv_p)
            for _, r in df.iterrows():
                ang_map[int(r["cand_id"])] = float(r["axis_angle_deg"]) if pd.notna(r.get("axis_angle_deg")) else np.nan

        ctx_mask = LD.is_cortex(seg_arr)
        csf_mask = (seg_arr == 24) | (seg_arr == 0)
        wm_mask = np.isin(seg_arr, LD.WM_DEEP)

        cids = [int(c) for c in np.unique(ref_arr) if c > 0]
        pat = PG.IDS().patient(s) or s
        for cid in cids:
            rmask = ref_arr == cid
            omask = cand_arr == cid
            if not rmask.any() or not omask.any():
                continue
            inter = int((rmask & omask).sum())
            r_tot = int(rmask.sum())
            o_tot = int(omask.sum())
            missed = rmask & ~omask
            m_tot = int(missed.sum())

            r_slices = np.unique(np.argwhere(rmask)[:, 2])
            o_slices = np.unique(np.argwhere(omask)[:, 2])
            missed_above = int(max(0, int(r_slices.max()) - int(o_slices.max())))
            missed_below = int(max(0, int(o_slices.min()) - int(r_slices.min())))
            len_r = _inplane_len_mm(rmask, vox)
            len_o = _inplane_len_mm(omask, vox)

            if m_tot > 0:
                dark_z15 = dark_arr if dark_arr is not None else (zone_arr & (z_map < -1.5))
                lab_conn, _ = ndi.label(dark_z15 | omask, structure=s26)
                obj_lbls = np.unique(lab_conn[omask])
                conn_dark = np.isin(lab_conn, obj_lbls[obj_lbls > 0])
                sh_z15 = float((z_map[missed] < -1.5).mean())
                sh_z20 = float((z_map[missed] < -2.0).mean())
                sh_zn = float(zone_arr[missed].mean())
                sh_ctx = float(ctx_mask[missed].mean())
                sh_csf = float(csf_mask[missed].mean())
                sh_wm = float(wm_mask[missed].mean())
                sh_conn = float(conn_dark[missed].mean())
            else:
                sh_z15 = sh_z20 = sh_zn = sh_ctx = sh_csf = sh_wm = sh_conn = np.nan

            ang = ang_map.get(cid, np.nan)
            rows.append(dict(
                study=s, patient=str(pat), cand_id=cid,
                slice_mm=round(float(vox[2]), 2), slice_bucket=_slice_bucket(float(vox[2])),
                angle_deg=round(ang, 1) if np.isfinite(ang) else None, angle_bucket=_angle_bucket(ang),
                reader_vox=r_tot, obj_vox=o_tot, reader_in_obj=inter, reader_outside_obj=m_tot,
                dice=round(_dice(rmask, omask), 4),
                vol_ratio=round(o_tot / max(r_tot, 1), 4),
                reader_in_frac=round(inter / max(r_tot, 1), 4),
                slices_missed_above=missed_above, slices_missed_below=missed_below,
                inplane_len_missed_mm=round(max(0.0, len_r - len_o), 2),
                missed_share_z_lt_1_5=round(sh_z15, 4) if np.isfinite(sh_z15) else None,
                missed_share_z_lt_2_0=round(sh_z20, 4) if np.isfinite(sh_z20) else None,
                missed_share_in_zone=round(sh_zn, 4) if np.isfinite(sh_zn) else None,
                missed_share_cortex=round(sh_ctx, 4) if np.isfinite(sh_ctx) else None,
                missed_share_csf=round(sh_csf, 4) if np.isfinite(sh_csf) else None,
                missed_share_wm=round(sh_wm, 4) if np.isfinite(sh_wm) else None,
                missed_share_conn_dark_zone=round(sh_conn, 4) if np.isfinite(sh_conn) else None,
            ))

    by_slice = {b: _summarize_rows([r for r in rows if r["slice_bucket"] == b]) for b in ("<=1.5", "<=2.5", "<=3.0", ">3.0")}
    by_angle = {b: _summarize_rows([r for r in rows if r["angle_bucket"] == b]) for b in ("<30_inplane", "30_60_oblique", ">60_throughplane", "unknown")}
    out = dict(
        tool="lumos3d_a1/1.0",
        n_studies=len(set(r["study"] for r in rows)),
        n_patients=len(set(r["patient"] for r in rows)),
        n_lesions=len(rows),
        overall=_summarize_rows(rows),
        by_slice_thickness=by_slice,
        by_orientation=by_angle,
        lesions=rows,
    )
    os.makedirs(a.out, exist_ok=True)
    with open(os.path.join(a.out, "a1_extent_gap.json"), "w") as f:
        json.dump(out, f, indent=2)
    print(f"A1 done: {len(rows)} lesions across {out['n_studies']} studies ({out['n_patients']} patients)")
    return 0


def cmd_a2(a):
    T = os.path.join(a.work, "project")
    PG = V1.init_pg(T)

    # Gather refmask lesions and NOT-cSS candidates
    cases = []
    vein_cases = []
    for s in V1.exams(T):
        if PG.lockbox_blocked(s):
            continue
        swi_p = os.path.join(T, "data", f"{s}_swi.nii")
        cand_p = os.path.join(T, "review", f"{s}_candidates.nii.gz")
        seg_p = os.path.join(T, "work", f"{s}_seg_swispace.nii.gz")
        psd_p = os.path.join(T, "work", f"{s}_pial_sd.nii.gz")
        gen_p = os.path.join(T, "work", f"{s}_gen.nii.gz")
        if not (os.path.exists(swi_p) and os.path.exists(cand_p) and os.path.exists(seg_p) and os.path.exists(psd_p)):
            continue

        refs = sorted(glob.glob(os.path.join(T, "review", f"{s}_refmask_by_*.nii.gz")))
        L, _ = PG._labels(s)
        neg_cids = [int(cid) for cid, yv in L.items() if float(yv) == 0.0]

        if not refs and not neg_cids:
            continue

        swi_img = nib.load(swi_p)
        vox = np.array(swi_img.header.get_zooms()[:3], float)
        swi_arr = np.asarray(swi_img.dataobj, np.float32)
        cand_arr = np.asarray(nib.load(cand_p).dataobj, np.int32)
        seg_arr = np.asarray(nib.load(seg_p).dataobj, np.int32)
        psd_arr = np.asarray(nib.load(psd_p).dataobj, np.float32)
        zone_arr = (np.asarray(nib.load(gen_p).dataobj) > 0) if os.path.exists(gen_p) else np.ones(swi_arr.shape, bool)
        z_map = _compute_z_map(swi_arr, seg_arr)
        ctx_mask = LD.is_cortex(seg_arr)
        pat = str(PG.IDS().patient(s) or s)

        if refs:
            ref_arr = np.asarray(nib.load(refs[0]).dataobj, np.int32)
            for cid in [int(c) for c in np.unique(ref_arr) if c > 0]:
                rm = ref_arr == cid
                om = cand_arr == cid
                if rm.any() and om.any():
                    cases.append(dict(study=s, patient=pat, cand_id=cid, obj=om, ref=rm,
                                      z_map=z_map, psd=psd_arr, vox=vox, zone=zone_arr, ctx=ctx_mask))

        # Sample up to 3 NOT-cSS candidates per study for tube/growth comparison
        for cid in neg_cids[:3]:
            om = cand_arr == cid
            if om.any():
                vein_cases.append(dict(study=s, patient=pat, cand_id=cid, obj=om,
                                       z_map=z_map, psd=psd_arr, vox=vox, zone=zone_arr, ctx=ctx_mask))

    # Patient-grouped 50/50 split (fixed seed=0)
    pats = sorted(set(c["patient"] for c in cases))
    rng = np.random.default_rng(0)
    perm = rng.permutation(pats)
    half = len(perm) // 2
    dev_pats = set(perm[:half].tolist())

    grid = [
        dict(band_mode=bm, grow_z=gz, max_geodesic_mm=gm)
        for bm in ("zone", "pial_band")
        for gz in (-1.0, -1.5, -2.0)
        for gm in (10.0, 20.0, 40.0)
    ]

    grid_results = []
    for cfg in grid:
        dev_dices_before, dev_dices_after, dev_rec, dev_leak = [], [], [], []
        val_dices_before, val_dices_after, val_rec, val_leak = [], [], [], []
        for c in cases:
            tr = LT.trace_lesion(c["obj"], c["z_map"], c["psd"], c["vox"],
                                 zone_mask=c["zone"], cortex_mask=c["ctx"], **cfg)
            m = tr["mask"]
            db = _dice(c["obj"], c["ref"])
            da = _dice(m, c["ref"])
            missed_ref = c["ref"] & ~c["obj"]
            rec = float((m & missed_ref).sum() / max(missed_ref.sum(), 1)) if missed_ref.any() else 1.0
            leak = float((m & ~c["obj"] & ~c["ref"]).sum() / max(c["ref"].sum(), 1))
            if c["patient"] in dev_pats:
                dev_dices_before.append(db); dev_dices_after.append(da); dev_rec.append(rec); dev_leak.append(leak)
            else:
                val_dices_before.append(db); val_dices_after.append(da); val_rec.append(rec); val_leak.append(leak)

        grid_results.append(dict(
            config=cfg,
            dev=dict(n=len(dev_dices_after), dice_before=round(float(np.mean(dev_dices_before)), 4),
                     dice_after=round(float(np.mean(dev_dices_after)), 4),
                     recovered_frac=round(float(np.mean(dev_rec)), 4),
                     leak_ratio=round(float(np.mean(dev_leak)), 4)),
            heldout=dict(n=len(val_dices_after), dice_before=round(float(np.mean(val_dices_before)), 4),
                         dice_after=round(float(np.mean(val_dices_after)), 4),
                         recovered_frac=round(float(np.mean(val_rec)), 4),
                         leak_ratio=round(float(np.mean(val_leak)), 4)),
        ))

    best = max(grid_results, key=lambda r: r["dev"]["dice_after"] - r["dev"]["dice_before"])
    best_cfg = best["config"]

    # Run best config on NOT-cSS candidates vs cSS refmask lesions
    vein_added, vein_tubes = [], []
    for c in vein_cases:
        tr = LT.trace_lesion(c["obj"], c["z_map"], c["psd"], c["vox"],
                             zone_mask=c["zone"], cortex_mask=c["ctx"], **best_cfg)
        vein_added.append(tr["added_mm3"])
        vein_tubes.append("vein_like_continuation" in tr["stop_reasons"])

    css_added, css_tubes = [], []
    for c in cases:
        tr = LT.trace_lesion(c["obj"], c["z_map"], c["psd"], c["vox"],
                             zone_mask=c["zone"], cortex_mask=c["ctx"], **best_cfg)
        css_added.append(tr["added_mm3"])
        css_tubes.append("vein_like_continuation" in tr["stop_reasons"])

    out = dict(
        tool="lumos3d_a2/1.0",
        n_refmask_lesions=len(cases),
        n_not_css_candidates=len(vein_cases),
        best_config=best_cfg,
        best_result=best,
        grid=grid_results,
        css_vs_not_css=dict(
            css_added_mm3_median=round(float(np.median(css_added)), 2) if css_added else None,
            css_tube_stop_frac=round(float(np.mean(css_tubes)), 4) if css_tubes else None,
            not_css_added_mm3_median=round(float(np.median(vein_added)), 2) if vein_added else None,
            not_css_tube_stop_frac=round(float(np.mean(vein_tubes)), 4) if vein_tubes else None,
        ),
    )
    os.makedirs(a.out, exist_ok=True)
    with open(os.path.join(a.out, "a2_trace_eval.json"), "w") as f:
        json.dump(out, f, indent=2)
    print(f"A2 done: best={best_cfg}, heldout Dice {best['heldout']['dice_before']} -> {best['heldout']['dice_after']}")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=("a1", "a2"))
    ap.add_argument("--base", default=os.path.expanduser("~/Percival_project"))
    ap.add_argument("--work", default=os.path.expanduser("~/PERCIVAL_LUMOS"))
    ap.add_argument("--out", default=os.path.join(ROOT, "audit", "lumos3d_results"))
    a = ap.parse_args(argv)
    before = V1.PCR.dir_fingerprint(os.path.abspath(a.base))
    try:
        return dict(a1=cmd_a1, a2=cmd_a2)[a.cmd](a)
    finally:
        if V1.PCR.dir_fingerprint(os.path.abspath(a.base)) != before:
            print("LIVE PROJECT CHANGED - STOP", flush=True)
            sys.exit(6)


if __name__ == "__main__":
    sys.exit(main())
