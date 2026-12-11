#!/usr/bin/env python3
"""lumos3d_b.py - Part B1 (build ribbon + 3D cube caches), Part B2-B4 (train & paired eval), Part B5 (controls & occlusion).

Read-only on ~/Percival_project (fingerprinted before and after); works only on ~/PERCIVAL_LUMOS/.
Evaluation only: no model registered, promoted, or switched on.
"""
import argparse
import glob
import json
import os
import pickle
import sys
import time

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
from uengine.percival.lumos3d import trace as LT, inputs as LI, models as LM, selection as LS  # noqa: E402
import lumos3d_a3_a4 as A3  # noqa: E402

SEEDS = (0, 1, 2, 3, 4)


def _auc(y, s):
    m = np.isfinite(s)
    return None if m.sum() < 5 or len(np.unique(y[m])) < 2 else float(MT.auc(y[m], s[m]))


def cmd_cache(a):
    T = os.path.join(a.work, "project")
    PG = V1.init_pg(T)
    a2_p = os.path.join(a.out, "a2_trace_eval.json")
    best_cfg = json.load(open(a2_p)).get("best_config", dict(band_mode="zone", grow_z=-1.5, max_geodesic_mm=20.0)) if os.path.exists(a2_p) else dict(band_mode="zone", grow_z=-1.5, max_geodesic_mm=20.0)

    labelled, unread, unlabeled_ribbons = [], [], []
    marks_missed = []
    t_start = time.time()
    n_exams = 0
    n_with_phase, n_with_flair = 0, 0

    for s in V1.exams(T):
        pat = PG.IDS().patient(s)
        if not pat or PG.lockbox_blocked(s):
            continue
        t_ex = time.time()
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
        if ph_img is not None:
            n_with_phase += 1
        if fl_img is not None:
            n_with_flair += 1

        sc = LD.scan_scale(swi_arr, seg_arr)
        precomp = LI.precompute_study_maps(swi_img, psd_img, seg_img=seg_img, phase_img=ph_img, flair_img=fl_img, scale=sc)
        z_map = precomp["z_vol"] * 4.0  # unscaled local z for trace
        ctx_mask = LD.is_cortex(seg_arr)
        sth = float(vox[2])
        tensor_dir = os.path.join(a.work, "state", "tensors", s)
        os.makedirs(tensor_dir, exist_ok=True)

        for r in g:
            cid = int(r["cand_id"])
            om = cand_arr == cid
            row = dict(r, y=(float(L[r["cand_id"]]) if r["cand_id"] in L else None))
            if om.sum() >= 3:
                try:
                    tr = LT.trace_lesion(om, z_map, psd_arr, vox, zone_mask=zone_arr, cortex_mask=ctx_mask, **best_cfg)
                    tr_mask = tr["mask"]
                    row["trace_feats"] = A3._trace_features(tr_mask, om, z_map, psd_arr, ctx_mask, vox)
                    inp = LI.extract_candidate_inputs(
                        swi_img, psd_img, om, tr_mask, seg_img=seg_img,
                        phase_img=ph_img, flair_img=fl_img, scale=sc, slice_thickness_mm=sth,
                        precomp=precomp,
                    )
                    rib_p = os.path.join(tensor_dir, f"c{cid}_rib.npy")
                    cub_p = os.path.join(tensor_dir, f"c{cid}_cub.npy")
                    np.save(rib_p, inp["ribbon"].astype(np.float16))
                    np.save(cub_p, inp["cube"].astype(np.float16))
                    row["ribbon_path"] = rib_p
                    row["cube_path"] = cub_p
                    row["ctx_vec"] = LI.build_context_vector(
                        r, g, mirror_ribbon_z=inp["mirror_ribbon_z"], cand_ribbon_z=inp["ribbon"][0],
                    )
                    if ref_arr is not None and (ref_arr == cid).any():
                        seg_t = (LI._sample_scalar((ref_arr == cid).astype(np.float32), swi_img.affine,
                                                   inp["ribbon_grid"], order=0, cval=0.0) > 0.5)
                        row["seg_target"] = seg_t.astype(np.uint8)
                        row["seg_valid"] = True
                    else:
                        row["seg_valid"] = False
                    unlabeled_ribbons.append((str(pat), rib_p))
                except Exception as e:
                    row["lumos3d_err"] = str(e)[:80]
                    row["ribbon_path"] = None
            else:
                row["ribbon_path"] = None
            (labelled if r["cand_id"] in L else unread).append(row)

        n_exams += 1
        if n_exams <= 5 or n_exams % 20 == 0:
            print(f"cache {s} ({n_exams}): {time.time() - t_ex:.1f}s/exam", flush=True)

    os.makedirs(os.path.join(a.work, "state"), exist_ok=True)
    cache_p = os.path.join(a.work, "state", "lumos3d_cache.pkl")
    with open(cache_p, "wb") as f:
        pickle.dump(dict(
            labelled=labelled, unread=unread, unlabeled_ribbons=unlabeled_ribbons,
            marks_missed=marks_missed, n_exams=n_exams, n_with_phase=n_with_phase,
            n_with_flair=n_with_flair, seconds=round(time.time() - t_start, 1),
        ), f)
    print(f"Cache done: {n_exams} exams in {time.time() - t_start:.1f}s -> {cache_p}", flush=True)
    return 0


def _load_cache(a):
    cache_p = os.path.join(a.work, "state", "lumos3d_cache.pkl")
    with open(cache_p, "rb") as f:
        D = pickle.load(f)
    ex = {x for x in (getattr(a, "exclude", "") or "").split(",") if x}
    if ex:
        for k in ("labelled", "unread"):
            D[k] = [r for r in D[k] if str(r.get("study")) not in ex]
        D["marks_missed"] = [m for m in D["marks_missed"] if str(m.get("study")) not in ex]
    return D


def cmd_eval(a):
    D = _load_cache(a)
    L = D["labelled"]
    U = D["unread"]
    from collections import Counter as _C
    MISSED = dict(_C(str(m["study"]) for m in D["marks_missed"]))

    y = np.array([r["y"] for r in L], float)
    g = np.array([str(r["patient"]) for r in L])
    w = MT.training_weights(L)
    CC = list(MT.CHAR_NEW)
    XL = MT.X_of(L, CC, "char")
    XU = MT.X_of(U, CC, "char") if U else np.zeros((0, len(CC)))
    gU = np.array([str(r["patient"]) for r in U])

    # Trace-augmented NOX
    TR_COLS = ["tr_vol_mm3", "tr_n_slices", "tr_len_mm", "tr_elong", "tr_flatness", "tr_ctx_frac", "tr_cont", "tr_added_frac"]
    TL = np.array([[r.get("trace_feats", {}).get(c, np.nan) for c in TR_COLS] for r in L], float)
    TU = np.array([[r.get("trace_feats", {}).get(c, np.nan) for c in TR_COLS] for r in U], float) if U else np.zeros((0, len(TR_COLS)))
    XL_tr = np.c_[XL, TL]
    XU_tr = np.c_[XU, TU] if len(U) else np.zeros((0, len(CC) + len(TR_COLS)))
    CC_tr = CC + TR_COLS

    has_r = np.array([r.get("ribbon_path") is not None for r in L], bool)
    has_rU = np.array([r.get("ribbon_path") is not None for r in U], bool) if U else np.zeros(0, bool)

    # Preload float16 ribbons once into RAM (~450 MB total) to avoid 60,000+ disk np.load calls
    _RIB_MEM = {}
    for r in L + U:
        rp = r.get("ribbon_path")
        if rp and rp not in _RIB_MEM and os.path.exists(rp):
            _RIB_MEM[rp] = np.load(rp)
    for _, rp in D["unlabeled_ribbons"]:
        if rp and rp not in _RIB_MEM and os.path.exists(rp):
            _RIB_MEM[rp] = np.load(rp)

    def _get_ribbons(rows, idx):
        return np.stack([_RIB_MEM[rows[i]["ribbon_path"]].astype(np.float32) for i in idx])

    def _get_cubes(rows, idx):
        return np.stack([np.load(rows[i]["cube_path"]).astype(np.float32) for i in idx])

    def _get_ctx(rows, idx):
        return np.stack([np.asarray(rows[i]["ctx_vec"], np.float32) for i in idx])

    seg_valid = np.array([bool(r.get("seg_valid", False)) for r in L], bool)
    seg_targets = np.zeros((len(L), 64, 64, 11), dtype=np.float32)
    for i, r in enumerate(L):
        if r.get("seg_valid") and r.get("seg_target") is not None:
            seg_targets[i] = r["seg_target"].astype(np.float32)

    # Channel masks for ablations
    ALL_CH = [1] * 11
    NO_MASK_CH = [1, 1, 1, 1, 1, 1, 1, 1, 1, 0, 0]
    IMG_ONLY_CH = [1, 1, 1, 1, 1, 0, 0, 0, 0, 0, 0]
    ANAT_MASK_ONLY_CH = [0, 0, 0, 0, 0, 1, 1, 1, 1, 1, 1]

    arms = {
        "lumos3d_ribbon": dict(arch="3d_ribbon", pretrain_epochs=2, channel_mask=ALL_CH, context_dim=9),
        "lumos3d_ribbon_nomask": dict(arch="3d_ribbon", pretrain_epochs=2, channel_mask=NO_MASK_CH, context_dim=9),
        "lumos25d_ribbon": dict(arch="25d_ribbon", pretrain_epochs=0, channel_mask=ALL_CH, context_dim=9),
        "lumos3d_cube": dict(arch="3d_cube", pretrain_epochs=0, channel_mask=ALL_CH, context_dim=9),
        "ctrl_img_only": dict(arch="3d_ribbon", pretrain_epochs=0, channel_mask=IMG_ONLY_CH, context_dim=0),
        "ctrl_anat_mask_only": dict(arch="3d_ribbon", pretrain_epochs=0, channel_mask=ANAT_MASK_ONLY_CH, context_dim=0),
    }

    t0 = time.time()
    n_seeds = min(a.seeds, len(SEEDS))
    results_by_arm = {}

    # Compute NOX & NOX_trace once per seed
    nox_oof = {}
    nox_tr_oof = {}
    for sd in SEEDS[:n_seeds]:
        F = MT.folds(g, 5, 100 + sd, y)
        z_n, z_nt = np.full(len(L), np.nan), np.full(len(L), np.nan)
        u_n, u_nt = np.full(len(U), np.nan), np.full(len(U), np.nan)
        for tr, te in F:
            if len(np.unique(y[tr])) < 2:
                continue
            teU = np.where(np.isin(gU, np.unique(g[te])))[0]
            m1 = LR.fit_tabular("logistic", XL[tr], y[tr], g[tr], w[tr], CC, sd)
            m2 = LR.fit_tabular("logistic", XL_tr[tr], y[tr], g[tr], w[tr], CC_tr, sd)
            z_n[te] = m1.logit(XL[te])
            z_nt[te] = m2.logit(XL_tr[te])
            if len(teU):
                u_n[teU] = m1.logit(XU[teU])
                u_nt[teU] = m2.logit(XU_tr[teU])
        nox_oof[sd] = (z_n, u_n, F)
        nox_tr_oof[sd] = (z_nt, u_nt, F)

    for arm_name, arm_cfg in arms.items():
        if a.skip_cube and arm_name == "lumos3d_cube":
            continue
        per_seed = []
        seg_dices = []
        last_oof = None
        for sd in SEEDS[:n_seeds]:
            z_n, u_n, F = nox_oof[sd]
            z_nt, u_nt, _ = nox_tr_oof[sd]
            FID = MT.V.fold_ids(len(y), F)
            z_img = np.full(len(L), np.nan)
            u_img = np.full(len(U), np.nan)
            z_std = np.full(len(L), np.nan)

            for fi, (tr, te) in enumerate(F):
                tr_r = tr[has_r[tr]]
                te_r = te[has_r[te]]
                if len(tr_r) < 20 or len(np.unique(y[tr_r])) < 2:
                    continue
                tr_pats = set(g[tr].tolist())
                unlab = None
                if arm_cfg["pretrain_epochs"] > 0:
                    unlab_paths = [rp for p_id, rp in D["unlabeled_ribbons"] if p_id in tr_pats and rp in _RIB_MEM]
                    if len(unlab_paths) > 800:
                        rng_u = np.random.default_rng(fi + sd * 10)
                        unlab_paths = [unlab_paths[j] for j in rng_u.choice(len(unlab_paths), 800, replace=False)]
                    if unlab_paths:
                        unlab = np.stack([_RIB_MEM[rp].astype(np.float32) for rp in unlab_paths])
                ens = LM.Lumos3DEnsemble(
                    n_seeds=a.ens_seeds, base_seed=sd * 100 + fi * 10,
                    arch=arm_cfg["arch"], epochs=a.epochs, pretrain_epochs=arm_cfg["pretrain_epochs"],
                    channel_mask=arm_cfg["channel_mask"], context_dim=arm_cfg["context_dim"],
                    device=a.device, num_threads=a.threads,
                )
                Xr_tr = _get_ribbons(L, tr_r)
                Xc_tr = _get_cubes(L, tr_r) if arm_cfg["arch"] == "3d_cube" else None
                Ct_tr = _get_ctx(L, tr_r) if arm_cfg["context_dim"] > 0 else None
                ens.fit(Xr_tr, y[tr_r], weights=w[tr_r], seg_targets=seg_targets[tr_r],
                        seg_valid=seg_valid[tr_r], X_cube=Xc_tr, ctx=Ct_tr, X_unlabeled=unlab)
                print(f"  {arm_name} seed {sd} fold {fi + 1}/5 ({time.time() - t0:.0f}s)", flush=True)

                if len(te_r):
                    Xr_te = _get_ribbons(L, te_r)
                    Xc_te = _get_cubes(L, te_r) if arm_cfg["arch"] == "3d_cube" else None
                    Ct_te = _get_ctx(L, te_r) if arm_cfg["context_dim"] > 0 else None
                    lg, st_ = ens.logit_and_std(Xr_te, X_cube=Xc_te, ctx=Ct_te)
                    z_img[te_r] = lg
                    z_std[te_r] = st_
                    # Segmentation head Dice on held-out patients with refmask
                    if sd == 0 and seg_valid[te_r].any():
                        sp = ens.predict_seg_prob(Xr_te[seg_valid[te_r]], X_cube=(Xc_te[seg_valid[te_r]] if Xc_te is not None else None),
                                                  ctx=(Ct_te[seg_valid[te_r]] if Ct_te is not None else None))
                        if sp is not None:
                            for p_m, t_m in zip(sp > 0.5, seg_targets[te_r][seg_valid[te_r]] > 0.5):
                                den = int(p_m.sum() + t_m.sum())
                                seg_dices.append(float(2.0 * (p_m & t_m).sum() / den) if den > 0 else 0.0)

                teU = np.where(np.isin(gU, np.unique(g[te])))[0]
                teU_r = teU[has_rU[teU]] if len(teU) else np.zeros(0, int)
                if len(teU_r):
                    Xr_u = _get_ribbons(U, teU_r)
                    Xc_u = _get_cubes(U, teU_r) if arm_cfg["arch"] == "3d_cube" else None
                    Ct_u = _get_ctx(U, teU_r) if arm_cfg["context_dim"] > 0 else None
                    u_img[teU_r] = ens.logit(Xr_u, X_cube=Xc_u, ctx=Ct_u)

            if sd == 0:
                last_oof = z_img.copy()

            # Combine NOX + LUMOS-3D and NOX_trace + LUMOS-3D via SubsetStack
            def _pair(base_z, base_u, img_z, img_u):
                sL = np.full(len(L), np.nan)
                sU = np.full(len(U), np.nan)
                Z = {"char": base_z, "image": img_z}
                ZU = {"char": base_u, "image": img_u}
                for tr, te in F:
                    st = SubsetStack(["char", "image"]).fit({c: v[tr] for c, v in Z.items()}, y[tr], g[tr], w[tr])
                    sL[te] = st.logit({c: v[te] for c, v in Z.items()})
                    teU = np.where(np.isin(gU, np.unique(g[te])))[0]
                    if len(teU):
                        sU[teU] = st.logit({c: v[teU] for c, v in ZU.items()})
                ex_b = MT.exams_for_top30(L, base_z, U, base_u, missed=MISSED)
                ex_c = MT.exams_for_top30(L, sL, U, sU, missed=MISSED)
                t30_b = MT.top30_all(ex_b, ("model",))
                t30_c = MT.top30_all(ex_c, ("model",))
                m = np.isfinite(base_z) & np.isfinite(sL)
                r0 = np.random.default_rng(sd)
                up = np.unique(g[m])
                gi = {q: np.where((g == q) & m)[0] for q in up}
                ds = []
                for _ in range(a.boot):
                    ix = np.concatenate([gi[q] for q in r0.choice(up, len(up))])
                    if len(np.unique(y[ix])) == 2:
                        ds.append(MT.auc(y[ix], sL[ix]) - MT.auc(y[ix], base_z[ix]))
                return dict(
                    base_auc=_auc(y, base_z), comb_auc=_auc(y, sL),
                    auc_delta=float((_auc(y[m], sL[m]) or 0) - (_auc(y[m], base_z[m]) or 0)),
                    ci95=[float(np.percentile(ds, 2.5)), float(np.percentile(ds, 97.5))] if ds else None,
                    top30_patients_delta=t30_c["model"]["css_patients_found"] - t30_b["model"]["css_patients_found"],
                    top30_lesions_delta=t30_c["model"]["css_lesions_in_top"] - t30_b["model"]["css_lesions_in_top"],
                    _sL=sL,
                )

            p_nox = _pair(z_n, u_n, z_img, u_img)
            p_tr = _pair(z_nt, u_nt, z_img, u_img)
            # Error-overlap on NOX top FPs & lowest TPs (seed 0)
            err_ov = {}
            if sd == 0:
                s_comb = p_nox["_sL"]
                fp_idx = np.where((y == 0) & np.isfinite(z_n) & np.isfinite(s_comb))[0]
                tp_idx = np.where((y == 1) & np.isfinite(z_n) & np.isfinite(s_comb))[0]
                top_fp = fp_idx[np.argsort(-z_n[fp_idx])[:20]]
                low_tp = tp_idx[np.argsort(z_n[tp_idx])[:20]]
                err_ov = dict(
                    top20_nox_fp_lowered=int((s_comb[top_fp] < z_n[top_fp]).sum()) if len(top_fp) else 0,
                    low20_nox_tp_raised=int((s_comb[low_tp] > z_n[low_tp]).sum()) if len(low_tp) else 0,
                )
            p_nox.pop("_sL", None)
            p_tr.pop("_sL", None)
            per_seed.append(dict(seed=sd, alone_auc=_auc(y, z_img), pair_nox=p_nox, pair_nox_trace=p_tr, err_overlap=err_ov))
            print(f"{arm_name} seed {sd}: alone={per_seed[-1]['alone_auc']:.4f} delta_nox={p_nox['auc_delta']:+.4f} ({time.time() - t0:.0f}s)", flush=True)

        results_by_arm[arm_name] = dict(
            alone_auc_mean=round(float(np.mean([s["alone_auc"] for s in per_seed if s["alone_auc"] is not None])), 4),
            pair_nox_delta_mean=round(float(np.mean([s["pair_nox"]["auc_delta"] for s in per_seed])), 4),
            pair_nox_ci95_lower_mean=round(float(np.mean([s["pair_nox"]["ci95"][0] for s in per_seed if s["pair_nox"]["ci95"]])), 4),
            pair_nox_ci95_upper_mean=round(float(np.mean([s["pair_nox"]["ci95"][1] for s in per_seed if s["pair_nox"]["ci95"]])), 4),
            pair_nox_readmit=bool(np.mean([s["pair_nox"]["ci95"][0] for s in per_seed if s["pair_nox"]["ci95"]]) > 0 and
                                  np.mean([s["pair_nox"]["top30_patients_delta"] for s in per_seed]) >= 0),
            pair_nox_trace_delta_mean=round(float(np.mean([s["pair_nox_trace"]["auc_delta"] for s in per_seed])), 4),
            pair_nox_trace_ci95_lower_mean=round(float(np.mean([s["pair_nox_trace"]["ci95"][0] for s in per_seed if s["pair_nox_trace"]["ci95"]])), 4),
            seg_dice_mean=round(float(np.mean(seg_dices)), 4) if seg_dices else None,
            seeds=per_seed,
        )
        os.makedirs(a.out, exist_ok=True)
        sfx_ck = ("_without_" + a.exclude.replace(",", "_")) if a.exclude else ""
        with open(os.path.join(a.out, f"b_arm_{arm_name}{sfx_ck}.json"), "w") as f:
            json.dump(results_by_arm[arm_name], f, indent=2)

    # Shuffled-image control on lumos3d_ribbon (seed 0)
    shuf_auc = None
    if has_r.sum() >= 20:
        rng_s = np.random.default_rng(7)
        idx_r = np.where(has_r)[0]
        Xr_all = _get_ribbons(L, idx_r)[rng_s.permutation(len(idx_r))]
        ys_r = y[idx_r]
        gs_r = g[idx_r]
        Fs = MT.folds(gs_r, 5, 7, ys_r)
        os_ = np.full(len(idx_r), np.nan)
        for tr, te in Fs:
            if len(np.unique(ys_r[tr])) < 2:
                continue
            ens_s = LM.Lumos3DEnsemble(n_seeds=2, arch="3d_ribbon", epochs=min(a.epochs, 15),
                                       context_dim=0, device=a.device, num_threads=a.threads)
            ens_s.fit(Xr_all[tr], ys_r[tr])
            os_[te] = ens_s.logit(Xr_all[te])
        shuf_auc = _auc(ys_r, os_)

    # Acquisition shortcut: slice thickness alone
    sl_mm = np.array([float((r.get("char") or {}).get("acq_slice_mm") or np.nan) for r in L])
    thick_alone_auc = _auc(y, -sl_mm)

    out = dict(
        tool="lumos3d_b/1.0",
        excluded=a.exclude or None,
        n_labelled=len(L),
        n_with_ribbon=int(has_r.sum()),
        n_patients=len(set(g)),
        n_with_phase=D.get("n_with_phase", 0),
        n_with_flair=D.get("n_with_flair", 0),
        arms=results_by_arm,
        shuffled_image_control_auc=round(shuf_auc, 4) if shuf_auc is not None else None,
        slice_thickness_alone_auc=round(thick_alone_auc, 4) if thick_alone_auc is not None else None,
        seconds=round(time.time() - t0, 1),
    )
    os.makedirs(a.out, exist_ok=True)
    sfx = ("_without_" + a.exclude.replace(",", "_")) if a.exclude else ""
    with open(os.path.join(a.out, f"b_lumos3d_eval{sfx}.json"), "w") as f:
        json.dump(out, f, indent=2)
    print(f"B eval done in {out['seconds']}s", flush=True)
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=("cache", "eval"))
    ap.add_argument("--base", default=os.path.expanduser("~/Percival_project"))
    ap.add_argument("--work", default=os.path.expanduser("~/PERCIVAL_LUMOS"))
    ap.add_argument("--out", default=os.path.join(ROOT, "audit", "lumos3d_results"))
    ap.add_argument("--exclude", default="")
    ap.add_argument("--epochs", type=int, default=20)
    ap.add_argument("--seeds", type=int, default=3)
    ap.add_argument("--ens-seeds", type=int, default=3)
    ap.add_argument("--boot", type=int, default=1000)
    ap.add_argument("--device", default="auto")
    ap.add_argument("--threads", type=int, default=2)
    ap.add_argument("--skip-cube", action="store_true")
    a = ap.parse_args(argv)
    before = V1.PCR.dir_fingerprint(os.path.abspath(a.base))
    try:
        return dict(cache=cmd_cache, eval=cmd_eval)[a.cmd](a)
    finally:
        if V1.PCR.dir_fingerprint(os.path.abspath(a.base)) != before:
            print("LIVE PROJECT CHANGED - STOP", flush=True)
            sys.exit(6)


if __name__ == "__main__":
    sys.exit(main())
