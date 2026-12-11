# 13 — Claim and equation source traceability

Paths are relative to `cSS_pipeline_v4.13/`. Line numbers are approximate as of commit fec77fd.

Status:
- **X**: exact transcription of the code;
- **E**: equivalent up to discretisation or monotone scaling;
- **T**: textbook theory, *not* the implementation, given for explanation only.

## Equations (main-text numbering of 09)

| Eq. | Content | File / function | Parameters | Status |
|---|---|---|---|---|
| 1–3 | signal decay, dipole field, blooming | — | — | T |
| 4 | robust scale | scripts/detect_css.py, normalisation block (~326–348) | 1.4826, +1e−6 | X |
| 5 | d_p, n | detect_css.py geometry block | G 1 mm, 1e−6 | X |
| 6–7 | Hessian, τ, α | detect_css.py 3-D Hessian (~548–575) | σ 0.8, 1.6 mm | X (per-mm derivatives) |
| 8 | penalised weighted logistic | ml_component.py PenalizedLogistic / irls; percival/learners.py fit_tabular | LAMBDAS logspace(−2, 3, 9) | X |
| 9–10 | local reference, two-pass z | detect_css.py ~326–348 | σ 10 mm, 0.05, −2 | X |
| 11 | zone | detect_css.py zone block | −3.5, 4, rim 3, ZONE_WM 4 | X |
| 12 | Sato | detect_css.py ~417 (skimage.filters.sato) | σ 0.6/1.2/1.8 mm | E |
| 13–14 | thresholds, hysteresis | detect_css.py ridge/hysteresis | 85, 80, −2.5, −2.0 | X |
| 15 | score_v4 | detect_css.py score_v4 (~1071) | 0.25, 0.5, 1.5, penalties | X |
| 16–17 | NOX examples | detect_css.py measures; scripts/css_features.py | v/√12 | X |
| 18 | parameter count | percival/cnn.py SmallCNN.__init__ | f1 8, f2 16 | X |
| 19 | ΔAUROC | LUMOS L6 report | — | X (as reported) |
| 20 | ALBUS recalibration | ml_component.py MathRecalibration (:154) | eps 0.05, SLOPE_MIN 1e−3 (:135) | X |
| 21 | stack_reg | percival/meta.py meta_inputs (:619), Meta (:668) | — | X |
| 22 | fold-intercept calibration | percival/validation.py calibrate, `_newton_fold_slope` (:121) | λ 1 | X |
| 23 | display | percival/meta.py (:1190, :1221) | 100 | X |
| 24 | thresholds | percival/meta.py thresholds (:742) | 0.95, 0.90 | X |
| 25 | growth | unified_engine/uengine/imaging/refine.py `_grow` | 5 mm | X |
| 26 | t, extent, surface % | refine.py; scripts/score_css.py | 1.5 mm, (Πv)^{2/3} | X |
| 27 | grading | scripts/score_css.py | 4 mm, 3 vox, 15 %, 20 mm³, 10 mm | X |
| 28 | IPW sensitivity | free-read report | weights 1/2.5/3.1 | X (as reported) |
| 29 | sensitivity decomposition | — | — | T (conceptual) |

## Claims

| Claim | Evidence | Strength |
|---|---|---|
| NOX AUROC 0.910, frozen-v1 0.911, ALBUS 0.707 | BENCH_STEP_A report | development CV |
| Lesion/hemisphere/patient sensitivity 0.47/0.84/0.87 | free-read report (R2, 55 exams) | single reader |
| 65/88 never generated | missed-mark analysis | single reader, 36 exams pre-fix |
| LUMOS Δ +0.005 | L6 report | development CV |
| Shortcut AUC 0.45 | BENCH_STEP_A | development CV |
| Dice 0.91 / 0.35 | outline analysis (71 outlines) | single reader |
| TAL results | TAL branch reports Rev0–3 | **synthetic only** |
| LUMOS off in production | meta.py RECIPES frozen-v1 `image_kinds=[]` | code |
| Soft-rule production configuration | app/css_app.py:103–126 | code |
