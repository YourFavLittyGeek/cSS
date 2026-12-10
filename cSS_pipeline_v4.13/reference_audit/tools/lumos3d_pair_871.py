#!/usr/bin/env python3
"""lumos3d_pair_871.py - 5-seed paired NOX vs NOX + LUMOS-3D (3-seed ensemble, 15 epochs, pretrain=0) on clones.

Evaluates both all exams and --exclude Study-027, reporting standalone LUMOS-3D AUC, paired NOX + LUMOS-3D
delta + 95% CI + top-30, and error-overlap (fixes vs breaks on NOX's top FPs and lowest TPs).
Read-only on ~/Percival_project (fingerprinted before and after).
"""
import argparse
import glob
import json
import os
import sys
import time
from collections import Counter

import nibabel as nib
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
for p in (HERE, os.path.join(ROOT, "app"), os.path.join(ROOT, "scripts"), os.path.join(ROOT, "unified_engine")):
    if p not in sys.path:
        sys.path.insert(0, p)

import p22_v1 as V1  # noqa: E402
from uengine.percival import lumos_depth as LD, meta as MT, learners as LR  # noqa: E402
from uengine.percival.nested import SubsetStack  # noqa: E402
from uengine.percival.lumos3d import trace as LT, inputs as LI, models as LM  # noqa: E402

SEEDS = (0, 1, 2, 3, 4)


def _auc(y, s):
    m = np.isfinite(s)
    return None if m.sum() < 5 or len(np.unique(y[m])) < 2 else float(MT.auc(y[m], s[m]))


def _gather_ribbons(T, a2_out):
    PG = V1.init_pg(T)
    a2_p = os.path.join(a2_out, "a2_trace_eval.json")
    best_cfg = json.load(open(a2_p)).get("best_config", dict(band_mode="zone", grow_z=-2.0, max_geodesic_mm=10.0)) if os.path.exists(a2_p) else dict(band_mode="zone", grow_z=-2.0, max_geodesic_mm=10.0)

    labelled, unread, marks_missed = [], [], []
    t0 = time.time()
    n_ex = 0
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
        ph_p = os.path.join(T, "data", f"{s}_phase.nii.gz")
        fl_p = os.path.join(T, "work", f"{s}_flair_swispace.nii.gz")
        refs = sorted(glob.glob(os.path.join(T, "review", f"{s}_refmask_by_*.nii.gz")))
        if not all(os.path.exists(p) for p in (swi_p, cand_p, seg_p, psd_p)):
            continue

        swi_img = nib.load(swi_p)
        vox = np.array(swi_img.header.get_zooms()[:3], float)
        swi_arr = np.asarray(swi_img.dataobj, np.float32)
        cand_arr = np.asarray(nib.load(cand_p).dataobj, np.int32)
        seg_img = nib.load(seg_p)
        seg_arr = np.asarray(seg_img.dataobj, np.int32)
        psd_img = nib.load(psd_p)
        psd_arr = np.asarray(psd_img.dataobj, np.float32)
        zone_arr = (np.asarray(nib.load(gen_p).dataobj) > 0) if os.path.exists(gen_p) else np.ones(swi_arr.shape, bool)
        ref_arr = np.asarray(nib.load(refs[0]).dataobj, np.int32) if refs else None
        ph_img = nib.load(ph_p) if os.path.exists(ph_p) else None
        fl_img = nib.load(fl_p) if os.path.exists(fl_p) else None

        sc = LD.scan_scale(swi_arr, seg_arr)
        precomp = LI.precompute_study_maps(swi_img, psd_img, seg_img=seg_img, phase_img=ph_img, flair_img=fl_img, scale=sc)
        z_map = precomp["z_vol"] * 4.0
        ctx_mask = LD.is_cortex(seg_arr)
        sth = float(vox[2])
        grad_pack = precomp["grad_pack"]
        mid_plane = precomp["mid_plane"]

        for r in g:
            cid = int(r["cand_id"])
            om = cand_arr == cid
            row = dict(r, y=(float(L[r["cand_id"]]) if r["cand_id"] in L else None))
            if om.sum() >= 3:
                try:
                    tr = LT.trace_lesion(om, z_map, psd_arr, vox, zone_mask=zone_arr, cortex_mask=ctx_mask, **best_cfg)
                    tr_mask = tr["mask"]
                    fr = SAP_frame(om, psd_arr, psd_img.affine, vox, precomp["tissue"])
                    r_grid = LI.unfold_ribbon_grid(fr["center_world"], fr["u"], fr["v"], fr["n"],
                                                     psd_arr, psd_img.affine, vox, grad_pack=grad_pack)
                    ribbon = LI.sample_volumes(
                        r_grid, swi_img.affine, precomp["z_vol"], psd_arr, om, tr_mask,
                        seg=seg_arr, seg_aff=precomp["seg_aff"],
                        phase=precomp["ph_vol"], phase_aff=(ph_img.affine if ph_img is not None else None),
                        flair=precomp["fl_vol"], flair_aff=(fl_img.affine if fl_img is not None else None),
                        slice_thickness_mm=sth, is_cube=False,
                    )
                    mc, mu, mv, mn = LI.mirror_frame_across_plane(fr["center_world"], fr["u"], fr["v"], fr["n"], *mid_plane)
                    mr_grid = LI.unfold_ribbon_grid(mc, mu, mv, mn, psd_arr, psd_img.affine, vox, grad_pack=grad_pack)
                    mir_z = np.nan_to_num(LI._sample_scalar(precomp["z_vol"], swi_img.affine, mr_grid, order=1, cval=0.0), nan=0.0)
                    row["ribbon"] = ribbon.astype(np.float16)
                    row["ctx_vec"] = LI.build_context_vector(r, g, mirror_ribbon_z=mir_z, cand_ribbon_z=ribbon[0])
                    if ref_arr is not None and (ref_arr == cid).any():
                        seg_t = (LI._sample_scalar((ref_arr == cid).astype(np.float32), swi_img.affine, r_grid, order=0, cval=0.0) > 0.5)
                        row["seg_target"] = seg_t.astype(np.uint8)
                        row["seg_valid"] = True
                    else:
                        row["seg_valid"] = False
                except Exception:
                    row["ribbon"] = None
            else:
                row["ribbon"] = None
            (labelled if r["cand_id"] in L else unread).append(row)
        n_ex += 1
        if n_ex % 30 == 0:
            print(f"  gathered {n_ex} exams ({time.time() - t0:.0f}s)", flush=True)
    print(f"Gather done: {n_ex} exams, {len(labelled)} labelled, {len(unread)} unread in {time.time() - t0:.0f}s", flush=True)
    return labelled, unread, marks_missed


def SAP_frame(om, psd_arr, aff, vox, tissue):
    return LI.SAP.frame(np.asarray(om, bool), psd_arr, aff, vox, tissue)


def _eval_cohort(L, U, marks_missed, label, epochs=15, ens_seeds=3, n_seeds=5, boot=1000, threads=6):
    MISSED = dict(Counter(str(m["study"]) for m in marks_missed))
    y = np.array([r["y"] for r in L], float)
    g = np.array([str(r["patient"]) for r in L])
    w = MT.training_weights(L)
    CC = list(MT.CHAR_NEW)
    XL = MT.X_of(L, CC, "char")
    XU = MT.X_of(U, CC, "char") if U else np.zeros((0, len(CC)))
    gU = np.array([str(r["patient"]) for r in U])

    has_r = np.array([r.get("ribbon") is not None for r in L], bool)
    has_rU = np.array([r.get("ribbon") is not None for r in U], bool) if U else np.zeros(0, bool)
    seg_valid = np.array([bool(r.get("seg_valid", False)) for r in L], bool)
    seg_targets = np.zeros((len(L), 64, 64, 11), dtype=np.float32)
    for i, r in enumerate(L):
        if r.get("seg_valid") and r.get("seg_target") is not None:
            seg_targets[i] = r["seg_target"].astype(np.float32)

    t0 = time.time()
    per_seed = []
    for sd in SEEDS[:n_seeds]:
        F = MT.folds(g, 5, 100 + sd, y)
        z_n = np.full(len(L), np.nan)
        u_n = np.full(len(U), np.nan)
        z_img = np.full(len(L), np.nan)
        u_img = np.full(len(U), np.nan)

        for fi, (tr, te) in enumerate(F):
            if len(np.unique(y[tr])) < 2:
                continue
            teU = np.where(np.isin(gU, np.unique(g[te])))[0]
            m1 = LR.fit_tabular("logistic", XL[tr], y[tr], g[tr], w[tr], CC, sd)
            z_n[te] = m1.logit(XL[te])
            if len(teU):
                u_n[teU] = m1.logit(XU[teU])

            tr_r = tr[has_r[tr]]
            te_r = te[has_r[te]]
            if len(tr_r) >= 20 and len(np.unique(y[tr_r])) == 2:
                Xr_tr = np.stack([L[i]["ribbon"].astype(np.float32) for i in tr_r])
                Ct_tr = np.stack([np.asarray(L[i]["ctx_vec"], np.float32) for i in tr_r])
                ens = LM.Lumos3DEnsemble(
                    n_seeds=ens_seeds, base_seed=sd * 100 + fi * 10,
                    arch="3d_ribbon", epochs=epochs, pretrain_epochs=0,
                    context_dim=9, device="cpu", num_threads=threads,
                )
                ens.fit(Xr_tr, y[tr_r], weights=w[tr_r], seg_targets=seg_targets[tr_r],
                        seg_valid=seg_valid[tr_r], ctx=Ct_tr)
                if len(te_r):
                    Xr_te = np.stack([L[i]["ribbon"].astype(np.float32) for i in te_r])
                    Ct_te = np.stack([np.asarray(L[i]["ctx_vec"], np.float32) for i in te_r])
                    z_img[te_r] = ens.logit(Xr_te, ctx=Ct_te)
                teU_r = teU[has_rU[teU]] if len(teU) else np.zeros(0, int)
                if len(teU_r):
                    Xr_u = np.stack([U[i]["ribbon"].astype(np.float32) for i in teU_r])
                    Ct_u = np.stack([np.asarray(U[i]["ctx_vec"], np.float32) for i in teU_r])
                    u_img[teU_r] = ens.logit(Xr_u, ctx=Ct_u)
            print(f"  [{label}] seed {sd} fold {fi + 1}/5 ({time.time() - t0:.0f}s)", flush=True)

        # Combine NOX + LUMOS-3D via SubsetStack
        sL = np.full(len(L), np.nan)
        sU = np.full(len(U), np.nan)
        Z = {"char": z_n, "image": z_img}
        ZU = {"char": u_n, "image": u_img}
        for tr, te in F:
            st = SubsetStack(["char", "image"]).fit({c: v[tr] for c, v in Z.items()}, y[tr], g[tr], w[tr])
            sL[te] = st.logit({c: v[te] for c, v in Z.items()})
            teU = np.where(np.isin(gU, np.unique(g[te])))[0]
            if len(teU):
                sU[teU] = st.logit({c: v[teU] for c, v in ZU.items()})

        ex_b = MT.exams_for_top30(L, z_n, U, u_n, missed=MISSED)
        ex_c = MT.exams_for_top30(L, sL, U, sU, missed=MISSED)
        t30_b = MT.top30_all(ex_b, ("model",))
        t30_c = MT.top30_all(ex_c, ("model",))

        m = np.isfinite(z_n) & np.isfinite(sL)
        r0 = np.random.default_rng(sd)
        up = np.unique(g[m])
        gi = {q: np.where((g == q) & m)[0] for q in up}
        ds, ds_alone = [], []
        for _ in range(boot):
            ix = np.concatenate([gi[q] for q in r0.choice(up, len(up))])
            if len(np.unique(y[ix])) == 2:
                ds.append(MT.auc(y[ix], sL[ix]) - MT.auc(y[ix], z_n[ix]))
                ds_alone.append(MT.auc(y[ix], z_img[ix]))

        # Error-overlap: fixes vs breaks on NOX's top-20 FPs and lowest-20 TPs
        fp_idx = np.where((y == 0) & np.isfinite(z_n) & np.isfinite(sL))[0]
        tp_idx = np.where((y == 1) & np.isfinite(z_n) & np.isfinite(sL))[0]
        top_fp = fp_idx[np.argsort(-z_n[fp_idx])[:20]]
        low_tp = tp_idx[np.argsort(z_n[tp_idx])[:20]]
        # Also check rank-based fixes/breaks across all labelled (percentile rank shift > 0 vs < 0)
        rk_nox = np.argsort(np.argsort(z_n))
        rk_comb = np.argsort(np.argsort(sL))
        err_ov = dict(
            top20_nox_fp_lowered_logit=int((sL[top_fp] < z_n[top_fp]).sum()),
            top20_nox_fp_raised_logit=int((sL[top_fp] > z_n[top_fp]).sum()),
            top20_nox_fp_lowered_rank=int((rk_comb[top_fp] < rk_nox[top_fp]).sum()),
            top20_nox_fp_raised_rank=int((rk_comb[top_fp] > rk_nox[top_fp]).sum()),
            low20_nox_tp_raised_logit=int((sL[low_tp] > z_n[low_tp]).sum()),
            low20_nox_tp_lowered_logit=int((sL[low_tp] < z_n[low_tp]).sum()),
            low20_nox_tp_raised_rank=int((rk_comb[low_tp] > rk_nox[low_tp]).sum()),
            low20_nox_tp_lowered_rank=int((rk_comb[low_tp] < rk_nox[low_tp]).sum()),
        )

        alone_auc = _auc(y, z_img)
        nox_auc = _auc(y, z_n)
        comb_auc = _auc(y, sL)
        delta = float((comb_auc or 0) - (nox_auc or 0))
        per_seed.append(dict(
            seed=sd,
            lumos3d_alone_auc=alone_auc,
            lumos3d_alone_ci95=[float(np.percentile(ds_alone, 2.5)), float(np.percentile(ds_alone, 97.5))] if ds_alone else None,
            nox_auc=nox_auc,
            comb_auc=comb_auc,
            auc_delta=delta,
            ci95=[float(np.percentile(ds, 2.5)), float(np.percentile(ds, 97.5))] if ds else None,
            top30_patients_delta=t30_c["model"]["css_patients_found"] - t30_b["model"]["css_patients_found"],
            top30_lesions_delta=t30_c["model"]["css_lesions_in_top"] - t30_b["model"]["css_lesions_in_top"],
            err_overlap=err_ov,
        ))
        print(f"[{label}] seed {sd}: alone={alone_auc:.4f} NOX={nox_auc:.4f} comb={comb_auc:.4f} delta={delta:+.4f}", flush=True)

    return dict(
        cohort=label,
        n_labelled=len(L),
        n_patients=len(set(g)),
        css=int(y.sum()),
        lumos3d_alone_auc_mean=round(float(np.mean([s["lumos3d_alone_auc"] for s in per_seed])), 4),
        nox_auc_mean=round(float(np.mean([s["nox_auc"] for s in per_seed])), 4),
        comb_auc_mean=round(float(np.mean([s["comb_auc"] for s in per_seed])), 4),
        auc_delta_mean=round(float(np.mean([s["auc_delta"] for s in per_seed])), 4),
        ci95_lower_mean=round(float(np.mean([s["ci95"][0] for s in per_seed if s["ci95"]])), 4),
        ci95_upper_mean=round(float(np.mean([s["ci95"][1] for s in per_seed if s["ci95"]])), 4),
        top30_patients_delta_mean=round(float(np.mean([s["top30_patients_delta"] for s in per_seed])), 2),
        top30_lesions_delta_mean=round(float(np.mean([s["top30_lesions_delta"] for s in per_seed])), 2),
        readmit=bool(np.mean([s["ci95"][0] for s in per_seed if s["ci95"]]) > 0 and
                     np.mean([s["top30_patients_delta"] for s in per_seed]) >= 0),
        err_overlap_mean={
            k: round(float(np.mean([s["err_overlap"][k] for s in per_seed])), 2)
            for k in per_seed[0]["err_overlap"]
        },
        seeds=per_seed,
        seconds=round(time.time() - t0, 1),
    )


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default=os.path.expanduser("~/Percival_project"))
    ap.add_argument("--work", default=os.path.expanduser("~/PERCIVAL_LUMOS"))
    ap.add_argument("--out", default=os.path.join(ROOT, "audit", "lumos3d_results"))
    ap.add_argument("--seeds", type=int, default=5)
    ap.add_argument("--ens-seeds", type=int, default=3)
    ap.add_argument("--epochs", type=int, default=15)
    ap.add_argument("--threads", type=int, default=6)
    a = ap.parse_args(argv)

    before = V1.PCR.dir_fingerprint(os.path.abspath(a.base))
    try:
        T = os.path.join(a.work, "project")
        L, U, mk = _gather_ribbons(T, a.out)
        res_all = _eval_cohort(L, U, mk, "all", epochs=a.epochs, ens_seeds=a.ens_seeds, n_seeds=a.seeds, threads=a.threads)
        L_no = [r for r in L if str(r.get("study")) != "Study-027"]
        U_no = [r for r in U if str(r.get("study")) != "Study-027"]
        mk_no = [m for m in mk if str(m.get("study")) != "Study-027"]
        res_no = _eval_cohort(L_no, U_no, mk_no, "without_Study-027", epochs=a.epochs, ens_seeds=a.ens_seeds, n_seeds=a.seeds, threads=a.threads)

        os.makedirs(a.out, exist_ok=True)
        out = dict(tool="lumos3d_pair_871/1.0", config=dict(arch="3d_ribbon", ens_seeds=a.ens_seeds, epochs=a.epochs, pretrain=0, n_seeds=a.seeds),
                   all=res_all, without_study_027=res_no)
        out_p = os.path.join(a.out, "b_pair_3ens_15ep.json")
        with open(out_p, "w") as f:
            json.dump(out, f, indent=2)
        print("SAVED:", out_p, flush=True)
        return 0
    finally:
        if V1.PCR.dir_fingerprint(os.path.abspath(a.base)) != before:
            print("LIVE PROJECT CHANGED - STOP", flush=True)
            sys.exit(6)


if __name__ == "__main__":
    sys.exit(main())
