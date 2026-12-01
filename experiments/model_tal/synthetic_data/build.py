"""Build Model TAL synthetic candidate tables (Stage A).  Outputs go to experiments/model_tal/results/data/."""
from __future__ import annotations
import json, hashlib, os, sys, time
import numpy as np
import pandas as pd
from multiprocessing import Pool
from .generator import render, Scanner, make_patients, CLASSES
from ..feature_engineering.features import extract, estimated_surface, ALL, RADII

OUT = os.path.join(os.path.dirname(__file__), "..", "results", "data")


def _patient(plan):
    rng = np.random.default_rng(plan["seed"])
    sc = Scanner(**plan["scanner"])
    rows = []
    for j, cls in enumerate(plan["classes"]):
        img, sp, sd, truth = render(rng, cls, sc, plan["patient_shift"])
        surf = None if plan["seg_fail"] else estimated_surface(sd, rng, plan["surf_err"])
        r = extract(img, sp, surf, qc_seg_ok=not plan["seg_fail"])
        base = dict(pid=plan["pid"], cid=f"{plan['pid']}-{j:02d}", cls=cls, y=truth.y, scanner=sc.name,
                    sp_x=sp[0], sp_z=sp[2], noise=sc.noise, seg_fail=plan["seg_fail"])
        if r is None:
            rows.append(dict(base, detected=False)); continue
        F, S, e = r
        row = dict(base, detected=True, touches_edge=e["touches_edge"])
        row.update(F)
        row.update({f"st_{k}": v for k, v in S.items()})
        row.update({f"prof_{i}": v for i, v in enumerate(e["profile"])})
        rows.append(row)
    return rows


def build(name, n_patients, seed, shift=None, mix=None, procs=None):
    plans = make_patients(n_patients, seed, shift=shift, mix=mix)
    t = time.time()
    with Pool(procs or os.cpu_count()) as p:
        rows = [r for rs in p.map(_patient, plans, chunksize=4) for r in rs]
    df = pd.DataFrame(rows)
    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, f"{name}.csv")
    df.to_csv(path, index=False)
    prov = dict(name=name, n_patients=n_patients, seed=seed, shift=shift, n_candidates=len(df),
                n_detected=int(df.detected.sum()), seconds=round(time.time() - t, 1),
                sha256=hashlib.sha256(open(path, "rb").read()).hexdigest(),
                generator="model_tal.synthetic_data.generator", ground_truth="by construction (synthetic)",
                numpy=np.__version__)
    json.dump(prov, open(os.path.join(OUT, f"{name}.provenance.json"), "w"), indent=1)
    print(json.dumps(prov))
    return df


DATASETS = {   # name: (patients, seed, shift)
    "dev": (300, 101, None),
    "test": (100, 202, None),          # independent, untouched until models are frozen
    "approval_batch2": (150, 303, None),  # adaptive-learning: new verified batch
    "approval_eval": (100, 404, None),    # champion-challenger evaluation set (not the test set)
    "shift_thick_slices": (60, 505, "thick_slices"),
    "shift_low_snr": (60, 506, "low_snr"),
    "shift_blurred": (60, 507, "blurred"),
    "shift_artifact_rich": (60, 508, "artifact_rich"),
}

if __name__ == "__main__":
    for k in (sys.argv[1:] or DATASETS):
        build(k, *DATASETS[k])
    # prevalence shift: same scanners, cSS rarer
    if not sys.argv[1:]:
        build("shift_low_prevalence", 60, 509, None, mix={"css": .06, "vessel_surface": .24, "vessel_deep": .16,
              "microbleed": .16, "artifact": .12, "partial_volume": .14, "noise": .12})
