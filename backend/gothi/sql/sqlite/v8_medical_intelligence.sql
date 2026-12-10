-- GOTHI Intelligence Schema v8 — Phase 1B Institutional Medical Analytical Intelligence (SQLite)
-- Additive migration preserving v1-v7 tables intact. Zero restricted Knowledge Pack text.

CREATE TABLE IF NOT EXISTS operational_context_events (
    id TEXT PRIMARY KEY,
    facility_id TEXT NOT NULL REFERENCES facilities(id),
    period_key TEXT NOT NULL REFERENCES reporting_periods(period_key),
    service_code TEXT NOT NULL DEFAULT 'CRITICAL_CARE',
    specialty_code TEXT,
    event_type TEXT NOT NULL CHECK(event_type IN (
        'equipment_fault', 'equipment_repair', 'bed_activation', 'bed_renovation',
        'service_shutdown', 'service_transfer', 'staffing_change', 'facility_response', 'other'
    )),
    input_category TEXT NOT NULL DEFAULT 'unknown' CHECK(input_category IN (
        'human_resources', 'infrastructure', 'equipment', 'medications',
        'medical_supplies', 'financing', 'data_governance', 'unknown'
    )),
    priority_code TEXT NOT NULL DEFAULT 'P1',
    summary_ar TEXT NOT NULL,
    summary_en TEXT NOT NULL,
    documented_source_ref TEXT NOT NULL,
    effective_from TEXT NOT NULL,
    effective_to TEXT,
    verification_status TEXT NOT NULL DEFAULT 'documented_verified' CHECK(verification_status IN (
        'documented_verified', 'facility_reported', 'pending_verification'
    )),
    created_by TEXT NOT NULL REFERENCES users(id),
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_op_ctx_facility_period
    ON operational_context_events(facility_id, period_key, service_code);

CREATE TABLE IF NOT EXISTS facility_service_applicability (
    facility_id TEXT NOT NULL REFERENCES facilities(id),
    service_code TEXT NOT NULL,
    specialty_code TEXT NOT NULL DEFAULT '',
    applicable_flag INTEGER NOT NULL CHECK(applicable_flag IN (0, 1)),
    effective_from TEXT NOT NULL DEFAULT '2026-01-01',
    effective_to TEXT,
    rationale TEXT NOT NULL,
    created_at TEXT NOT NULL,
    PRIMARY KEY (facility_id, service_code, specialty_code, effective_from)
);

CREATE TABLE IF NOT EXISTS analytical_findings (
    id TEXT PRIMARY KEY,
    task_id TEXT NOT NULL REFERENCES agent_tasks(id) ON DELETE CASCADE,
    snapshot_id TEXT,
    facility_id TEXT,
    facility_code TEXT NOT NULL DEFAULT 'NETWORK',
    period_key TEXT NOT NULL,
    medical_service_code TEXT NOT NULL DEFAULT 'CRITICAL_CARE',
    care_type TEXT NOT NULL DEFAULT 'all',
    specialty_code TEXT,
    metric_id TEXT NOT NULL,
    verified_value TEXT,
    unit TEXT NOT NULL,
    baseline_period_key TEXT,
    baseline_value TEXT,
    change_direction TEXT NOT NULL DEFAULT 'none'
        CHECK(change_direction IN ('increase', 'decrease', 'unchanged', 'none')),
    change_magnitude_pct TEXT,
    finding_category TEXT NOT NULL CHECK(finding_category IN (
        'important_urgent_observation',
        'chronic_observation',
        'important_non_urgent_observation',
        'positive_finding'
    )),
    analytical_classification TEXT NOT NULL CHECK(analytical_classification IN (
        'clinical_performance', 'routine_fluctuation', 'activity_change',
        'capacity_constraint', 'equipment_interruption', 'chronic_recurring',
        'data_quality_anomaly', 'potential_achievement', 'unsupported_blocked'
    )),
    significance_level TEXT NOT NULL DEFAULT 'informational' CHECK(significance_level IN (
        'critical', 'high', 'moderate', 'informational', 'blocked'
    )),
    clinical_context_ar TEXT NOT NULL DEFAULT '',
    clinical_context_en TEXT NOT NULL DEFAULT '',
    operational_context_ar TEXT NOT NULL DEFAULT '',
    operational_context_en TEXT NOT NULL DEFAULT '',
    documented_cause_ar TEXT,
    documented_cause_en TEXT,
    priority_code TEXT NOT NULL DEFAULT 'P1',
    operational_input_category TEXT NOT NULL DEFAULT 'unknown',
    source_evidence_ids_json TEXT NOT NULL DEFAULT '[]',
    cell_evidence_json TEXT NOT NULL DEFAULT '[]',
    policy_version TEXT NOT NULL DEFAULT 'v1.0-provisional',
    review_status TEXT NOT NULL DEFAULT 'DRAFT' CHECK(review_status IN (
        'DRAFT', 'REVIEWED', 'CORRECTED', 'APPROVED', 'ABSTAINED'
    )),
    suggested_action_ar TEXT NOT NULL DEFAULT '',
    suggested_action_en TEXT NOT NULL DEFAULT '',
    uncertainty_or_abstention_reason TEXT,
    narrative_ar TEXT NOT NULL,
    narrative_en TEXT NOT NULL,
    version_no INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_analytical_findings_task
    ON analytical_findings(task_id, period_key, facility_code);

CREATE TABLE IF NOT EXISTS analyst_corrections (
    id TEXT PRIMARY KEY,
    finding_id TEXT NOT NULL REFERENCES analytical_findings(id) ON DELETE CASCADE,
    task_id TEXT NOT NULL,
    facility_id TEXT,
    service_code TEXT NOT NULL DEFAULT 'CRITICAL_CARE',
    correction_type TEXT NOT NULL CHECK(correction_type IN (
        'one_time_data_correction',
        'facility_specific_knowledge',
        'methodological_improvement',
        'reporting_language_preference',
        'candidate_policy_change'
    )),
    original_finding_json TEXT NOT NULL,
    corrected_finding_json TEXT NOT NULL,
    correction_reason TEXT NOT NULL,
    supporting_evidence_json TEXT NOT NULL DEFAULT '[]',
    policy_reference TEXT,
    reviewer_id TEXT NOT NULL REFERENCES users(id),
    finding_version_no INTEGER NOT NULL CHECK(finding_version_no >= 1),
    promotes_to_global_policy INTEGER NOT NULL DEFAULT 0 CHECK(promotes_to_global_policy = 0),
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_analyst_corrections_finding
    ON analyst_corrections(finding_id, finding_version_no DESC);

-- Support T20 neonatal intensive care & incubator weighted occupancy inside Critical Care taxonomy
INSERT OR IGNORE INTO medical_specialties (code, service_code, name_ar, name_en, care_domain, is_deprecated) VALUES
    ('NICU_INCUBATORS', 'CRITICAL_CARE', 'الحضانات ورعاية حديثي الولادة', 'Neonatal Intensive Care & Incubators', 'critical_care', 0);

PRAGMA user_version = 8;
