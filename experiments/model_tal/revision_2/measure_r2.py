"""TAL-R2-01 / R2-02 measurement experiments + harmonisation training data (no class labels used for h).

  run_v1()      same-geometry multi-acquisition phantoms (v1 renderer)      -> ICC, verdicts, H1 coverage
  run_v3()      same-geometry phantoms on the independent v3 anatomy         -> ICC under Gibbs / varying cortex, H4
  run_prims()   unlabelled paired acquisitions (reference vs random)         -> harmonisation maps h_i, reliability curves
"""
from __future__ import annotations
import json, os, pickle
import numpy as np, pandas as pd
from multiprocessing import Pool
from scipy.stats import spearmanr
from ..synthetic_data.generator import render, Scanner
from ..feature_engineering.features import ALL as R0_ALL
from ..revision_1.features_r1 import R1_ALL
from .features_r2 import all_features, uncertainty, r2_features, R2_NEW, ACQ, UNC_FEATS
from .generator_v3 import anatomy, lesion, acquire, surface_on_grid, render_v3

RES = os.path.join(os.path.dirname(__file__), "results")
FEATS = [f for f in R0_ALL if not f.startswith("p_emb")] + R1_ALL + R2_NEW
CONDS = {"ref_a": ((1, 1, 1), .2, .05, 0), "ref_b": ((1, 1, 1), .2, .05, 1), "fine": ((.5, .5, 1), .2, .05, 2),
         "slice2": ((.5, .5, 2), .2, .05, 3), "slice3": ((1, 1, 3), .2, .05, 4), "blur1": ((1, 1, 1), 1.0, .05, 5),
         "snr_hi": ((1, 1, 1), .2, .015, 6), "snr_lo": ((1, 1, 1), .2, .12, 7), "snr_vlo": ((1, 1, 1), .2, .16, 8),
         "combo": ((1, 1, 2), .6, .09, 9)}


def icc(a, b):
    x = np.c_[a, b]; x = x[np.isfinite(x).all(1)]
    if len(x) < 8 or np.var(x) == 0:
        return np.nan
    msb = 2 * np.var(x.mean(1), ddof=1); msw = np.mean(np.var(x, axis=1, ddof=1))
    return float((msb - msw) / (msb + msw))


def _v1_item(args):
    cls, item = args; rows = []
    for cname, (sp, blur, noise, k) in CONDS.items():
        sc = Scanner(spacing=sp, gain=1.0, noise=noise, blur_mm=blur, bias=0.05, ripple=0.0)
        img, spp, sd, tr = render(np.random.default_rng(item), cls, sc, 0.0, noise_rng=np.random.default_rng(item * 17 + k))
        r = all_features(img, spp, sd, True, item)
        row = dict(cls=cls, item=item, cond=cname, det=r is not None, **{f"tr_{a}": b for a, b in tr.params.items() if np.isscalar(b)})
        if r:
            row.update(r[0]); row.update(r[1])
            if cname == "ref_a":
                row.update(uncertainty(img, spp, sd, True, r[0], K=3, seed=item))
        rows.append(row)
    return rows


def verdicts(df, feats, truth_check):
    P = {c: g.set_index("item") for c, g in df.groupby("cond")}
    out = {"icc": {}, "verdict": {}, "noise_robust": {}}
    for f in feats:
        if f not in df:
            continue
        v = lambda c: P[c][f] if c in P else pd.Series(dtype=float)
        r = {c: icc(v("ref_a"), v(c)) for c in P if c != "ref_a"}
        r["test_retest"] = r.pop("ref_b", np.nan)
        out["icc"][f] = r
        tr = (r["test_retest"] or 0) >= 0.90
        out["verdict"][f] = ("KEEP" if tr and (r.get("slice3") or -1) >= 0.75 else
                             "RESTRICT(<=2mm slices)" if tr and (r.get("slice2") or -1) >= 0.75 else "EXCLUDE")
        out["noise_robust"][f] = bool((r.get("snr_lo") or -1) >= 0.5)
    for f, bias in truth_check.items():
        if bias is not None and abs(bias) >= 1.0:
            out["verdict"][f] = f"EXCLUDE(validity: bias {bias:.1f} mm)"
    return out


def run_v1(n=30):
    jobs = [(c, 1_200_000 + 1000 * i + k) for i, c in enumerate(["css", "vessel_surface", "vessel_deep", "microbleed", "partial_volume"]) for k in range(n)]
    with Pool(os.cpu_count()) as p:
        df = pd.DataFrame([r for rs in p.map(_v1_item, jobs, chunksize=1) for r in rs])
    df.to_csv(os.path.join(RES, "r2_01_measure_v1.csv"), index=False)
    ref = df[(df.cond == "ref_a") & (df.cls == "css")]
    truth = {"m_thickness": float((ref.m_thickness - ref.tr_t).mean()),
             "r_thick_n_mm": float((ref.r_thick_n_mm - ref.tr_t)[ref.get("st_r_thick_n_mm") == "measured"].mean())
             if (ref.get("st_r_thick_n_mm") == "measured").any() else 99.0}
    out = verdicts(df, FEATS, truth); out["thickness_bias"] = truth
    # H1: does the per-candidate noise re-sampling SD predict test-retest differences?
    A = df[df.cond == "ref_a"].set_index("item"); Bb = df[df.cond == "ref_b"].set_index("item")
    h1 = {}
    for f in FEATS:
        if f"u_{f}" not in A:
            continue
        diff = (A[f] - Bb[f]).abs(); u = A[f"u_{f}"]
        ok = np.isfinite(diff) & np.isfinite(u) & (u > 0)
        if ok.sum() < 20:
            continue
        cover = float(np.mean(diff[ok] <= 1.96 * np.sqrt(2) * u[ok]))
        rho = float(spearmanr(u[ok], diff[ok]).correlation)
        h1[f] = dict(n=int(ok.sum()), coverage95=cover, spearman_u_vs_absdiff=rho,
                     ratio_median=float(np.median(diff[ok] / (np.sqrt(2) * u[ok]) / 0.6745)))   # ~1 if calibrated
    out["H1_uncertainty"] = h1
    # low-SNR mechanism check: deficit mass at snr_lo vs ref (rev-1 vs rev-2)
    out["lowsnr_mass_shift"] = {f: float((P := df.pivot_table(index="item", columns="cond", values=f))["snr_lo"].sub(P["ref_a"]).median())
                                for f in ("r_mass_log", "wr_mass_log", "ll_mass_log", "m_log_volume")}
    json.dump(out, open(os.path.join(RES, "r2_01_measure_v1.json"), "w"), indent=1, default=float)
    print("R2-01 v1 done", flush=True)
    return out


V3_CONDS = {"ref_a": dict(grid=(0.6, 0.6, 0.6), noise=0.05, psf="gauss", blur=0.3, k=0),
            "ref_b": dict(grid=(0.6, 0.6, 0.6), noise=0.05, psf="gauss", blur=0.3, k=1),
            "gibbs": dict(grid=(0.6, 0.6, 0.6), noise=0.05, psf="gibbs", blur=0.0, k=2),
            "slice2": dict(grid=(0.6, 0.6, 1.8), noise=0.05, psf="gauss", blur=0.3, k=3),
            "slice3": dict(grid=(0.9, 0.9, 2.7), noise=0.05, psf="gauss", blur=0.3, k=4),
            "snr_lo": dict(grid=(0.6, 0.6, 0.6), noise=0.12, psf="gauss", blur=0.3, k=5),
            "ghost": dict(grid=(0.6, 0.6, 0.6), noise=0.05, psf="gauss", blur=0.3, ghost=0.2, k=6)}


def _v3_item(args):
    cls, item = args; rows = []
    for cname, a in V3_CONDS.items():
        rng = np.random.default_rng(item)
        base, s, th, A = anatomy(rng); m, depth, y, p = lesion(rng, cls, s, th, A)
        img = base * (1 - np.clip(depth, 0, .97) * m)
        im, sp = acquire(np.random.default_rng(item * 31 + a["k"]), img, a["grid"], a["noise"], a["psf"], a["blur"], a.get("ghost", 0))
        sd = surface_on_grid(s, a["grid"])
        r = all_features(im, sp, sd, True, item)
        F2, S2, _ = r2_features(im, sp, sd)        # also on undetected patches (H4)
        row = dict(cls=cls, item=item, cond=cname, det=r is not None, th_range=float(th.max() - th.min()))
        if r: row.update(r[0])
        row.update({f"any_{k}": v for k, v in F2.items()})
        rows.append(row)
    return rows


def run_v3(n=24):
    classes = ["css", "vessel_beaded", "microbleed_cluster", "gibbs_band", "fundus_dark", "noise"]
    jobs = [(c, 1_300_000 + 1000 * i + k) for i, c in enumerate(classes) for k in range(n)]
    with Pool(os.cpu_count()) as p:
        df = pd.DataFrame([r for rs in p.map(_v3_item, jobs, chunksize=1) for r in rs])
    df.to_csv(os.path.join(RES, "r2_02_measure_v3.csv"), index=False)
    out = verdicts(df, FEATS, {})
    # H4: spurious deficit in lesion-free anatomy (class 'noise') - global vs local laminar, and Wiener mass
    nz = df[(df.cls == "noise") & (df.cond == "ref_a")]
    out["H4_lesion_free"] = dict(n=int(len(nz)), rev0_detected_frac=float(nz.det.mean()),
                                 wr_mass_median=float(nz.any_wr_mass_log.median()), ll_mass_median=float(nz.any_ll_mass_log.median()),
                                 css_wr_mass_median=float(df[(df.cls == "css") & (df.cond == "ref_a")].any_wr_mass_log.median()),
                                 corr_wr_mass_vs_thickness_range=float(nz[["any_wr_mass_log", "th_range"]].corr().iloc[0, 1]),
                                 corr_ll_mass_vs_thickness_range=float(nz[["any_ll_mass_log", "th_range"]].corr().iloc[0, 1]))
    json.dump(out, open(os.path.join(RES, "r2_02_measure_v3.json"), "w"), indent=1, default=float)
    print("R2-02 v3 done", flush=True)
    return out


PRIM_GRIDS = [(0.5, 0.5, 1.0), (1.0, 1.0, 1.0), (0.5, 0.5, 2.0), (1.0, 1.0, 2.0), (1.0, 1.0, 3.0), (0.5, 0.5, 1.5)]


def _prim(item):
    rng = np.random.default_rng(item)
    cls = ["css", "vessel_surface", "vessel_deep", "microbleed", "partial_volume", "artifact"][rng.integers(6)]  # geometry only
    rows = []
    acqs = [("ref", (1, 1, 1), 0.2, 0.05)] + [("obs%d" % j, PRIM_GRIDS[rng.integers(len(PRIM_GRIDS))], float(rng.uniform(0, 1.2)),
                                                float(rng.uniform(0.015, 0.16))) for j in range(3)]
    for tag, sp, blur, noise in acqs:
        sc = Scanner(spacing=sp, gain=float(rng.uniform(0.6, 1.6)), noise=noise, blur_mm=blur, bias=0.05, ripple=0.0)
        img, spp, sd, _ = render(np.random.default_rng(item), cls, sc, 0.0, noise_rng=np.random.default_rng(item * 7 + len(rows)))
        r = all_features(img, spp, sd, True, item)
        rows.append(dict(item=item, tag=tag, det=r is not None, **(r[0] if r else {})))   # NOTE: no class label stored
    return rows


def run_prims(n=360):
    with Pool(os.cpu_count()) as p:
        df = pd.DataFrame([r for rs in p.map(_prim, range(1_400_000, 1_400_000 + n), chunksize=2) for r in rs])
    df.to_csv(os.path.join(RES, "r2_prims.csv"), index=False)
    print("primitives done", flush=True)


if __name__ == "__main__":
    import sys
    for s in (sys.argv[1:] or ["v1", "v3", "prims"]):
        {"v1": run_v1, "v3": run_v3, "prims": run_prims}[s]()
