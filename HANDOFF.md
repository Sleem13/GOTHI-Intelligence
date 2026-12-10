# GOTHI Intelligence — Agent Continuation & Handoff Guide

**Last Updated:** 2026-12-10
**Active Phase C1 Branch:** `feature/critical-care-vertical-slice` (branched directly from integrated `origin/develop` at `ac6979ade389278dcc530bdf657591eebdf4a4f7`)
**Active Phase C1 Worktree Path:** `C:\Users\RA\.gemini\antigravity\scratch\GOTHI-Intelligence-phase-c1`
**Integrated `develop` Baseline (Owner-Merged):** `ac6979ade389278dcc530bdf657591eebdf4a4f7` (0 open PRs/drafts; superseded Draft PRs #7, #8, #9 retired; post-integration CI Run #46 `https://github.com/Sleem13/GOTHI-Intelligence/actions/runs/48494728162` **VERIFIED PASS** across Backend, Frontend, and PostgreSQL Migration)
**Verified Upstream Feature Branches (Preserved Untouched):**
- `feature/institutional-data-foundation` (`ac6979a`, CI Run #44 `success`, merged into `develop` by owner, at `C:\Users\RA\.gemini\antigravity\scratch\GOTHI-Intelligence-phase-b`)
- `feature/institutional-production-readiness` (`6f109cb`, CI Run #36 `success` on `8fcd5f7`)
- `feature/postgresql-serving-adapter` (`ed00037`, CI Run #40 `success`, 8/8 live PG tests PASS, at `C:\Users\RA\.gemini\antigravity\scratch\GOTHI-Intelligence`)
- `feature/institutional-phase-a-discovery` (`c4358e0`, CI Run #41 `success`, at `C:\Users\RA\.gemini\antigravity\scratch\GOTHI-Intelligence-phase-a`)
**Primary Checkout (Untouched):** `C:\Users\RA\OneDrive\Documents\GitHub\GOTHI-Intelligence` (on `codex/readme-executive-guide` with prior uncommitted WIP preserved)
**Stable Production Tag (Preserved):** `v0.1.0` (`b4ef947e982af67cc7e71cf40f6c24ae1e7325c6` on `main`)

---

## 1. Current Project Status

- **Repository Identity:** `Sleem13/GOTHI-Intelligence` (synthetic-only local Proof of Value progressing toward institutional operational readiness).
- **Protected & Upstream Branches (Not Modified):**
  - `main` (`b4ef947e982af67cc7e71cf40f6c24ae1e7325c6`, tag `v0.1.0`) — untouched.
  - `develop` (`ac6979ade389278dcc530bdf657591eebdf4a4f7`) — consolidated shared integration baseline including Phase 4/4.1, Phase 5.1 PostgreSQL serving, Phase A discovery, Phase B1 data foundation, and Checkpoint B2 White & Gold redesign + official terminology. Zero open PRs or drafts.
- **Feature Worktree State:**
  - Branched cleanly from integrated readiness commit `c15542f` into `feature/institutional-production-readiness`.
  - Python 3.12 virtualenv installed at `.venv` (`requirements-dev.txt` + `constraints.txt`).
  - Node.js 26.1.0 / npm 12.1.0 frontend dependencies installed via `npm --prefix frontend ci`.
  - All 11 sequential Phase 4.1 verification gates passed (see Section 6).
- **Data Classification Notice:**
  - Every fixture, projection, dashboard, and export in this repository operates strictly on **synthetic demonstration data** (`data_classification: "synthetic_demonstration"`). No real patient records, institutional operational files, or secrets exist in tracked files or tests.

---

## 2. Architecture Decisions

Existing ADRs (`ADR-001` through `ADR-019`) remain intact in `docs/DECISIONS.md`. Four new decisions were recorded for Phases 3, 4, and 4.1:

- **ADR-020 — Deterministic executive performance analytics and non-fabricated thresholds (`backend/gothi/performance.py`).**
- **ADR-021 — Bilingual Arabic (RTL) / English (LTR) UI (`frontend/src/i18n.tsx`) and Executive Export Studio (`studio_contract.py`, `studio_api.py`, `studio_render.py`).**
- **ADR-022 — Zero-dependency Arabic PNG contextual shaping (`backend/gothi/arabic_shape.py`) with Presentation Forms-B, Lam-Alef ligatures, bracket mirroring, and LTR run preservation (including `%` and negative numbers like `-12.35`).**
- **ADR-023 — Sequential full-suite release-candidate verification (`scripts/run_phase41_regression.py`), independent integrity audit (`scripts/verify_phase41_integrity.py`), synthetic scale benchmarking (`scripts/benchmark_scale.py`), SHA-256 artifact manifest (`ACCEPTANCE_ARTIFACT_MANIFEST.json`), and multi-agent GitHub continuity.**
- **ADR-024 — Dual-backend SQLite/PostgreSQL serving persistence (`backend/gothi/db_adapter.py`, `backend/gothi/postgres_store.py`, `backend/gothi/storage.py`) with `psycopg_pool`, advisory-locked v1–v4 migrations & staging rollback, PostgreSQL append-only audit triggers, and synthetic SQLite→PostgreSQL serving transfer.**
- **ADR-025 — Phase A sanitized institutional discovery boundary (`feature/institutional-phase-a-discovery`, `c4358e0`, CI Run #41 `success`).**
- **ADR-026 — Phase B1 shared `RunStore` protocol, explicit dialect-specific `v5` SQL migrations, database-backed Facility/Alias Registry, hardened Excel intake, and scoped `REC-CC-01` reconciliation (`feature/institutional-data-foundation`, `821af10`).**
- **ADR-027 — Checkpoint B2 product refocusing & simplified 6+2 business navigation.**
- **ADR-028 — Premium White & Gold Institutional Design System (`#B89A50`/`#8C6B26`/`#6D5117`/`#FFFFFF`/`#FAF9F6`/`#25282D`), official `الملاحظات`/`Observations` terminology registries (`backend/gothi/terminology.py`, `frontend/src/terminology.ts`), White & Gold report exports (`studio_render.py`, `exporting.py`), and 4-viewport visual acceptance (`VISUAL_ACCEPTANCE_REPORT.md`).**
- **ADR-029 — Phase C1 Critical Care Vertical Slice (`feature/critical-care-vertical-slice`, `bbe4c2d`).**
- **ADR-030 — Local Runtime Recovery, Reliable Windows Launcher (`START_GOTHI.bat`, `scripts/start_local.ps1`), Dynamic Build Identity (`GET /v1/version`, `BuildIdentityPanel.tsx`), and Modular Read-Only Google Drive Source Provider (`backend/gothi/source_providers.py`, `/v2/sources/*`, unified Data Hub `رفع ملف محلي` / `استيراد من Google Drive`).**

---

## 3. Completed Tasks

- [x] **Context Recovery & Baseline Verification:** Verified local/remote refs, confirmed PR #6 merged into `develop`, verified `v0.1.0` untouched, verified clean baseline.
- [x] **Backend Executive Performance Analytics:** Created `backend/gothi/performance.py`, wired additively into `backend/gothi/command_api.py`, and added acceptance tests in `tests/test_performance.py`.
- [x] **Frontend Interactive Executive Charts:** Created `frontend/src/performanceMetrics.ts`, `frontend/src/PerformanceAnalytics.tsx`, `frontend/src/performanceAnalytics.css`, and integrated into `frontend/src/CommandWorkspace.tsx`. Added unit/component tests (`performanceMetrics.test.ts`, `PerformanceAnalytics.test.tsx`).
- [x] **Bilingual Executive Export Studio (Excel, PDF, PPTX, SVG, PNG):** Upgraded `backend/gothi/studio_contract.py`, `backend/gothi/studio_api.py`, `backend/gothi/studio_render.py`, `frontend/src/studioLayout.ts`, and `frontend/src/ReportingStudio.tsx`. Added bilingual export acceptance tests in `tests/test_studio.py` and layout tests in `frontend/src/studioLayout.test.ts`.
- [x] **Arabic & English Localization + Accessibility Hardening:** Added `frontend/src/i18n.tsx`, language switchers in `frontend/src/App.tsx` and `frontend/src/SessionGate.tsx`, localized ALL application views (`Dashboard.tsx`, `ImportView.tsx`, `QualityView.tsx`, `Governance.tsx`, `Reporting.tsx`, `Geography.tsx`, `AgentControl.tsx`, `ui.tsx`, `ReportCharts.tsx`), added `prefers-reduced-motion` support and `.icon` sizing in `command.css`, and expanded `frontend/src/i18n.test.tsx`.
- [x] **Arabic PNG Shaping:** Added pure-Python Presentation Forms-B shaper (`backend/gothi/arabic_shape.py`) and fixed trailing `%` and negative-number (`-12.35`) edge cases with regression tests in `tests/test_studio.py`.
- [x] **Real-Browser Rehearsals & Export Acceptance Package:** Ran `scripts/rehearse_ui.py --next-generation`, `scripts/rehearse_studio.py`, and `scripts/rehearse_acceptance.py` in Chrome across Arabic RTL and English LTR (`1920×1080`, `1440×900`, `1366×768`, `768×1024`), captured 16 screenshots with 0 serious WCAG violations and 0 px horizontal overflow, generated and verified 10 bilingual exports (`docs/demo/ACCEPTANCE/exports/`), visually inspected PDFs and PNGs, and authored `INSTITUTIONAL_ACCEPTANCE_REPORT.md`, `PRODUCTION_READINESS_MATRIX.md`, and `UI_UX_VALIDATION_REPORT.md`.
- [x] **Phase 4.1 Release Candidate Assurance:** Completed 6-worktree audit (`WORKTREE_RECONCILIATION_REPORT.md`), independent analytics/export/Arabic-shaping integrity audit (`scripts/verify_phase41_integrity.py`), synthetic 10→100 facility scale benchmark (`scripts/benchmark_scale.py`, `PERFORMANCE_BENCHMARK_REPORT.md`), 11-gate sequential final-commit regression (`scripts/run_phase41_regression.py`), SHA-256 artifact manifest (`ACCEPTANCE_ARTIFACT_MANIFEST.json`), desktop Office checklist (`OFFICE_MANUAL_ACCEPTANCE_CHECKLIST.md`), institutional infrastructure blueprint (`INSTITUTIONAL_INFRASTRUCTURE_PLAN.md`), and release candidate package (`RELEASE_CANDIDATE_REPORT.md`).
- [x] **Phase 4.2 Unified Integration Traceability:** Verified PRs #7, #8, #9 are direct Git ancestors of `8fcd5f7`, recorded independently confirmed GitHub Actions Run #36 (`success`), and authored `PR_INTEGRATION_TRACEABILITY_MATRIX.md` (committed & pushed at `6f109cb`).
- [x] **Phase 5.1 PostgreSQL Serving Persistence (`feature/postgresql-serving-adapter`):** Implemented `db_adapter.py`, `postgres_store.py` (`psycopg_pool`, thread-safe `open`/`close`/`pool_stats`, advisory-locked v1–v4 migrations & rollback, append-only audit triggers), startup-failure cleanup in `api.py`, dialect normalization across existing modules, `migrate_sqlite_to_postgres_serving.py`, `docker-compose.postgres.yml`, tracked `.env.postgres.example`, `tests/test_postgres_serving.py`, `scripts/benchmark_postgres_vs_sqlite.py`, `docs/deployment/POSTGRESQL_SERVING.md`, and live PostgreSQL CI verification in `.github/workflows/ci.yml`.
  - **CI Run #38 Remediation (`a432994` → `0bc5862`, `https://github.com/Sleem13/GOTHI-Intelligence/actions/runs/47888901168`):** Diagnosed `psycopg_pool.PoolClosed` + `RuntimeError: cannot join current thread` in `postgres-migration` job: (1) test/benchmark harnesses entered concurrent `with TestClient(app)` blocks that repeatedly triggered FastAPI lifespan shutdown and closed the shared pool while sibling threads were active; (2) `PostgresRuns._ensure_pool`/`close` lacked a `threading.Lock`; and (3) `api.py` lifespan did not close the pool if startup failed after `runs.migrate()`. Fixed all three defects, switched concurrent integration tests and benchmark harness to a single loopback `uvicorn` ASGI lifespan with independent `_LoopbackClient` workers, and added regression tests.
  - **CI Run #39 Remediation (`0bc5862`, `https://github.com/Sleem13/GOTHI-Intelligence/actions/runs/47892531069`):** Fixed two targeted CI failures: (1) replaced case-sensitive `dict(resp.headers.items())` in `_LoopbackClient` (both `tests/test_postgres_serving.py` and `scripts/benchmark_postgres_vs_sqlite.py`) with RFC 9110 case-insensitive `_CaseInsensitiveHeaders` + regression test `test_loopback_client_headers_are_case_insensitive`; (2) removed direct `import psycopg_pool` in `test_postgres_store_pool_creation_and_close_are_thread_safe` using `monkeypatch.setitem(sys.modules, "psycopg_pool", ...)` so SQLite-only CI passes without `requirements-postgres.txt`. Verified both SQLite-only (`7 passed, 1 skipped`) and full backend (`98 passed, 1 skipped`). Live PostgreSQL integration & side-by-side benchmark remain **pending remote CI verification** on the pushed commit.
- [x] **Checkpoint B1 — Institutional Data Foundation (`feature/institutional-data-foundation`, `821af10`):** Reconciled `ed00037` + `c4358e0` at `1bdd684`; implemented `RunStore` protocol, dialect-specific `v5` SQLite/PostgreSQL migrations + rollback, database-backed Facility/Alias Registry + `facility_grants_v2`, hardened Excel intake (`institutional_intake.py`), governed `REC-CC-01` reconciliation (`institutional_reconciliation.py`), `/v2/*` API, and bilingual Institutional Data Hub UI.
- [x] **Checkpoint B2 — Premium White & Gold Institutional Upgrade & Official Terminology Revision (`feature/institutional-data-foundation`):** Audited all 21 former views (`FEATURE_DISPOSITION_MATRIX.md`), simplified navigation to 6 business + 2 supporting workspaces + contextual Copilot + working global workspace search, replaced Navy theme with Premium White & Gold institutional theme (`#FFFFFF`/`#FAF9F6`/`#B89A50`/`#8C6B26`/`#6D5117`/`#25282D`) featuring white sidebar, authentic GOTHI emblem, Technical Office identity, bottom analytical Copilot card, grouped comparison chart, capacity donut, facility cross-filter bars, sparklines, and executive observations list; replaced user-facing `السلبيات`/`Negative Findings` with official `الملاحظات`/`Observations` across frontend, backend, exports, and active docs via centralized `terminology.py`/`terminology.ts` + regression tests; upgraded `.xlsx`, `.pdf`, `.pptx`, `.svg`, and `.png` report renderers to White & Gold; authored `INSTITUTIONAL_TERMINOLOGY.md` and `VISUAL_ACCEPTANCE_REPORT.md`. Verified across `1920×1080`, `1440×900`, `1366×768`, and `768×1024` in real Chrome (0 px overflow, 0 WCAG 2.1 AA violations), plus `rehearse_ui --visual`, `rehearse_studio`, `rehearse_phase_b`, 15 Vitest files (38 tests), and full backend pytest suite.
- [x] **Phase C1 — Critical Care Vertical Slice (`feature/critical-care-vertical-slice`):** Implemented additive dialect-specific `v6` migrations (`sql/sqlite/v6_critical_care.sql`, `sql/postgres/v6_critical_care.sql`, `v6_critical_care_rollback.sql`), 13 provisional Critical Care KPI definitions, deterministic KPI engine (`backend/gothi/critical_care_kpis.py`), single-snapshot White & Gold `.xlsx`/`.pdf`/`.pptx` exports (`backend/gothi/critical_care_export.py`), versioned `/v2/critical-care/*` API (`backend/gothi/critical_care_api.py`), live White & Gold Critical Care Dashboard UI (`frontend/src/CriticalCareDashboard.tsx`, `criticalCareApi.ts`) with interactive Facility × Specialty heatmap, Cell-Level Provenance `<dialog>`, historical trends, financial coverage donut, and official 4-category observations with two-person approval. Verified `0.00`-tolerance golden oracle parity (`tests/test_critical_care_phase_c1.py`), `114 passed, 1 skipped` (live PG runs on CI) backend pytest, `16/16` frontend Vitest files (`39/39` tests), and 4-viewport Chrome visual acceptance (`scripts/rehearse_phase_c1.py`, 5 screenshots, 0 px overflow, 0 serious WCAG violations, 0 deprecated terms) plus zero regressions on `rehearse_b2_redesign`, `rehearse_phase_b`, `rehearse_ui --visual`, and `rehearse_studio`.
- [x] **Local Runtime Recovery, Windows Launcher, Build Identity & Modular Google Drive Source Provider (`feature/critical-care-vertical-slice`):** Diagnosed outdated local UI root cause (OneDrive checkout on Dec 6 `codex/readme-executive-guide` `5300f95` + stale Vite PID `7712` on port `5173`), fast-forwarded local `develop` ref to `ac6979a`, stopped only stale Vite PIDs while preserving uncommitted `M README.md` untouched, delivered `START_GOTHI.bat` + `scripts/start_local.ps1`, implemented `GET /v1/version` + `BuildIdentityPanel.tsx`, built modular `SourceProvider` abstraction (`backend/gothi/source_providers.py`, `.env.gdrive.example`, `/v2/sources/*`) with honest `not_configured`/`mock_connected`/`access_unavailable`/`auth_expired` states and unified Data Hub two-source UI (`رفع ملف محلي` + `استيراد من Google Drive`), verified live launcher runtime on `127.0.0.1:8000` + `127.0.0.1:5173` with 5 fresh Chrome screenshots (`docs/demo/RUNTIME_RECOVERY/screenshots/`), and authored `LOCAL_RUNTIME_RECOVERY_REPORT.md` + `SOURCE_PROVIDER_ARCHITECTURE.md` + `GOOGLE_DRIVE_INTEGRATION_SPEC.md` + `DATA_SYNCHRONIZATION_POLICY.md`.
- [x] **Documentation & Multi-Agent Continuity Synchronized:** Updated `README.md`, `AGENTS.md`, `docs/deployment/LOCAL_DEPLOYMENT.md`, `docs/PLAN.md`, `docs/DECISIONS.md` (`ADR-020`–`ADR-030`), `docs/institutional/IMPLEMENTATION_BACKLOG.md`, `docs/institutional/CRITICAL_CARE_PILOT_ACCEPTANCE.md`, `PRODUCTION_READINESS_MATRIX.md`, `PHASE_C1_ACCEPTANCE_REPORT.md`, `LOCAL_RUNTIME_RECOVERY_REPORT.md`, and this `HANDOFF.md`.

---

## 4. Pending Tasks

- [ ] **Open Draft PR targeting `develop` & Verify Remote GitHub Actions CI:** After `feature/institutional-production-readiness` is pushed to `origin`, open Draft PR against `develop` (using the specification in `RELEASE_CANDIDATE_REPORT.md`), verify remote CI on the exact final commit SHA, and create the 5 tracked GitHub Issues listed in `RELEASE_CANDIDATE_REPORT.md`.
- [ ] **Visual Office/LibreOffice Inspection of `.xlsx`/`.pptx` (`NOT VERIFIED`):** LibreOffice (`soffice`) and desktop Office are not installed on this host; complete `OFFICE_MANUAL_ACCEPTANCE_CHECKLIST.md` on a desktop workstation.
- [ ] **Reconcile Existing Uncommitted WIP in Other Worktrees (Owner Decision):**
  - `C:\Users\RA\OneDrive\Documents\GitHub\GOTHI-Intelligence` (`codex/readme-executive-guide`) has uncommitted README/emblem/pytest.ini edits.
  - `C:\Users\RA\.codex\worktrees\reporting-studio\GOTHI-Intelligence` has uncommitted `scripts/benchmark_studio.py`, `docs/demo/STUDIO/`, and port-selection improvements in `scripts/rehearse_studio.py`.
- [ ] **Institutional Production Prerequisites (`BLOCKED BY INSTITUTIONAL DEPENDENCY`):** See `PRODUCTION_READINESS_MATRIX.md` and `INSTITUTIONAL_INFRASTRUCTURE_PLAN.md` (live PostgreSQL serving adapter, IdP/SSO, external immutable audit sink, TLS/reverse proxy, ratified KPI/RBAC dictionary, institutional load test, and owner merge approval).

---

## 5. Known Issues & Limitations

- **Git TLS on Windows Sandbox Proxy:** Standard `git fetch` / `git push` on Windows fails with `schannel: SEC_E_UNTRUSTED_ROOT` when routed through a local TLS-inspecting proxy; use `git -c http.sslBackend=openssl ...` so Git honours the environment's `GIT_SSL_CAINFO` CA bundle.
- **SQLite Concurrent Write Contention:** Local 8-thread concurrent `/v1/command/view` benchmark showed `0` errors but `1,071.63 ms` p95 latency due to SQLite write-lock contention on `command.view` audit inserts (`PERFORMANCE_BENCHMARK_REPORT.md`); institutional serving requires the PostgreSQL adapter (`INSTITUTIONAL_INFRASTRUCTURE_PLAN.md`).
- **Legacy v3 Snapshots Without Observations:** Older approved snapshots migrated from v3 lack per-row observations; `performance.py` gracefully returns empty `matrix.rows` and `weekday_profile` while populating `scorecards` from marginal facility metrics.
- **`.gitignore` Export Policy:** `.pdf` and `.xlsx` files under `docs/demo/ACCEPTANCE/exports/` are excluded by `.gitignore` by design; all 10 exports are verified locally and reproducible via `python -m scripts.rehearse_acceptance` (see `ACCEPTANCE_ARTIFACT_MANIFEST.json`).

---

## 6. Executed Verification Results (Phase 4.1 Sequential Run)

All 11 gates were executed sequentially in one uninterrupted run (`scripts/run_phase41_regression.py`, raw summary in `docs/demo/ACCEPTANCE/phase41_regression_summary.json`) inside `C:\Users\RA\.gemini\antigravity\scratch\GOTHI-Intelligence` on Python 3.12.10 (`.venv`) and Node.js v26.1.0:

| Check | Command | Duration | Result |
| --- | --- | --- | --- |
| Python dependency integrity | `.\.venv\Scripts\python.exe -m pip check` | `1.76s` | **VERIFIED PASS** — `No broken requirements found.` |
| Backend full test suite | `.\.venv\Scripts\python.exe -m pytest -q` | `180.24s` | **VERIFIED PASS** — **91 passed** in `176.47s` |
| Copilot deterministic evaluation | `.\.venv\Scripts\python.exe -m scripts.evaluate_copilot` | `11.11s` | **VERIFIED PASS** — **98/98 passing**, 38 numeric, 312 verified values, 0 failures |
| Independent integrity audit | `.\.venv\Scripts\python.exe -m scripts.verify_phase41_integrity` | `1.69s` | **VERIFIED PASS** — analytics, Excel formula safety, PPTX bounds, 7 Arabic shaping cases |
| Frontend lint | `npm --prefix frontend run lint` | `12.56s` | **VERIFIED PASS** — 0 errors, 0 warnings |
| Frontend typecheck | `npm --prefix frontend run typecheck` | `10.02s` | **VERIFIED PASS** — 0 errors (`tsc --noEmit`) |
| Frontend unit & UI tests | `npm --prefix frontend test` | `31.17s` | **VERIFIED PASS** — **12 test files passed, 31 tests passed** |
| Frontend production build | `npm --prefix frontend run build` | `1.86s` | **VERIFIED PASS** — built in `457 ms` |
| Official UI Chrome rehearsal | `.\.venv\Scripts\python.exe -m scripts.rehearse_ui --next-generation ...` | `46.75s` | **VERIFIED PASS** — 16 steps, 6 viewports, 37 axe scans, 0 page errors |
| Official Studio Chrome rehearsal | `.\.venv\Scripts\python.exe -m scripts.rehearse_studio ...` | `31.56s` | **VERIFIED PASS** — authorized preview, native deck download, mobile, accessibility |
| Phase 4 bilingual acceptance | `.\.venv\Scripts\python.exe -m scripts.rehearse_acceptance ...` | `63.39s` | **VERIFIED PASS** — 16 AR/EN screenshots (4 viewports), 0 serious axe violations, 0 px overflow, 10 exports verified |

---

## 7. Relevant Commits & Branches

- `b4ef947` (`main`, tag `v0.1.0`): First stable local synthetic executive release (preserved).
- `4f98ba2` (`feature/next-generation-command-center`): Verified desktop/mobile command workflows (merged into `develop` via PR #6 `09d0310`).
- `31c4ac5` (`feature/institutional-operational-readiness`, Draft PR #7): Facility grant enforcement, approval sealing, PostgreSQL migration rehearsal.
- `688248a` (`feature/advanced-visual-intelligence`, Draft PR #8): Visual analytics lenses, emblem, printable provenance.
- `2daec85` (`feature/reporting-presentation-studio`, Draft PR #9): Initial Reporting Studio jobs and exporters.
- `c15542f` (detached `integrated-readiness-gate`): Local integration merge combining `develop` + PRs #7, #8, #9.
- `4b65ef1` (`feature/institutional-production-readiness`): Phase 3 executive analytics, interactive charts, bilingual Studio exporters, initial i18n.
- `5f44d62` (`feature/institutional-production-readiness`): Phase 4 full bilingual UI localization, Arabic PNG shaper, real-browser QA, WCAG/visual remediations.
- `8fcd5f7` (`origin/feature/institutional-production-readiness`): Phase 4.1 release candidate assurance, `-12.35` shaping fix, synthetic scale benchmark, 11-gate sequential regression, SHA-256 manifest, and multi-agent GitHub handoff. **Independently confirmed GitHub Actions `Sprint checks` Run #36: `success` (https://github.com/Sleem13/GOTHI-Intelligence/actions/runs/47883924230).**
- Phase 4.2 (`PR_INTEGRATION_TRACEABILITY_MATRIX.md`, `6f109cb`): Confirmed PRs #7, #8, #9 are direct Git ancestors of `8fcd5f7` and documented full capability traceability + unified Draft PR description.
- Phase 5.1 (`origin/feature/postgresql-serving-adapter`, `ed00037`): Dual-backend SQLite/PostgreSQL serving persistence (`db_adapter.py`, `postgres_store.py`). **Independently confirmed GitHub Actions Run #40 (`success`, https://github.com/Sleem13/GOTHI-Intelligence/actions/runs/47894577703):** Backend PASS, Frontend PASS, live PostgreSQL 8/8 PASS, pg_dump/pg_restore PASS, 32/32 audit completeness (synthetic 4-core Linux benchmark recorded in `PRODUCTION_READINESS_MATRIX.md` and `PHASE_B_ACCEPTANCE_REPORT.md`). Preserved untouched.
- Phase A (`origin/feature/institutional-phase-a-discovery`, `c4358e0`): **Independently confirmed GitHub Actions Run #41 (`success`, https://github.com/Sleem13/GOTHI-Intelligence/actions/runs/48408534621)** — all 3 CI jobs passed. Preserved untouched.
- **Phase B (`feature/institutional-data-foundation`, integration baseline `1bdd6848f8002c2b07f4ee0207469a23cd4ba7db`):** Reconciled `ed00037` + `c4358e0`; added shared `RunStore` protocol & `BaseRunStore`; explicit dialect-specific `v5` migrations (`sql/sqlite/v5_foundation.sql`, `sql/postgres/v5_foundation.sql`, `v5_foundation_rollback.sql`); database-backed Facility/Alias Registry & `facility_grants_v2` (`institutional_registry.py`); hardened multi-sheet institutional Excel intake (`institutional_intake.py`); governed REC-CC-01 reconciliation (`institutional_reconciliation.py`); versioned `/v2/*` API (`institutional_api.py`); bilingual Institutional Data Hub UI (`InstitutionalDataHub.tsx`); comprehensive backend/frontend/Chrome acceptance checks (`PHASE_B_ACCEPTANCE_REPORT.md`).

---

## 8. Next Implementation Steps for Resuming Agents (Gemini / Codex / Claude)

1. **Confirm Phase C1 Remote CI Gate (`feature/critical-care-vertical-slice`):** Verify all 3 GitHub Actions jobs (`backend`, `frontend`, and live `postgres-migration` executing `v6` forward migration, `v6→v5` rollback, and `/v2/critical-care/kpis` live PostgreSQL checks) succeed on the pushed commit SHA.
2. **Owner Review of Phase C1 Acceptance Package (`PHASE_C1_ACCEPTANCE_REPORT.md`):** Review golden oracle verification, synthetic White & Gold Critical Care dashboard screenshots (`docs/demo/PHASE_C1/screenshots/`), and ratify provisional Critical Care KPI definitions before merging `feature/critical-care-vertical-slice` into `develop`.
3. **Phase C2 — Executive Overview Connected to Approved `/v2` Snapshots:** Connect `ExecutiveOverview.tsx` to live approved Critical Care snapshots alongside backward-compatible `/v1` approved reports, adding monthly facility submission matrix without fabricating unavailable domains.
4. **Phase C3 — Hospital Clarifications & Editable `.docx` Official Report:** Add `facility_contributor` clarification replies, follow-up tracking in `التقارير والمتابعة`, and editable Word (`.docx`) output bound to the same sealed `calculation_snapshot_id`.
5. **Preserve Protected Branches & Worktrees:** Never merge into `develop` or `main` without explicit owner sign-off; preserve `codex/readme-executive-guide`, `feature/postgresql-serving-adapter`, `feature/institutional-phase-a-discovery`, `feature/institutional-data-foundation`, and `.codex/worktrees/*` intact.
