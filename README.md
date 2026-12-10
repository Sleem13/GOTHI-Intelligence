# GOTHI Intelligence | Proof of Value

**Governed Institutional Intelligence Platform**

المنظومة الذكية للتحليل المؤسسي ودعم اتخاذ القرار

Institutional Analytics • Governed Copilot • Evidence-Based Decision Support

The local synthetic PoV includes Arabic capacity analytics, a versioned KPI registry, deterministic intent routing, typed tool execution, a bounded runtime, evidence verification, Human-in-the-Loop reporting and role-based governance. Facility grants govern run access, evidence, reports, exports, alerts, command analytics and Copilot. Non-admin demo accounts need explicit facility assignments. [Authorization matrix](docs/security/FACILITY_AUTHORIZATION.md) SQLite files and local audit records remain editable by a privileged database operator.

[Executive UI gallery](docs/demo/SCREENSHOTS/ENTERPRISE_UI/README.md) · [Real-browser verification](docs/reviews/EXECUTIVE_EXPERIENCE.md)

## Run locally

### Quick Start on Windows (Recommended)

Double-click [`START_GOTHI.bat`](START_GOTHI.bat) in the repository root, or run the PowerShell launcher:

```powershell
.\scripts\start_local.ps1                 # Dev server: API 127.0.0.1:8000 + UI 127.0.0.1:5173
.\scripts\start_local.ps1 -Mode preview   # Production preview: API 127.0.0.1:8000 + UI 127.0.0.1:4173
.\scripts\start_local.ps1 -StopStale      # Safely stop stale GOTHI processes holding target ports
```

The launcher resolves its own repository root, displays active Git branch and commit SHA without discarding uncommitted work, validates Python/Node/npm dependencies, clears stale Vite caches on commit changes, verifies `http://127.0.0.1:8000/health` and `/v1/version`, opens the verified White & Gold dashboard, and shuts down cleanly on `Ctrl+C`. Check **الإعدادات والصلاحيات → عن المنصة** (or `GET /v1/version`) anytime to confirm frontend/backend build compatibility.

### Manual Startup

The local synthetic PoV on authoritative `main` (SQLite/PostgreSQL schema `v8`) publishes sanitized synthetic source and evidence on GitHub. It integrates the Agent-First Technical Office runtime (`/v2/agent/*`, 13 closed tools, Semantic Verifier `v2.2.0`, Knowledge Engine, and `UnifiedAnalyticalOutputContract`) with the verified Critical Care vertical slice. [Native setup and recovery](docs/deployment/LOCAL_DEPLOYMENT.md) · [Local runtime recovery report](LOCAL_RUNTIME_RECOVERY_REPORT.md) · [Phase 1B Medical Intelligence Report](PHASE_1B_MEDICAL_INTELLIGENCE_REPORT.md) · [Arabic executive walkthrough](docs/demo/EXECUTIVE_DEMO_SCRIPT_AR.md) · [Release evidence](docs/reviews/FINAL_RELEASE_REPORT.md)

Use Python 3.12 and Node.js 24 or a newer supported LTS version. The Python constraints and frontend lockfile record the dependencies used for verification.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt
python -m pytest -q
$env:GOTHI_BOOTSTRAP_ADMIN = 'demo-admin'
$secret = Read-Host 'Choose a new local demo password (14 to 128 characters)' -AsSecureString
$env:GOTHI_BOOTSTRAP_PASSWORD = [Net.NetworkCredential]::new('', $secret).Password
python -m uvicorn backend.gothi.api:app --host 127.0.0.1 --port 8000 --limit-concurrency 16 --no-access-log
Remove-Item Env:GOTHI_BOOTSTRAP_PASSWORD
```

On Linux or macOS use `python3.12 -m venv .venv` and `source .venv/bin/activate` before install. In Bash use `read -rsp 'Local demo password: ' demo_secret`, then prefix the Uvicorn command with `GOTHI_BOOTSTRAP_ADMIN=demo-admin GOTHI_BOOTSTRAP_PASSWORD="$demo_secret"` and unset `demo_secret` after startup. Bootstrap runs only when the database has no users. On subsequent starts use the existing account. In a second terminal, run the UI from the repository root.

```sh
npm --prefix frontend ci
npm --prefix frontend run dev
```

Sign in to the [local dashboard](http://127.0.0.1:5173/) with the bootstrap account. Choose **تحميل مجموعة العرض** to generate and store the 90-day demo. Open **جودة البيانات** to see quarantine issues, missing or invalid unit-days, and valid source rows. SQLite migrates existing data to v3 on startup and stores it under `%LOCALAPPDATA%/GOTHI-Intelligence/synthetic-runs.sqlite3` on Windows or `$XDG_DATA_HOME/GOTHI-Intelligence/synthetic-runs.sqlite3` (default `~/.local/share`) on Linux and macOS. Keep both processes on loopback. The built UI can also be served by `npm --prefix frontend run preview` on port 4173.

## Try a synthetic import

Save this text as a local UTF-8 CSV outside the repository. Open **إدارة البيانات** and choose **استيراد البيانات**, select the file, enter January 1–2, 2026 and select `DEMO-A` and `DEMO-B`. Keep the four default column names and confirm the synthetic-only attestation. Preview, then save and analyze.

```csv
unit,day,beds,occupied
DEMO-A,2026-01-01,100,50
DEMO-B,2026-01-01,10,10
DEMO-A,2026-01-02,0,0
DEMO-B,2026-01-02,7,8
```

The sample yields 3 valid unit-days out of 4, 60 occupied bed-days out of 110, and one quarantined row at source line 5. That gives **75% completeness** and **54.55% weighted occupancy**. On January 2, one unit reports a capacity of zero and its occupancy percentage is undefined.

## Try a report review

1. In **الإدارة**, use the bootstrap admin to create a separate reviewer account with a unique local password. Assign the reviewer the facilities covered by the report. An executive viewer also needs a grant covering the approved snapshot.
2. For an approval-ready run, use the CSV scenario above and correct the final row’s occupied count from 8 to 7 before preview and import. The original sample intentionally demonstrates a default blocking quality rule.
3. Open **مركز التقارير**, select the clean run, choose **إنشاء مسودة**, then choose **إرسال للمراجعة**.
4. Sign out and sign in as the reviewer. Open **المراجعة والاعتماد**, select **عرض الأدلة** and choose **اعتماد التقرير**. The executive viewer can now see the approved result. Download the snapshot via **تنزيل PDF** or **تنزيل Excel**.

See the [approval workflow](docs/workflows/REPORT_APPROVAL.md), [role matrix](docs/security/RBAC_MATRIX.md) and [synthetic benchmark](docs/evaluation/POV_BENCHMARK.md).

The upload contract accepts UTF-8 comma-separated CSV or a plain XLSX file with one visible worksheet. The first row must contain exactly four unique mapped headers. Header names use ASCII letters, digits, underscores, spaces or hyphens and must begin with a letter or underscore. Scope includes 1–90 calendar days and a subset of `DEMO-A`, `DEMO-B`, and `DEMO-C`. Counts are whole numbers from 0 to 1,000,000. Dates are ISO calendar dates or native midnight XLSX date cells. The limits are 1 MiB per file and 1,000 source lines after the header. See [SECURITY.md](SECURITY.md) for archive restrictions.

## Try the Copilot

1. Use **تحميل مجموعة العرض** to save the seeded run, then open **المساعد الذكي**.
2. Select a saved run, its period and authorized facilities. Choose **ما نسبة الإشغال المرجّح؟**, then **إرسال السؤال**. The full seeded period yields 74.63% weighted occupancy and 98.89% completeness. Open **مرجع الأدلة** and **ملخص التنفيذ والتحقق** to see the source and tool trace.
3. Use the language selector for English. Try a facility comparison, a data quality question or the status of a visible report version. To generate a draft, ask for it and use the separate confirmation button. The existing human review workflow applies.
4. Staff can open **مركز العمليات الذكية** to view versioned capabilities and execution history. Admins use the same screen to grant synthetic facilities to other accounts before they query scoped data.

The release uses deterministic routing. The experimental classifier is disabled in release configuration because its input includes only candidate codes and language. The historical Gemma transport exercise did not measure model language classification quality. The versioned corpus checks registered-phrase behavior and exact synthetic KPIs. The independent rc.1 holdout found 21/36 strict successes, including 7/16 in-scope questions and 1/6 answerable Egyptian Arabic questions. [Evaluation limits](docs/evaluation/EVALUATION_LIMITATIONS.md) · [Runtime](docs/architecture/AGENT_RUNTIME.md) · [Tool permissions](docs/security/TOOL_AUTHORIZATION_MATRIX.md)

## API

Browse the [local API index](http://127.0.0.1:8000/docs) or read the [OpenAPI contract](http://127.0.0.1:8000/openapi.json). The API index has no third-party assets.

| Method and path | Behavior |
| --- | --- |
| `GET /health`, `GET /ready`, `GET /v1/version` | Local availability, storage readiness, and non-sensitive build/runtime identity |
| `POST /v1/session/login`, `GET /v1/session`, `POST /v1/session/logout` | Local identity, session and CSRF |
| `POST /v1/demo/run` | Original stateless seed response |
| `POST /v1/runs/demo` | Create a persisted deterministic demo run |
| `POST /v1/imports/preview` | Validate and return totals plus the first 20 issues without creating a run |
| `POST /v1/runs/import` | Validate the supplied file again, analyze it, and store a new run |
| `GET /v1/runs` | List saved runs, most recent first |
| `GET /v1/runs/{id}` | Metrics, scope, timestamp, provenance, quality totals, and status events |
| `GET /v1/runs/{id}/{rows\|issues\|gaps}` | Paginated valid evidence, quarantine issue records, or unit-day gaps |
| `GET /v1/kpis` | Versioned definitions and active provisional thresholds |
| `GET/POST /v1/reports`, `GET /v1/reports/{id}/{version}` | Visible versions, draft creation and evidence |
| `POST /v1/reports/{id}/{version}/{submit\|revise}` | Author workflow |
| `POST /v1/reports/{id}/{version}/review/{changes\|approve}` | Separate reviewer decision |
| `GET /v1/reports/{id}/{version}/export/{pdf\|xlsx}` | Authorized local export |
| `GET /v1/alerts`, `POST /v1/alerts/{id}/acknowledge` | Provisional alerts and reviewer acknowledgment |
| `/v1/governance/users`, `/v1/governance/policy`, `/v1/governance/audit` | Local administration |
| `GET /v1/copilot/catalog`, `GET /v1/copilot/agents` | Authorized scope, provider and registered capabilities |
| `POST /v1/copilot/runs`, `GET /v1/copilot/runs/{id}` | Queue a bounded question and fetch its verified result |
| `GET /v1/copilot/runs`, `POST /v1/copilot/runs/{id}/cancel` | Paginated execution metadata and cancellation |
| `POST /v1/copilot/runs/{id}/confirm` | Explicitly confirm an authorized draft with `{"confirmed": true}` |
| `GET/PUT /v1/copilot/facilities/{actor_id}` | Admin-only synthetic facility grants |

Send the file as the raw request body with either `text/csv` or `application/vnd.openxmlformats-officedocument.spreadsheetml.sheet`. Both import routes require the `X-Gothi-Import` header containing JSON. For example, with the synthetic sample saved as `synthetic.csv`:

```powershell
$secret = Read-Host 'Local demo password' -AsSecureString
$credentials = @{
  username = 'demo-admin'
  password = [Net.NetworkCredential]::new('', $secret).Password
} | ConvertTo-Json -Compress
$auth = Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/v1/session/login `
  -ContentType 'application/json' -Body $credentials -SessionVariable gothiSession
Remove-Variable credentials, secret
$metadata = @{
  synthetic_only = $true
  scope = @{ start = '2026-01-01'; end = '2026-01-02'; expected_units = @('DEMO-A', 'DEMO-B') }
  mapping = @{ unit = 'unit'; day = 'day'; beds = 'beds'; occupied = 'occupied' }
} | ConvertTo-Json -Compress
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/v1/imports/preview `
  -ContentType 'text/csv' -Headers @{ 'X-Gothi-Import' = $metadata; 'X-Gothi-CSRF' = $auth.csrf } `
  -WebSession $gothiSession -InFile ./synthetic.csv
```

For paginated routes use `limit=1..100` and a zero-based `offset`. Errors use `error.code` and `error.message` for the upload, request validation, missing-run, and storage paths. Each successful create call creates a new ID, even when the same synthetic file is submitted twice.

## Check the implementation

```sh
python -m pip check
python -m pytest -q
npm --prefix frontend run lint
npm --prefix frontend run typecheck
npm --prefix frontend test
npm --prefix frontend run build
python -m scripts.evaluate_copilot
python -m scripts.evaluate_agent_phase1a
python -m scripts.evaluate_agent_phase1b
python -m scripts.demo_phase1b_critical_care
python -m scripts.benchmark_copilot
```

Report approvals are local demonstrations. [Roadmap](docs/PLAN.md) · [PoV specification](docs/POV_SPEC.md) · [Architecture decisions](docs/DECISIONS.md) · [Final release evidence](docs/reviews/FINAL_RELEASE_REPORT.md)

Project proposal and technical development — Dr. Muhammad Selim (د. محمد سليم). Supervision — Dr. Mohamed Gamal, Head of Department (د. محمد جمال، رئيس القسم).
