# Sprint 2 architecture and acceptance plan

The Sprint 1 baseline is commit `1570acc8da5793a6e9fca977d8cdfd64e7e497f0`. The complete [security and build gate](https://github.com/Sleem13/GOTHI-Intelligence/actions/runs/47532455750) passed. Private `main` and `develop` were fast-forwarded to that commit and `main` became the default. GitHub's ruleset form says it cannot enforce rules on this private repository under its current plan. Require a manually verified green CI run and review before any merge.

## Incremental plan

1. Keep the intake, KPI arithmetic, run schema and local SQLite. Add an additive migration for accounts, sessions, governance settings, reports, alerts and actor-attributed audit.
2. Gate application operations through server-side permissions, an opaque expiring session cookie and session-bound CSRF. Record actions inside the same transaction as each mutation where possible.
3. Generate immutable report evidence snapshots from analyzed runs. Bind scalar, facility and daily claims to the run, period and KPI definition. Apply transactional state transitions and recheck blocking rules on approval.
4. Serve local Arabic PDF and XLSX views of the same snapshot. Force spreadsheet string values to text. Verify the generated files and role restrictions.
5. Extend the existing RTL interface with functional governance views. Run deterministic evaluation and independent functional and security passes before submitting a draft PR.

The reports and Excel projections use one snapshot serialization, and the database keeps the Sprint 1 run model. The bundled Noto Sans Arabic font and OFL license come from the pinned [Google Fonts source](https://github.com/google/fonts/tree/8b0a1d0f5983c89bc2b93f1b5fb55f9e252744b5/ofl/notosansarabic). Frontend fonts ship from the npm lockfile. Neither needs runtime network access.

## Acceptance cases

- Migration preserves a pre-upgrade synthetic run and its source evidence.
- Unauthenticated read and write requests fail. Executive viewers receive approval-released reports. Reviewers cannot approve a report they authored.
- A synthetic import produces independently verified occupancy, completeness, facility and daily measures.
- Quality blocks, required comments and approval are durable. Concurrent decisions serialize, and subsequent revisions do not alter old snapshots.
- Files identify the report, version, state, time and synthetic scope. Both formats render Arabic and reference the stored evidence.
- Configurable detections and acknowledgments are persisted and traceable. No policy implies official institutional approval.
