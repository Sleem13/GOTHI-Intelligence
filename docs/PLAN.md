# Incremental implementation plan

## Executive presentation review

The presentation branch builds on RC.2. Its acceptance gate covers the approved-snapshot dashboard, both synthetic imports, evidence-linked questions, separate review, both downloads, responsive layouts and targeted accessibility checks. Route the draft PR to develop after the pending baseline integration and owner review. [Evidence](reviews/EXECUTIVE_EXPERIENCE.md)

## Sprint 4 candidate

The executive `v0.1.0-rc.2` candidate retains the Arabic workflow, native synthetic demo, backup and restore, and runnable paired study. Feature-freeze hardening corrects evaluation claims, disables the experimental classifier, and limits unsupported answers. Keep the facility and date intake limits. Stable release requires owner acceptance. Institutional security and operating design need separate authorization. [Release evidence](reviews/FINAL_RELEASE_REPORT.md) · [Pilot design](deployment/INSTITUTIONAL_PILOT_READINESS.md) · [Institutional data domains](deployment/INSTITUTIONAL_DATA_DOMAIN_MAPPING.md)

## Seed (implemented)
- [x] deterministic synthetic demo (3 fictional units × 90 days)
- [x] validation, quarantine, weighted KPIs, completeness, health and demo endpoint
- [x] backend tests and CI config (local test run; remote workflow not executed)
- [x] development instructions and proposed requirements

## Sprint 1 — vertical slice

Implementation and acceptance order

1. Freeze the seed behavior and synthetic gold inputs. Exercise weighted occupancy, validity and explicit scope before changing implementation.
2. Add bounded CSV/XLSX intake and typed evidence. Duplicate keys quarantine every identifiable occurrence, including when another field fails validation.
3. Store complete runs transactionally with distinct immutable IDs, explicit validation and analysis events, and paginated evidence. Keep preview ephemeral.
4. Wire the Arabic RTL dashboard and import view to the local API. Verify demo creation, file preview, confirmation, result retrieval and quality views.
5. Recompute the gold results and separately review file boundaries, data retention, local access and setup. Rerun backend and frontend checks after fixes.
- [x] Versioned capacity, scope, issue, provenance, metrics and run contracts, with immutable run IDs.
- [x] Bounded CSV/XLSX intake with explicit mapping, source-line quarantine evidence, and rejection of unsupported workbook content.
- [x] Local SQLite schema migration, atomic run creation, evidence, provenance and status events.
- [x] FastAPI endpoints for persisted demos, ephemeral upload preview, validation and analysis, run details and paginated evidence.
- [x] Arabic RTL React/TypeScript/Vite dashboard, import preview and data quality views connected to the local API.
- [x] Local setup, frontend lockfile, Python constraints, verification commands, performance baseline and review record.

### Functional correctness and KPI review

- The frozen CSV fixture independently yields 60 / 110 bed-days = 54.55% weighted occupancy and 3 / 4 unit-days = 75% completeness. A reported zero on the scope end date retains a zero numerator and denominator, with occupancy undefined.
- For the unchanged seed, independent filtering and summation found 267 of 270 valid unit-days, 13,254 occupied bed-days out of 17,760 (74.63%), and 139 of 200 occupied beds on the scope end date (69.5%). Completeness is 98.89%.
- Review caught strict date reconstruction errors on saved runs and an RTL ambiguity in fraction labels. Reload tests and explicit Arabic count labels cover the corrected behavior. The browser exercised demo creation, CSV preview and save, reload, issue/gap/valid-row evidence, and responsive layout. Backend integration tests exercise XLSX and explicit remapping.

### Security, governance, maintainability and reproducibility review

- Checked streamed size and time bounds, archive preflight, content and field restrictions, error redaction, local Host/Origin restrictions, and what SQLite retains. Added a test for failed evidence writes, verified rollback and retry, and verified four concurrent demo creations produce complete distinct runs.
- Tightened ZIP codec allowlisting, added an upload receive deadline, removed third-party assets from the local API index, and persisted only canonical column positions for reproducible mapping. The default database moved outside the checkout to avoid syncing through standard checkout folders such as OneDrive. Dependencies resolve from the committed constraints and npm lockfile. CI now covers Python and frontend checks on future runs.
- This PoV is scoped to a single workstation and its operator. Authentication, tamper-resistant audit, retention policy, at-rest encryption, institutional review and a production threat model are pending.

### Local measurement

On Windows 11 build 26200, Intel i7-6600U (2 cores, 4 threads), Python 3.12.10 and SQLite 3.49.1, 30 sequential warm FastAPI TestClient demo creates with temporary SQLite had a 31.1 ms median and 32.6 ms p95. One separate traced request peaked at 473 KiB of tracked Python allocations. These figures cover synthetic demo creation including SQLite commits. Full-process memory, browser timing, clinical or institutional impact and manual-baseline comparison remain unmeasured.

Local verification used a fresh Python 3.12 environment and a clean `npm ci` with Node.js 26.1.0. All 24 backend and 3 UI tests passed. Python dependency checks, frontend lint, type checking and build passed. GitHub Actions has yet to run.

### Independent release gate

The initial [Sprint 1 release gate](reviews/SPRINT_01_RELEASE_REPORT.md) assigned a conditional pass for the local synthetic workflow. The complete final gate passed on baseline `1570acc`, including 27 backend and 6 frontend tests, lint, type checking, build and both dependency audits. The private `main` and `develop` share that baseline with `main` as default. [Final CI run](https://github.com/Sleem13/GOTHI-Intelligence/actions/runs/47532455750)

## Sprint 2 — review and evidence
- [x] Implement a bilingual versioned KPI registry and evidence-backed reporting with immutable snapshots, two-person approval and Arabic PDF/XLSX.
- [x] Add synthetic local identity, role checks, audit, policy and alerts. Preserve existing synthetic runs through the SQLite v2 migration.
- [x] Execute the reproducible gold workflow and draft the paired manual-versus-assisted protocol. [Benchmark](evaluation/POV_BENCHMARK.md)
- [x] Run separate functional and security reviews and collect local verification. [Sprint 2 release](reviews/SPRINT_02_RELEASE_REPORT.md)

## Sprint 3 — bounded Copilot

- [x] Add a typed deterministic runtime, versioned tools and agents, scoped evidence, a manual draft confirmation, and durable execution history.
- [x] Deliver Arabic and English Copilot interactions and an Arabic agent control center with synthetic facility grants.
- [x] Execute the bilingual gold corpus, provider-failure and authorization tests, and internal and supported-upload benchmarks. [Evaluation](evaluation/AGENT_EVALUATION.md) · [Benchmark](evaluation/CPU_BENCHMARK.md)
- [x] Prepare the counterbalanced manual-versus-assisted experiment. [Protocol](evaluation/PAIRED_POV_PROTOCOL.md)

## Sprint 4 — release candidate

- [x] Package the paired study and validate the blank capture and analysis.
- [x] Measure the local classifier, executive workflow and limited concurrent behavior.
- [x] Document institutional facility authorization, identity integration, audit, recovery and retention gaps.
- [ ] Run the human study and complete stable release acceptance.

## Institutional pilot (not authorized by this repository)
Confirm real KPI dictionary, permissions, infrastructure, ownership, security and approved data sample. Compare manual and new process in shadow mode. No production or public hosting until authorized.

## Command Center feature branch

Review the six integrated synthetic workspaces on the dedicated branch. Keep stable v0.1.0 intact. Obtain independent final review and owner acceptance before integration.


## Operational readiness rehearsal

Operational rehearsal now covers shared facility authorization, migrated approval evidence, independent audit receipts and synthetic PostgreSQL staging. Institutional readiness depends on a serving database adapter, identity integration, protected external storage, approved recovery objectives and representative infrastructure trials.

## Advanced visual milestone · 2026-12-06

Review the specialized dashboards, simulation arithmetic, source scope, responsive and fullscreen behavior and nine synthetic browser captures on the advanced visual branch. Record institutional readiness separately. [Implementation and measurements](design/ADVANCED_VISUAL_INTELLIGENCE.md)

## Institutional production readiness milestone · 2026-12-07

Dedicated branch `feature/institutional-production-readiness` (branched from integrated readiness commit `c15542f`):
- [x] Deterministic executive performance analytics (`backend/gothi/performance.py`): ranked facility scorecards (100%-complete facilities only), facility × day occupancy matrix distinguishing valid/zero/missing/invalid observations, day-of-week utilization profile, and evidence-linked decision-support findings respecting configured local policy without fabricating thresholds.
- [x] Interactive executive visualizations (`frontend/src/PerformanceAnalytics.tsx`): multi-facility daily trend SVG with series toggle and accessible data table fallback, ranked scorecard bars with optional policy limit line, facility × day heatmap matrix, day-of-week bar chart, and findings cards with direct evidence inspection.
- [x] Bilingual Arabic (RTL) and English (LTR) Executive Export Studio (`backend/gothi/studio_contract.py`, `studio_api.py`, `studio_render.py`, `frontend/src/ReportingStudio.tsx`): styled Excel dashboards with KPI cards, native charts, conditional formatting and formula-safe strings; vector-charted executive PDF reports with cover KPI cards and findings; native editable PowerPoint decks with cover, KPI cards, findings, editable charts, styled tables, and speaker notes; bilingual SVG/PNG infographics; audit logging of export language and data classification.
- [x] Full Arabic/English UI localization (`frontend/src/i18n.tsx`) with dynamic `dir`/`lang` switching (`EN` / `عربي`), reduced-motion styling, and persistent `HANDOFF.md`.
- [x] Phase 4 real-browser bilingual QA (`scripts/rehearse_ui.py --next-generation`, `scripts/rehearse_studio.py`, `scripts/rehearse_acceptance.py`), complete localization of all 7 remaining views, Arabic PNG shaping (`backend/gothi/arabic_shape.py`), WCAG/visual defect remediation, and acceptance/readiness reports (`INSTITUTIONAL_ACCEPTANCE_REPORT.md`, `PRODUCTION_READINESS_MATRIX.md`, `UI_UX_VALIDATION_REPORT.md`).
- [x] Phase 4.1 release candidate assurance: 6-worktree reconciliation (`WORKTREE_RECONCILIATION_REPORT.md`), independent analytics/export/Arabic-shaping integrity audit (`scripts/verify_phase41_integrity.py`, `-12.35` fix), synthetic 10→100 facility scale benchmark (`scripts/benchmark_scale.py`, `PERFORMANCE_BENCHMARK_REPORT.md`), full 11-gate sequential final-commit regression (`scripts/run_phase41_regression.py`), SHA-256 artifact manifest (`ACCEPTANCE_ARTIFACT_MANIFEST.json`), desktop Office checklist (`OFFICE_MANUAL_ACCEPTANCE_CHECKLIST.md`), institutional infrastructure blueprint (`INSTITUTIONAL_INFRASTRUCTURE_PLAN.md`), and release candidate package (`RELEASE_CANDIDATE_REPORT.md`).
- [ ] Visual inspection of `.xlsx`/`.pptx` in Microsoft Office (`OFFICE_MANUAL_ACCEPTANCE_CHECKLIST.md`), remote Draft PR + CI verification on `develop`, reconciliation of prior uncommitted worktrees, and separate owner review before merging into `develop` or `main`.

## Institutional Transformation Phase A — Discovery & Architecture · 2026-12-09

Dedicated branch `feature/institutional-phase-a-discovery` (branched independently from CI-verified `feature/institutional-production-readiness` at `6f109cb`, preserving unverified Phase 5.1 branch `feature/postgresql-serving-adapter` at `ed00037` untouched):
- [x] Non-destructive read-only structural discovery across all 8 authorized institutional document archetypes (`DOC-01`–`DOC-08`) with zero raw operational data, PII, or asset identifiers committed to Git.
- [x] Authored complete 14-document Phase A institutional architecture & specification package under `docs/institutional/` (`SOURCE_CATALOG.md`, `BUSINESS_WORKFLOW_SPEC.md`, `DATA_DICTIONARY.md`, `KPI_DICTIONARY.md`, `FACILITY_REGISTRY_SPEC.md`, `EXCEL_MAPPING_SPEC.md`, `RECONCILIATION_SPEC.md`, `CANONICAL_SCHEMA.md`, `API_CONTRACTS.md`, `UI_WORKFLOW_SPEC.md`, `REPORTING_SPEC.md`, `REAL_WORKFLOW_GAP_ANALYSIS.md`, `IMPLEMENTATION_BACKLOG.md`, `CRITICAL_CARE_PILOT_ACCEPTANCE.md`).
- [x] Delivered sanitized non-destructive structural profiler (`scripts/discover_institutional_sources.py`), synthetic institutional workbook fixture generator (`scripts/generate_synthetic_institutional_fixtures.py`), Critical Care golden oracle (`tests/fixtures/institutional_critical_care_synthetic.json`), and acceptance test suite (`tests/test_institutional_discovery.py`).
- [x] Hardened `.gitignore` against accidental staging of `data/real_unorganized_data/`, `data/institutional/`, and non-acceptance Office/PDF files.
- [ ] Owner checkpoint review & sign-off on Phase A specifications and unresolved institutional decisions + confirmed remote CI pass on `feature/postgresql-serving-adapter` (`ed00037`) before executing Phase B (`v5`) database migrations.
