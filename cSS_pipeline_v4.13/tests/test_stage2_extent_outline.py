"""Stage 2 (user decision 2026-11-30): the full extent is the DEFAULT outline for LUMOS, kept only when it does not predict the candidates
measurably worse than the core (paired log-loss on the SAME folds and candidates, uengine/percival/meta.py component_oof).
Synthetic rows only (no project, no images on disk). Isolated (tests/_isolation.py)."""
import os as _o, sys as _s; _s.path.insert(0, _o.path.dirname(_o.path.abspath(__file__))); import _isolation; _isolation.activate()  # Phase 0: test isolation (must stay first)
import os
import sys
import hashlib
import shutil
import tempfile
import unittest
from unittest import mock

import nibabel as nib
import numpy as np
from scipy import ndimage as ndi

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
for p in (os.path.join(ROOT, "unified_engine"), os.path.join(ROOT, "app"), os.path.join(ROOT, "scripts")):
    if p not in sys.path: sys.path.insert(0, p)
from uengine.percival import meta as MT                               # noqa: E402
from uengine.percival.cnn import IN_SHAPE                             # noqa: E402


def rows(signal_on="extent", n_pat=24, seed=5, ext_missing=0):
    """candidates whose cSS signal is in ONE outline's patch only; the other outline's patch is noise"""
    rng = np.random.default_rng(seed); out = []
    for q in range(n_pat):
        for c in range(6):
            y = int(rng.random() < 0.4)
            core = rng.normal(0, 1, IN_SHAPE).astype(np.float32); ext = rng.normal(0, 1, IN_SHAPE).astype(np.float32)
            (ext if signal_on == "extent" else core)[0, 6:9, 4:8] -= 1.6 * y
            r = dict(study=f"S{q:02d}", cand_id=c + 1, patient=f"P{q:02d}", y=y, math=float(rng.normal(0.3 * y)),
                     char={k: float(rng.normal(0.2 * y)) for k in MT.CHAR}, maps=core, maps_ext=ext, test=False)
            if ext_missing and c < ext_missing: r["maps_ext"] = None
            out.append(r)
    return out


def oof(R, **kw):
    return MT.component_oof(R, k=5, seed=0, cnn_epochs=0, image_kinds=["pixel_logistic"], char_kinds=["logistic"], **kw)[1]["image"]


class TestOutlineRows(unittest.TestCase):
    def test_extent_rows_swap_only_candidates(self):
        R = rows()[:3] + [dict(study="S00", cand_id="missed_1", patient="P00", y=1, maps=np.zeros(IN_SHAPE, np.float32))]
        E = MT.outline_rows(R, "extent")
        for a, b in zip(R[:3], E[:3]): self.assertIs(b["maps"], a["maps_ext"])            # candidates: the extent patch
        self.assertIs(E[3]["maps"], R[3]["maps"])                                           # a missed-cSS mark keeps its own patch
        self.assertIs(MT.outline_rows(R, "core"), R)                                        # core: rows unchanged

    def test_components_store_and_load_the_outline(self):
        c = MT.Components("logistic", "pixel_logistic", image_outline="extent").fit(rows()[:60], cnn_epochs=0)
        d = c.to_json(); self.assertEqual(d["image_outline"], "extent")
        self.assertEqual(MT.Components.from_json(d).image_outline, "extent")
        d.pop("image_outline"); self.assertEqual(MT.Components.from_json(d).image_outline, "core")   # models before Stage 2 = core
        self.assertEqual(MT.Components(image_outline="nonsense").image_outline, "core")


class TestOutlineDecision(unittest.TestCase):
    def test_extent_is_used_when_it_is_better(self):
        oc = oof(rows("extent"))["outline"]
        self.assertEqual(oc["chosen"], "extent", oc); self.assertGreater(oc["auc_extent"], oc["auc_core"])
        self.assertIsNotNone(oc["paired_delta"]); self.assertGreater(oc["compared_on"], 100)

    def test_core_is_kept_when_the_extent_is_measurably_worse(self):
        oc = oof(rows("core"))["outline"]
        self.assertEqual(oc["chosen"], "core", oc); self.assertIn("measurably worse", oc["decision"])
        self.assertGreater(oc["paired_delta"], oc["paired_se"])

    def test_too_few_extent_patches_keeps_the_core(self):
        R = rows("extent", n_pat=6, ext_missing=5)                                          # 6 extent patches only
        oc = oof(R)["outline"]; self.assertEqual(oc["chosen"], "core"); self.assertIn(">= 20", oc["decision"])

    def test_switch_off_keeps_the_core(self):
        oc = oof(rows("extent"), compare_outline=False)["outline"]; self.assertEqual(oc["chosen"], "core")


class TestTrainCycle(unittest.TestCase):
    def test_model_records_and_scores_with_the_chosen_outline(self):
        R = rows("extent")
        for r in R[-24:]: r["test"] = True
        m = MT.train_cycle(R, "v970", cnn_epochs=1, nested=False, frozen=dict(char="logistic", image="pixel_logistic"))
        self.assertEqual(m["components"]["image_outline"], "extent")
        self.assertEqual(m["component_config"]["LUMOS"]["outline"], "extent")
        self.assertEqual(m["intelligence"]["families"]["image"]["outline"]["chosen"], "extent")
        C = MT.Components.from_json(m["components"]); Z = C.predict(R[:10])
        R2 = [dict(r, maps_ext=None) for r in R[:10]]                                       # no extent patch -> no LUMOS value (never the core)
        self.assertTrue(np.isfinite(Z["image"]).all()); self.assertTrue(np.isnan(C.predict(R2)["image"]).all())


class TestExtentPatchesOnImages(unittest.TestCase):
    """the real extractor on a synthetic study: every candidate gets a full-extent patch (same frame / size as its core patch), the extent
    object is larger than the core, and the detector's core list is never changed"""
    @classmethod
    def setUpClass(cls):
        from uengine.imaging import synthetic_images as SI
        cls.B = tempfile.mkdtemp(prefix="s2_extent_"); SI.write_study(cls.B, "SYN01")
        cp = os.path.join(cls.B, "review", "SYN01_candidates.nii.gz"); C = nib.load(cp); lab = np.asarray(C.dataobj)
        dark = ndi.binary_dilation(lab > 0, iterations=2)                      # a detector-style dark map around each core
        os.makedirs(os.path.join(cls.B, "work"), exist_ok=True)
        nib.save(nib.Nifti1Image(dark.astype(np.uint8), C.affine), os.path.join(cls.B, "work", "SYN01_dark.nii.gz"))
        cls.sha = hashlib.sha256(open(cp, "rb").read()).hexdigest(); cls.lab = lab

    @classmethod
    def tearDownClass(cls): shutil.rmtree(cls.B, ignore_errors=True)

    def test_extent_patches(self):
        import percival_gui as PG
        from uengine.imaging import patches as PT
        with mock.patch.dict(PG.CTX, {"B": self.B, "label": lambda s: s}):
            E = PG._maps_ext("SYN01")
        ids = sorted(int(i) for i in np.unique(self.lab) if i > 0)
        self.assertEqual(sorted(E), ids)                                                # one extent patch per candidate
        for m in E.values(): self.assertEqual(np.asarray(m).shape, IN_SHAPE)
        X = np.asarray(nib.load(os.path.join(self.B, "review", "SYN01_candidates_extent.nii.gz")).dataobj)
        for i in ids: self.assertGreater(int((X == i).sum()), int((self.lab == i).sum()))      # the extent is larger than the core
        cp = os.path.join(self.B, "review", "SYN01_candidates.nii.gz")
        self.assertEqual(hashlib.sha256(open(cp, "rb").read()).hexdigest(), self.sha)     # the core list is never changed
        core = PT.extract_study(self.B, "SYN01")["patches"]
        from uengine.percival.cnn import patch_maps
        diff = [i for i in ids if not np.allclose(patch_maps(core[("candidates", i)]), E[i])]
        self.assertTrue(diff)                                                           # the extent patch is not the core patch


if __name__ == "__main__":
    unittest.main()
