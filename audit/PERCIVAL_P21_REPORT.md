# PERCIVAL P2.1: wider search zone and soft E1 with a hard core

Branch `claude/percival-p2.1` (from `claude/percival-p1`); production is `claude/phase0-safety` d631e66.
**Merged on the owner's "MERGE P2.1" (2026-12-08), outline option 1.**
All exams are development data. The free-read reference is a **single reader (R2)**.

## In plain language

1. **What changes, for newly processed exams only.** Two things, both owner decisions of 2026-12-07:
   - the detector also looks up to 4 mm into the white matter and deep grey labels next to the cortex search zone;
   - E1 (infratentorial) stays a hard delete only for objects with at least half of their own voxels on cerebellum or brainstem labels. All other E1 objects are shown, flagged, and never deleted.

   Existing lists are not touched or re-processed.
2. **More lesions shown, none lost.**
   - On the 54 free-read exams, 71 of 139 lesions are shown, against 52 with today's new defaults and 35 with production. The 19 newly shown lesions are 12 within the top 30 and 16 within the top 50.
   - On the 26 marked exams, 35 of 50 marked lesions are shown (25 before).
   - **No lesion that is shown today is lost.**
3. **The price** is about 10 more objects to look at per exam (median 10; about 3 of them in the top 30).
4. **Soft E1 lesions count in the 0–4 score** when the reader accepts them. Hard-core objects are still deleted and never score.
5. **With all new switches off, the detector and the score are byte-identical to production (d631e66)** on all 65 exams. The only difference is that the run record (manifest) now lists 5 more switches.
6. **Outlines (owner decision 2026-12-08: accepted, option 1).**
   - Production objects keep their status, but the wider zone changes the shape of some of them: 227 of 1,170 production objects get a slightly different core.
   - 18 production objects on 9 exams have an outline overlap (Dice) below 0.95, the lowest 0.65.
   - Soft E1 does not cause this; the zone does. See section 6 for the options.
7. **Study-020 is left out everywhere** (owner decision): a processing problem, described in section 1.

## 1. Exams

| Set | Exams |
|---|---|
| Free-read exams (Phase A), Study-020 excluded | 54 |
| Marked exams (reference set, `lesion_level_v1.json`) | 26 |
| In both sets | 15 |
| **Total checked** | **54 + 26 − 15 = 65** |

- **Study-020: excluded by owner decision, processing problem.** Its Phase A record is unchanged.
  - **What failed:** its SWI series is 1072 × 1272 × 120 voxels at 0.17 mm in-plane. That is about 164 million voxels, about 48 times a typical exam, and most likely an interpolated reconstruction.
  - Nothing crashes, but every detector run takes about 25 minutes and 7 GB of memory.
  - **To fix later:** resample the SWI to about 0.5 mm in-plane before detection, or choose another SWI series for this exam.
- **Exams read from the Pensieve drive** (every file checked against its recorded SHA-256 before use):
  - **Study-122**, in both the verification and the re-score;
  - **Study-112, 117, 121 and 123** in the re-score only. They were verified from the Mac before they went back to Pensieve (section 9).
- All 65 exams completed. None was blocked.

**Method.**
- Every exam is run on ONE fresh clone (APFS copy). The live project is fingerprinted before and after every detector run: **0 changes.**
- Each clone is deleted after its exam.
- The arms on each exam:

| Arm | Detector | Switches |
|---|---|---|
| R0 | d631e66 | production |
| OFF0 | P2.1 | production |
| R1 | d631e66 | P1 new defaults (today's new defaults) |
| OFF1 | P2.1 | P1 new defaults, new switches off |
| N21 | P2.1 | P2.1 new defaults |

## 2. Switches off: byte-identical to d631e66 (item c)

**Detector outputs:** OFF0 = R0 and OFF1 = R1 on **65 of 65 exams**. Eight files were compared byte for byte:
- the candidate and excluded lists and their label volumes;
- the dropped list and volume;
- the generation map;
- the dark map.

**Score:** `score_css.py` gives the same result in both cases:
- the d631e66 script on the R lists;
- the P2.1 script on the OFF lists.

Each was run with every shown object accepted. The result JSON is identical on **65 of 65** (OFF0/R0 and OFF1/R1) with 0 errors.

**Does switches-off parity cover the manifest?** Not byte for byte. The manifest (`review/<ID>_manifest.json`) differs in exactly one way: `parameters.switches` now lists 5 more keys, all empty when the switches are off:
- `CSS_E12_INPUTS`
- `CSS_SOFT_RULES`
- `CSS_SOFT_RULES_ORDER`
- `CSS_ZONE_WM_MM`
- `CSS_SOFT_E1_CORE`

The difference was seen in 130 of 130 OFF manifests; there are no other differences. This is the run-record fix that the second external audit asked for (section 7, item 3). It changes no other output.

## 3. New defaults: lesions (free-read reference = single reader R2)

**Free-read exams (54; Study-020 excluded)**

| | Production (R0) | Today's new defaults (R1) | P2.1 (N21) |
|---|---|---|---|
| Lesions shown (of 139) | 35 | 52 | **71** |
| Within the top 30 | 33 | 40 | **52** |
| Within the top 50 | 35 | 47 | **62** |

- 19 newly shown lesions, at ranks 1, 2, 3, 4, 4, 5, 5, 5, 5, 5, 6, 6, 36, 40, 40, 40, 54, 56 and 79. 8 of them are flagged.
- Where they came from in R1:
  - 8 never generated (the wider zone);
  - 6 removed by a gate;
  - 3 removed by E1 (soft E1);
  - 2 with an incomplete outline.
- **Lost: 0** against R1 and 0 against R0.

**Without Study-027 (53 exams, 96 lesions)**

| | R0 | R1 | N21 |
|---|---|---|---|
| Shown | 33 | 50 | **64** |
| Within the top 30 | 31 | 38 | 46 |
| Within the top 50 | 33 | 45 | 55 |

14 newly shown, 0 lost.

**Marked exams (26 exams, 50 marked lesions)**

| | R0 | R1 | N21 |
|---|---|---|---|
| Shown | 18 | 25 | **35** |
| Within the top 30 | 17 | 20 | 28 |
| Within the top 50 | 18 | 24 | 33 |

10 newly shown, 8 of them within the top 30, 0 lost. Without Study-027: 32 of 45 shown, 0 lost.

**(a) The 3 soft-E1 free-read lesions:** all 3 are now shown, at ranks 6, 36 and 54, all flagged. These are the same three as in the follow-up, where their ranks were about 3, 34 and 55; the ranks moved slightly because the zone adds objects.

## 4. New defaults: objects per exam (65 exams)

| Per exam | R0 | R1 | N21 |
|---|---|---|---|
| Objects shown, median (max) | 8 (77) | 65 (105) | 76 (122) |

- **Extra objects in N21** are N21 objects that share no voxel with any R1 shown object:
  - median 10, mean 10.4, max 22 per exam;
  - within the top 30: mean 3.1 (max 13);
  - within the top 50: mean 5.3 (max 17).
- **Soft-E1 objects shown:** mean 7.7 per exam (max 15), 497 in total.
- **Very large objects (> 3,000 mm³):** mean 1.9 (R1) and 2.3 (N21) per exam.

## 5. Soft E1 with a hard core (items b, d)

**(d) Both new switches were on in all 65 N21 runs.** The detector version reads `v4.19+p1soft+zonewm4+e1core`.

**(b) Objects with ≥ 50 % infratentorial voxels are still deleted.**
- 213 E1 objects were deleted.
- No shown soft-E1 object has 50 % or more infratentorial voxels. The highest is just under 0.5 (it rounds to 0.500).
- 3 deleted objects have fewer than 50 % infratentorial voxels. In all 3, E1 was softened, but the object also triggers **E16 (ventricles)**, which is a separate hard rule. The list still shows E1 because production keeps the first rule that matched as the reason. So this is correct behaviour, not a leak in the 50 % rule.

**Soft-E1 objects can be scored.**
- Of 497 shown soft-E1 objects, 33 carry the infratentorial neighbourhood flag. Production's score would have left these 33 out.
- With every shown object accepted, 0 accepted soft-E1 objects are left out of the score, on all 63 exams that have one.
- 0 soft-E1 objects have the hard-core flag.

## 6. Outlines (item e): not fully unchanged, owner decision needed

The extent outline (albus-extent/1.2) was compared only for objects whose core voxel set is identical in both arms. P1 showed 532 of 532 production outlines unchanged. P2.1 does not keep that fully:

| Comparison | Objects | Core identical | Core changed | Extent identical | Extent Dice < 0.95 | Lowest Dice |
|---|---|---|---|---|---|---|
| Production (R0) objects vs N21 | 1,170 | 943 | 227 | 852 | 18 | 0.65 |
| Today's new defaults (R1) vs N21 | 4,189 | 3,222 | 967 | 2,611 | 127 | 0.22 |

The 18 production objects with Dice below 0.95 are on 9 exams.

**Why it happens.** Two separate effects:
- **Cores grow.** The wider zone lets the detector join neighbouring dark voxels to an existing object (P2.1 detector, `zone_gen` used for the weak and strong lines, `detect_css.py:396-430`).
- **Outlines compete.** The extent is grown from every core into the dark area (`uengine/imaging/refine.py`). Since P1, flagged objects can never take voxels from non-flagged ones. But **objects that exist only because of the wider zone are not flagged**, so they compete with production objects as equals.

Soft E1 does not cause either effect.

**No lesion is lost** through either effect (section 3).

**Owner decision (2026-12-08, with "MERGE P2.1"): option 1, accept.** The options that were offered:
1. Accept the change. Only newly processed exams are affected.
2. Mark every object that exists only because of the wider zone as flagged. albus-extent/1.2 would then grow it after the production objects, so it can never take their voxels. Cores that grow (227) would still differ.
3. Generate in two passes: production objects from the production zone first, then new objects only from the added band. This keeps production cores and outlines identical, but it is a larger change and needs a new full verification.

## 7. Second external audit: checked against the code

| # | Claim | Verdict | Evidence |
|---|---|---|---|
| 1 | 65 = 54 free-read + 26 marked − overlap, Study-020 excluded | **CONFIRMED** | 55 free-read − Study-020 = 54; 26 marked (Study-020 not among them); overlap 15; union 65 (`p21_verify.exam_sets`) |
| 2 | Soft E1 kept but `infratentorial` stays 1; `score_css.py` drops every `infratentorial == 1` → an accepted soft-E1 object scores 0 | **CONFIRMED** for d631e66 | the flag is set at `detect_css.py:1104`; E1 fires on it (`detect_css.py:1192`, `albus_rules.py:197`); soft E1 at `detect_css.py:1317-1318`; d631e66 `score_css.py:169-172` |
| 3 | `active_switches()` did not list the 5 switches | **CONFIRMED** for d631e66 | now listed at `detect_css.py:1462`; only the manifest changes (section 2) |
| 4 | Re-verify by hash and re-score | done | section 8 |
| 5 | Isolated test | done | section 10 |

**Fix for item 2 (owner decision 2026-12-07).**
- With `CSS_SOFT_E1_CORE=1`, three columns are appended last to both lists: `infra_core_frac`, `infra_core` (≥ 0.5) and `e1_softened`.
- `score_css.py:169-173` leaves out of the 0–4 score an object that is in the hard core (`infra_core == 1`), or that has `infratentorial == 1` and was not softened.
- Lists without these columns (switches off, and all 117 existing lists) keep the old rule exactly.

## 8. Re-score with the owner rule

The detector was not changed by the scoring fix: only `score_css.py` and the tests changed after commit 3c02e63. Even so, the
P2.1 detector was re-run with the P2.1 defaults (N21 arm) on fresh clones of **all 65 exams**, not just a few. Study-112, 117, 121,
122 and 123 were read from Pensieve, with every file sha256-verified (`reference_audit/tools/p21_rescore.py`).

**Hash check.**
- **65 of 65 exams: all 8 compared files are byte-identical to the N21 run of the 65-exam verification:**
  - candidate and excluded lists and label volumes (the core outlines);
  - dropped list and volume;
  - generation map;
  - dark map.
- The extent outline is computed from these by unchanged code (`refine.py` was not changed); its hash is recorded per exam.
- **The detection results of the 65-exam run therefore stay valid.**

**Re-score.** Every shown object was accepted (a scoring check, not a reading). Three versions of `score_css.py` were run on the same lists:

| Compared with the owner rule (working tree) | Exams whose score result changes |
|---|---|
| d631e66 rule (every `infratentorial == 1` object left out) | **23 of 65** |
| first P2.1 rule (3c02e63: `infra_core == 1` left out) | **0 of 65** |

**The 23 exams**, by study code: Study-010, 027, 037, 039, 040, 048, 064, 066, 070, 075, 077, 078, 083, 090, 091, 095, 096,
098, 102, 104, 108, 112 and 117.
- These are exactly the exams with a soft-E1 object that carries the infratentorial neighbourhood flag: **33 objects** that now count (1–4 per exam).
- In all 23, the "infratentorial accepted" count goes to 0, and in 18 of them the number of foci rises by 1–3. In the other 5, the object joins a focus that is already counted.
- **The 0–4 value itself changes in 0 exams in this check.** With every shown object accepted, every exam already scores 4.
- A sharper check is to accept only the soft-E1 objects (from the 65-exam verification). Those objects alone give a 0–4 value of 2–4 in these 23 exams. Under the d631e66 rule, the 33 flagged objects among them would have counted 0.

**The other checks:**
- 0 listed objects are hard-core.
- 0 listed objects are infratentorial and not softened.
- So in practice the owner rule and the first P2.1 rule give the same result (0 of 65 differ). The owner rule also protects the rare case of a hard-core object that lacks the neighbourhood flag (tested in section 10).

## 9. Pensieve

On 2026-12-07, Study-112, Study-117, Study-121 and Study-123 were moved back to the Pensieve drive. They had been on the Mac since 2026-12-04 for the free reads.
- The move used the app's own verified move (`pensieve_move.move`): each Mac file was deleted only after its Pensieve copy was read back with the same SHA-256.
- Then `pensieve_move.check` re-read every file.

| Exam | Files | Freed on the Mac | Check |
|---|---|---|---|
| Study-112 | 39 | 66 MB | 39 identical |
| Study-117 | 17 | 31 MB | 17 identical |
| Study-121 | 32 | 61 MB | 32 identical |
| Study-123 | 32 | 58 MB | 32 identical |

No file was kept back, and the review files stay on the Mac. Section 5 of `PERCIVAL_FREE_READ_FOLLOWUP.md` is updated to match.

## 10. Tests

`tests/test_p21_detector.py` has 6 tests on synthetic phantoms (no patient data):
- **zone off identical;** zone on (phantom PH3B);
- **soft E1 core:** a soft object is shown, a hard-core object is deleted;
- **soft-E1 scoring:**
  - an accepted soft-E1 object scores, even with `infratentorial = 1`;
  - an infratentorial object that was not softened does not score;
  - a hard-core object does not score, with or without the neighbourhood flag;
  - a list without the new columns keeps the old rule;
- **manifest switches;**
- **app defaults and rollbacks.**

`tests/test_p1_analysis.py::test_bits_constant` was updated: the generation bit 1 is now written from `zone_gen`, which equals the production `zone` when the switch is off. The bit values are unchanged.

**Full isolated suite (`tests/run_isolated_suite.py`, final code, once):** 853 tests run: 0 failures, 0 errors, 4 skipped. Isolation PASS: 0 live fingerprints changed, 0 writes refused.
- The skips depend on the machine (temporary exFAT / APFS disk images created with hdiutil, or node not installed), not on P2.1 code.
- An earlier run on the code before the last change had 3 skipped and 1 failure: `test_bits_constant`, whose text anchor still read `zone`; fixed as described above.
- The summary does not name the skipped tests, so which machine-dependent test was the extra skip is not recorded.

## 11. Files

**Changed:**
- `scripts/detect_css.py`
- `scripts/detect_css_ridge3p.py` (anchors)
- `scripts/score_css.py`
- `app/css_app.py` (defaults and rollbacks)
- detector pins: `scripts/albus_measure.py`, `unified_engine/uengine/provenance.py`, `tests/test_albus_rules.py` (`7077663d…`; history entry `c2add886… → 7077663d…`)

**Tools:**
- `reference_audit/tools/p21_verify.py`
- `reference_audit/tools/p21_rescore.py`

**Tests:**
- `tests/test_p21_detector.py`
- `tests/test_p1_analysis.py`

**Results** (counts and study codes only):
- `audit/p21_results/p21_verify_summary.json`
- `audit/p21_results/p21_rescore_summary.json`

The merge checklist is `audit/PERCIVAL_P21_MERGE_CHECKLIST.md`.
