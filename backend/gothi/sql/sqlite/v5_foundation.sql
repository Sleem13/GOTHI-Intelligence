-- GOTHI Intelligence Schema Migration v5 — Institutional Data Foundation (SQLite)
-- Additive migration preserving v1-v4 tables and /v1 synthetic contracts intact.

CREATE TABLE IF NOT EXISTS facilities (
    id TEXT PRIMARY KEY,
    facility_code TEXT NOT NULL UNIQUE,
    name_ar TEXT NOT NULL,
    name_en TEXT NOT NULL,
    facility_type TEXT NOT NULL DEFAULT 'teaching_hospital'
        CHECK (facility_type IN ('teaching_hospital', 'specialized_institute', 'specialized_center', 'branch', 'synthetic_exercise_site')),
    parent_facility_id TEXT REFERENCES facilities(id),
    governorate TEXT,
    region TEXT,
    latitude REAL,
    longitude REAL,
    status TEXT NOT NULL DEFAULT 'active'
        CHECK (status IN ('active', 'inactive', 'merged', 'retired')),
    effective_from TEXT NOT NULL DEFAULT '2026-01-01',
    effective_to TEXT,
    verification_status TEXT NOT NULL DEFAULT 'provisional'
        CHECK (verification_status IN ('synthetic_fixture', 'provisional', 'ratified')),
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS reporting_groups (
    id TEXT PRIMARY KEY,
    group_code TEXT NOT NULL UNIQUE,
    name_ar TEXT NOT NULL,
    name_en TEXT NOT NULL,
    group_scope TEXT NOT NULL DEFAULT 'all_domains'
        CHECK (group_scope IN ('all_domains', 'critical_care', 'medical_activity', 'waiting_lists', 'equipment_faults')),
    active INTEGER NOT NULL DEFAULT 1 CHECK (active IN (0, 1)),
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS reporting_group_members (
    group_id TEXT NOT NULL REFERENCES reporting_groups(id),
    facility_id TEXT NOT NULL REFERENCES facilities(id),
    effective_from TEXT NOT NULL DEFAULT '2026-01-01',
    effective_to TEXT,
    PRIMARY KEY (group_id, facility_id, effective_from)
);

CREATE TABLE IF NOT EXISTS facility_aliases (
    id TEXT PRIMARY KEY,
    facility_id TEXT REFERENCES facilities(id),
    reporting_group_id TEXT REFERENCES reporting_groups(id),
    source_family TEXT NOT NULL DEFAULT 'any',
    raw_alias TEXT NOT NULL,
    normalized_alias TEXT NOT NULL,
    active INTEGER NOT NULL DEFAULT 1 CHECK (active IN (0, 1)),
    approved_by TEXT REFERENCES users(id),
    created_at TEXT NOT NULL,
    CHECK ((facility_id IS NOT NULL) != (reporting_group_id IS NOT NULL))
);

CREATE UNIQUE INDEX IF NOT EXISTS uq_facility_aliases_active
    ON facility_aliases(source_family, normalized_alias)
    WHERE active = 1;

CREATE TABLE IF NOT EXISTS facility_domain_participation (
    facility_id TEXT NOT NULL REFERENCES facilities(id),
    domain_code TEXT NOT NULL,
    effective_from TEXT NOT NULL DEFAULT '2026-01-01',
    effective_to TEXT,
    expected_flag INTEGER NOT NULL DEFAULT 1 CHECK (expected_flag IN (0, 1)),
    PRIMARY KEY (facility_id, domain_code, effective_from)
);

CREATE TABLE IF NOT EXISTS departments (
    id TEXT PRIMARY KEY,
    facility_id TEXT NOT NULL REFERENCES facilities(id),
    dept_code TEXT NOT NULL,
    name_ar TEXT NOT NULL,
    name_en TEXT NOT NULL,
    domain_code TEXT NOT NULL DEFAULT 'critical_care',
    active INTEGER NOT NULL DEFAULT 1 CHECK (active IN (0, 1)),
    UNIQUE (facility_id, dept_code)
);

CREATE TABLE IF NOT EXISTS medical_services (
    code TEXT PRIMARY KEY,
    name_ar TEXT NOT NULL,
    name_en TEXT NOT NULL,
    master_section_no INTEGER,
    activity_group_code TEXT,
    active INTEGER NOT NULL DEFAULT 1 CHECK (active IN (0, 1))
);

CREATE TABLE IF NOT EXISTS medical_specialties (
    code TEXT PRIMARY KEY,
    service_code TEXT NOT NULL REFERENCES medical_services(code),
    name_ar TEXT NOT NULL,
    name_en TEXT NOT NULL,
    care_domain TEXT NOT NULL DEFAULT 'critical_care',
    is_deprecated INTEGER NOT NULL DEFAULT 0 CHECK (is_deprecated IN (0, 1))
);

CREATE TABLE IF NOT EXISTS financial_coverage_categories (
    code TEXT PRIMARY KEY,
    name_ar TEXT NOT NULL,
    name_en TEXT NOT NULL,
    display_order INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS reporting_periods (
    period_key TEXT PRIMARY KEY,
    year INTEGER NOT NULL CHECK (year BETWEEN 2000 AND 2100),
    month INTEGER NOT NULL CHECK (month BETWEEN 1 AND 12),
    period_start TEXT NOT NULL,
    period_end TEXT NOT NULL,
    days_in_month INTEGER NOT NULL CHECK (days_in_month BETWEEN 28 AND 31),
    fiscal_half TEXT NOT NULL CHECK (fiscal_half IN ('H1', 'H2')),
    status TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'under_review', 'locked')),
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS facility_grants_v2 (
    actor_id TEXT NOT NULL REFERENCES users(id),
    facility_id TEXT NOT NULL REFERENCES facilities(id),
    role_scope TEXT NOT NULL DEFAULT 'standard',
    granted_by TEXT REFERENCES users(id),
    granted_at TEXT NOT NULL,
    PRIMARY KEY (actor_id, facility_id)
);

CREATE INDEX IF NOT EXISTS idx_facility_grants_v2_actor ON facility_grants_v2(actor_id);

CREATE TABLE IF NOT EXISTS source_documents (
    id TEXT PRIMARY KEY,
    period_key TEXT NOT NULL REFERENCES reporting_periods(period_key),
    template_family TEXT NOT NULL,
    data_classification TEXT NOT NULL DEFAULT 'synthetic_demonstration'
        CHECK (data_classification IN ('synthetic_demonstration', 'institutional_aggregate_internal', 'institutional_operational_sensitive')),
    facility_id TEXT REFERENCES facilities(id),
    reporting_group_id TEXT REFERENCES reporting_groups(id),
    logical_key TEXT NOT NULL UNIQUE,
    created_by TEXT NOT NULL REFERENCES users(id),
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS source_document_versions (
    id TEXT PRIMARY KEY,
    source_document_id TEXT NOT NULL REFERENCES source_documents(id),
    version_no INTEGER NOT NULL CHECK (version_no >= 1),
    sha256 TEXT NOT NULL CHECK (length(sha256) = 64),
    file_size_bytes INTEGER NOT NULL CHECK (file_size_bytes > 0),
    extension TEXT NOT NULL,
    template_confidence REAL NOT NULL CHECK (template_confidence >= 0.0 AND template_confidence <= 1.0),
    safety_report_json TEXT NOT NULL,
    uploaded_by TEXT NOT NULL REFERENCES users(id),
    uploaded_at TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'registered'
        CHECK (status IN ('registered', 'extracted', 'superseded', 'rejected')),
    UNIQUE (source_document_id, version_no)
);

CREATE INDEX IF NOT EXISTS idx_source_versions_sha ON source_document_versions(source_document_id, sha256);

CREATE TABLE IF NOT EXISTS import_batches (
    id TEXT PRIMARY KEY,
    source_version_id TEXT NOT NULL REFERENCES source_document_versions(id),
    mapping_profile_version TEXT NOT NULL DEFAULT '1.0',
    started_at TEXT NOT NULL,
    completed_at TEXT,
    status TEXT NOT NULL CHECK (status IN ('running', 'validated', 'quarantined', 'failed')),
    total_cells_read INTEGER NOT NULL DEFAULT 0,
    valid_count INTEGER NOT NULL DEFAULT 0,
    quarantined_count INTEGER NOT NULL DEFAULT 0,
    warning_count INTEGER NOT NULL DEFAULT 0,
    summary_json TEXT NOT NULL DEFAULT '{}',
    actor_id TEXT NOT NULL REFERENCES users(id),
    correlation_id TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_import_batches_version ON import_batches(source_version_id, started_at DESC);

CREATE TABLE IF NOT EXISTS raw_observations (
    id TEXT PRIMARY KEY,
    batch_id TEXT NOT NULL REFERENCES import_batches(id),
    source_version_id TEXT NOT NULL REFERENCES source_document_versions(id),
    period_key TEXT NOT NULL REFERENCES reporting_periods(period_key),
    facility_id TEXT REFERENCES facilities(id),
    reporting_group_id TEXT REFERENCES reporting_groups(id),
    sheet_name TEXT NOT NULL,
    row_index INTEGER NOT NULL CHECK (row_index >= 1),
    col_index INTEGER NOT NULL CHECK (col_index >= 1),
    cell_ref TEXT NOT NULL,
    domain_code TEXT NOT NULL,
    care_type TEXT CHECK (care_type IS NULL OR care_type IN ('intensive', 'intermediate')),
    service_code TEXT REFERENCES medical_services(code),
    specialty_code TEXT REFERENCES medical_specialties(code),
    coverage_code TEXT REFERENCES financial_coverage_categories(code),
    metric_key TEXT NOT NULL,
    row_grain TEXT NOT NULL
        CHECK (row_grain IN ('specialty_detail', 'department_total', 'facility_total', 'reporting_group_total', 'consolidated_network')),
    raw_text TEXT,
    formula_text TEXT,
    cached_numeric REAL,
    value_state TEXT NOT NULL
        CHECK (value_state IN ('observed', 'reported_zero', 'missing', 'not_applicable', 'inactive_capacity', 'zero_denominator', 'spreadsheet_error', 'unresolved_mapping', 'invalid')),
    is_subtotal INTEGER NOT NULL DEFAULT 0 CHECK (is_subtotal IN (0, 1)),
    extracted_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_raw_obs_batch ON raw_observations(batch_id, row_index);
CREATE INDEX IF NOT EXISTS idx_raw_obs_lookup ON raw_observations(period_key, domain_code, facility_id, care_type, specialty_code, metric_key);

CREATE TABLE IF NOT EXISTS validated_observations (
    id TEXT PRIMARY KEY,
    raw_observation_id TEXT NOT NULL REFERENCES raw_observations(id),
    batch_id TEXT NOT NULL REFERENCES import_batches(id),
    source_version_id TEXT NOT NULL REFERENCES source_document_versions(id),
    period_key TEXT NOT NULL REFERENCES reporting_periods(period_key),
    facility_id TEXT REFERENCES facilities(id),
    reporting_group_id TEXT REFERENCES reporting_groups(id),
    domain_code TEXT NOT NULL,
    care_type TEXT CHECK (care_type IS NULL OR care_type IN ('intensive', 'intermediate')),
    service_code TEXT REFERENCES medical_services(code),
    specialty_code TEXT REFERENCES medical_specialties(code),
    coverage_code TEXT REFERENCES financial_coverage_categories(code),
    metric_key TEXT NOT NULL,
    row_grain TEXT NOT NULL
        CHECK (row_grain IN ('specialty_detail', 'department_total', 'facility_total', 'reporting_group_total', 'consolidated_network')),
    numeric_value REAL,
    value_state TEXT NOT NULL
        CHECK (value_state IN ('observed', 'reported_zero', 'missing', 'not_applicable', 'inactive_capacity', 'zero_denominator', 'spreadsheet_error', 'unresolved_mapping', 'invalid')),
    validation_status TEXT NOT NULL CHECK (validation_status IN ('valid', 'warning', 'quarantined')),
    quality_codes_json TEXT NOT NULL DEFAULT '[]',
    is_authoritative INTEGER NOT NULL DEFAULT 0 CHECK (is_authoritative IN (0, 1)),
    approved_by TEXT REFERENCES users(id),
    approved_at TEXT
);

CREATE INDEX IF NOT EXISTS idx_val_obs_batch ON validated_observations(batch_id, validation_status);
CREATE INDEX IF NOT EXISTS idx_val_obs_reconcile ON validated_observations(period_key, domain_code, facility_id, care_type, specialty_code, coverage_code, metric_key);

CREATE TABLE IF NOT EXISTS reconciliation_issues (
    id TEXT PRIMARY KEY,
    period_key TEXT NOT NULL REFERENCES reporting_periods(period_key),
    rule_id TEXT NOT NULL,
    facility_id TEXT REFERENCES facilities(id),
    reporting_group_id TEXT REFERENCES reporting_groups(id),
    domain_code TEXT NOT NULL,
    care_type TEXT CHECK (care_type IS NULL OR care_type IN ('intensive', 'intermediate')),
    specialty_code TEXT REFERENCES medical_specialties(code),
    coverage_code TEXT REFERENCES financial_coverage_categories(code),
    metric_key TEXT NOT NULL,
    conflict_type TEXT NOT NULL
        CHECK (conflict_type IN ('value_conflict', 'presence_conflict', 'state_conflict', 'subtotal_mismatch', 'over_100_occupancy')),
    source_a_obs_id TEXT REFERENCES raw_observations(id),
    source_b_obs_id TEXT REFERENCES raw_observations(id),
    source_a_ref_json TEXT NOT NULL DEFAULT '{}',
    source_b_ref_json TEXT NOT NULL DEFAULT '{}',
    value_a REAL,
    value_b REAL,
    abs_diff REAL,
    rel_diff_pct REAL,
    source_priority_policy TEXT NOT NULL DEFAULT 'manual_only',
    policy_recommended_source TEXT NOT NULL DEFAULT 'manual_only'
        CHECK (policy_recommended_source IN ('source_a', 'source_b', 'manual_only')),
    status TEXT NOT NULL DEFAULT 'OPEN'
        CHECK (status IN ('OPEN', 'PROPOSED_BY_POLICY', 'PENDING_CLARIFICATION', 'ESCALATED', 'RESOLVED', 'SUPERSEDED')),
    selected_source TEXT
        CHECK (selected_source IS NULL OR selected_source IN ('source_a', 'source_b', 'manual_override')),
    approved_value REAL,
    revision_no INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL,
    resolved_at TEXT
);

CREATE INDEX IF NOT EXISTS idx_recon_period_status ON reconciliation_issues(period_key, domain_code, status);

CREATE TABLE IF NOT EXISTS reconciliation_decisions (
    id INTEGER PRIMARY KEY,
    reconciliation_issue_id TEXT NOT NULL REFERENCES reconciliation_issues(id),
    revision_no INTEGER NOT NULL CHECK (revision_no >= 1),
    actor_id TEXT NOT NULL REFERENCES users(id),
    action TEXT NOT NULL
        CHECK (action IN ('propose', 'select_a', 'select_b', 'manual_override', 'clarify', 'escalate', 'approve')),
    selected_source TEXT
        CHECK (selected_source IS NULL OR selected_source IN ('source_a', 'source_b', 'manual_override')),
    selected_value REAL,
    reason TEXT NOT NULL,
    decided_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_recon_decisions_issue ON reconciliation_decisions(reconciliation_issue_id, revision_no);

-- Seed backward-compatible synthetic PoV facilities so /v1 tests and grants map cleanly.
INSERT OR IGNORE INTO facilities (id, facility_code, name_ar, name_en, facility_type, region, latitude, longitude, verification_status, created_at) VALUES
    ('DEMO-A', 'DEMO-A', 'مرفق الأفق', 'Horizon exercise facility', 'synthetic_exercise_site', 'الشمال', 30.85, 30.65, 'synthetic_fixture', '2026-12-06T00:00:00+00:00'),
    ('DEMO-B', 'DEMO-B', 'مرفق الوادي', 'Valley exercise facility', 'synthetic_exercise_site', 'الوسط', 28.12, 30.80, 'synthetic_fixture', '2026-12-06T00:00:00+00:00'),
    ('DEMO-C', 'DEMO-C', 'مرفق النور', 'Light exercise facility', 'synthetic_exercise_site', 'الجنوب', 25.19, 32.68, 'synthetic_fixture', '2026-12-06T00:00:00+00:00');

-- Backfill existing v3 agent_facility_grants into facility_grants_v2.
INSERT OR IGNORE INTO facility_grants_v2 (actor_id, facility_id, role_scope, granted_at)
SELECT actor, facility, 'synthetic_pov', '2026-12-06T00:00:00+00:00' FROM agent_facility_grants;

-- Seed financial coverage categories (verified in DOC-01 & DOC-05).
INSERT OR IGNORE INTO financial_coverage_categories (code, name_ar, name_en, display_order) VALUES
    ('FREE', 'مجانى', 'Free', 1),
    ('STATE_EXPENSE', 'نفقة', 'State Expense', 2),
    ('INSURANCE', 'تأمين', 'Health Insurance', 3),
    ('CASH', 'نقدى', 'Cash / Paid', 4);

-- Seed core services and canonical Critical Care specialties (provisional until owner sign-off).
INSERT OR IGNORE INTO medical_services (code, name_ar, name_en, master_section_no, activity_group_code, active) VALUES
    ('CRITICAL_CARE', 'الرعايات المركزة والمتوسطة', 'Critical and Intermediate Care', 18, 'critical_care', 1),
    ('CRITICAL_CARE_CAPABILITIES', 'امكانيات الرعايات', 'Critical Care Capabilities', 25, 'critical_care', 1);

INSERT OR IGNORE INTO medical_specialties (code, service_code, name_ar, name_en, care_domain, is_deprecated) VALUES
    ('ICU_GENERAL', 'CRITICAL_CARE', 'رعاية عامة', 'General Care', 'critical_care', 0),
    ('ICU_INTERNAL_SUB', 'CRITICAL_CARE', 'رعاية الباطنة التخصصية', 'Specialized Internal Medicine Care', 'critical_care', 0),
    ('ICU_HEPATOLOGY_GI', 'CRITICAL_CARE', 'رعاية الكبد والجهاز الهضمي', 'Hepatology & GI Care', 'critical_care', 0),
    ('ICU_PEDIATRIC', 'CRITICAL_CARE', 'رعاية الأطفال', 'Pediatric Care', 'critical_care', 0),
    ('ICU_PED_SURGERY', 'CRITICAL_CARE', 'رعاية جراحة الأطفال', 'Pediatric Surgery Care', 'critical_care', 0),
    ('ICU_GENERAL_SURGERY', 'CRITICAL_CARE', 'رعاية جراحة عامة', 'General Surgery Care', 'critical_care', 0),
    ('ICU_NEURO', 'CRITICAL_CARE', 'رعاية مخ وأعصاب', 'Neurology / Neuro Care', 'critical_care', 0),
    ('ICU_NEUROSURGERY', 'CRITICAL_CARE', 'رعاية جراحة المخ والأعصاب', 'Neurosurgery Care', 'critical_care', 0),
    ('ICU_STROKE', 'CRITICAL_CARE', 'رعاية السكتة الدماغية', 'Stroke Care', 'critical_care', 0),
    ('ICU_BURNS', 'CRITICAL_CARE', 'رعاية الحروق', 'Burns Care', 'critical_care', 0),
    ('ICU_OBGYN', 'CRITICAL_CARE', 'رعاية النساء والولادة', 'Obstetrics & Gynecology Care', 'critical_care', 0),
    ('ICU_TRANSPLANT_COMBINED', 'CRITICAL_CARE', 'رعاية الزرع (كبد / كلى)', 'Transplant Care (Liver / Kidney)', 'critical_care', 0),
    ('ICU_TRANSPLANT_KIDNEY', 'CRITICAL_CARE', 'رعاية الزرع (الكلى)', 'Kidney Transplant Care', 'critical_care', 0),
    ('ICU_TRANSPLANT_LIVER', 'CRITICAL_CARE', 'رعاية الزرع (كبد)', 'Liver Transplant Care', 'critical_care', 0),
    ('ICU_CARDIAC', 'CRITICAL_CARE', 'رعاية القلب', 'Cardiac Care (CCU)', 'critical_care', 0),
    ('ICU_PED_CARDIAC', 'CRITICAL_CARE', 'رعاية قلب الأطفال', 'Pediatric Cardiac Care', 'critical_care', 0),
    ('ICU_PED_CARDIAC_SURG', 'CRITICAL_CARE', 'رعاية جراحة قلب الأطفال', 'Pediatric Cardiac Surgery Care', 'critical_care', 0),
    ('ICU_CARDIAC_CATH', 'CRITICAL_CARE', 'رعاية القلب (قسطرة تداخلية)', 'Interventional Cardiac Cath Care', 'critical_care', 0),
    ('ICU_VALVULAR', 'CRITICAL_CARE', 'رعاية أمراض التهاب الصمامات القلبية', 'Valvular Heart Disease Care', 'critical_care', 0),
    ('ICU_ELECTROPHYSIOLOGY', 'CRITICAL_CARE', 'رعاية كهرباء القلب', 'Cardiac Electrophysiology Care', 'critical_care', 0),
    ('ICU_CARDIOTHORACIC', 'CRITICAL_CARE', 'رعاية جراحة القلب والصدر', 'Cardiothoracic Surgery Care', 'critical_care', 0),
    ('ICU_NEUROLOGICAL', 'CRITICAL_CARE', 'رعاية الأمراض العصبية', 'Neurological Diseases Care', 'critical_care', 0),
    ('ICU_ISOLATION', 'CRITICAL_CARE', 'رعاية العزل', 'Isolation Care', 'critical_care', 0);

PRAGMA user_version = 5;
