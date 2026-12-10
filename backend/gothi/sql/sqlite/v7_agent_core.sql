-- GOTHI Intelligence Schema v7 — Agent-First Core Runtime, Checkpoints, Traces & Institutional Policy Versions (SQLite)
-- Additive migration preserving v1-v6 tables intact.

CREATE TABLE IF NOT EXISTS agent_tasks (
    id TEXT PRIMARY KEY,
    actor_id TEXT NOT NULL REFERENCES users(id),
    correlation_id TEXT NOT NULL,
    language TEXT NOT NULL CHECK(language IN ('ar', 'en')),
    mode TEXT NOT NULL DEFAULT 'synthetic' CHECK(mode IN ('synthetic', 'official')),
    state TEXT NOT NULL CHECK(state IN (
        'QUEUED', 'PLANNING', 'RUNNING', 'PAUSED', 'AWAITING_CONFIRMATION',
        'SUCCEEDED', 'PARTIAL_SUCCEEDED', 'ABSTAINED', 'REFUSED', 'FAILED', 'CANCELLED'
    )),
    execution_tier TEXT NOT NULL DEFAULT 'deterministic' CHECK(execution_tier IN (
        'deterministic', 'mock_provider', 'local_llm', 'external_llm'
    )),
    provider_name TEXT NOT NULL DEFAULT 'deterministic',
    model TEXT,
    plan_version INTEGER NOT NULL DEFAULT 0,
    replan_count INTEGER NOT NULL DEFAULT 0,
    active_plan_json TEXT,
    plan_history_json TEXT NOT NULL DEFAULT '[]',
    result_json TEXT,
    verification_json TEXT,
    scope_facility_ids_json TEXT NOT NULL DEFAULT '[]',
    error_code TEXT,
    expires REAL NOT NULL,
    worker_active INTEGER NOT NULL DEFAULT 0 CHECK(worker_active IN (0, 1)),
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_agent_tasks_actor_created
    ON agent_tasks(actor_id, created_at DESC);

CREATE INDEX IF NOT EXISTS idx_agent_tasks_state_expires
    ON agent_tasks(state, expires);

CREATE TABLE IF NOT EXISTS agent_task_checkpoints (
    id TEXT PRIMARY KEY,
    task_id TEXT NOT NULL REFERENCES agent_tasks(id) ON DELETE CASCADE,
    checkpoint_seq INTEGER NOT NULL,
    plan_version INTEGER NOT NULL,
    state TEXT NOT NULL,
    completed_steps_json TEXT NOT NULL,
    working_memory_json TEXT NOT NULL,
    created_at TEXT NOT NULL,
    UNIQUE(task_id, checkpoint_seq)
);

CREATE INDEX IF NOT EXISTS idx_agent_checkpoints_task_seq
    ON agent_task_checkpoints(task_id, checkpoint_seq DESC);

CREATE TABLE IF NOT EXISTS agent_task_traces (
    id TEXT PRIMARY KEY,
    task_id TEXT NOT NULL REFERENCES agent_tasks(id) ON DELETE CASCADE,
    seq INTEGER NOT NULL,
    step_id TEXT NOT NULL,
    tool_name TEXT NOT NULL,
    tool_version TEXT NOT NULL,
    access_mode TEXT NOT NULL,
    status TEXT NOT NULL CHECK(status IN ('SUCCEEDED', 'FAILED', 'REFUSED', 'RETRIED')),
    arguments_redacted_json TEXT NOT NULL,
    output_digest TEXT,
    duration_ms REAL NOT NULL,
    error_code TEXT,
    recorded_at TEXT NOT NULL,
    UNIQUE(task_id, seq)
);

CREATE INDEX IF NOT EXISTS idx_agent_traces_task_seq
    ON agent_task_traces(task_id, seq ASC);

CREATE TABLE IF NOT EXISTS institutional_policy_versions (
    policy_id TEXT NOT NULL,
    version TEXT NOT NULL,
    conflict_code TEXT NOT NULL,
    policy_type TEXT NOT NULL,
    effective_from TEXT NOT NULL,
    effective_to TEXT,
    status TEXT NOT NULL CHECK(status IN ('candidate', 'provisional_synthetic', 'approved', 'deprecated')),
    config_json TEXT NOT NULL,
    approved_by TEXT,
    approved_at TEXT,
    created_at TEXT NOT NULL,
    PRIMARY KEY (policy_id, version)
);

-- Seed sanitized policy configurations for C01, C02, C13, C19, C24 (zero restricted policy text)
INSERT OR IGNORE INTO institutional_policy_versions (
    policy_id, version, conflict_code, policy_type, effective_from, effective_to, status, config_json, approved_by, approved_at, created_at
) VALUES
    ('POL-C01-SIG-CHANGE', 'v1.0-synthetic', 'C01', 'significant_change', '2026-01-01', NULL, 'provisional_synthetic',
     '{"threshold_pct":"25","operator":">=","official_active":false}', NULL, NULL, '2026-12-10T00:00:00+00:00'),
    ('POL-C02-BASELINE-ROUTINE', 'v1.0-synthetic', 'C02', 'baseline_comparison', '2026-01-01', NULL, 'provisional_synthetic',
     '{"purpose":"routine_significant_change","strategy":"prior_period","official_active":false}', NULL, NULL, '2026-12-10T00:00:00+00:00'),
    ('POL-C02-H1-2026-CANDIDATE', 'v1.0-candidate', 'C02', 'baseline_comparison', '2026-07-01', NULL, 'candidate',
     '{"purpose":"achievement_classification","strategy":"fixed_window_mean","baseline_periods":["2026-01","2026-02","2026-03","2026-04","2026-05","2026-06"],"official_active":false}', NULL, NULL, '2026-12-10T00:00:00+00:00'),
    ('POL-C13-REPORT-STYLE', 'v1.0-provisional', 'C13', 'report_presentation', '2026-01-01', NULL, 'provisional_synthetic',
     '{"official_word_pdf":"official_black_only","analyst_ui":"analyst_white_gold","official_active":false}', NULL, NULL, '2026-12-10T00:00:00+00:00'),
    ('POL-C19-ROUNDING', 'v1.0-provisional', 'C19', 'rounding', '2026-01-01', NULL, 'provisional_synthetic',
     '{"rounding_mode":"ROUND_HALF_UP","decimals":2,"preserve_unrounded":true,"round_baseline_before_pct_change":null,"official_active":false}', NULL, NULL, '2026-12-10T00:00:00+00:00'),
    ('POL-C24-TERMINOLOGY', 'v1.0-adr028', 'C24', 'terminology', '2026-01-01', NULL, 'approved',
     '{"standard":"ADR-028","legacy_profile_opt_in":true}', 'owner-adr-028', '2026-12-10T00:00:00+00:00', '2026-12-10T00:00:00+00:00');

PRAGMA user_version = 7;
