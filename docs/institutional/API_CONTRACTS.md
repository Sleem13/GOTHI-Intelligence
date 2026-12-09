# Institutional API Contracts Specification

**Phase:** A — Institutional Discovery & Architecture  
**Compatibility Contract [Confirmed Requirement]:** All existing `/v1/*` synthetic PoV endpoints (`README.md`, `api.py`, `governance_api.py`, `command_api.py`, `studio_api.py`, `agent_api.py`) remain 100% preserved and backward-compatible. New institutional workflow routes live under versioned `/v2/*` namespaces (or additive optional fields on existing schemas) using the same server-side session/CSRF/RBAC and facility-grant enforcement middleware.

---

## 1. Shared Security, Pagination & Error Envelope **[Confirmed Requirement]**

- **Authentication & CSRF:** Reuse `Identity.authorize()` (future OIDC/SSO adapter behind the same principal dependency) + `X-Gothi-CSRF` on all state-changing `POST`/`PUT`/`PATCH` requests.
- **Authorization:** Every endpoint resolves `(principal, role, active_facility_grants, requested_scope)` server-side BEFORE querying or mutating records (`facility_access.py` upgraded to `facility_grants_v2`).
- **Error Format:** Consistent `{"error": {"code": "...", "message": "...", "correlation_id": "..."}}` with `Cache-Control: no-store`, `X-Content-Type-Options: nosniff`, `X-Request-ID`.
- **Pagination:** `limit=1..100`, `offset>=0` returning `{"items": [...], "total": N, "limit": L, "offset": O}`.

---

## 2. Proposed `/v2/*` Institutional API Surface **[Proposed Engineering Decision]**

### 2.1 Reference Registry & Periods (Phase B)

| Method & Path | Roles | Purpose |
| --- | --- | --- |
| `GET /v2/facilities` | All authenticated (scoped) | List authorized facilities, parent-branch hierarchy, and reporting group memberships. |
| `POST /v2/facilities` / `PATCH /v2/facilities/{id}` | `admin` | Register/update canonical facility metadata (audit-logged). |
| `GET /v2/reporting-groups` | All authenticated (scoped) | List reporting groups and constituent member facilities by domain scope. |
| `GET /v2/facility-aliases` / `POST /v2/facility-aliases` | `admin`, `analyst` (read); `admin` (approve) | Manage normalized Arabic/English aliases per source family; resolve quarantined `unknown_facility_alias` labels. |
| `GET /v2/periods` / `POST /v2/periods` | All (read); `admin`/`reviewer` (create/lock) | Manage reporting periods (`YYYY-MM`, verified `days_in_month`, `open`/`under_review`/`locked`). |

### 2.2 Institutional Data Hub — Document Registration & Ingestion (Phase B)

| Method & Path | Roles | Purpose |
| --- | --- | --- |
| `POST /v2/documents/preflight` | `admin`, `analyst` | Ephemeral read-only safety check & template recognition (`discover_institutional_sources.py` logic): returns detected template family, confidence, sheet inventory, risk flags, and restricted column notices without storing raw file. |
| `POST /v2/documents/register` | `admin`, `analyst` | Register immutable `source_document_version` (SHA-256, period, template family, classification tier `T0..T3`) and trigger bounded extraction into `import_batches` + `raw_observations`. |
| `GET /v2/documents` / `GET /v2/documents/{doc_id}/versions` | Staff (scoped) | List registered institutional workbooks and version lineage. |
| `GET /v2/imports/{batch_id}` | Staff (scoped) | Batch status, valid/warning/quarantined counts, completeness gaps, schema-drift diagnostics. |
| `GET /v2/imports/{batch_id}/observations` | Staff (scoped) | Paginated `raw_observations` / `validated_observations` with exact `(sheet_name, cell_ref, formula_text, value_state, is_subtotal)`. |
| `GET /v2/imports/{batch_id}/issues` | Staff (scoped) | Paginated validation & quarantine issues (`spreadsheet_error_cell`, `subtotal_checksum_mismatch`, `occupancy_exceeds_100_pct`, `unknown_facility_alias`, `stale_period_banner`). |

### 2.3 Cross-Source Reconciliation Engine (Phase B/C)

| Method & Path | Roles | Purpose |
| --- | --- | --- |
| `POST /v2/reconciliation/run` | `admin`, `analyst` | Execute deterministic reconciliation for `(period_key, domain_code, source_a_version_id, source_b_version_id)`; returns summary counts (`matched`, `open`, `proposed_by_policy`, `escalated`). |
| `GET /v2/reconciliation/issues` | Staff (scoped) | Filterable queue by `period_key`, `domain_code`, `facility_id`, `status`, `conflict_type`. Includes both source cell references, `value_a`, `value_b`, `abs_diff`, `pct_diff`, and policy recommendation. |
| `GET /v2/reconciliation/issues/{id}` | Staff (scoped) | Full issue detail + append-only `reconciliation_decisions` revision history + linked clarifications. |
| `POST /v2/reconciliation/issues/{id}/decide` | `analyst`, `reviewer`, `admin` | Record `select_a`, `select_b`, `manual_override`, `escalate`, or `approve` with mandatory comment on overrides/escalations. Never mutates raw observations. |

### 2.4 Deterministic KPI Registry & Critical Care Analytics (Phase C)

| Method & Path | Roles | Purpose |
| --- | --- | --- |
| `GET /v2/kpis` | All authenticated | Full bilingual KPI registry (`approval_status`, version, numerator/denominator, zero-denom & missing policies). |
| `POST /v2/kpis/{code}/approve` | `admin` / designated owner | Ratify a provisional KPI version (`provisional → approved`) with audit trail. |
| `POST /v2/snapshots/calculate` | `analyst`, `admin` | Deterministically compute and freeze a `calculation_snapshot` for `(period_key, domain_code, facility_scope)` from approved/reconciled `validated_observations`. |
| `GET /v2/critical-care/overview` | All authenticated (executives: approved snapshots only) | Facility-scoped Intensive & Intermediate Care KPIs (active/inactive beds, admissions by 4 financial coverage types, discharges alive/deaths, treatment days, occupancy %, mortality %, ALOS, bed turnover, vs H1 2026 & 2025 averages, 22-month trend). |
| `GET /v2/critical-care/matrix` | All authenticated (scoped) | Facility × Specialty occupancy & active-bed matrix (`DOC-08` Slides 5 & 7) with anomaly flags (`>100%` raw occupancy, inactive-only specialties) and cell provenance links. |
| `GET /v2/critical-care/provenance/{kpi_result_id}` | All authenticated (scoped) | Drill-down returning exact constituent `validated_observations`, `raw_observations` (`workbook_version`, `sheet_name`, `cell_ref`), and any linked reconciliation decisions. |

### 2.5 Domain Analytics — Medical Activity, Waiting Lists & Equipment (Phases D–E)

| Method & Path | Roles | Purpose |
| --- | --- | --- |
| `GET /v2/medical-activity/summary` | All authenticated (scoped) | 22-domain monthly table (Jan–current month + H1 avg + prior-year avg) for a facility or reporting group (`DOC-04`/`DOC-06`). |
| `GET /v2/waiting-lists/summary` | All authenticated (scoped) | 11-specialty completed vs waiting counts, clearance ratios, target achievement (when targets supplied), and `NA` availability matrix (`DOC-02`). |
| `GET /v2/equipment/faults` | Staff & authorized roles (`T3` fields stripped unless `biomedical_admin`) | Normalized equipment faults, downtime days, service-stopped counts, no-backup risks, modality availability. |

### 2.6 Findings, Clarifications & Follow-Up (Phases C–E)

| Method & Path | Roles | Purpose |
| --- | --- | --- |
| `GET /v2/findings` / `POST /v2/findings` | Staff (create/edit drafts); Executives (approved only) | CRUD for structured findings tagged with exact 4 institutional categories (`urgent_important_negative`, `chronic_negative`, `non_urgent_important_negative`, `positive`), linked to `kpi_result_id` and prior occurrences. |
| `POST /v2/findings/{id}/review` | `reviewer` (distinct from author) | Approve, request changes, or reject draft findings (including `origin = ai_draft`). |
| `POST /v2/clarifications` / `POST /v2/clarifications/{id}/respond` | `analyst`/`reviewer` (request); `facility_contributor` (respond within own facility only) | Technical Office ↔ Hospital clarification loop linked to findings or reconciliation anomalies. |
| `GET /v2/follow-up/actions` / `POST /v2/follow-up/actions` / `PATCH /v2/follow-up/actions/{id}` | Staff & `facility_contributor` (scoped) | Track corrective actions, due dates, responsible parties, recurrence counts, and verified closure. |

### 2.7 Official Reporting Studio & Governed AI Copilot (Phases C–E)

| Method & Path | Roles | Purpose |
| --- | --- | --- |
| `POST /v2/studio/institutional-exports` | All authenticated (executives: approved snapshots only) | Enqueue bilingual/Arabic export bound strictly to `calculation_snapshot_id`: formats `xlsx`, `docx`, `pdf`, `pptx` (`DOC-06`/`DOC-07`/`DOC-08` templates). Records SHA-256 digest and snapshot seal in audit log. |
| `POST /v2/copilot/institutional-query` | All authenticated (scoped) | Extends existing deterministic `agent_runtime.py` with new read-only institutional tools (`critical_care_kpis`, `reconciliation_summary`, `findings_search`, `draft_finding_proposal`); never computes authoritative KPIs via LLM; all draft proposals require explicit human confirmation. |

---

## 3. Unresolved API & Security Decisions **[Unresolved Institutional Decision]**

1. Confirm whether `facility_contributor` accounts may upload facility-level source spreadsheets directly or only submit clarification responses and follow-up updates.
2. Confirm field-level RBAC permission name for viewing `T3` equipment serial numbers and procurement prices (`equipment_restricted_vault`).
3. Confirm whether draft exports (`status != APPROVED`) are allowed for analysts/reviewers with mandatory `"مسودة غير معتمدة / DRAFT"` watermarks, or strictly restricted to Technical Office staff.
