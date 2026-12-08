#!/usr/bin/env python3
"""swi_resample.py - P2.2 addendum item 12 (2026-12-08): an oversized SWI is resampled in-plane before the detector.

usage: swi_resample.py SUBJECT [SOURCE]   (run by run_css.sh right after a NEW SWI / phase import; never on an existing processed exam)

When data/<ID>_swi.nii has more than MAX_VOXELS voxels and an in-plane voxel finer than TARGET_MM, the SWI (trilinear), the phase
(nearest neighbour - phase values must not be averaged across wraps) and the whole-head intermediate work/<ID>_raw.nii.gz are resampled
in-plane to TARGET_MM; the slice spacing and the field of view are kept. The original SWI is kept as work/<ID>_swi_original.nii and the
step is recorded in review/<ID>_manifest.json (section "swi_resample"). Otherwise no image is written.
Item 13: the imported NIfTI (SOURCE) and its dcm2niix sidecar are recorded in the manifest (section "swi_source"), so css_qc.read_acq and
score_css read the acquisition of THIS series (before P2.2: the first non-phase JSON in raw/ID/SWI, alphabetically).
Example: an interpolated 0.17 mm reconstruction (1072 x 1272 x 120 = 164 M voxels) takes ~25 min / 7 GB per detector run.
"""
import os
import shutil
import sys

import nibabel as nib
import numpy as np
from scipy import ndimage as ndi

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from css_common import base as _base, update_manifest  # noqa: E402

MAX_VOXELS = 40_000_000
TARGET_MM = 0.5


def plan(img):
    """-> (resample?, new in-plane zooms, new shape, reason)"""
    sh = img.shape[:3]; z = [float(v) for v in img.header.get_zooms()[:3]]; n = int(np.prod(sh))
    ip = [0, 1] if z[2] >= max(z[0], z[1]) else [i for i in range(3) if i != int(np.argmax(z))]       # in-plane = the two finer axes
    if n <= MAX_VOXELS or min(z[i] for i in ip) >= TARGET_MM:
        return False, z, sh, f"{n / 1e6:.0f} M voxels at {z[0]:.2f} x {z[1]:.2f} x {z[2]:.2f} mm - kept"
    nz = list(z); ns = list(sh)
    for i in ip:
        if z[i] < TARGET_MM:
            ns[i] = max(1, int(round(sh[i] * z[i] / TARGET_MM))); nz[i] = sh[i] * z[i] / ns[i]
    return True, nz, tuple(ns), f"{n / 1e6:.0f} M voxels at {z[0]:.2f} x {z[1]:.2f} x {z[2]:.2f} mm - resampled in-plane to {TARGET_MM} mm"


def resample(img, new_shape, order):
    sh = img.shape[:3]; f = [n / o for n, o in zip(new_shape, sh)]
    a = np.asarray(img.dataobj, np.float32)
    out = ndi.zoom(a, f + [1] * (a.ndim - 3), order=order, mode="nearest", grid_mode=True)
    A = img.affine.copy()
    for i in range(3):
        A[:3, i] = img.affine[:3, i] * (sh[i] / new_shape[i])
    A[:3, 3] = img.affine[:3, 3] + img.affine[:3, :3] @ ((np.array(sh) / np.array(new_shape) - 1) / 2.0)   # same field of view (voxel centres)
    h = img.header.copy(); h.set_data_dtype(np.float32)
    return nib.Nifti1Image(out.astype(np.float32), A, h)


def _rel(B, q):
    q = os.path.abspath(q); b = os.path.abspath(B)
    return os.path.relpath(q, b) if q.startswith(b + os.sep) else os.path.basename(q)     # never an absolute user path in the manifest


def record_source(B, S, src):
    """manifest "swi_source": the imported SWI file and the sidecar that belongs to it (same name, .json), or sidecar None.
    P2.2b / P2.2c: a re-run of run_css.sh on the project's own copy (data/<ID>_swi.nii[.gz]) never replaces an existing record - the
    sidecar of the original import is kept. Any OTHER file replaces the record, also when it has no sidecar (then sidecar None): a new
    source must never be reported under the old one's sidecar. -> the record in force"""
    import json
    stem = src[:-7] if src.endswith(".nii.gz") else (src[:-4] if src.endswith(".nii") else src)
    sc = stem + ".json"
    inside = lambda q: os.path.abspath(q).startswith(os.path.abspath(B) + os.sep)
    has_sc = os.path.isfile(sc) and inside(sc)
    own = os.path.abspath(src) in {os.path.abspath(f"{B}/data/{S}_swi.nii"), os.path.abspath(f"{B}/data/{S}_swi.nii.gz")}
    mp = f"{B}/review/{S}_manifest.json"
    try:
        old = (json.load(open(mp)).get("swi_source") or None) if os.path.exists(mp) else None
    except Exception:
        old = None
    if old and own:
        print("[0a2] SWI source: the earlier import record is kept (re-run on the project copy)")
        return old
    rec = dict(nifti=_rel(B, src), sidecar=_rel(B, sc) if has_sc else None, rule="sidecar of the imported SWI NIfTI (P2.2 item 13)", tool="scripts/swi_resample.py")
    update_manifest(B, S, "swi_source", rec)
    return rec


def main(argv=None):
    a = sys.argv[1:] if argv is None else argv
    if not a:
        sys.exit(__doc__)
    S = a[0]; B = _base()
    if len(a) > 1:
        record_source(B, S, a[1])
    p = f"{B}/data/{S}_swi.nii"
    img = nib.load(p); do, nz, ns, why = plan(img)
    print(f"[0a2] SWI size check: {why}")
    if not do:
        return 0
    shutil.copy2(p, f"{B}/work/{S}_swi_original.nii")
    nib.save(resample(img, ns, 1), p)
    done = ["data/swi (trilinear)"]
    ph = f"{B}/data/{S}_phase.nii.gz"
    if os.path.exists(ph) and nib.load(ph).shape[:3] == img.shape[:3]:
        nib.save(resample(nib.load(ph), ns, 0), ph); done.append("data/phase (nearest)")
    rw = f"{B}/work/{S}_raw.nii.gz"
    if os.path.exists(rw) and nib.load(rw).shape[:3] == img.shape[:3]:
        nib.save(resample(nib.load(rw), ns, 1), rw); done.append("work/raw (trilinear)")
    update_manifest(B, S, "swi_resample", dict(flag="oversized SWI resampled in-plane before the detector", max_voxels=MAX_VOXELS, target_mm=TARGET_MM,
                                               original_shape=list(img.shape[:3]), original_zooms=[round(float(v), 4) for v in img.header.get_zooms()[:3]],
                                               new_shape=list(ns), new_zooms=[round(v, 4) for v in nz], files=done,
                                               original_kept=f"work/{S}_swi_original.nii", tool="scripts/swi_resample.py"))
    print(f"[0a2] resampled: {', '.join(done)}; original kept as work/{S}_swi_original.nii")
    return 0


if __name__ == "__main__":
    sys.exit(main())
