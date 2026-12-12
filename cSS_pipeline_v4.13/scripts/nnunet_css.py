#!/usr/bin/env python3
"""nnU-Net baseline for cSS segmentation, scored like the detector (research only; training runs on your Mac, not in Percival).

usage: nnunet_css.py export  --reader NAME --raw NNUNET_RAW [--studies S1,S2 | all] [--dataset-id 501] [--with-unoutlined]
                             [--patients CSV]
       nnunet_css.py objects --pred DIR [--pred DIR ...] --out DIR [--min-mm3 25]

export   writes an nnU-Net v2 raw dataset (DatasetNNN_cSS) from your corrected outlines:
           imagesTr/ID_0000.nii.gz   the SWI (data/ID_swi.nii, native grid, unchanged)
           labelsTr/ID.nii.gz        1 = your corrected outline of a candidate you called cSS; 2 = ignore (no loss): cSS you called but
                                     did not outline (its 5 mm extent + 1 voxel) and your missed marks (a 5 mm ball), because their true
                                     extent is unknown; 0 = background (everything else, including candidates you called not cSS)
           dataset.json              channel SWI, labels background / cSS / ignore (nnU-Net's partial-label 'ignore', the highest label)
           splits_final.json         5 folds grouped by PATIENT (two exams of one patient never sit in train and validation together);
                                     copy it to nnUNet_preprocessed/DatasetNNN_cSS/ after planning
           export_manifest.json      the studies, partitions, voxel counts and input sha256
         Only studies with at least one corrected outline are exported unless --with-unoutlined (studies with calls but no outline add
         background from the candidates you called not cSS). Locked test / held-out studies are skipped before any of their marks are read
         (the same rule as compare_detectors.py); there is no switch to include them.
objects  turns nnU-Net predictions (ID.nii.gz, 1 = cSS; the cross-validation fold_*/validation folders give every exam a prediction from a
         model that never trained on it) into numbered objects DIR/ID_candidates.nii.gz on the SWI grid (26-connected; objects smaller
         than --min-mm3 dropped, default 25 mm3 = the detector's size gate), so compare_detectors.py --variant nnunet=DIR scores them
         against your marks exactly like the detector."""
import argparse, glob, hashlib, json, os, sys
import numpy as np, pandas as pd, nibabel as nib
from scipy import ndimage as ndi
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import compare_detectors as CD               # noqa: E402
import detect_css_fullextent as FX            # noqa: E402

IGNORE_MM = 5.0


def _sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""): h.update(b)
    return h.hexdigest()[:16]


def _ball(shape, pt, vox, r_mm):
    m = np.zeros(shape, bool); r = np.ceil(r_mm / vox).astype(int)
    sl = tuple(slice(max(c - k, 0), min(c + k + 1, n)) for c, k, n in zip(pt, r, shape))
    g = np.ogrid[sl]; d2 = sum(((gi - c) * v) ** 2 for gi, c, v in zip(g, pt, vox))
    m[sl] = d2 <= r_mm ** 2
    return m


def patient_keys(path, studies):
    keys = {}
    if path and os.path.exists(path):
        m = pd.read_csv(path, dtype=str).fillna("")
        sc = "study" if "study" in m.columns else ("study_id" if "study_id" in m.columns else None)
        pc = next((c for c in ("patient_key", "patient", "patient_id") if c in m.columns), None)
        if sc and pc: keys = {r[sc]: r[pc] for _, r in m.iterrows() if r[pc]}
    return {s: keys.get(s) or s for s in studies}                  # unknown patient: the study is its own group


def splits(groups, k=5):
    """deterministic patient-grouped folds: patients sorted by exam count (largest first), each to the currently smallest fold"""
    by = {}
    for s, p in groups.items(): by.setdefault(p, []).append(s)
    folds = [[] for _ in range(min(k, len(by)) or 1)]
    for p in sorted(by, key=lambda p: (-len(by[p]), p)): min(folds, key=len).extend(sorted(by[p]))
    allc = sorted(groups)
    return [dict(train=[c for c in allc if c not in f], val=sorted(f)) for f in folds]


def export(B, reader, raw, studies=None, dsid=501, with_unoutlined=False, patients=None):
    if not studies:
        studies = sorted({os.path.basename(p).split("_calls")[0] for p in glob.glob(os.path.join(B, "review", "*_calls*.csv"))}
                         | {os.path.basename(p).split("_refmask_by_")[0] for p in glob.glob(os.path.join(B, "review", "*_refmask_by_*.nii.gz"))})
    ds = os.path.join(raw, f"Dataset{dsid:03d}_cSS"); done, skipped = [], []
    for sid in studies:
        if CD.partition(B, sid) == "test": skipped.append((sid, "locked test / held-out study: not opened")); continue
        swi_p = os.path.join(B, "data", f"{sid}_swi.nii")
        if not os.path.exists(swi_p): skipped.append((sid, "no SWI")); continue
        S = nib.load(swi_p); shp = S.shape[:3]; vox = np.asarray(S.header.get_zooms()[:3], float)
        mk = CD.load_marks(B, sid, reader, shp)
        if not mk["outlines"] and not (with_unoutlined and mk["has_calls"]): skipped.append((sid, "no corrected outline")); continue
        lab = np.zeros(shp, np.uint8)
        unout = [c for c in mk["pos"] if c not in mk["outlines"]]
        if unout:
            ext = FX.grow(B, sid, 5.0, False)[0]
            lab[ndi.binary_dilation(np.isin(ext, unout), iterations=1)] = 2
        for p in mk["missed"]: lab[_ball(shp, p, vox, IGNORE_MM)] = 2
        for m in mk["outlines"].values(): lab[m] = 1
        os.makedirs(os.path.join(ds, "imagesTr"), exist_ok=True); os.makedirs(os.path.join(ds, "labelsTr"), exist_ok=True)
        img = nib.Nifti1Image(np.asarray(S.dataobj, np.float32), S.affine); img.set_qform(S.affine, 1); img.set_sform(S.affine, 1)
        nib.save(img, os.path.join(ds, "imagesTr", f"{sid}_0000.nii.gz"))
        li = nib.Nifti1Image(lab, S.affine); li.set_qform(S.affine, 1); li.set_sform(S.affine, 1)
        nib.save(li, os.path.join(ds, "labelsTr", f"{sid}.nii.gz"))
        done.append(dict(study=sid, partition=CD.partition(B, sid) or "unknown", cSS_vox=int((lab == 1).sum()), ignore_vox=int((lab == 2).sum()),
                         n_outlines=len(mk["outlines"]), n_unoutlined_cSS=len(unout), n_missed_marks=len(mk["missed"]), swi_sha256=_sha(swi_p)))
    if not done: return dict(ok=False, dataset=ds, exported=done, skipped=skipped)
    json.dump(dict(channel_names={"0": "SWI"}, labels={"background": 0, "cSS": 1, "ignore": 2}, numTraining=len(done), file_ending=".nii.gz",
                   name="cSS", description="cSS corrected outlines (expert-corrected AI segmentation, anchored on the ALBUS extent); "
                   "research only, development studies only"), open(os.path.join(ds, "dataset.json"), "w"), indent=1)
    if patients is None:
        guess = os.path.join(os.path.dirname(HERE), "reference_audit", "117_review_recovery", "manifest_117.csv")
        patients = guess if os.path.exists(guess) else None
    groups = patient_keys(patients, [d["study"] for d in done])
    SP = splits(groups); json.dump(SP, open(os.path.join(ds, "splits_final.json"), "w"), indent=1)
    json.dump(dict(exported=done, skipped=[dict(study=s, reason=r) for s, r in skipped], reader=reader, patients_file=patients,
                   n_patients=len(set(groups.values()))), open(os.path.join(ds, "export_manifest.json"), "w"), indent=1)
    return dict(ok=True, dataset=ds, exported=done, skipped=skipped, n_patients=len(set(groups.values())), n_folds=len(SP))


def objects(preds, out, min_mm3=25.0):
    os.makedirs(out, exist_ok=True); n = 0
    files = sorted(p for d in preds for p in glob.glob(os.path.join(d, "*.nii.gz")))
    for p in files:
        sid = os.path.basename(p)[:-7]
        I = nib.load(p); a = np.asarray(I.dataobj) == 1; vox = np.asarray(I.header.get_zooms()[:3], float)
        L, k = ndi.label(a, structure=np.ones((3, 3, 3), bool))
        if k and min_mm3 > 0:
            sz = ndi.sum(np.ones(L.shape), L, index=np.arange(1, k + 1)) * float(np.prod(vox))
            keep = np.zeros(k + 1, bool); keep[1:] = sz >= min_mm3
            L = np.where(keep[L], L, 0); _, inv = np.unique(L, return_inverse=True); L = inv.reshape(L.shape)
        nib.save(nib.Nifti1Image(L.astype(np.int16), I.affine), os.path.join(out, f"{sid}_candidates.nii.gz")); n += 1
    return n


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0]); sp = ap.add_subparsers(dest="cmd", required=True)
    e = sp.add_parser("export"); e.add_argument("--reader", default=""); e.add_argument("--raw", required=True)
    e.add_argument("--studies", default="all"); e.add_argument("--dataset-id", type=int, default=501)
    e.add_argument("--with-unoutlined", action="store_true"); e.add_argument("--patients", default=None)
    o = sp.add_parser("objects"); o.add_argument("--pred", action="append", required=True); o.add_argument("--out", required=True)
    o.add_argument("--min-mm3", type=float, default=25.0)
    a = ap.parse_args()
    if a.cmd == "export":
        from css_common import base as _base
        R = export(_base(), a.reader, a.raw, None if a.studies == "all" else [s for s in a.studies.split(",") if s], a.dataset_id,
                   a.with_unoutlined, a.patients)
        for s, r in R["skipped"]: print(f"skipped {s}: {r}")
        if not R["ok"]: sys.exit("nothing exported (no development study with a corrected outline)")
        print(f"exported {len(R['exported'])} studies ({R['n_patients']} patients, {R['n_folds']} patient-grouped folds) to {R['dataset']}")
    else:
        print(f"{objects(a.pred, a.out, a.min_mm3)} predictions turned into objects in {a.out}")
