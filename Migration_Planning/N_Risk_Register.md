# N. Technical and Scientific Risk Register

| # | Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|---|
| S1 | Different FreeSurfer/SynthSeg build or OS changes the segmentations, which changes the candidates and orphans existing calls (calls re-attach by core volume) | High | Critical | Pin FreeSurfer 8.2.0 in the worker image; migrate the existing processed outputs instead of regenerating; a new processing version only with an equivalence study |
| S2 | Patient leakage across datasets as several researchers build cohorts | Medium | Critical | `sealed_patients` table, a leakage checker on every version, a milestone counter |
| S3 | Expert labels lost or merged in migration (precedent: missed marks never saved before `01e95bc`) | Medium | Critical | Row-count reconciliation per reviewer and study; append-only annotations; originals kept |
| S4 | Science changed "to make Windows work" | Medium | High | Frozen `detect_css.py` and `uengine/percival/*`; bitwise/tolerance gates |
| S5 | Model metrics are unreliable (n = 14 patient-level, v002 slope 2.31) and get mistaken for progress | High | High | Keep the "informative" flag and the acceptance rules; per-cohort test metrics |
| T1 | The share is not approved for PHI | Medium | Blocking | Early IT/IRB engagement; a de-identified vault variant |
| T2 | No Linux worker infrastructure available | Medium | Blocking | WSL2 single-user fallback; HPC option |
| T3 | Monolithic `css_app.py` / `percival_gui.py` is hard to split | High | Medium | Adapter layer first, extract gradually |
| T4 | SMB latency or locking hurts the viewer | Medium | Medium | Local content-addressed cache, prefetch (the baseline already preloads the next study) |
| T5 | Windows file locks (AV) break atomic renames | Medium | Medium | Retry with backoff; publish through a service account on the server |
| T6 | Known baseline bugs carried over (`_dil` NameError, shared `.tmp` race, `check_app_image_ml` failure) | Certain | Medium | Fix in the experimental branch with tests, and report back for the stable branch |
| T7 | Identity key escrow is lost when leaving the macOS Keychain | Low | High | Recovery key escrow procedure before the identity migration |
| G1 | Governance timelines delay the pilot | High | Medium | Run the synthetic-only phases in parallel |
| G2 | Accidental write to production from experimental code | Low | Critical | Separate env vars, ports and config; test guard refuses production DSNs and paths |
