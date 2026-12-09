#!/usr/bin/env python
"""final_gallery.py - FINAL JOB part M3 (2026-12-09): a LOCAL picture gallery of every lesion the current defaults do not show.

usage: final_gallery.py --base PROJECT --m-out ~/PERCIVAL_FINAL/m_out --workdir ~/PERCIVAL_FINAL/g_work --gallery ~/PERCIVAL_FINAL/gallery
                        [--studies S1,S2] [--python PY] [--timeout 3600] [--pensieve DIR]

For each exam of the M pass (m_out/per/<study>.json) with at least one lesion whose BASE fate is not "shown": a fresh clone of the exam's
inputs (clone_reconcile.clone_inputs, outside the project), ONE run of the measure runner (scripts/detect_css_measure.py; its lists are
byte-identical to detect_css.py with the same flags - verified in the M pass and by tests/test_final_detector.py) with the M pass's BASE
flags (+ the arm-B run for free-read exams, needed to group the reader's marks into lesions exactly as the M pass did), then per lesion one
PNG: axial / coronal / sagittal through the lesion centre, 40 mm field, each plane twice (SWI alone | SWI + overlays): the reader's mark
(red), the generation zone (cyan outline), z < -2 (yellow), shown objects nearby (green) and excluded objects (orange); the M2 numbers
under the panels. gallery/index.json lists the lesions (study code, source, lesion number, bucket, M2 numbers, picture file name).

NEVER committed: pictures and index stay in --gallery (local, outside the project, not synced); the clone is deleted after each exam.
The live project is fingerprinted before and after every detector run (any change -> STOP, exit 6). Owner tags are written by the app page
"Lost lesions review" into gallery/tags.json (a separate file, never calls)."""
import argparse
import json
import os
import shutil
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import final_m as FM  # noqa: E402
from final_m import CR, PCR, PA, FA, RC, to_mark  # noqa: E402

TOOL = "final_gallery/1.0"
TAGS = ["real cSS, clearly visible", "real but faint", "mark misplaced", "not cSS on second look", "unsure"]
FIELD_MM = 40.0


def lost(per):
    return [L for L in per.get("lesions", []) if (L.get("fate", {}).get("BASE") or {}).get("cls") not in ("shown", None)]


def lesion_footprints(B, rv, s, grid, SS, SEG, rec, marked):
    """the same lesion construction as final_m.analyse -> {(source, lesion): [footprints]}"""
    out = {}
    if rec is not None:
        marks = []
        for l in rec.get("lesions") or []:
            mm = to_mark(l); fp = CR.footprint(mm, grid.shape)
            ob = sorted(CR.match(fp, SS["ARMB"]["shown"], grid, centroids=SS["ARMB"]["centroids"].get("shown"))) if "ARMB" in SS else []
            marks.append(dict(m=mm, fp=fp, objects=ob, territory=PA.territory(fp, SEG, grid), hemi=mm.get("hemisphere")))
        for gi, g in enumerate(PA.group_lesions(marks, np.array(grid.shape)) if marks else [], 1):
            out[("free_read", gi)] = [marks[i]["fp"] for i in g]
    if marked:
        mk = {str(m.get("missed_id")): m for m in RC.study_marks(rv, s)}
        for x in marked:
            ms = [mk[str(mid)] for mid in x["marks"] if str(mid) in mk]
            out[("marked", x["lesion"])] = [CR.footprint(m, grid.shape) for m in ms]
    return out


def render(path, maps, fp, shown, excl, title, numbers):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from scipy import ndimage as ndi
    I = maps.Ic; vox = maps.vox; z = maps.z; zone = (maps.masks & 16) > 0
    M = np.zeros(I.shape, bool); M[tuple(fp.T)] = True
    c = np.round(fp.mean(0)).astype(int)
    half = [max(4, int(round(FIELD_MM / 2 / v))) for v in vox]
    sl = [slice(max(0, c[a] - half[a]), min(I.shape[a], c[a] + half[a] + 1)) for a in range(3)]
    lo, hi = np.percentile(I[I > 0], [1, 99]) if (I > 0).any() else (0, 1)
    fig, ax = plt.subplots(3, 2, figsize=(8.4, 12.6))
    planes = [("axial", 2), ("coronal", 1), ("sagittal", 0)]
    for r, (name, a) in enumerate(planes):
        idx = [sl[0], sl[1], sl[2]]; idx[a] = c[a]
        cut = lambda V: np.asarray(V[tuple(idx)])  # noqa: E731
        img, m, zz, zn, sh, ex = cut(I), cut(M), cut(z), cut(zone), cut(shown), cut(excl)
        dims = [d for d in range(3) if d != a]
        asp = vox[dims[1]] / vox[dims[0]]
        # the 2-D section has axes (dims[0], dims[1]); show dims[0] horizontally (R on the right in canonical RAS) and dims[1] upward
        show = lambda V: V.T  # noqa: E731
        for col in (0, 1):
            A = ax[r, col]
            A.imshow(show(img), cmap="gray", vmin=lo, vmax=hi, origin="lower", aspect=asp, interpolation="nearest")
            if col == 1:
                A.imshow(np.ma.masked_where(show(~(zz < -2.0)), show(zz < -2.0)), cmap="autumn_r", alpha=0.35, origin="lower", aspect=asp, interpolation="nearest")
                for V, colr in ((zn, "cyan"), (sh > 0, "lime"), (ex > 0, "orange"), (m, "red")):
                    if V.any():
                        A.contour(show(V.astype(float)), levels=[0.5], colors=colr, linewidths=0.9, origin="lower")
            A.set_title(f"{name} {'SWI' if col == 0 else 'mark red, zone cyan, z<-2 yellow, shown green, excluded orange'}", fontsize=7)
            A.set_xticks([]); A.set_yticks([])
    fig.suptitle(title, fontsize=9)
    fig.text(0.02, 0.005, numbers, fontsize=6.5, family="monospace", va="bottom")
    fig.subplots_adjust(bottom=0.12, top=0.95, hspace=0.12, wspace=0.03)
    fig.savefig(path, dpi=110); plt.close(fig)


def numbers_text(L):
    m = L.get("m2") or {}
    keys = ("n_vox", "z_min", "z_p5", "z_median", "ring_z_min", "frac_z_below_2", "frac_z_below_thr", "dark_vs_cortex_sd", "dark_vs_csf",
            "sato_max_pct", "ridge_pct_needed", "dist_zone_mm", "dist_brain_edge_mm", "pial_sd", "share", "surface_orientation")
    parts = [f"{k}={json.dumps(m[k]) if isinstance(m[k], dict) else m[k]}" for k in keys if k in m]
    f = L["fate"]["BASE"]
    head = f"bucket {f.get('bucket')} | stage {f.get('stage')} | zone {f.get('zone_sub')} | lobe {L.get('lobe')} | marks {L.get('n_marks')}"
    lines, cur = [head], ""
    for p in parts:
        if len(cur) + len(p) > 120:
            lines.append(cur); cur = ""
        cur += p + "  "
    lines.append(cur)
    return "\n".join(lines)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", required=True); ap.add_argument("--m-out", required=True); ap.add_argument("--workdir", required=True)
    ap.add_argument("--gallery", required=True); ap.add_argument("--studies", default=""); ap.add_argument("--python", default=sys.executable)
    ap.add_argument("--timeout", type=int, default=3600); ap.add_argument("--pensieve", default="")
    a = ap.parse_args(argv)
    B = os.path.abspath(os.path.expanduser(a.base)); rv = os.path.join(B, "review")
    Wd, G, MO = (os.path.abspath(os.path.expanduser(x)) for x in (a.workdir, a.gallery, a.m_out))
    for d in (Wd, G):
        if not FA._outside(B, d):
            sys.exit("refusing: work and gallery folders must be outside the project and not synced")
    os.makedirs(Wd, exist_ok=True); os.makedirs(G, exist_ok=True)
    N = FM.base_flags()
    recs, marked = FM.PV.exam_sets(B)
    dev = FM._development(B)
    ip = os.path.join(G, "index.json")
    index = json.load(open(ip)) if os.path.exists(ip) else dict(tool=TOOL, tags=TAGS, lesions=[], done=[])
    pers = sorted(p for p in os.listdir(os.path.join(MO, "per")) if p.endswith(".json"))
    for pf in pers:
        per = json.load(open(os.path.join(MO, "per", pf))); s = per.get("study")
        if not s or (a.studies and s not in a.studies.split(",")) or s in index["done"] or s in FM.EXCLUDED:
            continue
        L0 = lost(per)
        if not L0:
            index["done"].append(s); continue
        if dev is not None and s not in dev:
            continue
        man = RC.jread(os.path.join(rv, f"{s}_manifest.json")) or {}
        args = ((man.get("detect") or {}).get("args") or [s, "-2.5", "85", "3"])
        clone = os.path.join(Wd, f"{s}_{os.getpid()}_{int(time.time())}"); snapdir = os.path.join(Wd, f"_snap_{s}")
        try:
            CR.clone_inputs(B, s, clone, a.pensieve or None)
            swi = next(p for p in (os.path.join(clone, "data", f"{s}_swi.nii"), os.path.join(clone, "data", f"{s}_swi.nii.gz")) if os.path.exists(p))
            snaps = {}
            arms = [("MEAS", os.path.join(FM.ROOT, "scripts", "detect_css_measure.py"), N)]
            if s in recs:
                arms.append(("ARMB", os.path.join(FM.ROOT, "scripts", "detect_css.py"), FA.ARMB_FLAGS))
            for name, d_, flags in arms:
                before = PCR.dir_fingerprint(B)
                rc, dt, err = PCR.run(d_, s, args, clone, flags, a.python, a.timeout)
                if PCR.dir_fingerprint(B) != before:
                    print(s, "LIVE FILES CHANGED - STOP"); return 6
                if rc:
                    raise RuntimeError(f"{name} rc={rc}")
                dest = os.path.join(snapdir, name); PCR.snap(clone, s, dest)
                for pat in ("work/{s}_gen.nii.gz",):
                    q = os.path.join(clone, pat.format(s=s))
                    if os.path.exists(q):
                        shutil.copy2(q, os.path.join(dest, os.path.basename(q)))
                npz = os.path.join(clone, "work", f"{s}_m2maps.npz")
                if os.path.exists(npz):
                    shutil.move(npz, os.path.join(dest, "m2maps.npz"))
                snaps[name] = dest
            grid = CR.Grid(swi); grid.sid = s
            SS = {k: CR.study_sets(grid, d, d) for k, d in snaps.items()}
            SEG = grid.load(os.path.join(clone, "work", f"{s}_seg_swispace.nii.gz"))
            maps = FM.Maps(os.path.join(snaps["MEAS"], "m2maps.npz"), grid)
            # orientation self-check: the dump's generation zone (oriented by Maps) must equal generation bit 1 of the detector's own
            # gen.nii.gz loaded through the reviewer grid; any disagreement means M2 numbers / pictures are misplaced for this exam
            gen = grid.load(os.path.join(snaps["MEAS"], f"{s}_gen.nii.gz"))
            agree = float(np.mean(((maps.masks & 16) > 0) == ((np.asarray(gen).astype(np.uint8) & 1) > 0)))
            index.setdefault("orientation_check", {})[s] = round(agree, 5)
            FPS = lesion_footprints(B, rv, s, grid, SS, SEG, recs.get(s), marked.get(s))
            shown = SS["MEAS"]["shown"]; excl = SS["MEAS"]["excl"] if SS["MEAS"]["excl"] is not None else np.zeros(grid.shape, np.int32)
            for L in L0:
                fps = [f for f in FPS.get((L["source"], L["lesion"]), []) if len(f)]
                if not fps:
                    continue
                fp = np.unique(np.vstack(fps), axis=0)
                name = f"{s}_{L['source']}_{L['lesion']}.png"
                render(os.path.join(G, name), maps, fp, shown, excl, f"{s}  {L['source']} lesion {L['lesion']}  (development data)", numbers_text(L))
                index["lesions"].append(dict(study=s, source=L["source"], lesion=L["lesion"], bucket=L["fate"]["BASE"].get("bucket"),
                                             stage=L["fate"]["BASE"].get("stage"), zone_sub=L["fate"]["BASE"].get("zone_sub"), lobe=L.get("lobe"),
                                             five_class=L.get("five_class"), m2=L.get("m2"), picture=name))
            index["done"].append(s)
            print(s, len(L0), "lost lesions drawn", flush=True)
        except Exception as e:  # noqa: BLE001 - one exam failing is recorded, the batch goes on
            index.setdefault("failed", {})[s] = f"{type(e).__name__}: {str(e)[:160]}"; print(s, "failed", e, flush=True)
        finally:
            shutil.rmtree(clone, ignore_errors=True); shutil.rmtree(snapdir, ignore_errors=True)
            json.dump(index, open(ip, "w"), indent=1, default=str)
    return 0


if __name__ == "__main__":
    sys.exit(main())
