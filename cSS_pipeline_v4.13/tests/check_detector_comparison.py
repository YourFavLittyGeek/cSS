#!/usr/bin/env python3
"""Fixture test for the paired detector comparison (scripts/detect_css_fullextent.py + scripts/compare_detectors.py) and the nnU-Net
export (scripts/nnunet_css.py). Synthetic phantom only, no patient data, no FreeSurfer.
usage: python tests/check_detector_comparison.py      (from the package root, in the css / percival env)
Builds a phantom with 8 synthetic cSS lesions, runs the pinned detector, writes reader marks from the phantom's truth (calls, corrected
outlines = the true lesion, missed marks for lesions with no candidate), then checks: the production outputs are byte-identical before and
after, more outline volume is covered by the 5 mm extent than the core and by the full extent than the 5 mm extent, no method loses a lesion
the core found, a locked test study is skipped without opening its marks, and the nnU-Net export only takes development studies."""
import hashlib, json, os, shutil, subprocess, sys, tempfile
import numpy as np, nibabel as nib, pandas as pd
from scipy import ndimage as ndi
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
S = os.path.join(ROOT, "scripts")
LUT = ("0 Unknown 0 0 0 0\n2 Left-Cerebral-White-Matter 245 245 245 0\n24 CSF 60 60 60 0\n41 Right-Cerebral-White-Matter 245 245 245 0\n"
       "1022 ctx-lh-postcentral 220 20 20 0\n1028 ctx-lh-superiorfrontal 20 220 160 0\n2022 ctx-rh-postcentral 220 20 20 0\n"
       "2028 ctx-rh-superiorfrontal 20 220 160 0\n")
sha = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()


def sh(T, *a):
    env = dict(os.environ, CSS_BASE=T, FREESURFER_HOME=os.path.join(T, "fs"), CSS_REVIEW_TEST="1")
    r = subprocess.run([sys.executable, *a], env=env, capture_output=True, text=True)
    if r.returncode: sys.exit(f"FAIL: {' '.join(os.path.basename(x) for x in a)}\n{r.stdout[-2000:]}\n{r.stderr[-2000:]}")
    return r.stdout


def unit_full_vs_5mm():
    """a long dark band with a small core in its middle: the 5 mm limit stops growth, the full extent follows the band to its end"""
    sys.path.insert(0, os.path.join(ROOT, "unified_engine"))
    from uengine.imaging import refine as RF
    dark = np.zeros((60, 20, 6), bool); dark[10:50, 9:11, 2:4] = True          # 40 x 2 x 2 voxels of 1 mm
    lab = np.zeros(dark.shape, np.int32); lab[29:31, 9:11, 2:4] = 1
    e5 = RF.refine(lab, dark, np.ones(dark.shape, np.float32), (1.0, 1.0, 1.0), grow_mm=5.0)[0]
    e20 = RF.refine(lab, dark, np.ones(dark.shape, np.float32), (1.0, 1.0, 1.0), grow_mm=20.0)[0]
    assert (e5 > 0).sum() < (e20 > 0).sum() == dark.sum(), f"FAIL: full extent should cover the whole band ({(e5 > 0).sum()}, {(e20 > 0).sum()}, {dark.sum()})"
    print(f"   band test: 5 mm extent {(e5 > 0).sum()} voxels, full extent {(e20 > 0).sum()} of {dark.sum()}")


def main():
    unit_full_vs_5mm()
    T = tempfile.mkdtemp(prefix="detcmp_")
    try:
        for d in ("data", "synthseg", "work", "review", "results", "fs", "labels"): os.makedirs(os.path.join(T, d))
        open(os.path.join(T, "fs", "FreeSurferColorLUT.txt"), "w").write(LUT)
        sh(T, os.path.join(ROOT, "tests", "phantom.py"), "PH1", "1"); sh(T, os.path.join(S, "align_seg.py"), "PH1")
        sh(T, os.path.join(S, "make_synthetic.py"), "PH1", "8", "0.6", "1")
        shutil.copy(os.path.join(T, "synthseg", "PH1_seg.nii.gz"), os.path.join(T, "synthseg", "PH1S_seg.nii.gz"))
        sh(T, os.path.join(S, "align_seg.py"), "PH1S"); sh(T, os.path.join(S, "detect_css.py"), "PH1S")
        sid, rv = "PH1S", os.path.join(T, "review")
        truth = np.asarray(nib.load(os.path.join(T, "work", f"{sid}_truth.nii.gz")).dataobj).astype(int)
        CI = nib.load(os.path.join(rv, f"{sid}_candidates.nii.gz")); cand = np.asarray(CI.dataobj).astype(int)
        # reader marks from the truth: a candidate touching a lesion is called cSS (its outline = that lesion), the rest Vessel;
        # a lesion no candidate touches becomes a missed mark at its centre
        # the reader's outline = the lesion's visible dark extent: the true lesion widened by 2 voxels, kept where the scan is dark (the
        # detector's dark map), as a reader outlines blooming beyond the thin ridge the detector keeps
        dark = np.asarray(nib.load(os.path.join(T, "work", f"{sid}_dark.nii.gz")).dataobj) > 0
        vis = {i: (truth == i) | (ndi.binary_dilation(truth == i, iterations=2) & dark) for i in range(1, truth.max() + 1)}
        calls, ref, refj, missed = [], np.zeros(cand.shape, np.int16), [], []
        for c in sorted(set(np.unique(cand)) - {0}):
            hit = np.unique(truth[ndi.binary_dilation(cand == c)]); hit = hit[hit > 0]
            calls.append(dict(cand_id=int(c), call="cSS" if len(hit) else "Vessel"))
            if len(hit) and not (ref[vis[hit[0]]] > 0).any():
                ref[vis[hit[0]] & (ref == 0)] = c; refj.append(dict(cand_id=int(c), start="extent"))
        for i in range(1, truth.max() + 1):
            if not (cand[truth == i] > 0).any() and not (ref[truth == i] > 0).any():
                ijk = np.round(ndi.center_of_mass(truth == i)).astype(int); missed.append(dict(missed_id=len(missed) + 1, status="active",
                                                                                                vox_i=int(ijk[0]), vox_j=int(ijk[1]), vox_k=int(ijk[2])))
        pd.DataFrame(calls).to_csv(os.path.join(rv, f"{sid}_calls_Test_Reader.csv"), index=False)
        nib.save(nib.Nifti1Image(ref, CI.affine), os.path.join(rv, f"{sid}_refmask_by_Test_Reader.nii.gz"))
        open(os.path.join(rv, f"{sid}_refmask_by_Test_Reader.jsonl"), "w").write("".join(json.dumps(x) + "\n" for x in refj))
        pd.DataFrame(missed, columns=["missed_id", "status", "vox_i", "vox_j", "vox_k"]).to_csv(os.path.join(rv, f"{sid}_missed_by_Test_Reader.csv"), index=False)
        prod = [os.path.join(rv, f"{sid}_candidates.nii.gz"), os.path.join(rv, f"{sid}_candidates.csv"), os.path.join(T, "work", f"{sid}_dark.nii.gz")]
        before = [sha(p) for p in prod]
        print(sh(T, os.path.join(S, "detect_css_fullextent.py"), sid, "--rescue-dropped").strip())
        assert os.path.exists(os.path.join(T, "variants", "fullextent", f"{sid}_candidates.nii.gz")), "variant output missing"
        out = sh(T, os.path.join(S, "compare_detectors.py"), "--studies", sid, "--reader", "Test Reader"); print(out.rstrip())
        assert [sha(p) for p in prod] == before, "FAIL: production outputs changed"
        Sm = pd.read_csv(os.path.join(T, "results", "detector_comparison_summary.csv")).set_index("method")
        assert Sm.loc["core", "n_outlines"] >= 3, f"FAIL: too few outlined lesions for the test ({Sm.loc['core', 'n_outlines']})"
        vc = Sm.volume_covered_pct
        assert vc["core"] < vc["extent"] <= vc["full"], f"FAIL: covered volume should grow core < extent <= full, got {dict(vc)}"
        lf = Sm.cSS_calls_found + Sm.missed_marks_found
        assert lf["extent"] >= lf["core"] and lf["full"] >= lf["core"], f"FAIL: a grown outline lost a lesion: {dict(lf)}"
        assert (Sm.n_objects == Sm.loc["core", "n_objects"]).all(), "FAIL: growing must not add or remove objects (no rescue in compare)"
        print(f"   covered outline volume core {vc['core']} % < extent {vc['extent']} % <= full {vc['full']} %; production outputs unchanged")
        # lockbox: a test-partition study is skipped before its marks are read
        pd.DataFrame([dict(subject=sid, split="test")]).to_csv(os.path.join(T, "labels", "study_meta.csv"), index=False)
        os.chmod(os.path.join(rv, f"{sid}_calls_Test_Reader.csv"), 0)            # opening it would now fail loudly
        r = subprocess.run([sys.executable, os.path.join(S, "compare_detectors.py"), "--studies", sid, "--reader", "Test Reader"],
                           env=dict(os.environ, CSS_BASE=T), capture_output=True, text=True)
        os.chmod(os.path.join(rv, f"{sid}_calls_Test_Reader.csv"), 0o644)
        assert "locked test" in r.stdout and "PermissionError" not in r.stderr, f"FAIL: test study not skipped\n{r.stdout}\n{r.stderr}"
        print("   locked test study skipped without opening its marks")
        # nnU-Net export: refuses the test study, then takes it as development
        if os.path.exists(os.path.join(S, "nnunet_css.py")):
            nn = os.path.join(T, "nnunet_raw")
            r = subprocess.run([sys.executable, os.path.join(S, "nnunet_css.py"), "export", "--reader", "Test Reader", "--raw", nn],
                               env=dict(os.environ, CSS_BASE=T), capture_output=True, text=True)
            assert r.returncode != 0 and not os.path.exists(os.path.join(nn, "Dataset501_cSS", "labelsTr", f"{sid}.nii.gz")), "FAIL: exported a test study"
            os.remove(os.path.join(T, "labels", "study_meta.csv"))
            print(sh(T, os.path.join(S, "nnunet_css.py"), "export", "--reader", "Test Reader", "--raw", nn).strip())
            ds = os.path.join(nn, "Dataset501_cSS"); dj = json.load(open(os.path.join(ds, "dataset.json")))
            lab = np.asarray(nib.load(os.path.join(ds, "labelsTr", f"{sid}.nii.gz")).dataobj)
            assert dj["numTraining"] == 1 and set(np.unique(lab)) <= {0, 1, 2} and (lab == 1).sum() == (ref > 0).sum(), "FAIL: nnU-Net labels"
            assert os.path.exists(os.path.join(ds, "imagesTr", f"{sid}_0000.nii.gz")), "FAIL: nnU-Net image missing"
            # predictions back to objects, scored by the same comparison
            pr = os.path.join(T, "nnunet_pred"); os.makedirs(pr)
            nib.save(nib.Nifti1Image((ref > 0).astype(np.uint8), CI.affine), os.path.join(pr, f"{sid}.nii.gz"))
            print(sh(T, os.path.join(S, "nnunet_css.py"), "objects", "--min-mm3", "0", "--pred", pr, "--out", os.path.join(T, "variants", "nnunet")).strip())
            out = sh(T, os.path.join(S, "compare_detectors.py"), "--studies", sid, "--reader", "Test Reader",
                     "--variant", "nnunet=" + os.path.join(T, "variants", "nnunet"))
            Sm = pd.read_csv(os.path.join(T, "results", "detector_comparison_summary.csv")).set_index("method")
            assert Sm.loc["nnunet", "volume_covered_pct"] == 100.0, f"FAIL: a perfect prediction should cover 100 %, got {Sm.loc['nnunet', 'volume_covered_pct']}"
            print("   nnU-Net export (development only, ignore label for unoutlined cSS) and prediction scoring OK")
        print("DETECTOR COMPARISON CHECKS PASSED")
    finally:
        shutil.rmtree(T, ignore_errors=True)


if __name__ == "__main__":
    main()
