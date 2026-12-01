"""WP2: Fisher information / Cramer-Rao identifiability for the cSS sheet (pre-registered plan section 3).

Run:  cd experiments && python3 -m model_tal.revision_3.identifiability
"""
from __future__ import annotations
import itertools, json, os, time
import numpy as np
from .forward_chi import sheet, dipole_field, fine_signal, acquire, TES_MULTI, TES_SINGLE

RES = os.path.join(os.path.dirname(__file__), "results")
NOMINAL = dict(dchi=0.5, t=0.6, L=8.0, z0=0.0)
PARAMS = ["dchi", "t", "L", "z0"]
VOXELS = {"0.5iso": (0.6, 0.6, 0.6), "1iso": (1.0, 1.0, 1.0), "2iso": (2.0, 2.0, 2.0), "aniso_0.6x1.8": (0.6, 0.6, 1.8)}
# NOTE (deviation D1, recorded): the plan lists a 0.5 mm voxel; 0.5 mm is not an integer multiple of the 0.2 mm fine
# grid, so the closest representable voxel, 0.6 mm, is used and labelled "0.5iso" only as the design-point name.
SNRS = (10, 20, 50)
ANGLES = (0.0, 45.0, 90.0)
ECHOES = {"single": TES_SINGLE, "multi4": TES_MULTI}


def _step(p, v):
    return 0.05 if p == "z0" else 0.02 * abs(v)


def field_and_derivs(theta, nominal=NOMINAL):
    """Field (ppm) at the nominal point plus central-difference field derivatives for each parameter."""
    f0 = dipole_field(sheet(theta=theta, **nominal))
    d = {}
    for p in PARAMS:
        if p == "dchi":                                         # field is linear in dchi
            d[p] = f0 / nominal["dchi"]; continue
        h = _step(p, nominal[p]); a = dict(nominal); b = dict(nominal)
        a[p] += h; b[p] -= h
        d[p] = (dipole_field(sheet(theta=theta, **a)) - dipole_field(sheet(theta=theta, **b))) / (2 * h)
    return f0, d


def jacobian(f0, dfield, voxel, tes):
    """d mu / d theta via chain rule through the fine signal: d s/d p = s * (-i w' te), w' = 2pi g B0 1e-6 df/dp."""
    from .forward_chi import GAMMA_HZ, B0
    s = fine_signal(f0, tes)                                    # (E, n, n, n)
    k = 2 * np.pi * GAMMA_HZ * B0 * 1e-6
    te = np.asarray(tes)[:, None, None, None]
    mu = acquire(s, voxel).ravel()
    J = np.stack([acquire(s * (-1j * k * te * dfield[p][None]), voxel).ravel() for p in PARAMS], 1)
    return mu, J


def fisher(mu, J, snr, mode):
    s2 = (1 / snr) ** 2
    if mode == "complex":
        return 2 / s2 * np.real(J.conj().T @ J)
    Jm = np.real(mu.conj()[:, None] * J) / np.abs(mu)[:, None]   # d|mu|/d theta
    return Jm.T @ Jm / s2


def crlb_report(I, nominal=NOMINAL):
    out = {"cond": float(np.linalg.cond(I))}
    C = np.linalg.inv(I); sd = np.sqrt(np.clip(np.diag(C), 0, None))
    out["rel_crlb"] = {p: float(sd[i] / max(abs(nominal[p]), 1e-9)) if p != "z0" else None for i, p in enumerate(PARAMS)}
    out["crlb_sd"] = {p: float(sd[i]) for i, p in enumerate(PARAMS)}
    out["corr_dchi_t"] = float(C[0, 1] / (sd[0] * sd[1]))
    # reparametrise theta' = (m = dchi*t, t, L, z0):  theta = (m/t, t, L, z0)
    m, t = nominal["dchi"] * nominal["t"], nominal["t"]
    K = np.eye(4); K[0, 0] = 1 / t; K[0, 1] = -m / t ** 2       # d theta / d theta'
    Cp = np.linalg.inv(K.T @ I @ K)
    out["rel_crlb_m"] = float(np.sqrt(Cp[0, 0]) / m)
    out["corr_m_t"] = float(Cp[0, 1] / np.sqrt(Cp[0, 0] * Cp[1, 1]))
    # exploratory: add unknown proton-density gain M0 as nuisance (d mu / d M0 = mu)
    return out


def crlb_with_gain(mu, J, snr, mode, nominal=NOMINAL):
    Jg = np.c_[J, mu]
    I = fisher(mu, Jg, snr, mode)
    m, t = nominal["dchi"] * nominal["t"], nominal["t"]
    K = np.eye(5); K[0, 0] = 1 / t; K[0, 1] = -m / t ** 2
    Cp = np.linalg.inv(K.T @ I @ K)
    return float(np.sqrt(Cp[0, 0]) / m)


def run():
    t0 = time.time(); rows = []
    for ang in ANGLES:
        f0, d = field_and_derivs(ang)
        for (vn, vox), (en, tes) in itertools.product(VOXELS.items(), ECHOES.items()):
            mu, J = jacobian(f0, d, vox, tes)
            for snr, mode in itertools.product(SNRS, ("complex", "magnitude")):
                r = crlb_report(fisher(mu, J, snr, mode))
                r.update(angle=ang, voxel=vn, echoes=en, snr=snr, mode=mode,
                         exploratory_rel_crlb_m_with_unknown_M0=crlb_with_gain(mu, J, snr, mode))
                rows.append(r)
        print(f"angle {ang} done {time.time() - t0:.0f}s", flush=True)
    json.dump(rows, open(os.path.join(RES, "r3_02_crlb_grid.json"), "w"), indent=1)

    def get(**k):
        return next(r for r in rows if all(r[a] == b for a, b in k.items()))
    ref = dict(voxel="1iso", echoes="multi4", snr=20, mode="complex", angle=45.0)
    R = get(**ref)
    hyp = {}
    hyp["P1"] = dict(value=R["corr_dchi_t"], criterion="|corr(dchi,t)| >= 0.95", passed=abs(R["corr_dchi_t"]) >= 0.95,
                     also_2iso=get(**{**ref, "voxel": "2iso"})["corr_dchi_t"])
    hyp["P2"] = dict(value=R["rel_crlb_m"], criterion="rel CRLB(m) <= 0.20", passed=R["rel_crlb_m"] <= 0.20,
                     also_2iso=get(**{**ref, "voxel": "2iso"})["rel_crlb_m"])
    s = get(**{**ref, "echoes": "single"})["rel_crlb_m"]
    hyp["P3"] = dict(multi=R["rel_crlb_m"], single=s, ratio=R["rel_crlb_m"] / s, criterion="ratio <= 0.5",
                     passed=R["rel_crlb_m"] / s <= 0.5)
    mg = get(**{**ref, "mode": "magnitude"})["rel_crlb_m"]
    hyp["P4"] = dict(complex=R["rel_crlb_m"], magnitude=mg, ratio=R["rel_crlb_m"] / mg, criterion="ratio <= 0.5",
                     passed=R["rel_crlb_m"] / mg <= 0.5)
    a = {ang: get(**{**ref, "angle": ang})["rel_crlb_m"] for ang in ANGLES}
    hyp["P5"] = dict(by_angle=a, ratio=max(a.values()) / min(a.values()), criterion="max/min >= 2",
                     passed=max(a.values()) / min(a.values()) >= 2)
    hyp["P6"] = dict(value=R["rel_crlb"]["L"], criterion="rel CRLB(L) <= 0.10", passed=R["rel_crlb"]["L"] <= 0.10)
    ident = {p: (R["rel_crlb"][p] if p != "z0" else R["crlb_sd"]["z0"]) for p in PARAMS}
    hyp["consequence_rule"] = dict(reference=ref, rel_crlb=R["rel_crlb"], z0_sd_mm=R["crlb_sd"]["z0"], rel_crlb_m=R["rel_crlb_m"],
                                   non_identifiable=[p for p in ("dchi", "t", "L") if R["rel_crlb"][p] > 0.5],
                                   exploratory_rel_crlb_m_unknown_M0=R["exploratory_rel_crlb_m_with_unknown_M0"])
    json.dump(hyp, open(os.path.join(RES, "r3_02_hypotheses.json"), "w"), indent=1)
    for k, v in hyp.items():
        print(k, json.dumps(v))
    return hyp


if __name__ == "__main__":
    run()
