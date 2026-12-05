# GOTHI Intelligence Sprint 1 handover

Use synthetic aggregate data only. This local PoV leaves official reporting and user access controls to later work. Read the [release report](reviews/SPRINT_01_RELEASE_REPORT.md) before distributing code or starting the next sprint.

## Local startup from the repository root

Use Python 3.12 and Node.js 24 or a newer supported LTS. On Windows PowerShell:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt
python -m pip check
python -m pytest -q
python -m uvicorn backend.gothi.api:app --host 127.0.0.1 --port 8000 --limit-concurrency 16 --no-access-log
```

On Linux/macOS, the first two commands are `python3.12 -m venv .venv` and `source .venv/bin/activate`. In a second terminal:

```sh
npm --prefix frontend ci
npm --prefix frontend run lint
npm --prefix frontend run typecheck
npm --prefix frontend test
npm --prefix frontend run build
npm --prefix frontend run dev
```

Open [the development dashboard](http://127.0.0.1:5173/), select the synthetic demo and check the run history and quality views. For the built UI, use `npm --prefix frontend run preview` and open [the local preview](http://127.0.0.1:4173/). Use those documented browser ports for normal writes. Restart any stale processes before validating changed code. Local SQLite lives under `%LOCALAPPDATA%/GOTHI-Intelligence/` on Windows or `$XDG_DATA_HOME/GOTHI-Intelligence/` (default `~/.local/share/GOTHI-Intelligence/`) on Linux/macOS. The gate used a separate temporary DB injected into `create_app(path)`.

## API and repository structure

| Endpoint | Purpose |
| --- | --- |
| `GET /health`, `GET /docs`, `GET /openapi.json` | Health and offline API contract |
| `POST /v1/demo/run` | Original deterministic stateless seed |
| `POST /v1/runs/demo` | Persist and analyze the generated seed |
| `POST /v1/imports/preview` | Validate CSV/XLSX without storing a run |
| `POST /v1/runs/import` | Validate and persist a new run |
| `GET /v1/runs`, `GET /v1/runs/{id}` | Paginated history or details with metrics and audit events |
| `GET /v1/runs/{id}/rows`, `/issues`, `/gaps` | Paginated normalized source rows, quality issues and coverage gaps |

The upload header, media types and a baseline CSV sample are in [README.md](../README.md).

```text
backend/gothi/           API, contracts, intake, deterministic analytics, workflow and SQLite storage
frontend/               Vite setup, React dashboard, import/quality views, lockfile and tests
tests/                  Backend core, API, persistence and release-gate regressions
docs/                   PoV specification, roadmap, architecture decisions and handover
docs/reviews/            Functional, security, acceptance and release evidence
docs/reviews/evidence/   Three synthetic-only browser screenshots
.github/workflows/      Backend and frontend CI
```

Review branch is `codex/sprint-01-release-review`. The verified application is `50edc15`. The private `origin` exists under `Sleem13` and was empty at review. Neither the original Sprint 1 branch nor the review branch has been published by this gate.

## Recommended Sprint 2 backlog

1. Version a report draft linked to immutable run and source evidence. Show the scope, denominators, quality exclusions and review status.
2. Define human reviewer roles and persist decisions with actor attribution, version and UTC timestamp. Keep any official approval decision human.
3. Build a safe local export. Add spreadsheet formula-injection tests before enabling spreadsheet output.
4. Specify access, retention and audit protections before any shared environment. Obtain institutional approval and verify real KPI definitions before handling any institutional data.
5. Extend synthetic evaluation with issue-level precision/recall, a larger KPI gold set and reproducible resource and paired timing measurements.
