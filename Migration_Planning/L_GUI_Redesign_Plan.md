# L. GUI Redesign Plan [R]

Start from the completed baseline GUI (`ee1bd97`): the Obsidian & Parchment tokens, sidebar v2, command palette, Dashboard, MRI workstation (1+2 layout, film strip) and themed dialogs [V]. Keep the identity and redesign the data model behind it.

| # | Screen | Source in the baseline | Change for the Windows/multi-user build |
|---|---|---|---|
| 1 | Dashboard | `app/dashboard_view.js` | Add vault status, my assignments, the queues, active users (count only), integrity alerts. Every number comes from the API; show "–, reason" when unknown (keeps the R0–R2 "no fake values" rule) |
| 2 | Studies | Study Manager facets, study sheet (Activity / Provenance) | Owner, permission badge, processing state machine, lock holder |
| 3 | MRI Viewer | `scripts/review_web.*` workstation | Unchanged layout. Data streamed from the cache/vault |
| 4 | Processing | Processing page | Central processing queue with worker, step, retry and method choice (`pathway_rules`) |
| 5 | Expert Review | Review menu, blind read | Assignment inbox, lock lease indicator, submit/withdraw, adjudication view |
| 6 | Research Datasets | **new** | Create, version, freeze; patient partition viewer; leakage checker |
| 7 | Training Center | PERCIVAL › Training card | Submit an experiment to the queue; experiment list per owner |
| 8 | Model Registry | Model Center | Development / validated / retired lanes, approvals, two-person rule |
| 9 | Pensieve | Settings › Pensieve card | Provenance explorer, audit export |
| 10 | Shadow Lab | `shadow_governed` rows | Proposals → validation request |
| 11 | Vault Manager | Data Vault (Overview/Files/Transfers) | Share health, quota, manifests, upload queue, integrity scans. **Mount/Eject/Emergency eject removed** |
| 12 | Users & Permissions | **new** | Roles from AD groups (read-only mirror), study grants, revocation |
| 13 | Settings | Tabbed Settings | Per-user preferences locally; project settings admin-only via the API |

Also: Windows conventions (title bar, Ctrl shortcuts, high-DPI, per-monitor scaling) and a WCAG AA check (the baseline already has an 11 px floor and ARIA labels). Offline mode: read-only cached studies plus local drafts, with a sync banner.
