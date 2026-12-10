# Pre-registered evaluation plan: grade lockbox (DRAFT - the owner approves it before the split)

Sealed with the one-time split of the radiologist's graded cases (`uengine/percival/grade_split.py`). Its SHA-256 is stored in
`percival/lockbox/grade_split.json`. The lockbox grades can be read only through `authorize_grade_evaluation` with this exact file (any
edit changes the hash and the evaluation is refused), once.

1. **Cohort.** Lockbox = 25 % of the graded patients who had no project record at the split, drawn per stratum (highest L + R, 0-4) in a fixed
   salted order. Patients already in the project are development. Exams of lockbox patients are imported but blocked from every training,
   gather and view path, and their grades are not stored at import.
2. **What is evaluated, once.** One frozen PERCIVAL version (its model hash typed at authorisation), with the patient-level grade head of
   step C if one was kept, against the radiologist's per-hemisphere grades (0-2).
3. **Primary measure.** Per-hemisphere quadratic weighted kappa (`benchmark.grade_agreement`), with a patient-bootstrap 95 % interval.
4. **Secondary.** Exact hemisphere agreement; total score 0-4 weighted kappa; cSS presence per patient (sensitivity / specificity);
   subgroups 1.5 T 3 mm vs other protocols.
5. **Comparator.** The baseline "top-30 accepted -> score_css" grade, computed on the same lockbox patients.
6. **Not allowed.** No re-tuning after the lockbox is read; no second opening; a lockbox exam whose processing failed is reported as
   failed (never dropped silently).
7. **Claim.** Lockbox result = the one independent estimate. Every development number stays "development data, not independent".
