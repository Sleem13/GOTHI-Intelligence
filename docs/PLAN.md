# Incremental implementation plan

## Seed (implemented)
- [x] deterministic synthetic demo (3 fictional units × 90 days)
- [x] validation, quarantine, weighted KPIs, completeness, health and demo endpoint
- [x] backend tests and CI config (local test run; remote workflow not executed)
- [x] development instructions and proposed requirements

## Sprint 1 — vertical slice
- [ ] versioned schemas, typed workflow outputs, normalized issue taxonomy and immutable run IDs
- [ ] bounded CSV/XLSX intake using explicit column mapping, no macros/formula execution, zip/resource limits, strict schema and row caps; reject malformed input with actionable errors; add tests
- [ ] SQLite persistence with migrations, run/row/issues/metrics/provenance, status transitions and audit events; no raw payload logging; synthetic fixtures only
- [ ] API contracts for synthetic run creation, upload preview, validation, analysis and run details; pagination and consistent errors
- [ ] React + TypeScript + Vite RTL dashboard and data quality view; wire real endpoints; no fabricated values; add UI tests/build
- [ ] document commands, dependencies/lockfiles, performance baseline and limitations; run all checks and review diff

## Sprint 2 — review and evidence
- [ ] reporting draft, data-source evidence, approval state and local export; safe spreadsheet export
- [ ] actor identity and role enforcement before any network/shared access, audit records, threat model
- [ ] evaluation suite (gold metrics, injected errors, precision/recall, paired timing, CPU/RAM)

## Sprint 3 — optional intelligence
- [ ] deterministic question routing over approved read-only tools; optional LLM adapter disabled by default, no external egress; evidence checks
- [ ] Docker Compose for local demo, docs, release review

## Institutional pilot (not authorized by this repository)
Confirm real KPI dictionary, permissions, infrastructure, ownership, security and approved data sample. Compare manual and new process in shadow mode. No production or public hosting until authorized.
