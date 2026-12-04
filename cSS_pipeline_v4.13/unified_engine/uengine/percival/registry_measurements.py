"""registry_measurements.py - NOX measurement registry v1 (P1 WP6; Phase 2 blueprint H.2). RECORDED ONLY: nothing here is a rule,
a model input or a selection. No training, no outcome-based feature selection: duplicates are resolved by REPRODUCIBILITY (ICC under
perturbation, reference_audit/tools/registry_icc.py), never by discrimination.

Every entry: id, version, formula, source maps, unit, category (measured / derived / physics-informed / biomarker / latent),
acquisition dependence, reliability rule, implementation reference, test. compute(ctx) returns {id: value or None}.

ctx (one object, on a local crop of the SWI grid; arrays are never modified):
  cand bool object mask; img float SWI (brain-masked); raw float unmasked SWI or None; ves bool vessel map or None;
  psd float signed pial distance mm (- tissue, + CSF) or None; brain bool; seg int labels or None; vox (3,) mm;
  aff 4x4 voxel->world of the crop; z_lo / z_hi cerebrum height range (world mm); mid_x world x of the mid-sagittal plane;
  edge bool crop border; reg registration state string.
"""
import numpy as np
from scipy import ndimage as ndi

REGISTRY_VERSION = "nox-registry/1.1"          # 1.1 = owner decisions on v1 (P1): accepted representatives, x2 dropped, registration-sensitive flags
S26 = np.ones((3, 3, 3), bool)
E24_LABELS = (1012, 1014, 1032, 1033, 1006, 1019, 2012, 2014, 2032, 2033, 2006, 2019)   # DK codes used by E24 (skull-base cortex)
WM_DEEP = (2, 41, 10, 11, 12, 13, 49, 50, 51, 52, 17, 53, 18, 54, 26, 58, 28, 60)


def _ring(mask, vox, r0, r1, valid=None):
    """voxels at distance (r0, r1] mm outside mask"""
    d = ndi.distance_transform_edt(~mask, sampling=vox)
    R = (d > r0) & (d <= r1)
    return R & valid if valid is not None else R


def _bg(ctx):
    """robust background (median, SD) of the SWI in the 2-5 mm shell outside the object, inside the brain"""
    R = _ring(ctx["cand"], ctx["vox"], 2.0, 5.0, ctx["brain"])
    v = ctx["img"][R]
    if v.size < 20:
        return None, None
    mu = float(np.median(v)); sd = float(1.4826 * np.median(np.abs(v - mu)))
    return mu, (sd if sd > 0 else None)


def _c(ctx):
    mu, sd = _bg(ctx)
    return None if mu is None or sd is None else (mu - ctx["img"]) / sd


# ---------------------------------------------------------------------------------------------------------- measurements
def attenuation(ctx):
    mu, _ = _bg(ctx)
    if mu is None or mu <= 0: return None
    return float(1.0 - np.median(ctx["img"][ctx["cand"]]) / mu)


def darkness_p10(ctx):
    c = _c(ctx)
    return None if c is None else float(np.percentile(c[ctx["cand"]], 90))     # -P10 of z == P90 of (mu - I)/sd


def darkness_median(ctx):
    c = _c(ctx)
    return None if c is None else float(np.median(c[ctx["cand"]]))


def edge_contrast(ctx):
    c = _c(ctx)
    if c is None: return None
    R = _ring(ctx["cand"], ctx["vox"], 1.0, 2.0, ctx["brain"])
    if R.sum() < 5: return None
    return float(np.median(c[ctx["cand"]]) - np.median(c[R]))


def pial_distance(ctx):
    return None if ctx.get("psd") is None else float(np.median(ctx["psd"][ctx["cand"]]))


def bank_share(ctx):
    if ctx.get("psd") is None: return None
    p = ctx["psd"][ctx["cand"]]
    return float(((p >= -2.5) & (p <= 1.0)).mean())


def tube_ratio(ctx):
    """median |lambda2 / lambda3| of the 3-D Hessian (sigma 1 mm, |l1| <= |l2| <= |l3|) over the object: ~0 sheet, ~1 tube"""
    sig = [1.0 / v for v in ctx["vox"]]
    I = ndi.gaussian_filter(ctx["img"].astype(float), sig)
    H = np.empty(ctx["cand"].shape + (3, 3))
    g = np.gradient(I, *ctx["vox"])
    for i in range(3):
        gi = np.gradient(g[i], *ctx["vox"])
        for j in range(3):
            H[..., i, j] = gi[j]
    h = H[ctx["cand"]]; h = 0.5 * (h + np.swapaxes(h, 1, 2))
    lam = np.linalg.eigvalsh(h); lam = np.take_along_axis(lam, np.argsort(np.abs(lam), axis=1), axis=1)
    r = np.abs(lam[:, 1]) / np.maximum(np.abs(lam[:, 2]), 1e-9)
    return float(np.median(r)) if r.size else None


def _uscore(ctx):
    if "_F" not in ctx:
        from uscore import features as fe          # unified_score/uscore (the x1 / x2 / x5 definitions, unchanged)
        ctx["_F"], _ = fe.extract(ctx["cand"], ctx["img"], ctx["vox"], raw=ctx.get("raw"), ves=ctx.get("ves"), psd=ctx.get("psd"),
                                  brain=ctx["brain"], reg=ctx.get("reg", "unverified"), crop_edge=ctx.get("edge"))
    return ctx["_F"]


def x1_vessel(ctx):
    if ctx.get("ves") is None: return None
    return _uscore(ctx)["x1_vessel_continuity_mm"]["value"]


def x2_core(ctx):
    return _uscore(ctx)["x2_core_contrast_nu"]["value"]


def x5_extracranial(ctx):
    if ctx.get("raw") is None: return None
    return _uscore(ctx)["x5_extracranial_mm"]["value"]


def vessel_wm_reach(ctx):
    """re-implementation for the registry (NOT detect_css vessel_wm_mm): largest distance (mm) from the object reached inside WM /
    deep-nucleus labels by vessel-map components touching the object (dilated 1 voxel)"""
    if ctx.get("ves") is None or ctx.get("seg") is None: return None
    lab, n = ndi.label(ctx["ves"], S26)
    if not n: return 0.0
    touch = set(np.unique(lab[ndi.binary_dilation(ctx["cand"], S26)]).tolist()) - {0}
    if not touch: return 0.0
    V = np.isin(lab, list(touch)) & np.isin(ctx["seg"], WM_DEEP)
    if not V.any(): return 0.0
    d = ndi.distance_transform_edt(~ctx["cand"], sampling=ctx["vox"])
    return float(d[V].max())


def skull_proximity(ctx):
    """re-implementation for the registry (NOT detect_css skull_frac): share of object voxels within 3 mm of the brain-mask edge"""
    d = ndi.distance_transform_edt(ctx["brain"], sampling=ctx["vox"])
    return float((d[ctx["cand"]] <= 3.0).mean())


def _world(ctx, mask):
    P = np.argwhere(mask).astype(float)
    return (ctx["aff"][:3, :3] @ P.T).T + ctx["aff"][:3, 3]


def midline_distance(ctx):
    if ctx.get("mid_x") is None: return None
    return float(np.median(np.abs(_world(ctx, ctx["cand"])[:, 0] - ctx["mid_x"])))


def skullbase_share(ctx):
    """share of object voxels whose nearest cortex label (within 5 mm) is skull-base cortex (the E24 label set)"""
    if ctx.get("seg") is None: return None
    ctx_lab = ctx["seg"] >= 1000
    if not ctx_lab.any(): return None
    d, ind = ndi.distance_transform_edt(~ctx_lab, sampling=ctx["vox"], return_indices=True)
    near = ctx["seg"][tuple(i[ctx["cand"]] for i in ind)]
    ok = d[ctx["cand"]] <= 5.0
    return float(np.isin(near[ok], E24_LABELS).mean()) if ok.any() else None


def relative_height(ctx):
    if ctx.get("z_lo") is None or ctx.get("z_hi") is None or ctx["z_hi"] <= ctx["z_lo"]: return None
    return float((np.median(_world(ctx, ctx["cand"])[:, 2]) - ctx["z_lo"]) / (ctx["z_hi"] - ctx["z_lo"]))


def cos2_b0(ctx):
    """APPARENT orientation: cos^2 between the local pial normal (mean unit gradient of the pial distance over the object) and the
    scanner z axis taken as B0 through the affine (world z). Apparent: B0 is assumed along world z; tilt / reformat not modelled."""
    if ctx.get("psd") is None: return None
    g = np.array(np.gradient(ctx["psd"].astype(float), *ctx["vox"]))[:, ctx["cand"]].T
    n = np.linalg.norm(g, axis=1); g = g[n > 1e-6] / n[n > 1e-6, None]
    if not len(g): return None
    m = g.mean(0)
    if np.linalg.norm(m) < 0.3: return None                       # incoherent normal
    R = ctx["aff"][:3, :3] / np.asarray(ctx["vox"])                # direction cosines of the voxel axes
    w = R @ (m / np.linalg.norm(m)); w = w / np.linalg.norm(w)
    return float(w[2] ** 2)


# ---------------------------------------------------------------------------------------------------------- registry
def _m(id_, fn, formula, sources, unit, category, acq, rel, domain, duplicate_of=None, perturbable=True, label=""):
    return dict(id=id_, version="1.0", label=label, formula=formula, source_maps=sources, unit=unit, category=category, acquisition_dependence=acq,
                reliability_rule=rel, domain=domain, implementation=f"uengine/percival/registry_measurements.py:{fn.__name__ if fn else 'n/a'}",
                test=f"tests/test_registry_measurements.py::test_{id_}", duplicate_group=duplicate_of, perturbable=perturbable, fn=fn)


MEASUREMENTS = [
    _m("attenuation_A", attenuation, "A = 1 - median(I_obj) / I_ref, I_ref = median SWI in the 2-5 mm brain shell", ["swi"], "-", "physics-informed",
       "TE, field strength, SWI processing (mask power)", "shell >= 20 voxels", "signal", label="apparent"),
    _m("darkness_p10", darkness_p10, "-P10 of z over the object, z = (I - mu_shell) / SD_shell (robust)", ["swi"], "noise units", "measured",
       "noise level, TE", "shell >= 20 voxels, SD > 0", "signal", "darkness"),
    _m("darkness_median", darkness_median, "median of (mu_shell - I) / SD_shell over the object (detector darkness_z analogue)", ["swi"], "noise units",
       "measured", "noise level, TE", "shell >= 20 voxels", "signal", "darkness"),
    _m("x2_core_contrast", x2_core, "uscore x2: median contrast over the decomposed dark core", ["swi"], "noise units", "measured",
       "noise level, TE", "uscore x2 status reliable", "signal", "darkness"),
    _m("edge_contrast", edge_contrast, "median z(object) - median z(ring 1-2 mm)", ["swi"], "noise units", "measured", "in-plane resolution, blooming",
       "ring >= 5 voxels", "signal"),
    _m("pial_distance", pial_distance, "median signed pial distance over the object", ["pial_sd"], "mm", "measured", "label registration",
       "T1 anatomy, registration ok", "surface relation"),
    _m("bank_share", bank_share, "share of object voxels with pial distance in [-2.5, +1] mm", ["pial_sd"], "-", "derived", "label registration",
       "T1 anatomy", "surface relation"),
    _m("tram", None, "two surface pieces on opposite banks (surface route)", ["surface"], "-", "derived", "recon-all surfaces",
       "surface route only", "surface relation", perturbable=False),
    _m("tube_ratio", tube_ratio, "median |l2/l3| of the 3-D Hessian (sigma 1 mm) over the object", ["swi"], "-", "derived",
       "acquisition_limited when slice > 2x in-plane", "slice <= 2x in-plane", "sheet vs tube"),
    _m("venous_x1", x1_vessel, "uscore x1 vessel continuity (traverse, two largest reaches)", ["vessels"], "mm", "derived",
       "vessel map (Hessian) depends on resolution", "vessel map present", "venous", "venous"),
    _m("venous_wm_reach", vessel_wm_reach, "re-implementation: farthest WM voxel of vessel components touching the object (not detect_css "
       "vessel_wm_mm)", ["vessels", "labels"], "mm", "derived", "vessel map, labels", "vessel map + labels", "venous", "venous"),
    _m("extracerebral_x5", x5_extracranial, "uscore x5 extracranial continuation on the unmasked SWI", ["swi_raw", "brainmask"], "mm", "derived",
       "unmasked SWI on the same grid", "unmasked SWI present", "extracerebral", "extracerebral"),
    _m("skull_proximity", skull_proximity, "re-implementation: share of object voxels within 3 mm of the brain-mask edge (not detect_css "
       "skull_frac)", ["brainmask"], "-", "derived", "mask / skull-strip", "brain mask", "extracerebral", "extracerebral"),
    _m("midline_distance", midline_distance, "median |x - x_mid| (world mm), x_mid = mid-sagittal plane of the brain mask", ["brainmask"], "mm",
       "derived", "head position", "brain mask", "position"),
    _m("skullbase_share", skullbase_share, "share of object voxels whose nearest cortex (<= 5 mm) is in the E24 label set", ["labels"], "-",
       "derived", "labels", "T1 anatomy", "position"),
    _m("relative_height", relative_height, "(median world z - z_lo) / (z_hi - z_lo) over the cerebrum", ["labels"], "-", "derived",
       "coverage of the skull base", "cerebrum labels", "position"),
    _m("cos2_b0_apparent", cos2_b0, "cos^2 between the pial normal and world z (B0 assumed along world z): APPARENT", ["pial_sd"], "-",
       "physics-informed", "B0 direction (head tilt not modelled)", "coherent normal (|mean unit gradient| >= 0.3)", "orientation",
       label="apparent"),
    _m("flair_csf_z", None, "as detect_css flair_csf_z", ["flair"], "noise units", "measured", "FLAIR protocol", "FLAIR registered",
       "FLAIR", perturbable=False),
    _m("phase_polarity_t", None, "mimic_rules phase polarity t", ["phase"], "-", "physics-informed", "phase available, sign convention",
       "phase available", "phase", perturbable=False),
    _m("pial_area_geodesic", None, "pial area covered; geodesic length (surface route)", ["surface"], "mm2, mm", "derived", "recon-all surfaces",
       "surface route only", "extent", perturbable=False),
    _m("rule_margins", None, "albus_rules.margins: signed distance to each rule threshold (CSS_SOFT_RULES=1)", ["detector rows"], "rule units",
       "derived", "as the rule inputs", "as the rule inputs", "rule margins", perturbable=False),
]
BY_ID = {m["id"]: m for m in MEASUREMENTS}
DUPLICATES = {"darkness": ["darkness_p10", "darkness_median", "x2_core_contrast"], "venous": ["venous_x1", "venous_wm_reach"],
              "extracerebral": ["extracerebral_x5", "skull_proximity"]}
# Owner decisions on registry v1 (P1, from audit/p1_results/registry_v1_icc.json; reproducibility only, no discrimination claim):
ACCEPTED = {"darkness": "darkness_p10", "venous": "venous_wm_reach", "extracerebral": "skull_proximity"}      # ICC 0.94 / 0.93 / 0.74
DROPPED = {"x2_core_contrast": "ICC(2,1) 0.19 under perturbation - dropped from the registry (not computed)"}
REGISTRATION_SENSITIVE = {"pial_distance": 0.52, "bank_share": 0.59}                                         # ICC(2,1) under the registration shifts
REGISTRATION_NOTE = ("E5, E7 and E15 thresholds (0.3-0.5 mm on pial distance) lie within registration error (pial_distance ICC 0.52 under "
                     "1-voxel label shifts): their decisions near the threshold are not reproducible")
for _m_ in MEASUREMENTS:
    _m_["status"] = "dropped" if _m_["id"] in DROPPED else ("accepted" if _m_["id"] in ACCEPTED.values() else "recorded")
    _m_["registration_sensitive"] = _m_["id"] in REGISTRATION_SENSITIVE
    if _m_["id"] in DROPPED: _m_["status_reason"] = DROPPED[_m_["id"]]
    if _m_["registration_sensitive"]: _m_["status_reason"] = f"registration-sensitive (ICC {REGISTRATION_SENSITIVE[_m_['id']]:.2f}); " + REGISTRATION_NOTE


def describe():
    return [{k: v for k, v in m.items() if k != "fn"} for m in MEASUREMENTS]


def compute(ctx, ids=None):
    out = {}
    for m in MEASUREMENTS:
        if m["fn"] is None or m["status"] == "dropped" or (ids is not None and m["id"] not in ids):
            continue
        try:
            v = m["fn"](ctx)
            out[m["id"]] = None if v is None or not np.isfinite(v) else float(v)
        except Exception:
            out[m["id"]] = None
    return out


# ---------------------------------------------------------------------------------------------------------- ICC
def icc_2_1(Y):
    """ICC(2,1) (Shrout & Fleiss: two-way random, absolute agreement, single measurement). Y: n objects x k conditions, complete rows."""
    Y = np.asarray(Y, float)
    n, k = Y.shape
    if n < 3 or k < 2: return None
    gm = Y.mean(); rm = Y.mean(1); cm = Y.mean(0)
    msr = k * ((rm - gm) ** 2).sum() / (n - 1)
    msc = n * ((cm - gm) ** 2).sum() / (k - 1)
    sse = ((Y - rm[:, None] - cm[None, :] + gm) ** 2).sum(); mse = sse / ((n - 1) * (k - 1))
    den = msr + (k - 1) * mse + k * (msc - mse) / n
    return None if den <= 0 else float((msr - mse) / den)


def choose_representatives(icc):
    """duplicates: the member with the highest ICC point estimate (ties: registry order). Reproducibility only."""
    out = {}
    for g, ids in DUPLICATES.items():
        cand = [(icc.get(i) if icc.get(i) is not None else -np.inf, -ids.index(i), i) for i in ids]
        best = max(cand)
        out[g] = dict(members=ids, chosen=best[2] if np.isfinite(best[0]) else None, icc={i: icc.get(i) for i in ids},
                      rule="highest ICC(2,1) under perturbation; discrimination not used", accepted_by_owner=ACCEPTED.get(g))
    return out
