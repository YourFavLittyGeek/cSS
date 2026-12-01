"""TAL-R3 measurement validation (runs BEFORE modelling; its verdicts fix the admissible feature set).

Phantoms with known geometry are rendered with the SAME geometry seed under varied acquisition:
  repeat noise (test-retest), voxel grids, extra blur, SNR, and the angle between slice axis and surface normal.
Pre-registered admission rule (Koo & Li 2016 ICC bands):
  KEEP      test-retest ICC >= 0.90  and  cross-resolution ICC (1 mm iso vs 1x1x3) >= 0.75
  RESTRICT  test-retest >= 0.90 and cross-resolution ICC (1 mm iso vs 0.5x0.5x2) >= 0.75 only (<= 2 mm slices)
  EXCLUDE   otherwise
"""
from __future__ import annotations
import json, os
import numpy as np, pandas as pd
from multiprocessing import Pool
from ..synthetic_data.generator import render, Scanner
from ..feature_engineering.features import extract, ALL as R0_ALL
from .features_r1 import deficit_features, R1_ALL

RES = os.path.join(os.path.dirname(__file__), "results")
CONDS = {  # name: (spacing, blur, noise, noise-seed offset)
    "ref_a": ((1.0, 1.0, 1.0), 0.2, 0.05, 0), "ref_b": ((1.0, 1.0, 1.0), 0.2, 0.05, 1),
    "fine": ((0.5, 0.5, 1.0), 0.2, 0.05, 2), "slice2": ((0.5, 0.5, 2.0), 0.2, 0.05, 3),
    "slice3": ((1.0, 1.0, 3.0), 0.2, 0.05, 4), "blur1": ((1.0, 1.0, 1.0), 1.0, 0.05, 5),
    "snr_hi": ((1.0, 1.0, 1.0), 0.2, 0.015, 6), "snr_lo": ((1.0, 1.0, 1.0), 0.2, 0.12, 7),
}


def _one(args):
    cls, item = args
    rows = []
    for cname, (sp, blur, noise, k) in CONDS.items():
        sc = Scanner(spacing=sp, gain=1.0, noise=noise, blur_mm=blur, bias=0.05, ripple=0.0)
        img, spp, sd, tr = render(np.random.default_rng(item), cls, sc, 0.0,
                                  noise_rng=np.random.default_rng(item * 13 + k))
        # true geometry: angle between slice (z) axis and surface normal is implicit in the random frame; record it
        g = np.array(np.gradient(sd, *spp)); c = tuple(np.array(sd.shape) // 2); n = g[(slice(None),) + c]
        ang = float(np.degrees(np.arccos(abs(n[2]) / (np.linalg.norm(n) + 1e-9))))
        r0 = extract(img, spp, sd); r1 = deficit_features(img, spp, sd, rng=np.random.default_rng(item))
        row = dict(cls=cls, item=item, cond=cname, angle_n_to_z=ang, r0=r0 is not None, r1=r1 is not None,
                   **{f"tr_{a}": b for a, b in tr.params.items() if np.isscalar(b)})
        if r0: row.update(r0[0])
        if r1:
            row.update(r1[0]); row.update({f"st_{a}": b for a, b in r1[1].items()})
            row.update(lam_n=r1[2].get("lam_n"), sigma_edge_est=r1[2].get("sigma_edge"))
        rows.append(row)
    return rows


def icc(a, b):
    x = np.c_[a, b]; x = x[~np.isnan(x).any(1)]
    if len(x) < 8 or np.var(x) == 0:
        return np.nan
    msb = 2 * np.var(x.mean(1), ddof=1); msw = np.mean(np.var(x, axis=1, ddof=1))
    return float((msb - msw) / (msb + msw))


def run(n=36):
    jobs = [(c, 900000 + 1000 * i + k) for i, c in enumerate(["css", "vessel_surface", "vessel_deep", "microbleed", "partial_volume"])
            for k in range(n)]
    with Pool(os.cpu_count()) as p:
        rows = [r for rs in p.map(_one, jobs, chunksize=2) for r in rs]
    df = pd.DataFrame(rows); os.makedirs(RES, exist_ok=True); df.to_csv(os.path.join(RES, "r3_measurement.csv"), index=False)
    feats = [f for f in R0_ALL if not f.startswith("p_emb")] + R1_ALL
    P = {c: g.set_index("item") for c, g in df.groupby("cond")}
    out = {"icc": {}, "verdict": {}}
    for f in feats:
        if f not in df:
            continue
        v = lambda c: P[c][f]
        r = dict(test_retest=icc(v("ref_a"), v("ref_b")), slice2=icc(v("ref_a"), v("slice2")), slice3=icc(v("ref_a"), v("slice3")),
                 fine=icc(v("ref_a"), v("fine")), blur=icc(v("ref_a"), v("blur1")), snr_hi=icc(v("ref_a"), v("snr_hi")),
                 snr_lo=icc(v("ref_a"), v("snr_lo")),
                 unreliable_frac=float(df[f"st_{f}"].isin(["unreliable"]).mean()) if f"st_{f}" in df else 0.0)
        out["icc"][f] = r
        tr_ok = (r["test_retest"] or 0) >= 0.90
        out["verdict"][f] = ("KEEP" if tr_ok and (r["slice3"] or -1) >= 0.75 else
                             "RESTRICT(<=2mm slices)" if tr_ok and (r["slice2"] or -1) >= 0.75 else "EXCLUDE")
    # accuracy against ground truth (cSS phantoms)
    c = df[df.cls == "css"].copy(); c["tr_At"] = c.tr_depth * c.tr_t
    acc = {}
    for cond, g in c.groupby("cond"):
        acc[cond] = dict(
            n=int(len(g)),
            r0_thickness_bias=float((g.m_thickness - g.tr_t).mean()),
            r1_thickness_resolved_frac=float((g.get("st_r_thick_n_mm") == "measured").mean()),
            r1_thickness_bias_when_resolved=float((g.r_thick_n_mm - g.tr_t)[g.get("st_r_thick_n_mm") == "measured"].mean())
            if (g.get("st_r_thick_n_mm") == "measured").any() else None,
            r1_An_vs_true_delta_t_r=float(np.corrcoef(g.r_An_mm.fillna(g.r_An_mm.median()), g.tr_At)[0, 1]),
            r1_An_ratio_median=float(np.nanmedian(g.r_An_mm / g.tr_At)),
            r0_length_r=float(np.corrcoef(g.m_length.fillna(g.m_length.median()), g.tr_L)[0, 1]),
            r1_length_r=float(np.corrcoef(g.r_len_mm.fillna(g.r_len_mm.median()), g.tr_L)[0, 1]),
            r1_length_bias=float((g.r_len_mm - g.tr_L).mean()),
            r1_width_r=float(np.corrcoef(g.r_wid_mm.fillna(g.r_wid_mm.median()), g.tr_W)[0, 1]),
            r1_width_bias=float((g.r_wid_mm - g.tr_W).mean()))
    out["css_accuracy"] = acc
    # DECLARED DEVIATION (added after the first R3 run, before any modelling): ICC measures reliability, not validity.
    # Features with a physical ground truth must also be valid: |mean bias| < 1 mm on cSS phantoms at the reference
    # acquisition, else EXCLUDE(validity).  Applies equally to rev-0 and rev-1 thickness.
    ref = acc["ref_a"]
    validity = {"m_thickness": abs(ref["r0_thickness_bias"]),
                "r_thick_n_mm": abs(ref["r1_thickness_bias_when_resolved"] if ref["r1_thickness_bias_when_resolved"] is not None else 99)}
    for f, b in validity.items():
        if b >= 1.0:
            out["verdict"][f] = f"EXCLUDE(validity: bias {b:.1f} mm)"
    out["validity_check"] = validity
    # leakage test (F-02-3): deep vessels at high SNR -- old planarity vs new normal compactness / mass
    vd = df[df.cls == "vessel_deep"]
    out["leakage_deep_vessel"] = {cond: dict(r0_planarity=float(g.m_log_planarity.median()), r0_log_volume=float(g.m_log_volume.median()),
                                             r1_normal_compact=float(g.r_normal_compact.median()), r1_mass_log=float(g.r_mass_log.median()))
                                  for cond, g in vd.groupby("cond") if cond in ("ref_a", "snr_hi", "snr_lo")}
    # Hessian sign flip vs new cross-section isotropy, by class & condition
    out["sheet_tube_by_cond"] = {cond: g.groupby("cls")[["p_hess_sheet", "r_iso_cross", "r_normal_compact"]].median().round(3).to_dict("index")
                                 for cond, g in df.groupby("cond") if cond in ("ref_a", "slice2", "slice3")}
    # orientation: does A_n accuracy depend on angle between normal and the thick slice axis?
    s3 = c[c.cond == "slice3"]
    out["An_ratio_vs_angle_slice3"] = {f"{lo}-{lo+30}": float(np.nanmedian((s3.r_An_mm / s3.tr_At)[(s3.angle_n_to_z >= lo) & (s3.angle_n_to_z < lo + 30)]))
                                       for lo in (0, 30, 60)}
    out["blur_estimate_check"] = {cond: float(df[df.cond == cond].sigma_edge_est.median()) for cond in CONDS}
    out["detection_rate"] = df.groupby("cond")[["r0", "r1"]].mean().round(3).to_dict("index")
    json.dump(out, open(os.path.join(RES, "r3_measurement.json"), "w"), indent=1, default=float)
    print(json.dumps(out["verdict"], indent=0))
    return out


if __name__ == "__main__":
    run()
