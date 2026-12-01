"""3D lesion tracking from three equal orthogonal planes - RESEARCH module (2026-12-01; docs/percival_app/DESIGN_3D_LESION_TRACKING.md).

ALBUS detection, the production 5 mm extent (refine.py) and NOX are unchanged: this module only READS the MRI, the ridge cores and the
detector maps, and writes its own versioned, derived outputs (review/ID_track3d*.{nii.gz,json}; never an original mask or measurement).

Method (per candidate, on a patient-space RAS grid sampled from the native volume, so obliquity and anisotropy are handled by the affine):
  1. darkness d(x) = sigmoid((-z(x) - 1.5) / 0.5), z = (I - cortex median) / cortex MAD (the detector's dark-map threshold z < -1.5 at 0.5)
  2. per plane family p in {axial, coronal, sagittal} - the SAME operator on each: a 2-D Hessian in the plane at sigma 0.6 / 1.2 / 1.8 mm,
     valley response h_p (dark line or dark patch) -> plane evidence e_p = d x h_p
  3. fusion WITHOUT double counting: e = sum_p w_p e_p / sum_p w_p (a weighted average of one observation seen through three projections),
     uncertainty u = weighted SD between planes; w_p = w_res,p x w_orient,p, w_res = (s_min / r_p)^2 (r_p = the plane's coarsest native
     sampling interval), w_orient = 1 - (n_p . nu)^2 (nu = cortical normal from the pial signed distance; planes cutting across the cortex
     see the band's thickness)
  4. ONE reconstruction: seeded random walker (Grady 2006) on the 3-D graph with edge weights from e; seeds: the ridge core (lesion), other
     candidates' cores, voxels beyond a geodesic limit through the evidence, and evidence-free voxels (background). It yields a per-voxel
     probability; mask = p >= 0.5 connected to the core; classes core / confident (p >= 0.8) / uncertain
  5. false connections are FLAGGED, never cut: vessel bridge (added voxels in the vessel map), CSF bridge (added voxels in CSF labels),
     narrow neck (a 1-voxel erosion splits the mask into substantial parts)
  6. trajectory: the geodesic inside the mask between its two most distant points, in patient mm, with the local thickness
  7. the result is sampled back onto the native grid (probability, trilinear) - one label map, one probability map, one class map"""
import hashlib
import json
import os
import time

import numpy as np
from scipy import ndimage as ndi

VERSION = "albus-track3d/0.1-research"
SIGMAS_MM = (0.6, 1.2, 1.8)
PLANES = ("axial", "coronal", "sagittal")
NORMAL = dict(axial=2, coronal=1, sagittal=0)              # RAS grid axis normal to each plane family (0 = R, 1 = A, 2 = S)
MARGIN_MM = 10.0
GEO_MAX_MM = 8.0
P_CONF = 0.8
BETA = 250.0
S6 = ndi.generate_binary_structure(3, 1)


def _sha(p, n=16):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""): h.update(b)
    return h.hexdigest()[:n]


def sigmoid(x): return 1.0 / (1.0 + np.exp(-x))


# ------------------------------------------------------------------ geometry
def plane_resolution(M):
    """per plane family: the coarsest native sampling interval (mm) along the plane's two in-plane patient axes. The native step along a unit
    patient direction u is 1 / max_c |(M^-1 u)_c| (how far one moves before crossing one voxel along the fastest-changing index)"""
    Mi = np.linalg.inv(np.asarray(M, float)); r = {}
    for p, n in NORMAL.items():
        ax = [a for a in range(3) if a != n]
        r[p] = max(1.0 / np.max(np.abs(Mi @ np.eye(3)[a])) for a in ax)
    return r


def grid_for(lab_native, cid, A, h, margin=MARGIN_MM):
    """a patient-space RAS grid (spacing h mm) around candidate cid's core, +- margin -> (origin mm, shape)"""
    P = np.argwhere(lab_native == cid)
    X = (A[:3, :3] @ P.T).T + A[:3, 3]
    lo = X.min(0) - margin; hi = X.max(0) + margin
    shape = tuple(int(np.ceil((b - a) / h)) + 1 for a, b in zip(lo, hi))
    return lo, shape


def sample(V, A, origin, shape, h, order=1):
    """sample native volume V (affine A) on the RAS grid -> array of `shape` (0 outside)"""
    Ai = np.linalg.inv(A); g = np.indices(shape).reshape(3, -1).T * h + origin
    vox = (Ai[:3, :3] @ g.T).T + Ai[:3, 3]
    return ndi.map_coordinates(np.asarray(V, np.float32), vox.T, order=order, mode="constant", cval=0.0).reshape(shape)


# ------------------------------------------------------------------ evidence
def plane_evidence(I, d, h, plane):
    """valley (dark structure) response of 2-D Hessians in the planes of one family, max over scales, normalised to [0, 1]; x darkness"""
    n = NORMAL[plane]; best = np.zeros(I.shape, np.float32)
    for s in SIGMAS_MM:
        sg = [s / h] * 3; sg[n] = 0.0; ax = [a for a in range(3) if a != n]
        def der(o):
            order = [0, 0, 0]
            for a in o: order[a] += 1
            return ndi.gaussian_filter(I, sg, order=order)
        hxx, hyy, hxy = der([ax[0], ax[0]]), der([ax[1], ax[1]]), der([ax[0], ax[1]])
        tr = hxx + hyy; disc = np.sqrt(np.maximum((hxx - hyy) ** 2 + 4 * hxy ** 2, 0)); mu_max = 0.5 * (tr + disc)
        best = np.maximum(best, (s ** 2) * np.maximum(mu_max, 0))                 # dark valley: positive curvature across it
    q = float(np.percentile(best[d > 0.5], 95)) if (d > 0.5).sum() > 20 else float(best.max() or 1.0)
    return d * np.clip(best / max(q, 1e-6), 0, 1)


def fuse(E, W):
    """E, W: {plane: array}; weighted average and weighted SD across the planes (no product, no vote: redundancy cannot add confidence)"""
    ws = sum(W[p] for p in E); ws = np.where(ws > 0, ws, 1e-9)
    e = sum(W[p] * E[p] for p in E) / ws
    u = np.sqrt(sum(W[p] * (E[p] - e) ** 2 for p in E) / ws)
    return e, u


def weights(planes, res, nu, shape):
    smin = min(res.values()); W = {}
    for p in planes:
        wr = (smin / res[p]) ** 2
        wo = np.ones(shape, np.float32) if nu is None else np.clip(1.0 - nu[NORMAL[p]] ** 2, 0.05, 1.0)
        W[p] = (wr * wo).astype(np.float32)
    return W


# ------------------------------------------------------------------ reconstruction
def geodesic(cost, seeds, h):
    from skimage.graph import MCP_Geometric
    P = np.argwhere(seeds)
    if not len(P): return np.full(cost.shape, np.inf)
    D, _ = MCP_Geometric(cost, sampling=(h, h, h)).find_costs([tuple(p) for p in P]); return D


def reconstruct(e, u, core, others, domain, h, geo_max=GEO_MAX_MM, beta=BETA):
    from skimage.segmentation import random_walker
    cost = np.where((e > 0.2) & domain, 1.0, np.inf); cost[core] = 1.0
    G = geodesic(cost, core, h)
    labels = np.zeros(e.shape, np.int32); labels[(G > geo_max) | ~domain | (e < 0.05)] = 2; labels[others] = 2; labels[core] = 1
    if not (labels == 0).any(): prob = core.astype(np.float32)
    else:
        import warnings
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                prob = random_walker(e.astype(np.float64), labels, beta=beta, mode="cg_j", tol=1e-4, return_full_prob=True, spacing=(h, h, h))[0].astype(np.float32)
        except Exception: prob = core.astype(np.float32)
        prob = np.clip(prob, 0.0, 1.0)
    prob[core] = 1.0; prob[labels == 2] = np.minimum(prob[labels == 2], 0.0)
    m = prob >= 0.5; L, _ = ndi.label(m, structure=S6); keep = np.unique(L[core & m]); keep = keep[keep > 0]
    mask = np.isin(L, keep) | core
    cls = np.zeros(e.shape, np.uint8); cls[mask] = 3; cls[mask & (prob >= P_CONF) & (u <= 0.25)] = 2; cls[core] = 1
    return prob, mask, cls, G


def flags(mask, core, ves, csf, h):
    add = mask & ~core; n = int(add.sum()); F = []
    if n:
        nv = int((add & ves).sum()) if ves is not None else 0
        if nv and (nv / n >= 0.1 or nv * h ** 3 >= 10.0): F.append(dict(kind="vessel_bridge", share=round(float(nv / n), 3), mm3=round(float(nv * h ** 3), 1)))
        if csf is not None and (add & csf).sum() / n >= 0.3: F.append(dict(kind="csf_bridge", share=round(float((add & csf).sum() / n), 3)))
    er = ndi.binary_erosion(mask, structure=S6) | core
    L, k = ndi.label(er & mask, structure=S6)
    if k >= 2:
        sz = np.bincount(L.ravel())[1:]; big = sz[sz >= 0.1 * mask.sum()]
        if len(big) >= 2: F.append(dict(kind="narrow_neck", parts=int(len(big))))
    return F


def trajectory(mask, origin, h):
    from skimage.graph import MCP_Geometric
    P = np.argwhere(mask)
    if len(P) < 2: return dict(points_mm=[(origin + P[0] * h).round(2).tolist()] if len(P) else [], length_mm=0.0, thickness_mm=[])
    cost = np.where(mask, 1.0, np.inf); mcp = MCP_Geometric(cost, sampling=(h, h, h))
    c0 = tuple(P[np.argmin(((P - P.mean(0)) ** 2).sum(1))])
    D, _ = mcp.find_costs([c0]); a = np.unravel_index(np.argmax(np.where(np.isfinite(D), D, -1)), D.shape)
    mcp2 = MCP_Geometric(cost, sampling=(h, h, h)); D2, _ = mcp2.find_costs([a]); b = np.unravel_index(np.argmax(np.where(np.isfinite(D2), D2, -1)), D2.shape)
    path = np.array(mcp2.traceback(b)); pts = origin + path * h
    th = 2 * ndi.distance_transform_edt(np.pad(mask, 1), sampling=(h, h, h))[1:-1, 1:-1, 1:-1][tuple(path.T)]
    step = max(1, len(pts) // 60)
    return dict(points_mm=pts[::step].round(2).tolist() + ([pts[-1].round(2).tolist()] if (len(pts) - 1) % step else []), length_mm=round(float(np.linalg.norm(np.diff(pts, axis=0), axis=1).sum()), 2),
                thickness_mm=[round(float(t), 2) for t in th[::step]])


# ------------------------------------------------------------------ study
INPUTS = dict(swi="data/{sid}_swi.nii", cand="review/{sid}_candidates.nii.gz", dark="work/{sid}_dark.nii.gz", seg="work/{sid}_seg_swispace.nii.gz",
              vessels="work/{sid}_vessels.nii.gz", pial_sd="work/{sid}_pial_sd.nii.gz", brain="work/{sid}_brainmask.nii.gz")


def load(base, sid):
    import nibabel as nib
    out = {}; paths = {k: os.path.join(base, v.format(sid=sid)) for k, v in INPUTS.items()}
    for k in ("swi", "cand"):
        if not os.path.exists(paths[k]): raise FileNotFoundError(f"{sid}: missing {INPUTS[k].format(sid=sid)}")
    S = nib.load(paths["swi"]); out["A"] = S.affine; out["swi"] = np.asarray(S.dataobj, np.float32); out["shape"] = S.shape[:3]
    for k in ("cand", "dark", "seg", "vessels", "pial_sd", "brain"):
        out[k] = np.asarray(nib.load(paths[k]).dataobj) if os.path.exists(paths[k]) else None
    out["inputs"] = {k: _sha(p) for k, p in paths.items() if os.path.exists(p)}
    return out


def cortex_stats(swi, seg, brain):
    m = ((seg >= 1000) | np.isin(seg, (3, 42))) if seg is not None else (brain > 0 if brain is not None else swi > 0)
    v = swi[m & (swi > 0)]
    if v.size < 100: v = swi[swi > 0]
    mu = float(np.median(v)); sd = float(1.4826 * np.median(np.abs(v - mu)) + 1e-6); return mu, sd


def track_candidate(D, cid, planes=PLANES, h=None, mu_sd=None):
    """-> dict(prob_native (sparse: idx, values), summary) for one candidate"""
    A = D["A"]; M = A[:3, :3]; res = plane_resolution(M); sp = [float(np.linalg.norm(M[:, c])) for c in range(3)]
    h = float(h or max(0.5, min(sp))); lab = D["cand"].astype(np.int32)
    origin, shape = grid_for(lab, cid, A, h)
    I = sample(D["swi"], A, origin, shape, h, 1)
    core = sample((lab == cid).astype(np.float32), A, origin, shape, h, 0) > 0.5
    if not core.any(): core = sample((lab == cid).astype(np.float32), A, origin, shape, h, 1) > 0.25
    others = (sample(((lab > 0) & (lab != cid)).astype(np.float32), A, origin, shape, h, 0) > 0.5) & ~core
    seg = sample(D["seg"].astype(np.float32), A, origin, shape, h, 0).astype(np.int32) if D["seg"] is not None else None
    brain = (sample(D["brain"].astype(np.float32), A, origin, shape, h, 0) > 0.5) if D["brain"] is not None else (I > 0)
    ves = (sample((D["vessels"] > 0).astype(np.float32), A, origin, shape, h, 0) > 0.5) if D["vessels"] is not None else None
    csf = ((seg == 24) | ((seg == 0) & brain)) if seg is not None else None
    nu = None
    if D["pial_sd"] is not None:
        sdm = sample(D["pial_sd"].astype(np.float32), A, origin, shape, h, 1); g = np.stack(np.gradient(sdm, h)); nrm = np.linalg.norm(g, axis=0)
        nu = np.where(nrm > 1e-6, g / np.maximum(nrm, 1e-6), 0.0)
    mu, sd = mu_sd or cortex_stats(D["swi"], D["seg"], D["brain"])
    z = (I - mu) / sd; d = sigmoid((-z - 1.5) / 0.5) * (I > 0)
    E = {p: plane_evidence(I, d, h, p) for p in planes}; W = weights(planes, res, nu, shape)
    e, u = fuse(E, W)
    domain = brain | core
    prob, mask, cls, G = reconstruct(e, u, core, others, domain, h)
    F = flags(mask, core, ves, csf, h)
    tr = trajectory(mask, origin, h)
    v3 = h ** 3
    summ = dict(cand_id=int(cid), grid_mm=round(h, 3), volume_mm3=round(float(mask.sum() * v3), 1), core_mm3=round(float(core.sum() * v3), 1),
                confident_mm3=round(float((cls == 2).sum() * v3), 1), uncertain_mm3=round(float((cls == 3).sum() * v3), 1),
                uncertain_share=round(float((cls == 3).sum() / max(mask.sum(), 1)), 3), mean_uncertainty=round(float(u[mask].mean()) if mask.any() else 0.0, 3),
                plane_weight_mean={p: round(float(W[p][mask].mean()) if mask.any() else 0.0, 3) for p in planes},
                plane_resolution_mm={p: round(res[p], 3) for p in planes}, geodesic_bounded=bool((G[mask] > GEO_MAX_MM - h).any()) if mask.any() else False,
                flags=F, trajectory=tr, planes=list(planes))
    # back to the native grid: probability (trilinear) inside the grid box
    Ai = np.linalg.inv(A); corners = np.array([[i, j, k] for i in (0, shape[0] - 1) for j in (0, shape[1] - 1) for k in (0, shape[2] - 1)]) * h + origin
    nv = (Ai[:3, :3] @ corners.T).T + Ai[:3, 3]; lo = np.maximum(np.floor(nv.min(0)).astype(int), 0); hi = np.minimum(np.ceil(nv.max(0)).astype(int) + 1, D["shape"])
    idx = np.indices(hi - lo).reshape(3, -1).T + lo; X = (A[:3, :3] @ idx.T).T + A[:3, 3]; g_ = (X - origin) / h
    pn = ndi.map_coordinates(prob, g_.T, order=1, mode="constant", cval=0.0)
    cn = ndi.map_coordinates(cls.astype(np.float32), g_.T, order=0, mode="constant", cval=0.0).astype(np.uint8)
    keep = pn >= 0.05
    return dict(idx=idx[keep], prob=pn[keep], cls=cn[keep], summary=summ)


def run(base, sid, write=True, planes=PLANES, cands=None):
    """track every candidate of a study -> dict(version, inputs, candidates); with write, review/ID_track3d{,_prob,_class}.nii.gz + .json"""
    import nibabel as nib
    D = load(base, sid); lab = D["cand"].astype(np.int32); ids = sorted(int(i) for i in np.unique(lab) if i > 0)
    if cands is not None: ids = [i for i in ids if i in set(int(c) for c in cands)]
    mu_sd = cortex_stats(D["swi"], D["seg"], D["brain"])
    P = np.zeros(D["shape"], np.float32); L = np.zeros(D["shape"], np.int16); C = np.zeros(D["shape"], np.uint8); out = {}
    for cid in ids:
        r = track_candidate(D, cid, planes, mu_sd=mu_sd); ii = tuple(r["idx"].T)
        better = r["prob"] > P[ii]; sel = tuple(a[better] for a in ii)
        P[sel] = r["prob"][better]; L[sel] = np.where(r["prob"][better] >= 0.5, cid, 0); C[sel] = np.where(r["prob"][better] >= 0.5, r["cls"][better], 0)
        out[str(cid)] = r["summary"]
    L[lab > 0] = lab[lab > 0]; C[lab > 0] = 1; P[lab > 0] = 1.0                    # the ridge cores are always kept as they are
    rec = dict(version=VERSION, study=sid, created=time.strftime("%Y-%m-%d %H:%M:%S"), inputs=D["inputs"], planes=list(planes),
               params=dict(sigmas_mm=SIGMAS_MM, margin_mm=MARGIN_MM, geodesic_max_mm=GEO_MAX_MM, p_confident=P_CONF, beta=BETA, dark_z=-1.5),
               classes={"1": "ridge core (ALBUS, unchanged)", "2": "confident extension", "3": "uncertain extension"},
               note="research reconstruction: a derived outline, never a label or a decision; ALBUS / 5 mm extent / NOX unchanged", candidates=out)
    if write:
        rd = os.path.join(base, "review"); S = nib.load(os.path.join(base, "data", f"{sid}_swi.nii"))
        for suf, arr, dt in (("", L, np.int16), ("_prob", np.round(P * 100).astype(np.uint8), np.uint8), ("_class", C, np.uint8)):
            p = os.path.join(rd, f"{sid}_track3d{suf}.nii.gz"); im = nib.Nifti1Image(arr.astype(dt), S.affine); im.set_data_dtype(dt)
            nib.save(im, p + ".tmp.nii.gz"); os.replace(p + ".tmp.nii.gz", p)
        jp = os.path.join(rd, f"{sid}_track3d.json")
        with open(jp + ".tmp", "w") as f: json.dump(rec, f, indent=1, default=lambda o: o.item() if hasattr(o, "item") else str(o))
        os.replace(jp + ".tmp", jp)
    rec["_arrays"] = dict(labels=L, prob=P, cls=C)
    return rec


def current(base, sid):
    """the stored reconstruction when its version and every input are unchanged, else None (stale outputs are never shown)"""
    jp = os.path.join(base, "review", f"{sid}_track3d.json")
    try:
        rec = json.load(open(jp))
        if rec.get("version") != VERSION: return None
        for k, v in INPUTS.items():
            p = os.path.join(base, v.format(sid=sid))
            if (k in rec["inputs"]) != os.path.exists(p) or (os.path.exists(p) and _sha(p) != rec["inputs"][k]): return None
        return rec
    except Exception: return None
