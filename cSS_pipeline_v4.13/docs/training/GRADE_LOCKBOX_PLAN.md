# Pre-registered evaluation plan: grade lockbox

Sealed with the one-time split of the radiologist's graded cases (`uengine/percival/grade_split.py`). Its SHA-256 is stored in
`percival/lockbox/grade_split.json`. The lockbox grades can be read only through `authorize_grade_evaluation` with this exact file, once.
Any edit changes the hash, and the evaluation is then refused.

1. **Cohort.**
   - Every graded patient of the existing sealed lockbox is in the grade lockbox, never in development.
   - The other graded patients who already have a project record are development.
   - Of the graded patients without a project record at the split, 25 % per stratum (highest L + R of the patient, 0-4) are in the grade
     lockbox, drawn in a fixed salted order.
   - Exams of grade-lockbox patients imported later are blocked from every training, gather and view path, and their grades are not
     stored at import.
2. **What is evaluated, once.**
   - One frozen PERCIVAL version and one grade head, against the radiologist's per-hemisphere grades (0-2).
   - The exact model hash and the grade-head version are named at authorisation, and both are recorded in the lockbox events log.
   - The grade head is either the step C head, if one was kept, or the baseline "top-30 accepted -> score_css".
   - The lockbox grades can be read only for that model hash and grade-head version.
3. **Primary measure.** Per-hemisphere quadratic weighted kappa (`benchmark.grade_agreement`), with a patient-bootstrap 95 % interval.
4. **Secondary measures.**
   - Exact hemisphere agreement.
   - Total score 0-4 weighted kappa.
   - cSS presence per patient (sensitivity / specificity).
   - Subgroups: 1.5 T 3 mm vs other protocols.
5. **Comparator.** The baseline "top-30 accepted -> score_css" grade, computed on the same lockbox patients.
6. **Failures are counted, never dropped.**
   - A grade-lockbox patient whose exam cannot be matched to a project record, cannot be processed, or cannot be scored counts as a failure.
   - Each failure is reported with its reason, and it is included in the patient denominator.
   - The primary kappa is reported twice: on the scored patients, and with every failure counted as complete disagreement (worst case).
7. **Not allowed.**
   - No re-tuning after the lockbox is read.
   - No second opening.
   - No patient is left out after the split for any reason not listed in point 6.
8. **Claim.** The lockbox result is the one independent estimate. Every development number stays "development data, not independent".
