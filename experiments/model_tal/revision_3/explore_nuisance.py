"""EXPLORATORY (not pre-registered): does thickness stay identifiable when realistic nuisance parameters are unknown?
Adds W (width), theta (orientation), tissue R2*, M0 gain and a linear background field gradient as nuisances."""
from __future__ import annotations
import json, os
import numpy as np
from .forward_chi import sheet, dipole_field, fine_signal, acquire, grid, TES_MULTI, R2S_TISSUE, GAMMA_HZ, B0
from .identifiability import NOMINAL, RES

NOM = dict(NOMINAL, W=3.0, theta=45.0)


def mu_of(p, voxel, tes, r2s=R2S_TISSUE, m0=1.0, grad=0.0):
    X, Y, Z = grid()
    f = dipole_field(sheet(p["dchi"], p["t"], p["L"], p["z0"], p["theta"], p["W"])) + grad * Z   # ppm; grad ppm/mm
    return acquire(fine_signal(f, tes, m0, r2s), voxel).ravel()


def run():
    out = {}
    for vn, vox in {"1iso": (1, 1, 1), "2iso": (2, 2, 2), "aniso_0.6x1.8": (0.6, 0.6, 1.8)}.items():
        tes = TES_MULTI; base = dict(NOM); mu = mu_of(base, vox, tes); cols = {}
        for k, h in dict(dchi=0.01, t=0.012, L=0.16, z0=0.05, W=0.06, theta=1.0).items():
            a = dict(base); b = dict(base); a[k] += h; b[k] -= h
            cols[k] = (mu_of(a, vox, tes) - mu_of(b, vox, tes)) / (2 * h)
        cols["r2s"] = (mu_of(base, vox, tes, r2s=R2S_TISSUE + 0.5) - mu_of(base, vox, tes, r2s=R2S_TISSUE - 0.5)) / 1.0
        cols["m0"] = mu
        cols["grad"] = (mu_of(base, vox, tes, grad=0.001) - mu_of(base, vox, tes, grad=-0.001)) / 0.002
        names = list(cols); J = np.stack([cols[k] for k in names], 1)
        res = {}
        for snr in (10, 20, 50):
            for subset_name, subset in {"core4": ["dchi", "t", "L", "z0"], "all_nuisance": names}.items():
                idx = [names.index(k) for k in subset]; Js = J[:, idx]
                I = 2 * snr ** 2 * np.real(Js.conj().T @ Js); C = np.linalg.pinv(I)
                sd = np.sqrt(np.clip(np.diag(C), 0, None))
                i_d, i_t = subset.index("dchi"), subset.index("t")
                m, t = NOM["dchi"] * NOM["t"], NOM["t"]
                g = np.zeros(len(subset)); g[i_d] = t; g[i_t] = NOM["dchi"]             # delta-method for m = dchi*t
                res[f"snr{snr}_{subset_name}"] = dict(rel_dchi=sd[i_d] / NOM["dchi"], rel_t=sd[i_t] / t,
                                                     rel_m=float(np.sqrt(g @ C @ g) / m),
                                                     corr_dchi_t=float(C[i_d, i_t] / (sd[i_d] * sd[i_t])),
                                                     cond=float(np.linalg.cond(I)))
        out[vn] = res
        print(vn, json.dumps({k: {a: round(b, 3) for a, b in v.items()} for k, v in res.items() if "snr20" in k}), flush=True)
    json.dump(out, open(os.path.join(RES, "r3_02_exploratory_nuisance.json"), "w"), indent=1, default=float)


if __name__ == "__main__":
    run()
