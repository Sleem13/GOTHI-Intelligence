# Canonical Institutional Data Model & Migration Architecture

**Phase:** A → B (`v5` Foundation Implemented on `feature/institutional-data-foundation`; `v6`–`v7` Pending Owner Sign-Off & Subsequent Phases)  
**Status:** **Migration `v5` (18 institutional foundation & REC-CC-01 tables) implemented via explicit dialect-specific SQL files (`backend/gothi/sql/sqlite/v5_foundation.sql`, `backend/gothi/sql/postgres/v5_foundation.sql`, `v5_foundation_rollback.sql`); `v6`–`v7` intentionally deferred per incremental phase gating.**  
**Database Target:** PostgreSQL 16+ primary institutional serving store (building on `backend/gothi/postgres_store.py` once Phase 5.1 CI is verified) with SQLite 3.45+ parity for local development and fast CI tests.

---

## 1. Existing Schema Audit (`v1`–`v4`) & Compatibility Contract **[Source-Derived Finding / Confirmed Requirement]**

Existing schema versions in `backend/gothi/storage.py` and `backend/gothi/migrations.py` (`v1`–`v4`) contain 15 tables:
- `v1`: `runs`, `evidence`, `audit_events`
- `v2`: `users`, `sessions`, `login_limits`, `governance_audit`, `policies`, `reports`, `report_versions`, `review_decisions`, `alerts`, `alert_acknowledgments`
- `v3`: `agent_facility_grants` *(hardcodes `CHECK(facility IN ('DEMO-A','DEMO-B','DEMO-C'))`)*, `agent_executions`
- `v4`: `approval_seals` + append-only triggers on `governance_audit` (`BEFORE UPDATE OR DELETE [OR TRUNCATE]`) + `schema_migrations` (PostgreSQL)

**Backward Compatibility Rule [Confirmed Requirement]:**
- All `v1`–`v4` tables and existing synthetic API contracts remain intact and operational.
- Institutional entities are introduced strictly as **additive migrations (`v5` Master Registry & Ingestion Foundation, `v6` Critical Care & Reconciliation, `v7` Medical Activity / Waiting Lists / Equipment & Findings)** using dedicated dialect-clean SQL migration files (replacing fragile string replacement in `_pg_ddl`).

---

## 2. Entity-Relationship Overview (27 Required Institutional Entities) **[Proposed Engineering Decision]**

```mermaid
erDiagram
    facilities ||--o{ facilities : "parent_facility"
    reporting_groups ||--o{ reporting_group_members : "contains"
    facilities ||--o{ reporting_group_members : "belongs_to"
    facilities ||--o{ facility_aliases : "aliased_as"
    facilities ||--o{ departments : "operates"
    medical_services ||--o{ medical_specialties : "categorizes"
    reporting_periods ||--o{ source_documents : "covers"
    source_documents ||--o{ source_document_versions : "versioned_by"
    source_document_versions ||--o{ import_batches : "ingested_via"
    import_batches ||--o{ raw_observations : "extracts"
    raw_observations ||--o{ validated_observations : "validates_to"
    validated_observations ||--o{ reconciliation_issues : "compares"
    reconciliation_issues ||--o{ review_decisions_inst : "resolved_by"
    kpi_definitions ||--o{ kpi_results : "computes"
    kpi_results ||--o{ analyst_findings : "evidences"
    analyst_findings ||--o{ institutional_clarifications : "clarified_by"
    analyst_findings ||--o{ follow_up_actions : "tracked_by"
    approved_reports ||--o{ audit_events_inst : "sealed_in"
```

---

## 3. Canonical Table Specifications (Additive `v5`–`v7`)

### 3.1 Migration `v5` — Master Reference Registry, Source Versioning & Raw Ingestion (Phase B)

| Table | Primary Key & Unique Constraints | Key Columns & Types (PG / SQLite-compatible) | Traceability & Integrity Rules |
| --- | --- | --- | --- |
| `facilities` | `id TEXT PK`, `UNIQUE(facility_code)` | `facility_code`, `name_ar`, `name_en`, `facility_type`, `parent_facility_id FK(facilities)`, `governorate`, `region`, `latitude`, `longitude`, `status`, `effective_from`, `effective_to`, `verification_status`, `created_at` | Seeds `DEMO-A/B/C` (`synthetic_fixture`) so legacy PoV stays green. |
| `reporting_groups` | `id TEXT PK`, `UNIQUE(group_code)` | `group_code`, `name_ar`, `name_en`, `group_scope` (`all_domains`,`medical_activity`,`waiting_lists`,`equipment_faults`), `active` | Models multi-branch hospital groups explicitly. |
| `reporting_group_members` | `PK(group_id, facility_id, effective_from)` | `group_id FK`, `facility_id FK`, `effective_from`, `effective_to` | Prevents double counting across branches and groups. |
| `facility_aliases` | `id TEXT PK`, `UNIQUE(source_family, normalized_alias, active_flag)` | `facility_id FK NULL`, `reporting_group_id FK NULL`, `source_family`, `raw_alias`, `normalized_alias`, `approved_by FK(users)`, `created_at` | Check constraint: exactly one of `facility_id` or `reporting_group_id` non-null. |
| `departments` | `id TEXT PK`, `UNIQUE(facility_id, dept_code)` | `facility_id FK`, `dept_code`, `name_ar`, `name_en`, `domain_code`, `active` | Links facility to ICU/IMCU/ER/Radiology/Lab units. |
| `medical_services` | `code TEXT PK` | `code`, `name_ar`, `name_en`, `master_section_no` (`1..28`), `activity_group_code`, `active` | Maps 28 `DOC-01` sections and 22 `DOC-04`/`DOC-06` activity groups. |
| `medical_specialties` | `code TEXT PK` | `code`, `service_code FK(medical_services)`, `name_ar`, `name_en`, `care_domain` (`critical_care`,`waiting_list`,`inpatient`,`general`), `is_deprecated` | Stores the 22 ICU/IMCU specialties & 11 waiting-list specialties. |
| `financial_coverage_categories` | `code TEXT PK` | `code` (`FREE`,`STATE_EXPENSE`,`INSURANCE`,`CASH`), `name_ar`, `name_en`, `display_order` | Deterministic 4-bucket coverage taxonomy (`مجانى`,`نفقة`,`تأمين`,`نقدى`). |
| `reporting_periods` | `period_key TEXT PK` (`YYYY-MM`) | `period_key`, `year`, `month`, `period_start`, `period_end`, `days_in_month`, `fiscal_half` (`H1`/`H2`), `status` (`open`,`under_review`,`locked`) | Calendar-verified `days_in_month` (`28..31`). |
| `facility_grants_v2` | `PK(actor_id, facility_id)` | `actor_id FK(users)`, `facility_id FK(facilities)`, `role_scope`, `granted_by FK(users)`, `granted_at` | Replaces hardcoded `DEMO-A/B/C` `CHECK` constraint cleanly; migrated from `agent_facility_grants`. |
| `source_documents` | `id TEXT PK` | `period_key FK`, `template_family`, `data_classification` (`T0..T3`), `facility_id FK NULL`, `reporting_group_id FK NULL`, `logical_key`, `created_by FK(users)`, `created_at` | Groups multiple re-uploads of the same monthly workbook. |
| `source_document_versions` | `id TEXT PK`, `UNIQUE(source_document_id, version_no)` | `source_document_id FK`, `version_no`, `sha256`, `file_size_bytes`, `extension`, `template_confidence`, `safety_report_json`, `uploaded_by FK(users)`, `uploaded_at`, `status` (`registered`,`extracted`,`superseded`,`rejected`) | Immutable content digest; never overwrites prior upload. |
| `import_batches` | `id TEXT PK` | `source_version_id FK`, `mapping_profile_version`, `started_at`, `completed_at`, `status` (`running`,`validated`,`quarantined`,`failed`), `total_cells_read`, `valid_count`, `quarantined_count`, `warning_count`, `actor_id FK(users)`, `correlation_id` | Links every extracted row to one transactional import run. |
| `raw_observations` | `id TEXT PK`, `INDEX(batch_id, facility_id)` | `batch_id FK`, `source_version_id FK`, `period_key FK`, `facility_id FK NULL`, `reporting_group_id FK NULL`, `sheet_name`, `row_index`, `col_index`, `cell_ref`, `domain_code`, `service_code NULL`, `specialty_code NULL`, `coverage_code NULL`, `metric_key`, `raw_text`, `formula_text`, `cached_numeric`, `value_state`, `is_subtotal`, `extracted_at` | **Full cell-level provenance** (`workbook_version + sheet + cell_ref + formula + raw`). Never mutated post-extract. |
| `validated_observations` | `id TEXT PK`, `UNIQUE(period_key, entity_key, domain_code, service_code, specialty_code, coverage_code, metric_key, source_version_id)` | `raw_observation_id FK`, `batch_id FK`, `period_key FK`, `facility_id FK NULL`, `reporting_group_id FK NULL`, `domain_code`, `service_code`, `specialty_code`, `coverage_code`, `metric_key`, `numeric_value`, `value_state`, `validation_status` (`valid`,`warning`,`quarantined`), `quality_codes_json`, `is_authoritative`, `approved_by FK NULL`, `approved_at NULL` | Preserves transformation link from `raw_observations` and marks approved authoritative record after reconciliation. |

### 3.2 Migration `v6` — Critical Care, Reconciliation, KPIs, Findings & Clarifications (Phase C)

| Table | Key Columns & Relationships | Governance Role |
| --- | --- | --- |
| `capacity_observations` | `id`, `validated_obs_group_id`, `period_key FK`, `facility_id FK`, `care_type` (`intensive`,`intermediate`,`inpatient`,`nicu`,`er`), `specialty_code FK`, `active_beds`, `inactive_beds`, `available_bed_days`, `treatment_days`, `source_version_id FK`, `source_sheet`, `source_row`, `is_approved_snapshot` | Denormalized governed fact view/table for fast Critical Care & Capacity queries (populated ONLY from non-subtotal approved `validated_observations`). |
| `admission_discharge_observations` | `id`, `period_key FK`, `facility_id FK`, `care_type`, `specialty_code FK`, `coverage_code FK`, `admissions_count`, `discharges_alive_count`, `deaths_count`, `treatment_days_count`, `source_version_id FK`, `source_row` | Preserves 4-category financial coverage granularity (`مجانى`, `نفقة`, `تأمين`, `نقدى`) for admissions, alive discharges, deaths, and treatment days. |
| `reconciliation_issues` | `id`, `period_key FK`, `rule_id`, `facility_id FK NULL`, `reporting_group_id FK NULL`, `domain_code`, `specialty_code`, `metric_key`, `conflict_type`, `source_a_obs_id FK(raw_observations)`, `source_b_obs_id FK(raw_observations)`, `value_a`, `value_b`, `abs_diff`, `pct_diff`, `policy_recommended_source`, `status`, `selected_source`, `approved_value`, `revision_no`, `created_at`, `resolved_at` | Stores every cross-source conflict with exact cell provenance and delta (`RECONCILIATION_SPEC.md`). |
| `reconciliation_decisions` | `id`, `reconciliation_issue_id FK`, `revision_no`, `actor_id FK(users)`, `action` (`propose`,`select_a`,`select_b`,`override`,`clarify`,`escalate`,`approve`), `selected_value`, `comment`, `decided_at` | Append-only decision & comment history per reconciliation issue (extends existing `review_decisions` pattern). |
| `kpi_definitions` | `PK(kpi_code, version)` | `name_ar`, `name_en`, `domain_code`, `business_definition`, `numerator_expr`, `denominator_expr`, `unit`, `aggregation_method`, `period_grain`, `rounding_decimals`, `missing_policy`, `zero_denom_policy`, `source_priority_policy`, `validation_rules_json`, `approval_status` (`provisional`,`approved`,`deprecated`), `approved_by FK NULL`, `approved_at NULL` | Versioned, approval-aware deterministic KPI registry (`KPI_DICTIONARY.md`). |
| `calculation_snapshots` | `id`, `period_key FK`, `domain_code`, `scope_json`, `kpi_registry_version`, `input_versions_json`, `snapshot_sha256`, `status` (`draft`,`submitted`,`approved`,`superseded`), `created_by`, `approved_by`, `approved_at` | Single frozen calculation source shared by UI dashboards, Word, PDF, Excel, and PowerPoint exports! |
| `calculated_kpi_results` | `id`, `snapshot_id FK(calculation_snapshots)`, `kpi_code`, `kpi_version`, `period_key`, `facility_id NULL`, `reporting_group_id NULL`, `care_type NULL`, `specialty_code NULL`, `numerator_value`, `denominator_value`, `kpi_value`, `value_state`, `anomaly_flags_json`, `evidence_obs_ids_json` | Deterministic KPI outputs bound to exact numerators, denominators, and source observation IDs. |
| `analyst_findings` | `id`, `period_key FK`, `snapshot_id FK`, `category` (`urgent_important_negative`, `chronic_negative`, `non_urgent_important_negative`, `positive`), `facility_id NULL`, `reporting_group_id NULL`, `service_code NULL`, `specialty_code NULL`, `kpi_code NULL`, `observed_value`, `reference_value`, `reference_label`, `evidence_json`, `prior_occurrence_count`, `prior_finding_ids_json`, `origin` (`human`,`ai_draft`), `interpretation_ar`, `interpretation_en`, `review_status` (`draft`,`under_review`,`clarification_requested`,`approved`,`rejected`,`superseded`), `author_id`, `approved_by`, `approved_at` | Directly implements the 4 official institutional finding categories (`DOC-06` Table 1) + recurrence tracking. |
| `institutional_clarifications` | `id`, `finding_id FK NULL`, `reconciliation_issue_id FK NULL`, `facility_id FK`, `requested_by FK(users)`, `requested_at`, `question_text`, `due_date`, `responder_id FK NULL`, `response_text`, `responded_at`, `status` (`open`,`responded`,`accepted`,`reopened`) | Governs the Technical Office ↔ Hospital clarification loop. |
| `follow_up_actions` | `id`, `finding_id FK`, `facility_id FK`, `action_description`, `responsible_party`, `owner_user_id FK NULL`, `due_date`, `status` (`open`,`in_progress`,`pending_verification`,`closed`,`overdue`), `closure_evidence`, `verified_by FK NULL`, `verified_at NULL` | Tracks corrective actions and closure across monthly cycles. |

### 3.3 Migration `v7` — Waiting Lists, Equipment Registry, Faults & Service Availability (Phase E)

| Table | Key Columns & Security Classification | Purpose |
| --- | --- | --- |
| `waiting_list_observations` | `id`, `period_key FK`, `facility_id NULL`, `reporting_group_id NULL`, `wl_specialty_code FK`, `completed_cases`, `waiting_cases`, `value_state`, `wait_band_json`, `source_version_id FK`, `source_cell_ref` (`T1`) | Monthly waiting-list performance and backlog per specialty. |
| `waiting_list_targets` | `id`, `period_key FK`, `facility_id NULL`, `reporting_group_id NULL`, `wl_specialty_code FK`, `monthly_target`, `high_threshold_pct`, `low_threshold_pct`, `approved_by`, `approved_at` (`T1`) | Governed target schedule (requires owner-supplied target source). |
| `equipment_registry_refs` | `id`, `facility_id FK`, `department_id FK`, `equipment_category`, `equipment_name`, `brand`, `model`, `serial_hmac` (`T2`), `restricted_vault_id FK NULL` (`T3`), `supply_date`, `dept_total_count`, `maintenance_status` | Separates safe operational analytics (`T1/T2`) from restricted asset serial/pricing vault (`T3`). |
| `equipment_restricted_vault` | `id`, `equipment_ref_id FK`, `encrypted_serial_no`, `encrypted_procurement_value`, `vendor_contract_note`, `access_tier = 'T3'` | Isolated restricted table with strict role access and zero exposure to executive exports or AI tools. |
| `equipment_fault_events` | `id`, `period_key FK`, `facility_id FK`, `equipment_ref_id FK`, `fault_date`, `withdrawal_date`, `repair_date`, `has_alternative`, `service_stopped`, `header_polarity_inverted`, `action_taken`, `downtime_days`, `source_version_id FK`, `source_sheet`, `source_row` | Normalizes all 24 drifting hospital fault sheets with explicit polarity lineage. |
| `service_availability_observations` | `id`, `period_key FK`, `facility_id FK`, `service_code FK`, `specialty_code NULL`, `availability_status` (`available`,`inactive_capacity`,`stopped_by_fault`,`not_applicable`,`unknown`), `reason_code`, `evidence_ref_json` | Unified service availability view combining `DOC-01` (`NA`/`غير مفعل`), `DOC-02` (`NA`), and `DOC-03` (`service_stopped`). |

### 3.4 Approved Reports & Audit Events (Reused + Extended)
- **Approved Reports:** Extend existing `reports`, `report_versions`, and `approval_seals` (`v2`/`v4`) with nullable `calculation_snapshot_id FK(calculation_snapshots)` and `report_template_code` (`critical_care_monthly_deck`, `hospital_activity_monthly_report`, etc.) so all existing PoV reports remain 100% compatible while institutional reports seal the exact calculation snapshot + findings set!
- **Audit Events:** Reuse existing append-only `governance_audit` + `audit_anchor` signed prefix receipts (protected by `BEFORE UPDATE OR DELETE OR TRUNCATE` triggers in PostgreSQL and `BEFORE UPDATE/DELETE` in SQLite), adding structured event action codes for document registration, extraction, reconciliation decisions, clarification responses, finding approvals, and `T3` vault access.

---

## 4. Dialect Strategy & Phase 5.1 Prerequisites **[Proposed Engineering Decision]**

1. **Dedicated Versioned SQL Migration Files (`backend/gothi/sql/postgres/v5..v7.sql` & `sql/sqlite/v5..v7.sql`):** Stop relying on string substitution (`_pg_ddl`) for new institutional tables so PostgreSQL uses native `JSONB`, `TIMESTAMPTZ`, `NUMERIC(14,4)`, `BOOLEAN`, and partial unique indexes cleanly while SQLite maintains compatible local test schemas.
2. **Gate Before Executing `v5`:** Do NOT apply `v5` to shared PostgreSQL persistence until `feature/postgresql-serving-adapter` (`ed00037`) passes remote GitHub Actions `postgres-migration` CI and owner approves this Phase A schema checkpoint.
