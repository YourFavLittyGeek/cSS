# Percival: model readiness on the 117 expert-reviewed exams (P0.7)

**Status: Completed and verified (analysis only).** No model was trained, retrained, promoted or re-evaluated for this document.

> **Owner decision, 2026-12-03 (supersedes anything below that says otherwise):**
>
> **Q3: overlap confirmed by the owner; exams not identifiable.** M-series patients (M02–M11, on whose calls E12–E25 were set) are among the 117 Percival exams. Which exams is unknown and will not be reconstructed; no M-series data is searched for and no exam is identified.
>
> **All 117 exams are development data for any claim.** The internal-validation partition stays as it is in the project (not edited), but its results are labelled **"not independent; no validation claim"**. No performance figure from the 117 is presented as validation.
>
> **Independent validation will come only from new patients in a sealed lockbox**, when one is created. None exists today.

Sources:
- `reference_audit/117_review_recovery/summary.json`
- `audit/p0_results/{rule_parity_summary, provenance_report, counterfactual_recorded}.json`
- the P0.6 free-read plan

Terms used below:
- **Development**: training and model selection.
- **Internal-validation partition**: the historical test partition (consulted 3 times). It is kept unchanged in the project; its results are labelled "not independent; no validation claim".
- **Independent evaluation**: a sealed lockbox with a free-read reference. None exists yet.

## Summary

| Engine | Ready for development use now? | Internal-validation partition (results: not independent; no validation claim) | Ready for an independent performance claim? |
|---|---|---|---|
| **ALBUS** (rule detector) | Yes, for candidate classification and rule analysis (85 exams); missed-candidate work 19 exams | 14 exams; patient-grouped; not independent; no validation claim | **No**: no free-read reference, no lockbox, single-reader dependence (thresholds and labels); whole-scan sensitivity not measurable |
| **NOX** (extent / measurement) | Partly: 25 exams with expert-corrected AI segmentations | 14 exams at candidate level only | **No** |
| **LUMOS** (image pattern) | Yes: 85 exams of candidate labels plus missed marks (development only) | 14 exams | **No** |
| **Percival** (combined score) | Only as experimental models (v001–v003 all `experimental`) | Consulted 3×; not independent; no validation claim | **No** |

## 1. ALBUS

**Rules: verified.** `scripts/albus_rules.py` reproduces production `detect_css.py` v4.18 exactly:
- every kept object (1,770) and excluded object (6,740) across the 117 exams;
- same first-matching rule, same reason text, 0 frozen-threshold mismatches.

So rule-level analysis is now possible offline.

**Three corrections to the Phase 2 blueprint, verified in code and data:**
1. **E9 is not dead.** It fires on the SWI-only route, where V53 is off (23 exams).
2. **E2 fires only with T1 anatomy** (191 exclusions). It is a location rule, not a definitional one.
3. **E30 was inert for all 117 exams.** There is no `confidence_model.json`, and every manifest says `confidence.model=false`.

**What limits sensitivity (recorded data, P0.4).**

Missed marks fall into these classes:

| Class | Marks |
|---|---|
| Generation failures | 24 |
| Gate drops | 13 |
| Rule exclusions | 17 |
| Extent beyond a shown cSS | 14 |
| Mixed | 20 |

The 34 marks that point at excluded objects sit on 23 distinct objects. Rule groups share them (Shapley shares: vascular 7.3, extracerebral 7.2, midline 4.3, faint 1.8, others ≤ 1). Rules overlap heavily: 4,854 of 6,740 exclusions are hit by two or more groups. Removing one rule alone recovers almost nothing, and removing a whole group adds objects: midline +2.6 unlabelled objects per study for 4 marks. Turning every rule off adds +57.6 unlabelled objects per study.

**This is not a sensitivity estimate.** A missed mark shows that a lesion was missed. Exams without marks do not show that nothing was missed. The clone-mode counterfactual over the marked studies: see the P0 implementation report.

**Not ready:**
- whole-scan sensitivity, which needs Phase A reads;
- any rule change, which needs decision D3 and an evaluation on the lockbox;
- E12 analysis, because its `_band` input is not recorded (D5).

## 2. NOX

- **Development data:** 71 outlines in 27 exams. 25 exams are eligible (the others are pending patient resolution). These are expert-corrected AI segmentations: Dice against the ALBUS extent is median 0.91, so they mostly kept ALBUS's proposal. A model trained on them learns "ALBUS extent as corrected", not an independent outline.
- **Measurement caution:** voxels are anisotropic (mostly 0.86×0.86×2.0 or 0.9×0.9×3.0 mm), and 64 exams have slices over 2.1 mm. Volume and extent agreement must be reported per slice class.
- **Internal-validation partition ("not independent; no validation claim"):** 14 test exams, candidate-level only. No test exam has a corrected outline (0 of 71 outlines), so outline accuracy cannot even be checked internally.
- **Not ready:** any segmentation accuracy claim (no independent outline exists), and NOX-37 experiments on lockbox patients (now refused by the guard).

## 3. LUMOS

- **Development data:** 85 exams with complete candidate calls. Missed marks were used by v001 (14), v002 (22) and v003 (45), all from development patients (0 test marks; provenance Q6).
- **Label caveat:** single reader, candidate-assisted. Rejected classes mix vessel, normal anatomy and artifact (Vessel 475, Normal 637, Artifact 417). Normal↔Vessel drift between reads was seen before (v5.6.4 compare_reads).
- **Not ready:** any validation claim; the 117 are development data.

## 4. Percival combined score, and validation status

- Registry v001, v002 and v003 are all `experimental`. None was accepted or promoted.
- **The historical test group is now classified as internal validation:**
  - it was consulted by v001 (10 patients) and by v002/v003 (same 14-patient digest);
  - its composition changed with outcome-dependent balancing;
  - it was not pre-registered.

  Nothing on disk was relabelled. `tools/lockbox_evaluate.py status` reports this.
- **Q3: overlap confirmed by the owner; exams not identifiable.** M-series patients (the E12–E25 development cohort) are among the 117, in exams that cannot be identified. All 117 are development data for any claim (see the owner decision above).
- **The 117 cannot support an independent sensitivity claim**, for these reasons:
  1. no free-read reference: every read was candidate-assisted, so lesions ALBUS never offered are invisible unless marked;
  2. no sealed lockbox;
  3. the historical test group was consulted 3 times;
  4. **single-reader dependence (thresholds and labels):** R1 read M02–M11, on whose calls E12–E25 were set, and R1 also produced all labels of the 117 (report Addendum D4);
  5. provenance Q3: M-series patients are among the 117 (overlap confirmed by the owner; exams not identifiable).
- **18 exams have no patient link** (vault). One of them is a test patient, so per-patient grouping is not complete for those exams.

## 5. What must happen before any independent claim

1. **Seal a lockbox of new patients** (P0.5 `seal`). It needs a pre-registered plan, and its patients must never have been trained on.
2. **Read the lockbox with Phase A free reads**: two readers plus adjudication (P0.6). R2 is required for the 35 A1 exams of the 117.
3. **Do the free reads for the 117 where needed**: 35 required plus 20 sampled. Only then can the 117 hemisphere grades serve as a reference, for development only.
4. **Freeze a model**, authorise the lockbox once, evaluate once.
5. **Provenance Q3 is settled:** overlap confirmed by the owner, exams not identifiable. M-series data is not searched for or used. The E12–E25 influence, from R1's M-series calls, is removed by the Phase 2 plan with R2-inclusive re-tuning.

Every number from the 117 is a development number; results on the internal-validation partition are labelled "not independent; no validation claim". No performance figure from the 117 is presented as validation. Independent validation comes only from new patients in a sealed lockbox. The 117 must never be described as independently validated.

---

## Addendum (2026-12-03, corrected after follow-up 2): reconciled clone counterfactual

The clone figures in section 1 ("35 of 81 marks never generated", "+114 objects per study") came from a matcher that read the marks in the wrong coordinate frame. **They are withdrawn.**

Full detail: `PERCIVAL_P0_IMPLEMENTATION_REPORT.md`, Addenda A and B. Data: `audit/p0_results/clone_mark_level_v3.json`.

Basis:
- 26 exams, 88 marks; the clone reproduces production exactly in 26 / 26 exams.
- CIs are 95 % study-clustered intervals (2,000 resamples, seed 20261203).

**All 88 marks:**

| Class | Marks | Share (CI) |
|---|---|---|
| shown_core | 34 | 39 % (23–55) |
| extent_incomplete | 6 | 7 % (2–12) |
| rule_only | 15 | 17 % (7–30) |
| gate_only | 10 | 11 % (3–20) |
| not_generated | 23 | 26 % (16–38) |

**The 48 detection misses** (marks that reached no shown object):

| Class | Marks | Share (CI) |
|---|---|---|
| not_generated | 23 | 48 % (32–66) |
| rule_only | 15 | 31 % (14–51) |
| gate_only | 10 | 21 % (7–36) |
| rules + gates | 25 | 52 % (34–68) |

Generation is the largest single cause, but not the majority.

Of the 34 shown_core marks:
- 32 extend a candidate the reader accepted as cSS;
- 2 conflict with a Microbleed rejection (Study-029).

Readiness consequences:
- **ALBUS.** No rule change is supported yet. Rule losses are spread over co-firing groups: Shapley shares of the 15 rule_only marks are vascular 5.6, extracerebral 4.3, midline 2.0, faint 1.8, definitional 1.0, skull_base 0.4. 10 of the 15 marks need 2–6 rules off together. Every group returns about 1–4 marks per 100 extra unread objects. All rules off costs +56 objects per study for 15 marks. E12's input is unrecorded, so gate results are bounds (unknown E12 not firing / firing; report Addendum C): gates softened costs +7.5 to +13 objects per study for 4 to 6 marks; 3 to 5 more gate marks are then removed by a rule (E4, E25 + E13 or E12), and 1 is a hard G0 drop. The Shapley mark shares are the same under both bounds.
- **E6.** Judged on cost and precision together. The cost is low (5 objects across 26 studies), but the evidence is one object in one study, far from both thresholds: adjudicate, no change.
- **E1.** One mark, on the SWI-only route, at +0.02 over the threshold, with 1.6 % of its voxels inside the infratentorial labels. It signals that the "within 5 mm" share definition can exclude cortex next to the tentorium. This is a D3 decision with Phase A evidence.
- **NOX.** 38 of 88 marks (32 extensions of accepted cSS plus 6 inside a shown extent) are outline or extent completeness problems, the largest single group.

**Rule parity:** 8,476 objects recomputed, plus 34 E12 objects checked on order and reason text only.

The marks remain an incidental, candidate-anchored floor from one reader, not a reference standard.
