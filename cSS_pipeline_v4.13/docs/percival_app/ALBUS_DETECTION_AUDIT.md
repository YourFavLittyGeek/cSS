# ALBUS detection, segmentation and extent audit (2026-12-02)

Builds on SEGMENTATION_GEOMETRY_AUDIT.md (not repeated). [REAL] = real MRI from the user's project, read only, study codes only;
[SYN] = synthetic phantom. Scratch scripts and raw numbers: the session scratchpad `albus_audit/` and `ext11/`.

## Findings
| # | Where | Finding | Evidence | Type | Action |
|---|---|---|---|---|---|
| 1 | detect_css.py:386-393 | Ridge filter (Sato) on axial slices only: a band parallel to the slices (vertex, superior convexity) gets no ridge response and no core | [SYN] tilted sheet 0.5x0.5x2 mm: ridge pass 1.00 at 90-45 deg, 0.86 at 30, 0 at <= 15 deg; 3 mm slices: 0 at 30 deg. [REAL] ridge-pass share of dark zone voxels 0.49 -> 0.14 as the cortex turns parallel to the slices (region confound possible) | method limitation | **detector: not changed** (needs approval + real regression) |
| 2 | detect_css.py:391-393 | Ridge threshold = study-wide 85th / 80th percentile of a raw-intensity Sato response (linear in contrast): a second, scan-relative darkness test | [SYN] Sato peak 6.5 / 12.9 / 25.9 at contrast 15 / 30 / 60 | method limitation | detector: not changed |
| 3 | detect_css.py:393, 409-418 | Core = z < -2 AND top-20 % ridge -> thin, fragmented line; everything downstream inherits its gaps | [REAL] core Dice 0.23 vs outlines; [SYN] dome on 3 mm slices -> 9 pieces | method limitation | detector: not changed |
| 4 | refine.py (1.0):62 | thickness_mm = 2 x median edge distance over ALL voxels, voxel-quantised | [SYN] 0.5-2 mm slabs all 1.0 mm; [REAL] 532/1,033 read exactly 1.72 mm | **bug** | **fixed in 1.1** (2V/A) |
| 5 | refine.py (1.0):64 | cap_frac = share of voxels > 5 mm - max(voxel): rises with slice thickness | [SYN] same geometry 0.15 / 0.29 / 0.53 / 0.76 by voxel size; [REAL] median 0.14 / 0.20 / 0.45 by slice | **bug** | **fixed in 1.1** (boundary stopped by the limit) |
| 6 | refine.py (1.0):40 | Extent grows into objects the detector EXCLUDED | [REAL] enters an excluded object in 34 % of cSS-called candidates | weakness | **fixed in 1.1** (excluded objects = barriers) |
| 7 | refine.py (1.0):38-51 | Straight-line-nearest core, then disconnected voxels dropped: voxels reachable only from A but nearer B belong to nobody | [SYN] 300/1,500 band voxels lost | **bug** | **fixed in 1.1** (reach order, own-core limit) |
| 8 | refine.py (1.0):61 | extent_mm without the end voxels (as detector bug B1) | [SYN] 2 slices at 3 mm read 3 mm | **bug** | **fixed in 1.1** (+1 voxel per axis) |
| 9 | detect_css.py:282 | Merge gap <= 4 mm: one missing 3 mm slice splits a line | code reading | tuning | detector: not changed |

Outside detection's reach (previous audit): reader-added voxels are 93 % outside the dark map and 65 % white-matter-labelled - the
z < -1.5 threshold and the search zone, not a growth rule.

## What changed: albus-extent/1.1 (uengine/imaging/refine.py)
Display / measurement only. The candidate list, ids, calls, the detector and the 0-4 score (score_css default) are unchanged; the
5 mm limit (GROW_MM) is unchanged. The 1.0 rule is kept verbatim as `refine_v10` (archived audit, comparisons).
- voxels go to the core whose growth reaches them first (watershed on the distance to the cores, 6-connected, inside the dark map);
- each extent is limited to 5 mm from its own core;
- the detector's excluded objects (review/ID_excluded.nii.gz, hashed into the record) are barriers;
- thickness_mm = 2 x volume / marching-cubes surface area (sheet thickness, continuous);
- cap_frac = share of the extent's boundary where growth was stopped by the limit (a dark, allowed neighbour beyond 5 mm);
- extent_mm counts the end voxels.
Old 1.0 extents are stale and are recomputed automatically when a study is opened in the reviewer or used by Percival (gather cache v11).
NOX 37 / Shadow records keep the version they were made with.

Tests: tests/test_extent_v11.py (7, phantoms: continuous thickness, cap share independent of slice thickness at 0.5 iso / 0.9x1.2 /
0.5x2 / 0.9x3 mm, reach assignment, barriers, length, run/current). Existing extent / outline / grading tests pass.

## Real-data comparison 1.0 vs 1.1 (read only, in memory; 82 studies, 1,431 called candidates)
| | 1.0 | 1.1 |
|---|---|---|
| extent enters an excluded object: cSS / Vessel / Normal / Artifact | 27 / 35 / 20 / 28 % | 0 / 0 / 0 / 0 % |
| extent volume, cSS-called (ratio 1.1 / 1.0) p10 / p50 / p90 | - | 0.91 / 1.00 / 1.01 (66 % identical) |
| cap_frac median by slice <= 1.3 / <= 2.1 / > 2.1 mm | 0.15 / 0.19 / 0.48 | 0.06 / 0.07 / 0.10 |
| leak warning (cap_frac > 0.2) by slice | 42 / 46 / 81 % | 6 / 9 / 29 % |
| thickness: distinct values / share of the 3 commonest | 26 / 85 % | 186 / 5 % |
| thickness, cSS-called median | 1.72 mm (= 2 x 0.86 mm voxel) | 1.32 mm |
| runtime per study (median) | 0.25 s | 0.07 s |
The leak warning still rises with slice thickness (thick slices really do reach the limit more often in-plane); it no longer reflects
the measurement artefact. Found and fixed during this check: skimage's watershed mis-read Fortran-ordered NIfTI arrays mixed with
C-ordered ones (growth collapsed to the core); all inputs are made C-contiguous and a test covers it.

## Not changed, and why (detector findings 1-3, 9)
They change which candidates exist. The accepted pipeline requires, before any change: phantom suite, P006 check_known 6/6, P010 /
P011 counts and stress test, reader-called cSS still shown (v53_compare), and the user's approval. The orientation-fair generation path
already exists opt-in (css_sheet3d plate filter / SEEDS3D); the recommended experiment is a per-plane (axial + coronal + sagittal)
ridge on the z map, seeds = union with today's axial seeds, measured on the tilt / dome phantoms (core share >= 0.8 at every tilt) and
then on real data as above. The research 3-D tracker does not fix finding 1: it seeds from the same ridge core.

## Experiment 2026-12-02: orientation-fair ridge for finding 1 (NOT adopted; production unchanged)
What was tried: scripts/css_ridge3p.py adds the same 2-D dark-ridge test in the coronal and sagittal planes (mm-scaled Hessian, own
85th / 80th percentile per plane over the search shell), used only where the pial surface lies within 45 deg of the axial plane.
Production is untouched: detect_css.py stays byte-identical to the pinned DETECTOR_SHA256 (the Unified engine, trained models and the
redetect wrapper check it). The experiment runs through scripts/detect_css_ridge3p.py, which refuses to run on any other detector
version, patches it in memory (each anchor must match once), marks the manifest (switches CSS_RIDGE3P = 1, parameters ridge3p) and writes
work/ID_ridge3p_new.nii.gz. Run it on copies only.

Phantoms [SYN] (tests/test_ridge3p.py, tests/check_v53.py 1e2): a dark band tilted 0-45 deg from the slices passes the axial ridge
< 0.3 at 0 deg and >= 0.9 with the new pass at every tilt (0.5x0.5x2 and 0.9x0.9x3 mm); v53 phantom: true lesions 6 -> 6, shown 4 -> 4,
every production object voxel-identical.

Real data [REAL] (copies of 56 studies, live switches CSS_V53 / CSS_ZONE2 / CSS_CONF; Study-033 excluded: the registration gate stops it
in both arms). The A arm reproduces the live candidate lists exactly (969 = 969 shown).
1. v1.0 (ridge union for all objects) - rejected: flat-surface ridge voxels on the tentorium / inner skull joined reader-called cSS into
   12,000-42,000 mm3 objects that E1 / E15 then excluded (3 of 19 reader-called cSS lost in the first 9 studies).
2. v1.1 with a fixed 6 mm buffer around production objects - rejected: still merged across 6.04 mm on 0.9x0.9x3 mm voxels (near-masks
   touch across a voxel diagonal); cSS 92 -> 91 shown, Vessel 254 -> 246, Microbleed 46 -> 43, Artifact 228 -> 226.
3. v1.1, buffer = max(merge gap, second-pass gap) + voxel diagonal + 0.5 mm (final):
   | reader call | n | shown A | shown B |
   |---|---|---|---|
   | cSS | 92 | 92 | 92 |
   | Vessel | 259 | 259 | 259 |
   | Normal | 342 | 342 | 342 |
   | Artifact | 228 | 228 | 228 |
   | Microbleed | 46 | 46 | 46 |
   Nothing lost. 9 new shown objects in 56 studies (969 -> 978; per study 15.1 / 35.4 / 6.4 -> 15.1 / 35.5 / 6.7 by slice <= 1.3 /
   <= 2.1 / > 2.1 mm). Missed reader marks: 71, covered 23 in both arms, newly covered by a new object 0.

Conclusion: safe, but no measured benefit on these studies. The marks readers placed that the detector misses are not explained by
flat-lying bands, so finding 1 is not the cause of today's misses here. Not adopted. Still required before any adoption: P006
check_known 6/6 (P006 is not on this machine), P010 / P011 counts, and the user's approval. The 9 new objects are unread; a reader
would have to call them before any claim of found lesions.
