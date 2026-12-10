-- Explicit PostgreSQL staging rollback for Schema v6 -> v5
DROP INDEX IF EXISTS inst_observations_period_cat;
DROP TABLE IF EXISTS institutional_observations;
DROP INDEX IF EXISTS calc_kpi_results_lookup;
DROP TABLE IF EXISTS calculated_kpi_results;
DROP INDEX IF EXISTS calc_snapshots_period_domain;
DROP TABLE IF EXISTS calculation_snapshots;
DROP TABLE IF EXISTS kpi_definitions_v2;
