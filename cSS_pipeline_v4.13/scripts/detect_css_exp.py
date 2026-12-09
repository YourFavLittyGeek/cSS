#!/usr/bin/env python
"""EXPERIMENT runner (FINAL JOB part D, 2026-12-09): the production detector + ONE add-only candidate-generation experiment, chosen by CSS_EXP.
usage: CSS_EXP=<id> detect_css_exp.py SUBJECT [same arguments as detect_css.py]          (writes where detect_css.py writes: run it on COPIES)

Runner pattern of detect_css_ridge3p.py: reads detect_css.py, refuses any version other than the pinned one, applies the patches below (each
anchor must match exactly once), executes the result in place of detect_css.py. scripts/detect_css.py and its pinned sha256 stay unchanged;
moving an accepted experiment into the detector as a real switch needs the owner's "PIN DETECTOR".

ADD-ONLY (every experiment): every production object is generated exactly as by detect_css.py (same z, ridge, thresholds and hysteresis);
the experiment proposes EXTRA seed voxels (strong) and extra grow voxels (weak) inside the generation zone; hysteresis runs on them only
farther than BUF from every production object (BUF = max(merge gap, second-pass gap) + one voxel diagonal + 0.5 mm, as ridge3p v1.1), so no
merge pass can join a new object to a production object; new components are appended to the label map. work/ID_exp_new.nii.gz = the new
objects' voxels (seed_source = the experiment id, recorded in the manifest: parameters.experiment and switches.CSS_EXP). With CSS_EXP unset
or unknown the runner refuses (it never silently runs as the plain detector).

Experiments (each targets one part-M bucket; thresholds are the detector's own z_thr / Z_LOW / ridge percentiles unless stated):
  DLOC    darkness against the lesion's own surroundings: z_loc = (I - mean of a 1.5-4 mm ring) / scan MAD; seeds where z_loc < z_thr and
          the ridge passes but today's z does not (dark against its neighbourhood incl. CSF, not against the 10 mm cortex reference)
  DSCALE  regional scale: z_reg = (I - local cortex reference) / regional scale (10 mm Gaussian-weighted mean absolute deviation x
          sqrt(pi/2) of the cortex reference voxels, the sigma scale of the scan's 1.4826 MAD; review B2 fix), the regional scale used only
          where it is SMALLER than the scan MAD (never below half of it); seeds where z_reg passes and z does not
  ZRIM2   narrower skull-strip rim for generation only: pial-band voxels 2-3 mm from the brain-mask edge become searchable (rim sub-reason)
  ZWM6    wider white-matter tolerance: WM / deep-nucleus voxels 4-6 mm from the search zone (sub-reason "WM beyond +4 mm"); E5 / E25 apply
  DSURF   surface seed for THICK-slice exams (slice > 2 x in-plane; P2 plan E2): seeds from darkness alone (z < z_thr) within 1.5 mm of the
          pial surface where the per-slice ridge fails; grow voxels z < Z_LOW within 2.5 mm; thin-slice exams: no new objects
  G0V     GATE experiment (owner 2026-12-09, after the D1 finding on Study-058), not a generation experiment: needs CSS_SOFT_GATES=1 (refused
          otherwise) and generates nothing new; the soft-gate G0_tiny hard drop (< 5 voxels) applies only when the object ALSO fails the G1
          volume gate (vol < MIN_MM3). A < 5-voxel object that passes the mm3 gate (thick slices) keeps today's path: shown, or soft-gated by
          G2 / G3 like any other object. Recorded: experiment.g0v_kept_voxels (voxel count of each object kept by the rule)."""
import hashlib
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
DETECTOR = os.path.join(HERE, "detect_css.py")
PINNED = "7077663dffb1e4d2412bced25813382cb2192c755e1fc94bf3955a45dcf59bd3"      # = uengine.provenance.DETECTOR_SHA256
VERSION = "exp-runner/1.2"
EXPERIMENTS = ("DLOC", "DSCALE", "ZRIM2", "ZWM6", "DSURF", "G0V")

EXP_BLOCK = '''
EXP_ID = os.environ.get("CSS_EXP", ""); EXP_STATS = dict(id=EXP_ID, runner="exp-runner/1.2")
_eb = brain & ~rim
if EXP_ID == "DLOC":
    def _boxmean(a, r_mm):
        sz = [max(1, int(round(2 * r_mm / v)) | 1) for v in vox]
        return ndi.uniform_filter(a.astype(np.float32), size=sz, mode="nearest"), int(np.prod(sz))
    _s_out, _n_out = _boxmean(If * brain, 4.0); _c_out, _ = _boxmean(brain, 4.0)
    _s_in, _n_in = _boxmean(If * brain, 1.5); _c_in, _ = _boxmean(brain, 1.5)
    _ring = (_s_out * _n_out - _s_in * _n_in) / np.maximum(_c_out * _n_out - _c_in * _n_in, 1e-3)
    _zl = (Ic - _ring) / sd; del _s_out, _c_out, _s_in, _c_in, _ring
    EXP_HI = zone_gen & (_zl < z_thr) & (R > r_hi) & ~strong; EXP_LO = zone_gen & (_zl < Z_LOW) & (R > r_lo); del _zl
elif EXP_ID == "DSCALE":
    _ref = Ic - z * sd; _rv = _cref & (z > Z_LOW)
    _w = ndi.gaussian_filter(_rv.astype(np.float32), _sig)
    _mad = ndi.gaussian_filter((_rv * np.abs(Ic - _ref)).astype(np.float32), _sig) / np.maximum(_w, 1e-6)   # local mean absolute deviation
    _sdl = np.clip(1.2533 * _mad, 0.5 * sd, sd); _sdl = np.where(_w > 0.05, _sdl, sd)    # x sqrt(pi/2) = sigma scale, as sd = 1.4826 MAD
    _zr = (Ic - _ref) / _sdl; EXP_STATS.update(regional_sd_median_ratio=round(float(np.median(_sdl[zone_gen]) / sd), 3) if zone_gen.any() else None)
    EXP_HI = zone_gen & (_zr < z_thr) & (R > r_hi) & ~strong; EXP_LO = zone_gen & (_zr < Z_LOW) & (R > r_lo); del _ref, _rv, _w, _mad, _sdl, _zr
elif EXP_ID == "ZRIM2":
    _zx = brain & (dist_mm >= 2.0) & (dist_mm < RIM_MM) & shell & ~zone_gen
    EXP_HI = _zx & (z < z_thr) & (R > r_hi); EXP_LO = (zone_gen | _zx) & (z < Z_LOW) & (R > r_lo); EXP_STATS.update(added_zone_voxels=int(_zx.sum())); del _zx
elif EXP_ID == "ZWM6":
    _zx = _eb & np.isin(seg, WM + DEEP) & ~zone_gen & (ndi.distance_transform_edt(~zone, sampling=vox) <= 6.0)
    EXP_HI = _zx & (z < z_thr) & (R > r_hi); EXP_LO = (zone_gen | _zx) & (z < Z_LOW) & (R > r_lo); EXP_STATS.update(added_zone_voxels=int(_zx.sum())); del _zx
elif EXP_ID == "DSURF":
    _thick = float(max(vox)) > 2.0 * float(np.sqrt(vox[0] * vox[1])); EXP_STATS.update(thick_slice_exam=bool(_thick))
    if _thick:
        EXP_HI = zone_gen & (z < z_thr) & (np.abs(pial_sd) <= 1.5) & ~strong; EXP_LO = zone_gen & (z < Z_LOW) & (np.abs(pial_sd) <= 2.5)
    else:
        EXP_HI = np.zeros(I.shape, bool); EXP_LO = EXP_HI
elif EXP_ID == "G0V":
    if not SOFT_GATES:
        raise SystemExit("detect_css_exp: G0V changes the soft-gate G0_tiny rule and needs CSS_SOFT_GATES=1")
    EXP_HI = np.zeros(I.shape, bool); EXP_LO = EXP_HI; EXP_STATS.update(g0v_kept_voxels=[])
else:
    raise SystemExit(f"detect_css_exp: CSS_EXP={EXP_ID!r} is not one of {EXPERIMENTS!r}")
EXP_LO = EXP_LO | EXP_HI
EXP_STATS.update(extra_seed_voxels=int(EXP_HI.sum()), extra_grow_voxels=int(EXP_LO.sum()))
'''

PATCHES = [
    ("""strong = zone_gen & (z < z_thr) & (R > r_hi)
weak   = zone_gen & (z < Z_LOW) & (R > r_lo)          # strong is a subset of weak
""", """strong = zone_gen & (z < z_thr) & (R > r_hi)
weak   = zone_gen & (z < Z_LOW) & (R > r_lo)          # strong is a subset of weak
EXPERIMENTS = """ + repr(EXPERIMENTS) + EXP_BLOCK),
    ("""    nxt += len(keep)
GEN[lab > 0] |= 128
""", """    nxt += len(keep)
EXP_BUF_MM = max(MERGE_GAP_MM, V53_GAP_MM) + float(np.linalg.norm(vox)) + 0.5
_buf = ndi.distance_transform_edt(lab == 0, sampling=vox) <= EXP_BUF_MM
_sx = EXP_HI & ~_buf; _wx = EXP_LO & ~_buf; _nx = 0; EXPNEW = np.zeros(I.shape, bool)
for side in (hemiL, ~hemiL):
    wlx, nwx = ndi.label(_wx & side, structure=s3)
    keepx = np.unique(wlx[_sx & side]); keepx = keepx[keepx > 0]
    rmx = np.zeros(nwx + 1, np.int32); rmx[keepx] = np.arange(1, len(keepx) + 1) + nxt
    nzx = wlx > 0; _new = rmx[wlx[nzx]]; lab[nzx] = np.where(_new > 0, _new, lab[nzx]); EXPNEW[nzx] |= _new > 0
    nxt += len(keepx); _nx += len(keepx)
EXP_STATS.update(buffer_mm=round(EXP_BUF_MM, 2), n_new_components=int(_nx), new_voxels=int(EXPNEW.sum()))
nib.save(nib.Nifti1Image(EXPNEW.astype(np.uint8), swi.affine), f"{base}/work/{subj}_exp_new.nii.gz")
del _buf, _sx, _wx, EXPNEW, EXP_HI, EXP_LO
GEN[lab > 0] |= 128
"""),
    ('"CSS_ALLOW_BAD_REG", "CSS_CONF_ALLOW_OPTIMISTIC")}', '"CSS_ALLOW_BAD_REG", "CSS_CONF_ALLOW_OPTIMISTIC", "CSS_EXP")}'),
    ("    if SOFT_GATES and int(round(vol / float(np.prod(vox)))) < 5:\n",
     "    if SOFT_GATES and int(round(vol / float(np.prod(vox)))) < 5 and (EXP_ID != \"G0V\" or vol < MIN_MM3 or "
     "EXP_STATS[\"g0v_kept_voxels\"].append(int(round(vol / float(np.prod(vox))))) or False):\n"),
    ("switches=active_switches(), seeds3d=SEEDS3D_STATS),", "switches=dict(active_switches(), CSS_EXP=EXP_ID), seeds3d=SEEDS3D_STATS, experiment=EXP_STATS),"),
]


def patched_source():
    src = open(DETECTOR, "rb").read()
    if hashlib.sha256(src).hexdigest() != PINNED:
        raise SystemExit("detect_css_exp: detect_css.py is not the pinned production version - the patch was written for that version only")
    s = src.decode()
    for old, new in PATCHES:
        n = s.count(old)
        if n != 1: raise SystemExit(f"detect_css_exp: patch anchor found {n} times (expected 1): {old[:60]!r}")
        s = s.replace(old, new)
    return s


if __name__ == "__main__":
    if os.environ.get("CSS_EXP", "") not in EXPERIMENTS:
        raise SystemExit(f"detect_css_exp: set CSS_EXP to one of {EXPERIMENTS}")
    code = compile(patched_source(), DETECTOR, "exec")
    sys.argv[0] = DETECTOR
    if HERE not in sys.path: sys.path.insert(0, HERE)
    exec(code, {"__name__": "__main__", "__file__": DETECTOR, "__builtins__": __builtins__})
