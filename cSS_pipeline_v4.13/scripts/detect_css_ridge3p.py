#!/usr/bin/env python
"""EXPERIMENT runner (ALBUS detection audit finding 1, 2026-12-02): the production detector WITH the orientation-fair ridge (css_ridge3p.py).
usage: detect_css_ridge3p.py SUBJECT [same arguments as detect_css.py]          (writes where detect_css.py writes: run it on COPIES)

Why a runner and not a switch inside detect_css.py: the production detector is pinned byte-for-byte (uengine/provenance.DETECTOR_SHA256);
the Unified engine, trained models and the redetect wrapper all check that hash, and a change must not ripple into them before the user
approves an adoption. This runner reads detect_css.py, refuses to run if it is not the pinned version, applies the patches below (each must
match exactly once) and executes the result in place of detect_css.py. Production output is never affected.

What the patch does (v1.1, after the first real-data regression):
  - every production object is generated exactly as by detect_css.py (same axial Sato ridge, thresholds and hysteresis);
  - NEW objects: where the pial surface lies within 45 deg of the axial plane, voxels pass the ridge test also when the coronal or sagittal
    2-D ridge is above that plane's own study-wide 85th / 80th percentile; hysteresis on those voxels, but only farther than BUF from every
    production object, BUF = max(merge gap, second-pass gap) + one voxel diagonal + 0.5 mm, so no merge pass can join a new object to a
    production object (v1.0 used the ridge union for all objects: flat-surface ridge voxels on the tentorium / inner skull joined
    reader-called cSS into 12,000-42,000 mm3 objects that E1 / E15 then excluded; a fixed 6 mm buffer still merged across 6.04 mm on
    0.9 x 0.9 x 3 mm voxels, because near-masks touch across a voxel diagonal);
  - work/ID_ridge3p_new.nii.gz = voxels of the new objects; manifest detect > parameters > ridge3p = statistics; switches CSS_RIDGE3P = 1."""
import hashlib
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
DETECTOR = os.path.join(HERE, "detect_css.py")
PINNED = "49c1c728e6698b8c18a8750533f60c62cd5ced4da791feda10d4cb1079141c4b"      # = uengine.provenance.DETECTOR_SHA256 (P1 re-pin from c15b29f6: D5 additive columns + v4.19 + soft-rule ordering; parity-verified)
VERSION = "ridge3p-runner/1.1"

PATCHES = [
    ("import css_qc, css_vessel, mimic_rules, css_pieces, css_features, css_tiers, css_sheet3d\n",
     "import css_qc, css_vessel, mimic_rules, css_pieces, css_features, css_tiers, css_sheet3d, css_ridge3p\n"),
    ("""strong = zone_gen & (z < z_thr) & (R > r_hi)
weak   = zone_gen & (z < Z_LOW) & (R > r_lo)          # strong is a subset of weak
""", """RIDGE3P_STATS = dict(active=True)
R3_HI, R3_LO, _st3 = css_ridge3p.ridge_pass(R, If, vox, SATO_SIGMAS_MM, shell, normal[2], r_pct, R_PCT_LOW); RIDGE3P_STATS.update(_st3)
strong = zone_gen & (z < z_thr) & (R > r_hi)
weak   = zone_gen & (z < Z_LOW) & (R > r_lo)          # strong is a subset of weak
"""),
    ("""    nxt += len(keep)
GEN[lab > 0] |= 128
""", """    nxt += len(keep)
RIDGE3P_BUF_MM = max(MERGE_GAP_MM, V53_GAP_MM) + float(np.linalg.norm(vox)) + 0.5
_buf = ndi.distance_transform_edt(lab == 0, sampling=vox) <= RIDGE3P_BUF_MM
_s3 = zone_gen & (z < z_thr) & R3_HI & ~_buf; _w3 = zone_gen & (z < Z_LOW) & R3_LO & ~_buf; _n3p = 0; NEW3P = np.zeros(I.shape, bool)
for side in (hemiL, ~hemiL):
    wl3, nw3 = ndi.label(_w3 & side, structure=s3)
    keep3 = np.unique(wl3[_s3 & side]); keep3 = keep3[keep3 > 0]
    rm3 = np.zeros(nw3 + 1, np.int32); rm3[keep3] = np.arange(1, len(keep3) + 1) + nxt
    nz3 = wl3 > 0; _new = rm3[wl3[nz3]]; lab[nz3] = np.where(_new > 0, _new, lab[nz3]); NEW3P[nz3] |= _new > 0
    nxt += len(keep3); _n3p += len(keep3)
RIDGE3P_STATS.update(runner="ridge3p-runner/1.1", buffer_mm=round(RIDGE3P_BUF_MM, 2), n_new_components=int(_n3p), new_voxels=int(NEW3P.sum()))
nib.save(nib.Nifti1Image(NEW3P.astype(np.uint8), swi.affine), f"{base}/work/{subj}_ridge3p_new.nii.gz")
del _buf, _s3, _w3, NEW3P, R3_HI, R3_LO
GEN[lab > 0] |= 128
"""),
    ('"CSS_ALLOW_BAD_REG", "CSS_CONF_ALLOW_OPTIMISTIC")}', '"CSS_ALLOW_BAD_REG", "CSS_CONF_ALLOW_OPTIMISTIC", "CSS_RIDGE3P")}'),
    ("switches=active_switches(), seeds3d=SEEDS3D_STATS),", "switches=dict(active_switches(), CSS_RIDGE3P=\"1\"), seeds3d=SEEDS3D_STATS, ridge3p=RIDGE3P_STATS),"),
]


def patched_source():
    src = open(DETECTOR, "rb").read()
    if hashlib.sha256(src).hexdigest() != PINNED:
        raise SystemExit("detect_css_ridge3p: detect_css.py is not the pinned production version - the patch was written for that version only")
    s = src.decode()
    for old, new in PATCHES:
        n = s.count(old)
        if n != 1: raise SystemExit(f"detect_css_ridge3p: patch anchor found {n} times (expected 1): {old[:60]!r}")
        s = s.replace(old, new)
    return s


if __name__ == "__main__":
    code = compile(patched_source(), DETECTOR, "exec")
    sys.argv[0] = DETECTOR
    if HERE not in sys.path: sys.path.insert(0, HERE)
    exec(code, {"__name__": "__main__", "__file__": DETECTOR, "__builtins__": __builtins__})
