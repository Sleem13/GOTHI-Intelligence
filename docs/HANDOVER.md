# GOTHI Intelligence handover

## Executive experience redesign

The presentation branch starts from RC.2. It uses the same database, release settings and API. Run the built-app rehearsal against a fresh local workspace using `python -m scripts.rehearse_ui --browser <browser-executable>` after the frontend build. The rehearsal provisions scoped synthetic actors and a previously approved Exercise A report so that the executive landing page has real evidence from the first sign-in. [Verification and startup](reviews/EXECUTIVE_EXPERIENCE.md) · [Executive screenshots](demo/SCREENSHOTS/ENTERPRISE_UI/README.md)

## Sprint 4 feature-freeze hardening

The `develop` baseline is the owner-approved Sprint 3 integration at `9c444e96e57808846f53067cf159ff0ebb36e622`. Review proposed `v0.1.0-rc.2` in draft PR #3. The local application uses the deterministic router, and the human study is pending. Verify the exact candidate head before stable release acceptance. [Draft PR](https://github.com/Sleem13/GOTHI-Intelligence/pull/3) · [Audit response](reviews/FINAL_AUDIT_RESPONSE.md) · [Final release evidence](reviews/FINAL_RELEASE_REPORT.md) · [Owner policy](../AGENTS.md)

Use `scripts/executive_demo.py` for isolated setup, demo launch and checked SQLite snapshots. It supports online backup and invalidates saved sessions on restore. Use `scripts/pov_fixtures.py` and `scripts/pov_study.py` for the staged paired exercise and anonymous analysis. `scripts/benchmark_executive_pov.py` and `scripts/benchmark_local_classifier.py` reproduce the measured API workload and live local classifier evaluation. API paths are unchanged. [API reference](../README.md#api) · [Native startup](deployment/LOCAL_DEPLOYMENT.md) · [Arabic walkthrough](demo/EXECUTIVE_DEMO_SCRIPT_AR.md) · [Release report](reviews/SPRINT_04_RELEASE_REPORT.md)

Before the demo use fresh synthetic accounts, rehearse their logins, and use `A_corrected.csv` for approval. Keep the demo on loopback. The next owner decisions are stable release acceptance, rights and licensing. The [pilot prerequisites](deployment/INSTITUTIONAL_PILOT_READINESS.md) and [proposed institutional mapping](deployment/INSTITUTIONAL_DATA_DOMAIN_MAPPING.md) apply to separately authorized work. [Owner decisions](reviews/OWNER_PUBLICATION_DECISIONS.md)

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

The legacy run API remains available behind staff sessions. SQLite automatically migrates to v3. Tests verify an existing run, normalized evidence, account and report after upgrade. Use the checked backup command before migration. Restore a pre-upgrade backup into a fresh workspace before running an older checkout.

The repository keeps `main` as default at Sprint 1 baseline `1570acc8da5793a6e9fca977d8cdfd64e7e497f0`. The develop history includes owner-approved Sprint 2 at merge commit `9c9da20360a92b345dcb1955ad4dbab4e606cf37`. [Repository](https://github.com/Sleem13/GOTHI-Intelligence) · [Sprint 2 merge](https://github.com/Sleem13/GOTHI-Intelligence/pull/1) · [Integrated CI](https://github.com/Sleem13/GOTHI-Intelligence/actions/runs/47537664648)

Keep the demo on loopback and grant permitted synthetic units in the control center before using other accounts for scoped queries. The Copilot job result retains structured audit evidence, while raw questions remain ephemeral. [Sprint 3 release evidence](reviews/SPRINT_03_RELEASE_REPORT.md)

## Next-generation command workspace

Use Python 3.12 and Node 24 with the [existing startup commands](deployment/LOCAL_DEPLOYMENT.md). Provide explicit synthetic facility grants for non-admin accounts. The [Arabic walkthrough](demo/NEXT_GENERATION_DEMO_AR.md) covers the executive landing page; the older dashboard remains reachable from the main navigation. Run the new browser gate with `python -m scripts.rehearse_ui --next-generation --browser PATH_TO_CHROMIUM` after building the frontend.
