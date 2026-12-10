# LUMOS-3D & Full Lesion Extent Progress

- **Branch:** `claude/lumos-fix`
- **Base commit:** `48f0707` (via `ad3a96f`)
- **Worktree:** `~/Projects/cSS-lumos-fix/cSS_pipeline_v4.13`
- **Clone work folder:** `~/PERCIVAL_LUMOS/`
- **Source project (READ-ONLY):** `~/Percival_project`

| Item | Status | Commit | Notes |
|---|---|---|---|
| 0. Setup worktree, branch, progress file, `lumos3d` env | done | `4bd38ec` | Python 3.11, torch 2.15.0 (MPS available), separate `lumos3d` env |
| 1. Inspect existing pipeline & audit tools | done | - | `final_l.py`, `lumos_depth.py`, `surface_aligned_patch.py`, `css_shape.py`, `validation.py`, `meta.py` |
| 2. `lumos3d` package + owner review fixes | done | `237918c` | `trace.py` (added-only vein stop), `inputs.py` (10mm local cortex z, mid-sagittal mirror ribbon, study precomp), `models.py`, `selection.py` |
| 3. Phantom unit tests (`tests/test_lumos3d_core.py`) | done | `237918c` | 7/7 passed in `lumos3d` env; 5/5 (+2 torch-skipped) in `css` env |
| 4. Part A1: Measure extent gap | done | `237918c` | 71 lesions / 27 studies: median Dice 0.354, vol ratio 0.215; 92.1% missed vox z<-1.5, 99.8% in zone, 88.5% 26-conn dark zone |
| 5. Part A2: Evaluate `lumos3d/trace.py` on clones | done | `7d72a95` | Best (`zone`, `z<-2.0`, `10mm`): held-out Dice 0.366 -> 0.444; vein stop 29.6% not-cSS vs 16.9% cSS |
| 6. Part A3: Paired NOX vs NOX-with-trace | done | `df6b5d7` | 1,761 cand / 106 pts: NOX 0.9045 vs NOX+trace 0.8983, delta -0.0062 [-0.0169, +0.0025] (no gain) |
| 7. Part A4: Owner-visible pictures (20 lesions) | done | - | 20 3-plane PNGs saved in `~/PERCIVAL_LUMOS/gallery_a4/` (local, not committed) |
| 8. Part B1: Ribbon & 3-D cube tensor caches | done | - | 116 exams cached in 1951.3s (~16.8s/exam avg) as float16 `.npy` in `~/PERCIVAL_LUMOS/state/tensors/` (deleted after eval) |
| 9. Part B2-B5: Training, paired NOX+LUMOS-3D, controls | done | `556f3bc` | `3d_ribbon` 0.7988 (+0.0037), `25d` 0.8202 (+0.0029), `nomask` 0.7749, `img_only` 0.7743, `anat_mask` 0.7701, `shuffled` 0.52 |
| 10. Part B5 extra: Occlusion maps & within-thickness shortcut | done | pending | 20 occlusion PNGs in `~/PERCIVAL_LUMOS/gallery_b5/`; overall AUC 0.8709, within-thickness 0.814-0.846 |
| 11. Part B6: Creative arms | skipped | - | Dropped per Section 4 time rule (CPU budget) |
| 12. Full isolated test suite & `LUMOS3D_REPORT.md` | done | pending | `run_isolated_suite.py`: 1,008 run, 0 fingerprint changes, 2 pre-existing fails (`test_final_cohorts`, `test_pensieve_move`); report complete |
