"""Revision-2 dataset build (resumable: a dataset whose CSV + provenance exist is skipped).

Every candidate: rev-0 + rev-1 + rev-2 features, acquisition descriptors, per-candidate uncertainty u_* (K=3).
Population = rev-0 detector stand-in (as rev 0 / rev 1).  v1 / v2 plans reuse their earlier seeds.
"""
from __future__ import annotations
import hashlib, json, os, sys, time
import numpy as np, pandas as pd
from multiprocessing import Pool
from ..synthetic_data.generator import render, Scanner, make_patients
from ..synthetic_data.build import DATASETS
from ..feature_engineering.features import estimated_surface
from ..revision_1.generator_v2 import render_v2, plans_v2
from .generator_v3 import render_v3, exam_plans, sampler_standard, sampler_fixed
from .features_r2 import all_features, uncertainty

OUT = os.path.join(os.path.dirname(__file__), "results", "data")
K_UNC = 3


def _cand(base, img, sp, surf, qc_ok, seed):
    r = all_features(img, sp, surf, qc_ok, seed)
    if r is None:
        return dict(base, detected=False)
    F, S = r
    return dict(base, detected=True, **F, **S, **uncertainty(img, sp, surf, qc_ok, F, K=K_UNC, seed=seed))


def _v1(plan):
    rng = np.random.default_rng(plan["seed"]); sc = Scanner(**plan["scanner"]); rows = []
    for j, cls in enumerate(plan["classes"]):
        img, sp, sd, truth = render(rng, cls, sc, plan["patient_shift"])
        surf = None if plan["seg_fail"] else estimated_surface(sd, rng, plan["surf_err"])
        base = dict(pid=plan["pid"], cid=f"{plan['pid']}-{j:02d}", cls=cls, y=truth.y, gen="v1", cond=sc.name,
                    sp_x=sp[0], sp_z=sp[2], noise=sc.noise, blur=sc.blur_mm, seg_fail=plan["seg_fail"], exam_z=-1,
                    loc_x=np.nan, loc_y=np.nan, loc_z=np.nan)
        rows.append(_cand(base, img, sp, surf, not plan["seg_fail"], plan["seed"] + j))
    return rows


def _v2(plan):
    rng = np.random.default_rng(plan["seed"]); rows = []
    for j, cls in enumerate(plan["classes"]):
        img, sp, sd, tr = render_v2(rng, cls, plan["grid"], plan["noise"], plan["blur"], plan["gain"], plan["bias"])
        surf = None if plan["seg_fail"] else estimated_surface(sd, rng, plan["surf_err"])
        base = dict(pid=plan["pid"], cid=f"{plan['pid']}-{j:02d}", cls=cls, y=tr["y"], gen="v2", cond=str(plan["grid"]),
                    sp_x=sp[0], sp_z=sp[2], noise=plan["noise"], blur=plan["blur"], seg_fail=plan["seg_fail"], exam_z=-1,
                    loc_x=np.nan, loc_y=np.nan, loc_z=np.nan)
        rows.append(_cand(base, img, sp, surf, not plan["seg_fail"], plan["seed"] + j))
    return rows


def _v3(plan):
    rng = np.random.default_rng(plan["seed"]); rows = []; a = plan["acq"]
    for j, (cls, loc) in enumerate(plan["cands"]):
        img, sp, sd, tr = render_v3(rng, cls, a)
        surf = None if plan["seg_fail"] else estimated_surface(sd, rng, plan["surf_err"])
        base = dict(pid=plan["pid"], cid=f"{plan['pid']}-{j:02d}", cls=cls, y=tr["y"], gen="v3", cond=plan.get("cond", "standard"),
                    sp_x=sp[0], sp_z=sp[2], noise=a["noise"], blur=a.get("blur", 0), psf=a.get("psf"), ghost=a.get("ghost", 0),
                    seg_fail=plan["seg_fail"], exam_z=int(plan["z"]), loc_x=loc[0], loc_y=loc[1], loc_z=loc[2])
        rows.append(_cand(base, img, sp, surf, not plan["seg_fail"], plan["seed"] + j))
    if not rows:
        rows.append(dict(pid=plan["pid"], cid=f"{plan['pid']}-none", detected=False, exam_z=int(plan["z"]), gen="v3"))
    return rows


def _run(name, fn, plans, meta):
    path = os.path.join(OUT, f"{name}.csv")
    if os.path.exists(path) and os.path.exists(path.replace(".csv", ".provenance.json")):
        print("skip", name, flush=True); return
    t = time.time(); os.makedirs(OUT, exist_ok=True)
    with Pool(os.cpu_count()) as p:
        rows = [r for rs in p.map(fn, plans, chunksize=1) for r in rs]
    df = pd.DataFrame(rows); df.to_csv(path, index=False)
    prov = dict(name=name, **meta, n_candidates=len(df), n_detected=int(df.detected.sum()), seconds=round(time.time() - t, 1),
                sha256=hashlib.sha256(open(path, "rb").read()).hexdigest(), numpy=np.__version__, K_uncertainty=K_UNC)
    json.dump(prov, open(path.replace(".csv", ".provenance.json"), "w"), indent=1, default=str)
    print(json.dumps(prov, default=str), flush=True)


def v1(name, n, seed, shift=None, mix=None, noise_override=None):
    plans = make_patients(n, seed, shift=shift, mix=mix)
    if noise_override:
        r = np.random.default_rng(seed + 1)
        for p in plans:
            p["scanner"]["noise"] = float(r.uniform(*noise_override)); p["scanner"]["name"] = "high_snr"
    _run(name, _v1, plans, dict(generator="v1", seed=seed, shift=shift))


def v2(name, n, seed, grids=None, noise=(0.03, 0.09)):
    _run(name, _v2, plans_v2(n, seed, grids=grids, noise=noise), dict(generator="v2", seed=seed, grids=str(grids), noise=noise))


def v3(name, n, seed, sampler=sampler_standard, cond="standard", p_pos=0.4):
    plans = exam_plans(n, seed, sampler, p_pos=p_pos)
    for p in plans: p["cond"] = cond
    _run(name, _v3, plans, dict(generator="v3", seed=seed, cond=cond, p_pos=p_pos))


LOWPREV = {"css": .06, "vessel_surface": .24, "vessel_deep": .16, "microbleed": .16, "artifact": .12, "partial_volume": .14, "noise": .12}
# gate-development conditions (used to DEVELOP the gate) and gate-test conditions (different; frozen-gate evaluation)
GATE_DEV = {"g_noise_hi": dict(noise=0.13), "g_slice27": dict(grid=(0.9, 0.9, 2.7)), "g_gibbs": dict(psf="gibbs"),
            "g_ghost": dict(ghost=0.15), "g_blur": dict(blur=1.0)}
GATE_TEST = {"t_noise_slice": dict(noise=0.10, grid=(0.6, 0.6, 1.8)), "t_ghost_gibbs": dict(ghost=0.25, psf="gibbs"),
             "t_blur_gain": dict(blur=0.8, gain=0.4), "t_unseen_fine": dict(grid=(0.3, 0.3, 0.9)),
             "t_snr_vhigh": dict(noise=0.015), "t_combo3": dict(noise=0.11, blur=0.7, grid=(0.9, 0.9, 1.8))}

JOBS = [
    ("v1_dev", lambda: v1("v1_dev", *DATASETS["dev"][:2])),
    ("v1_test", lambda: v1("v1_test", *DATASETS["test"][:2])),
    ("v3_dev", lambda: v3("v3_dev", 200, 701)),
    ("v3_test", lambda: v3("v3_test", 100, 702)),
    ("v2_test", lambda: v2("v2_test", 100, 602)),
    ("v1_lowsnr", lambda: v1("v1_lowsnr", 60, 506, "low_snr")),
    ("v1_thick", lambda: v1("v1_thick", 60, 505, "thick_slices")),
    ("v1_blurred", lambda: v1("v1_blurred", 60, 507, "blurred")),
    ("v1_highsnr", lambda: v1("v1_highsnr", 60, 510, None, noise_override=(0.012, 0.022))),
    ("v1_artifact", lambda: v1("v1_artifact", 60, 508, "artifact_rich")),
    ("v1_lowprev", lambda: v1("v1_lowprev", 60, 509, None, mix=LOWPREV)),
    ("v2_thick", lambda: v2("v2_thick", 60, 603, grids=[(0.8, 0.8, 2.4)])),
    ("v2_lowsnr", lambda: v2("v2_lowsnr", 60, 604, noise=(0.10, 0.16))),
    ("v2_dev", lambda: v2("v2_dev", 220, 601)),
    ("v1_batch2", lambda: v1("v1_batch2", *DATASETS["approval_batch2"][:2])),
    ("v1_approval", lambda: v1("v1_approval", *DATASETS["approval_eval"][:2])),
] + [(k, (lambda k=k, kw=kw, i=i: v3(k, 24, 710 + i, sampler_fixed(**kw), cond=k))) for i, (k, kw) in enumerate(GATE_DEV.items())] \
  + [(k, (lambda k=k, kw=kw, i=i: v3(k, 24, 730 + i, sampler_fixed(**kw), cond=k))) for i, (k, kw) in enumerate(GATE_TEST.items())] \
  + [("t_lowprev_exams", lambda: v3("t_lowprev_exams", 40, 750, cond="t_lowprev_exams", p_pos=0.1))]

if __name__ == "__main__":
    want = sys.argv[1:]
    for name, job in JOBS:
        if not want or name in want:
            job()
