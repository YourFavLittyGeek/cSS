#!/usr/bin/env python3
"""lumos3d_b5_extra.py - Part B5 occlusion maps (20 lesions -> ~/PERCIVAL_LUMOS/gallery_b5/) and acquisition shortcut check."""
import argparse
import json
import os
import pickle
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
for p in (HERE, os.path.join(ROOT, "app"), os.path.join(ROOT, "scripts"), os.path.join(ROOT, "unified_engine")):
    if p not in sys.path:
        sys.path.insert(0, p)

import p22_v1 as V1  # noqa: E402
from uengine.percival import meta as MT  # noqa: E402
from uengine.percival.lumos3d import models as LM  # noqa: E402


def _auc(y, s):
    m = np.isfinite(s)
    return None if m.sum() < 5 or len(np.unique(y[m])) < 2 else float(MT.auc(y[m], s[m]))


def main(argv=None):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default=os.path.expanduser("~/Percival_project"))
    ap.add_argument("--work", default=os.path.expanduser("~/PERCIVAL_LUMOS"))
    ap.add_argument("--out", default=os.path.join(ROOT, "audit", "lumos3d_results"))
    ap.add_argument("--device", default="mps")
    ap.add_argument("--threads", type=int, default=2)
    a = ap.parse_args(argv)

    before = V1.PCR.dir_fingerprint(os.path.abspath(a.base))
    try:
        cache_p = os.path.join(a.work, "state", "lumos3d_cache.pkl")
        with open(cache_p, "rb") as f:
            D = pickle.load(f)
        L = D["labelled"]
        y = np.array([r["y"] for r in L], float)
        g = np.array([str(r["patient"]) for r in L])
        w = MT.training_weights(L)
        has_r = np.array([r.get("ribbon_path") is not None for r in L], bool)
        sl_mm = np.array([float((r.get("char") or {}).get("acq_slice_mm") or np.nan) for r in L])

        F = MT.folds(g, 5, 100, y)
        oof_s = np.full(len(L), np.nan)
        gal_dir = os.path.join(a.work, "gallery_b5")
        os.makedirs(gal_dir, exist_ok=True)
        occ_records = []
        depth_drops = []

        for fi, (tr, te) in enumerate(F):
            tr_r = tr[has_r[tr]]
            te_r = te[has_r[te]]
            if len(tr_r) < 20 or len(np.unique(y[tr_r])) < 2:
                continue
            Xr_tr = np.stack([np.load(L[i]["ribbon_path"]).astype(np.float32) for i in tr_r])
            Ct_tr = np.stack([np.asarray(L[i]["ctx_vec"], np.float32) for i in tr_r])
            ens = LM.Lumos3DEnsemble(n_seeds=3, base_seed=fi * 10, arch="3d_ribbon", epochs=15,
                                     context_dim=9, device=a.device, num_threads=a.threads)
            ens.fit(Xr_tr, y[tr_r], weights=w[tr_r], ctx=Ct_tr)

            Xr_te = np.stack([np.load(L[i]["ribbon_path"]).astype(np.float32) for i in te_r])
            Ct_te = np.stack([np.asarray(L[i]["ctx_vec"], np.float32) for i in te_r])
            oof_s[te_r] = ens.logit(Xr_te, ctx=Ct_te)

            # Occlusion maps for up to 4 held-out positive cSS lesions per fold (total 20)
            pos_te = [k for k, idx in enumerate(te_r) if y[idx] == 1.0][:4]
            for k in pos_te:
                if len(occ_records) >= 20:
                    break
                idx = te_r[k]
                x0 = Xr_te[k:k + 1]
                c0 = Ct_te[k:k + 1]
                base_lg = float(ens.logit(x0, ctx=c0)[0])

                # 1. Depth profile occlusion: zero out each depth n=0..10 in z (ch 0)
                d_drop = np.zeros(11, dtype=np.float32)
                batch_n = np.repeat(x0, 11, axis=0)
                for ni in range(11):
                    batch_n[ni, 0, :, :, ni] = 0.0
                lg_n = ens.logit(batch_n, ctx=np.repeat(c0, 11, axis=0))
                d_drop = base_lg - lg_n
                depth_drops.append(d_drop.tolist())

                # 2. Spatial (u, v) 8x8 grid occlusion (8x8 = 64 patches)
                patches = np.repeat(x0, 64, axis=0)
                for bi in range(64):
                    iu, iv = (bi // 8) * 8, (bi % 8) * 8
                    patches[bi, 0, iu:iu + 8, iv:iv + 8, :] = 0.0
                lg_uv = ens.logit(patches, ctx=np.repeat(c0, 64, axis=0))
                uv_map = (base_lg - lg_uv).reshape(8, 8)

                # Save figure
                fig, axes = plt.subplots(1, 3, figsize=(12, 3.8))
                axes[0].imshow(x0[0, 0, :, :, 5].T, cmap="gray", origin="lower")
                axes[0].set_title("z at pial surface (n=0)")
                im = axes[1].imshow(uv_map.T, cmap="hot", origin="lower", extent=[0, 64, 0, 64])
                axes[1].contour(x0[0, 9, :, :, 5].T > 0.5, levels=[0.5], colors="cyan", linewidths=1.0)
                axes[1].set_title("Occlusion drop (cyan=ALBUS)")
                plt.colorbar(im, ax=axes[1], fraction=0.046)
                axes[2].bar(np.linspace(-4, 4, 11), d_drop, width=0.6)
                axes[2].set_xlabel("pial normal n (mm)")
                axes[2].set_ylabel("logit drop when occluded")
                axes[2].set_title("Depth sensitivity")
                fig.suptitle(f"{L[idx]['study']} cand {L[idx]['cand_id']} (base logit={base_lg:.2f})")
                fname = f"occ_{len(occ_records) + 1:02d}_{L[idx]['study']}_c{L[idx]['cand_id']}.png"
                fig.tight_layout()
                fig.savefig(os.path.join(gal_dir, fname), dpi=100)
                plt.close(fig)

                # Check if peak sensitivity is near surface (|n| <= 1.6 mm -> idx 3..7) and near center vs edge
                peak_n = int(np.argmax(d_drop))
                center_drop = float(uv_map[2:6, 2:6].mean())
                edge_drop = float(np.mean([uv_map[0, :].mean(), uv_map[-1, :].mean(), uv_map[:, 0].mean(), uv_map[:, -1].mean()]))
                occ_records.append(dict(
                    study=L[idx]["study"], cand_id=int(L[idx]["cand_id"]),
                    base_logit=round(base_lg, 3), peak_n_idx=peak_n,
                    surface_peak=bool(3 <= peak_n <= 7),
                    center_drop=round(center_drop, 4), edge_drop=round(edge_drop, 4),
                    file=fname,
                ))

        # Within-slice-thickness-group AUC vs overall
        within = {}
        for name, lo, hi in (("thin_le_1.5", 0.0, 1.5), ("mid_1.5_2.5", 1.501, 2.5), ("thick_gt_2.5", 2.501, 10.0)):
            m = (sl_mm >= lo) & (sl_mm <= hi) & np.isfinite(oof_s)
            within[name] = dict(n=int(m.sum()), css=int(y[m].sum()), auc=_auc(y[m], oof_s[m]))

        out = dict(
            tool="lumos3d_b5_extra/1.0",
            n_occlusion_lesions=len(occ_records),
            surface_peak_frac=round(float(np.mean([r["surface_peak"] for r in occ_records])), 4) if occ_records else None,
            mean_center_drop=round(float(np.mean([r["center_drop"] for r in occ_records])), 4) if occ_records else None,
            mean_edge_drop=round(float(np.mean([r["edge_drop"] for r in occ_records])), 4) if occ_records else None,
            mean_depth_profile=np.round(np.mean(depth_drops, axis=0), 4).tolist() if depth_drops else [],
            within_slice_thickness_auc=within,
            overall_auc=_auc(y, oof_s),
            lesions=occ_records,
        )
        os.makedirs(a.out, exist_ok=True)
        with open(os.path.join(a.out, "b5_occlusion_and_shortcut.json"), "w") as f:
            json.dump(out, f, indent=2)
        print(f"B5 extra done: {len(occ_records)} occlusion maps, surface_peak_frac={out['surface_peak_frac']}", flush=True)
        return 0
    finally:
        if V1.PCR.dir_fingerprint(os.path.abspath(a.base)) != before:
            print("LIVE PROJECT CHANGED - STOP", flush=True)
            sys.exit(6)


if __name__ == "__main__":
    sys.exit(main())
