"""final_m.py - FINAL JOB parts M1 / M2 (and the clone harness of part D): where are the reader's lesions lost? READ-ONLY on the live project.

Exams: the Phase A free-read exams + the 26 marked exams (audit/p1_results/lesion_level_v1.json), Study-020 excluded (p21_verify.EXCLUDED) -
the same 65 development exams as P2.1 (p21_verify.exam_sets). Per exam ONE fresh APFS clone (clone_reconcile.clone_inputs); the live
project's review/ and work/ are fingerprinted before and after every detector run (any change -> the run stops, exit 6).

Arms of the M pass (--pass m):
  BASE   detect_css.py, the app's current defaults = pipe_env({}) (P1 defaults + CSS_ZONE_WM_MM=4 + CSS_SOFT_E1_CORE=1)
  MEAS   scripts/detect_css_measure.py (in-memory dump runner) with the same flags -> must be byte-identical to BASE (lists, label volumes,
         dropped list + volume, generation record, dark map); its work/ID_m2maps.npz gives the M2 values at each mark
  D1     BASE + CSS_SOFT_GATES=1 (part D1 arm)
  ARMB   arm B flags (free-read exams only): the free-read marks are grouped into lesions on arm-B objects exactly as P1 / P2.1
Arms of a D pass (--pass d --exp E1,E2): BASE + one runner per experiment (scripts/detect_css_exp.py EXP); add-only check per arm.
  G0V    (gate experiment) = D1 + CSS_EXP=G0V: soft gates on, G0_tiny only for objects that also fail the G1 volume gate

Lesion fates (p1_free_read_analysis.mark_fate / lesion_fate, MATCH_RULE): shown (rank = cand_id = score_v4 order; flagged = every matching
object carries a soft rule) / outline_incomplete / removed_by_rule / removed_by_gate / never_generated (first failing stage; zone sub-reason
as scripts/label_missed.py: skull-strip rim / WM-deep label (beyond +4 mm under the P2.1 zone) / beyond the pial band) / whole exam lost
(detector exit 5 = registration gate) / not evaluable (empty footprint). Marked lesions (missed-cSS marks of the 26 marked exams): the same
fate rules on each of the lesion's marks.
Writes --out/per/<study>.json (study codes, counts and measured numbers only); the clone and every MRI-derived file are deleted at once.
`summary` merges them into --out/final_m_summary.json. Development data, not a validation result."""
import argparse
import glob
import json
import os
import shutil
import sys
import time
from collections import Counter, defaultdict

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, HERE)
import p21_verify as PV  # noqa: E402
import p1_free_read_analysis as FA  # noqa: E402
from p1_free_read_analysis import CR, PCR, PMV, PA, W, to_mark, Gen, mark_fate, lesion_fate  # noqa: E402
import rule_counterfactual as RC  # noqa: E402

TOOL = "final_m/1.1"
# 2026-12-09 (owner item 2): a lesion whose marks lie in a SHOWN candidate's full extent (the reviewer's main outline) but not its ridge core
# is shown to the reader as part of that candidate -> it counts as SHOWN (bucket shown_via_extent, rank = that candidate's rank). Applied when
# the fate is made and, for per-exam files written before 1.1, when they are summarised (counted()); the old bucket is kept as bucket_before.
METRIC = "extent-counts-as-shown/1"
EXCLUDED = dict(PV.EXCLUDED)
CMP = list(PCR.COMPARED) + ["work/{s}_gen.nii.gz", "work/{s}_dark.nii.gz", "work/{s}_dropped.nii.gz"]
D1_EXTRA = dict(CSS_SOFT_GATES="1")
SHORT = dict(FA.STAGE_SHORT)
SHORT["seeded component, not kept (hemisphere split)"] = "split-merged"
SHORT["seed kept at generation, object dropped by a hard gate"] = "seed kept, hard gate"
LOBES = {"frontal": ("superiorfrontal", "rostralmiddlefrontal", "caudalmiddlefrontal", "parsopercularis", "parstriangularis", "parsorbitalis",
                     "lateralorbitofrontal", "medialorbitofrontal", "precentral", "paracentral", "frontalpole", "rostralanteriorcingulate",
                     "caudalanteriorcingulate"),
         "parietal": ("superiorparietal", "inferiorparietal", "supramarginal", "postcentral", "precuneus", "posteriorcingulate", "isthmuscingulate"),
         "temporal": ("superiortemporal", "middletemporal", "inferiortemporal", "bankssts", "fusiform", "transversetemporal", "entorhinal",
                      "temporalpole", "parahippocampal"),
         "occipital": ("lateraloccipital", "lingual", "cuneus", "pericalcarine"),
         "insula": ("insula",)}
DK = ["unknown", "bankssts", "caudalanteriorcingulate", "caudalmiddlefrontal", "corpuscallosum", "cuneus", "entorhinal", "fusiform",
      "inferiorparietal", "inferiortemporal", "isthmuscingulate", "lateraloccipital", "lateralorbitofrontal", "lingual", "medialorbitofrontal",
      "middletemporal", "parahippocampal", "paracentral", "parsopercularis", "parsorbitalis", "parstriangularis", "pericalcarine", "postcentral",
      "posteriorcingulate", "precentral", "precuneus", "rostralanteriorcingulate", "rostralmiddlefrontal", "superiorfrontal", "superiorparietal",
      "superiortemporal", "frontalpole", "temporalpole", "transversetemporal", "insula"]


def lobe_of(code):
    """Desikan-Killiany cortical label (1000s left / 2000s right) -> lobe name"""
    if not code or code < 1000:
        return "unlabelled"
    i = int(code) % 1000
    name = DK[i] if i < len(DK) else "?"
    return next((lb for lb, names in LOBES.items() if name in names), "other")


def zone_sub(G, fp):
    """label_missed.py zone sub-reason on the generation record bits around the footprint (2 rim, 4 WM / deep label)"""
    from scipy import ndimage as ndi
    if G is None or not len(fp):
        return None
    M = np.zeros(G.shape, bool); M[tuple(fp.T)] = True
    g = G[ndi.binary_dilation(M)].astype(np.uint8)
    rim_, wm_ = float(((g & 2) > 0).mean()), float(((g & 4) > 0).mean())
    if max(rim_, wm_) < 0.25:
        return "beyond the pial band"
    return "skull-strip rim" if rim_ >= wm_ else "WM / deep label beyond the +4 mm zone"


def bucket(f):
    """one lesion fate (lesion_fate output, or a special status) -> M1 table bucket"""
    c = f.get("cls")
    if c == "shown":
        return "shown_flagged" if f.get("flagged") else "shown_unflagged"
    if c == "never_generated":
        st = SHORT.get(f.get("stage"), f.get("stage") or "blocked")
        return "never_generated:" + (f"zone ({f.get('zone_sub')})" if st == "zone" else st)
    if c == "removed_by_rule":
        r = f.get("rules") or []
        return "removed_by_rule:" + ("E1 core" if any(x.startswith("E1") for x in r) else ("E16" if any(x.startswith("E16") for x in r) else "/".join(r) or "?"))
    return c


# ------------------------------------------------------------------------------------------------------------------- M2 measurements
def counted(f):
    """one arm's lesion fate under METRIC (a copy; idempotent). outline_incomplete with a covering shown-candidate extent -> shown_via_extent.
    Files without extent ids (the M pass ran before the D-OUTLINE commit) cannot be converted and keep outline_incomplete."""
    if not isinstance(f, dict) or f.get("cls") != "outline_incomplete" or f.get("extent_rank") is None:
        return f
    return dict(f, cls="shown", bucket="shown_via_extent", bucket_before=f.get("bucket", "outline_incomplete"), rank=f["extent_rank"],
                flagged=False, via_extent=True, metric=METRIC)


def counted_per(per):
    """every lesion fate of a list of per-exam records under METRIC (in place; returns per)"""
    for r in per:
        for x in r.get("lesions", []) or []:
            if isinstance(x.get("fate"), dict):
                x["fate"] = {k: counted(v) for k, v in x["fate"].items()}
    return per


def vox_of(affine):
    """voxel size along each array axis = length of the affine's columns (np.diag is wrong for oblique acquisitions: it gives
    size x cos(tilt), up to ~11 % too small in the development exams; found 2026-12-09 while re-rendering the gallery)"""
    A = np.asarray(affine, float)[:3, :3]
    return np.sqrt((A ** 2).sum(0))


class Maps:
    """the measure runner's dump, oriented onto the reviewer's canonical grid (as clone_reconcile.Grid does for label volumes)"""

    def __init__(self, npz, grid):
        import nibabel as nib
        d = np.load(npz, allow_pickle=False)
        A = grid.native.affine
        can = lambda a: np.asarray(nib.as_closest_canonical(nib.Nifti1Image(np.asarray(a), A)).dataobj)  # noqa: E731
        self.z, self.R, self.Ic = can(d["z"].astype(np.float32)), can(d["R"]), can(d["Ic"])
        self.masks = can(d["masks"]).astype(np.uint8); self.dist = can(d["dist_mm"].astype(np.float32)); self.psd = can(d["pial_sd"].astype(np.float32))
        sc = dict(zip(("sd", "mu", "r_hi", "r_lo", "z_thr", "z_low", "r_pct", "r_pct_low", "zone_wm_mm"), d["scalars"].tolist()))
        self.sc = sc; self.rpct = d["r_shell_pct"]
        self.vox = vox_of(grid.affine).astype(float)
        ornt = nib.orientations.io_orientation(A)          # native array axis k -> canonical axis ornt[k, 0]
        self.slice_axis = int(ornt[2, 0])
        self.ref = self.Ic - self.z * sc["sd"]               # local cortex reference = Ic - z * sd (detector's own definition)
        from scipy import ndimage as ndi
        zone_gen = (self.masks & 16) > 0
        self.dzone = ndi.distance_transform_edt(~zone_gen, sampling=self.vox).astype(np.float32) if zone_gen.any() else None
        g = np.gradient(self.psd, *self.vox)
        n = np.sqrt(sum(x ** 2 for x in g)) + 1e-6
        self.normal = [x / n for x in g]

    def measure(self, fp, grid):
        from scipy import ndimage as ndi
        if not len(fp):
            return None
        M = np.zeros(grid.shape, bool); M[tuple(fp.T)] = True
        it = max(1, int(round(2.0 / float(self.vox.min()))))
        lo = np.maximum(fp.min(0) - it - 6, 0); hi = np.minimum(fp.max(0) + it + 7, grid.shape)
        sl = tuple(slice(a, b) for a, b in zip(lo, hi))
        Ms = M[sl]; brain = (self.masks[sl] & 1) > 0
        ring = ndi.binary_dilation(Ms, iterations=it) & ~Ms & brain
        csf_near = ndi.binary_dilation(Ms, iterations=max(1, int(round(5.0 / float(self.vox.min()))))) & ((self.masks[sl] & 4) > 0)
        fb = Ms & brain
        z = self.z[sl]; R = self.R[sl]; Ic = self.Ic[sl]; ref = self.ref[sl]; m = self.masks[sl]
        q = lambda a, p: (round(float(np.percentile(a, p)), 3) if a.size else None)  # noqa: E731
        zin = z[fb]; rin = R[fb]
        rmax = float(rin.max()) if rin.size else None
        out = dict(n_vox=int(Ms.sum()), n_vox_in_brain=int(fb.sum()),
                   z_min=q(zin, 0), z_p5=q(zin, 5), z_median=q(zin, 50), ring_z_min=q(z[ring], 0), ring_z_p5=q(z[ring], 5),
                   frac_z_below_2=round(float((zin < -2).mean()), 3) if zin.size else None, frac_z_below_thr=round(float((zin < self.sc["z_thr"]).mean()), 3) if zin.size else None,
                   ic_p5=q(Ic[fb], 5), ic_median=q(Ic[fb], 50), cortex_ref_median=q(ref[fb], 50), csf_median=q(Ic[csf_near], 50),
                   scan_sd=round(self.sc["sd"], 3), scan_mu=round(self.sc["mu"], 3),
                   sato_max=round(rmax, 5) if rmax is not None else None,
                   sato_max_pct=int(np.searchsorted(self.rpct, rmax)) if rmax is not None else None,
                   ridge_pct_needed=dict(weak=self.sc["r_pct_low"], strong=self.sc["r_pct"]),
                   dist_zone_mm=round(float(self.dzone[sl][Ms].min()), 2) if self.dzone is not None else None,
                   dist_brain_edge_mm=dict(min=q(self.dist[sl][fb], 0), median=q(self.dist[sl][fb], 50)),
                   pial_sd=dict(min=q(self.psd[sl][fb], 0), median=q(self.psd[sl][fb], 50), max=q(self.psd[sl][fb], 100)),
                   share=dict(wm_deep=round(float(((m[Ms] & 64) > 0).mean()), 3), cortex=round(float(((m[Ms] & 2) > 0).mean()), 3),
                              csf=round(float(((m[Ms] & 4) > 0).mean()), 3), outside_brain=round(float(((m[Ms] & 1) == 0).mean()), 3),
                              rim=round(float(((m[Ms] & 32) > 0).mean()), 3), zone_gen=round(float(((m[Ms] & 16) > 0).mean()), 3)))
        if out["ic_p5"] is not None and out["cortex_ref_median"]:
            out["dark_vs_cortex"] = round(out["ic_p5"] / out["cortex_ref_median"], 3)
            out["dark_vs_cortex_sd"] = round((out["ic_p5"] - out["cortex_ref_median"]) / self.sc["sd"], 2)
        if out["ic_p5"] is not None and out["csf_median"]:
            out["dark_vs_csf"] = round(out["ic_p5"] / out["csf_median"], 3)
        # surface orientation vs the slices: |cos| of the pial normal with the slice axis, near the cortex surface in the footprint
        near = fb & (np.abs(self.psd[sl]) <= 2.0)
        if near.any():
            c = np.abs(self.normal[self.slice_axis][sl][near])
            out["normal_vs_slice_axis_cos_median"] = round(float(np.median(c)), 3)
            out["surface_orientation"] = "surface parallel to the slices (normal along the slice axis)" if np.median(c) > 0.7 else (
                "surface across the slices" if np.median(c) < 0.3 else "oblique")
        return out


def acq(clone, s):
    qc = RC.jread(os.path.join(clone, "review", f"{s}_qc.json")) or {}
    a = qc.get("acquisition") or {}
    v = qc.get("voxel_mm") or []
    return dict(field_T=a.get("field_T"), TE_ms=a.get("TE_ms"), slice_mm=a.get("slice_thickness_mm"), manufacturer=a.get("manufacturer"),
                sequence=a.get("sequence"), acq_dim=a.get("acq_dim"), voxel_mm=v, inplane_mm=round(float(np.sqrt(v[0] * v[1])), 3) if len(v) >= 2 else None,
                label_shift_mm=qc.get("label_shift_mm"), registration_ok=qc.get("registration_ok"), qc_status=qc.get("status"))


def mark_info(m, grid, fp):
    shape = (m.get("shape") or "point")
    plane = (m.get("plane") or "").strip().lower()
    ax = {"sagittal": 0, "coronal": 1, "axial": 2}.get(plane)
    vox = vox_of(grid.affine)
    area = round(float(len(fp) * np.prod(vox) / vox[ax]), 1) if ax is not None and len(fp) else None
    return dict(type=shape, plane=plane, area_mm2=area)


# --------------------------------------------------------------------------------------------------------------------------- run
def base_flags():
    """BASE = the P2.1 app defaults (pipe_env({}) without the D1 soft gates, which became a default during this job): the M1 baseline"""
    N = dict(PMV.new_defaults()); N.pop("CSS_SOFT_GATES", None)
    return N


def arms_for(a, s, free_read):
    det = os.path.join(ROOT, "scripts", "detect_css.py")
    N = base_flags()
    if a.pass_ == "m":
        arms = [("BASE", det, N), ("MEAS", os.path.join(ROOT, "scripts", "detect_css_measure.py"), N), ("D1", det, dict(N, **D1_EXTRA))]
        if free_read:
            arms.append(("ARMB", det, FA.ARMB_FLAGS))
        return arms
    arms = [("BASE", det, N)]
    for e in [x for x in a.exp.split(",") if x]:
        if e == "D1":
            arms.append(("D1", det, dict(N, **D1_EXTRA)))
        elif e == "G0V":                                   # gate experiment: soft gates on + G0_tiny only with the G1 volume gate
            arms.append((e, os.path.join(ROOT, "scripts", "detect_css_exp.py"), dict(N, CSS_EXP=e, **D1_EXTRA)))
        else:
            arms.append((e, os.path.join(ROOT, "scripts", "detect_css_exp.py"), dict(N, CSS_EXP=e)))
    if free_read:
        arms.append(("ARMB", det, FA.ARMB_FLAGS))
    return arms


def cmd_run(a):
    B = os.path.abspath(os.path.expanduser(a.base)); rv = os.path.join(B, "review")
    Wd, O = (os.path.abspath(os.path.expanduser(x)) for x in (a.workdir, a.out))
    for d in (Wd, O):
        if not FA._outside(B, d):
            sys.exit("refusing: work and output folders must be outside the project and not synced")
    N = base_flags()
    if N.get("CSS_ZONE_WM_MM") != "4" or N.get("CSS_SOFT_E1_CORE") != "1":
        sys.exit(f"refusing: the app's current defaults are not the P2.1 decisions: {N}")
    recs, marked = PV.exam_sets(B)
    dev = _development(B)
    ids = a.studies.split(",") if a.studies else sorted((set(recs) | set(marked)) - set(EXCLUDED))
    os.makedirs(os.path.join(O, "per"), exist_ok=True); os.makedirs(Wd, exist_ok=True)
    for s in ids:
        po = os.path.join(O, "per", f"{s}.json")
        if os.path.exists(po) or s in EXCLUDED:
            continue
        if dev is not None and s not in dev:
            json.dump(dict(study=s, status="refused: not a processed development exam"), open(po, "w")); continue
        t0 = time.time()
        man = RC.jread(os.path.join(rv, f"{s}_manifest.json")) or {}
        args = ((man.get("detect") or {}).get("args") or [s, "-2.5", "85", "3"])
        clone = os.path.join(Wd, f"{s}_{os.getpid()}_{int(time.time())}")
        snapdir = os.path.join(Wd, f"_snap_{s}_{os.getpid()}")
        try:
            _, src = CR.clone_inputs(B, s, clone, a.pensieve or None)
        except Exception as e:
            json.dump(dict(study=s, status=f"blocked: inputs not available ({str(e)[:120]})"), open(po, "w")); shutil.rmtree(clone, ignore_errors=True); continue
        swi = next((p for p in (os.path.join(clone, "data", f"{s}_swi.nii"), os.path.join(clone, "data", f"{s}_swi.nii.gz")) if os.path.exists(p)), None)
        rec = dict(study=s, free_read=s in recs, marked=s in marked, source=src, pass_=a.pass_, runs={}, acquisition=acq(clone, s))
        snaps = {}; stop = False
        try:
            for name, d_, flags in arms_for(a, s, s in recs):
                before = PCR.dir_fingerprint(B)
                rc, dt, err = PCR.run(d_, s, args, clone, flags, a.python, a.timeout)
                if PCR.dir_fingerprint(B) != before:
                    rec["runs"][name] = dict(status="LIVE FILES CHANGED - STOP"); stop = True; break
                if rc == 5:
                    rec["runs"][name] = dict(status="registration gate (exit 5)", seconds=dt); rec["whole_exam_lost"] = "registration gate"; break
                if rc:
                    rec["runs"][name] = dict(status="detector failed", rc=rc, tail=err[-200:]); break
                dest = os.path.join(snapdir, name)
                sh = PCR.snap(clone, s, dest)
                for pat in FA.EXTRA + ("work/{s}_dark.nii.gz",):
                    p = os.path.join(clone, pat.format(s=s))
                    if os.path.exists(p):
                        shutil.copy2(p, os.path.join(dest, os.path.basename(p)))
                for pat in CMP:
                    q = os.path.join(dest, os.path.basename(pat.format(s=s)))
                    sh[pat] = PCR.sha(q) if os.path.exists(q) else None
                npz = os.path.join(clone, "work", f"{s}_m2maps.npz")
                if os.path.exists(npz):
                    shutil.move(npz, os.path.join(dest, "m2maps.npz"))
                if name != "ARMB":
                    FA.PEV.extent_of(clone, s, swi, dest)
                m = (RC.jread(os.path.join(dest, f"{s}_manifest.json")) or {}).get("detect") or {}
                rec["runs"][name] = dict(seconds=dt, sha=sh, detector_version=m.get("detector_version"), switches=(m.get("parameters") or {}).get("switches"),
                                         experiment=(m.get("parameters") or {}).get("experiment"))
                snaps[name] = dest
            if not stop and "BASE" in snaps:
                rec["identical"] = {f"{k}_vs_BASE": {p: rec["runs"][k]["sha"].get(p) == rec["runs"]["BASE"]["sha"].get(p) for p in CMP}
                                    for k in snaps if k == "MEAS"}
                rec.update(analyse(B, rv, s, swi, snaps, recs.get(s), marked.get(s), a.pass_))
        except Exception as e:  # noqa: BLE001 - one exam's analysis error is recorded, the batch goes on
            import traceback
            rec["status"] = f"analysis error: {type(e).__name__}: {str(e)[:200]}"; rec["trace"] = traceback.format_exc()[-1200:]
        rec["seconds_total"] = round(time.time() - t0, 1)
        json.dump(rec, open(po, "w"), indent=1, default=str)
        shutil.rmtree(clone, ignore_errors=True); shutil.rmtree(snapdir, ignore_errors=True)
        print(s, rec.get("status") or "", {k: all(v.values()) for k, v in (rec.get("identical") or {}).items()},
              Counter(x["fate"]["BASE"]["bucket"] for x in rec.get("lesions", []) if "BASE" in x.get("fate", {})), f"{rec['seconds_total']}s", flush=True)
        if stop:
            return 6
    return 0


def _development(B):
    """the processed development exams: studies with a candidate list in the live project and not in the lockbox (None = no check possible)"""
    try:
        sys.path.insert(0, os.path.join(ROOT, "unified_engine"))
        from uengine.percival import lockbox as LB
        blocked = LB.blocked_codes(B) if hasattr(LB, "blocked_codes") else set()
    except Exception:  # noqa: BLE001
        blocked = set()
    have = {os.path.basename(p)[:-len("_candidates.csv")] for p in glob.glob(os.path.join(B, "review", "*_candidates.csv"))}
    return {s for s in have if s not in blocked}


def _fate(fps, S, G, grid, k, gen_arr):
    fp = [x for x in fps if len(x)]
    f = lesion_fate([mark_fate(x, S, G, grid, k) for x in fp])
    if f["cls"] == "never_generated" and SHORT.get(f.get("stage")) == "zone":
        f["zone_sub"] = zone_sub(gen_arr, np.vstack([x for x in fp if len(x)]) if any(len(x) for x in fp) else np.zeros((0, 3), int))
    f["bucket"] = bucket(f)
    out = dict(bucket=f["bucket"], cls=f["cls"], rank=f.get("rank"), flagged=f.get("flagged"), rules=f.get("rules"), gates=f.get("gates"),
               stage=f.get("stage"), zone_sub=f.get("zone_sub"), centroid_only=f.get("centroid_only"))
    if f["cls"] == "outline_incomplete" and S.get("extent") is not None:
        # D-OUTLINE: which SHOWN candidate's grown extent covers the mark, and its rank (the reviewer sees that candidate there)
        ids = sorted({i for x in fp for i in CR.fate(x, S, grid)["extent"]})
        rk = FA.ranks_of(S, ids) if ids else []
        out.update(extent_ids=len(ids), extent_rank=min(rk) if rk else None)
    return counted(out)


def analyse(B, rv, s, swi, snaps, rec, marked, pass_):
    grid = CR.Grid(swi); grid.sid = s
    arms = [k for k in snaps if k != "ARMB"]
    SS = {k: CR.study_sets(grid, d, d) for k, d in snaps.items()}
    GA = {k: grid.load(os.path.join(snaps[k], f"{s}_gen.nii.gz")) for k in arms}
    GG = {k: Gen(GA[k]) for k in arms}
    SEG = grid.load(os.path.join(os.path.dirname(os.path.dirname(swi)), "work", f"{s}_seg_swispace.nii.gz"))
    maps = Maps(os.path.join(snaps["MEAS"], "m2maps.npz"), grid) if "MEAS" in snaps and os.path.exists(os.path.join(snaps["MEAS"], "m2maps.npz")) else None
    out = dict(objects={k: dict(shown=len([i for i in np.unique(SS[k]["shown"]) if i > 0])) for k in arms})
    # add-only check (part D): every BASE shown / excluded object voxel-identical in the arm
    import p1_merge_verify as MV
    oB = MV.objects(SS["BASE"]["shown"]); eB = MV.objects(SS["BASE"]["excl"]) if SS["BASE"]["excl"] is not None else {}
    for k in arms:
        if k == "BASE":
            continue
        oK = MV.objects(SS[k]["shown"]); eK = MV.objects(SS[k]["excl"]) if SS[k]["excl"] is not None else {}
        setK = set(oK.values()); setKe = set(eK.values())
        newk = [i for i, v in oK.items() if v not in set(oB.values())]
        rk = FA.ranks_of(SS[k], newk)
        out["objects"][k].update(base_shown_kept_identical=sum(1 for v in oB.values() if v in setK), base_shown=len(oB),
                                 base_excluded_kept_identical=sum(1 for v in eB.values() if v in setKe), base_excluded=len(eB),
                                 extra=len(newk), extra_top30=sum(1 for r in rk if r <= 30), extra_top50=sum(1 for r in rk if r <= 50),
                                 base_top30_changed=sum(1 for i, v in oB.items() if int(i) <= 30 and v not in setK))
    les = []
    if rec is not None:
        marks = []
        for l in rec.get("lesions") or []:
            mm = to_mark(l); fp = CR.footprint(mm, grid.shape)
            ob = sorted(CR.match(fp, SS["ARMB"]["shown"], grid, centroids=SS["ARMB"]["centroids"].get("shown"))) if "ARMB" in SS else []
            marks.append(dict(m=mm, fp=fp, objects=ob, territory=PA.territory(fp, SEG, grid), hemi=mm.get("hemisphere")))
        for gi, g in enumerate(PA.group_lesions(marks, np.array(grid.shape)) if marks else [], 1):
            fps = [marks[i]["fp"] for i in g]
            les.append(dict(source="free_read", lesion=gi, n_marks=len(g), fps=fps, marks=[marks[i]["m"] for i in g], territory=marks[g[0]]["territory"]))
    if marked:
        mk = {str(m.get("missed_id")): m for m in RC.study_marks(rv, s)}
        for x in marked:
            ms = [mk[str(mid)] for mid in x["marks"] if str(mid) in mk]
            fps = [CR.footprint(m, grid.shape) for m in ms]
            les.append(dict(source="marked", lesion=x["lesion"], five_class=x.get("five_class"), n_marks=len(ms), fps=fps, marks=ms,
                            territory=PA.territory(fps[0], SEG, grid) if fps and len(fps[0]) else 0))
    res = []
    for L in les:
        fps = [f for f in L.pop("fps")]; ms = L.pop("marks")
        r = dict(L)
        if not any(len(f) for f in fps):
            r["fate"] = {k: dict(bucket="not_evaluable", cls="not_evaluable") for k in arms}
        else:
            r["fate"] = {k: _fate(fps, SS[k], GG[k], grid, k, GA[k]) for k in arms}
        r["lobe"] = lobe_of(r.get("territory"))
        r["mark"] = [mark_info(m, grid, f) for m, f in zip(ms, fps)]
        if maps is not None and r["fate"].get("BASE", {}).get("cls") not in ("shown", "not_evaluable"):
            u = np.unique(np.vstack([f for f in fps if len(f)]), axis=0)
            r["m2"] = maps.measure(u, grid)
        res.append(r)
    out["lesions"] = res
    return out


# ------------------------------------------------------------------------------------------------------------------------ summary
BUCKET_ORDER = ["shown_unflagged", "shown_flagged", "shown_via_extent", "outline_incomplete", "removed_by_gate", "removed_by_rule:E1 core", "removed_by_rule:E16",
                "removed_by_rule:other", "never_generated:zone (skull-strip rim)", "never_generated:zone (WM / deep label beyond the +4 mm zone)",
                "never_generated:zone (beyond the pial band)", "never_generated:darkness", "never_generated:ridge", "never_generated:seed",
                "never_generated:split-merged", "never_generated:seed kept, hard gate", "never_generated:other", "whole_exam_lost", "not_evaluable"]


def norm_bucket(b):
    if b.startswith("removed_by_rule:") and b not in BUCKET_ORDER:
        return "removed_by_rule:other"
    if b.startswith("never_generated:") and b not in BUCKET_ORDER:
        return "never_generated:other"
    return b


def table(per, arm, src, keep):
    """M1 table for one arm and lesion source: per-lesion and per-patient counts by bucket"""
    L, pats = [], defaultdict(set)
    lost_exams = []
    for r in per:
        if not keep(r) or not (r["free_read"] if src == "free_read" else r["marked"]):
            continue
        if r.get("whole_exam_lost"):
            lost_exams.append(r["study"]); continue
        for x in r.get("lesions", []):
            if x["source"] != src or arm not in x["fate"]:
                continue
            b = norm_bucket(x["fate"][arm]["bucket"]); L.append((r["study"], b, x["fate"][arm]))
            pats[b].add(r["study"])
    c = Counter(b for _, b, _ in L)
    shown = [f for _, b, f in L if b.startswith("shown")]
    pat_any_shown = {st for st, b, _ in L if b.startswith("shown")}
    pat_all = {st for st, _, _ in L}
    return dict(lesions=len(L), patients=len(pat_all), by_bucket={b: dict(lesions=c.get(b, 0), patients=len(pats.get(b, ()))) for b in BUCKET_ORDER if c.get(b) or pats.get(b)},
                shown=len(shown), shown_top30=sum(1 for f in shown if (f.get("rank") or 999) <= 30), shown_top50=sum(1 for f in shown if (f.get("rank") or 999) <= 50),
                patients_with_a_shown_lesion=len(pat_any_shown), patients_with_a_lesion_in_top30=len({st for st, b, f in L if b.startswith("shown") and (f.get("rank") or 999) <= 30}),
                whole_exam_lost=lost_exams)


def cmd_summary(a):
    O = os.path.abspath(os.path.expanduser(a.out))
    per = counted_per([json.load(open(p)) for p in sorted(glob.glob(os.path.join(O, "per", "*.json")))])
    done = [r for r in per if "lesions" in r or r.get("whole_exam_lost")]
    arms = sorted({k for r in done for x in r.get("lesions", []) for k in x["fate"]})
    keeps = {"all": lambda r: True, "excluding_Study-027": lambda r: r["study"] != "Study-027"}
    out = dict(tool=TOOL, metric=METRIC, run_at=time.strftime("%Y-%m-%d %H:%M:%S"), label="development data, not a validation result; free-read reference = single reader (R2)",
               excluded=EXCLUDED, exams_requested=len(per), exams_completed=len(done),
               blocked_or_failed=[dict(study=r["study"], status=r.get("status") or {k: v.get("status") for k, v in r.get("runs", {}).items() if v.get("status")})
                                  for r in per if r not in done or r.get("status")],
               meas_identical_to_base=dict(exams=sum(1 for r in done if (r.get("identical") or {}).get("MEAS_vs_BASE") and all(r["identical"]["MEAS_vs_BASE"].values())),
                                           of=sum(1 for r in done if (r.get("identical") or {}).get("MEAS_vs_BASE"))),
               tables={arm: {src: {n: table(done, arm, src, f) for n, f in keeps.items()} for src in ("free_read", "marked")} for arm in arms},
               objects={arm: {k: PV.summ([r["objects"][arm][k] for r in done if arm in r.get("objects", {}) and k in r["objects"][arm]])
                              for k in ("shown", "extra", "extra_top30", "extra_top50", "base_top30_changed")} for arm in arms},
               add_only={arm: dict(exams_all_base_shown_identical=sum(1 for r in done if arm in r.get("objects", {}) and r["objects"][arm].get("base_shown_kept_identical") == r["objects"][arm].get("base_shown")),
                                   exams_all_base_excluded_identical=sum(1 for r in done if arm in r.get("objects", {}) and r["objects"][arm].get("base_excluded_kept_identical") == r["objects"][arm].get("base_excluded")),
                                   of=sum(1 for r in done if arm in r.get("objects", {}) and "base_shown" in r["objects"][arm])) for arm in arms if arm != "BASE"},
               per_exam_seconds=PV.summ([r.get("seconds_total", 0) for r in per]))
    json.dump(out, open(os.path.join(O, "final_m_summary.json"), "w"), indent=1, default=str)
    print(json.dumps(out, indent=1, default=str)[:a.chars])
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run"); r.add_argument("--base", default="~/Percival_project"); r.add_argument("--workdir", required=True)
    r.add_argument("--out", required=True); r.add_argument("--studies", default=""); r.add_argument("--pass", dest="pass_", default="m", choices=("m", "d"))
    r.add_argument("--exp", default=""); r.add_argument("--python", default=sys.executable); r.add_argument("--pensieve", default=""); r.add_argument("--timeout", type=int, default=7200)
    s = sub.add_parser("summary"); s.add_argument("--out", required=True); s.add_argument("--chars", type=int, default=6000)
    a = ap.parse_args(argv)
    return cmd_run(a) if a.cmd == "run" else cmd_summary(a)


if __name__ == "__main__":
    sys.exit(main())
