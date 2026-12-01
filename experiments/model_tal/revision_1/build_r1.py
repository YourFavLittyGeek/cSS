"""Build revision-1 datasets: rev-0 features (unchanged code) + revision-1 features, for generator v1 and v2.

Candidate population = candidates found by the rev-0 detector stand-in (comparability with rev 0).  If the rev-1
extractor finds nothing at that location, rev-1 features are 'missing' (status r1_none) - never zero.
v1 datasets reuse the rev-0 seeds, so rev-0 feature columns must reproduce the rev-0 CSVs exactly (checked).
"""
from __future__ import annotations
import hashlib, json, os, sys, time
import numpy as np, pandas as pd
from multiprocessing import Pool
from ..synthetic_data.generator import render, Scanner, make_patients
from ..synthetic_data.build import DATASETS
from ..feature_engineering.features import extract, estimated_surface
from .features_r1 import deficit_features, R1_ALL, R1_ACQ
from .generator_v2 import render_v2, plans_v2, GRIDS

OUT = os.path.join(os.path.dirname(__file__), "results", "data")


def _row(base, img, sp, surf, qc_ok, rng_r1):
    r = extract(img, sp, surf, qc_seg_ok=qc_ok)
    if r is None:
        return dict(base, detected=False)
    F, S, e = r
    row = dict(base, detected=True, touches_edge=e["touches_edge"], **F, **{f"st_{k}": v for k, v in S.items()},
               **{f"prof_{i}": v for i, v in enumerate(e["profile"])})
    r1 = deficit_features(img, sp, surf, qc_seg_ok=qc_ok, rng=rng_r1)
    if r1 is None:
        row.update({k: np.nan for k in R1_ALL + R1_ACQ}); row.update({f"st_{k}": "r1_none" for k in R1_ALL + R1_ACQ})
        row["r1_found"] = False
    else:
        F1, S1, _ = r1
        row.update(F1); row.update({f"st_{k}": v for k, v in S1.items()}); row["r1_found"] = True
    return row


def _patient_v1(plan):
    rng = np.random.default_rng(plan["seed"]); sc = Scanner(**plan["scanner"]); rows = []
    for j, cls in enumerate(plan["classes"]):
        img, sp, sd, truth = render(rng, cls, sc, plan["patient_shift"])
        surf = None if plan["seg_fail"] else estimated_surface(sd, rng, plan["surf_err"])   # same rng order as rev 0
        base = dict(pid=plan["pid"], cid=f"{plan['pid']}-{j:02d}", cls=cls, y=truth.y, scanner=sc.name, gen="v1",
                    sp_x=sp[0], sp_z=sp[2], noise=sc.noise, seg_fail=plan["seg_fail"])
        rows.append(_row(base, img, sp, surf, not plan["seg_fail"], np.random.default_rng(plan["seed"] + j)))
    return rows


def _patient_v2(plan):
    rng = np.random.default_rng(plan["seed"]); rows = []
    for j, cls in enumerate(plan["classes"]):
        img, sp, sd, tr = render_v2(rng, cls, plan["grid"], plan["noise"], plan["blur"], plan["gain"], plan["bias"])
        surf = None if plan["seg_fail"] else estimated_surface(sd, rng, plan["surf_err"])
        base = dict(pid=plan["pid"], cid=f"{plan['pid']}-{j:02d}", cls=cls, y=tr["y"], scanner=str(plan["grid"]), gen="v2",
                    sp_x=sp[0], sp_z=sp[2], noise=plan["noise"], seg_fail=plan["seg_fail"])
        rows.append(_row(base, img, sp, surf, not plan["seg_fail"], np.random.default_rng(plan["seed"] + j)))
    return rows


def _write(name, rows, meta, t):
    df = pd.DataFrame(rows); os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, f"{name}.csv"); df.to_csv(path, index=False)
    prov = dict(name=name, **meta, n_candidates=len(df), n_detected=int(df.detected.sum()),
                n_r1_found=int(df.get("r1_found", pd.Series(dtype=bool)).fillna(False).sum()),
                seconds=round(time.time() - t, 1), sha256=hashlib.sha256(open(path, "rb").read()).hexdigest(),
                numpy=np.__version__)
    json.dump(prov, open(os.path.join(OUT, f"{name}.provenance.json"), "w"), indent=1)
    print(json.dumps(prov), flush=True)


def build_v1(name, n, seed, shift=None, mix=None, noise_override=None):
    plans = make_patients(n, seed, shift=shift, mix=mix)
    if noise_override:
        r = np.random.default_rng(seed + 1)
        for p in plans:
            p["scanner"]["noise"] = float(r.uniform(*noise_override)); p["scanner"]["name"] = "high_snr"
    t = time.time()
    with Pool(os.cpu_count()) as pool:
        rows = [r for rs in pool.map(_patient_v1, plans, chunksize=2) for r in rs]
    _write(name, rows, dict(generator="v1", seed=seed, shift=shift, n_patients=n, noise_override=noise_override), t)


def build_v2(name, n, seed, grids=None, noise=(0.03, 0.09), mix=None):
    plans = plans_v2(n, seed, grids=grids, noise=noise, mix=mix)
    t = time.time()
    with Pool(os.cpu_count()) as pool:
        rows = [r for rs in pool.map(_patient_v2, plans, chunksize=2) for r in rs]
    _write(name, rows, dict(generator="v2", seed=seed, grids=str(grids or GRIDS), n_patients=n, noise=noise), t)


JOBS = {
    # generator v1: identical plans/seeds to rev 0
    "v1_dev": lambda: build_v1("v1_dev", *DATASETS["dev"][:2]),
    "v1_test": lambda: build_v1("v1_test", *DATASETS["test"][:2]),
    "v1_batch2": lambda: build_v1("v1_batch2", *DATASETS["approval_batch2"][:2]),
    "v1_approval": lambda: build_v1("v1_approval", *DATASETS["approval_eval"][:2]),
    "v1_thick": lambda: build_v1("v1_thick", 60, 505, "thick_slices"),
    "v1_lowsnr": lambda: build_v1("v1_lowsnr", 60, 506, "low_snr"),
    "v1_blurred": lambda: build_v1("v1_blurred", 60, 507, "blurred"),
    "v1_artifact": lambda: build_v1("v1_artifact", 60, 508, "artifact_rich"),
    "v1_lowprev": lambda: build_v1("v1_lowprev", 60, 509, None, mix={"css": .06, "vessel_surface": .24, "vessel_deep": .16,
                                   "microbleed": .16, "artifact": .12, "partial_volume": .14, "noise": .12}),
    "v1_highsnr": lambda: build_v1("v1_highsnr", 60, 510, None, noise_override=(0.012, 0.022)),   # new: leakage regime
    # generator v2: independent
    "v2_dev": lambda: build_v2("v2_dev", 220, 601),
    "v2_test": lambda: build_v2("v2_test", 100, 602),
    "v2_thick": lambda: build_v2("v2_thick", 60, 603, grids=[(0.8, 0.8, 2.4)]),
    "v2_lowsnr": lambda: build_v2("v2_lowsnr", 60, 604, noise=(0.10, 0.16)),
}

if __name__ == "__main__":
    for k in (sys.argv[1:] or JOBS):
        JOBS[k]()
