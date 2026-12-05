# Sprint 1 acceptance matrix

## Verification plan

1. Freeze the starting commit and run its backend and frontend checks.
2. Compare the seed with an independent calculation and use independently specified CSV and XLSX fixtures for the full application workflow.
3. Review upload boundaries, local network behavior, persistence, dependencies, and Git history separately.
4. Reproduce defects before patching and rerun all applicable checks after remediation.

The gate covers the local synthetic PoV described by CODEX_START.md. The full PoV includes reporting, approval and export as later work.

| Acceptance area | Disposition | Executed evidence |
| --- | --- | --- |
| Backend startup and legacy health/demo | Complete | Isolated Uvicorn startup, live health and seed requests, and backend tests. |
| Frontend startup, production build and proxy | Complete | Vite development and built preview startup, clean lockfile install, build and browser reading persisted results. |
| Explicit CSV/XLSX mapping, preview and analysis | Complete | Both real files previewed and saved in the browser. Backend tests covered reordered mapped columns and strict types. |
| Duplicate, malformed, negative and excess capacity handling | Complete after F-01 | Known duplicates quarantined on both source lines. Invalid capacity, occupancy, workbook error cells and malformed uploads were covered and verified. |
| Missing vs invalid vs zero | Complete | CSV quality showed two invalid and three missing unit-days. Both imports showed a reported zero with undefined latest occupancy. Backend tests separately asserted null totals for no reporters. |
| Weighted occupancy and completeness | Complete | Independently calculated seed, CSV and XLSX matched persisted JSON and browser values. |
| Persistence, immutable run IDs and workflow state | Complete | Backend restarted against the same DB; results and source evidence reloaded. Rollback and concurrent creation verified. Audit records show validation followed by analysis. |
| Arabic RTL, loading, empty and error states | Complete after F-02 | Desktop and mobile, empty startup, pending-history regression, invalid-mapping feedback and recovery after a real 422. |
| Audit visibility in the UI | Partial | Final draft state and scope/source evidence are visible. The detailed timestamped workflow events are available in the API; the UI has no event timeline. |
| Loopback network isolation and guarded intake | Complete after S-01 | Direct API Host/Origin checks, both Vite CORS probes, upload timeout and bounded package validation. |
| Repository privacy and artifact hygiene | Complete after S-02 | Private owner verified in the authenticated browser. Checked history, current tracked set and Git ignore coverage. |
| Remote CI and branch review | Pending | Private origin has no refs. No authorized push occurred and GitHub Actions has no run. |
| Human approval, export, identity/RBAC and institutional validation | Deferred | Required before wider operation. No institutional dataset, official approval, export or clinical outcome was tested. |

The original broken behaviors were F-01, F-02 and S-01. The Git ignore coverage gap was S-02. See the [functional](SPRINT_01_FUNCTIONAL_REVIEW.md) and [security](SPRINT_01_SECURITY_REVIEW.md) reviews for reproductions and checks. The [release report](SPRINT_01_RELEASE_REPORT.md) records the single gate decision.
