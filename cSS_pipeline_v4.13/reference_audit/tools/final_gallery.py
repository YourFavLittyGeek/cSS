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

TOOL = "final_gallery/1.2"   # 1.1 (owner 2026-12-09): 30 mm field, bilinear SWI, voxel-edge outlines, dpi 200, voxel sizes in the title, --rerender;
                              # 1.2: true voxel sizes (affine column lengths, final_m.vox_of), slice thickness from the M pass acquisition record,
                              # --rerender recomputes the M2 numbers with the true voxel sizes (stored next to the old ones)
TAGS = ["real cSS, clearly visible", "real but faint", "mark misplaced", "not cSS on second look", "unsure"]
FIELD_MM = 30.0
DPI = 200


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


def edge_segments(D, x0, y0, dx, dy):
    """voxel-edge outline of a 2-D boolean image D (rows = y, cols = x; pixel (r, c) spans x0 + c*dx .. +dx, y0 + r*dy .. +dy):
    the segments between pixels that differ - an outline drawn with nearest-neighbour semantics (no interpolation)"""
    P = np.pad(D.astype(bool), 1); segs = []
    rr, cc = np.nonzero(P[1:, :] != P[:-1, :])            # horizontal edges: between row r-1 and r of D (padded index r)
    for r, c in zip(rr, cc):
        if 1 <= c <= D.shape[1]:
            y = y0 + r * dy; x = x0 + (c - 1) * dx; segs.append([(x, y), (x + dx, y)])
    rr, cc = np.nonzero(P[:, 1:] != P[:, :-1])            # vertical edges
    for r, c in zip(rr, cc):
        if 1 <= r <= D.shape[0]:
            x = x0 + c * dx; y = y0 + (r - 1) * dy; segs.append([(x, y), (x, y + dy)])
    return segs


def render(path, maps, fp, shown, excl, title, numbers, acq=None):
    """3 planes x (SWI | SWI + overlays) through the lesion centre. Physical mm axes centred on the lesion, FIELD_MM x FIELD_MM per panel
    (thick slices stay tall: each voxel is drawn at its true size); SWI bilinear, z < -2 fill and every outline nearest (voxel edges)."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.collections import LineCollection
    I = maps.Ic; vox = [float(v) for v in maps.vox]; z = maps.z; zone = (maps.masks & 16) > 0
    M = np.zeros(I.shape, bool); M[tuple(fp.T)] = True
    c = np.round(fp.mean(0)).astype(int)
    H = FIELD_MM / 2
    half = [int(np.ceil(H / v)) + 1 for v in vox]
    sl = [slice(max(0, c[a] - half[a]), min(I.shape[a], c[a] + half[a] + 1)) for a in range(3)]
    lo, hi = np.percentile(I[I > 0], [1, 99]) if (I > 0).any() else (0, 1)
    thick = int(np.argmax(vox)); inpl = [vox[d] for d in range(3) if d != thick]
    st = (acq or {}).get("slice_mm", (acq or {}).get("slice_thickness_mm"))
    sub = (f"in-plane {inpl[0]:.3g} x {inpl[1]:.3g} mm | slice thickness {st if st is not None else 'not recorded'} mm "
           f"(spacing {vox[thick]:.3g} mm) | reviewer grid voxel i,j,k {int(c[0])},{int(c[1])},{int(c[2])} (0-based)")
    fig, ax = plt.subplots(3, 2, figsize=(8.4, 12.6))
    planes = [("axial", 2), ("coronal", 1), ("sagittal", 0)]
    for r, (name, a) in enumerate(planes):
        idx = [sl[0], sl[1], sl[2]]; idx[a] = c[a]
        cut = lambda V: np.asarray(V[tuple(idx)])  # noqa: E731
        img, m, zz, zn, sh, ex = cut(I), cut(M), cut(z), cut(zone), cut(shown), cut(excl)
        d0, d1 = [d for d in range(3) if d != a]
        # the 2-D section has axes (d0, d1); d0 horizontal (R on the right in canonical RAS), d1 upward; mm relative to the lesion centre
        x0 = (sl[d0].start - c[d0] - 0.5) * vox[d0]; y0 = (sl[d1].start - c[d1] - 0.5) * vox[d1]
        ext = (x0, x0 + img.shape[0] * vox[d0], y0, y0 + img.shape[1] * vox[d1])
        show = lambda V: V.T  # noqa: E731
        for col in (0, 1):
            A = ax[r, col]
            A.imshow(show(img), cmap="gray", vmin=lo, vmax=hi, origin="lower", extent=ext, aspect="equal", interpolation="bilinear")
            if col == 1:
                A.imshow(np.ma.masked_where(show(~(zz < -2.0)), show(zz < -2.0)), cmap="autumn_r", alpha=0.35, origin="lower", extent=ext,
                         aspect="equal", interpolation="nearest")
                for V, colr in ((zn, "cyan"), (sh > 0, "lime"), (ex > 0, "orange"), (m, "red")):
                    if V.any():
                        A.add_collection(LineCollection(edge_segments(show(V), x0, y0, vox[d0], vox[d1]), colors=colr, linewidths=0.8))
            A.set_xlim(-H, H); A.set_ylim(-H, H)
            A.set_title(f"{name} {'SWI' if col == 0 else 'mark red, zone cyan, z<-2 yellow, shown green, excluded orange'}", fontsize=7)
            A.set_xticks([]); A.set_yticks([])
    fig.suptitle(f"{title}\n{sub}", fontsize=8)
    fig.text(0.02, 0.005, numbers + f"\nfield {FIELD_MM:g} mm per panel, true voxel aspect", fontsize=6.5, family="monospace", va="bottom")
    fig.subplots_adjust(bottom=0.12, top=0.94, hspace=0.14, wspace=0.03)
    fig.savefig(path, dpi=DPI); plt.close(fig)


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
    ap.add_argument("--rerender", action="store_true", help="redraw exactly the lesions already in gallery/index.json (same file names); tags.json is never touched")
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
    want = None
    if a.rerender:                       # the same lesions, the same picture names; the index keeps its lesion list
        if not index["lesions"]:
            sys.exit("refusing: --rerender needs an existing gallery/index.json")
        want = {(x["study"], x["source"], x["lesion"]): x for x in index["lesions"]}
        index.setdefault("rerender", {}).update(tool=TOOL, started=time.strftime("%Y-%m-%d %H:%M:%S"), done=[])
    pers = sorted(p for p in os.listdir(os.path.join(MO, "per")) if p.endswith(".json"))
    for pf in pers:
        per = json.load(open(os.path.join(MO, "per", pf))); s = per.get("study")
        if want is not None:
            if not s or (a.studies and s not in a.studies.split(",")) or s in index["rerender"]["done"] or not any(k[0] == s for k in want):
                continue
        elif not s or (a.studies and s not in a.studies.split(",")) or s in index["done"] or s in FM.EXCLUDED:
            continue
        L0 = lost(per)
        if want is not None:
            L0 = [L for L in L0 if (s, L["source"], L["lesion"]) in want]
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
            acq = per.get("acquisition") or {}          # recorded by the M pass from the exam's QC before any detector run (the clone's QC is
                                                        # rewritten by the detector without the raw headers, so it has no slice thickness)
            n_drawn = 0
            for L in L0:
                fps = [f for f in FPS.get((L["source"], L["lesion"]), []) if len(f)]
                if not fps:
                    continue
                fp = np.unique(np.vstack(fps), axis=0)
                name = f"{s}_{L['source']}_{L['lesion']}.png"
                if want is not None:            # 1.2: the M2 numbers again, now with the true voxel sizes (same footprint as final_m.analyse)
                    L = dict(L, m2=maps.measure(fp, grid))
                render(os.path.join(G, name), maps, fp, shown, excl, f"{s}  {L['source']} lesion {L['lesion']}  (development data)", numbers_text(L), acq)
                n_drawn += 1
                if want is not None:
                    x = want[(s, L["source"], L["lesion"])]
                    if x["picture"] != name:
                        raise RuntimeError(f"picture name changed: {x['picture']} -> {name}")
                    if "m2_diag_voxel" not in x:
                        x["m2_diag_voxel"] = x.get("m2")          # the M pass numbers (voxel size from the affine diagonal), kept for comparison
                    x.update(m2=L["m2"], voxel_mm=[round(float(v), 4) for v in maps.vox], slice_thickness_mm=acq.get("slice_mm"),
                             centre_vox=[int(v) for v in np.round(fp.mean(0))], rendered_by=TOOL)
                    continue
                index["lesions"].append(dict(study=s, source=L["source"], lesion=L["lesion"], bucket=L["fate"]["BASE"].get("bucket"),
                                             stage=L["fate"]["BASE"].get("stage"), zone_sub=L["fate"]["BASE"].get("zone_sub"), lobe=L.get("lobe"),
                                             five_class=L.get("five_class"), m2=L.get("m2"), picture=name))
            if want is not None:
                index["rerender"]["done"].append(s); index["rerender"].setdefault("drawn", {})[s] = n_drawn
            else:
                index["done"].append(s)
            print(s, n_drawn, "lost lesions drawn", flush=True)
        except Exception as e:  # noqa: BLE001 - one exam failing is recorded, the batch goes on
            index.setdefault("failed", {})[s] = f"{type(e).__name__}: {str(e)[:160]}"; print(s, "failed", e, flush=True)
        finally:
            shutil.rmtree(clone, ignore_errors=True); shutil.rmtree(snapdir, ignore_errors=True)
            tmp = ip + f".tmp{os.getpid()}"; json.dump(index, open(tmp, "w"), indent=1, default=str); os.replace(tmp, ip)   # atomic: the app page may read it meanwhile
    return 0


if __name__ == "__main__":
    sys.exit(main())
