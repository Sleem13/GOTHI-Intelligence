# Institutional Transformation Implementation Backlog (Phases B–F)

**Phase:** A — Institutional Discovery & Architecture  
**Sequencing Rule [Confirmed Requirement]:** Execute one independently reviewable phase per feature branch. Do NOT begin Phase B shared-database migrations until: (1) Owner reviews and approves this Phase A discovery checkpoint, and (2) `feature/postgresql-serving-adapter` (`ed00037`) passes remote GitHub Actions `postgres-migration` CI verification.

---

## Pre-Phase B Gate (Immediate Prerequisites)

| ID | Task | Dependency / Owner | Acceptance Criteria |
| --- | --- | --- | --- |
| `GATE-01` | Confirm remote GitHub Actions `Sprint checks` (`backend`, `frontend`, `postgres-migration`) pass on `feature/postgresql-serving-adapter` (`ed00037`) and record live PG vs SQLite concurrency benchmark numbers. | Engineering + GitHub CI | Green CI URL recorded in `HANDOFF.md` and `PRODUCTION_READINESS_MATRIX.md`. |
| `GATE-02` | Owner review & sign-off on Phase A specifications (`docs/institutional/*.md`), provisional Critical Care KPI definitions, and canonical schema (`v5–v7`). | Institutional Owner / Technical Office | Written sign-off on unresolved decisions list (Section 10 of Phase A Report). |
| `GATE-03` | Reconcile unified Draft PR (`feature/institutional-production-readiness` → `develop`) and Phase 5.1 (`feature/postgresql-serving-adapter`) cleanly before opening Phase B branch. | Institutional Owner + Engineering | Clean base branch with verified CI; `main` (`v0.1.0`) remains untouched. |

---

## Phase B — Institutional Data Foundation (`feature/institutional-data-foundation`)

| ID | Work Item | Key Deliverables | Independent Verification Gate |
| --- | --- | --- | --- |
| `PB-01` | Dedicated SQL Migration Framework (`v5`) | Separate `backend/gothi/sql/{postgres,sqlite}/v5_foundation.sql` creating `facilities`, `reporting_groups`, `reporting_group_members`, `facility_aliases`, `departments`, `medical_services`, `medical_specialties`, `financial_coverage_categories`, `reporting_periods`, `facility_grants_v2`, `source_documents`, `source_document_versions`, `import_batches`, `raw_observations`, `validated_observations`. Seed `DEMO-A/B/C` for 100% v1–v4 backward compatibility. | Forward + rollback + data preservation tests pass on both SQLite and live PostgreSQL CI. |
| `PB-02` | Facility Registry & Alias Resolution Service + `/v2/facilities` APIs | `backend/gothi/institutional_registry.py`, normalized Arabic alias lookup, `unknown_facility_alias` quarantine, multi-branch reporting group resolution, upgraded `facility_access.py` supporting `facility_grants_v2`. | Cross-facility allow/deny matrix test across synthetic multi-branch groups and legacy `DEMO-A/B/C`. |
| `PB-03` | Hardened Institutional Excel Intake & Template Recognizer | `backend/gothi/institutional_intake.py` (25 MiB / 150 MiB expanded cap, hard-reject VBA/external links/DTD/encrypted ZIP, read-only formula+cached extraction, anchor-based `الرعايات` & header detection, subtotal exclusion & checksum verification). | Synthetic structural workbook test pack (`generate_synthetic_institutional_fixtures.py`) + hostile ZIP/macro/XXE negative tests. |
| `PB-04` | Institutional Data Hub UI & Document Registration (`/v2/documents/*`) | Upgrade `ImportView.tsx` with Institutional Data Hub mode: preflight template preview, risk flags (`hidden_sheets`, `row_offset_drift`, `schema_drift`), version history, and quarantined alias resolution modal. | Vitest + Chromium bilingual RTL/LTR rehearsal. |
| `PB-05` | Core Reconciliation Engine & Queue (`v6` partial / `/v2/reconciliation/*`) | `backend/gothi/reconciliation.py`: cell-level cross-source comparison, signed/pct diff calculation, scoped authority policy (`REC-CC-01`: Master authoritative for Critical Care), append-only `reconciliation_decisions`, `QualityView.tsx` reconciliation tab. | Unit + integration tests against synthetic controlled discrepancy fixture (zero silent overwrites verified). |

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
