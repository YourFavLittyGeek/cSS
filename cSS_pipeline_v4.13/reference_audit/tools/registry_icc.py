"""registry_icc.py - P1 WP6 reproducibility runner for the NOX measurement registry v1 (uengine/percival/registry_measurements.py).

On CLONES of development exams (inputs copied with APFS clones into --workdir, outside the project; the live review/ and work/
are fingerprinted before and after): for production-shown objects (review/<ID>_candidates.nii.gz, up to --per-study by cand_id),
every perturbable measurement is computed under 11 conditions:
  baseline; registration +-1 mm along x, y, z (pial distance, labels, brain mask and vessel map moved together - they come from the
  same registration; shift = round(1 mm / voxel) voxels); noise (Gaussian, SD = 0.5 x the robust SD of the object's 2-5 mm shell,
  two seeds); segmentation threshold +-0.25 z (the object re-segmented around the detector mask at tau0 +- 0.25, tau0 = P10 of the
  shell-normalised darkness over the mask - see resegment()). A uniform image shift was tried first and is a no-op for every
  shell-relative measurement, so it is not used. Label-derived references (mid-sagittal x, cerebrum height range) move with the
  registration shift.
ICC(2,1) per measurement over objects x conditions (complete rows), 95 % CI from a study-clustered bootstrap (1000, seed 20261203).
No labels, no outcome, no training, no selection by discrimination. Duplicates resolved by the higher ICC.

Usage: python reference_audit/tools/registry_icc.py --base ~/Percival_project --workdir DIR --out FILE [--studies A,B] [--per-study 25]
"""
import argparse
import glob
import json
import os
import shutil
import subprocess
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
for p in (os.path.join(ROOT, "unified_engine"), os.path.join(ROOT, "unified_score"), HERE):
    sys.path.insert(0, p)
from uengine.percival import registry_measurements as RM  # noqa: E402
import clone_reconcile as CRC  # noqa: E402

TOOL = "registry_icc/1.0"
N_BOOT, SEED = 1000, 20261203
MARGIN_MM = 20.0


def clone(base, sid, dest):
    n = 0
    for rel in (f"data/{sid}_swi.nii", f"data/{sid}_swi.nii.gz", f"work/{sid}_pial_sd.nii.gz", f"work/{sid}_vessels.nii.gz", f"work/{sid}_raw.nii.gz",
                f"work/{sid}_seg_swispace.nii.gz", f"work/{sid}_brainmask.nii.gz", f"review/{sid}_candidates.nii.gz", f"review/{sid}_qc.json"):
        p = os.path.join(base, rel)
        if os.path.isfile(p):
            d = os.path.join(dest, rel); os.makedirs(os.path.dirname(d), exist_ok=True)
            if subprocess.run(["cp", "-c", p, d], capture_output=True).returncode:
                shutil.copy2(p, d)
            n += 1
    return n


def load(d, sid):
    import nibabel as nib
    sp = next((p for p in (f"{d}/data/{sid}_swi.nii", f"{d}/data/{sid}_swi.nii.gz") if os.path.exists(p)), None)
    if sp is None or not os.path.exists(f"{d}/review/{sid}_candidates.nii.gz"):
        return None
    swi = nib.load(sp); img = swi.get_fdata(dtype=np.float32)
    g = lambda rel, f=lambda a: a: (f(np.asarray(nib.load(f"{d}/{rel}").dataobj)) if os.path.exists(f"{d}/{rel}") else None)  # noqa: E731
    S = dict(sid=sid, img=img, aff=swi.affine, vox=np.array(swi.header.get_zooms()[:3], float), brain=img != 0,
             lab=g(f"review/{sid}_candidates.nii.gz", lambda a: a.astype(np.int32)),
             psd=g(f"work/{sid}_pial_sd.nii.gz", lambda a: a.astype(np.float32)), ves=g(f"work/{sid}_vessels.nii.gz", lambda a: a > 0),
             seg=g(f"work/{sid}_seg_swispace.nii.gz", lambda a: a.astype(np.int32)))
    raw = g(f"work/{sid}_raw.nii.gz", lambda a: a.astype(np.float32))
    S["raw"] = None
    if raw is not None and raw.shape == img.shape:
        m = S["brain"]
        if m.any() and np.corrcoef(raw[m][::50], img[m][::50])[0, 1] > 0.95:
            S["raw"] = raw
    cer = (S["seg"] >= 1000) | np.isin(S["seg"], [2, 41]) if S["seg"] is not None else S["brain"]
    P = np.argwhere(cer[::4, ::4, ::4]) * 4
    W = (swi.affine[:3, :3] @ P.T).T + swi.affine[:3, 3] if len(P) else None
    S["z_lo"], S["z_hi"] = (float(W[:, 2].min()), float(W[:, 2].max())) if W is not None else (None, None)
    B = np.argwhere(S["brain"][::4, ::4, ::4]) * 4
    S["mid_x"] = float(np.median(((swi.affine[:3, :3] @ B.T).T + swi.affine[:3, 3])[:, 0])) if len(B) else None
    try:
        qc = json.load(open(f"{d}/review/{sid}_qc.json"))
    except Exception:
        qc = {}
    S["reg"] = "ok" if qc.get("registration_ok") is True else "unverified"
    return S


def crop(S, cid):
    m = S["lab"] == cid; P = np.argwhere(m)
    mg = np.ceil(MARGIN_MM / S["vox"]).astype(int)
    lo = np.maximum(P.min(0) - mg, 0); hi = np.minimum(P.max(0) + mg + 1, m.shape); sl = tuple(slice(a, b) for a, b in zip(lo, hi))
    g = lambda a: None if a is None else a[sl]  # noqa: E731
    edge = np.zeros(m[sl].shape, bool); edge[[0, -1]] = edge[:, [0, -1]] = edge[:, :, [0, -1]] = True
    A = S["aff"].copy(); A[:3, 3] = S["aff"][:3, :3] @ lo + S["aff"][:3, 3]
    return dict(cand=m[sl], img=S["img"][sl], raw=g(S["raw"]), ves=g(S["ves"]), psd=g(S["psd"]), brain=S["brain"][sl], seg=g(S["seg"]),
                vox=S["vox"], aff=A, z_lo=S["z_lo"], z_hi=S["z_hi"], mid_x=S["mid_x"], edge=edge, reg=S["reg"])


def _shift(a, k, ax):
    """move a map by k voxels along ax (uscore/perturb.py convention): labels / masks nearest-neighbour, distance maps linear"""
    from scipy import ndimage as ndi
    if a is None: return None
    s = [0, 0, 0]; s[ax] = k
    if a.dtype == bool: return ndi.shift(a.astype(np.uint8), s, order=0, mode="constant", cval=0) > 0
    if a.dtype.kind in "iu": return ndi.shift(a, s, order=0, mode="nearest")
    return ndi.shift(a, s, order=1, mode="nearest")


def conditions(C):
    mu, sd = RM._bg(C)
    sd = sd or 1.0
    yield "baseline", C
    for ax in range(3):
        k = max(1, int(round(1.0 / C["vox"][ax])))
        for sgn in (-1, 1):
            D = dict(C); D.pop("_F", None)
            for key in ("psd", "seg", "brain", "ves"):
                D[key] = _shift(C[key], sgn * k, ax)
            dv = np.zeros(3); dv[ax] = sgn * k; dw = C["aff"][:3, :3] @ dv        # label-derived references move with the labels
            if C.get("mid_x") is not None: D["mid_x"] = C["mid_x"] + dw[0]
            if C.get("z_lo") is not None: D["z_lo"], D["z_hi"] = C["z_lo"] + dw[2], C["z_hi"] + dw[2]
            yield f"registration_{'xyz'[ax]}{sgn * k:+d}vox", D
    for seed in (1, 2):
        rng = np.random.default_rng(SEED + seed)
        D = dict(C); D.pop("_F", None)
        D["img"] = np.where(C["brain"], C["img"] + rng.normal(0, 0.5 * sd, C["img"].shape).astype(np.float32), C["img"])
        yield f"noise_0.5sd_seed{seed}", D
    for t in (0.25, -0.25):
        D = dict(C); D.pop("_F", None)
        D["cand"] = resegment(C, t)
        yield f"threshold_{t:+.2f}z", D


def resegment(C, t):
    """segmentation-threshold perturbation: the object is re-segmented around the detector mask at tau0 + t, tau0 = P10 of the
    shell-normalised darkness c = (mu_shell - I) / SD_shell over the detector mask (t > 0 shrinks, t < 0 grows); voxels within two
    dilations of the mask, components touching the mask; an empty result keeps the mask"""
    from scipy import ndimage as ndi
    c = RM._c(C)
    if c is None: return C["cand"]
    tau = float(np.percentile(c[C["cand"]], 10)) + t
    zone = ndi.binary_dilation(C["cand"], RM.S26, iterations=2) & C["brain"]
    M = zone & (c >= tau)
    lab, n = ndi.label(M, RM.S26)
    keep = set(np.unique(lab[C["cand"]]).tolist()) - {0}
    out = np.isin(lab, list(keep)) if keep else np.zeros_like(M)
    return out if out.sum() >= 3 else C["cand"]


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default=os.path.expanduser("~/Percival_project")); ap.add_argument("--workdir", required=True)
    ap.add_argument("--out", required=True); ap.add_argument("--studies", default=""); ap.add_argument("--per-study", type=int, default=25)
    ap.add_argument("--max-studies", type=int, default=24)
    a = ap.parse_args(argv)
    B = os.path.abspath(os.path.expanduser(a.base)); W = os.path.abspath(os.path.expanduser(a.workdir))
    if W.startswith(B + os.sep) or os.path.abspath(a.out).startswith(B + os.sep):
        sys.exit("refusing: workdir / out inside the project")
    ids = a.studies.split(",") if a.studies else sorted(os.path.basename(p)[:-len("_candidates.nii.gz")] for p in glob.glob(os.path.join(B, "review", "*_candidates.nii.gz")))
    ids = [s for s in ids if os.path.exists(os.path.join(B, "data", f"{s}_swi.nii")) or os.path.exists(os.path.join(B, "data", f"{s}_swi.nii.gz"))][:a.max_studies]
    os.makedirs(W, exist_ok=True)
    before = CRC.fingerprint(B)
    ms = [m for m in RM.MEASUREMENTS if m["fn"] is not None]
    data = {m["id"]: [] for m in ms}          # per measurement: list of (study, [values per condition])
    cond_names = None; n_obj = 0; per_study = {}
    for s in ids:
        d = os.path.join(W, s); clone(B, s, d)
        S = load(d, s)
        if S is None:
            per_study[s] = "blocked: inputs missing"; shutil.rmtree(d, ignore_errors=True); continue
        cids = sorted(int(c) for c in np.unique(S["lab"]) if c > 0)[:a.per_study]
        for cid in cids:
            C = crop(S, cid)
            vals = []; names = []
            for nm, D in conditions(C):
                vals.append(RM.compute(D)); names.append(nm)
            cond_names = cond_names or names
            for m in ms:
                data[m["id"]].append((s, [v.get(m["id"]) for v in vals]))
            n_obj += 1
        per_study[s] = f"{len(cids)} objects"
        shutil.rmtree(d, ignore_errors=True)
        print(s, per_study[s], flush=True)
    after = CRC.fingerprint(B)
    changed = sorted(k for k in set(before) | set(after) if before.get(k) != after.get(k))
    res = {}
    rng = np.random.default_rng(SEED)
    for m in ms:
        rows = [(s, v) for s, v in data[m["id"]] if all(x is not None for x in v)]
        Y = np.array([v for _, v in rows], float) if rows else np.zeros((0, 0))
        icc = RM.icc_2_1(Y) if len(rows) >= 3 else None
        ci = None
        if icc is not None:
            st = sorted({s for s, _ in rows}); by = {x: [i for i, (s, _) in enumerate(rows) if s == x] for x in st}; bs = []
            for _ in range(N_BOOT):
                pick = rng.choice(st, len(st)); idx = [i for p in pick for i in by[p]]
                v = RM.icc_2_1(Y[idx])
                if v is not None and np.isfinite(v): bs.append(v)
            ci = [round(float(np.percentile(bs, 2.5)), 3), round(float(np.percentile(bs, 97.5)), 3)] if bs else None
        per_cond = None
        if len(rows):
            base = Y[:, 0]; sdb = float(np.std(base)) or 1.0
            per_cond = {nm: round(float(np.median(np.abs(Y[:, j] - base)) / sdb), 3) for j, nm in enumerate(cond_names) if j}
        res[m["id"]] = dict(icc_2_1=None if icc is None else round(icc, 3), ci95=ci, n_objects=len(rows), n_studies=len({s for s, _ in rows}),
                            n_incomplete=len(data[m["id"]]) - len(rows), median_abs_change_over_sd_by_condition=per_cond,
                            unit=m["unit"], category=m["category"], label=m.get("label") or None)
    reps = RM.choose_representatives({k: v["icc_2_1"] for k, v in res.items()})
    out = dict(tool=TOOL, registry=RM.REGISTRY_VERSION, run_at=time.strftime("%Y-%m-%d %H:%M:%S"), studies=per_study, n_objects=n_obj,
               conditions=cond_names, icc="ICC(2,1) two-way random, absolute agreement, single measurement (Shrout & Fleiss); objects x conditions",
               ci="study-clustered bootstrap, 1000, seed 20261203, percentile 95 %", measurements=res, duplicates=reps,
               not_perturbable=[m["id"] for m in RM.MEASUREMENTS if m["fn"] is None],
               data_status="development exams, production-shown objects, no labels used; no training, no outcome-based selection",
               live_fingerprint=dict(files=len(before), changed=len(changed)))
    if changed:
        print("LIVE FILES CHANGED - nothing written"); return 6
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    with open(a.out, "w") as f:
        json.dump(out, f, indent=1)
    print(json.dumps({k: (v["icc_2_1"], v["ci95"], v["n_objects"]) for k, v in res.items()}, indent=0))
    print(json.dumps(reps, indent=0))
    return 0


if __name__ == "__main__":
    sys.exit(main())
