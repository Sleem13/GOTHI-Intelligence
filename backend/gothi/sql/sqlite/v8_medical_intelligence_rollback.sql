-- Explicit SQLite rollback for Schema v8 -> v7
DROP INDEX IF EXISTS idx_analyst_corrections_finding;
DROP TABLE IF EXISTS analyst_corrections;
DROP INDEX IF EXISTS idx_analytical_findings_task;
DROP TABLE IF EXISTS analytical_findings;
DROP TABLE IF EXISTS facility_service_applicability;
DROP INDEX IF EXISTS idx_op_ctx_facility_period;
DROP TABLE IF EXISTS operational_context_events;

PRAGMA user_version = 7;
