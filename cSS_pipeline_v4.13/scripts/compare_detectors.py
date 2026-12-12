#!/usr/bin/env python3
"""Paired detector comparison against the reader's own marks (research only; changes nothing in the project).

usage: compare_detectors.py [--studies S1,S2 | all] [--reader NAME] [--grow-mm 20] [--rescue-dropped]
                            [--variant NAME=DIR ...] [--out results/detector_comparison]

Every method is scored on the SAME studies against the SAME marks:
  core      production candidates (review/ID_candidates.nii.gz, the pinned detector's ridge core)
  extent    production display outline (refine.refine, grown <= 5 mm), recomputed here so it always matches the current candidates
  full      the full-extent variant (scripts/detect_css_fullextent.py: same growth, limit --grow-mm, default 20 mm; --rescue-dropped adds
            objects dropped at the size / slice gate)
  NAME      any other label map on the SWI grid, DIR/ID_candidates.nii.gz (e.g. nnU-Net predictions turned into objects by nnunet_css.py)
The reader's marks (read from review/, never written):
  calls     review/ID_calls_READER.csv (or review/ID_calls.csv): candidates called cSS are lesions; Vessel / Vein / Normal / Artifact /
            Microbleed are 'called not cSS'
  outlines  review/ID_refmask_by_READER.nii.gz + .jsonl (latest save per candidate, cleared ones dropped): corrected outlines of cSS calls
  missed    review/ID_missed_by_READER.csv (active rows): a lesion the detector did not show, located at its centre voxel vox_i/j/k
Measures per method (per study and in total):
  lesions found     a called-cSS candidate counts as found when the method's mask covers >= 30 % of its corrected outline (when it has
                    one) or touches its core (when not); a missed mark counts as found when the mask lies within 1 voxel of the mark
  volume covered    share of the corrected-outline volume inside the method's mask; Dice of each outline with the method's objects that touch
                    it; spill = volume of those objects outside the outline (over-growth)
  false positives   objects per exam that touch no lesion and overlap a candidate you called not cSS; objects that touch nothing you
                    marked either way are counted apart as 'unmarked' (unknown, not proof of a false positive)
Locked test / held-out studies are never opened: a study in the test partition (labels/study_meta.csv or Percival's latest dataset
manifest) or in the protected held-out list is skipped before any of its marks are read. There is no switch to include them.
Caveat printed with every result: the corrected outlines were drawn starting from the 5 mm extent (median Dice 0.91 with it), so they lean
towards that outline; a gain of the full extent over it is conservative, a loss is not proof that the 5 mm limit is right.
Writes <out>_per_study.csv and <out>_summary.csv."""
import argparse, glob, json, os, re, sys
import numpy as np, pandas as pd, nibabel as nib
from scipy import ndimage as ndi
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "unified_engine"))
import detect_css_fullextent as FX          # noqa: E402

POSITIVE = {"cSS"}
NEGATIVE = {"Vessel", "Vein", "Normal", "Artifact", "Microbleed"}
HELDOUT_FIXED = {f"M{i}" for i in range(27, 37)}   # = audit_local_dataset.HELDOUT_FIXED (protected held-out set)
MIN_COVER = 0.30                                   # = eval_synthetic.MIN_COVER
CAVEAT = ("The corrected outlines started from the 5 mm extent (median Dice 0.91 with it), so they lean towards it: a gain of the full "
          "extent is conservative, a loss does not prove the 5 mm limit right. Missed marks are points; their volume is unknown.")
slug = lambda s: re.sub(r"[^A-Za-z0-9]+", "_", str(s).strip()).strip("_") or "reviewer"


def partition(B, sid):
    """'test' / 'development' / None - read only (labels/study_meta.csv, then Percival's latest dataset manifest)"""
    if sid in HELDOUT_FIXED: return "test"
    mp = os.path.join(B, "labels", "study_meta.csv")
    if os.path.exists(mp):
        m = pd.read_csv(mp, dtype=str).fillna("")
        col = "subject" if "subject" in m.columns else ("study_id" if "study_id" in m.columns else None)
        r = m[m[col] == sid] if col and len(m) else m.iloc[0:0]
        if len(r) and "split" in r.columns and r.split.iloc[-1] == "test": return "test"
    try:
        from uengine.percival import datasets as DS
        st = os.path.join(B, "percival"); L = DS.listing(st)
        if L:
            P_ = {e.get("study"): e.get("partition") for e in (DS.load(st, L[-1]["id"]) or {}).get("examples", [])}
            if P_.get(sid): return P_[sid]
    except Exception: pass
    return None


def reader_files(B, sid, reader):
    rv = os.path.join(B, "review")
    if reader:
        s = slug(reader); calls = os.path.join(rv, f"{sid}_calls_{s}.csv")
        if not os.path.exists(calls): calls = os.path.join(rv, f"{sid}_calls.csv")
    else:
        own = sorted(glob.glob(os.path.join(rv, f"{sid}_calls_*.csv")))
        if len(own) > 1: raise SystemExit(f"{sid}: calls from {len(own)} readers - choose one with --reader")
        calls = own[0] if own else os.path.join(rv, f"{sid}_calls.csv")
        s = os.path.basename(calls)[len(sid) + 7:-4] if own else ""
    return dict(calls=calls, refmask=os.path.join(rv, f"{sid}_refmask_by_{s}.nii.gz"), refjson=os.path.join(rv, f"{sid}_refmask_by_{s}.jsonl"),
                missed=os.path.join(rv, f"{sid}_missed_by_{s}.csv"))


def load_marks(B, sid, reader, shape):
    f = reader_files(B, sid, reader)
    calls = pd.read_csv(f["calls"], dtype=str).fillna("") if os.path.exists(f["calls"]) else pd.DataFrame(columns=["cand_id", "call"])
    cid = lambda x: int(float(x))
    pos = sorted({cid(r.cand_id) for r in calls.itertuples() if r.call in POSITIVE})
    neg = sorted({cid(r.cand_id) for r in calls.itertuples() if r.call in NEGATIVE})
    outl = {}
    if os.path.exists(f["refjson"]) and os.path.exists(f["refmask"]):
        latest = {}
        for ln in open(f["refjson"]):
            ln = ln.strip()
            if not ln: continue
            try: x = json.loads(ln)
            except ValueError: continue
            if "cand_id" in x: latest[str(x["cand_id"])] = x
        R = np.asarray(nib.load(f["refmask"]).dataobj).astype(np.int32)
        if R.shape[:3] == shape:
            for k, x in latest.items():
                if x.get("cleared") or not k.lstrip("-").isdigit() or int(k) not in pos: continue
                m = R == int(k)
                if m.any(): outl[int(k)] = m
    pts = []
    if os.path.exists(f["missed"]):
        mk = pd.read_csv(f["missed"], dtype=str).fillna("")
        for r in mk.itertuples():
            if (getattr(r, "status", "") or "active") != "active": continue
            try: pts.append(tuple(int(round(float(v))) for v in (r.vox_i, r.vox_j, r.vox_k)))
            except (AttributeError, ValueError): continue
    return dict(pos=pos, neg=neg, outlines=outl, missed=pts, has_calls=os.path.exists(f["calls"]))


def _near(mask, pt, r=1):
    sl = tuple(slice(max(c - r, 0), c + r + 1) for c in pt)
    return bool(mask[sl].any())


def score(method_lab, core, marks, vox):
    """one method on one study -> dict of counts and volumes"""
    M = method_lab > 0; v3 = float(np.prod(vox)); o = {}
    found_acc = 0
    for c in marks["pos"]:
        ref = marks["outlines"].get(c)
        if ref is not None: found_acc += (M & ref).sum() / ref.sum() >= MIN_COVER
        else: found_acc += bool((M & ndi.binary_dilation(core == c, iterations=1)).any())
    found_miss = sum(_near(M, p) for p in marks["missed"])
    o.update(n_cSS_calls=len(marks["pos"]), cSS_calls_found=int(found_acc), n_missed_marks=len(marks["missed"]), missed_marks_found=int(found_miss))
    ref_vol = cov_vol = spill = 0.0; dice = []
    for c, ref in marks["outlines"].items():
        ids = np.unique(method_lab[ref]); ids = ids[ids > 0]
        obj = np.isin(method_lab, ids) if len(ids) else np.zeros(ref.shape, bool)
        inter = float((obj & ref).sum())
        ref_vol += ref.sum() * v3; cov_vol += float((M & ref).sum()) * v3; spill += float((obj & ~ref).sum()) * v3
        dice.append(2 * inter / (obj.sum() + ref.sum()))
    o.update(n_outlines=len(marks["outlines"]), outline_mm3=round(ref_vol, 1), covered_mm3=round(cov_vol, 1), spill_mm3=round(spill, 1),
             dice_median=round(float(np.median(dice)), 3) if dice else None, dice_sum=float(np.sum(dice)) if dice else 0.0)
    # objects: lesion / called not cSS / unmarked
    lesion = np.zeros(M.shape, bool)
    for c in marks["pos"]: lesion |= marks["outlines"].get(c, core == c)
    for p in marks["missed"]:
        sl = tuple(slice(max(q - 1, 0), q + 2) for q in p); lesion[sl] = True
    negm = np.isin(core, marks["neg"]) if marks["neg"] else np.zeros(M.shape, bool)
    fp = unm = n_obj = 0
    for i, sl in enumerate(ndi.find_objects(method_lab), start=1):
        if sl is None: continue
        ob = method_lab[sl] == i
        if not ob.any(): continue
        n_obj += 1
        if lesion[sl][ob].any(): continue
        if negm[sl][ob].any(): fp += 1
        else: unm += 1
    o.update(n_objects=n_obj, false_pos_called_not_cSS=fp, unmarked_objects=unm)
    return o


def methods_for(B, sid, grow_mm, rescue, variants):
    S = nib.load(os.path.join(B, "data", f"{sid}_swi.nii")); vox = np.asarray(S.header.get_zooms()[:3], float)
    core = np.asarray(nib.load(os.path.join(B, "review", f"{sid}_candidates.nii.gz")).dataobj).astype(np.int32)
    out = dict(core=core, extent=FX.grow(B, sid, 5.0, False)[0].astype(np.int32), full=FX.grow(B, sid, grow_mm, rescue)[0].astype(np.int32))
    for name, d in variants:
        p = os.path.join(d, f"{sid}_candidates.nii.gz")
        if not os.path.exists(p): print(f"{sid}: {name} has no {os.path.basename(p)} - left out for this study"); continue
        a = np.asarray(nib.load(p).dataobj).astype(np.int32)
        if a.shape != core.shape: print(f"{sid}: {name} is not on the SWI grid - left out"); continue
        out[name] = a
    return out, core, vox


def run(B, studies=None, reader="", grow_mm=20.0, rescue=False, variants=(), out=None):
    if not studies:
        studies = sorted({os.path.basename(p).split("_calls")[0] for p in glob.glob(os.path.join(B, "review", "*_calls*.csv"))})
    rows, skipped = [], []
    for sid in studies:
        part = partition(B, sid)
        if part == "test": skipped.append((sid, "locked test / held-out study: not opened")); continue
        if not os.path.exists(os.path.join(B, "review", f"{sid}_candidates.nii.gz")): skipped.append((sid, "no detector output")); continue
        meth, core, vox = methods_for(B, sid, grow_mm, rescue, variants)
        marks = load_marks(B, sid, reader, core.shape)
        if not marks["has_calls"] and not marks["missed"]: skipped.append((sid, "no calls or marks")); continue
        for name, lab in meth.items():
            rows.append(dict(study=sid, partition=part or "unknown", method=name, **score(lab, core, marks, vox)))
    D = pd.DataFrame(rows)
    if not len(D): return dict(per_study=D, summary=D, skipped=skipped)
    g = D.groupby("method", sort=False)
    S = g[["n_cSS_calls", "cSS_calls_found", "n_missed_marks", "missed_marks_found", "n_outlines", "outline_mm3", "covered_mm3", "spill_mm3",
           "n_objects", "false_pos_called_not_cSS", "unmarked_objects"]].sum().reset_index()
    S.insert(1, "n_studies", g.size().values)
    S["lesions_found_pct"] = (100 * (S.cSS_calls_found + S.missed_marks_found) / (S.n_cSS_calls + S.n_missed_marks).clip(lower=1)).round(1)
    S["missed_marks_found_pct"] = (100 * S.missed_marks_found / S.n_missed_marks.clip(lower=1)).round(1)
    S["volume_covered_pct"] = (100 * S.covered_mm3 / S.outline_mm3.clip(lower=1e-9)).round(1)
    S["dice_mean"] = (g.dice_sum.sum() / S.set_index("method").n_outlines.clip(lower=1)).round(3).values
    S["false_pos_per_exam"] = (S.false_pos_called_not_cSS / S.n_studies).round(2)
    S["unmarked_per_exam"] = (S.unmarked_objects / S.n_studies).round(2)
    if out:
        os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
        D.drop(columns="dice_sum").to_csv(f"{out}_per_study.csv", index=False); S.to_csv(f"{out}_summary.csv", index=False)
    return dict(per_study=D, summary=S, skipped=skipped)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--studies", default="all"); ap.add_argument("--reader", default="")
    ap.add_argument("--grow-mm", type=float, default=20.0); ap.add_argument("--rescue-dropped", action="store_true")
    ap.add_argument("--variant", action="append", default=[], help="NAME=DIR with DIR/ID_candidates.nii.gz")
    ap.add_argument("--out", default="")
    a = ap.parse_args()
    from css_common import base as _base
    B = _base()
    var = [tuple(v.split("=", 1)) for v in a.variant]
    R = run(B, None if a.studies == "all" else [s for s in a.studies.split(",") if s], a.reader, a.grow_mm, a.rescue_dropped, var,
            a.out or os.path.join(B, "results", "detector_comparison"))
    for sid, why in R["skipped"]: print(f"skipped {sid}: {why}")
    S = R["summary"]
    if not len(S): sys.exit("no study could be scored")
    cols = ["method", "n_studies", "lesions_found_pct", "missed_marks_found_pct", "volume_covered_pct", "dice_mean", "spill_mm3",
            "false_pos_per_exam", "unmarked_per_exam"]
    print(S[cols].to_string(index=False)); print("note: " + CAVEAT)
