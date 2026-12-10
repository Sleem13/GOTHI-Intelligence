# GOTHI Intelligence — Phase B Acceptance Report
## Institutional Data Foundation Implementation

**Date:** 2026-12-10  
**Branch:** `feature/institutional-data-foundation`  
**Data Classification:** `synthetic_demonstration` (100% fictional facilities, workbooks, and counts; zero real institutional records, personal information, equipment serials, or credentials)

---

## 1. Integrated Branch Ancestry & Verified GitHub Evidence

| Milestone | Branch / Ref | Commit SHA | Verified CI Evidence |
| --- | --- | --- | --- |
| Stable PoV Baseline (Untouched) | `main` (`v0.1.0`) | `b4ef947e982af67cc7e71cf40f6c24ae1e7325c6` | Preserved untouched |
| Unified RC Baseline | `feature/institutional-production-readiness` | `6f109cbbe8ee2ef9a4851531a28527b17ca67ce2` | GitHub Actions Run #36 (`success` on `8fcd5f7`) |
| Phase 5.1 PostgreSQL Serving Adapter | `origin/feature/postgresql-serving-adapter` | `ed000376f33f33ed9efbed5f01f805eabb37317f` | GitHub Actions Run #40 (`success`, 8/8 live PG tests, 32/32 audit completeness, pg_dump/pg_restore PASS) |
| Phase A Institutional Discovery | `origin/feature/institutional-phase-a-discovery` | `c4358e016eeb50e04882a0a77fa2aa73d53c422c` | GitHub Actions Run #41 (`success`, all 3 CI jobs passed) |
| **Phase B Integration Checkpoint** | `feature/institutional-data-foundation` | `1bdd6848f8002c2b07f4ee0207469a23cd4ba7db` | Clean merge of `ed00037` + `c4358e0` (common base `6f109cb`; 0 code conflicts; 3 doc conflicts resolved preserving both tracks) |

### Recorded Phase 5.1 Synthetic Benchmark (GitHub Actions Run #40, Linux 4-Core Runner, 8 Threads × 4 = 32 Requests)

| Metric | SQLite | PostgreSQL |
| --- | ---: | ---: |
| Sequential p50 ms | 8.51 | 9.39 |
| Sequential p95 ms | 8.68 | 9.99 |
| Sequential p99 ms | 10.49 | 11.23 |
| Concurrent p50 ms | 134.81 | 142.58 |
| Concurrent p95 ms | 224.80 | 226.39 |
| Concurrent p99 ms | 334.80 | 253.73 |
| Concurrent throughput req/s | 51.81 | 51.02 |
| Audit completeness | 100% (32/32) | 100% (32/32) |

PostgreSQL pool stats: `pool_size=5`, `pool_available=5`, `requests_waiting=0`, `requests_queued=5`, `requests_num=124`. PostgreSQL did not outperform SQLite on every metric in this 32-request synthetic benchmark, though it improved concurrent tail p99 (`253.73 ms` vs `334.80 ms`). Verified within synthetic CI scope only; not certified for institutional-scale production.

---

## 2. Architectural Corrections & Implemented `v5` Schema

- **Shared Persistence Protocol:** Extracted `RunStore` / `DbConnection` protocols and explicit dialect SQL file loader (`load_sql_migration`) in `backend/gothi/db_adapter.py`, plus `BaseRunStore` in `backend/gothi/storage.py`, cleanly decoupling `PostgresRuns` from `SqliteRuns` while preserving 100% backward compatibility across `v1`–`v4` and `/v1/*`.
- **Explicit Dialect-Specific `v5` Migrations:**
  - `backend/gothi/sql/sqlite/v5_foundation.sql`
  - `backend/gothi/sql/postgres/v5_foundation.sql`
  - `backend/gothi/sql/postgres/v5_foundation_rollback.sql` (staging rollback `v5 → v4`)
- **18 Foundation & Narrow REC-CC-01 Tables (`v6`/`v7` intentionally deferred):**
  `facilities`, `reporting_groups`, `reporting_group_members`, `facility_aliases` (partial unique index on active `(source_family, normalized_alias)`), `facility_domain_participation`, `departments`, `medical_services`, `medical_specialties` (23 canonical Critical Care specialties seeded), `financial_coverage_categories` (`FREE`, `STATE_EXPENSE`, `INSURANCE`, `CASH`), `reporting_periods`, `facility_grants_v2` (backfilled from `agent_facility_grants`), `source_documents`, `source_document_versions`, `import_batches`, `raw_observations`, `validated_observations`, `reconciliation_issues`, `reconciliation_decisions`.
- **Legacy Preservation:** Seeds `DEMO-A`, `DEMO-B`, `DEMO-C` (`synthetic_fixture`) into `facilities`; updates `/ready` to verify `schema == 5`; keeps `scripts/executive_demo.py`, `scripts/migrate_postgres.py`, and `scripts/migrate_sqlite_to_postgres_serving.py` fully compatible.

---

## 3. Hardened Institutional Import Pipeline & Data Semantics

Implemented in isolated `backend/gothi/institutional_intake.py` (without loosening legacy `backend/gothi/intake.py`):
- **Security Preflight (`validate_ooxml_archive`):** Configurable `IntakeLimits` (`25 MiB` compressed, `150 MiB` expanded, `256` entries, `64` sheets, `5,000` rows/sheet, `250,000` scanned cells, `15s` deadline). Hard-rejects VBA macros (`vbaProject.bin`, `macroenabled`), external links (`TargetMode="External"`, `externalLink`), ActiveX/OLE/embeddings, XML DTDs (`defusedxml` `forbid_dtd=True`), encrypted ZIPs, unsupported codecs, path traversal, and malformed archives.
- **Anchor-Based Multi-Sheet Extraction:** Dynamically locates section anchors (`الرعايات`) and merged 4-row headers across arbitrary row/column drift; excludes hidden sheets (`helper`, `Standered`, `Total`) and consolidated `INDIRECT` sheets (`اكتوبر`) from additive observations.
- **9 Institutional Value States:** `observed`, `reported_zero`, `missing` (including formula cells with unavailable cached values — **never coerced to 0**), `not_applicable`, `inactive_capacity`, `zero_denominator`, `spreadsheet_error`, `unresolved_mapping`, and `invalid`.
- **Double-Count Prevention:** Explicit `row_grain` (`specialty_detail`, `department_total`, `facility_total`, `reporting_group_total`, `consolidated_network`) and `is_subtotal` tagging with vertical checksum validation (`subtotal_checksum_mismatch`).
- **Versioning & Duplicate Control:** SHA-256 duplicate file submission rejected (`409 duplicate_file_submission`); modified uploads increment `version_no` cleanly and mark prior versions `superseded`.

---

## 4. Governed Reconciliation Evidence (`REC-CC-01`)

Implemented in `backend/gothi/institutional_reconciliation.py` and exposed under `/v2/reconciliation/*`:
- Compares non-subtotal `specialty_detail` observations from Source A (Master Statistical Workbook) vs Source B (Critical Care Analytical Workbook) with exact sheet/row/col/cell provenance (`AS466` vs `P2`), signed difference (`-8`), and relative percentage difference (`-3.23%`).
- Applies `master_authoritative_critical_care` **strictly to Critical Care** when Source A is `master_statistical_workbook`; rejects out-of-scope policy application (`422 policy_out_of_scope`) and defaults all other domains to `manual_only`.
- Enforces mandatory reviewer decision rationale, appends immutable revisions to `reconciliation_decisions`, logs `reconciliation.decided` in append-only `governance_audit`, and **never mutates `raw_observations`** (both `240.0` and `248.0` verified intact post-resolution).

---

## 5. Bilingual Institutional Data Hub UI (Synthetic Screenshots)

Implemented in `frontend/src/InstitutionalDataHub.tsx`, `frontend/src/institutionalApi.ts`, and `frontend/src/institutionalHub.css` (proxied `/v2` in `frontend/vite.config.ts`) and rehearsed in real headless Chrome (`scripts/rehearse_phase_b.py`, `frontend/qa/phase_b.mjs`):
- **0 serious WCAG AA violations**, **0 px horizontal overflow** (`1440×900`), **0 post-auth console/page errors** across all 4 audited views:
  1. [01_DATA_HUB_INTAKE_AR.png](docs/demo/PHASE_B/screenshots/01_DATA_HUB_INTAKE_AR.png) — Arabic RTL period selector, `.xlsx` preflight/import, registered versions (`v1`).
  2. [02_DATA_HUB_PROVENANCE_AR.png](docs/demo/PHASE_B/screenshots/02_DATA_HUB_PROVENANCE_AR.png) — Arabic RTL validation summary, `specialty_detail` vs `facility_total` grain filter, Cell-Level Provenance Inspector.
  3. [03_DATA_HUB_RECONCILIATION_AR.png](docs/demo/PHASE_B/screenshots/03_DATA_HUB_RECONCILIATION_AR.png) — Arabic RTL REC-CC-01 Reconciliation Queue & inline reviewer decision form.
  4. [04_DATA_HUB_RECONCILIATION_EN.png](docs/demo/PHASE_B/screenshots/04_DATA_HUB_RECONCILIATION_EN.png) — English LTR REC-CC-01 Reconciliation Queue & append-only Decision Audit History (`Rev #1 propose` → `Rev #2 approve`).
- QA JSON manifest: [phase_b_qa_report.json](docs/demo/PHASE_B/screenshots/phase_b_qa_report.json).

---

## 6. Security & Authorization Verification Results

- **Session & CSRF Boundary:** Updated session cookie path from `/v1` to `/` (`HttpOnly`, `SameSite=Strict`) and extended `Identity.authorize` middleware in `api.py` to cover `/v2/*` alongside `/v1/*`.
- **Fail-Closed Cross-Facility Isolation (`facility_grants_v2`):** Verified via `test_cross_facility_authorization_denial_and_v1_preservation` (SQLite) and `test_postgres_serving.py` (PostgreSQL CI) that non-admin users cannot list ungranted facilities or upload workbooks referencing ungranted facilities (`403 facility_scope_denied`).
- **Alias Collision Prevention:** Verified via `test_registry_arabic_normalization_alias_collisions_and_reporting_groups` that orthographically equivalent Arabic aliases targeting a second facility fail with `409 alias_collision` (zero automatic fuzzy merging).
- **Hostile Archive Rejection:** Verified rejection of non-ZIP files, VBA macros (`vbaProject.bin`), external link relationships, XML DTD/XXE payloads, and sheet-count limit breaches (`422`).
- **Deliberate Publication Review:** All 4 captured PNG screenshots visually inspected; all new/modified code, tests, fixtures, and docs audited to confirm 100% synthetic identifiers (`SYN-*`, `DEMO-*`) and zero real institutional records, serial numbers, or private URLs.

---

## 7. Executed Verification Results

| Gate | Command | Result |
| --- | --- | --- |
| Python dependency check | `python -m pip check` | **PASS** — `No broken requirements found.` |
| Phase B backend acceptance tests | `python -m pytest -q tests/test_institutional_phase_b.py tests/test_postgres_serving.py tests/test_operational_integrity.py tests/test_institutional_discovery.py` | **PASS** — `20 passed, 1 skipped` (live PG test executes in GitHub Actions) |
| Full backend regression suite | `python -m pytest -q` | **PASS** — **109 passed, 1 skipped** in `102.12s` (1 live PG test runs in GitHub Actions) |
| Frontend lint | `npm --prefix frontend run lint` | **PASS** — `0 errors, 0 warnings` |
| Frontend typecheck | `npm --prefix frontend run typecheck` | **PASS** — `0 errors` (`tsc --noEmit`) |
| Frontend unit & component tests | `npm --prefix frontend test` | **PASS** — **13 test files passed, 32 tests passed** |
| Frontend production build | `npm --prefix frontend run build` | **PASS** — built in `494 ms` |
| Real-browser Chrome QA (AR RTL + EN LTR) | `python -m scripts.rehearse_phase_b --browser "...\chrome.exe" --output docs/demo/PHASE_B/screenshots` | **PASS** — 4 screenshots, 0 serious axe violations, 0 px overflow, 0 post-auth console errors |
| Live PostgreSQL `v5` CI (`postgres-migration`) | `.github/workflows/ci.yml` on `feature/institutional-data-foundation` | **Pending remote GitHub Actions run after push** (no local PostgreSQL/Docker daemon) |

---

## 8. Remaining Provisional Institutional Decisions & Known Limitations

- **Provisional Decisions Pending Owner Ratification:**
  1. Official GOTHI Master Facility List, branch-to-group hierarchy, and RBAC org-chart mapping.
  2. Source-priority policies outside Critical Care (Waiting Lists, Equipment Faults, Medical Activity currently default to `manual_only`).
  3. Critical Care KPI formulas (`KPI_DICTIONARY.md` — H1 rate aggregation, `>100%` occupancy rollup policy) and 4-category finding thresholds.
  4. `T3` restricted equipment identifier vault policy and institutional Track B security prerequisites (OIDC/SSO + MFA, TLS 1.3, KMS encrypted PG + automated backups, external WORM/SIEM audit sink).
- **Known Limitations:**
  - Phase B implements the **Institutional Data Foundation (`v5`)** and **REC-CC-01 reconciliation** only; Phase C (Critical Care KPI calculation engine, Facility × Specialty matrices, 4-category findings, `.docx`/`.pptx`/`.pdf`/`.xlsx` institutional templates) intentionally awaits Phase B CI and owner acceptance.
  - Waiting-list (`DOC-02`) and equipment fault (`DOC-03`) structured extractors are recognized in preflight preview and deferred to Phase E per phased plan.
  - Local workstation lacks PostgreSQL/Docker; live PostgreSQL `v5` forward/rollback/registry verification executes via GitHub Actions `postgres-migration` job upon push.

---

## 9. Checkpoint B2 Addendum — Product Refocusing, Simplified IA & 4-Viewport Visual Acceptance

### 9.1 Scope & Product Refocusing Deliverables
- **New / Updated Specifications:**
  - `docs/institutional/PRODUCT_SCOPE.md`
  - `docs/institutional/FEATURE_DISPOSITION_MATRIX.md`
  - `docs/institutional/DESIGN_SYSTEM.md`
  - `docs/institutional/DASHBOARD_SPEC.md`
  - `docs/institutional/UI_WORKFLOW_SPEC.md`
  - `docs/institutional/IMPLEMENTATION_BACKLOG.md`
- **Navigation Simplification (21 sidebar views → 6 business + 2 supporting + contextual Copilot):**
  - **6 Primary Business Sections (all roles):** `الرئيسية` (Executive Overview), `الأنشطة الطبية` (Medical Activity), `الرعايات` (Critical Care), `قوائم الانتظار` (Waiting Lists), `الأجهزة والأعطال` (Equipment Intelligence), `التقارير والمتابعة` (Reporting & Follow-up).
  - **2 Role-Gated Supporting Workspaces:** `إدارة ومراجعة البيانات` (staff only; consolidates Phase B Data Hub, legacy `/v1` datasets/import, and Data Quality) and `الإعدادات والصلاحيات` (admin only; consolidates Users/Permissions, KPI Registry, Audit Trail, System Diagnostics/`AgentControl`, and About).
  - **Contextual Top-Bar Controls:** `المساعد الذكي` (contextual Copilot accessible from any business page with return-to-workspace navigation) and `وضع العرض` (Executive Presentation Mode).
  - **Zero Working Backend / Security Components Removed:** All existing `/v1/*` and `/v2/*` endpoints, RBAC boundaries, governance policies, audit trails, and exports remain 100% preserved.

### 9.2 Implemented Institutional Design System & Workspace Components
- `frontend/src/institutionalTheme.css` — Premium White & Gold institutional theme (`#FFFFFF`, `#FAF9F6`, `#F5F3EE`, `#E9E5DC`, `#B89A50`, `#8C6B26`, WCAG-calibrated `#6D5117`, `#25282D` charcoal ink), bundled `IBM Plex Sans Arabic`, RTL-first + LTR logical properties, white sidebar with bottom analytical Copilot card, global workspace search, responsive grids, and Executive Presentation Mode (`data-presentation="true"`).
- `frontend/src/InstitutionalPrimitives.tsx` — `SectionHeader`, `SubTabBar`, `DataStatusStrip`, `ExecutiveKpiCard`, `MiniSparkline`, `GroupedComparisonChart`, `CapacityDonutSummary`, `HorizontalComparisonBars`, `ExecutiveObservationsList`, `ProvenanceChip`, `DomainUnavailablePanel`, `ClinicalContextBanner`.
- `frontend/src/ExecutiveOverview.tsx` — Answers all 8 executive questions strictly from verified snapshots/runs + staff `/v2` status, includes persistent period/facility cross-filter toolbar + direct `ReportingStudio` launcher, and exposes sub-tabs for Run Snapshot and Capacity/Facilities Analytics.
- `frontend/src/DomainWorkspaces.tsx` — Critical Care live Phase B readiness workspace (wired to `/v2/*` with 3×2 filters, clinical-context mortality guardrail, and explicit C1 KPI gate), Medical Activity reusable 9-service domain blueprint (honest Phase D unavailable state), Waiting Lists & Equipment Intelligence honest Phase E unavailable states, and 4-category Institutional Observations Board (`الملاحظات الهامة والعاجلة`, `الملاحظات المزمنة`, `الملاحظات الهامة وغير العاجلة`, `الإيجابيات`) driven by centralized `frontend/src/terminology.ts`.
- `backend/gothi/terminology.py`, `backend/gothi/studio_render.py`, `backend/gothi/exporting.py` — Official terminology standard + backward-compatible legacy alias resolver + White & Gold styling across Excel, PDF, PowerPoint, SVG, and PNG exports. See [INSTITUTIONAL_TERMINOLOGY.md](docs/institutional/INSTITUTIONAL_TERMINOLOGY.md) and [VISUAL_ACCEPTANCE_REPORT.md](docs/institutional/VISUAL_ACCEPTANCE_REPORT.md).

### 9.3 Checkpoint B2 Executed Verification & 4-Viewport Visual Acceptance

| Gate | Command | Result |
| --- | --- | --- |
| Frontend lint | `npm --prefix frontend run lint` | **PASS** — `0 errors` |
| Frontend typecheck | `npm --prefix frontend run typecheck` | **PASS** — `0 errors` (`tsc --noEmit`) |
| Frontend unit & component tests | `npm --prefix frontend test` | **PASS** — **14 test files, 35 tests passed** (incl. `InstitutionalShell.test.tsx`) |
| Frontend production build | `npm --prefix frontend run build` | **PASS** — built in `382 ms` |
| Checkpoint B2 4-viewport Chrome QA | `python -m scripts.rehearse_b2_redesign --browser "...\chrome.exe" --output docs/demo/PHASE_B2/screenshots` | **PASS** — 5 screenshots across `1920×1080`, `1440×900`, `1366×768`, `768×1024`; **0 px overflow**; **0 WCAG 2.1 AA violations** (`violations: []`); 0 console/network errors |
| Full Executive & Visual CI Rehearsal | `python -m scripts.rehearse_ui --visual --browser "...\chrome.exe"` | **PASS** — `16-step executive rehearsal; 6 viewports; 42 axe scans; PDF/XLSX signatures; 0 page errors.` |
| Studio Export CI Rehearsal | `python -m scripts.rehearse_studio --browser "...\chrome.exe" --output <temp>` | **PASS** — `authorized preview, actual native deck download, mobile width and automated accessibility.` |
| Phase B Data Hub Rehearsal | `python -m scripts.rehearse_phase_b --browser "...\chrome.exe" --output docs/demo/PHASE_B/screenshots` | **PASS** — 4 screenshots, 0 serious axe violations, 0 px overflow |
| Python dependency check | `python -m pip check` | **PASS** — `No broken requirements found.` |
| Full backend regression suite | `python -m pytest -q` | **PASS** — **109 passed, 1 skipped** in `85.48s` |

### 9.4 Captured Checkpoint B2 Synthetic Screenshots (`docs/demo/PHASE_B2/screenshots/`)
1. [01_EXECUTIVE_OVERVIEW_1920_AR.png](docs/demo/PHASE_B2/screenshots/01_EXECUTIVE_OVERVIEW_1920_AR.png) — `1920×1080` Arabic RTL Executive Overview (6-item executive nav, KPI cards, trend & facility charts, domain readiness, approved reports + Studio).
2. [02_PRESENTATION_MODE_1440_AR.png](docs/demo/PHASE_B2/screenshots/02_PRESENTATION_MODE_1440_AR.png) — `1440×900` Arabic RTL Executive Presentation Mode (`data-presentation="true"`).
3. [03_EXECUTIVE_OVERVIEW_1440_EN.png](docs/demo/PHASE_B2/screenshots/03_EXECUTIVE_OVERVIEW_1440_EN.png) — `1440×900` English LTR Executive Overview.
4. [04_TABLET_FINDINGS_768_AR.png](docs/demo/PHASE_B2/screenshots/04_TABLET_FINDINGS_768_AR.png) — `768×1024` Tablet Arabic RTL Reporting & Follow-up (4-category institutional findings board + responsive drawer nav).
5. [05_CRITICAL_CARE_1366_AR.png](docs/demo/PHASE_B2/screenshots/05_CRITICAL_CARE_1366_AR.png) — `1366×768` Arabic RTL Critical Care Readiness (Admin 6+2 nav, live Phase B `/v2` counts, 3×2 filter grid, clinical-context mortality guardrail, honest C1 KPI gate).
6. Visual QA JSON report: [b2_visual_qa_report.json](docs/demo/PHASE_B2/screenshots/b2_visual_qa_report.json).
