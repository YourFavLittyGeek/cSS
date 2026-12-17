# Cleansy - review status (interim)

Branch content: `ce3ed20` (main line) + `claude/simplify-core` + cleansy groups 1-2 + documentation.
Pushed to `claude/jolly-lovelace-or78os`; no remote branch named `cleansy` yet (needs the owner's OK).

## Done
- Branch decision with evidence (Phase 0 audit section 1); branch `cleansy` pushed.
- Phase 0 audit, test baseline, changelog, technical debt, scientific integrity, architecture, root README.
- Group 1: dead local variables; group 2: advisory ruff settings, one unused import.
- Silent exception handlers reviewed in scientific paths (12), `css_app.py` (31), `percival_gui.py` (10),
  `study_admin.py` (6), `review_web.py` (4), `safe_json.py` (4); 11 now logged; concerns S1-S5 recorded.
- Security scan (bandit) reviewed; one high-severity data-location risk recorded (TD10).

## Not done yet (from the cleansy prompt)
- Remaining ~25 single silent handlers in smaller modules (TD2).
- Comment, docstring and type-annotation pass; terminology pass; GUI review.
- Dependency vulnerability scan; performance review.
- Numeric before/after comparison of detector and Percival outputs on synthetic fixtures (needs the Mac).

## Acceptance criteria

| Criterion | Status |
|---|---|
| Baseline branch untouched | Verified (`phase0-safety`, `css-detection-audit-2esnbb` unchanged) |
| Created from verified baseline | Verified (`ce3ed20`) |
| User changes preserved | Verified (tree was clean) |
| App operational | Not verified (no app start here; ports reserved) |
| Core imports valid | Partly: 51 test modules pass, unchanged failures elsewhere |
| Scientific calculations unchanged | Verified for cleansy commits; not verified for simplify-core's `train_cycle` refactor |
| Missing distinct from negative | No regression introduced; S1, S2 open |
| Expert labels distinct from AI | No change made |
| Patient-level separation | No change made; not re-tested numerically |
| No patient data exposed | Verified (no data in repo; nothing sent out) |
| No fabricated GUI values | No GUI value changed |
| Tests reported honestly | Yes - CLEANSY_TEST_REPORT.md |

## Recommendation (interim): REQUIRES FURTHER ENGINEERING WORK
The branch is safe to read and review, but most of the cleanup pass is still to do, and simplify-core's training
refactor needs a numeric check on the Mac before any promotion.
