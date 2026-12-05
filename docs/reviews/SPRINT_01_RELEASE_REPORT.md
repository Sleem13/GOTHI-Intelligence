# Sprint 1 release report

- **Decision** CONDITIONAL PASS.
- **Review date** December 5, 2026, Africa/Cairo.
- **Branch** `codex/sprint-01-release-review`.
- **Application commit verified** `50edc15d7c3b3536d9e889b08424b37552c85db7`.

## Decision and conditions

The local synthetic PoV passed its functional and security checks after remediation. The first remote run passed its functional checks and exposed a gap in Python audit coverage. This report preserves the initial conditional decision. Release finalization requires a successful run with explicit dependency checks. The evidence provides no approval for shared or institutional use.

## Evidence and changes

- [Functional review](SPRINT_01_FUNCTIONAL_REVIEW.md) records independent KPI arithmetic, live CSV and XLSX checks, runtime behavior, exact test commands and browser screenshots.
- [Security review](SPRINT_01_SECURITY_REVIEW.md) records dependency checks, Git and ignore inspection, the live CORS and upload-deadline probes, data-retention tests and residual risks.
- [Acceptance matrix](SPRINT_01_ACCEPTANCE_MATRIX.md) maps verified and deferred areas against the original implementation instructions.
- [Handover](../HANDOVER.md) records local startup, endpoints, repository structure and the Sprint 2 backlog.

There were 24 backend and 3 frontend tests at baseline. The completed review runs passed 27 backend and 6 frontend tests, with frontend lint, type checking and production build green. The live browser completed the seeded demo, CSV/XLSX preview and save, reload, and source evidence. The independent weighted occupancy checks matched 74.63%, 62.50% and 54.55%, respectively.

Commit `50edc15` fixes XLSX error-cell handling, misleading header feedback, cross-origin sharing in Vite and ignore coverage for workbook and database sidecar files. It preserves the FastAPI contracts, KPI definitions, deterministic execution and SQLite schema.

## Remote release gate

The authenticated account and repository owner were `Sleem13`. The signed-in GitHub page and General Settings confirmed [repository privacy](https://github.com/Sleem13/GOTHI-Intelligence/settings). The GitHub connector returned 404 for the private repository, so the signed-in browser provided the visibility and Actions evidence. Before pushing, the working tree was clean. The preflight examined four reachable commits, 49 unique tracked paths and 69 unique blobs. The only binary assets were the three verified screenshots of synthetic records. The inspection found no raw dataset, local database, institutional document or credential-pattern match. The single workflow had read-only repository permissions, disabled persisted checkout credentials, and contained no deployment or upload step.

The authorized push created [`codex/sprint-01-release-review`](https://github.com/Sleem13/GOTHI-Intelligence/tree/codex/sprint-01-release-review) at [`0171fb09db8ad62539bce73197733a139bbc19be`](https://github.com/Sleem13/GOTHI-Intelligence/commit/0171fb09db8ad62539bce73197733a139bbc19be). GitHub made that first branch the default. `git ls-remote --symref origin HEAD 'refs/heads/*' 'refs/tags/*'` confirmed that `HEAD` points to it and that it is the sole remote branch, with no tags.

| Remote check | Result |
| --- | --- |
| [Sprint checks, run 1](https://github.com/Sleem13/GOTHI-Intelligence/actions/runs/47530397909) | Success on the authorized push |
| [Backend job](https://github.com/Sleem13/GOTHI-Intelligence/actions/runs/47530397909/job/145706042144) | Success. Dependency installation passed and all 27 tests passed. |
| [Frontend job](https://github.com/Sleem13/GOTHI-Intelligence/actions/runs/47530397909/job/145706042452) | Success. Lockfile install, lint, type checking, six tests and production build passed. The install audited 236 packages and reported zero vulnerabilities. |
| Python dependency audit | Absent from the pushed workflow. Local `python -m pip check` and pip-audit 2.10.1 against `constraints.txt` passed with no known vulnerabilities. |

The finalization workflow adds a Python dependency consistency check, an isolated audit of the pinned Python set, and a dedicated npm audit. The local `npm --prefix frontend audit --audit-level=low` reported zero vulnerabilities. The finalization workflow pins Node.js 24 releases of [checkout](https://github.com/actions/checkout/releases/tag/v7.0.1), [setup-python](https://github.com/actions/setup-python/releases/tag/v7.1.0), and [setup-node](https://github.com/actions/setup-node/releases/tag/v7.2.0) on the [Ubuntu 24.04 hosted runner](https://github.com/actions/runner-images/blob/main/images/ubuntu/Ubuntu2404-Readme.md).

With subsequent authorization, release finalization passed both remote jobs at `1570acc8da5793a6e9fca977d8cdfd64e7e497f0`, including Python dependency consistency, the Python and JavaScript audits, backend and frontend tests, frontend lint, type checking and build. Local and remote `main` and `develop` were fast-forwarded to that SHA. GitHub now defaults to `main`. The current plan cannot enforce rulesets on this private repository. [Complete remote gate](https://github.com/Sleem13/GOTHI-Intelligence/actions/runs/47532455750)
