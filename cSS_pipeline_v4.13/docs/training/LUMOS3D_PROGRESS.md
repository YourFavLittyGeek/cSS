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
| 2. `lumos3d` package + owner review fixes | done | pending | `trace.py` (added-only vein stop), `inputs.py` (10mm local cortex z, mid-sagittal mirror ribbon, study precomp), `models.py`, `selection.py` |
| 3. Phantom unit tests (`tests/test_lumos3d_core.py`) | done | pending | 4x cSS vs vein stop, curved unfold straight along u, held-out shuffled control, selection floor |
| 4. Part A1: Measure extent gap | done | pending | 71 lesions / 27 studies: median Dice 0.354, vol ratio 0.215; 92.1% missed vox z<-1.5, 99.8% in zone, 88.5% 26-conn dark zone |
| 5. Part A2: Evaluate `lumos3d/trace.py` on clones | in_progress | - | |
| 6. Part A3: Paired NOX vs NOX-with-trace | pending | - | |
| 7. Part A4: Owner-visible pictures (20 lesions) | pending | - | |
| 8. Part B1-B4: Caches, training, paired NOX + LUMOS-3D | pending | - | |
| 9. Part B5: Controls (shuffled, ablations, shortcut, occlusion, seg Dice) | pending | - | |
| 10. Part B6: Creative arms (if time/CPU permits) | pending | - | |
| 11. Full isolated test suite & `LUMOS3D_REPORT.md` | pending | - | |
