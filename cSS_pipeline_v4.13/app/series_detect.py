"""Finds MRI series in a patient folder (DICOM folders or NIfTI files, any depth <= 4) and proposes a sequence type for each.
Read-only. Used by css_app.py; can also be run alone:  python series_detect.py FOLDER"""
import os, re, sys, json, hashlib
try:
    import pydicom
except ImportError:
    pydicom = None
import nibabel as nib

TYPES = ["SWI", "T1", "FLAIR", "PHASE", "ignore"]
PAT = [("ignore", r"mip|mnip|min[\s_-]*ip|minip"),
       ("PHASE", r"pha\b|phase|_ph\b|filt[\s_-]*pha|\bpha_|swi.*pha"),
       ("SWI", r"swi|swan|susc|venobold|swip|t2\*|t2[\s_-]*star|\bgre\b|_gre|gre_|hemo|merge|medic|flash|fl2d|fl3d|ffe|t2[\s_-]*gre"),
       ("FLAIR", r"flair|dark[\s_-]*fluid|ir[\s_-]*fse"),
       ("T1", r"t1|mprage|mp[\s_-]*rage|bravo|spgr|tfe|fspgr|mp2rage|uni\b|vibe"),
       ("ignore", r"localizer|locali[sz]er|scout|survey|aahead|calibration|dwi|adc|trace|tof|mra|pd\b|t2")]

def classify(text, image_type=""):
    t = (text or "").lower()
    it = (image_type or "").upper()
    if "MIN IP" in it or "MNIP" in it or "MIP" in it.split("\\"): return "ignore", "minimum-intensity projection (never used)"
    if "\\P\\" in f"\\{it}\\" or "PHASE" in it: return "PHASE", "ImageType phase"
    for typ, pat in PAT:
        if re.search(pat, t): return typ, f"name / description matches {typ}"
    return "ignore", "not recognised (choose a type if needed)"

def is_dicom(p):
    try:
        with open(p, "rb") as f: return f.read(132)[128:132] == b"DICM"
    except OSError: return False

def _dicom_info(files):
    info = dict(n_files=len(files))
    if pydicom is None: return info
    for f in files[:3]:
        try:
            d = pydicom.dcmread(f, stop_before_pixels=True, force=True)
            ps = getattr(d, "PixelSpacing", [None, None]); st = getattr(d, "SliceThickness", None)
            info.update(description=str(getattr(d, "SeriesDescription", "") or getattr(d, "ProtocolName", "")),
                        image_type="\\".join(map(str, getattr(d, "ImageType", []) or [])),
                        series_uid=str(getattr(d, "SeriesInstanceUID", "")), voxel=[float(ps[0]) if ps[0] else None, float(ps[1]) if ps[1] else None,
                                                                              float(st) if st else None],
                        te=float(getattr(d, "EchoTime", 0) or 0), field=float(getattr(d, "MagneticFieldStrength", 0) or 0),
                        study_date=str(getattr(d, "StudyDate", "") or ""), study_uid=str(getattr(d, "StudyInstanceUID", "") or ""),
                        mr_acq=str(getattr(d, "MRAcquisitionType", "") or ""),
                        rows=int(getattr(d, "Rows", 0) or 0), cols=int(getattr(d, "Columns", 0) or 0),
                        frames=int(getattr(d, "NumberOfFrames", 0) or 0))
            return info
        except Exception: continue
    return info

def _v1(p, n=16):
    """the pre-v5.15 fingerprint (first 64 KB), kept only to recognise studies recorded before v5.15"""
    with open(p, "rb") as fh: return hashlib.sha1(fh.read(1 << 16), usedforsecurity=False).hexdigest()[:n]


def content_fingerprint(path):
    """v5.15 duplicate identity of an image: sha256 of the COMPLETE uncompressed NIfTI (header + every voxel), the same for .nii and
    .nii.gz and independent of the folder name or location; for a DICOM series folder: 'uid:' + SeriesInstanceUID (or the sha256 of
    every file of the series when no UID). The v1 fingerprint (first 64 KB only) collided for different studies with the same header."""
    import gzip
    h = hashlib.sha256()
    if os.path.isdir(path):
        dcm = sorted(os.path.join(path, f) for f in os.listdir(path) if not f.startswith(".") and os.path.isfile(os.path.join(path, f)))
        uid = (_dicom_info(dcm).get("series_uid") or "") if dcm else ""
        if uid: return "uid:" + uid
        for f in dcm:
            with open(f, "rb") as fh:
                for b in iter(lambda: fh.read(1 << 20), b""): h.update(b)
        return "c2:" + h.hexdigest()
    op = gzip.open if path.endswith(".gz") else open
    with op(path, "rb") as fh:
        for b in iter(lambda: fh.read(1 << 20), b""): h.update(b)
    return "c2:" + h.hexdigest()


def scan(folder, max_depth=4):
    """-> list of series dicts: path, format, files, description, proposed type, reason, voxel, fingerprint"""
    out = []
    folder = os.path.abspath(folder)
    for root, dirs, files in os.walk(folder):
        depth = root[len(folder):].count(os.sep)
        dirs[:] = sorted(d for d in dirs if not d.startswith(".")) if depth < max_depth else []
        files = sorted(f for f in files if not f.startswith(".") and not f.endswith(".crswap"))
        niis = [f for f in files if f.endswith((".nii", ".nii.gz"))]
        for f in niis:
            p = os.path.join(root, f); name = f.replace(".nii.gz", "").replace(".nii", "")
            try:
                img = nib.load(p); vox = [round(float(v), 2) for v in img.header.get_zooms()[:3]]; shape = list(img.shape[:3])
            except Exception as e:
                out.append(dict(path=p, format="NIfTI", ok=False, error=str(e), name=f)); continue
            desc = ""; sdate = ""; acq = ""; itype = ""; te = None; field = None
            js = os.path.join(root, name + ".json")
            if os.path.exists(js):
                try:
                    with open(js) as fh: j = json.load(fh)
                    itype = "\\".join(j.get("ImageType", []) or [])
                    desc = j.get("SeriesDescription", "") + " " + itype
                    sdate = str(j.get("AcquisitionDateTime", "") or j.get("StudyDate", ""))[:10].replace("-", ""); acq = j.get("MRAcquisitionType", "")
                    te, field = _sidecar_te_field(j)          # P2.2 item 13: TE (ms) / field (T) from the sidecar; missing = None, never 0
                except Exception: pass
            typ, why = classify(f"{os.path.basename(root) if root != folder else ''} {f} {desc}", desc)
            out.append(dict(path=p, format="NIfTI", ok=True, name=(os.path.basename(root) + "/" + f) if root != folder else f, relpath=os.path.relpath(p, folder), files=1, description=desc.strip(), type=typ, reason=why,
                            voxel=vox, shape=shape, study_date=sdate, mr_acq=acq, image_type=itype, te=te, field=field, fingerprint=_v1(p)))
        dcm = [os.path.join(root, f) for f in files if f.lower().endswith(".dcm") or (not os.path.splitext(f)[1] and is_dicom(os.path.join(root, f)))]
        if dcm:
            inf = _dicom_info(dcm)
            typ, why = classify(f"{os.path.basename(root)} {inf.get('description', '')}", inf.get("image_type", ""))
            out.append(dict(path=root, format="DICOM", ok=True, name=os.path.basename(root), relpath=os.path.relpath(root, folder), files=len(dcm),
                            description=inf.get("description", ""), image_type=inf.get("image_type", ""), type=typ, reason=why,
                            voxel=inf.get("voxel"), shape=[inf.get("rows") or None, inf.get("cols") or None, (inf.get("frames") if len(dcm) == 1 and inf.get("frames") else len(dcm))],
                            te=(inf.get("te") or None), field=(inf.get("field") or None),
                            study_date=inf.get("study_date", ""), study_uid=inf.get("study_uid", ""), mr_acq=inf.get("mr_acq", ""),
                            fingerprint=(inf.get("series_uid") or _v1(dcm[0], 40))[:40]))
    return out

def _res(s):
    v = [x for x in (s.get("voxel") or []) if x]
    return max(v) if v else 99.0

def _sidecar_te_field(j):
    """dcm2niix sidecar -> (TE in ms, field in T); a missing or non-positive value is None (never 0). dcm2niix writes EchoTime in s."""
    te = j.get("EchoTime"); f = j.get("MagneticFieldStrength")
    try: te = float(te) * (1000.0 if float(te) < 1 else 1.0) if te is not None and float(te) > 0 else None
    except (TypeError, ValueError): te = None
    try: f = float(f) if f is not None and float(f) > 0 else None
    except (TypeError, ValueError): f = None
    return te, f

# P2.2 addendum item 12 (2026-12-08): the finest voxel alone picked upsampled reformats or localizers.
MIN_SLICES = 10
MAX_VOXELS = 40_000_000
DERIVED = r"derived|secondary|\bmpr\b|_mpr|mpr_|reformat|\bref\b|\bmip\b"
def n_slices(s):
    sh = [x for x in (s.get("shape") or []) if x]
    if s.get("format") == "NIfTI": return min(sh) if len(sh) == 3 else (sh[-1] if sh else None)
    return sh[-1] if sh else s.get("files")
def n_voxels(s):
    sh = s.get("shape") or []
    return int(sh[0] * sh[1] * sh[2]) if len(sh) == 3 and all(sh) else None
def is_derived(s):
    return bool(re.search(DERIVED, f"{s.get('image_type', '')} {s.get('description', '')} {s.get('name', '')}".lower()))
def is_oversized(s):
    n = n_voxels(s); return n is not None and n > MAX_VOXELS

def choose_detail(series):
    """-> (pick, alt, notes). Per type: series with < MIN_SLICES slices are skipped; DERIVED / SECONDARY / MPR / REFORMAT go last;
    an SWI over MAX_VOXELS is refused when a native (not derived) SWI within the limit exists - if only an oversized SWI exists it is
    kept and run_css.sh resamples it in-plane to 0.5 mm (scripts/swi_resample.py, flagged in the manifest); then the finest voxel."""
    pick, alt, notes = {}, {}, []
    for t in ("SWI", "T1", "FLAIR", "PHASE"):
        c = [s for s in series if s.get("ok") and s.get("type") == t]
        keep = []
        for s in c:
            k = n_slices(s)
            if k is not None and k < MIN_SLICES: notes.append(dict(type=t, path=s["path"], reason=f"skipped: {k} slices (< {MIN_SLICES})"))
            else: keep.append(s)
        if t in ("SWI", "PHASE") and any(not is_oversized(s) and not is_derived(s) for s in keep):
            for s in [s for s in keep if is_oversized(s)]:
                notes.append(dict(type=t, path=s["path"], reason=f"refused: {n_voxels(s) / 1e6:.0f} M voxels (> {MAX_VOXELS // 1_000_000} M) and a native series exists"))
            keep = [s for s in keep if not is_oversized(s)]
        keep.sort(key=lambda s: (is_derived(s), _res(s), -s.get("files", 0)))
        if keep:
            pick[t] = keep[0]["path"]; alt[t] = [s["path"] for s in keep[1:]]
            if t == "SWI" and is_oversized(keep[0]):
                notes.append(dict(type=t, path=keep[0]["path"], reason="only oversized SWI available - resampled in-plane to 0.5 mm before the detector"))
    return pick, alt, notes

def choose(series):
    """one series per type (rules: choose_detail); for SWI the magnitude/processed, never phase/minIP"""
    pick, alt, _ = choose_detail(series)
    return pick, alt

NOT_BRAIN = r"neck|spine|cervical|orbit|\biac\b|pituitary|sella|tmj|\bface\b"
def extent_mm(s):
    """largest field-of-view side in mm from shape x voxel (DICOM: number of files x slice thickness)"""
    v = s.get("voxel") or []; sh = s.get("shape") or []
    if s.get("format") == "DICOM": sh = [None, None] + list(sh[2:3])   # as before P2.2: rows / columns (added for the voxel count) not used here
    e = [a * b for a, b in zip(sh, v) if a and b]
    return max(e) if e else None
def t1_quality(s):
    """-> (usable, rank, reason). Preference: 3-D, voxel <= 1.2 mm, covers the whole brain; neck / orbit / partial series are skipped"""
    txt = f"{s.get('name', '')} {s.get('description', '')}".lower()
    m = re.search(NOT_BRAIN, txt)
    if m: return False, None, f"does not cover the brain ({m.group(0)} series)"
    ext = extent_mm(s)
    if ext is not None and ext < 100: return False, None, f"covers only {ext:.0f} mm - not the whole brain"
    r = _res(s)
    if r > 6: return False, None, f"{r:g} mm slices - too thick for anatomy"
    is3d = s.get("mr_acq", "").upper() == "3D" or r <= 1.3
    return True, (0 if is3d else 1, 0 if r <= 1.2 else 1, r, -(ext or 0)), ("3-D" if is3d else "2-D") + f" · {r:g} mm"
def choose_t1(series):
    """-> best usable T1 path (or None), its description, the skipped T1 series with their reason"""
    ok, skipped = [], []
    for s in series:
        if not s.get("ok") or s.get("type") != "T1": continue
        u, rank, why = t1_quality(s)
        if u: ok.append((rank, s, why))
        else: skipped.append(dict(path=s["path"], name=s.get("name", ""), reason=why))
    ok.sort(key=lambda x: x[0])
    return (ok[0][1]["path"] if ok else None), (ok[0][2] if ok else ""), skipped

if __name__ == "__main__":
    s = scan(sys.argv[1]); p, a = choose(s)
    for x in s: print(f"{x.get('type', '?'):7} {x.get('format'):6} {x.get('name')}  {x.get('description', '')}  {x.get('voxel')}")
    print("chosen:", json.dumps(p, indent=1))
