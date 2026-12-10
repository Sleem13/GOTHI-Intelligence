-- GOTHI Intelligence Schema v6 — Critical & Intermediate Care Vertical Slice (SQLite)
-- Additive migration preserving v1-v5 tables intact. All KPI definitions remain 'provisional' until owner approval.

CREATE TABLE IF NOT EXISTS kpi_definitions_v2 (
    kpi_code TEXT NOT NULL,
    version TEXT NOT NULL,
    domain_code TEXT NOT NULL,
    name_ar TEXT NOT NULL,
    name_en TEXT NOT NULL,
    business_definition_ar TEXT NOT NULL,
    business_definition_en TEXT NOT NULL,
    numerator_expr TEXT NOT NULL,
    denominator_expr TEXT NOT NULL,
    unit TEXT NOT NULL,
    aggregation_method TEXT NOT NULL,
    reporting_period_grain TEXT NOT NULL DEFAULT 'monthly',
    rounding_rule TEXT NOT NULL,
    missing_data_behavior TEXT NOT NULL,
    zero_denominator_behavior TEXT NOT NULL,
    source_priority_policy TEXT NOT NULL,
    validation_rules TEXT NOT NULL,
    approval_status TEXT NOT NULL DEFAULT 'provisional'
        CHECK(approval_status IN ('provisional', 'approved', 'deprecated')),
    approved_by TEXT,
    approved_at TEXT,
    PRIMARY KEY (kpi_code, version)
);

CREATE TABLE IF NOT EXISTS calculation_snapshots (
    id TEXT PRIMARY KEY,
    period_key TEXT NOT NULL REFERENCES reporting_periods(period_key),
    domain_code TEXT NOT NULL,
    kpi_registry_version TEXT NOT NULL,
    source_version_ids_json TEXT NOT NULL,
    reconciliation_state_hash TEXT NOT NULL,
    open_reconciliation_count INTEGER NOT NULL DEFAULT 0 CHECK(open_reconciliation_count >= 0),
    snapshot_sha256 TEXT NOT NULL,
    payload_json TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'DRAFT'
        CHECK(status IN ('DRAFT', 'SUBMITTED', 'APPROVED', 'SUPERSEDED')),
    author_id TEXT NOT NULL,
    reviewer_id TEXT,
    approval_comment TEXT,
    created_at TEXT NOT NULL,
    approved_at TEXT
);

CREATE INDEX IF NOT EXISTS calc_snapshots_period_domain
    ON calculation_snapshots(period_key, domain_code, status, created_at DESC);

CREATE TABLE IF NOT EXISTS calculated_kpi_results (
    id TEXT PRIMARY KEY,
    snapshot_id TEXT NOT NULL REFERENCES calculation_snapshots(id) ON DELETE CASCADE,
    period_key TEXT NOT NULL REFERENCES reporting_periods(period_key),
    facility_id TEXT REFERENCES facilities(id),
    reporting_group_id TEXT REFERENCES reporting_groups(id),
    care_type TEXT NOT NULL CHECK(care_type IN ('intensive', 'intermediate', 'all')),
    specialty_code TEXT,
    kpi_code TEXT NOT NULL,
    numeric_value REAL,
    numerator REAL,
    denominator REAL,
    value_state TEXT NOT NULL CHECK(value_state IN (
        'observed', 'reported_zero', 'missing', 'not_applicable',
        'inactive_capacity', 'zero_denominator', 'invalid'
    )),
    anomaly_flag TEXT,
    provenance_json TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS calc_kpi_results_lookup
    ON calculated_kpi_results(snapshot_id, care_type, facility_id, specialty_code, kpi_code);

CREATE TABLE IF NOT EXISTS institutional_observations (
    id TEXT PRIMARY KEY,
    period_key TEXT NOT NULL REFERENCES reporting_periods(period_key),
    domain_code TEXT NOT NULL DEFAULT 'critical_care',
    snapshot_id TEXT REFERENCES calculation_snapshots(id),
    facility_id TEXT REFERENCES facilities(id),
    reporting_group_id TEXT REFERENCES reporting_groups(id),
    care_type TEXT CHECK(care_type IS NULL OR care_type IN ('intensive', 'intermediate', 'all')),
    specialty_code TEXT,
    kpi_code TEXT,
    category_code TEXT NOT NULL CHECK(category_code IN (
        'important_urgent_observation',
        'chronic_observation',
        'important_non_urgent_observation',
        'positive_finding'
    )),
    observed_value REAL,
    reference_value REAL,
    title_ar TEXT NOT NULL,
    title_en TEXT NOT NULL,
    analyst_interpretation TEXT NOT NULL,
    facility_clarification TEXT,
    follow_up_action TEXT,
    responsible_party TEXT,
    prior_occurrences INTEGER NOT NULL DEFAULT 0 CHECK(prior_occurrences >= 0),
    provenance_json TEXT NOT NULL,
    origin TEXT NOT NULL DEFAULT 'analyst' CHECK(origin IN ('analyst', 'rule_draft', 'ai_draft')),
    review_status TEXT NOT NULL DEFAULT 'DRAFT' CHECK(review_status IN ('DRAFT', 'REVIEWED', 'APPROVED')),
    author_id TEXT NOT NULL,
    reviewer_id TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS inst_observations_period_cat
    ON institutional_observations(period_key, domain_code, category_code, review_status);

-- Seed 13 Provisional Critical & Intermediate Care KPI Definitions
INSERT OR IGNORE INTO kpi_definitions_v2 (
    kpi_code, version, domain_code, name_ar, name_en, business_definition_ar, business_definition_en,
    numerator_expr, denominator_expr, unit, aggregation_method, reporting_period_grain, rounding_rule,
    missing_data_behavior, zero_denominator_behavior, source_priority_policy, validation_rules, approval_status
) VALUES
    ('CC_ACTIVE_BEDS', 'v1.0-provisional', 'critical_care', 'الأسرة المفعلة', 'Active Beds',
     'إجمالي أسرة الرعاية الفعالة عبر صفوف التخصصات التفصيلية (باستبعاد صفوف الإجماليات).',
     'Sum of active critical care beds across non-subtotal specialty rows.',
     'SUM(active_beds)', 'N/A', 'beds', 'sum', 'monthly', 'integer',
     'exclude_missing_retain_zero', 'not_applicable', 'master_authoritative_critical_care', 'value >= 0; exclude subtotals', 'provisional'),
    ('CC_INACTIVE_BEDS', 'v1.0-provisional', 'critical_care', 'الأسرة غير المفعلة', 'Inactive Beds',
     'إجمالي أسرة الرعاية غير المفعلة ولا تُدرج مطلقاً ضمن مقام نسبة الإشغال.',
     'Sum of inactive beds; excluded from occupancy denominator.',
     'SUM(inactive_beds)', 'N/A', 'beds', 'sum', 'monthly', 'integer',
     'exclude_missing_retain_zero', 'not_applicable', 'master_authoritative_critical_care', 'value >= 0; never in occupancy denominator', 'provisional'),
    ('CC_AVAILABLE_BED_DAYS', 'v1.0-provisional', 'critical_care', 'أيام الأسرة المتاحة (المفعلة)', 'Available Active Bed-Days',
     'مجموع الأسرة المفعلة مضروباً في عدد أيام الشهر الميلادي.',
     'Sum of active beds multiplied by exact calendar days in month.',
     'SUM(active_beds * days_in_month)', 'N/A', 'bed_days', 'sum', 'monthly', 'integer',
     'exclude_missing_retain_zero', 'not_applicable', 'master_authoritative_critical_care', 'exact calendar days 28..31', 'provisional'),
    ('CC_TREATMENT_DAYS', 'v1.0-provisional', 'critical_care', 'أيام العلاج', 'Treatment Days',
     'إجمالي أيام العلاج الفعلية المسجلة عبر صفوف التخصصات التفصيلية.',
     'Sum of treatment days (occupied bed-days) across non-subtotal rows.',
     'SUM(treatment_days)', 'N/A', 'bed_days', 'sum', 'monthly', 'integer',
     'exclude_missing_retain_zero', 'not_applicable', 'master_authoritative_critical_care', 'value >= 0; reconcile via REC-CC-01', 'provisional'),
    ('CC_OCCUPANCY_PCT', 'v1.0-provisional', 'critical_care', 'نسبة إشغال الأسرة', 'Weighted Bed Occupancy Rate',
     'نسبة أيام العلاج إلى أيام الأسرة المفعلة المتاحة (نسبة المجاميع المرجّحة) مع الإبقاء على القيم التي تتجاوز 100% وإصدار تنبيه مراجعة.',
     'Weighted ratio of treatment days to available active bed-days; preserves >100% anomalies with warning flag.',
     'SUM(treatment_days) * 100', 'SUM(active_beds * days_in_month)', 'percent', 'ratio_of_sums', 'monthly', '2_decimals',
     'exclude_missing_retain_zero', 'null_undefined', 'master_authoritative_critical_care', 'flag occupancy_exceeds_100_pct when > 100%', 'provisional'),
    ('CC_ADMISSIONS_TOTAL', 'v1.0-provisional', 'critical_care', 'إجمالي حالات الدخول', 'Total Admissions',
     'مجموع حالات الدخول عبر أوعية التغطية المالية الأربع (مجاني، نفقة دولة، تأمين، نقدي).',
     'Total admissions across all four financial coverage categories.',
     'SUM(admissions_total)', 'N/A', 'cases', 'sum', 'monthly', 'integer',
     'exclude_missing_retain_zero', 'not_applicable', 'master_authoritative_critical_care', 'checksum against coverage breakdown', 'provisional'),
    ('CC_ADMISSIONS_COVERAGE_SHARE', 'v1.0-provisional', 'critical_care', 'توزيع الدخول حسب الوعاء المالي', 'Admissions Share by Financial Coverage',
     'النسبة المئوية لحالات الدخول لكل وعاء مالي من إجمالي حالات الدخول.',
     'Percentage share of admissions per coverage bucket (Free, State Expense, Insurance, Cash).',
     'SUM(admissions_coverage) * 100', 'SUM(admissions_total)', 'percent', 'ratio_of_sums', 'monthly', '2_decimals',
     'exclude_missing_retain_zero', 'null_undefined', 'master_authoritative_critical_care', 'four shares sum to 100% within rounding tolerance', 'provisional'),
    ('CC_DISCHARGES_ALIVE', 'v1.0-provisional', 'critical_care', 'حالات الخروج أحياء', 'Discharged Alive',
     'إجمالي المرضى الذين خرجوا أحياء من الرعاية خلال الشهر.',
     'Total patients discharged alive during the reporting period.',
     'SUM(discharges_alive)', 'N/A', 'cases', 'sum', 'monthly', 'integer',
     'exclude_missing_retain_zero', 'not_applicable', 'master_authoritative_critical_care', 'value >= 0', 'provisional'),
    ('CC_DEATHS', 'v1.0-provisional', 'critical_care', 'حالات الوفيات', 'Mortality Count',
     'عدد حالات الوفيات المسجلة بوحدات الرعاية خلال الشهر (مؤشر وصفي يتطلب سياقاً إكلينيكياً).',
     'Recorded mortality count in critical care units (descriptive count requiring clinical context).',
     'SUM(deaths)', 'N/A', 'cases', 'sum', 'monthly', 'integer',
     'exclude_missing_retain_zero', 'not_applicable', 'master_authoritative_critical_care', 'clinical_context_disclaimer_required', 'provisional'),
    ('CC_DISCHARGES_TOTAL', 'v1.0-provisional', 'critical_care', 'إجمالي حالات الخروج', 'Total Discharges',
     'مجموع حالات الخروج أحياء وحالات الوفيات ويمثل المقام لنسبة الوفيات ومتوسط الإقامة.',
     'Sum of live discharges plus deaths; denominator for mortality rate and ALOS.',
     'SUM(discharges_alive + deaths)', 'N/A', 'cases', 'sum', 'monthly', 'integer',
     'exclude_missing_retain_zero', 'not_applicable', 'master_authoritative_critical_care', 'equals discharges_alive + deaths', 'provisional'),
    ('CC_MORTALITY_RATE_PCT', 'v1.0-provisional', 'critical_care', 'نسبة الوفيات من إجمالي الخروج', 'Crude Mortality Rate',
     'نسبة الوفيات إلى إجمالي حالات الخروج (أحياء + وفيات)؛ مؤشر وصفي تشغيلي لا يثبت جودة الرعاية دون مراجعة إكلينيكية.',
     'Ratio of deaths to total discharges; descriptive indicator requiring clinical case-mix review.',
     'SUM(deaths) * 100', 'SUM(discharges_total)', 'percent', 'ratio_of_sums', 'monthly', '2_decimals',
     'exclude_missing_retain_zero', 'null_undefined', 'master_authoritative_critical_care', 'mandatory_clinical_context_guardrail', 'provisional'),
    ('CC_ALOS_DAYS', 'v1.0-provisional', 'critical_care', 'متوسط مدة الإقامة', 'Average Length of Stay (ALOS)',
     'متوسط أيام العلاج لكل حالة خروج خلال الشهر.',
     'Average treatment days per total discharge during the reporting month.',
     'SUM(treatment_days)', 'SUM(discharges_total)', 'days', 'ratio_of_sums', 'monthly', '2_decimals',
     'exclude_missing_retain_zero', 'null_undefined', 'master_authoritative_critical_care', 'null when discharges_total == 0', 'provisional'),
    ('CC_BED_TURNOVER', 'v1.0-provisional', 'critical_care', 'معدل دوران السرير', 'Bed Turnover Rate',
     'عدد حالات الخروج لكل سرير مفعل خلال الشهر.',
     'Total discharges per active bed during the reporting month.',
     'SUM(discharges_total)', 'SUM(active_beds)', 'patients_per_bed', 'ratio_of_sums', 'monthly', '2_decimals',
     'exclude_missing_retain_zero', 'null_undefined', 'master_authoritative_critical_care', 'uses active_beds only; null when active_beds == 0', 'provisional');

PRAGMA user_version = 6;
