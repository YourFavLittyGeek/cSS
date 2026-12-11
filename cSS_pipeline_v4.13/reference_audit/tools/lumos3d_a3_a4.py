#!/usr/bin/env python3
"""lumos3d_a3_a4.py - Part A3 (paired NOX vs NOX-with-trace) & Part A4 (20-lesion 3-plane pictures).

Read-only on ~/Percival_project (fingerprinted before and after); works only on ~/PERCIVAL_LUMOS/project.
Pictures go to ~/PERCIVAL_LUMOS/gallery_a4/ (local, outside the repo, study codes only, never committed).
"""
import argparse
import glob
import json
import os
import sys
import time

import nibabel as nib
import numpy as np
from scipy import ndimage as ndi

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
for p in (HERE, os.path.join(ROOT, "app"), os.path.join(ROOT, "scripts"), os.path.join(ROOT, "unified_engine")):
    if p not in sys.path:
        sys.path.insert(0, p)

import p22_v1 as V1  # noqa: E402
import css_shape  # noqa: E402
from uengine.percival import lumos_depth as LD, meta as MT, learners as LR  # noqa: E402
from uengine.percival.lumos3d import trace as LT  # noqa: E402

SEEDS = (0, 1, 2, 3, 4)


def _compute_z_map(swi_arr, seg_arr):
    sc = LD.scan_scale(swi_arr, seg_arr)
    if sc is None:
        pos = swi_arr > 0
        mu = float(np.median(swi_arr[pos])) if pos.any() else 0.0
        sd = float(1.4826 * np.median(np.abs(swi_arr[pos] - mu)) + 1e-6) if pos.any() else 1.0
        return (swi_arr - mu) / sd
    I = np.minimum(swi_arr, sc["clip"])
    return (I - sc["mu"]) / sc["sd"]


def _trace_features(mask, obj_mask, z_map, pial_sd, cortex_mask, vox):
    """Compute extent-dependent measurements on the LUMOS-trace mask."""
    coords = np.argwhere(mask)
    if len(coords) < 3:
        return dict(tr_vol_mm3=0.0, tr_n_slices=0, tr_len_mm=0.0, tr_elong=1.0,
                    tr_flatness=1.0, tr_ctx_frac=0.0, tr_cont=1.0, tr_added_frac=0.0)
    vox = np.asarray(vox, float)
    vol = float(mask.sum() * np.prod(vox))
    o_vol = float(max(obj_mask.sum(), 1) * np.prod(vox))
    s1, s2, s3, _ = css_shape.principal(coords, vox)
    o1 = css_shape.principal(np.argwhere(obj_mask), vox)[0]
    n_sl = int(len(np.unique(coords[:, 2])))
    ctx_f = float(cortex_mask[mask].mean()) if cortex_mask is not None else 0.0
    return dict(
        tr_vol_mm3=vol,
        tr_n_slices=n_sl,
        tr_len_mm=s1,
        tr_elong=s1 / max(s2, 1e-3),
        tr_flatness=s2 / max(s3, 1e-3),
        tr_ctx_frac=ctx_f,
        tr_cont=s1 / max(o1, 1e-3),
        tr_added_frac=(vol - o_vol) / max(o_vol, 1e-3),
    )


def _auc(y, s):
    m = np.isfinite(s)
    return None if m.sum() < 5 or len(np.unique(y[m])) < 2 else float(MT.auc(y[m], s[m]))


def cmd_a3(a):
    T = os.path.join(a.work, "project")
    PG = V1.init_pg(T)
    a2_p = os.path.join(a.out, "a2_trace_eval.json")
    if os.path.exists(a2_p):
        with open(a2_p) as f:
            best_cfg = json.load(f).get("best_config", dict(band_mode="zone", grow_z=-1.5, max_geodesic_mm=20.0))
    else:
        best_cfg = dict(band_mode="zone", grow_z=-1.5, max_geodesic_mm=20.0)

    labelled, unread = [], []
    marks_missed = []
    for s in V1.exams(T):
        pat = PG.IDS().patient(s)
        if not pat or PG.lockbox_blocked(s):
            continue
        g = PG.gather(s, labelled=False)
        L, _ = PG._labels(s)
        try:
            E = PG._examples(s, dict(excluded=False, duplicate=False), rows={r["cand_id"]: r for r in g})
            mk = PG._lumos_marks(s, E)
            marks_missed += [m for m in mk if m.get("maps") is not None and float(m.get("y", 1)) == 1]
        except Exception:
            pass

        swi_p = os.path.join(T, "data", f"{s}_swi.nii")
        cand_p = os.path.join(T, "review", f"{s}_candidates.nii.gz")
        seg_p = os.path.join(T, "work", f"{s}_seg_swispace.nii.gz")
        psd_p = os.path.join(T, "work", f"{s}_pial_sd.nii.gz")
        gen_p = os.path.join(T, "work", f"{s}_gen.nii.gz")
        tr_map = {}
        if all(os.path.exists(p) for p in (swi_p, cand_p, seg_p, psd_p)):
            swi_img = nib.load(swi_p)
            vox = np.array(swi_img.header.get_zooms()[:3], float)
            swi_arr = np.asarray(swi_img.dataobj, np.float32)
            cand_arr = np.asarray(nib.load(cand_p).dataobj, np.int32)
            seg_arr = np.asarray(nib.load(seg_p).dataobj, np.int32)
            psd_arr = np.asarray(nib.load(psd_p).dataobj, np.float32)
            zone_arr = (np.asarray(nib.load(gen_p).dataobj) > 0) if os.path.exists(gen_p) else np.ones(swi_arr.shape, bool)
            z_map = _compute_z_map(swi_arr, seg_arr)
            ctx_mask = LD.is_cortex(seg_arr)
            for r in g:
                cid = int(r["cand_id"])
                om = cand_arr == cid
                if om.any():
                    res = LT.trace_lesion(om, z_map, psd_arr, vox, zone_mask=zone_arr, cortex_mask=ctx_mask, **best_cfg)
                    tr_map[cid] = _trace_features(res["mask"], om, z_map, psd_arr, ctx_mask, vox)

        for r in g:
            cid = int(r["cand_id"])
            row = dict(r, y=(float(L[r["cand_id"]]) if r["cand_id"] in L else None))
            row["trace_feats"] = tr_map.get(cid, {})
            (labelled if r["cand_id"] in L else unread).append(row)

    from collections import Counter as _C
    MISSED = dict(_C(str(m["study"]) for m in marks_missed))
    TR_COLS = ["tr_vol_mm3", "tr_n_slices", "tr_len_mm", "tr_elong", "tr_flatness", "tr_ctx_frac", "tr_cont", "tr_added_frac"]
    CC = list(MT.CHAR_NEW)

    def _run_eval(L_rows, U_rows, label):
        y = np.array([r["y"] for r in L_rows], float)
        g = np.array([str(r["patient"]) for r in L_rows])
        w = MT.training_weights(L_rows)
        XL = MT.X_of(L_rows, CC, "char")
        XU = MT.X_of(U_rows, CC, "char") if U_rows else np.zeros((0, len(CC)))
        TL = np.array([[r["trace_feats"].get(c, np.nan) for c in TR_COLS] for r in L_rows], float)
        TU = np.array([[r["trace_feats"].get(c, np.nan) for c in TR_COLS] for r in U_rows], float) if U_rows else np.zeros((0, len(TR_COLS)))
        XL_tr = np.c_[XL, TL]
        XU_tr = np.c_[XU, TU] if len(U_rows) else np.zeros((0, len(CC) + len(TR_COLS)))
        CC_tr = CC + TR_COLS
        gU = np.array([str(r["patient"]) for r in U_rows])

        per_seed = []
        for sd in SEEDS[:a.seeds]:
            F = MT.folds(g, 5, 100 + sd, y)
            FID = MT.V.fold_ids(len(y), F)
            s_nox = np.full(len(L_rows), np.nan)
            s_tr = np.full(len(L_rows), np.nan)
            u_nox = np.full(len(U_rows), np.nan)
            u_tr = np.full(len(U_rows), np.nan)
            for tr, te in F:
                if len(np.unique(y[tr])) < 2:
                    continue
                teU = np.where(np.isin(gU, np.unique(g[te])))[0]
                m1 = LR.fit_tabular("logistic", XL[tr], y[tr], g[tr], w[tr], CC, sd)
                m2 = LR.fit_tabular("logistic", XL_tr[tr], y[tr], g[tr], w[tr], CC_tr, sd)
                s_nox[te] = m1.logit(XL[te])
                s_tr[te] = m2.logit(XL_tr[te])
                if len(teU):
                    u_nox[teU] = m1.logit(XU[teU])
                    u_tr[teU] = m2.logit(XU_tr[teU])

            ex_nox = MT.exams_for_top30(L_rows, s_nox, U_rows, u_nox, missed=MISSED)
            ex_tr = MT.exams_for_top30(L_rows, s_tr, U_rows, u_tr, missed=MISSED)
            t30_nox = MT.top30_all(ex_nox, ("model",))
            t30_tr = MT.top30_all(ex_tr, ("model",))

            # Paired patient bootstrap
            m = np.isfinite(s_nox) & np.isfinite(s_tr)
            r0 = np.random.default_rng(sd)
            up = np.unique(g[m])
            gi = {q: np.where((g == q) & m)[0] for q in up}
            ds = []
            for _ in range(a.boot):
                ix = np.concatenate([gi[q] for q in r0.choice(up, len(up))])
                if len(np.unique(y[ix])) == 2:
                    ds.append(MT.auc(y[ix], s_tr[ix]) - MT.auc(y[ix], s_nox[ix]))

            per_seed.append(dict(
                seed=sd,
                nox_auc=_auc(y, s_nox),
                nox_trace_auc=_auc(y, s_tr),
                auc_delta=float((_auc(y[m], s_tr[m]) or 0) - (_auc(y[m], s_nox[m]) or 0)),
                ci95=[float(np.percentile(ds, 2.5)), float(np.percentile(ds, 97.5))] if ds else None,
                nox_top30_lesions=t30_nox["model"]["css_lesions_in_top"],
                nox_trace_top30_lesions=t30_tr["model"]["css_lesions_in_top"],
                css_lesions=t30_nox["model"]["css_lesions"],
                nox_top30_patients=t30_nox["model"]["css_patients_found"],
                nox_trace_top30_patients=t30_tr["model"]["css_patients_found"],
            ))
        return dict(
            cohort=label,
            n_labelled=len(L_rows),
            n_patients=len(set(g)),
            nox_auc_mean=round(float(np.mean([s["nox_auc"] for s in per_seed])), 4),
            nox_trace_auc_mean=round(float(np.mean([s["nox_trace_auc"] for s in per_seed])), 4),
            auc_delta_mean=round(float(np.mean([s["auc_delta"] for s in per_seed])), 4),
            ci95_lower_mean=round(float(np.mean([s["ci95"][0] for s in per_seed if s["ci95"]])), 4),
            ci95_upper_mean=round(float(np.mean([s["ci95"][1] for s in per_seed if s["ci95"]])), 4),
            top30_lesions_delta_mean=round(float(np.mean([s["nox_trace_top30_lesions"] - s["nox_top30_lesions"] for s in per_seed])), 2),
            seeds=per_seed,
        )

    res_all = _run_eval(labelled, unread, "all")
    L_no027 = [r for r in labelled if str(r.get("study")) != "Study-027"]
    U_no027 = [r for r in unread if str(r.get("study")) != "Study-027"]
    res_no027 = _run_eval(L_no027, U_no027, "without_Study-027")

    out = dict(tool="lumos3d_a3/1.0", trace_config=best_cfg, all=res_all, without_study_027=res_no027)
    os.makedirs(a.out, exist_ok=True)
    with open(os.path.join(a.out, "a3_nox_trace_pair.json"), "w") as f:
        json.dump(out, f, indent=2)
    print(f"A3 done: all delta={res_all['auc_delta_mean']} [{res_all['ci95_lower_mean']}, {res_all['ci95_upper_mean']}]")
    return 0


def cmd_a4(a):
    """Write 20 3-plane pictures (10 largest recovered, 10 largest leak) into local gallery folder."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    T = os.path.join(a.work, "project")
    PG = V1.init_pg(T)
    a2_p = os.path.join(a.out, "a2_trace_eval.json")
    best_cfg = json.load(open(a2_p)).get("best_config", dict(band_mode="zone", grow_z=-1.5, max_geodesic_mm=20.0)) if os.path.exists(a2_p) else dict(band_mode="zone", grow_z=-1.5, max_geodesic_mm=20.0)

    items = []
    for s in V1.exams(T):
        if PG.lockbox_blocked(s):
            continue
        refs = sorted(glob.glob(os.path.join(T, "review", f"{s}_refmask_by_*.nii.gz")))
        if not refs:
            continue
        swi_p = os.path.join(T, "data", f"{s}_swi.nii")
        cand_p = os.path.join(T, "review", f"{s}_candidates.nii.gz")
        seg_p = os.path.join(T, "work", f"{s}_seg_swispace.nii.gz")
        psd_p = os.path.join(T, "work", f"{s}_pial_sd.nii.gz")
        gen_p = os.path.join(T, "work", f"{s}_gen.nii.gz")
        if not all(os.path.exists(p) for p in (swi_p, cand_p, seg_p, psd_p)):
            continue
        swi_img = nib.load(swi_p)
        vox = np.array(swi_img.header.get_zooms()[:3], float)
        swi_arr = np.asarray(swi_img.dataobj, np.float32)
        cand_arr = np.asarray(nib.load(cand_p).dataobj, np.int32)
        ref_arr = np.asarray(nib.load(refs[0]).dataobj, np.int32)
        seg_arr = np.asarray(nib.load(seg_p).dataobj, np.int32)
        psd_arr = np.asarray(nib.load(psd_p).dataobj, np.float32)
        zone_arr = (np.asarray(nib.load(gen_p).dataobj) > 0) if os.path.exists(gen_p) else np.ones(swi_arr.shape, bool)
        z_map = _compute_z_map(swi_arr, seg_arr)
        ctx_mask = LD.is_cortex(seg_arr)
        for cid in [int(c) for c in np.unique(ref_arr) if c > 0]:
            rm = ref_arr == cid
            om = cand_arr == cid
            if not rm.any() or not om.any():
                continue
            tr = LT.trace_lesion(om, z_map, psd_arr, vox, zone_mask=zone_arr, cortex_mask=ctx_mask, **best_cfg)
            m = tr["mask"]
            rec_vox = int((m & rm & ~om).sum())
            leak_vox = int((m & ~om & ~rm).sum())
            items.append(dict(study=s, cand_id=cid, rec_vox=rec_vox, leak_vox=leak_vox,
                              swi=swi_arr, vox=vox, z_map=z_map, rm=rm, om=om, tr=m))

    top_rec = sorted(items, key=lambda x: -x["rec_vox"])[:10]
    top_leak = sorted(items, key=lambda x: -x["leak_vox"])[:10]
    gal_dir = os.path.join(a.work, "gallery_a4")
    os.makedirs(gal_dir, exist_ok=True)
    index = []

    def _save_fig(tag, rank, it):
        I = it["swi"]
        vox = it["vox"]
        c = np.round(np.argwhere(it["rm"] | it["tr"]).mean(0)).astype(int)
        half = [max(4, int(round(20.0 / v))) for v in vox]
        sl = [slice(max(0, c[ax] - half[ax]), min(I.shape[ax], c[ax] + half[ax] + 1)) for ax in range(3)]
        lo, hi = np.percentile(I[I > 0], [1, 99]) if (I > 0).any() else (0, 1)
        fig, axes = plt.subplots(3, 2, figsize=(8, 12))
        for r_idx, (pname, ax_i) in enumerate([("axial", 2), ("coronal", 1), ("sagittal", 0)]):
            idx = [sl[0], sl[1], sl[2]]
            idx[ax_i] = c[ax_i]
            slc = tuple(idx)
            img2 = I[slc].T
            z2 = (it["z_map"][slc] < -1.5).T
            rm2 = it["rm"][slc].T
            om2 = it["om"][slc].T
            tr2 = it["tr"][slc].T
            axes[r_idx, 0].imshow(img2, cmap="gray", vmin=lo, vmax=hi, origin="lower")
            axes[r_idx, 0].set_title(f"{pname} SWI")
            axes[r_idx, 1].imshow(img2, cmap="gray", vmin=lo, vmax=hi, origin="lower")
            axes[r_idx, 1].contour(z2, levels=[0.5], colors="yellow", linewidths=0.7, linestyles=":")
            axes[r_idx, 1].contour(rm2, levels=[0.5], colors="red", linewidths=1.2)
            axes[r_idx, 1].contour(om2, levels=[0.5], colors="lime", linewidths=1.0)
            axes[r_idx, 1].contour(tr2, levels=[0.5], colors="cyan", linewidths=1.2, linestyles="--")
            axes[r_idx, 1].set_title(f"{pname} (red=reader, green=ALBUS, cyan=trace, yellow=z<-1.5)")
            for cc in (0, 1):
                axes[r_idx, cc].axis("off")
        fig.suptitle(f"{it['study']} cand {it['cand_id']} ({tag} #{rank}: rec={it['rec_vox']} vox, leak={it['leak_vox']} vox)")
        fname = f"{tag}_{rank:02d}_{it['study']}_c{it['cand_id']}.png"
        fig.tight_layout()
        fig.savefig(os.path.join(gal_dir, fname), dpi=110)
        plt.close(fig)
        index.append(dict(tag=tag, rank=rank, study=it["study"], cand_id=it["cand_id"],
                          rec_vox=it["rec_vox"], leak_vox=it["leak_vox"], file=fname))

    for i, it in enumerate(top_rec, 1):
        _save_fig("largest_recovered", i, it)
    for i, it in enumerate(top_leak, 1):
        _save_fig("largest_leak", i, it)

    with open(os.path.join(gal_dir, "index.json"), "w") as f:
        json.dump(dict(tool="lumos3d_a4/1.0", count=len(index), items=index), f, indent=2)
    print(f"A4 done: {len(index)} pictures saved in {gal_dir}")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=("a3", "a4"))
    ap.add_argument("--base", default=os.path.expanduser("~/Percival_project"))
    ap.add_argument("--work", default=os.path.expanduser("~/PERCIVAL_LUMOS"))
    ap.add_argument("--out", default=os.path.join(ROOT, "audit", "lumos3d_results"))
    ap.add_argument("--seeds", type=int, default=5)
    ap.add_argument("--boot", type=int, default=1000)
    a = ap.parse_args(argv)
    before = V1.PCR.dir_fingerprint(os.path.abspath(a.base))
    try:
        return dict(a3=cmd_a3, a4=cmd_a4)[a.cmd](a)
    finally:
        if V1.PCR.dir_fingerprint(os.path.abspath(a.base)) != before:
            print("LIVE PROJECT CHANGED - STOP", flush=True)
            sys.exit(6)


if __name__ == "__main__":
    sys.exit(main())
