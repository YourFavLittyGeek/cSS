"""Stage 1 (retire redundant layers) - tests/run_isolated_suite.py only. Every retired item is retired reversibly and verifiably:
the legacy engines never touch the global legacy PENSIEVE or the external Vault by default;
the Shadow Lab trials never read labels; CORE uses real measurements (missing -> unavailable, no invented defaults); the legacy PENSIEVE
routes and the in-app uScore freeze / score-all are retired; frozen app bundles are gone from the tree; the register lists every item."""
import os as _o, sys as _s; _s.path.insert(0, _o.path.dirname(_o.path.abspath(__file__))); import _isolation; _isolation.activate()  # Phase 0: test isolation (must stay first)
import os
import subprocess
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
for p in (os.path.join(ROOT, "scripts"), os.path.join(ROOT, "app"), os.path.join(ROOT, "unified_engine"), ROOT):
    if p not in sys.path: sys.path.insert(0, p)


class _NoGlobal:
    """patch uengine.pensieve.get_pensieve / uengine.vault.get_vault so that any default use fails the test"""
    def __enter__(self):
        import uengine.pensieve as PE, uengine.vault as VA
        self.mods = [(PE, "get_pensieve", PE.get_pensieve), (VA, "get_vault", VA.get_vault)]
        def boom(*a, **k): raise AssertionError("global legacy PENSIEVE / external Vault used by a retired default path")
        for m, n, _ in self.mods: setattr(m, n, boom)
        for mod in ("uengine.albus", "uengine.nox", "uengine.lumos", "uengine.governance"):
            M = sys.modules.get(mod)
            if M is not None:
                for n in ("get_pensieve", "get_vault"):
                    if hasattr(M, n): self.mods.append((M, n, getattr(M, n))); setattr(M, n, boom)
        return self

    def __exit__(self, *a):
        for m, n, f in self.mods: setattr(m, n, f)


class TestRetiredLayers(unittest.TestCase):
    def test_frozen_bundles_removed_and_register_complete(self):
        tracked = subprocess.run(["git", "ls-files", "app/mac", "docs/gui_v514"], cwd=ROOT, capture_output=True, text=True).stdout.splitlines()
        if tracked:                                                          # source checkout (a release zip has no .git)
            self.assertFalse([f for f in tracked if "cSS Pipeline.app/" in f or "/dist/" in f])
        self.assertIn("OBSOLETE", open(os.path.join(ROOT, "app", "mac", "START_HERE.txt")).read())
        from uengine.legacy_guard import RETIRED
        self.assertEqual(len(RETIRED), 7)
        reg = os.path.join(os.path.dirname(ROOT), "docs", "engineering", "DEPRECATIONS.md")
        if os.path.exists(reg):
            rows = [l for l in open(reg) if l.startswith("| ") and l[2:3].isdigit()]
            self.assertEqual(len(rows), 7)



class TestLegacyEnginesRemoved(unittest.TestCase):
    """2026-12-12 (user request): the legacy ALBUS / NOX / LUMOS engines (uengine/albus.py, nox.py, lumos.py) are removed"""
    def test_modules_are_gone(self):
        import importlib
        for mod in ("uengine.albus", "uengine.nox", "uengine.lumos"):
            with self.assertRaises(ImportError): importlib.import_module(mod)


class TestOldPartsRemoved(unittest.TestCase):
    """2026-12-12 (user request): the uScore scorer, the old label tools and the retired prototypes are removed"""
    def test_modules_and_screens_are_gone(self):
        import importlib
        for mod in ("uengine.governance", "uengine.shadow", "uengine.unified_fusion", "uengine.experiment", "uengine.ablation",
                    "uengine.train_demo", "uengine.registry", "uengine.auc_investigation", "uengine.prototype",
                    "uengine.imaging.image_infer", "uengine.imaging.image_model", "uengine.imaging.train_image_model",
                    "unified_gui", "shadow_engine_gui", "image_ml_gui", "training_gui", "gui_protocol"):
            with self.assertRaises(ImportError): importlib.import_module(mod)
        for f in ("scripts/train_ranker.py", "scripts/classify_surface_patches.py", "scripts/evaluate.py", "scripts/label_guard.py",
                  "unified_score/run_unified.py", "unified_score/uscore/model.py", "unified_engine/run_engine.py"):
            self.assertFalse(os.path.exists(os.path.join(ROOT, f)), f)
        app = open(os.path.join(ROOT, "app", "css_app.py")).read()
        for t in ('"/api/u/"', '"/api/se/"', '"/api/im/"', '"/api/train/"'): self.assertNotIn(t, app)


class TestCoreRemoved(unittest.TestCase):
    """2026-11-28 (user request): the CORE fixed-weight baseline and the Shadow Lab demonstration built on it are removed - module,
    app wiring, API routes, setting and screen text"""
    def test_removed_everywhere(self):
        import importlib
        for mod in ("uengine.percival_core", "uengine.shadow_lab"):
            with self.assertRaises(ImportError): importlib.import_module(mod)
        import percival_gui as PG
        for name in ("experimental_core_enabled", "_core_engines", "_core_assess", "score_study_unified", "shadow_lab_state", "shadow_run_trial"):
            self.assertFalse(hasattr(PG, name), name)
        app = open(os.path.join(ROOT, "app", "css_app.py")).read(); js = open(os.path.join(ROOT, "app", "percival_view.js")).read()
        for t in ('op == "score_unified"', 'op == "shadow_lab"', 'op == "shadow_run"', 'setdefault("experimental_core"'): self.assertNotIn(t, app)
        self.assertNotIn("CORE fixed-weight", js); self.assertNotIn("shd-run", js)
        from uengine.percival import architecture as AR
        self.assertNotIn("CORE", AR.NAMES)

    def test_other_legacy_routes_still_retired(self):
        import css_app; css_app.pg_init()
        self.assertTrue(css_app.pg_get("pensieve", {})["retired"])
        self.assertTrue(css_app.pg_get("pensieve_query", dict(component="albus"))["retired"])

if __name__ == "__main__":
    unittest.main()
