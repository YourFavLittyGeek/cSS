#!/usr/bin/env python3
"""Full-extent variant of the detector, for ONE paired test against production (research only; nothing in production uses it).

usage: detect_css_fullextent.py STUDY [--grow-mm 20] [--rescue-dropped] [--run-detector] [--out DIR]

Why: on the 117-exam review, the largest group of missed marks (34 of 88) lay on or next to a candidate production already showed: the
reader saw more lesion than the outline. Production outlines are the ridge CORE (detect_css.py) and, for display, the 'extent' grown
through the dark map but stopped 5 mm from the core (uengine/imaging/refine.py, albus-extent/1.2). This variant asks one question:
does letting the same growth run to the lesion's full extent find more of the marked lesion volume, and at what cost?

What it does (the pinned detector scripts/detect_css.py is never changed or copied; its outputs are only read):
  1. (--run-detector) runs the untouched scripts/detect_css.py STUDY first; otherwise it uses the detector outputs already there.
  2. grows every shown candidate with the SAME rule as the production extent (refine.refine: 6-connected growth through work/ID_dark.nii.gz
     = search zone AND darkness z < -1.5, excluded objects as walls, soft-flagged candidates second), only with the 5 mm limit raised to
     --grow-mm (default 20 mm, a safety cap so a vein network cannot swallow a hemisphere).
  3. (--rescue-dropped, off by default) objects the detector dropped at the size or slice gate (G1 volume, G2 slices) are grown the same
     way and kept when the grown object reaches 25 mm3 on at least 2 slices. They did NOT pass the detector's exclusion rules (vein,
     microbleed, artifact rules need the detector's full feature set), so expect extra false positives; they are listed as rescued.
Outputs, only under --out (default CSS_BASE/variants/fullextent): STUDY_candidates.nii.gz (int16 ids; shown candidates keep their ids,
rescued objects get 5000+drop_id), STUDY_fullextent.csv (one row per object with core / grown volume and cap_frac = share of the edge
where the cap, not the image, stopped growth) and STUDY_fullextent.json (version, settings, input sha256). review/ and work/ are untouched."""
import argparse, csv, hashlib, json, os, subprocess, sys
import numpy as np, nibabel as nib
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "unified_engine"))
from uengine.imaging import refine as RF            # noqa: E402

VERSION = "fullextent-variant/0.1"
RESCUE_GATES = ("G1_volume", "G2_slices")
RESCUE_OFFSET = 5000
MIN_MM3, MIN_SLICES = 25.0, 2                       # = detect_css.py MIN_MM3 / MIN_SLICES


def _sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""): h.update(b)
    return h.hexdigest()[:16]


def _read_csv(p):
    if not os.path.exists(p): return []
    with open(p, newline="") as f: return list(csv.DictReader(f))


def grow(base, sid, grow_mm=20.0, rescue=False):
    """-> (label map int16, rows, inputs {name: path}); reads the detector outputs, writes nothing. grow_mm=5 reproduces the production extent."""
    p = dict(swi=os.path.join(base, "data", f"{sid}_swi.nii"), cand=os.path.join(base, "review", f"{sid}_candidates.nii.gz"),
             dark=os.path.join(base, "work", f"{sid}_dark.nii.gz"))
    miss = [k for k, v in p.items() if not os.path.exists(v)]
    if miss: raise FileNotFoundError(f"{sid}: missing {', '.join(miss)} - run the detector first (or pass --run-detector)")
    S = nib.load(p["swi"]); vox = np.asarray(S.header.get_zooms()[:3], float)
    lab = np.asarray(nib.load(p["cand"]).dataobj).astype(np.int32); dark = np.asarray(nib.load(p["dark"]).dataobj) > 0
    if lab.shape != S.shape[:3] or dark.shape != S.shape[:3]: raise ValueError(f"{sid}: candidate / dark map not on the SWI grid")
    xp = os.path.join(base, "review", f"{sid}_excluded.nii.gz"); bar = None
    if os.path.exists(xp): bar = np.asarray(nib.load(xp).dataobj) > 0; p["excl"] = xp
    swi = np.asarray(S.dataobj, np.float32)
    ext, M = RF.refine(lab, dark, swi, vox, grow_mm=grow_mm, barrier=bar, flagged=RF.flagged_ids(base, sid))
    rows = [dict(obj_id=k, source="shown", **v) for k, v in sorted(M.items())]
    rescued = []
    if rescue:
        dp = os.path.join(base, "work", f"{sid}_dropped.nii.gz")
        if os.path.exists(dp):
            p["dropped"] = dp
            dl = np.asarray(nib.load(dp).dataobj).astype(np.int32)
            ids = [int(float(r["drop_id"])) for r in _read_csv(os.path.join(base, "work", f"{sid}_dropped.csv"))
                   if (r.get("gate_id") or "") in RESCUE_GATES]
            seeds = np.where(np.isin(dl, ids) & (ext == 0), dl, 0)
            if seeds.any():
                walls = (ext > 0) | (bar if bar is not None else np.zeros(lab.shape, bool))
                g, MG = RF.refine(seeds, dark, swi, vox, grow_mm=grow_mm, barrier=walls)
                for k, v in sorted(MG.items()):
                    if v["extent_mm3"] >= MIN_MM3 and v["extent_slices"] >= MIN_SLICES:
                        ext[(g == k) & (ext == 0)] = RESCUE_OFFSET + k; rescued.append(k)
                        rows.append(dict(obj_id=RESCUE_OFFSET + k, source="rescued_dropped", **v))
    return ext.astype(np.int16), rows, p


def run(base, sid, grow_mm=20.0, rescue=False, out=None, run_detector=False):
    out = out or os.path.join(base, "variants", "fullextent")
    if run_detector:
        subprocess.run([sys.executable, os.path.join(HERE, "detect_css.py"), sid], check=True, env=dict(os.environ, CSS_BASE=base),
                       stdout=subprocess.DEVNULL)
    ext, rows, p = grow(base, sid, grow_mm, rescue)
    S = nib.load(p["swi"]); n_shown = sum(1 for r in rows if r["source"] == "shown"); n_resc = len(rows) - n_shown
    os.makedirs(out, exist_ok=True)
    nib.save(nib.Nifti1Image(ext, S.affine), os.path.join(out, f"{sid}_candidates.nii.gz"))
    cols = ["obj_id", "source"] + (list(rows[0].keys())[2:] if rows else [])
    with open(os.path.join(out, f"{sid}_fullextent.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols); w.writeheader(); [w.writerow(r) for r in rows]
    rec = dict(version=VERSION, study=sid, grow_mm=grow_mm, rescue_dropped=bool(rescue), n_shown=n_shown, n_rescued=n_resc,
               inputs={k: _sha(v) for k, v in p.items()},
               rule=f"production extent rule (refine.refine, {RF.VERSION}) with the growth limit raised from {RF.GROW_MM:g} to {grow_mm:g} mm",
               note="research variant for a paired test; never shown to a reader, never a label, never a decision")
    with open(os.path.join(out, f"{sid}_fullextent.json"), "w") as f: json.dump(rec, f, indent=1)
    return rec


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("study"); ap.add_argument("--grow-mm", type=float, default=20.0); ap.add_argument("--rescue-dropped", action="store_true")
    ap.add_argument("--run-detector", action="store_true"); ap.add_argument("--out", default="")
    a = ap.parse_args()
    from css_common import base as _base
    r = run(_base(), a.study, a.grow_mm, a.rescue_dropped, a.out or None, a.run_detector)
    print(f"{a.study}: full extent ({r['grow_mm']:g} mm limit) for {r['n_shown']} shown candidates"
          + (f", {r['n_rescued']} dropped objects rescued" if r["rescue_dropped"] else ""))
