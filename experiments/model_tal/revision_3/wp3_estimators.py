"""WP3: generator v4 (folded cortex + chi) and two model-based estimators (pre-registered: plan Addendum A).

Run:  cd experiments && python3 -m model_tal.revision_3.wp3_estimators
"""
from __future__ import annotations
import json, os, sys, time
from multiprocessing import Pool
import numpy as np
import scipy.fft as sfft
from scipy.optimize import least_squares
from . import forward_chi as F

RES = os.path.join(F.__file__.rsplit("/", 1)[0], "results")
DX, N = F.DX, F.N
TES = np.asarray(F.TES_MULTI)
VOX = (1.0, 1.0, 1.0)
SNR = 20
TISSUE = dict(csf=dict(chi=0.01, m0=1.2, r2=5.0), gm=dict(chi=0.0, m0=1.0, r2=20.0), wm=dict(chi=-0.03, m0=0.85, r2=25.0))
K_PH = 2 * np.pi * F.GAMMA_HZ * F.B0 * 1e-6           # rad/s per ppm

# ---------------------------------------------------------------- fast dipole field (pad 1.5, rfft)
M = 136; OFF = (M - N) // 2
_k = np.fft.fftfreq(M); _kr = np.fft.rfftfreq(M)
_KX, _KY, _KZ = np.meshgrid(_k, _k, _kr, indexing="ij")
with np.errstate(invalid="ignore", divide="ignore"):
    _D = (1 / 3 - _KZ ** 2 / (_KX ** 2 + _KY ** 2 + _KZ ** 2)).astype(np.float32)
_D[0, 0, 0] = 0
del _KX, _KY, _KZ


def field(chi):
    big = np.zeros((M, M, M), np.float32); big[OFF:OFF + N, OFF:OFF + N, OFF:OFF + N] = chi
    return sfft.irfftn(_D * sfft.rfftn(big), s=(M, M, M))[OFF:OFF + N, OFF:OFF + N, OFF:OFF + N]


X, Y, Z = [a.astype(np.float32) for a in F.grid()]
s = lambda a: np.clip(a / DX + 0.5, 0, 1)                    # soft step (partial volume over one fine voxel)
slab = lambda d, half: np.clip((half - np.abs(d)) / DX + 0.5, 0, 1)


def frame(theta):
    n, u, v = F.axes(theta)
    return (X * n[0] + Z * n[2]), (X * u[0] + Z * u[2]), Y


def grf(rng, sd, corr, n_modes=24):
    k = rng.normal(0, 1 / corr, (n_modes, 2)); ph = rng.uniform(0, 2 * np.pi, n_modes)
    a = np.sqrt(2 / n_modes) * sd
    return lambda u, v: a * np.sum([np.cos(k[i, 0] * u + k[i, 1] * v + ph[i]) for i in range(n_modes)], axis=0)


def acquire(sig):
    return F.acquire(sig, VOX)


def signal(fld, m0map, r2map):
    return np.stack([m0map * np.exp(-te * r2map) * np.exp(-1j * K_PH * fld * te) for te in TES])


# ---------------------------------------------------------------- generator v4
def make_case(seed, lesion=True, vein=None):
    rng = np.random.default_rng(seed)
    theta = float(rng.uniform(0, 90)); dn, du, dv = frame(theta)
    hf = grf(rng, 1.5, 4.0); h = hf(du, dv)
    g = grf(rng, 1.0, 5.0)(du, dv); th = 2.75 + 1.25 * np.tanh(g)
    d = dn - h
    csf = s(d); wm = s(-(d + th)); gm = 1 - csf - wm
    chi = TISSUE["csf"]["chi"] * csf + TISSUE["wm"]["chi"] * wm
    m0 = sum(TISSUE[c]["m0"] * w for c, w in (("csf", csf), ("gm", gm), ("wm", wm)))
    r2 = sum(TISSUE[c]["r2"] * w for c, w in (("csf", csf), ("gm", gm), ("wm", wm)))
    truth = dict(seed=seed, theta=theta, lesion=lesion, th_range=float(th.max() - th.min()))
    if lesion:
        dchi = rng.uniform(0.3, 0.8); t0 = rng.uniform(0.4, 1.2); L = rng.uniform(5, 10); W = rng.uniform(2, 4)
        t_u = t0 * (1 + 0.3 * np.sin(2 * np.pi * du / L))
        occ = s(-d) * s(d + t_u) * slab(du, L / 2) * slab(dv, W / 2)
        chi = chi + dchi * occ
        truth.update(dchi=dchi, t=t0, L=L, W=W, m=dchi * t0)
    else:
        truth.update(m=0.0)
    vein = bool(rng.integers(2)) if vein is None else vein
    if vein:
        uc = rng.choice([-1, 1]) * rng.uniform(3, 5); nc = float(hf(np.array(uc), np.array(0.0))) + 0.5
        chi = chi + 0.3 * s(0.4 - np.sqrt((dn - nc) ** 2 + (du - uc) ** 2))
    truth["vein"] = vein
    # residual background: quadratic + cubic polynomial, RMS 0.01 ppm
    xs, ys, zs = X / 9, Y / 9, Z / 9
    terms = [xs * xs, ys * ys, zs * zs, xs * ys, xs * zs, ys * zs, xs ** 3, ys ** 3, zs ** 3, xs * ys * zs]
    bg = sum(rng.normal() * t for t in terms); bg = bg * 0.01 / bg.std()
    fld = field(chi) + bg
    mu = acquire(signal(fld, m0, r2))
    sg = 1 / SNR
    y = mu + rng.normal(0, sg / np.sqrt(2), mu.shape) + 1j * rng.normal(0, sg / np.sqrt(2), mu.shape)
    seg_err = grf(rng, 0.2, 4.0)(du, dv)                      # segmentation error of the pial surface
    return y, truth, dict(theta=theta, d_seg=dn - (h + seg_err), th=th, du=du, dv=dv, h0=float(hf(np.array(0.0), np.array(0.0))))


# ---------------------------------------------------------------- estimators
def _resid(mu, y):
    r = (mu - y).ravel(); return np.r_[r.real, r.imag] * SNR


class Anat:
    names = ["dchi", "t", "L", "W", "u0", "v0", "chi_csf", "chi_wm", "m0c", "m0g", "m0w", "r2c", "r2g", "r2w", "gx", "gy", "gz"]
    x0 = [0.4, 0.8, 7.0, 3.0, 0.0, 0.0, 0.0, 0.0, 1.0, 1.0, 1.0, 20.0, 20.0, 20.0, 0.0, 0.0, 0.0]
    lo = [0, 0.15, 1, 0.5, -3, -3, -0.2, -0.2, 0.2, 0.2, 0.2, 1, 1, 1, -0.05, -0.05, -0.05]
    hi = [2, 3, 16, 8, 3, 3, 0.2, 0.2, 3, 3, 3, 80, 80, 80, 0.05, 0.05, 0.05]

    def __init__(self, info):
        d, th = info["d_seg"], info["th"]; self.d, self.du, self.dv = d, info["du"], info["dv"]
        self.csf = s(d); self.wm = s(-(d + th)); self.gm = 1 - self.csf - self.wm
        self.f_csf, self.f_wm = field(self.csf), field(self.wm); self.cache = {}

    def lesion_field(self, t, L, W, u0, v0):
        key = (t, L, W, u0, v0)
        if key not in self.cache:
            occ = s(-self.d) * s(self.d + t) * slab(self.du - u0, L / 2) * slab(self.dv - v0, W / 2)
            if len(self.cache) > 64: self.cache.clear()
            self.cache[key] = field(occ)
        return self.cache[key]

    def mu(self, p):
        dchi, t, L, W, u0, v0, cc, cw, m0c, m0g, m0w, r2c, r2g, r2w, gx, gy, gz = p
        fld = dchi * self.lesion_field(t, L, W, u0, v0) + cc * self.f_csf + cw * self.f_wm + gx * X + gy * Y + gz * Z
        m0 = m0c * self.csf + m0g * self.gm + m0w * self.wm; r2 = r2c * self.csf + r2g * self.gm + r2w * self.wm
        return acquire(signal(fld, m0, r2))


class Flat:
    names = ["dchi", "t", "L", "W", "u0", "v0", "z0", "theta", "m0", "r2", "gx", "gy", "gz"]
    lo = [0, 0.15, 1, 0.5, -3, -3, -4, -10, 0.2, 1, -0.05, -0.05, -0.05]
    hi = [2, 3, 16, 8, 3, 3, 4, 100, 3, 80, 0.05, 0.05, 0.05]

    def __init__(self, info):
        self.x0 = [0.4, 0.8, 7.0, 3.0, 0.0, 0.0, info.get("h0", 0.0), info["theta"], 1.0, 20.0, 0.0, 0.0, 0.0]; self.cache = {}

    def lesion_field(self, t, L, W, u0, v0, z0, theta):
        key = (t, L, W, u0, v0, z0, theta)
        if key not in self.cache:
            dn, du, dv = frame(theta); d = dn - z0
            occ = s(-d) * s(d + t) * slab(du - u0, L / 2) * slab(dv - v0, W / 2)
            if len(self.cache) > 64: self.cache.clear()
            self.cache[key] = field(occ)
        return self.cache[key]

    def mu(self, p):
        dchi, t, L, W, u0, v0, z0, th, m0, r2, gx, gy, gz = p
        fld = dchi * self.lesion_field(t, L, W, u0, v0, z0, th) + gx * X + gy * Y + gz * Z
        return acquire(signal(fld, m0, r2))


def fit(est, y, seed):
    rng = np.random.default_rng(seed + 99)
    x0 = np.array(est.x0, float); x0[4:6] = rng.uniform(-0.5, 0.5, 2)        # detector centre error
    r = least_squares(lambda p: _resid(est.mu(p), y), np.clip(x0, est.lo, est.hi), bounds=(est.lo, est.hi),
                      x_scale="jac", diff_step=1e-3, max_nfev=40)
    p = dict(zip(est.names, map(float, r.x)))
    return dict(m_hat=p["dchi"] * p["t"], t_hat=p["t"], dchi_hat=p["dchi"], L_hat=p["L"], cost=float(r.cost), nfev=int(r.nfev), params=p)


# ---------------------------------------------------------------- jobs
def job_q1(i):
    info = dict(theta=45.0, h0=0.0)
    chi = F.sheet(0.5, 0.6, 8.0, 0.0, 45.0).astype(np.float32)
    mu = acquire(signal(field(chi), 1.0, 20.0))
    rng = np.random.default_rng(5000 + i); sg = 1 / SNR
    y = mu + rng.normal(0, sg / np.sqrt(2), mu.shape) + 1j * rng.normal(0, sg / np.sqrt(2), mu.shape)
    return dict(exp="Q1", i=i, truth=dict(m=0.3, t=0.6), flat=fit(Flat(info), y, i))


def job_case(args):
    exp, seed, lesion = args
    y, truth, info = make_case(seed, lesion)
    return dict(exp=exp, i=seed, truth=truth, anat=fit(Anat(info), y, seed), flat=fit(Flat(info), y, seed))


def summarise(rows):
    out = {}
    hyp = json.load(open(os.path.join(RES, "r3_02_hypotheses.json")))
    crlb_m = hyp["P2"]["value"] * 0.3
    q1 = [r for r in rows if r["exp"] == "Q1"]; m = np.array([r["flat"]["m_hat"] for r in q1])
    sd, bias = float(m.std(ddof=1)), float(m.mean() - 0.3)
    out["Q1"] = dict(n=len(m), sd=sd, crlb_sd=crlb_m, efficiency_ratio=sd / crlb_m, bias=bias,
                     bias_tol=2 * sd / np.sqrt(len(m)) + 0.02 * 0.3,
                     passed=bool(sd <= 1.5 * crlb_m and abs(bias) <= 2 * sd / np.sqrt(len(m)) + 0.02 * 0.3))
    q2 = [r for r in rows if r["exp"] == "Q2"]
    for e in ("anat", "flat"):
        rb = np.array([(r[e]["m_hat"] - r["truth"]["m"]) / r["truth"]["m"] for r in q2])
        te = np.array([abs(r[e]["t_hat"] - r["truth"]["t"]) for r in q2])
        out[f"Q2_{e}"] = dict(n=len(q2), median_abs_rel_bias_m=float(np.median(np.abs(rb))), median_rel_bias_m=float(np.median(rb)),
                              median_abs_t_err=float(np.median(te)),
                              passed=bool(np.median(np.abs(rb)) <= 0.20 and np.median(te) <= 0.3))
    out["Q2"] = dict(passed=out["Q2_anat"]["passed"]); out["Q3"] = dict(passed=not out["Q2_flat"]["passed"])
    q4 = [r for r in rows if r["exp"] == "Q4"]
    for e in ("anat", "flat"):
        mm = np.array([r[e]["m_hat"] for r in q4])
        out[f"Q4_{e}"] = dict(n=len(mm), frac_below=float(np.mean(mm < 0.075)), median_m_hat=float(np.median(mm)),
                              vein_median=float(np.median([r[e]["m_hat"] for r in q4 if r["truth"]["vein"]])),
                              novein_median=float(np.median([r[e]["m_hat"] for r in q4 if not r["truth"]["vein"]])),
                              passed=bool(np.mean(mm < 0.075) >= 0.90))
    out["Q4"] = dict(passed=out["Q4_anat"]["passed"]); out["Q5"] = out["Q4_flat"]
    # exploratory: discrimination by m_hat (cSS vs lesion-free) and bias vs theta / thickness range
    from sklearn.metrics import roc_auc_score
    for e in ("anat", "flat"):
        sc = [r[e]["m_hat"] for r in q2 + q4]; yy = [1] * len(q2) + [0] * len(q4)
        rb = [(r[e]["m_hat"] - r["truth"]["m"]) / r["truth"]["m"] for r in q2]
        out[f"exploratory_{e}"] = dict(auc_m_hat=float(roc_auc_score(yy, sc)),
                                       corr_relbias_theta=float(np.corrcoef(rb, [r["truth"]["theta"] for r in q2])[0, 1]),
                                       corr_relbias_thrange=float(np.corrcoef(rb, [r["truth"]["th_range"] for r in q2])[0, 1]))
    return out


def run(n_q1=20, n_case=24):
    t0 = time.time()
    jobs = [("Q2", 30_000 + i, True) for i in range(n_case)] + [("Q4", 40_000 + i, False) for i in range(n_case)]
    with Pool(os.cpu_count()) as p:
        rows = p.map(job_q1, range(n_q1), chunksize=1)
        print(f"Q1 done {time.time() - t0:.0f}s", flush=True)
        rows += p.map(job_case, jobs, chunksize=1)
    print(f"cases done {time.time() - t0:.0f}s", flush=True)
    json.dump(rows, open(os.path.join(RES, "r3_03_wp3_fits.json"), "w"), indent=1, default=float)
    out = summarise(rows)
    json.dump(out, open(os.path.join(RES, "r3_03_wp3_hypotheses.json"), "w"), indent=1, default=float)
    for k, v in out.items():
        print(k, json.dumps(v, default=float))


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "smoke":
        t = time.time(); y, tr, info = make_case(1, True); print(tr)
        print("anat", fit(Anat(info), y, 1)["params"], time.time() - t)
    else:
        run()
