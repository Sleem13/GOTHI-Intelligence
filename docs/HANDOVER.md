# GOTHI Intelligence handover

This local Arabic proof of value uses synthetic aggregate data exclusively. Follow the [README startup and demo instructions](../README.md) and the [approval workflow](workflows/REPORT_APPROVAL.md) for the exact sequence.

| Path | Contents |
| --- | --- |
| `backend/gothi/` | FastAPI, typed intake, deterministic analytics, SQLite, governance and scoped agent runtime |
| `frontend/src/` | RTL dashboard, data management, report workflow, bilingual Copilot and agent control center |
| `tests/` | Backend core, API, migration and governance regressions |
| `scripts/evaluate_sprint02.py` | Independent gold fixture and local workflow benchmark |
| `scripts/evaluate_copilot.py`, `scripts/benchmark_copilot.py` | Bilingual acceptance corpus and synthetic CPU/load benchmarks |
| `docs/reviews/` | Review reports and synthetic screenshots |
| `.github/workflows/ci.yml` | Read-only backend/frontend checks and dependency audits |

The legacy run API remains available behind staff sessions. New endpoints and usage are in the [README API reference](../README.md#api). SQLite automatically migrates to v3. Tests verify an existing run, normalized evidence, account and report after upgrade. Stop the application before taking a local backup of a synthetic DB. Restore a pre-upgrade backup before running an older checkout.

The private repository keeps `main` as default at Sprint 1 baseline `1570acc8da5793a6e9fca977d8cdfd64e7e497f0`. `develop` includes owner-approved Sprint 2 at merge commit `9c9da20360a92b345dcb1955ad4dbab4e606cf37`. GitHub cannot enforce branch rules under the current private plan. [Repository](https://github.com/Sleem13/GOTHI-Intelligence) · [Sprint 2 merge](https://github.com/Sleem13/GOTHI-Intelligence/pull/1) · [Integrated CI](https://github.com/Sleem13/GOTHI-Intelligence/actions/runs/47537664648)

Sprint 3 uses `feature/sprint-03-agentic-intelligence`. Keep the demo on loopback and grant permitted synthetic units in the control center before using other accounts for scoped queries. The Copilot job result retains structured audit evidence, while raw questions remain ephemeral. [Sprint 3 release evidence](reviews/SPRINT_03_RELEASE_REPORT.md)

## Proposed Sprint 4 backlog

1. Review pilot objectives and KPI semantics with authorized owners. Run the counterbalanced synthetic manual-versus-assisted benchmark.
2. Specify institutional identity, secure deployment, facility-level permissions, encrypted storage, retention, audit protection and incident response before an authorized pilot.
3. Expand sustained load and accessibility testing, and evaluate a real local classifier separately from deterministic KPI correctness.
4. Define recovery and audit retention, exercise backup and restore, and evaluate PostgreSQL migration only for an approved shared environment.
