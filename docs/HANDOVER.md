# GOTHI Intelligence handover

This local Arabic proof of value uses synthetic aggregate data exclusively. Follow the [README startup and demo instructions](../README.md) and the [approval workflow](workflows/REPORT_APPROVAL.md) for the exact sequence.

| Path | Contents |
| --- | --- |
| `backend/gothi/` | FastAPI, typed intake, deterministic analytics, SQLite, identity, audit, KPI registry, alerts, reporting and exports |
| `frontend/src/` | RTL dashboard, data management, registry, report and governance views |
| `tests/` | Backend core, API, migration and governance regressions |
| `scripts/evaluate_sprint02.py` | Independent gold fixture and local workflow benchmark |
| `docs/reviews/` | Review reports and synthetic screenshots |
| `.github/workflows/ci.yml` | Read-only backend/frontend checks and dependency audits |

The legacy run API remains available behind staff sessions. New endpoints and usage are in the [README API reference](../README.md#api). SQLite automatically migrates from v1 to v2 on startup. The regression verifies a saved synthetic run, normalized evidence and access to reporting after upgrade. Stop the application before taking a local backup of a synthetic DB. Restore a pre-upgrade backup before running an older checkout.

The private [GitHub repository](https://github.com/Sleem13/GOTHI-Intelligence) has `main` as default. `main`, `develop` and the Sprint 1 review branch point to the validated Sprint 1 baseline `1570acc8da5793a6e9fca977d8cdfd64e7e497f0`. [Sprint 1 gate](https://github.com/Sleem13/GOTHI-Intelligence/actions/runs/47532455750)

Sprint 2 uses `feature/sprint-02-reporting-governance`. Check the draft and green CI before consideration for merge. The current private repository plan cannot enforce required branch rules. [Sprint 2 release evidence](reviews/SPRINT_02_RELEASE_REPORT.md)

## Proposed Sprint 3 backlog

1. Review pilot objectives and KPI semantics with authorized owners. Run the counterbalanced synthetic manual-versus-assisted benchmark.
2. Specify institutional identity, secure deployment, facility-level permissions, encrypted storage, retention, audit protection and incident response before an authorized pilot.
3. Add a large synthetic and accessibility regression matrix, including empty and zero-capacity scopes, long RTL exports and a load benchmark measuring full-process RSS.
4. Define recovery and audit retention, exercise backup and restore, and evaluate PostgreSQL migration only for an approved shared environment.
