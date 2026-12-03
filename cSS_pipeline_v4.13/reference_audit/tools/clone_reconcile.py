"""clone_reconcile.py - P0 follow-up: reconcile the clone counterfactual with production before any conclusion is quoted.

READ-ONLY for the live project. Every detector run happens in a disposable clone outside the project. review/ and work/
are fingerprinted (sha256 of every file) before and after; the run stops if anything changed.

T1  arm A = production flags only (CSS_V53=1 CSS_ZONE2=1 CSS_CONF=1; every other CSS_* switch removed), pinned detector.
    Compared with the production review/<ID>_candidates / _excluded and work/<ID>_dropped: counts per list, one-to-one object
    matching by voxel overlap, core-mask Dice per object, rule per excluded object; manifest inputs (sha256) and build.
T2  ONE mark-to-object matching rule (MATCH_RULE below), applied identically to production cores, production extents,
    arm-A cores, arm-A extents and arm-B cores.
T3  per-mark reconciliation: recorded fate / reviewer replica / production core / production extent / arm A / arm B.
T4  five-class mark classification from the production masks (only studies whose arm A reproduces production), with a
    study-clustered bootstrap.
T5  per-rule / per-group / gate cost from arm B (CSS_KEEP_ALL=1 + CSS_SOFT_GATES=1) rows and the albus_rules predicates.

Marks are an incidental, candidate-anchored floor drawn during candidate review by one reader - not a reference standard.

Usage:
  python reference_audit/tools/clone_reconcile.py --base ~/Percival_project --out ~/PERCIVAL_P0_RUNS/reconcile \
      --workdir ~/PERCIVAL_P0_RUNS/reconcile_clones --python ~/miniforge3/envs/css/bin/python [--studies A,B] [--pensieve /Volumes/Percival/PERCIVAL_VAULT]
"""
import argparse
import csv
import glob
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
PKG = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(PKG, "scripts"))
sys.path.insert(0, os.path.join(PKG, "unified_engine"))
import albus_rules as AR  # noqa: E402

PROD_FLAGS = {"CSS_V53": "1", "CSS_ZONE2": "1", "CSS_CONF": "1"}
ARM_B_FLAGS = dict(PROD_FLAGS, CSS_KEEP_ALL="1", CSS_SOFT_GATES="1")
PENFILL_FROM = "2026-11-28 02:21:41"          # review_web.py 53e106b: pen fate uses the enclosed area from this commit on
CENTROID_MM = 5.0
SEED = 20261203
N_BOOT = 2000
MATCH_RULE = ("All geometry in the reviewer's canonical grid (nibabel as_closest_canonical of data/<ID>_swi.nii; mark points are "
              "stored in that grid). Footprint F: rect = every voxel of the box spanned by the two corner points (floor / ceil); pen with "
              ">= 3 points = the closed polyline rasterised at 1/2-voxel steps plus its hole-filled inside on the drawn slice; otherwise the "
              "points. D = F dilated once with the 6-connected structuring element. An object O matches the mark if |O & D| >= 1 voxel "
              f"OR the distance between the world-mm centroids of O and F is <= {CENTROID_MM:g} mm. No subsampling.")
CLASSES = ("shown_core", "generated_extent_incomplete", "rule_only", "gate_only", "not_generated")


# ----------------------------------------------------------------------------------------------------------- basics
def sha_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def fingerprint(base, dirs=("review", "work")):
    fp = {}
    for d in dirs:
        for root, _, files in os.walk(os.path.join(base, d)):
            for fn in files:
                p = os.path.join(root, fn)
                fp[os.path.relpath(p, base)] = sha_file(p)
    return fp


def rows(p):
    if not p or not os.path.exists(p):
        return []
    with open(p, newline="") as f:
        return list(csv.DictReader(f))


def jread(p):
    try:
        with open(p) as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def rule_id(r):
    return str(r.get("rule_version") or "").split("@")[0]


# ----------------------------------------------------------------------------------------------------------- geometry
class Grid:
    """the reviewer's canonical grid of one study (from its SWI header) + loaders onto it"""

    def __init__(self, swi_path):
        import nibabel as nib
        self.nib = nib
        self.native = nib.load(swi_path)
        self.can = nib.as_closest_canonical(self.native)
        self.shape = tuple(int(x) for x in self.can.shape[:3])
        self.affine = self.can.affine

    def load(self, p):
        if not p or not os.path.exists(p):
            return None
        im = self.nib.load(p)
        if im.shape[:3] != self.native.shape[:3] or not np.allclose(im.affine, self.native.affine, atol=1e-3):
            from nibabel.processing import resample_from_to
            return np.asarray(resample_from_to(im, (self.shape, self.affine), order=0).dataobj).astype(np.int32)
        return np.asarray(self.nib.as_closest_canonical(im).dataobj).astype(np.int32)

    def world(self, ijk):
        ijk = np.asarray(ijk, float).reshape(-1, 3)
        return (self.affine[:3, :3] @ ijk.T).T + self.affine[:3, 3]


def _strokes(mark):
    try:
        st = json.loads(mark.get("points") or "[]")
    except ValueError:
        st = []
    return [s for s in st if isinstance(s, list) and s]


def _pen_fill(strokes, plane, pts, shape):
    from scipy import ndimage as ndi
    shp = np.array(shape)
    R = np.zeros(tuple(shp), bool)
    ax = {"sagittal": 0, "coronal": 1, "axial": 2}.get(plane)
    if ax is None:
        flat = [a for a in range(3) if np.ptp(pts[:, a]) < 0.5]
        ax = flat[0] if flat else None
    for st in strokes:
        q = np.array(st, float).reshape(-1, 3)
        if len(q) < 2:
            continue
        q = np.vstack([q, q[:1]])
        for a_, b_ in zip(q[:-1], q[1:]):
            n = int(np.ceil(np.abs(b_ - a_).max() * 2)) + 1
            for t in np.linspace(0, 1, n):
                R[tuple(np.clip(np.round(a_ + t * (b_ - a_)).astype(int), 0, shp - 1))] = True
    if ax is not None:
        k = int(np.clip(round(float(np.median(pts[:, ax]))), 0, shp[ax] - 1))
        sl = [slice(None)] * 3
        sl[ax] = k
        R[tuple(sl)] = ndi.binary_fill_holes(R[tuple(sl)])
    g = np.argwhere(R)
    return g if len(g) else pts


def footprint(mark, shape, mode="unified"):
    """voxel coordinates (canonical grid) of the mark footprint. mode 'unified' = MATCH_RULE; mode 'reviewer' = what
    review_web.py did when the mark was saved (rect box and pen fill subsampled to ~4000 points; pen fill only from
    PENFILL_FROM on)."""
    strokes = _strokes(mark)
    pts = np.array([q for st in strokes for q in st if isinstance(q, (list, tuple)) and len(q) == 3], float).reshape(-1, 3)
    if not len(pts):
        try:
            pts = np.array([[float(mark["can_i"]), float(mark["can_j"]), float(mark["can_k"])]])
        except (KeyError, TypeError, ValueError):
            return np.zeros((0, 3), int)
    shp = np.array(shape)
    sub = mode == "reviewer"
    if (mark.get("shape") or "") == "rect" and len(pts) == 2:
        lo, hi = np.floor(pts.min(0)).astype(int), np.ceil(pts.max(0)).astype(int)
        g = np.mgrid[lo[0]:hi[0] + 1, lo[1]:hi[1] + 1, lo[2]:hi[2] + 1].reshape(3, -1).T
        fp = g[:: max(1, len(g) // 4000)] if sub else g
    elif (mark.get("shape") or "") == "pen" and len(pts) >= 3 and (not sub or str(mark.get("time") or "") >= PENFILL_FROM):
        g = _pen_fill(strokes, (mark.get("plane") or "").strip().lower(), pts, shape)
        fp = g[:: max(1, len(g) // 4000)] if sub else g
    else:
        fp = pts
    return np.clip(np.round(np.asarray(fp, float)).astype(int), 0, shp - 1)


def match(fp, lab, grid, centroid_mm=CENTROID_MM, centroids=None):
    """-> {object id: 'overlap' | 'centroid'} for one label volume (canonical grid) under MATCH_RULE"""
    from scipy import ndimage as ndi
    if lab is None or not len(fp):
        return {}
    M = np.zeros(lab.shape, bool)
    M[tuple(fp.T)] = True
    D = ndi.binary_dilation(M)
    out = {int(i): "overlap" for i in np.unique(lab[D]) if i > 0}
    if centroid_mm:
        fc = grid.world(fp.mean(0))[0]
        C = centroids if centroids is not None else label_centroids(lab, grid)
        for i, c in C.items():
            if i not in out and float(np.linalg.norm(c - fc)) <= centroid_mm:
                out[i] = "centroid"
    return out


def label_centroids(lab, grid):
    from scipy import ndimage as ndi
    ids = [int(i) for i in np.unique(lab) if i > 0]
    if not ids:
        return {}
    c = ndi.center_of_mass(np.ones(lab.shape), lab, ids)
    return {i: grid.world(ci)[0] for i, ci in zip(ids, c)}


def reviewer_replica(fp, L, shape):
    """the reviewer's own rule at save time: 1-voxel dilation, overlap only, all three lists"""
    from scipy import ndimage as ndi
    out = dict(shown=[], excl=[], gate=False)
    if not len(fp):
        return out
    M = np.zeros(shape, bool)
    M[tuple(fp.T)] = True
    D = ndi.binary_dilation(M)
    if L.get("shown") is not None:
        out["shown"] = sorted(int(i) for i in np.unique(L["shown"][D]) if i > 0)
    if L.get("excl") is not None:
        out["excl"] = sorted(int(i) for i in np.unique(L["excl"][D]) if i > 0)
    if L.get("drop") is not None:
        out["gate"] = bool((L["drop"][D] > 0).any())
    return out


def cat_of(shown, excl, gate):
    return "shown" if shown else ("excluded" if excl else ("gate" if gate else "none"))


def recorded_cat(text):
    t = str(text or "")
    shown = t.startswith("overlaps shown candidate") or "overlaps shown candidate" in t.split(";")[0]
    return cat_of(shown, re.findall(r"excluded object (\d+)", t), "generation gate" in t)


def dice(a, b):
    s = int(a.sum()) + int(b.sum())
    return 1.0 if s == 0 else 2.0 * int((a & b).sum()) / s


# ----------------------------------------------------------------------------------------------------------- study sets
def study_sets(grid, rv, wk, extent=True):
    """label volumes + rows of one detector output folder (production or clone)"""
    sid = grid.sid
    S = dict(shown=grid.load(os.path.join(rv, f"{sid}_candidates.nii.gz")), excl=grid.load(os.path.join(rv, f"{sid}_excluded.nii.gz")),
             drop=grid.load(os.path.join(wk, f"{sid}_dropped.nii.gz")),
             extent=grid.load(os.path.join(rv, f"{sid}_candidates_extent.nii.gz")) if extent else None,
             shown_rows={str(r.get("cand_id")): r for r in rows(os.path.join(rv, f"{sid}_candidates.csv"))},
             excl_rows={str(r.get("excl_id")): r for r in rows(os.path.join(rv, f"{sid}_excluded.csv"))},
             drop_rows={str(r.get("drop_id")): r for r in rows(os.path.join(wk, f"{sid}_dropped.csv"))})
    S["centroids"] = {k: label_centroids(S[k], grid) for k in ("shown", "excl", "drop", "extent") if S[k] is not None}
    return S


def fate(fp, S, grid):
    """unified-rule matches against the core lists (+ extent) of one output set"""
    m = {k: match(fp, S[k], grid, centroids=S["centroids"].get(k)) for k in ("shown", "excl", "drop", "extent") if S.get(k) is not None}
    excl_rules = sorted({rule_id(S["excl_rows"].get(str(i), {})) or "?" for i in m.get("excl", {})})
    gates = sorted({(S["drop_rows"].get(str(i), {}) or {}).get("gate_id") or "?" for i in m.get("drop", {})})
    return dict(shown=sorted(m.get("shown", {})), excl=sorted(m.get("excl", {})), excl_rules=excl_rules, drop=sorted(m.get("drop", {})), gates=gates,
                extent=sorted(m.get("extent", {})), via_centroid=sum(1 for k in m for v in m[k].values() if v == "centroid"),
                cat=cat_of(m.get("shown"), m.get("excl"), m.get("drop")))


def fate_text(f):
    parts = []
    if f["shown"]:
        parts.append("shown " + ",".join(map(str, f["shown"])))
    if f["excl"]:
        parts.append("excluded " + ",".join(map(str, f["excl"])) + " (" + "|".join(f["excl_rules"]) + ")")
    if f["drop"]:
        parts.append("gate " + "|".join(f["gates"]))
    return "; ".join(parts) or "none"


# ----------------------------------------------------------------------------------------------------------- arm B objects
def arm_b_objects(grid, rv, wk, ctx_prod):
    """all arm-B objects (CSS_KEEP_ALL=1 + CSS_SOFT_GATES=1) with the production-equivalent fate and every firing rule"""
    sid = grid.sid
    lab = grid.load(os.path.join(rv, f"{sid}_candidates.nii.gz"))
    objs = {}
    act = AR.active_rules(ctx_prod)
    for r in rows(os.path.join(rv, f"{sid}_candidates.csv")):
        P = AR.predicates(r, ctx_prod)
        soft = str(r.get("soft_gate_fail") or "")
        fired = {x for x in act if P.get(x)}
        unknown = {x for x in act if P.get(x) is None}
        prod = "SOFT:" + soft if soft else (AR.first_match(r, ctx_prod, unknown="false") or "")
        objs[str(r.get("cand_id"))] = dict(soft=soft, fired=fired, unknown=unknown, prod=prod)
    hard = grid.load(os.path.join(wk, f"{sid}_dropped.nii.gz"))
    hard_rows = {str(r.get("drop_id")): r for r in rows(os.path.join(wk, f"{sid}_dropped.csv"))}
    return dict(lab=lab, objs=objs, hard=hard, hard_rows=hard_rows,
                centroids=label_centroids(lab, grid) if lab is not None else {}, hard_centroids=label_centroids(hard, grid) if hard is not None else {})


def arm_b_fate(fp, B, grid):
    m = match(fp, B["lab"], grid, centroids=B["centroids"])
    h = match(fp, B["hard"], grid, centroids=B["hard_centroids"]) if B["hard"] is not None else {}
    hit = [B["objs"].get(str(i)) for i in m if str(i) in B["objs"]]
    shown = [o for o in hit if not o["prod"]]
    rule = [o for o in hit if o["prod"] and not o["soft"]]
    soft = [o for o in hit if o["soft"]]
    hard_g = sorted({(B["hard_rows"].get(str(i), {}) or {}).get("gate_id") or "?" for i in h})
    return dict(ids=sorted(m), hits=hit, cat=cat_of(shown, rule, soft or hard_g), hard_gates=hard_g,
                text="; ".join(x for x in ("shown %d" % len(shown) if shown else "", "rule " + "|".join(sorted({o["prod"] for o in rule})) if rule else "",
                                           "soft " + "|".join(sorted({o["soft"] for o in soft})) if soft else "", "hard " + "|".join(hard_g) if hard_g else "") if x) or "none")


# ----------------------------------------------------------------------------------------------------------- clones
def clone_inputs(base, sid, dest, pensieve=None):
    """copy the detector inputs of one study into dest. Source: the project, or (MRI moved to the Pensieve drive) the
    study's own write-once version folder, every file checked against the SHA-256 in review/<ID>_pensieve.json."""
    n, src = 0, "project"
    marker = jread(os.path.join(base, "review", f"{sid}_pensieve.json"))
    use_p = not os.path.exists(os.path.join(base, "data", f"{sid}_swi.nii")) and marker and marker.get("vault_rel")
    if use_p:
        if not pensieve or not os.path.isdir(pensieve):
            raise FileNotFoundError("blocked: drive not mounted")
        root = os.path.join(pensieve, marker["vault_rel"])
        files = marker.get("files")
        files = json.loads(files.replace("'", '"')) if isinstance(files, str) else files
        for f in files or []:
            rel = f.get("rel", "")
            if not (rel.startswith(f"data/{sid}_") or rel.startswith(f"work/{sid}_") or rel.startswith(f"synthseg/{sid}_")):
                continue
            s = os.path.join(root, rel)
            if not os.path.isfile(s):
                raise FileNotFoundError(f"blocked: {rel} missing on the drive")
            d = os.path.join(dest, rel)
            os.makedirs(os.path.dirname(d), exist_ok=True)
            shutil.copy2(s, d)
            if f.get("sha256") and sha_file(d) != f["sha256"]:
                raise ValueError(f"blocked: {rel} SHA-256 differs from the Pensieve marker")
            n += 1
        src = "pensieve (sha256-verified)"
    for pat in ([] if use_p else [f"data/{sid}_*", f"work/{sid}_*", f"synthseg/{sid}_*"]) + [f"review/{sid}_qc.json", f"review/{sid}_manifest.json"]:
        for p in glob.glob(os.path.join(base, pat)):
            if os.path.isfile(p):
                d = os.path.join(dest, os.path.relpath(p, base))
                os.makedirs(os.path.dirname(d), exist_ok=True)
                if not (sys.platform == "darwin" and subprocess.run(["cp", "-c", p, d], capture_output=True).returncode == 0):
                    shutil.copy2(p, d)
                n += 1
    os.makedirs(os.path.join(dest, "review"), exist_ok=True)
    return n, src


def prod_work_dir(base, sid, pensieve, work):
    """production work/ folder of a study: the project, or - when its work files moved to the Pensieve drive - a local
    copy of the study's own work/<ID>_dropped.* from its write-once version folder, SHA-256-checked against the marker"""
    if os.path.exists(os.path.join(base, "work", f"{sid}_dropped.nii.gz")):
        return os.path.join(base, "work")
    marker = jread(os.path.join(base, "review", f"{sid}_pensieve.json")) or {}
    if not marker.get("vault_rel") or not pensieve or not os.path.isdir(pensieve):
        return os.path.join(base, "work")
    dest = os.path.join(work, f"{sid}_prodwork", "work")
    os.makedirs(dest, exist_ok=True)
    for f in marker.get("files") or []:
        rel = f.get("rel", "")
        if rel in (f"work/{sid}_dropped.nii.gz", f"work/{sid}_dropped.csv"):
            d = os.path.join(dest, os.path.basename(rel))
            shutil.copy2(os.path.join(pensieve, marker["vault_rel"], rel), d)
            if f.get("sha256") and sha_file(d) != f["sha256"]:
                raise ValueError(f"blocked: {rel} SHA-256 differs from the Pensieve marker")
    return dest


def run_arm(base, sid, work, flags, py, det, args, pensieve, timeout):
    tmp = os.path.join(work, f"{sid}_{'B' if flags.get('CSS_KEEP_ALL') else 'A'}")
    shutil.rmtree(tmp, ignore_errors=True)
    n, src = clone_inputs(base, sid, tmp, pensieve)
    env = {k: v for k, v in os.environ.items() if not k.startswith("CSS_")}
    env.update(flags, CSS_BASE=tmp, PYTHONWARNINGS="ignore")
    t0 = time.time()
    r = subprocess.run(["nice", "-n", "10", py, det] + list(args), env=env, capture_output=True, text=True, timeout=timeout)
    return dict(dir=tmp, rc=r.returncode, seconds=round(time.time() - t0, 1), n_inputs=n, source=src,
                err=(r.stderr or r.stdout)[-300:] if r.returncode else "")


def clone_extent(tmp, sid):
    from uengine.imaging import refine as RF
    try:
        RF.run(tmp, sid, write=True)
        return "ok"
    except Exception as e:  # noqa: BLE001
        return f"failed: {type(e).__name__}: {e}"


# ----------------------------------------------------------------------------------------------------------- T1 parity
def parity(grid, P, A):
    out = dict(lists={}, pass_=True, notes=[])
    for k in ("shown", "excl", "drop"):
        a, b = P[k], A[k]
        if a is None and b is None:
            out["lists"][k] = dict(n_prod=0, n_clone=0)
            continue
        if a is None or b is None:
            out["lists"][k] = dict(missing="production" if a is None else "clone"); out["pass_"] = False
            continue
        ia = [int(i) for i in np.unique(a) if i > 0]
        ib = [int(i) for i in np.unique(b) if i > 0]
        pairs, dices, unmatched = {}, [], 0
        for i in ia:
            m = a == i
            ov = b[m]
            ov = ov[ov > 0]
            if not len(ov):
                unmatched += 1
                continue
            j = int(np.bincount(ov).argmax())
            pairs[i] = j
            dices.append(dice(m, b == j))
        rows_a = P["excl_rows"] if k == "excl" else (P["drop_rows"] if k == "drop" else {})
        rows_b = A["excl_rows"] if k == "excl" else (A["drop_rows"] if k == "drop" else {})
        key = (lambda r: rule_id(r) + "|" + str(r.get("reason", "")).split(" (")[0]) if k == "excl" else (lambda r: str(r.get("gate_id") or r.get("reason") or ""))
        reason_diff = sum(1 for i, j in pairs.items() if k != "shown" and key(rows_a.get(str(i), {})) != key(rows_b.get(str(j), {})))
        one_to_one = len(set(pairs.values())) == len(pairs)
        exact = all(d == 1.0 for d in dices)
        ok = len(ia) == len(ib) and unmatched == 0 and one_to_one and exact and reason_diff == 0
        out["lists"][k] = dict(n_prod=len(ia), n_clone=len(ib), unmatched_prod=unmatched, one_to_one=one_to_one,
                               dice_min=round(min(dices), 4) if dices else None, dice_median=round(float(np.median(dices)), 4) if dices else None,
                               n_dice_below_1=sum(1 for d in dices if d < 1.0), reason_mismatch=reason_diff,
                               mask_dice_union=round(dice(a > 0, b > 0), 4), ok=ok)
        out["pass_"] = out["pass_"] and ok
    if P.get("extent") is not None and A.get("extent") is not None:
        out["extent_union_dice"] = round(dice(P["extent"] > 0, A["extent"] > 0), 4)
    return out


def input_check(base, sid, man, clone_dir):
    """manifest-recorded input sha256 vs the files the clone actually used"""
    res = {}
    for k, v in ((man.get("detect") or {}).get("inputs") or {}).items():
        if not isinstance(v, dict) or not v.get("sha256"):
            continue
        rel = os.path.join(os.path.basename(os.path.dirname(v["path"])), os.path.basename(v["path"])) if v.get("path") else ""
        cp = os.path.join(clone_dir, rel) if rel else ""
        res[k] = "same" if cp and os.path.exists(cp) and sha_file(cp) == v["sha256"] else ("missing" if not cp or not os.path.exists(cp) else "DIFFERENT")
        res[k + "_file"] = rel
    return res


DETECTOR_FILES = ("scripts/detect_css.py", "scripts/css_common.py", "scripts/css_qc.py", "scripts/css_shape.py")
ENV_KEYS = ("python", "numpy", "scipy", "nibabel", "pandas", "skimage", "freesurfer")


def detector_same(build, pinned="HEAD"):
    """True / False / None (unknown): are detect_css.py and the modules it imports identical between the production build
    commit and the pinned detector?"""
    c = str(build or "").split()[0] if build else ""
    if not c:
        return None
    r = subprocess.run(["git", "-C", PKG, "diff", "--quiet", c, pinned, "--"] + list(DETECTOR_FILES), capture_output=True)
    return {0: True, 1: False}.get(r.returncode)


# ----------------------------------------------------------------------------------------------------------- statistics
def boot(per_study, stat, n=N_BOOT, seed=SEED):
    """study-clustered percentile bootstrap. per_study: list of per-study records; stat(list) -> float"""
    rng = np.random.default_rng(seed)
    k = len(per_study)
    if k == 0:
        return [None, None]
    vals = []
    for _ in range(n):
        s = [per_study[i] for i in rng.integers(0, k, k)]
        v = stat(s)
        if v is not None and np.isfinite(v):
            vals.append(v)
    if not vals:
        return [None, None]
    return [round(float(np.percentile(vals, 2.5)), 4), round(float(np.percentile(vals, 97.5)), 4)]


def five_class(m):
    """m: per-mark record with production unified fates (core 'P', extent in P['extent'])"""
    P = m["P"]
    if P["shown"]:
        return "shown_core"
    if P["extent"]:
        return "generated_extent_incomplete"
    if P["excl"]:
        return "rule_only"
    if P["drop"]:
        return "gate_only"
    return "not_generated"


def costs(studies, groups):
    """T5 from arm-B objects. studies: list of dict(study, objs{id: o}, marks[list of arm-B hit lists, only for marks not shown/extent])"""
    act = sorted({r for s in studies for o in s["objs"].values() for r in o["fired"] | o["unknown"]}, key=lambda r: AR.ORDER.index(r) if r in AR.ORDER else 99)
    arms = {f"rule:{r}": {r} for r in act}
    arms.update({f"group:{g}": set(rs) for g, rs in groups.items()})

    def per_study(s, rules, gates):
        def back(o):
            if o["soft"] and not gates:
                return False
            if not o["fired"]:
                return bool(o["soft"]) and gates                    # gate-only object
            return bool(rules) and o["fired"] <= rules and (gates or not o["soft"])
        objs = [o for o in s["objs"].values() if o["prod"]]          # objects production does not show
        extra = sum(1 for o in objs if back(o))
        rec = sum(1 for hits in s["marks"] if any(back(o) for o in hits if o["prod"]))
        return dict(extra=extra, rec=rec)

    def summ(rules, gates):
        ps = [per_study(s, rules, gates) for s in studies]
        n = max(1, len(studies))
        R = lambda L: (100.0 * sum(x["rec"] for x in L) / sum(x["extra"] for x in L)) if sum(x["extra"] for x in L) else None  # noqa: E731
        return dict(marks_recovered=sum(x["rec"] for x in ps), extra_objects=sum(x["extra"] for x in ps),
                    extra_objects_per_study=round(sum(x["extra"] for x in ps) / n, 2),
                    marks_per_100_extra_objects=None if R(ps) is None else round(R(ps), 2),
                    marks_per_100_ci95=boot(ps, R), extra_per_study_ci95=boot(ps, lambda L: sum(x["extra"] for x in L) / len(L)))
    out = {a: summ(rs, False) for a, rs in arms.items()}
    out["gates_only (all generation gates soft, rules on)"] = summ(set(), True)
    out["all_rules_off (gates on)"] = summ(set(AR.ORDER), False)
    out["all_rules_and_gates_off"] = summ(set(AR.ORDER), True)
    return out


# ----------------------------------------------------------------------------------------------------------- main
def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default=os.environ.get("CSS_BASE", os.path.expanduser("~/Percival_project")))
    ap.add_argument("--out", required=True)
    ap.add_argument("--workdir", required=True)
    ap.add_argument("--python", default=sys.executable)
    ap.add_argument("--detector", default=os.path.join(PKG, "scripts", "detect_css.py"))
    ap.add_argument("--studies", default="")
    ap.add_argument("--pensieve", default="/Volumes/Percival/PERCIVAL_VAULT")
    ap.add_argument("--p0-fates", default="", help="clone_mark_fates.csv of the first clone run (for the comparison column)")
    ap.add_argument("--timeout", type=int, default=2400)
    ap.add_argument("--keep-clones", action="store_true")
    a = ap.parse_args(argv)
    B = os.path.realpath(os.path.expanduser(a.base))
    W = os.path.realpath(os.path.expanduser(a.workdir))
    O = os.path.realpath(os.path.expanduser(a.out))
    for p in (W, O):
        if p == B or p.startswith(B + os.sep):
            sys.exit("refusing: --out / --workdir must be outside the project")
    os.makedirs(W, exist_ok=True)
    os.makedirs(O, exist_ok=True)
    rv = os.path.join(B, "review")
    det_sha = sha_file(a.detector)
    mark_files = sorted(glob.glob(os.path.join(rv, "Study-*_missed_by_*.csv")))
    marks_by = {}
    for p in mark_files:
        sid = os.path.basename(p).split("_missed_by_")[0]
        for m in rows(p):
            if m.get("status") == "active":
                marks_by.setdefault(sid, []).append(m)
    studies = a.studies.split(",") if a.studies else sorted(marks_by)
    p0 = {(r["study"], r["missed_id"]): r for r in rows(a.p0_fates)}
    print(f"clone_reconcile: {len(studies)} studies, detector {det_sha[:16]}; fingerprinting review/ + work/ ...", flush=True)
    fp0 = fingerprint(B)
    T1, recon, per_study_marks, costs_in = [], [], [], []
    for sid in studies:
        man = jread(os.path.join(rv, f"{sid}_manifest.json")) or {}
        args = (man.get("detect") or {}).get("args") or [sid, "-2.5", "85", "3"]
        rec = dict(study=sid, production_build=((man.get("detect") or {}).get("environment") or {}).get("build", ""),
                   production_run_at=(man.get("detect") or {}).get("run_at"), pinned_detector_sha256=det_sha[:16])
        try:
            rA = run_arm(B, sid, W, PROD_FLAGS, a.python, a.detector, args, a.pensieve, a.timeout)
        except (FileNotFoundError, ValueError) as e:
            rec.update(status=str(e)); T1.append(rec); print(sid, rec["status"], flush=True)
            for m in marks_by.get(sid, []):
                recon.append(dict(study=sid, missed_id=m.get("missed_id"), recorded_fate=(m.get("detector_fate") or "")[:90], explanation=str(e)))
            continue
        rec.update(source=rA["source"], armA_seconds=rA["seconds"], armA_rc=rA["rc"])
        if rA["rc"]:
            rec.update(status="arm A detector failed: " + rA["err"]); T1.append(rec); continue
        rec["armA_extent"] = clone_extent(rA["dir"], sid)
        cm = jread(os.path.join(rA["dir"], "review", f"{sid}_manifest.json")) or {}
        rec["clone_build"] = ((cm.get("detect") or {}).get("environment") or {}).get("build", "")
        rec["detector_code_same_as_pinned"] = detector_same(rec["production_build"])
        pe, ce = (man.get("detect") or {}).get("environment") or {}, (cm.get("detect") or {}).get("environment") or {}
        rec["environment_differences"] = {k: [pe.get(k), ce.get(k)] for k in ENV_KEYS if pe.get(k) != ce.get(k)}
        rec["parameters_same"] = ((man.get("detect") or {}).get("parameters") or {}) == ((cm.get("detect") or {}).get("parameters") or {})
        rec["inputs_vs_production_manifest"] = input_check(B, sid, man, rA["dir"])
        swi = os.path.join(B, "data", f"{sid}_swi.nii")
        grid = Grid(swi if os.path.exists(swi) else os.path.join(rA["dir"], "data", f"{sid}_swi.nii"))
        grid.sid = sid
        P = study_sets(grid, rv, prod_work_dir(B, sid, a.pensieve, W))
        A = study_sets(grid, os.path.join(rA["dir"], "review"), os.path.join(rA["dir"], "work"))
        par = parity(grid, P, A)
        rec.update(parity=par["lists"], extent_union_dice=par.get("extent_union_dice"), parity_pass=par["pass_"])
        inp_bad = [k for k, v in rec["inputs_vs_production_manifest"].items() if v == "DIFFERENT"]
        work_rewritten = []
        for f in ("dropped.nii.gz", "dark.nii.gz", "seg_swispace.nii.gz"):
            p = os.path.join(B, "work", f"{sid}_{f}")
            if os.path.exists(p) and rec["production_run_at"] and time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(os.stat(p).st_mtime)) > rec["production_run_at"][:19]:
                work_rewritten.append(f)
        rec["work_files_newer_than_detection"] = work_rewritten
        rec["status"] = "PASS" if par["pass_"] else ("FAIL: input difference (" + ",".join(inp_bad) + ")" if inp_bad else "FAIL")
        rB = run_arm(B, sid, W, ARM_B_FLAGS, a.python, a.detector, args, a.pensieve, a.timeout)
        rec.update(armB_seconds=rB["seconds"], armB_rc=rB["rc"])
        ctx = AR.context_from_records(man, jread(os.path.join(rv, f"{sid}_qc.json")))
        ctx_prod = AR.Context(**{**ctx.__dict__, "keep_all": False})
        Bo = arm_b_objects(grid, os.path.join(rB["dir"], "review"), os.path.join(rB["dir"], "work"), ctx_prod) if not rB["rc"] else None
        prod_mtime = max(os.stat(p).st_mtime for p in (os.path.join(rv, f"{sid}_candidates.nii.gz"), os.path.join(rv, f"{sid}_excluded.nii.gz"),
                                                        os.path.join(B, "work", f"{sid}_dropped.nii.gz")) if os.path.exists(p))
        study_marks = []
        for m in marks_by.get(sid, []):
            fu = footprint(m, grid.shape, "unified")
            fr = footprint(m, grid.shape, "reviewer")
            rep = reviewer_replica(fr, P, grid.shape)
            rep_cat = cat_of(rep["shown"], rep["excl"], rep["gate"])
            fP = fate(fu, P, grid)
            fA = fate(fu, A, grid)
            fB = arm_b_fate(fu, Bo, grid) if Bo else None
            rc = recorded_cat(m.get("detector_fate"))
            cats = [rc, fP["cat"], fA["cat"]] + ([fB["cat"]] if fB else [])
            agree = len(set(cats)) == 1
            mt = str(m.get("time") or "")
            if agree:
                why = ""
            elif rc != rep_cat:
                why = "input_difference" if time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(prod_mtime)) > mt else "unexplained"
            elif rep_cat != fP["cat"]:
                why = "matching_rule"
            elif fP["cat"] != fA["cat"]:
                why = "detector_version" if rec["detector_code_same_as_pinned"] is False else ("input_difference" if inp_bad or work_rewritten else "unexplained")
            elif fB and fA["cat"] != fB["cat"]:
                hg = [g for g in fB["hard_gates"] if g[:2] in ("G0", "G4")]
                why = "soft_gate_hard_drop(" + "/".join(hg) + ")" if hg else "unexplained"
            else:
                why = "unexplained"
            p0r = p0.get((sid, str(m.get("missed_id"))))
            p0_err = ""
            if p0r and _p0_cat(p0r) != rc:
                old = p0_matcher_cat(m, Bo, rB["dir"], sid) if Bo else None
                if fB and rc == "gate" and _p0_cat(p0r) == "none" and fB["hard_gates"]:
                    p0_err = "soft_gate_hard_drop(" + "/".join(fB["hard_gates"]) + "): the P0 run read only arm-B candidates, not the hard drops"
                elif _p0_cat(p0r) == fP["cat"] and why == "matching_rule":
                    p0_err = "matching_rule: the P0 fate equals MATCH_RULE on production; the recorded fate came from the reviewer's subsampled footprint"
                elif old is not None and old == _p0_cat(p0r) and fB and fB["cat"] == rc:
                    p0_err = "matching_rule: the P0 matcher (canonical 3-D points read as native 2-D voxels) reproduces the P0 fate on this arm-B output; MATCH_RULE gives the recorded category"
                else:
                    p0_err = f"not reproduced (P0 matcher now: {old}; arm B now: {fB['cat'] if fB else None})"
            elif not p0r:
                p0_err = "not in the P0 run"
            row = dict(study=sid, missed_id=m.get("missed_id"), shape=m.get("shape"), recorded_fate=(m.get("detector_fate") or "")[:90],
                       recorded_cat=rc, reviewer_replica_cat=rep_cat, production_core=fate_text(fP), production_extent=",".join(map(str, fP["extent"])) or "none",
                       armA_core=fate_text(fA), armA_extent=",".join(map(str, fA["extent"])) or "none", armB=fB["text"] if fB else "arm B failed",
                       matches_via_centroid_only=fP["via_centroid"], agree="yes" if agree else "no", explanation=why,
                       p0_clone_fate=(p0r or {}).get("clone_first_rules", ""),
                       p0_clone_error=p0_err)
            row["five_class"] = five_class(dict(P=fP))
            row["rules"] = "|".join(fP["excl_rules"]) if row["five_class"] == "rule_only" else ""
            row["gates"] = "|".join(fP["gates"]) if row["five_class"] == "gate_only" else ""
            recon.append(row)
            study_marks.append(dict(row=row, B=fB))
        if par["pass_"]:
            per_study_marks.append(dict(study=sid, classes=[x["row"]["five_class"] for x in study_marks]))
            if Bo:
                costs_in.append(dict(study=sid, objs=Bo["objs"],
                                     marks=[x["B"]["hits"] for x in study_marks if x["B"] and x["row"]["five_class"] not in ("shown_core", "generated_extent_incomplete")]))
        T1.append(rec)
        print(f"{sid}: {rec['status']} (A {rA['seconds']} s, B {rB['seconds']} s), {len(study_marks)} marks", flush=True)
        if not a.keep_clones:
            for d in (rA["dir"], rB["dir"], os.path.join(W, f"{sid}_prodwork")):
                shutil.rmtree(d, ignore_errors=True)
    fp1 = fingerprint(B)
    changed = sorted(k for k in set(fp0) | set(fp1) if fp0.get(k) != fp1.get(k))
    # ------------------------------------------------------------------ outputs
    n_pass = sum(1 for r in T1 if r.get("status") == "PASS")
    armA = dict(tool="clone_reconcile/1.0", run_at=time.strftime("%Y-%m-%d %H:%M:%S"), pinned_detector_sha256=det_sha[:16], production_flags=PROD_FLAGS,
                n_studies=len(T1), n_pass=n_pass, n_fail=sum(1 for r in T1 if str(r.get("status", "")).startswith("FAIL")),
                n_blocked=sum(1 for r in T1 if str(r.get("status", "")).startswith("blocked")),
                pass_rule="same object count per list (shown / excluded / gate-dropped), every production object matched one-to-one by voxel overlap, "
                          "core Dice == 1.0 for every object, same rule id + reason for every excluded object and gate id for every dropped object",
                live_fingerprint=dict(files=len(fp0), changed=len(changed), changed_files=changed[:20]), per_study=T1)
    with open(os.path.join(O, "clone_parity_armA.json"), "w") as f:
        json.dump(armA, f, indent=1, default=str)
    cols = ["study", "status", "source", "production_build", "pinned_detector_sha256", "clone_build", "n_shown_prod", "n_shown_clone", "n_excl_prod",
            "n_excl_clone", "n_drop_prod", "n_drop_clone", "dice_min_shown", "dice_min_excl", "reason_mismatch_excl", "extent_union_dice", "inputs_different",
            "work_files_newer_than_detection"]
    with open(os.path.join(O, "clone_parity_armA.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        for r in T1:
            p = r.get("parity") or {}
            g = lambda k, x: (p.get(k) or {}).get(x)  # noqa: E731
            w.writerow(dict(study=r["study"], status=r.get("status"), source=r.get("source", ""), production_build=str(r.get("production_build", ""))[:12],
                            pinned_detector_sha256=r.get("pinned_detector_sha256"), clone_build=str(r.get("clone_build", ""))[:12],
                            n_shown_prod=g("shown", "n_prod"), n_shown_clone=g("shown", "n_clone"), n_excl_prod=g("excl", "n_prod"), n_excl_clone=g("excl", "n_clone"),
                            n_drop_prod=g("drop", "n_prod"), n_drop_clone=g("drop", "n_clone"), dice_min_shown=g("shown", "dice_min"), dice_min_excl=g("excl", "dice_min"),
                            reason_mismatch_excl=g("excl", "reason_mismatch"), extent_union_dice=r.get("extent_union_dice"),
                            inputs_different=",".join(k for k, v in (r.get("inputs_vs_production_manifest") or {}).items() if v == "DIFFERENT"),
                            work_files_newer_than_detection=",".join(r.get("work_files_newer_than_detection") or [])))
    rcols = ["study", "missed_id", "shape", "recorded_fate", "recorded_cat", "reviewer_replica_cat", "production_core", "production_extent", "armA_core",
             "armA_extent", "armB", "matches_via_centroid_only", "agree", "explanation", "five_class", "rules", "gates", "p0_clone_fate", "p0_clone_error"]
    with open(os.path.join(O, "clone_mark_reconciliation.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=rcols, extrasaction="ignore")
        w.writeheader()
        w.writerows(recon)
    # five classes
    nm = sum(len(s["classes"]) for s in per_study_marks)
    counts = {c: sum(s["classes"].count(c) for s in per_study_marks) for c in CLASSES}
    ci = {c: boot(per_study_marks, lambda L, c=c: (sum(s["classes"].count(c) for s in L) / max(1, sum(len(s["classes"]) for s in L)))) for c in CLASSES}
    table = [dict(study=s["study"], n_marks=len(s["classes"]), **{c: s["classes"].count(c) for c in CLASSES}) for s in per_study_marks]
    rules_named = {}
    for r in recon:
        if r.get("five_class") == "rule_only" and any(s["study"] == r["study"] for s in per_study_marks):
            for x in str(r.get("rules", "")).split("|"):
                rules_named[x] = rules_named.get(x, 0) + 1
    lvl = dict(tool="clone_reconcile/1.0", match_rule=MATCH_RULE, centroid_mm=CENTROID_MM, bootstrap=dict(n=N_BOOT, seed=SEED, unit="study (cluster)", ci="percentile 95 %"),
               reference="expert missed-cSS marks: incidental, candidate-anchored floor drawn during candidate review by one reader - NOT a reference standard; "
                         "no sensitivity can be derived from them",
               studies_included=[s["study"] for s in per_study_marks], studies_excluded={r["study"]: r.get("status") for r in T1 if r.get("status") != "PASS"},
               n_marks=nm, five_class=dict(counts=counts, proportion={c: round(counts[c] / nm, 4) if nm else None for c in CLASSES}, proportion_ci95=ci,
                                           priority="shown_core > generated_extent_incomplete > rule_only > gate_only > not_generated (a mark touching several lists takes the first)",
                                           rule_only_rules=rules_named),
               per_study=table,
               reconciliation=dict(n_marks=len(recon), agree=sum(1 for r in recon if r.get("agree") == "yes"),
                                   explanation={k: sum(1 for r in recon if r.get("explanation") == k) for k in sorted({r.get("explanation", "") for r in recon})},
                                   p0_clone_disagreed_with_recorded=sum(1 for r in recon if str(r.get("p0_clone_error", "")).startswith("matching_rule"))),
               costs=costs(costs_in, {g: rs for g, rs in AR.GROUPS.items()}) if costs_in else {},
               costs_note="T5 from arm-B rows (CSS_KEEP_ALL=1 + CSS_SOFT_GATES=1) of the PASS studies; an object returns under an arm only when every rule that "
                          "fires on it is switched off (and its gate, if any, is soft). 'rule:' / 'group:' arms keep the gates ON, so rule cost is separate from gate "
                          "cost. E12 needs the unrecorded _band input: objects where it is unknown count as not firing (upper bound for E12-only returns). G0 (< 5 "
                          "voxels) and G4 (no cortex label) stay hard drops even in arm B and cannot be costed.",
               live_fingerprint=dict(files=len(fp0), changed=len(changed)))
    with open(os.path.join(O, "clone_mark_level_v2.json"), "w") as f:
        json.dump(lvl, f, indent=1, default=lambda o: sorted(o) if isinstance(o, set) else str(o))
    print(json.dumps(dict(parity=f"{n_pass}/{len(T1)} pass", five_class=counts, live_files_changed=len(changed)), indent=1))
    if changed:
        print("LIVE FILES CHANGED:", changed[:20])
        return 4
    return 0


def p0_matcher_cat(mark, Bo, clone_dir, sid):
    """category the FIRST clone run's matcher (rule_counterfactual.mark_hits_mask, native array) gives on this arm-B output"""
    import importlib.util
    import nibabel as nib
    spec = importlib.util.spec_from_file_location("rcf", os.path.join(HERE, "rule_counterfactual.py"))
    rcf = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(rcf)
    p = os.path.join(clone_dir, "review", f"{sid}_candidates.nii.gz")
    if not os.path.exists(p):
        return None
    hits = rcf.mark_hits_mask(mark, np.asarray(nib.load(p).dataobj).astype(int))
    objs = [Bo["objs"].get(str(h)) for h in hits if str(h) in Bo["objs"]]
    return cat_of([o for o in objs if not o["prod"]], [o for o in objs if o["prod"] and not o["soft"]], [o for o in objs if o["soft"]])


def _p0_cat(r):
    f = str(r.get("clone_first_rules") or "")
    if not f or f.startswith("no object") or r.get("clone_objects") in ("0", 0):
        return "none"
    s = set(f.split(";"))
    if "shown" in s:
        return "shown"
    if any(x and not x.startswith("SOFT") for x in s):
        return "excluded"
    return "gate"


if __name__ == "__main__":
    sys.exit(main())
