# Institutional Transformation Implementation Backlog (Checkpoints B1–F)

**Updated:** Phase C1 — Critical Care Vertical Slice (`feature/critical-care-vertical-slice`, branched from integrated `develop` `ac6979a`)  
**Sequencing Rule [Confirmed Requirement]:** Execute incrementally through verified checkpoints without compromising Phase B data foundations, security boundaries, or regression gates. Do NOT merge into `develop` or `main` or process real institutional data without separate owner authorization.

---

## Pre-Phase B Gate (Verified Completed)

| ID | Task | Status | Evidence |
| --- | --- | --- | --- |
| `GATE-01` | Remote GitHub Actions `Sprint checks` (`backend`, `frontend`, `postgres-migration`) pass on `feature/postgresql-serving-adapter` (`ed00037`). | **DONE** | GitHub Actions Run #40 (`success`, 8/8 live PG tests, 32/32 audit completeness). |
| `GATE-02` | Remote GitHub Actions CI passes on Phase A discovery baseline (`c4358e0`). | **DONE** | GitHub Actions Run #41 (`success`, all 3 jobs passed). |
| `GATE-03` | Reconcile `ed00037` + `c4358e0` into dedicated branch `feature/institutional-data-foundation`. | **DONE** | Integration commit `1bdd6848f8002c2b07f4ee0207469a23cd4ba7db`. |

---

## Checkpoint B1 — Integrated Data Foundation (`feature/institutional-data-foundation`)

| ID | Work Item | Key Deliverables | Status |
| --- | --- | --- | --- |
| `PB-01` | Dedicated SQL Migration Framework (`v5`) & `RunStore` Protocol | `db_adapter.py`, `BaseRunStore`, dialect-specific `v5_foundation.sql` + rollback for SQLite and PostgreSQL. | **DONE** (`821af10`) |
| `PB-02` | Database-Backed Facility Registry, Alias Resolver & `facility_grants_v2` | `institutional_registry.py`, Arabic normalization, alias collision guard, cross-facility access control, `/v2/facilities`, `/v2/reporting-groups`, `/v2/facility-aliases`, `/v2/periods`, `/v2/grants/{actor_id}`. | **DONE** (`821af10`) |
| `PB-03` | Hardened Institutional Excel Intake & Template Recognizer | `institutional_intake.py` (configurable archive/sheet/row/cell/timeout limits, macro/link/DTD/encrypted ZIP rejection, anchor-based merged-header extraction, 9-state semantics, missing-formula-cache preservation, `row_grain` double-count prevention). | **DONE** (`821af10`) |
| `PB-04` | Bilingual Institutional Data Hub UI (`/v2/*`) | `InstitutionalDataHub.tsx`, `institutionalApi.ts`, `institutionalHub.css`, Vitest + Chrome RTL/LTR verification. | **DONE** (`821af10`) |
| `PB-05` | Reconciliation Foundation (`REC-CC-01`) | `institutional_reconciliation.py`, `/v2/reconciliation/{run,issues,decide}`, scoped Critical Care Master authority, append-only `reconciliation_decisions`, zero silent overwrites. | **DONE** (`821af10`) |

---

## Checkpoint B2 — Product Refocusing, Simplified IA & Institutional Design System (`feature/institutional-data-foundation`)

| ID | Work Item | Key Deliverables | Status |
| --- | --- | --- | --- |
| `PB2-01` | Product Scope, Feature Disposition & Design Specifications | `PRODUCT_SCOPE.md`, `FEATURE_DISPOSITION_MATRIX.md`, `DESIGN_SYSTEM.md`, `DASHBOARD_SPEC.md`, updated `UI_WORKFLOW_SPEC.md` & `IMPLEMENTATION_BACKLOG.md`. | **DONE** |
| `PB2-02` | Institutional Design System & Reusable Dashboard Primitives | `institutionalTheme.css` (White & Gold `#FFFFFF`/`#FAF9F6`/`#B89A50`/`#8C6B26`/`#6D5117`/`#25282D`, Presentation Mode, responsive grids) + `InstitutionalPrimitives.tsx` (`ExecutiveKpiCard`, `SectionHeader`, `SubTabBar`, `DataStatusStrip`, `DomainUnavailablePanel`, `GroupedComparisonChart`, `CapacityDonutSummary`, `HorizontalComparisonBars`, `MiniSparkline`, `ExecutiveObservationsList`). | **DONE** (`ac6979a`) |
| `PB2-03` | Simplified 6 + 2 Business Navigation & Contextual Copilot | Refactor `App.tsx` to 6 business sections + 2 role-gated supporting workspaces + contextual header Copilot + Presentation Mode + global workspace search; relocate `AgentControl` to Admin diagnostics and `Geography` to secondary sub-lens. | **DONE** (`ac6979a`) |
| `PB2-04` | Redesigned Executive Overview & Domain Workspace Shells | `ExecutiveOverview.tsx` (8 executive questions, live data backing, Studio launcher) + `DomainWorkspaces.tsx` (Medical Activity reusable blueprint, honest unavailable states for Waiting Lists & Equipment, consolidated Reporting & Follow-up) + official `الملاحظات` / `Observations` terminology registries. | **DONE** (`ac6979a`) |
| `PB2-05` | Multi-Viewport Visual Acceptance & Regression Verification | Real Chromium QA at `1920×1080`, `1440×900`, `1366×768`, and `768×1024` (AR RTL + EN LTR, role boundaries, keyboard nav, filters, drill-down, 0 overflow, 0 serious axe violations) + full Vitest, Pytest, `rehearse_ui --visual`, and `rehearse_studio` green. | **DONE** (`ac6979a`, CI Run #44 PASS) |

---

## Checkpoint C1 — Critical Care Deterministic KPI Engine & Dashboard (`feature/critical-care-vertical-slice`)

| ID | Work Item | Key Deliverables | Status / Verification Gate |
| --- | --- | --- | --- |
| `PC1-01` | Schema Migration `v6` (Critical Care, KPI Registry, Snapshots, Observations) | Additive dialect-specific `v6_critical_care.sql` + `v6_critical_care_rollback.sql` (`kpi_definitions_v2`, `calculation_snapshots`, `calculated_kpi_results`, `institutional_observations`). | **DONE** — SQLite verified locally; live PostgreSQL v6 + rollback wired in `test_postgres_serving.py` for CI. |
| `PC1-02` | Deterministic Critical Care KPI Engine, Snapshot Sealer & Single-Snapshot Exports | `critical_care_kpis.py` (13 provisional KPIs, weighted occupancy, historical comparisons, Facility × Specialty matrix, `>100%` flags, zero-denominator `NULL`, `REC-CC-01` approval blocking, two-person approval, fail-closed grants, 4-category observations) + `critical_care_export.py` (White & Gold `.xlsx`/`.pdf`/`.pptx`). | **DONE** — `0.00`-tolerance parity vs `institutional_critical_care_synthetic.json` (`test_critical_care_phase_c1.py`). |
| `PC1-03` | Full White & Gold Critical Care Dashboard UI | `CriticalCareDashboard.tsx`, `criticalCareApi.ts` wired to `/v2/critical-care/*` inside `الرعايات`: KPI cards, facility comparison, cross-filter bars, financial coverage donut, historical trend, Facility × Specialty heatmap, Cell-Level Provenance `<dialog>`, and official observations. | **DONE** — Vitest + 4-viewport Chromium RTL/LTR (`rehearse_phase_c1.py`, 5 screenshots, 0 overflow, 0 serious WCAG violations). |

---

## Checkpoint C2 — Executive Overview Connected to Approved Institutional Snapshots

| ID | Work Item | Key Deliverables | Independent Verification Gate |
| --- | --- | --- | --- |
| `PC2-01` | Institutional Executive Snapshot Aggregator API | `/v2/executive/overview` aggregating approved calculation snapshots, monthly facility submission matrix, and cross-domain readiness status. | Role isolation + deterministic numeric parity tests. |
| `PC2-02` | Live Executive Overview Integration | Upgrade `ExecutiveOverview.tsx` to read approved `/v2` snapshots alongside backward-compatible `/v1` approved reports. | Zero fabricated metrics; Chromium multi-viewport visual verification. |

---

## Checkpoint C3 — Evidence Drill-Down, Institutional Findings & Official Reporting

| ID | Work Item | Key Deliverables | Independent Verification Gate |
| --- | --- | --- | --- |
| `PC3-01` | Universal Cell-Level Provenance Drawer | Upgrade `EvidenceDrawer.tsx` so every KPI card, chart point, and matrix cell opens formula + numerator/denominator + workbook/sheet/cell provenance. | Keyboard accessibility + provenance accuracy tests. |
| `PC3-02` | 4-Category Findings & Hospital Clarification Workflow | `analyst_findings`, `institutional_clarifications`, `follow_up_actions` endpoints and interactive UI in `التقارير والمتابعة` with two-person review and `facility_contributor` isolation. | Cross-facility denial & approval workflow tests. |
| `PC3-03` | Snapshot-Bound Official Reporting Studio (`.xlsx`, `.docx`, `.pdf`, `.pptx`) | Official Critical Care report & 8-slide executive deck templates generated from one sealed `calculation_snapshot_id`. | Automated numeric parity test (UI JSON == XLSX == DOCX == PDF == PPTX). |

---

## Phase D — Medical Activity Analysis (`feature/medical-activity-intelligence`)

- Full 28-section `الإحصاء الأم` anchor extractor (`PD-01`), multi-branch reporting group rollup engine (`PD-02`), and live activation of the `الأنشطة الطبية` reusable dashboard + official Word/PDF/Excel report (`PD-03`).

---

## Phase E — Waiting Lists, Equipment Faults & Follow-Up (`feature/waiting-lists-equipment`)

- Schema `v7` & `T3` restricted equipment vault (`PE-01`), Waiting-List extractor & `REC-WL-01` (`PE-02`), schema-drift Equipment Fault extractor & availability dashboard (`PE-03`), and cross-month chronic recurrence monitoring (`PE-04`).

---

## Phase F — Institutional Acceptance & Controlled Pilot

- Track B security & infrastructure integration (`PF-01`), authorized shadow-mode parallel run (`PF-02`), and formal institutional pilot sign-off (`PF-03`).
