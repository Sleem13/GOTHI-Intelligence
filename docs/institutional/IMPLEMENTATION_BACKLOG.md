# Institutional Transformation Implementation Backlog (Phases B–F)

**Phase:** A — Institutional Discovery & Architecture  
**Sequencing Rule [Confirmed Requirement]:** Execute one independently reviewable phase per feature branch. Do NOT begin Phase B shared-database migrations until: (1) Owner reviews and approves this Phase A discovery checkpoint, and (2) `feature/postgresql-serving-adapter` (`ed00037`) passes remote GitHub Actions `postgres-migration` CI verification.

---

## Pre-Phase B Gate (Verified Completed)

| ID | Task | Status | Evidence |
| --- | --- | --- | --- |
| `GATE-01` | Confirm remote GitHub Actions `Sprint checks` (`backend`, `frontend`, `postgres-migration`) pass on `feature/postgresql-serving-adapter` (`ed00037`). | **DONE** | GitHub Actions Run #40 (`success`, 8/8 live PG tests, 32/32 audit completeness). |
| `GATE-02` | Confirm GitHub Actions CI on Phase A discovery baseline (`c4358e0`). | **DONE** | GitHub Actions Run #41 (`success`, all 3 jobs passed). |
| `GATE-03` | Reconcile `ed00037` + `c4358e0` into dedicated branch `feature/institutional-data-foundation`. | **DONE** | Integration commit `1bdd6848f8002c2b07f4ee0207469a23cd4ba7db`. |

---

## Phase B — Institutional Data Foundation (`feature/institutional-data-foundation` — Implemented, Pending Remote CI & Owner Review)

| ID | Work Item | Key Deliverables | Status |
| --- | --- | --- | --- |
| `PB-01` | Dedicated SQL Migration Framework (`v5`) & `RunStore` Protocol | `db_adapter.py` (`RunStore`, `load_sql_migration`), `BaseRunStore` in `storage.py`, explicit `sql/sqlite/v5_foundation.sql`, `sql/postgres/v5_foundation.sql`, and `v5_foundation_rollback.sql`. | **DONE** |
| `PB-02` | Facility Registry, Alias Resolver & `facility_grants_v2` | `institutional_registry.py`, normalized Arabic alias collision guard, reporting groups, fail-closed cross-facility access control, `/v2/facilities`, `/v2/reporting-groups`, `/v2/facility-aliases`, `/v2/periods`, `/v2/grants/{actor_id}`. | **DONE** |
| `PB-03` | Hardened Institutional Excel Intake & Template Recognizer | `institutional_intake.py` (configurable archive/sheet/row/cell/timeout limits, hard reject macros/external links/DTDs/encrypted ZIPs, anchor-based merged-header extraction, 9-state semantics, missing-formula-cache preservation, `row_grain` double-count prevention, duplicate file/record checks). | **DONE** |
| `PB-04` | Bilingual Institutional Data Hub UI (`/v2/*`) | `InstitutionalDataHub.tsx`, `institutionalApi.ts`, `institutionalHub.css`, Vitest test, and real-browser Chrome RTL/LTR rehearsal (`scripts/rehearse_phase_b.py`). | **DONE** |
| `PB-05` | Reconciliation Foundation (`REC-CC-01`) | `institutional_reconciliation.py`, `/v2/reconciliation/{run,issues,decide}`, scoped Critical Care Master authority policy, mandatory decision reasons, append-only `reconciliation_decisions`, zero silent overwrites. | **DONE** |

---

## Phase C — First Vertical Slice: Critical & Intermediate Care Intelligence (`feature/critical-care-vertical-slice`)

| ID | Work Item | Key Deliverables | Independent Verification Gate |
| --- | --- | --- | --- |
| `PC-01` | Schema Migration `v6` (Critical Care, KPI Registry, Snapshots, Findings, Clarifications) | Additive `v6_critical_care.sql` (`capacity_observations`, `admission_discharge_observations`, `kpi_definitions`, `calculation_snapshots`, `calculated_kpi_results`, `analyst_findings`, `institutional_clarifications`, `follow_up_actions`). | SQLite + PostgreSQL CI migration, rollback, and immutability tests. |
| `PC-02` | Deterministic Critical Care KPI Engine & Snapshot Sealer | `backend/gothi/critical_care_kpis.py`: compute all 13 Critical Care KPIs + H1/MoM comparisons + Facility × Specialty occupancy matrix + `>100%` anomaly flags + zero-denominator `NULL` handling; freeze & SHA-256-seal `calculation_snapshots`. | Exact match against independent golden oracle (`tests/fixtures/institutional_critical_care_synthetic.json` + expanded multi-month synthetic fixture). |
| `PC-03` | Critical Care Intelligence Workspace UI | Bilingual RTL/LTR workspace: `مركزة`/`متوسطة` toggle, active/inactive bed strip, Current vs H1 column chart, 22-month area trend, 4-coverage doughnut, interactive Facility × Specialty heatmap matrix, clinical-context mortality banner, universal cell-level Provenance Drawer. | Vitest + Playwright/Chrome RTL/LTR rehearsal (0 serious axe violations, 0 px overflow). |
| `PC-04` | 4-Category Institutional Findings & Hospital Clarification Loop | Findings CRUD (`السلبيات هامة وعاجلة`, `المزمنة`, `هامة وغير عاجلة`, `الإيجابيات`), recurrence counter, `facility_contributor` clarification response workflow, reviewer two-person approval. | Authorization boundary tests proving `facility_contributor` cannot read peer hospitals or approve reports. |
| `PC-05` | Critical Care Official Reporting Studio (`.pptx`, `.xlsx`, `.pdf`, `.docx`) | Native 8-slide 12-chart PowerPoint deck (`DOC-08` blueprint), analytical Excel workbook with `مراجعة البيانات` reconciliation tab (`DOC-05` blueprint), official Word & PDF reports (`DOC-06`/`DOC-07` findings + tables) rendered from ONE approved snapshot. | Automated numeric parity test (UI JSON == XLSX == DOCX == PDF == PPTX) + desktop Office RTL checklist. |
| `PC-06` | Scoped Institutional Copilot Tools for Critical Care | Read-only deterministic tools (`critical_care_kpis`, `reconciliation_summary`, `draft_finding_proposal`) integrated into `agent_runtime.py` with mandatory confirmation before draft creation. | Bilingual evaluation corpus verifying zero fabricated metrics and strict facility isolation. |

---

## Phase D — Medical Activity Analysis (`feature/medical-activity-intelligence`)

| ID | Work Item | Key Deliverables | Independent Verification Gate |
| --- | --- | --- | --- |
| `PD-01` | Full 28-Section `DOC-01` Anchor Extractor | Extend `institutional_intake.py` to all 28 sections of `الإحصاء الأم` (`الخارجى` through `التطوير والانجازات`) with section checksums and `NA`/`غير مفعل` semantics. | Synthetic 28-section workbook test suite + checksum verification. |
| `PD-02` | Multi-Branch Reporting Group Analytics & 22-Domain Engine | Deterministic rollup of branch facilities into reporting groups (e.g., combined teaching hospital pairs) + 14-column historical matrix (Jan–Current + H1 avg + prior-year avg). | Zero double-counting proof comparing branch sum vs group report. |
| `PD-03` | Medical Activity Intelligence UI & Official Word/PDF/Excel Report | Interactive 22-domain monthly workbench + exact `DOC-04`/`DOC-06`/`DOC-07` export templates (4-category findings Table 1 + 156-row activity Table 2). | Bilingual browser rehearsal + numeric parity verification. |

---

## Phase E — Waiting Lists, Equipment Faults & Follow-Up (`feature/waiting-lists-equipment`)

| ID | Work Item | Key Deliverables | Independent Verification Gate |
| --- | --- | --- | --- |
| `PE-01` | Schema Migration `v7` & `T3` Restricted Asset Vault | Additive `v7_waiting_equipment.sql` (`waiting_list_observations`, `waiting_list_targets`, `equipment_registry_refs`, `equipment_restricted_vault`, `equipment_fault_events`, `service_availability_observations`). | RBAC/masking test verifying `T3` serials/prices never leak to executive APIs, exports, or AI tools. |
| `PE-02` | Waiting-List Extractor, Reconciliation (`REC-WL-01`) & Intelligence UI | Merged-pair unpivoting (`DOC-02`), `NA` preservation, target achievement bands (once ratified), wait-duration bands, Master vs Waiting-List reconciliation. | Synthetic golden test covering `NA`, `0`, target achievement, and multi-branch alignment. |
| `PE-03` | Schema-Drift Equipment Fault Extractor & Service Availability UI | Per-sheet semantic header mapper for `DOC-03`, inverted `غير متوقف` boolean normalization, stale-banner detector, downtime calculator, Equipment Inventory reconciliation (`REC-EQ-01` once missing source supplied). | Synthetic multi-sheet schema-drift & polarity-inversion test suite. |
| `PE-04` | End-to-End Follow-Up & Chronic Recurrence Monitoring | Cross-month recurrence detection linking repeated issues into chronic candidate alerts (human review required), action closure workflow, overdue tracking. | Multi-period synthetic regression test. |

---

## Phase F — Institutional Acceptance & Controlled Pilot (`feature/institutional-pilot-acceptance`)

| ID | Work Item | Dependency | Acceptance Gate |
| --- | --- | --- | --- |
| `PF-01` | Institutional Security & Infrastructure Integration (Track B) | GOTHI IT & InfoSec | OIDC/SSO + MFA, TLS 1.3 reverse proxy, KMS encrypted PG + automated `pgBackRest` backups, external WORM/SIEM audit sink, penetration test. |
| `PF-02` | Authorized Shadow-Mode Parallel Run (Critical Care First) | Technical Office + Owner | 2–3 consecutive monthly cycles run in parallel with manual Excel/PPTX workflow; 100% verified arithmetic parity on reconciled inputs; documented time & quality measurements. |
| `PF-03` | Formal Pilot Sign-Off & Production Cutover Governance | Institutional Owner | Written sign-off on KPI dictionary, RBAC matrix, SOPs, DR restore drill, and controlled rollout to authorized users. |
