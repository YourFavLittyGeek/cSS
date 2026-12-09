#!/usr/bin/env python
"""final_s027.py - owner follow-up 2026-12-09 item 1: Study-027 label check (READ-ONLY on the live project; one APFS clone, no detector run).

For the Study-027 lesions the owner tagged real cSS in the Lost lesions review that measure > 5 mm deep (M2 pial_sd median < -5 mm, the
gallery 1.2 values) report, per lesion:
  label at the mark        majority anatomy label of the mark footprint (work/<ID>_seg_swispace = the labels the detector used) + shares
  nearest cortex mm        smallest distance from a footprint voxel to a cortex label (3 / 42 / 1000-2999 ctx-*)
  label depth              depth of the footprint inside the labelled tissue (mm from its outer edge) next to the detector's own brain-edge
                           distance (M2 dist_brain_edge_mm); label volumes per hemisphere (cortex / WM, L / R) as a recon-all sanity check
  mark-to-dark-band mm     distance from the footprint to the nearest dark-band voxel. Dark band = label-free local darkness: (SWI - mean
                           of its 1.5-4 mm ring) / MAD of the labelled tissue < -2.0, components >= 10 voxels (the detector's z needs the
                           cortex labels, which are what is being checked); 0 = the footprint lies on dark voxels
Grid: the inputs' sha256 against the detector manifest (same SWI / labels as the detector run) and the read time against the file times.
Writes --out/s027_labels.json (study code, lesion ids, numbers only); the clone is deleted at once."""
import argparse
import glob
import hashlib
import json
import os
import shutil
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import clone_reconcile as CR  # noqa: E402
import p1_analysis as PA  # noqa: E402
import rule_counterfactual as RC  # noqa: E402
from p1_free_read_analysis import W, to_mark  # noqa: E402

S = "Study-027"
TOOL = "final_s027/1.0"
NAMES = {0: "unknown / outside labels", 2: "Left-Cerebral-White-Matter", 41: "Right-Cerebral-White-Matter", 3: "Left-Cerebral-Cortex",
         42: "Right-Cerebral-Cortex", 4: "Left-Lateral-Ventricle", 43: "Right-Lateral-Ventricle", 24: "CSF", 77: "WM-hypointensities",
         10: "Left-Thalamus", 49: "Right-Thalamus", 11: "Left-Caudate", 50: "Right-Caudate", 12: "Left-Putamen", 51: "Right-Putamen"}


def lut():
    p = os.path.join(os.environ.get("FREESURFER_HOME", "/Applications/freesurfer"), "FreeSurferColorLUT.txt")
    d = dict(NAMES)
    if os.path.exists(p):
        for ln in open(p):
            t = ln.split()
            if len(t) >= 2 and t[0].isdigit():
                d.setdefault(int(t[0]), t[1])
    return d


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def main(argv=None):
    from scipy import ndimage as ndi
    ap = argparse.ArgumentParser(); ap.add_argument("--base", default="~/Percival_project"); ap.add_argument("--workdir", required=True)
    ap.add_argument("--out", required=True); ap.add_argument("--gallery", required=True); ap.add_argument("--depth", type=float, default=5.0)
    a = ap.parse_args(argv)
    B, Wd, O, G = (os.path.abspath(os.path.expanduser(x)) for x in (a.base, a.workdir, a.out, a.gallery))
    os.makedirs(O, exist_ok=True); os.makedirs(Wd, exist_ok=True)
    tags = json.load(open(os.path.join(G, "tags.json")))["tags"]; idx = json.load(open(os.path.join(G, "index.json")))["lesions"]
    sel = [x for x in idx if x["study"] == S and (tags.get(f"{S}|{x['source']}|{x['lesion']}") or {}).get("tag", "").startswith("real")
           and ((x.get("m2") or {}).get("pial_sd") or {}).get("median", 0) < -a.depth]
    rec = next(r for r in W.load(B) if r.get("study") == S and r.get("phase") == "A")
    man = (RC.jread(os.path.join(B, "review", f"{S}_manifest.json")) or {}).get("detect") or {}
    clone = os.path.join(Wd, f"{S}_{os.getpid()}")
    out = dict(tool=TOOL, study=S, run_at=time.strftime("%Y-%m-%d %H:%M:%S"), depth_rule_mm=a.depth,
               label="development data; owner tags (one reader); read-only, no detector run", lesions=[])
    try:
        CR.clone_inputs(B, S, clone)
        swi = os.path.join(clone, "data", f"{S}_swi.nii"); segp = os.path.join(clone, "work", f"{S}_seg_swispace.nii.gz")
        ins = man.get("inputs") or {}
        out["grid"] = dict(swi_same_as_detector_run=sha(swi) == (ins.get("swi") or {}).get("sha256"),
                           labels_same_as_detector_run=sha(segp) == (ins.get("labels") or {}).get("sha256"),
                           detector_run_at=man.get("run_at"), free_read_at=rec.get("started_at"),
                           read_grid=rec.get("grid"), anatomy=man.get("anatomy"))
        grid = CR.Grid(swi); vox = np.sqrt((grid.affine[:3, :3] ** 2).sum(0))
        I = np.asarray(grid.can.dataobj).astype(np.float32); seg = grid.load(segp)
        names = lut()
        brain = ndi.binary_fill_holes(I > 0)
        tissue = (seg > 0) & (seg != 24)
        cortex = np.isin(seg, (3, 42)) | ((seg >= 1000) & (seg < 3000))
        d_cortex = ndi.distance_transform_edt(~cortex, sampling=vox)
        d_tis = ndi.distance_transform_edt(tissue, sampling=vox)
        vv = float(np.prod(vox)) / 1000.0
        hemi = dict(cortex_ml=dict(L=round(float((np.isin(seg, (3,)) | ((seg >= 1000) & (seg < 2000))).sum()) * vv, 1),
                                   R=round(float((np.isin(seg, (42,)) | ((seg >= 2000) & (seg < 3000))).sum()) * vv, 1)),
                    wm_ml=dict(L=round(float((seg == 2).sum()) * vv, 1), R=round(float((seg == 41).sum()) * vv, 1)))
        hemi["cortex_L_over_R"] = round(hemi["cortex_ml"]["L"] / max(hemi["cortex_ml"]["R"], 1e-6), 3)
        hemi["wm_L_over_R"] = round(hemi["wm_ml"]["L"] / max(hemi["wm_ml"]["R"], 1e-6), 3)
        out["label_volumes"] = hemi
        v = I[tissue]; mad = 1.4826 * float(np.median(np.abs(v - np.median(v))))     # scale from labelled tissue (the SWI is not skull-stripped)
        def boxmean(a, r_mm):
            sz = [max(1, int(round(2 * r_mm / x)) | 1) for x in vox]
            return ndi.uniform_filter(a.astype(np.float32), size=sz, mode="nearest"), float(np.prod(sz))
        so, no = boxmean(I * brain, 4.0); co, _ = boxmean(brain, 4.0); si, ni = boxmean(I * brain, 1.5); ci, _ = boxmean(brain, 1.5)
        ring = (so * no - si * ni) / np.maximum(co * no - ci * ni, 1e-3); del so, co, si, ci
        z = (I - ring) / mad; del ring                                               # dark against its own 1.5-4 mm surroundings
        dark = brain & (z < -2.0)
        lab, n = ndi.label(dark); sz = np.bincount(lab.ravel()); keep = sz >= 10; keep[0] = False
        dark = keep[lab]; del lab
        d_dark = ndi.distance_transform_edt(~dark, sampling=vox)
        # the lesions' footprints exactly as part M (free-read marks grouped into lesions; marked lesions from the owner's marks)
        # free-read marks -> lesions WITHOUT a detector run: part M groups marks on arm-B objects (a detector run, not done here while the
        # G0V pass holds the one detector slot) + touching footprints in one territory; here touching footprints only, and each group is
        # matched to the gallery lesion whose recorded centre (rounded footprint mean) it reproduces exactly; no exact match -> reported
        marks = []
        for l in rec.get("lesions") or []:
            mm = to_mark(l); fp = CR.footprint(mm, grid.shape)
            marks.append(dict(m=mm, fp=fp, objects=[], hemi=mm.get("hemisphere"), territory=PA.territory(fp, seg, grid) if len(fp) else 0))
        cand = [[marks[i]["fp"] for i in g] for g in PA.group_lesions(marks, np.array(grid.shape))]
        cand += [[m["fp"]] for m in marks]                                # single marks too (in case arm-B objects split a group)
        def ctr(fps):
            f = [x for x in fps if len(x)]
            return tuple(int(v) for v in np.round(np.unique(np.vstack(f), axis=0).mean(0))) if f else None
        groups = {}
        for x in sel:
            if x["source"] == "free_read":
                hit = [c for c in cand if ctr(c) == tuple(x.get("centre_vox") or ())]
                if hit:
                    groups[("free_read", x["lesion"])] = hit[0]
        import p21_verify as PV
        _, marked = PV.exam_sets(B)
        mk = {str(m.get("missed_id")): m for m in RC.study_marks(os.path.join(B, "review"), S)}
        for x in marked.get(S, []):
            groups[("marked", x["lesion"])] = [CR.footprint(mk[str(i)], grid.shape) for i in x["marks"] if str(i) in mk]
        for x in sel:
            fps = [f for f in groups.get((x["source"], x["lesion"]), []) if len(f)]
            if not fps:
                out["lesions"].append(dict(source=x["source"], lesion=x["lesion"], status="no footprint")); continue
            u = np.unique(np.vstack(fps), axis=0); t = tuple(u.T)
            labs, cnt = np.unique(seg[t], return_counts=True); o = np.argsort(-cnt)
            m2 = x.get("m2") or {}
            out["lesions"].append(dict(
                source=x["source"], lesion=x["lesion"], tag=tags[f"{S}|{x['source']}|{x['lesion']}"]["tag"], bucket=x["bucket"], n_vox=int(len(u)),
                label_at_mark=names.get(int(labs[o[0]]), str(int(labs[o[0]]))),
                label_shares={names.get(int(labs[i]), str(int(labs[i]))): round(float(cnt[i]) / len(u), 3) for i in o[:3]},
                nearest_cortex_mm=round(float(d_cortex[t].min()), 2), cortex_mm_median=round(float(np.median(d_cortex[t])), 2),
                pial_sd_mm=dict(min=(m2.get("pial_sd") or {}).get("min"), median=(m2.get("pial_sd") or {}).get("median")),
                depth_in_labels_mm=round(float(np.median(d_tis[t])), 2), dist_detector_brain_edge_mm=(m2.get("dist_brain_edge_mm") or {}).get("median"),
                dark_band_wm_labelled_share=round(float((np.isin(seg, (2, 41)) & dark)[t].sum() / max(1, dark[t].sum())), 3) if dark[t].any() else None,
                mark_to_dark_band_mm=dict(min=round(float(d_dark[t].min()), 2), median=round(float(np.median(d_dark[t])), 2)),
                footprint_dark_share=round(float(dark[t].mean()), 3), local_z_p5=round(float(np.percentile(z[t], 5)), 2)))
    finally:
        shutil.rmtree(clone, ignore_errors=True)
    json.dump(out, open(os.path.join(O, "s027_labels.json"), "w"), indent=1)
    print(json.dumps(out["grid"])); print(json.dumps(out.get("label_volumes")))
    for r in out["lesions"]:
        print(r.get("source"), r.get("lesion"), r.get("label_at_mark"), "cortex", r.get("nearest_cortex_mm"), "psd", (r.get("pial_sd_mm") or {}).get("median"),
              "inLab", r.get("depth_in_labels_mm"), "brainEdge", r.get("dist_detector_brain_edge_mm"), "dark", r.get("mark_to_dark_band_mm"), r.get("footprint_dark_share"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
