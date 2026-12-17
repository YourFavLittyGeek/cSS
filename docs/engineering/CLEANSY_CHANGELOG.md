# Cleansy - changelog

Every change on top of `ce3ed20`, grouped by commit. Category per the cleansy prompt:
A safe cleanup, B engineering refactor, C scientific change (none made), D data/provenance change (none made).

## 17a2a3e - merge of `claude/simplify-core` (taken in as-is)

Work done on 2026-12-12 on a side branch and never merged; reviewed by commit message and test comparison only.
- Legacy ALBUS / NOX / LUMOS / CORE engines, old Shadow Lab, `governance.py`, older storage system, uScore scorer,
  old label tools, retired prototypes and uncalled code removed (B).
- 49 stale reports and how-to guides moved to `docs/archive` (A).
- One shared SHA-256 helper in storage modules; one environment-settings list and one version number (B).
- Training cycle split into prepare / train / check / save; D2, partition and lockbox gate kept at the top of
  `train_cycle`; commit states trained models and hashes are identical (B - **not re-verified here**, needs the Mac).
- `035e028` unreadable files stop with an error instead of being treated as missing (B, error semantics - toward
  "missing is not negative"; listed for scientific review).
- Unused imports and empty f-strings removed (A).

## Group 1 - dead local variables and a malformed lint comment (A)

| File | Change |
|---|---|
| `app/percival_gui.py` `_examples` | removed unused `S = CTX["SET"]` |
| `app/percival_gui.py` (eligibility persist, ~line 1206) | removed unused `S` and `ex` (the learner-exclude set was read but never applied - see technical debt TD5) |
| `uengine/wizard.py:322`, `uengine/storage_service.py:121` | `except Exception as e:` -> `except Exception:` (name unused) |
| `uengine/percival/split.py:244` | `# noqa: unreachable` -> `# unreachable` (comment only; ruff rejected the directive) |

Not changed on purpose: unused variables in scientific modules (`percival/cnn.py`, `pensieve.py`), frozen studies
(`morph_v513/`), research scripts (`reference_audit/`) and the two that point at missing logic (TD3, TD4).
Tests: 61 modules, no change against the baseline (CLEANSY_TEST_REPORT.md).
