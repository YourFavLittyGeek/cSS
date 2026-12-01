"""Independent expert-outline study (research capability, 2026-12-01). It is separate from the production pipeline, and nothing here
changes the detector, the 5 mm extent, NOX or any call.

Why: the segmentation geometry audit found that the existing corrected outlines were mostly edited from the AI full extent (anchored), so
they cannot judge it. This study gives an independent reference:
- every outline starts from the ridge core or from blank (prespecified), with the AI full extent, AI scores, calls and other readers' work
  hidden;
- two readers (A, B) are blinded to each other; a prespecified, stratified subset is delineated again after a washout (intra-reader);
- every saved outline is a new, permanent, immutable version (nothing is ever overwritten or deleted);
- every version records its provenance:
    - the source anatomical segmentation (file + sha256 + route T1 / SWI-only);
    - the MRI acquisition (field, TE, TR, slice thickness, voxel size, sequence, vendor);
    - the ridge-core geometry (voxels, mm3, bounding box, centroid, voxel hash);
    - the expansion configuration (refine version + growth limit + dark-map hash + a hash of the production extent of that candidate - recorded,
      never shown to the reader);
    - the protocol id + hash, the reader slot, the session (first / repeat), the start mode and the tool version.

Storage (per project): percival/outline_study/<protocol>/protocol.json (immutable), .../outlines/<slot>/<study>__<cand>__<session>__vNNN.{json,npz}
(write-once). Locked-test patients are never sampled (development partition of the latest dataset manifest only)."""
import glob
import hashlib
import json
import os
import time

import numpy as np

SCHEMA = "outline-study/1.0"
TOOL = "percival-outline-study/1.0"
START_MODES = ("core", "blank")
SESSIONS = ("first", "repeat")
CONFIRM = "APPROVE OUTLINE STUDY PROTOCOL"


class StudyError(ValueError):
    pass


# ------------------------------------------------------------------ helpers
def _sha_file(p, n=64):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""): h.update(b)
    return h.hexdigest()[:n]


def _sha_obj(o): return hashlib.sha256(json.dumps(o, sort_keys=True, default=str).encode()).hexdigest()


def _jl(p, d=None):
    try:
        with open(p) as f: return json.load(f)
    except Exception: return d


def _write_once(p, obj):
    if os.path.exists(p): raise StudyError(f"{os.path.basename(p)} exists - outline-study records are immutable")
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p + ".tmp", "w") as f: json.dump(obj, f, indent=1, default=str)
    try: os.link(p + ".tmp", p)                                         # a hard link never replaces an existing file (write-once)
    finally: os.remove(p + ".tmp")


def slug(s):
    """the reviewer's own file-name form (review_web.py slug: case preserved) - used to find a reader's existing reviewer files"""
    import re
    return re.sub(r"[^A-Za-z0-9]+", "_", str(s).strip()).strip("_") or "reviewer"


def ident(s): return slug(s).lower()                                      # a reader's identity: case and punctuation do not matter


def root(store, pid=None): return os.path.join(store, "outline_study", *( [pid] if pid else []))


# ------------------------------------------------------------------ sample size (patient clustering)
def _z(p):
    """standard normal quantile (Acklam's rational approximation; |error| < 5e-4)"""
    a = [-3.969683028665376e+01, 2.209460984245205e+02, -2.759285104469687e+02, 1.383577518672690e+02, -3.066479806614716e+01, 2.506628277459239e+00]
    b = [-5.447609879822406e+01, 1.615858368580409e+02, -1.556989798598866e+02, 6.680131188771972e+01, -1.328068155288572e+01]
    c = [-7.784894002430293e-03, -3.223964580411365e-01, -2.400758277161838e+00, -2.549732539343734e+00, 4.374664141464968e+00, 2.938163982698783e+00]
    d = [7.784695709041462e-03, 3.224671290700398e-01, 2.445134137142996e+00, 3.754408661907416e+00]
    pl = 0.02425
    if p < pl:
        q_ = np.sqrt(-2 * np.log(p)); return (((((c[0]*q_+c[1])*q_+c[2])*q_+c[3])*q_+c[4])*q_+c[5]) / ((((d[0]*q_+d[1])*q_+d[2])*q_+d[3])*q_+1)
    if p > 1 - pl: return -_z(1 - p)
    q_ = p - 0.5; r = q_ * q_
    return (((((a[0]*r+a[1])*r+a[2])*r+a[3])*r+a[4])*r+a[5])*q_ / (((((b[0]*r+b[1])*r+b[2])*r+b[3])*r+b[4])*r+1)


def sample_size(sd_diff=0.15, margin=0.05, alpha=0.025, power=0.8, icc_cluster=0.3, per_patient=3.0, icc_expected=0.8, icc_ci_width=0.2, raters=2):
    """lesions needed, with the design effect of patient clustering DE = 1 + (m - 1) rho:
    - non-inferiority of a growth rule's Dice to the readers' own agreement (paired per lesion; SD of the per-lesion difference sd_diff,
      margin, one-sided alpha, power);
    - precision of an ICC (Bonett 2002: n = 8 z^2 (1 - rho)^2 (1 + (k - 1) rho)^2 / (k (k - 1) w^2), w = full CI width).
    The assumptions are reported with the result; they are re-estimated from the first completed lesions (interim check)."""
    de = 1 + (per_patient - 1) * icc_cluster
    n_ni = (_z(1 - alpha) + _z(power)) ** 2 * sd_diff ** 2 / margin ** 2
    za = _z(0.975); k = raters
    n_icc = 8 * za ** 2 * (1 - icc_expected) ** 2 * (1 + (k - 1) * icc_expected) ** 2 / (k * (k - 1) * icc_ci_width ** 2)
    lesions = int(np.ceil(max(n_ni, n_icc) * de))
    return dict(design_effect=round(de, 3), lesions_noninferiority=int(np.ceil(n_ni * de)), lesions_icc=int(np.ceil(n_icc * de)), lesions_required=lesions,
                patients_required=int(np.ceil(lesions / per_patient)),
                assumptions=dict(sd_diff=sd_diff, margin=margin, alpha_one_sided=alpha, power=power, icc_cluster=icc_cluster, lesions_per_patient=per_patient,
                                 icc_expected=icc_expected, icc_ci_full_width=icc_ci_width, raters=raters),
                note="per class (cSS and mimics separately); assumptions from the 2026-12-01 audit (anchored, n = 20) - re-estimate at the interim check")


# ------------------------------------------------------------------ provenance
def acquisition(B, sid):
    q = _jl(os.path.join(B, "review", f"{sid}_qc.json"), {}) or {}; a = q.get("acquisition") or {}
    return dict({k: a.get(k) for k in ("sequence", "manufacturer", "field_T", "TE_ms", "TR_ms", "slice_thickness_mm", "acq_dim")},
                voxel_mm=q.get("voxel_mm"), qc_status=q.get("status"), source=f"review/{sid}_qc.json" if q else None)


def anatomy(B, sid):
    p = os.path.join(B, "work", f"{sid}_seg_swispace.nii.gz"); m = (_jl(os.path.join(B, "review", f"{sid}_manifest.json"), {}) or {}).get("detect") or {}
    return dict(file=f"work/{sid}_seg_swispace.nii.gz", sha256=_sha_file(p) if os.path.exists(p) else None, route=m.get("anatomy"),
                detector_labels_sha256=((m.get("inputs") or {}).get("labels") or {}).get("sha256"))


def core_geometry(lab_native, cid, vox):
    m = np.asarray(lab_native) == int(cid); P = np.argwhere(m)
    if not len(P): return dict(voxels=0)
    flat = np.ravel_multi_index(P.T, m.shape, order="F")
    return dict(voxels=int(len(P)), mm3=round(float(len(P) * np.prod(vox)), 2), bbox=[P.min(0).tolist(), P.max(0).tolist()],
                centroid=[round(float(x), 2) for x in P.mean(0)], voxel_sha256=hashlib.sha256(np.sort(flat).astype(np.int64).tobytes()).hexdigest())


def expansion(B, sid, cid):
    """the production extent configuration + a hash of that candidate's production extent (recorded for the analysis, never shown)"""
    from uengine.imaging import refine as RF
    rec = None
    try: rec = RF.current(B, sid)
    except Exception: pass
    out = dict(refine_version=RF.VERSION, grow_mm=RF.GROW_MM, rule="6-connected growth through the dark map within grow_mm; nearest core wins",
               dark_map_sha256=_sha_file(os.path.join(B, "work", f"{sid}_dark.nii.gz")) if os.path.exists(os.path.join(B, "work", f"{sid}_dark.nii.gz")) else None,
               extent_current=bool(rec), extent_inputs=(rec or {}).get("inputs"))
    if rec:
        import nibabel as nib
        X = np.asarray(nib.load(rec["path"]).dataobj) == int(cid); P = np.argwhere(X)
        out["candidate_extent_sha256"] = hashlib.sha256(np.sort(np.ravel_multi_index(P.T, X.shape, order="F")).astype(np.int64).tobytes()).hexdigest() if len(P) else None
        out["candidate_extent_voxels"] = int(len(P))
    return out


def study_provenance(B, sid):
    import nibabel as nib
    S = nib.load(os.path.join(B, "data", f"{sid}_swi.nii"))
    return dict(swi_sha256=_sha_file(os.path.join(B, "data", f"{sid}_swi.nii")), candidates_sha256=_sha_file(os.path.join(B, "review", f"{sid}_candidates.nii.gz")),
                swi_shape=list(S.shape[:3]), swi_voxel_mm=[round(float(v), 4) for v in S.header.get_zooms()[:3]], acquisition=acquisition(B, sid), anatomy=anatomy(B, sid))


# ------------------------------------------------------------------ exposure (has a reader already seen this candidate's AI outline?)
def exposure(B, sid, reader):
    """evidence that this reader name has already worked on the study's AI outline (corrected-outline file or outline ratings)"""
    s = slug(reader); hits = []
    for pat in (f"{sid}_refmask_by_{s}.jsonl", f"{sid}_outline_by_{s}.jsonl", f"{sid}_refmask_by_{s}.nii.gz"):
        if os.path.exists(os.path.join(B, "review", pat)): hits.append(pat.split("_by_")[0].split("_", 1)[1])
    return sorted(set(hits))


# ------------------------------------------------------------------ protocol
def create(store, B, candidates, readers, by, reason, confirm, start="core", repeat_fraction=0.2, washout_days=14, seed=None,
           per_patient_cap=4, targets=None, sample_assumptions=None):
    """candidates: [dict(study, cand_id, patient, partition, call, cls ('cSS' | 'mimic'), stratum)] - development patients only.
    Draws the prespecified sample (per class up to targets[cls], at most per_patient_cap per patient and class, unexposed first, balanced over
    strata), the per-reader random order and the stratified repeat subset; all fixed here and hashed (protocol_sha256)."""
    if str(confirm).strip() != CONFIRM: raise StudyError(f"type exactly: {CONFIRM}")
    if not str(by).strip() or not str(reason).strip(): raise StudyError("a named person and a reason are required")
    if start not in START_MODES: raise StudyError(f"start must be one of {START_MODES}")
    R = [str(r).strip() for r in readers]
    if len(R) != 2 or not all(R) or ident(R[0]) == ident(R[1]): raise StudyError("two different reader names are required (reader A and reader B)")
    if not (0 < float(repeat_fraction) <= 0.5): raise StudyError("repeat fraction must be in (0, 0.5]")
    if int(washout_days) < 7: raise StudyError("washout must be at least 7 days")
    bad = [c for c in candidates if c.get("partition") != "development"]
    if bad: raise StudyError(f"refused: {len(bad)} candidates are not development patients (the locked test is never sampled)")
    targets = dict(targets or {"cSS": 60, "mimic": 60})
    seed = int(seed if seed is not None else int(time.time()) % 100000); rng = np.random.default_rng(seed)
    exp = {}
    for c in candidates:
        k = (c["study"], int(c["cand_id"])); exp[k] = {slot: exposure(B, c["study"], R[i]) for i, slot in enumerate("AB")}
    items = []
    for cls, n in targets.items():
        pool = [c for c in candidates if c.get("cls") == cls]
        rng.shuffle(pool); pool.sort(key=lambda c: bool(exp[(c["study"], int(c["cand_id"]))]["A"] or exp[(c["study"], int(c["cand_id"]))]["B"]))  # unexposed first
        strata = sorted({c.get("stratum") or "-" for c in pool}); per = {}; per_pat = {}; chosen = []
        by_s = {s: [c for c in pool if (c.get("stratum") or "-") == s] for s in strata}
        while len(chosen) < n and any(by_s.values()):                        # round-robin over strata (balanced), patient cap
            for s in strata:
                while by_s[s]:
                    c = by_s[s].pop(0); pk = (cls, str(c["patient"]))
                    if per_pat.get(pk, 0) >= per_patient_cap: continue
                    per_pat[pk] = per_pat.get(pk, 0) + 1; chosen.append(c); break
                if len(chosen) >= n: break
        items += [dict(item=f"I{len(items) + j + 1:04d}", study=c["study"], cand_id=int(c["cand_id"]), patient=str(c["patient"]), call=c.get("call"), cls=cls,
                       stratum=c.get("stratum") or "-", exposure=exp[(c["study"], int(c["cand_id"]))]) for j, c in enumerate(chosen)]
    if not items: raise StudyError("no eligible candidates to sample")
    rep = []
    for key in sorted({(it["cls"], it["stratum"]) for it in items}):            # stratified repeat subset
        grp = [it["item"] for it in items if (it["cls"], it["stratum"]) == key]; k_ = max(1, int(round(repeat_fraction * len(grp))))
        rep += sorted(rng.choice(grp, size=min(k_, len(grp)), replace=False).tolist())
    order = {slot: rng.permutation([it["item"] for it in items]).tolist() for slot in "AB"}
    pid = f"OS{len(glob.glob(os.path.join(root(store), 'OS*'))) + 1:03d}"
    P = dict(schema=SCHEMA, id=pid, created=time.strftime("%Y-%m-%d %H:%M:%S"), approved_by=str(by).strip(), reason=str(reason).strip(), seed=seed,
             readers=dict(A=R[0], B=R[1]), start=start, repeat_fraction=float(repeat_fraction), washout_days=int(washout_days), per_patient_cap=int(per_patient_cap),
             targets=targets, items=items, repeat_items=rep, order=order,
             achieved={cls: sum(1 for it in items if it["cls"] == cls) for cls in targets},
             patients={cls: len({it["patient"] for it in items if it["cls"] == cls}) for cls in targets},
             sample_size=sample_size(**(sample_assumptions or {})),
             hidden_from_readers=["AI full extent", "AI scores / meters / bands", "expert calls", "the other reader's outlines",
                                  "the reader's own earlier outlines (repeat session)", "detector rules / measurements"],
             rules=["development patients only (locked test never sampled)", "every saved outline is a new immutable version",
                    "repeat items open only after the washout since that reader's first outline of the item", "production pipeline unchanged"])
    P["protocol_sha256"] = _sha_obj({k: v for k, v in P.items() if k not in ("created",)})
    _write_once(os.path.join(root(store, pid), "protocol.json"), P)
    return P


def load(store, pid):
    P = _jl(os.path.join(root(store, pid), "protocol.json"))
    if not P: raise StudyError(f"unknown outline-study protocol {pid}")
    if _sha_obj({k: v for k, v in P.items() if k not in ("created", "protocol_sha256")}) != P["protocol_sha256"]:
        raise StudyError(f"{pid}: protocol.json was changed after approval (hash mismatch) - refused")
    return P


def listing(store, strict=True):
    """every protocol; strict=False skips (instead of raising on) a protocol whose file was altered - used where one bad protocol must not
    disable the others (the extent gate); the app's state view stays strict and reports it"""
    out = []
    for d in sorted(glob.glob(os.path.join(root(store), "OS*"))):
        if not os.path.exists(os.path.join(d, "protocol.json")): continue
        try: out.append(load(store, os.path.basename(d)))
        except StudyError:
            if strict: raise
    return out


def slot_of(P, reader):
    for s, n in P["readers"].items():
        if ident(n) == ident(reader): return s
    raise StudyError("this reader is not enrolled in the outline study")


# ------------------------------------------------------------------ versions (append-only)
def _vdir(store, pid, slot): return os.path.join(root(store, pid), "outlines", slot)


def versions(store, pid, slot=None, item=None, session=None):
    out = []
    for p in sorted(glob.glob(os.path.join(root(store, pid), "outlines", slot or "*", "*.json"))):
        m = _jl(p)
        if m and (item is None or m["item"] == item) and (session is None or m["session"] == session): out.append(m)
    return out


def load_voxels(store, pid, meta):
    p = os.path.join(_vdir(store, pid, meta["slot"]), meta["file"] + ".npz"); v = np.load(p)["voxels"]
    if hashlib.sha256(v.astype(np.int64).tobytes()).hexdigest() != meta["voxels_sha256"]: raise StudyError(f"{meta['file']}: voxel file does not match its record")
    return v


def worklist(store, pid, reader, now=None):
    """the reader's items in the protocol's random order: first-session items not done yet, then repeat items whose washout has passed"""
    P = load(store, pid); slot = slot_of(P, reader); now = time.time() if now is None else now; done = versions(store, pid, slot)
    first = {m["item"]: m for m in done if m["session"] == "first"}; rep = {m["item"] for m in done if m["session"] == "repeat"}
    todo = [dict(item=i, session="first") for i in P["order"][slot] if i not in first]
    wait = []
    for i in [x for x in P["order"][slot] if x in set(P["repeat_items"])]:
        if i in rep or i not in first: continue
        due = time.mktime(time.strptime(min(m["time"] for m in done if m["item"] == i and m["session"] == "first"), "%Y-%m-%d %H:%M:%S")) + P["washout_days"] * 86400
        (todo if now >= due else wait).append(dict(item=i, session="repeat", due=time.strftime("%Y-%m-%d", time.localtime(due))))
    return dict(protocol=pid, slot=slot, todo=todo, waiting=wait, first_done=len(first), repeat_done=len(rep), items=len(P["items"]), repeat_items=len(P["repeat_items"]))


def item_of(P, item):
    for it in P["items"]:
        if it["item"] == item: return it
    raise StudyError("unknown item")


def pending_studies(store, B, reader):
    """studies with first-session items this reader has not outlined yet (the regular reviewer hides the AI extent of these from that reader)"""
    out = set()
    for P in listing(store, strict=False):
        try: slot = slot_of(P, reader)
        except StudyError: continue
        done = {m["item"] for m in versions(store, P["id"], slot, session="first")}
        out |= {it["study"] for it in P["items"] if it["item"] not in done}
    return out


def save_version(store, B, pid, reader, item, session, voxels_native_flat, shape_native, lab_native, vox, start, read_seconds=None, note=""):
    """append ONE immutable outline version (voxels = flat native indices, Fortran order) with its full provenance"""
    P = load(store, pid); slot = slot_of(P, reader); it = item_of(P, item)
    if session not in SESSIONS: raise StudyError("session must be first or repeat")
    if session == "repeat":
        if item not in P["repeat_items"]: raise StudyError("this item is not in the prespecified repeat subset")
        wl = worklist(store, pid, reader)
        if not any(w["item"] == item and w["session"] == "repeat" for w in wl["todo"]) and not versions(store, pid, slot, item, "repeat"):
            raise StudyError("the repeat session of this item is not open yet (washout)")
    if start != P["start"] and not (start == "blank" and P["start"] == "core"):
        raise StudyError(f"the protocol prespecifies start = {P['start']}")
    v = np.unique(np.asarray(voxels_native_flat, dtype=np.int64))
    if len(v) and (v.min() < 0 or v.max() >= int(np.prod(shape_native))): raise StudyError("outline outside the image")
    prev = versions(store, pid, slot, item, session); n = len(prev) + 1
    fname = f"{slug(it['study'])}__{it['cand_id']}__{session}__v{n:03d}"
    d = _vdir(store, pid, slot); os.makedirs(d, exist_ok=True); npz = os.path.join(d, fname + ".npz")
    if os.path.exists(npz): raise StudyError(f"{fname} exists - outline versions are immutable")
    with open(npz + ".tmp", "wb") as f: np.savez_compressed(f, voxels=v)
    os.link(npz + ".tmp", npz); os.remove(npz + ".tmp")
    meta = dict(schema=SCHEMA, tool=TOOL, protocol=pid, protocol_sha256=P["protocol_sha256"], slot=slot, item=item, study=it["study"], cand_id=it["cand_id"],
                session=session, version=n, supersedes=prev[-1]["file"] if prev else None, file=fname, time=time.strftime("%Y-%m-%d %H:%M:%S"),
                start=start, n_vox=int(len(v)), mm3=round(float(len(v) * np.prod(vox)), 2), voxels_sha256=hashlib.sha256(v.tobytes()).hexdigest(),
                read_seconds=read_seconds, note=str(note)[:300], hidden_during_delineation=P["hidden_from_readers"],
                provenance=dict(study=study_provenance(B, it["study"]), core=core_geometry(lab_native, it["cand_id"], vox), expansion=expansion(B, it["study"], it["cand_id"])))
    _write_once(os.path.join(d, fname + ".json"), meta)
    return meta


def progress(store, pid):
    P = load(store, pid); out = {}
    for slot in "AB":
        V = versions(store, pid, slot); out[slot] = dict(reader=P["readers"][slot], first=len({m["item"] for m in V if m["session"] == "first"}),
                                                       repeat=len({m["item"] for m in V if m["session"] == "repeat"}), versions=len(V))
    return dict(protocol=pid, items=len(P["items"]), repeat_items=len(P["repeat_items"]), readers=out, achieved=P["achieved"], patients=P["patients"],
                sample_size=P["sample_size"], start=P["start"], washout_days=P["washout_days"])
