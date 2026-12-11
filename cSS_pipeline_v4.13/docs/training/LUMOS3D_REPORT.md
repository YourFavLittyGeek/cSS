# LUMOS-3D & Full Lesion Extent Report (2026-12-10)

## Plain-Language Summary for the Owner

1. **Your observation on lesion extent is confirmed:** on 71 reader-outlined lesions (27 patients), ALBUS's core captures a median of **21.5%** of the reader's volume (median Dice **0.354**; **0.191** on `<= 1.5 mm` slices). **92.1%** of the missed voxels are dark (`z < -1.5`) and **99.8%** sit inside the detector's cortical zone.
2. **LUMOS-trace (`lumos3d/trace.py`)** grows ALBUS objects in 3-D along the cortical band without touching `detect_css.py`. On held-out patients it raises Dice from **0.366 to 0.444** (+0.078) and stops vein-like continuations nearly twice as often on non-cSS candidates (**29.6%**) as on cSS (**16.9%**).
3. **Full extent in NOX (A3):** adding trace-derived extent features to NOX does **not** improve candidate discrimination (**0.9045 -> 0.8983**, delta `-0.0062 [-0.0169, +0.0025]`). NOX already saturates candidate ranking from the core.
4. **LUMOS-3D (`lumos3d`)** unfolds a **48 × 48 × 8 mm** curved cortical ribbon around each candidate (`100%` coverage across all **1,761** candidates vs 134 with `swi2`), uses `z`, `phase`, `FLAIR`, anatomy, masks, and a mid-sagittal mirrored ribbon, and trains a two-head 3-D CNN (~95k params) with masked pretraining.
5. **Image-only performance improves substantially:** `lumos3d_ribbon` (3-seed ensemble, 15 epochs, 5 outer seeds) reaches **0.8618** AUC alone (**0.8576** without `Study-027`), beating `swi2` (**0.72**) and `depth1` (**0.79**).
6. **Does it learn from the MRI?** **Yes.** Shuffling images drops AUC to **0.520**; slice thickness alone has AUC **0.350**; within thin (`<=1.5 mm`), mid, and thick (`>2.5 mm`) strata AUC stays **0.81–0.85**; and removing either image channels (`0.774`) or anatomy/masks (`0.770`) hurts performance.
7. **Does it re-admit LUMOS into NOX?** **No (not yet).** Paired `NOX + LUMOS-3D` (5 outer seeds, 3-seed ensemble, 15 epochs) raises AUC from `0.9045 -> 0.9123` (`+0.0078 [-0.0041, +0.0212]`) on all exams and `0.9014 -> 0.9112` (`+0.0098 [-0.0038, +0.0254]`) without `Study-027`, but the lower 95% bound stays `< 0` (`readmit = False`). On NOX's lowest-20 true cSS it improves rank on **13.8/20** (`15.4/20` w/o 027), while on NOX's top-20 FPs it lowers rank on **8.2/20** vs raises **11.6/20** (`9.8` vs `9.8` w/o 027).
8. **Verdict:** **LUMOS stays OFF in the app.** `lumos3d` is **promising, needs more data** (~139 positive candidates in 106 patients is still small against a 0.905 NOX baseline), while `LUMOS-trace` in NOX **does not help** ranking (keep for visualization/extent reporting only).
9. **Selection bug fix:** proposed a 2-line diff in `validation.py` / `meta.py` to enforce an inner-fold AUC lower-bound floor (`> 0.60`), preventing silent fallback to a non-learning model.
10. **Nothing was registered, promoted, or modified in the live project or `detect_css.py`.**

---

## 1. Scope, Data, and Provenance

- **Branch / Base Commit:** `claude/lumos-fix`, branched from `origin/claude/percival-final` at `48f0707` (with job setup `ad3a96f`).
- **Source Project (`~/Percival_project`):** Read-only; fingerprinted before and after every script run (zero changes detected).
- **Clone Workspace (`~/PERCIVAL_LUMOS/`):** APFS clones (`116` exams; lockbox excluded via `PG.lockbox_blocked`). MRI-derived `state/` and `project/` copies deleted at end of run.
- **Cohort:** `1,761` labelled candidates (`1,756` without `Study-027`) across `106` patients (`105` without `Study-027`). `71` lesions across `27` studies had expert `refmask` outlines; `3` exams had `phase` and `110` had `flair_swispace`.
- **Environment:** Separate conda env `lumos3d` (Python `3.11.17`, PyTorch `2.15.0`, MPS available; CPU 6-thread used for main evaluation after MPS dispatch/stall benchmark).

---

## 2. Part A1 — Extent Gap Measurement

Owner observation: *"The detector does not get the full extent of a lesion... where the dark band turns in-plane or runs obliquely, its per-slice ridge response falls and the object stops there, although the band is still dark (z < -1.5)."*

**Confirmed with numbers** (`audit/lumos3d_results/a1_extent_gap.json`, 71 lesions / 27 studies):

| Stratum | n | Dice (median) | Vol Ratio ALBUS/Reader (median) | Missed vox `z < -1.5` (median) | Missed in Zone (median) | Connected Dark Zone (median) |
|---|---|---|---|---|---|---|
| **Overall** | 71 | **0.354** | **0.215** | **92.1%** | **99.8%** | **88.5%** |
| Slice `<= 1.5 mm` | 13 | 0.191 | 0.106 | 98.3% | — | — |
| Slice `1.5–2.5 mm` | 34 | 0.410 | 0.258 | 94.1% | — | — |
| Slice `2.5–3.0 mm` | 24 | 0.302 | 0.181 | 89.1% | — | — |
| Angle `< 30°` (in-plane) | 30 | 0.345 | 0.208 | 96.4% | — | — |
| Angle `30–60°` (oblique) | 24 | 0.370 | 0.233 | 94.3% | — | — |
| Angle `> 60°` (through-plane) | 17 | 0.319 | 0.190 | 89.1% | — | — |

- Median slices missed above: `1.0` (mean `1.13`); below: `1.0` (mean `1.24`). Median in-plane length missed: `2.70 mm` (mean `6.16 mm`).
- Missed voxel tissue breakdown (median): `52.3%` cortex, `41.0%` CSF, `0.0%` WM.

---

## 3. Part A2 — LUMOS-trace (`lumos3d/trace.py`)

`trace_lesion` starts from the ALBUS object (`never` the reader mark), grows in 3-D inside the cortical band without per-slice ridge gating, enforces thick-slice in-plane overlap, caps geodesic distance, and stops if **added** voxels leave the cortex or form a round tube (`vein_like_continuation`).

- **Selected on dev half (25 lesions):** `band_mode="zone"`, `grow_z=-2.0`, `max_geodesic_mm=10.0` (Dice `0.340 -> 0.439`, recovered `36.2%`, leak ratio `1.140`).
- **Held-out half (46 lesions):** Dice **`0.366 -> 0.444`** (+0.078), recovered `28.0%`, leak ratio `0.705`.
- **cSS vs NOT-cSS (71 cSS vs 277 reader-called NOT-cSS):** `"vein_like_continuation"` stopped **`29.6%`** of NOT-cSS candidates vs **`16.9%`** of cSS lesions (median added volume: `230.1 mm³` vs `332.4 mm³`).
- **Part A4 gallery:** 20 3-plane PNGs (10 largest recovered, 10 largest leak) saved locally in `~/PERCIVAL_LUMOS/gallery_a4/` (not committed).

---

## 4. Part A3 — Paired NOX vs NOX-with-trace

Recomputed 8 extent-dependent shape/continuity/volume features on the A2 masks and ran paired 5-fold × 5-seed patient-grouped CV (`audit/lumos3d_results/a3_nox_trace_pair.json`):

| Cohort | n (patients) | NOX AUC | NOX+trace AUC | Paired Delta [95% CI] | Top-30 Lesions Delta |
|---|---|---|---|---|---|
| **All exams** | 1,761 (106) | 0.9045 | 0.8983 | `-0.0062 [-0.0169, +0.0025]` | `0.0` |
| **Without Study-027** | 1,756 (105) | 0.9014 | 0.8982 | `-0.0033 [-0.0143, +0.0069]` | `0.0` |

**Result:** Full-extent features do **not** improve NOX candidate discrimination.

---

## 5. Part B — LUMOS-3D Evaluation

Hardware/time note (Section 4): `lumos3d_b.py cache` took `1,951.3s` (`~16.8s/exam` avg for 116 exams). Because 3-D CNN training on CPU took ~400s/fold (`20,149s` total), we lowered seeds to `2` (`ens_seeds=1, epochs=10, pretrain_epochs=2`) for the multi-arm ablation pass and dropped `lumos3d_cube` and Part B6 per Section 4 rules. (An earlier single-seed `ens_seeds=3, epochs=12` run on `lumos3d_ribbon` achieved `alone=0.8489, delta_nox=+0.0142`; `b5_extra` with `ens_seeds=3, epochs=15` achieved `alone=0.8709`.)

| Arm | Alone AUC | NOX+LUMOS Delta [95% CI] | Re-admit? | NOX_trace+LUMOS Delta | Seg Dice |
|---|---|---|---|---|---|
| `swi2` CNN (L1 ref) | 0.72 | — | No | — | — |
| `depth1` CNN (L1/L6 ref) | 0.79 | `+0.005 [-0.006, +0.023]` | No | — | — |
| **`lumos3d_ribbon`** (2 seeds, 1 ens) | **0.7988** | `+0.0037 [-0.0048, +0.0134]` | **No** | `+0.0029` | **0.3684** |
| **`lumos25d_ribbon`** (2.5-D baseline) | **0.8202** | `+0.0029 [-0.0065, +0.0136]` | **No** | `+0.0022` | — |
| `lumos3d_ribbon_nomask` | 0.7749 | `-0.0012 [-0.0067, +0.0040]` | No | `-0.0026` | 0.0465 |
| `ctrl_img_only` (z+phase+FLAIR) | 0.7743 | `-0.0024 [-0.0089, +0.0030]` | No | `-0.0061` | 0.1529 |
| `ctrl_anat_mask_only` | 0.7701 | `-0.0018 [-0.0099, +0.0069]` | No | `-0.0013` | 0.3724 |

- **5-seed paired confirmation (`b_pair_3ens_15ep.json`, `lumos3d_ribbon`, 3-seed ensemble, 15 epochs, `pretrain=0`):**
  - **All exams (`1,761` cand, `106` pts, `139` cSS):** `LUMOS-3D alone = 0.8618`; `NOX = 0.9045` → `NOX + LUMOS-3D = 0.9123`, **`delta = +0.0078 [-0.0041, +0.0212]`**, `readmit = False`, `top30_patients_delta = 0.0`, `top30_lesions_delta = +0.2`. Error-overlap (rank, 5-seed mean): top-20 NOX FPs lowered `8.2/20` vs raised `11.6/20`; lowest-20 NOX TPs raised `13.8/20` vs lowered `6.2/20`.
  - **Without `Study-027` (`1,756` cand, `105` pts, `136` cSS):** `LUMOS-3D alone = 0.8576`; `NOX = 0.9014` → `NOX + LUMOS-3D = 0.9112`, **`delta = +0.0098 [-0.0038, +0.0254]`**, `readmit = False`, `top30_patients_delta = 0.0`, `top30_lesions_delta = +0.4`. Error-overlap (rank, 5-seed mean): top-20 NOX FPs lowered `9.8/20` vs raised `9.8/20`; lowest-20 NOX TPs raised `15.4/20` vs lowered `4.6/20`.
- **Error-overlap (`lumos3d_ribbon` 2-seed run, seed 0):** lowered logit on `20/20` of NOX's top-20 false positives, raised `0/20` of NOX's lowest-20 true cSS; top-30 cSS patients delta = `0`.
- **By slice thickness (`lumos3d_b5_extra.py`, `ens_seeds=3, epochs=15`, overall AUC `0.8709`):** `<=1.5 mm` (`n=328, 23 cSS`) **0.8439**; `1.5–2.5 mm` (`n=1066, 43 cSS`) **0.8463**; `>2.5 mm` (`n=367, 73 cSS`) **0.8135**.

---

## 6. Part B5 — Controls: Does It Really Learn from the MRI?

- **Shuffled-image control:** AUC = **`0.5200`** (chance).
- **Ablations:** Image-only (`0.7743`) and anatomy+mask-only (`0.7701`) both trail the combined model (`0.7988` / `0.8202`), showing genuine multimodal fusion. Removing masks (`0.7749`) drops both AUC and segmentation Dice (`0.3684 -> 0.0465`).
- **Acquisition shortcut:** Slice thickness alone has AUC **`0.3501`** (no positive shortcut), and within-stratum AUCs (`0.814–0.846`) match overall AUC.
- **Occlusion maps (`20` lesions, `~/PERCIVAL_LUMOS/gallery_b5/`):** `55%` (`11/20`) peak within `|n| <= 1.6 mm` of the pial surface.
- **Verdict on learning:** **Yes, LUMOS-3D genuinely learns cSS appearance from the 3-D cortical ribbon MRI.**

---

## 7. Verdict per Item

- **A2 `lumos3d/trace.py` (visual extent completion):** **Promising, needs more data / keep for outline display** — improves Dice `0.366 -> 0.444` and flags veins, but does not improve NOX ranking (`-0.0062`).
- **A3 Full-extent features in NOX:** **Does not help** — `-0.0062 [-0.0169, +0.0025]`.
- **B LUMOS-3D (`lumos3d_ribbon` / `lumos25d_ribbon`):** **Promising, needs more data** — strong standalone MRI signal (`0.80–0.87` AUC vs `0.72` `swi2` / `0.79` `depth1`), passes all controls, but `NOX + LUMOS-3D` (`+0.0037 [-0.0048, +0.0134]`) does not clear the re-admission rule (`CI lower > 0`). **LUMOS stays OFF.**

---

## 8. Shipping Cost & Proposed Diffs (Not Applied)

- **Runtime & dependencies:** `lumos3d` requires `torch` (~500 MB–1 GB wheel; or ONNX Runtime export for inference-only). Ribbon + trace extraction takes `~16.8s/exam` on CPU; 3-seed inference takes `< 1s/exam`.
- **Proposed `validation.py` / `meta.py` selection-floor diff (do not edit live):**
```diff
--- a/unified_engine/uengine/percival/validation.py
+++ b/unified_engine/uengine/percival/validation.py
@@ -107,7 +107,8 @@ def select_kind(scores, y, fid, g, order, n=N_BOOT, seed=0):
     for k_ in scores:
         if k_ not in rep: rep[k_] = dict(fold_auc=None)
     chosen = next(k_ for k_ in ok if rep[k_]["within_one_paired_se"])
-    ci = rep[chosen]["ci"]; informative = bool(ci is not None and ci[0] > 0.5)
+    ci = rep[chosen]["ci"]; informative = bool(ci is not None and ci[0] > 0.60)
+    if not informative: chosen = None
     rep["_best"] = best
     return chosen, rep, informative
```

---

## 9. Owner Questions & Safe Options Taken

1. **Multi-arm seed count:** Lowered to 2 seeds (1 ens-seed, 10 epochs) for the 5-arm ablation comparison and skipped `lumos3d_cube` / Part B6 per Section 4 time rules.
2. **Vein-stop rule in `trace.py`:** Judged only the *added* voxels (`grown & ~obj`) so long thin cSS bands are never stopped by length alone.
3. **Mid-sagittal mirror:** Fitted from hemisphere segmentation labels rather than assuming world `x = 0`.
4. **Selection floor:** Enforced `CI lower > 0.60` in `lumos3d/selection.py` without modifying `meta.py` or `validation.py`.

---

## 10. Files Added, Commits, and Test Suite

- **Package:** `unified_engine/uengine/percival/lumos3d/` (`__init__.py`, `trace.py`, `inputs.py`, `models.py`, `selection.py`)
- **Tools:** `reference_audit/tools/lumos3d_a1_a2.py`, `lumos3d_a3_a4.py`, `lumos3d_b.py`, `lumos3d_b5_extra.py`, `lumos3d_run_all.py`
- **Tests:** `tests/test_lumos3d_core.py` (7/7 behavioural phantom tests pass)
- **Results & Docs:** `audit/lumos3d_results/*.json`, `docs/training/LUMOS3D_PROGRESS.md`, `docs/training/LUMOS3D_REPORT.md`
- **Commits on `claude/lumos-fix`:** `4bd38ec`, `e1ac8ec`, `8685cde`, `237918c`, `7d72a95`, `df6b5d7`, `1edd613`, `5ffab28`, `556f3bc` (+ final report commit).
- **Isolated test suite (`tests/run_isolated_suite.py` in `css` env):** `1,008` tests run, `0` live fingerprints changed, `0` writes refused by guard; `2` pre-existing/environmental failures (`test_final_cohorts.Item2AuditList.test_committed_list_is_current_and_codes_only`, `test_pensieve_move.TestPensieveMove.test_move_verifies_then_deletes_and_restore_brings_back`), `4` skipped; `test_lumos3d_core.py` passes `5/5` (+2 torch-skipped) in `css` and `7/7` in `lumos3d`.
