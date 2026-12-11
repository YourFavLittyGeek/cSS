# Author decisions and information required

Only items that need the owner's input are listed. The blocking items for any manuscript are 1, 2, 3 and 4.

| # | Decision or information | Why it is needed | Options / what to provide |
|---|---|---|---|
| 1 | **Authorise the per-exam export (or the BASE re-analysis) on the Mac** | The BASE weighted sensitivity and its CI are blocked (Task A); the per-exam failure table is blocked (Task F) | (a) Export de-identified `study, stratum` from `phaseA_plan.csv` and `study, lesion, fate, stage` from `final_m` `per/*.json`; or (b) authorise running `p1_free_read_analysis.py analyse` on BASE lists in a Stage 1.5 copy of the tool |
| 2 | **Primary configuration for the paper** | P1 (0.47 weighted) is historical; BASE is the shipped default | Recommended: BASE as primary, P1 as development history |
| 3 | **Study-027 handling** | It drives 62 % of BASE never-generated lesions | Recommended: all-exam primary plus without-027 as a labelled post hoc sensitivity analysis. Optionally authorise an independent second-reader adjudication (protocol in Task B.5). |
| 4 | **Authorise the identity-vault verification** (C.5) | Patient independence cannot be claimed otherwise; the two identity sources conflict for ≥ 10 exams | Yes / no; who runs it |
| 5 | Authorise a paired re-run of the benchmark with saved OOF scores | Clustered CIs for frozen-v1 and frozen-v1 − NOX (Task D2) | Yes / no |
| 6 | Authorise a fully nested evaluation (`nested_crossfit`) | Removes R7 leakage from the combiner estimates | Yes / no (needed only if a combiner is reported) |
| 7 | Ranking model to report | The evidence favours NOX alone | Confirm NOX alone as primary, with the stack as a secondary or supplementary result |
| 8 | Provenance of `radiologist_grades.csv` | Required for any grade-agreement claim | Grader, dates, blinding, source |
| 9 | Identity and role of the owner-tag reader; R1 and R2 identities and qualifications | Reader description in Methods; independence of reference and tags | Names or roles (for authorship and Methods, not for the repository) |
| 10 | What the 52 drawn marks are (vs 88 marks and 50 lesions), and the 4 unread candidates | Denominators E3 / E4 | Authorise a count-only listing |
| 11 | Status of the 14 "test"-partition exams | They were used in the CV; no held-out cohort remains | Acknowledge in the paper, or define a new external or held-out set |
| 12 | Ethics approval, consent waiver, demographics, scanner details | Not in the repository; required by any journal | Provide documents and numbers |
| 13 | Target journal | Determines scope (Task H) | See the executive report §H |
| 14 | Commit d631e66 / detector pin c2add886 | P1 is not rebuildable from this clone | Push the commit or record it as lost |
