"""p1_extent_verify.py - P1 merge review: outline (extent) effect of the soft rules, on FRESH APFS clones of the marked exams.
READ-ONLY on the live project (clones in --workdir; review/ and work/ fingerprinted before and after every detector run).

Why: uengine/imaging/refine.py (albus-extent/1.1) grows each candidate core through the detector dark map and treats EXCLUDED objects
as growth barriers. Under the new defaults (soft rules) most excluded objects become candidates and compete for voxels instead.

Per study, on one fresh clone:
  (a) production detector (0722a2c), production flags   -> refine(candidates, dark, swi, barrier = excluded)
  (b) branch detector, the app's new defaults            -> the same refine call on its outputs
Per production object (each (a) shown object is matched to the (b) object with the identical core voxel set): extent Dice (a) vs (b),
extent volume change (mm3 and %), count with Dice < 0.95.
Marked lesions (audit/p1_results/lesion_level_v1.json, marks from the live review/ missed_by files, MATCH_RULE of clone_reconcile):
  a lesion 'touches an extent' when any of its marks matches the extent of any production object. A class change because of extents =
  a lesion that touches a production object's extent in (a) but not the same object's extent in (b), or the reverse. Also reported: the
  lesion touching any (b) extent (including the soft-rule additions).
Writes only --out (JSON with study codes and counts). Prints codes and counts."""
import argparse
import json
import os
import shutil
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "scripts")); sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(ROOT, "unified_engine"))
import rule_counterfactual as RC  # noqa: E402
import clone_reconcile as CR  # noqa: E402
import p1_clone_runs as PCR  # noqa: E402
import p1_merge_verify as PMV  # noqa: E402
from uengine.imaging import refine as RF  # noqa: E402

TOOL = "p1_extent_verify/1.1"   # 1.1: refine called as refine.run() does (flagged ids from candidates.csv, albus-extent/1.2); flagged extents reported
DICE_CUT = 0.95


def extent_of(clone, sid, swi_path, dest):
    """refine() exactly as refine.run() calls it, on the clone's fresh detector outputs; the extent map is saved to dest (local only)"""
    import nibabel as nib
    S = nib.load(swi_path); C = nib.load(os.path.join(clone, "review", f"{sid}_candidates.nii.gz")); D = nib.load(os.path.join(clone, "work", f"{sid}_dark.nii.gz"))
    xp = os.path.join(clone, "review", f"{sid}_excluded.nii.gz"); X = None
    if os.path.exists(xp):
        XI = nib.load(xp); X = np.asarray(XI.dataobj) > 0 if XI.shape[:3] == S.shape[:3] else None
    fl = RF.flagged_ids(clone, sid)
    ext, M = RF.refine(np.asarray(C.dataobj), np.asarray(D.dataobj) > 0, np.asarray(S.dataobj, np.float32), S.header.get_zooms()[:3], barrier=X, flagged=fl)
    os.makedirs(dest, exist_ok=True); out = os.path.join(dest, f"{sid}_candidates_extent.nii.gz")
    nib.save(nib.Nifti1Image(ext.astype(np.int16), S.affine), out)
    return out, float(np.prod(S.header.get_zooms()[:3])), int(X.sum()) if X is not None else 0, fl, M


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default=os.path.expanduser("~/Percival_project"))
    ap.add_argument("--workdir", required=True); ap.add_argument("--prod-scripts", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--lesions", default=os.path.join(ROOT, "..", "audit", "p1_results", "lesion_level_v1.json"))
    ap.add_argument("--studies", default=""); ap.add_argument("--pensieve", default="")
    ap.add_argument("--python", default=sys.executable); ap.add_argument("--timeout", type=int, default=3600)
    a = ap.parse_args(argv)
    B = os.path.abspath(os.path.expanduser(a.base)); rv = os.path.join(B, "review")
    W, O = (os.path.abspath(os.path.expanduser(x)) for x in (a.workdir, a.out))
    for d in (W, O):
        if d == B or d.startswith(B + os.sep) or any(t in d for t in ("Mobile Documents", "iCloud", "Dropbox", "OneDrive", "Google Drive", "CloudStorage")):
            sys.exit("refusing: work and output folders must be outside the project and not synced")
    prod_det = os.path.join(os.path.abspath(a.prod_scripts), "detect_css.py")
    if not RC.sha(prod_det).startswith(RC.PINNED_DETECT_PREFIX):
        sys.exit("refusing: --prod-scripts detect_css.py is not the production detector (0722a2c)")
    br_det = os.path.join(ROOT, "scripts", "detect_css.py")
    NEW = PMV.new_defaults()
    L = json.load(open(a.lesions)); les_by = {}
    for x in L["per_lesion"]:
        les_by.setdefault(x["study"], []).append(x)
    ids = a.studies.split(",") if a.studies else sorted(les_by)
    os.makedirs(W, exist_ok=True); os.makedirs(O, exist_ok=True)
    fp0 = PCR.dir_fingerprint(B); per, stop = [], False
    for s in ids:
        man = RC.jread(os.path.join(rv, f"{s}_manifest.json")) or {}
        args = ((man.get("detect") or {}).get("args") or [s, "-2.5", "85", "3"])
        clone = os.path.join(W, f"{s}_{int(time.time())}")
        try:
            _, src = CR.clone_inputs(B, s, clone, a.pensieve or None)
        except Exception as e:
            per.append(dict(study=s, status=f"blocked: inputs not available ({str(e)[:120]})")); shutil.rmtree(clone, ignore_errors=True); continue
        swi = next((p for p in (os.path.join(clone, "data", f"{s}_swi.nii"), os.path.join(clone, "data", f"{s}_swi.nii.gz")) if os.path.exists(p)), None)
        rec = dict(study=s, input_source=src, runs={}); ext, lab = {}, {}
        for name, det, flags in (("a", prod_det, PCR.PROD_FLAGS), ("b", br_det, NEW)):
            before = PCR.dir_fingerprint(B)
            rc, dt, err = PCR.run(det, s, args, clone, flags, a.python, a.timeout)
            after = PCR.dir_fingerprint(B)
            rr = dict(returncode=rc, seconds=dt, live_unchanged=before == after)
            if before != after:
                rr["status"] = "LIVE FILES CHANGED - STOP"; rec["runs"][name] = rr; stop = True; break
            if rc:
                rr["status"] = "detector failed"; rr["tail"] = err[-200:]; rec["runs"][name] = rr; break
            dest = os.path.join(W, "_snap", s, name)
            PCR.snap(clone, s, dest)
            ext[name], vv, rr["barrier_voxels"], fl_, M_ = extent_of(clone, s, swi, dest)
            rr["flagged_ids"] = len(fl_)
            if fl_:
                fm = [M_[i] for i in fl_ if i in M_]
                rr["flagged_extents"] = dict(n=len(fm), core_only=sum(1 for m in fm if m["extent_vox"] == m["core_vox"]),
                                             core_mm3=round(sum(m["core_mm3"] for m in fm), 1), extent_mm3=round(sum(m["extent_mm3"] for m in fm), 1))
            lab[name] = os.path.join(dest, f"{s}_candidates.nii.gz")
            rec["runs"][name] = rr
        if set(ext) == {"a", "b"}:
            grid = CR.Grid(swi)
            La, Lb, Ea, Eb = (grid.load(p) for p in (lab["a"], lab["b"], ext["a"], ext["b"]))
            oa, ob = PMV.objects(La), PMV.objects(Lb)
            inv = {v: k for k, v in ob.items()}
            ea, eb = PMV.objects(Ea), PMV.objects(Eb)
            objs = []
            for ia, core in oa.items():
                ib = inv.get(core)
                xa = ea.get(ia, frozenset()); xb = eb.get(ib, frozenset()) if ib is not None else frozenset()
                inter = len(xa & xb); den = len(xa) + len(xb)
                dice = (2 * inter / den) if den else 1.0
                objs.append(dict(a=ia, b=ib, dice=round(dice, 4), vol_a_mm3=round(len(xa) * vv, 2), vol_b_mm3=round(len(xb) * vv, 2),
                                 dvol_mm3=round((len(xb) - len(xa)) * vv, 2), dvol_pct=round(100 * (len(xb) - len(xa)) / len(xa), 2) if xa else None))
            rec["objects"] = objs
            fb = set(rr_ for rr_ in ob) - {o["b"] for o in objs}                              # (b) objects that are not production objects
            prod_ext_a = set().union(*ea.values()) if ea else set()
            rec["flagged_vs_production_extent_overlap_voxels"] = sum(len(eb.get(i, frozenset()) & prod_ext_a) for i in fb)
            ca, cb = CR.label_centroids(Ea, grid), CR.label_centroids(Eb, grid)
            marks = {str(m.get("missed_id")): m for m in RC.study_marks(rv, s)}
            amap = {o["a"]: o["b"] for o in objs}
            les = []
            for x in les_by.get(s, []):
                ta, tb, tany = set(), set(), set()
                for mid in x["marks"]:
                    m = marks.get(str(mid))
                    if m is None:
                        continue
                    fp = CR.footprint(m, grid.shape)
                    ta |= {int(i) for i in CR.match(fp, Ea, grid, centroids=ca)}
                    hb = {int(i) for i in CR.match(fp, Eb, grid, centroids=cb)}
                    tany |= hb; tb |= {i for i in hb if i in set(amap.values())}
                prod_a = bool(ta & set(oa)); prod_b = bool(tb)
                les.append(dict(lesion=x["lesion"], five_class=x["five_class"], extent_prod_objects_a=prod_a, extent_prod_objects_b=prod_b,
                                extent_any_b=bool(tany), class_changes=prod_a != prod_b))
            rec["lesions"] = les
        rec["live_unchanged"] = all(v.get("live_unchanged") for v in rec["runs"].values())
        per.append(rec); shutil.rmtree(clone, ignore_errors=True)
        ob_ = rec.get("objects") or []
        print(s, "objects", len(ob_), "dice<0.95:", sum(1 for o in ob_ if o["dice"] < DICE_CUT),
              "lesion class changes:", sum(1 for x in rec.get("lesions") or [] if x["class_changes"]), flush=True)
        with open(os.path.join(O, "p1_extent_verify_per_study.json"), "w") as f:
            json.dump(per, f, indent=1)
        if stop:
            break
    done = [r for r in per if "objects" in r]
    O_ = [o for r in done for o in r["objects"]]; L_ = [x for r in done for x in r["lesions"]]
    d = np.array([o["dice"] for o in O_]) if O_ else np.array([np.nan])
    dv = np.array([o["dvol_mm3"] for o in O_]) if O_ else np.array([np.nan])
    dp = np.array([o["dvol_pct"] for o in O_ if o["dvol_pct"] is not None]) if O_ else np.array([np.nan])
    q = lambda x, p: round(float(np.nanpercentile(x, p)), 4)
    FE = [r["runs"]["b"].get("flagged_extents") or {} for r in done]
    summ_flagged = dict(flagged_objects=sum(r["runs"]["b"].get("flagged_ids", 0) for r in done), extents=sum(x.get("n", 0) for x in FE),
                        core_only=sum(x.get("core_only", 0) for x in FE), core_mm3=round(sum(x.get("core_mm3", 0) for x in FE), 1),
                        extent_mm3=round(sum(x.get("extent_mm3", 0) for x in FE), 1),
                        overlap_with_production_extents_voxels=sum(r.get("flagged_vs_production_extent_overlap_voxels", 0) for r in done),
                        note="flagged objects grow second, walled by the non-flagged cores + extents and the excluded objects; core_only = enclosed by production extents")
    summ = dict(tool=TOOL, refine_version=RF.VERSION, flagged=summ_flagged,
                production_objects_all_dice_1_and_same_volume=bool(O_) and all(o["dice"] == 1.0 and o["dvol_mm3"] == 0 for o in O_), run_at=time.strftime("%Y-%m-%d %H:%M:%S"), base_is_live_project_read_only=True,
                production_detector_sha256=RC.sha(prod_det)[:16], branch_detector_sha256=RC.sha(br_det)[:16], new_defaults=NEW,
                studies_requested=len(ids), studies_completed=len(done),
                blocked=[dict(study=r["study"], status=r.get("status")) for r in per if "runs" not in r],
                failed=[dict(study=r["study"], runs={k: v.get("status") for k, v in r["runs"].items() if v.get("status")}) for r in per if "runs" in r and r not in done],
                live_unchanged_every_run=all(r.get("live_unchanged") for r in per if "runs" in r), live_fingerprint_unchanged_overall=PCR.dir_fingerprint(B) == fp0,
                production_objects=len(O_), matched_in_b=sum(1 for o in O_ if o["b"] is not None),
                dice=dict(median=q(d, 50), p5=q(d, 5), min=round(float(np.nanmin(d)), 4), mean=round(float(np.nanmean(d)), 4),
                          identical=int((d == 1.0).sum()), below_0_95=int((d < DICE_CUT).sum()), below_0_80=int((d < 0.80).sum())),
                volume_change_mm3=dict(median=q(dv, 50), p5=q(dv, 5), p95=q(dv, 95), min=round(float(np.nanmin(dv)), 2), max=round(float(np.nanmax(dv)), 2),
                                       smaller=int((dv < 0).sum()), larger=int((dv > 0).sum()), unchanged=int((dv == 0).sum()),
                                       total_a_mm3=round(sum(o["vol_a_mm3"] for o in O_), 1), total_b_mm3=round(sum(o["vol_b_mm3"] for o in O_), 1)),
                volume_change_pct=dict(median=q(dp, 50), p5=q(dp, 5), p95=q(dp, 95), min=round(float(np.nanmin(dp)), 2), max=round(float(np.nanmax(dp)), 2)),
                per_study_below_0_95={r["study"]: sum(1 for o in r["objects"] if o["dice"] < DICE_CUT) for r in done},
                lesions=dict(n=len(L_), touch_production_extent_a=sum(x["extent_prod_objects_a"] for x in L_),
                             touch_production_extent_b=sum(x["extent_prod_objects_b"] for x in L_), touch_any_extent_b=sum(x["extent_any_b"] for x in L_),
                             class_changes_because_of_extents=sum(x["class_changes"] for x in L_),
                             changed=[dict(study=r["study"], lesion=x["lesion"], five_class=x["five_class"], a=x["extent_prod_objects_a"], b=x["extent_prod_objects_b"])
                                      for r in done for x in r["lesions"] if x["class_changes"]]),
                definitions=dict(dice="2|Ea & Eb| / (|Ea| + |Eb|) of one production object's extent under (a) and the same core's extent under (b)",
                                 class_change="a marked lesion touches a production object's extent (MATCH_RULE) in (a) but not in (b), or the reverse"),
                note="development data, no validation claim; marks are one reader's incidental floors, not a reference standard")
    with open(os.path.join(O, "p1_extent_verify_summary.json"), "w") as f:
        json.dump(summ, f, indent=1)
    print(json.dumps({k: v for k, v in summ.items() if k not in ("new_defaults", "per_study_below_0_95")}, indent=1))
    return 0 if not stop else 6


if __name__ == "__main__":
    sys.exit(main())
