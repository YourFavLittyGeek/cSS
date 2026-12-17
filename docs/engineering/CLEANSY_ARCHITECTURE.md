# Cleansy - architecture as it is

Package root `cSS_pipeline_v4.13/`. Four Python roots are put on `sys.path` by the app and the tests:
`app/`, `scripts/`, `unified_engine/` (package `uengine`), `unified_score/` (package `uscore`).

```
app/css_app.py  (HTTP API + page, entry point)
 ├─ app/percival_gui.py  ── uengine.percival.* (meta, split, lockbox, eligibility, datasets, lumos3d)
 ├─ app/import_wizard.py, processing_manager.py ── scripts/run_css.sh -> scripts/detect_css.py (ALBUS)
 ├─ app/pensieve_move.py, identity.py ── uengine.pensieve, vault, transfer.*, storage.*
 └─ scripts/review_web.py (reviewer, separate server)
uengine.math_component / provenance  ── read scripts/detect_css.py as pinned text (no import)
uengine.percival.registry_measurements ── uscore.features (x1/x2/x5 definitions)
```

| Component | Responsibility | Main code | Depends on |
|---|---|---|---|
| ALBUS | candidate generation, rules E1-E30, `score_v4` | `scripts/detect_css.py`, `albus_rules.py`, `albus_measure.py` | numpy/scipy/nibabel/skimage, FreeSurfer outputs |
| NOX | measured candidate characteristics, validated, no labels | `uengine/characteristics_component.py`, `scripts/css_features.py`, `css_shape.py`, `percival/nox_extent_validation.py` | ALBUS outputs |
| LUMOS | image-appearance models (currently OFF in the frozen recipe) | `percival/lumos_depth.py`, `cnn.py`, `lumos3d/` | NOX rows, image patches |
| PERCIVAL | meta-model, calibration, patient split, nested CV, lockbox, eligibility | `percival/meta.py`, `split.py`, `nested.py`, `lockbox*.py`, `eligibility.py`, `validation.py` | ALBUS, NOX, LUMOS outputs; expert labels |
| PENSIEVE | history, provenance, study archive | `uengine/pensieve.py`, `pensieve_index.py`, `provenance.py`, `event_log.py`, `app/pensieve_move.py` | vault, transfer |
| SHADOW | governed experiments, kept apart from production | `uengine/shadow_governed.py`, guard `legacy_guard.py` | Pensieve |

Dependency direction: app -> uengine -> (scripts as text or subprocess, uscore). No import from `uengine` into `app`
was found. Differences from the target architecture in the cleansy prompt: ALBUS lives in `scripts/` (installed into
the user's project folder) rather than in the engine package; the GUI module `percival_gui.py` holds orchestration
of training (not formulas). Neither was changed.
