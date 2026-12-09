#!/usr/bin/env python
"""MEASUREMENT runner (FINAL JOB part M2, 2026-12-09): the production detector, unchanged in what it decides, that ALSO dumps the
generation-stage maps it computes anyway, so the values at a reader's mark can be measured (min z, Sato response, cortex reference ...).
usage: detect_css_measure.py SUBJECT [same arguments as detect_css.py]          (writes where detect_css.py writes: run it on COPIES)

Runner pattern of detect_css_ridge3p.py: reads detect_css.py, refuses any other version than the pinned one, applies the patches below
(each anchor must match exactly once) and executes the result in place of detect_css.py. The patch only ADDS a file write
(work/ID_m2maps.npz) - every list, label volume, generation record and dark map stays byte-identical (tests/test_final_m.py proves it on a
phantom; the clone runs compare the lists of this runner with an unpatched run of the same exam). The manifest is NOT changed.
The npz is MRI-derived: it lives only in the clone and is deleted with it."""
import hashlib
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
DETECTOR = os.path.join(HERE, "detect_css.py")
PINNED = "7077663dffb1e4d2412bced25813382cb2192c755e1fc94bf3955a45dcf59bd3"      # = uengine.provenance.DETECTOR_SHA256
VERSION = "measure-runner/1.0"

PATCHES = [
    ("""nib.save(nib.Nifti1Image(GEN, swi.affine), f"{base}/work/{subj}_gen.nii.gz"); del GEN
del R, wl, weak, strong
""", """nib.save(nib.Nifti1Image(GEN, swi.affine), f"{base}/work/{subj}_gen.nii.gz"); del GEN
np.savez_compressed(f"{base}/work/{subj}_m2maps.npz", z=z.astype(np.float16), R=R.astype(np.float32), Ic=Ic.astype(np.float32),
                    masks=(brain * 1 + cortex * 2 + csf_space * 4 + zone * 8 + zone_gen * 16 + rim * 32 + np.isin(seg, WM + DEEP) * 64).astype(np.uint8),
                    dist_mm=dist_mm.astype(np.float16), pial_sd=pial_sd.astype(np.float16),
                    scalars=np.array([sd, mu, r_hi, r_lo, z_thr, Z_LOW, r_pct, R_PCT_LOW, ZONE_WM_MM], np.float64),
                    r_shell_pct=np.percentile(R[shell], np.arange(101)).astype(np.float32), vox=np.asarray(vox, np.float64),
                    runner=np.array(["measure-runner/1.0"]))
del R, wl, weak, strong
"""),
]
SCALARS = ("sd", "mu", "r_hi", "r_lo", "z_thr", "z_low", "r_pct", "r_pct_low", "zone_wm_mm")
MASK_BITS = dict(brain=1, cortex=2, csf=4, zone=8, zone_gen=16, rim=32, wm_deep=64)


def patched_source():
    src = open(DETECTOR, "rb").read()
    if hashlib.sha256(src).hexdigest() != PINNED:
        raise SystemExit("detect_css_measure: detect_css.py is not the pinned production version - the patch was written for that version only")
    s = src.decode()
    for old, new in PATCHES:
        n = s.count(old)
        if n != 1: raise SystemExit(f"detect_css_measure: patch anchor found {n} times (expected 1): {old[:60]!r}")
        s = s.replace(old, new)
    return s


if __name__ == "__main__":
    code = compile(patched_source(), DETECTOR, "exec")
    sys.argv[0] = DETECTOR
    if HERE not in sys.path: sys.path.insert(0, HERE)
    exec(code, {"__name__": "__main__", "__file__": DETECTOR, "__builtins__": __builtins__})
