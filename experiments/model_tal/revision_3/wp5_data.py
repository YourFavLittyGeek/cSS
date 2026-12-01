"""WP3b + dataset v4b (plan Addendum B). Resumable: one JSON line per (split, seed, acquisition).

Run:  cd experiments && python3 -m model_tal.revision_3.wp5_data [r1|data]
"""
from __future__ import annotations
import json, os, sys, time
from multiprocessing import Pool
import numpy as np
from scipy.optimize import least_squares
from . import forward_chi as F
from . import wp3_estimators as W
from .wp3_estimators import X, Y, Z, s, slab, frame, grf, field, signal, TISSUE, _resid, Anat

RES = W.RES
ACQ = {"A_ref": ((1.0, 1.0, 1.0), 20), "A_aniso": ((0.6, 0.6, 1.8), 20), "A_2mm": ((2.0, 2.0, 2.0), 20), "A_lowsnr": ((1.0, 1.0, 1.0), 10)}
CLASSES = ["css", "vein", "microbleed", "free"]
_xs, _ys, _zs = X / 9, Y / 9, Z / 9
QUAD = [_xs * _xs, _ys * _ys, _zs * _zs, _xs * _ys, _xs * _zs, _ys * _zs]


def make_case(seed, cls, acq):
    """Anatomy from `seed` (independent of acquisition); noise from a separate stream."""
    vox, snr = ACQ[acq]
    rng = np.random.default_rng(seed)
    theta = float(rng.uniform(0, 90)); dn, du, dv = frame(theta)
    hf = grf(rng, 1.5, 4.0); h = hf(du, dv)
    th = 2.75 + 1.25 * np.tanh(grf(rng, 1.0, 5.0)(du, dv))
    d = dn - h
    csf = s(d); wm = s(-(d + th)); gm = 1 - csf - wm
    chi = TISSUE["csf"]["chi"] * csf + TISSUE["wm"]["chi"] * wm
    m0 = sum(TISSUE[c]["m0"] * w for c, w in (("csf", csf), ("gm", gm), ("wm", wm)))
    r2 = sum(TISSUE[c]["r2"] * w for c, w in (("csf", csf), ("gm", gm), ("wm", wm)))
    h0 = float(hf(np.array(0.0), np.array(0.0)))
    truth = dict(seed=seed, cls=cls, acq=acq, theta=theta, th_range=float(th.max() - th.min()), m=0.0)
    les = rng.uniform(size=8)                                    # always drawn: keeps the stream aligned across classes
    if cls == "css":
        dchi = 0.3 + 0.5 * les[0]; t0 = 0.4 + 0.8 * les[1]; L = 5 + 5 * les[2]; Wd = 2 + 2 * les[3]
        t_u = t0 * (1 + 0.3 * np.sin(2 * np.pi * du / L))
        chi = chi + dchi * s(-d) * s(d + t_u) * slab(du, L / 2) * slab(dv, Wd / 2)
        truth.update(dchi=dchi, t=t0, L=L, W=Wd, m=dchi * t0)
    elif cls == "microbleed":
        r = 0.5 + les[4]; dchi = 0.5 + 0.5 * les[5]
        rr = np.sqrt((dn - (h0 - r - 0.2)) ** 2 + du ** 2 + dv ** 2)
        chi = chi + dchi * s(r - rr); truth.update(r=r, dchi=dchi)
    vein = cls == "vein" or (cls != "vein" and les[6] < 0.5)
    if vein:
        uc = (1 if les[7] < 0.5 else -1) * (3 + 2 * rng.uniform()); nc = float(hf(np.array(uc), np.array(0.0))) + 0.5
        if cls == "vein":                                        # vein-only mimic: vein passes near the candidate centre
            uc = 0.5 * np.sign(uc); nc = h0 + 0.5
        chi = chi + 0.3 * s(0.4 - np.sqrt((dn - nc) ** 2 + (du - uc) ** 2))
    truth["vein"] = bool(vein)
    terms = [_xs * _xs, _ys * _ys, _zs * _zs, _xs * _ys, _xs * _zs, _ys * _zs, _xs ** 3, _ys ** 3, _zs ** 3, _xs * _ys * _zs]
    bg = sum(rng.normal() * t for t in terms); bg = bg * 0.01 / bg.std()
    seg_err = grf(rng, 0.2, 4.0)(du, dv)
    mu = F.acquire(signal(field(chi) + bg, m0, r2), vox)
    nr = np.random.default_rng([seed, list(ACQ).index(acq)]); sg = 1 / snr
    y = mu + nr.normal(0, sg / np.sqrt(2), mu.shape) + 1j * nr.normal(0, sg / np.sqrt(2), mu.shape)
    return y, truth, dict(theta=theta, d_seg=dn - (h + seg_err), th=th, du=du, dv=dv, h0=h0, vox=vox, snr=snr)


class Anat2(Anat):
    """E_anat + six quadratic background terms; acquisition-aware voxel and noise."""
    names = Anat.names + ["q%d" % i for i in range(6)]
    x0 = Anat.x0 + [0.0] * 6
    lo = Anat.lo + [-0.05] * 6
    hi = Anat.hi + [0.05] * 6

    def __init__(self, info):
        super().__init__(info); self.vox = info.get("vox", (1, 1, 1))

    def fld(self, p):
        dchi, t, L, Wd, u0, v0, cc, cw = p[:8]; gx, gy, gz = p[14:17]
        return (dchi * self.lesion_field(t, L, Wd, u0, v0) + cc * self.f_csf + cw * self.f_wm + gx * X + gy * Y + gz * Z
                + sum(q * b for q, b in zip(p[17:], QUAD)))

    def mu(self, p):
        m0c, m0g, m0w, r2c, r2g, r2w = p[8:14]
        m0 = m0c * self.csf + m0g * self.gm + m0w * self.wm; r2 = r2c * self.csf + r2g * self.gm + r2w * self.wm
        return F.acquire(signal(self.fld(p), m0, r2), self.vox)


def _fit(est, y, snr, x0, lo, hi, fun_idx=None, nfev=40):
    full0 = np.array(est.x0, float)
    def mu_of(q):
        p = full0.copy(); p[fun_idx] = q; return est.mu(p)
    r = least_squares(lambda q: _resid(mu_of(q), y) * snr / W.SNR, x0, bounds=(lo, hi), x_scale="jac", diff_step=1e-3, max_nfev=nfev)
    p = full0.copy(); p[fun_idx] = r.x
    return p, float(r.cost)


def fit_case(y, info, seed):
    est = Anat2(info); n = len(est.names); snr = info["snr"]
    lo, hi = np.array(est.lo), np.array(est.hi)
    rng = np.random.default_rng(seed + 99); x0 = np.array(est.x0, float); x0[4:6] = rng.uniform(-0.5, 0.5, 2)
    allidx = np.arange(n)
    p, cost = _fit(est, y, snr, np.clip(x0, lo, hi), lo, hi, allidx)
    nuis = np.arange(6, n)                                       # null model: dchi = 0 (geometry irrelevant)
    est.x0 = list(np.r_[0.0, x0[1:]])
    _, cost0 = _fit(est, y, snr, np.clip(x0[nuis], lo[nuis], hi[nuis]), lo[nuis], hi[nuis], nuis)
    est.x0 = Anat2.x0
    P = dict(zip(est.names, map(float, p))); nres = 2 * y.size
    return dict(m_hat=P["dchi"] * P["t"], t_hat=P["t"], L_hat=P["L"], W_hat=P["W"], dchi_hat=P["dchi"],
                dcost=float((cost0 - cost) / nres), cost=cost, cost0=cost0)


def mag_features(y, info, seed):
    from ..revision_2.features_r2 import all_features
    img = np.abs(y[2]); sd = F.acquire(info["d_seg"][None].astype(complex), info["vox"])[0].real
    r = all_features(img, info["vox"], sd, True, seed)
    return {} if r is None else {**{f"mag_{k}": v for k, v in r[0].items()}, **{f"magst_{k}": v for k, v in r[1].items()}}


def job(args):
    split, seed, cls, acq = args
    y, truth, info = make_case(seed, cls, acq)
    row = dict(split=split, **truth, y=int(cls == "css"))
    row.update(fit_case(y, info, seed)); row.update(mag_features(y, info, seed))
    return row


def job_r1(seed):
    y, truth, info = W.make_case(seed, False)
    info["vox"], info["snr"] = (1.0, 1.0, 1.0), 20
    return dict(seed=seed, **fit_case(y, info, seed))


def jobs():
    J = []
    for split, n_per, base, acqs in (("dev", 40, 100_000, ["A_ref"]), ("cal", 20, 200_000, ["A_ref"])):
        for ci, c in enumerate(CLASSES):
            J += [(split, base + 1000 * ci + k, c, a) for k in range(n_per) for a in acqs]
    test = [(300_000 + k, "css") for k in range(30)] + [(301_000 + 1000 * ci + k, c) for ci, c in enumerate(CLASSES[1:]) for k in range(10)]
    for a in ACQ:
        J += [("test" if a == "A_ref" else "challenge", sd, c, a) for sd, c in test]
    return J


def run_data():
    path = os.path.join(RES, "r3_04_v4b.jsonl")
    done = set()
    if os.path.exists(path):
        for line in open(path):
            r = json.loads(line); done.add((r["split"], r["seed"], r["acq"]))
    todo = [j for j in jobs() if (j[0], j[1], j[3]) not in done]
    print(f"{len(todo)} cases to run", flush=True); t0 = time.time()
    with Pool(os.cpu_count()) as p, open(path, "a") as fh:
        for i, row in enumerate(p.imap_unordered(job, todo, chunksize=1)):
            fh.write(json.dumps(row, default=float) + "\n"); fh.flush()
            if i % 20 == 0:
                print(f"{i + 1}/{len(todo)} {time.time() - t0:.0f}s", flush=True)


def run_r1():
    with Pool(os.cpu_count()) as p:
        rows = p.map(job_r1, range(40_000, 40_024), chunksize=1)
    m = np.array([r["m_hat"] for r in rows])
    out = dict(n=len(m), median_m_hat=float(np.median(m)), frac_below_0075=float(np.mean(m < 0.075)), criterion="median <= 0.049",
               passed=bool(np.median(m) <= 0.049), e_anat_reference_median=0.0705, rows=rows)
    json.dump(out, open(os.path.join(RES, "r3_04_r1.json"), "w"), indent=1, default=float)
    print("R1", {k: v for k, v in out.items() if k != "rows"}, flush=True)


if __name__ == "__main__":
    for a in (sys.argv[1:] or ["r1", "data"]):
        {"r1": run_r1, "data": run_data}[a]()
