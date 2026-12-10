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
- [x] Phase 4.2 unified integration traceability (`PR_INTEGRATION_TRACEABILITY_MATRIX.md`): verified PRs #7, #8, #9 are direct Git ancestors of `8fcd5f7` and recorded independently confirmed GitHub Actions `Sprint checks` Run #36 (`success`).
- [x] Phase 5.1 PostgreSQL serving persistence (`feature/postgresql-serving-adapter`, `ed00037`): verified in GitHub Actions Run #40 (`success`, 8/8 live PG tests, 32/32 audit completeness, synthetic benchmark recorded in `PRODUCTION_READINESS_MATRIX.md`).
- [ ] Visual inspection of `.xlsx`/`.pptx` in Microsoft Office (`OFFICE_MANUAL_ACCEPTANCE_CHECKLIST.md`), reconciliation of prior uncommitted worktrees, and separate owner review before merging into `develop` or `main`.

## Institutional Transformation Phase A — Discovery & Architecture · 2026-12-09

Dedicated branch `feature/institutional-phase-a-discovery` (`c4358e0`, verified in GitHub Actions Run #41 `success`):
- [x] Non-destructive read-only structural discovery across all 8 authorized institutional document archetypes (`DOC-01`–`DOC-08`) with zero raw operational data, PII, or asset identifiers committed to Git.
- [x] Authored complete 14-document Phase A institutional architecture & specification package under `docs/institutional/`.
- [x] Delivered sanitized non-destructive structural profiler (`scripts/discover_institutional_sources.py`), synthetic institutional workbook fixture generator (`scripts/generate_synthetic_institutional_fixtures.py`), Critical Care golden oracle (`tests/fixtures/institutional_critical_care_synthetic.json`), and acceptance test suite (`tests/test_institutional_discovery.py`).
- [x] Hardened `.gitignore` against accidental staging of `data/real_unorganized_data/`, `data/institutional/`, and non-acceptance Office/PDF files.

## Institutional Transformation Phase B — Institutional Data Foundation · 2026-12-10

Dedicated branch `feature/institutional-data-foundation` (reconciled integration merge `1bdd6848f8002c2b07f4ee0207469a23cd4ba7db` of Phase 5.1 `ed00037` [CI Run #40 PASS] + Phase A `c4358e0` [CI Run #41 PASS]):
- [x] Shared `RunStore` protocol (`db_adapter.py`) + `BaseRunStore` decoupling `SqliteRuns` and `PostgresRuns`, plus explicit dialect-specific SQL migration files `backend/gothi/sql/{sqlite,postgres}/v5_foundation.sql` and `v5_foundation_rollback.sql`.
- [x] Database-backed Facility Registry, Reporting Groups, Domain Participation, collision-proof Arabic Alias Resolver, and fail-closed `facility_grants_v2` authorization (`backend/gothi/institutional_registry.py`) preserving all `/v1` synthetic endpoints intact.
- [x] Isolated hardened institutional Excel intake (`backend/gothi/institutional_intake.py`) with bounded archive/sheet/cell/timeout limits, anchor-based multi-sheet merged-header extraction, 9-state value semantics, missing-formula-cache preservation, `row_grain` double-count prevention, and versioned duplicate-file detection.
- [x] Governed cross-source reconciliation foundation (`backend/gothi/institutional_reconciliation.py`) supporting `REC-CC-01` (Master authoritative for Critical Care only), append-only `reconciliation_decisions`, and zero silent overwrites.
- [x] Versioned `/v2/*` FastAPI routes (`backend/gothi/institutional_api.py`) and bilingual Arabic RTL / English LTR Institutional Data Hub UI (`frontend/src/InstitutionalDataHub.tsx`, `institutionalApi.ts`) with preflight preview, alias mapping, validation/quarantine summary, cell-level provenance inspector, and REC-CC-01 reconciliation queue.
- [x] Acceptance test suite (`tests/test_institutional_phase_b.py`, `frontend/src/InstitutionalDataHub.test.tsx`), live PostgreSQL v5 migration/rollback/registry integration checks (`tests/test_postgres_serving.py`), real-browser Chrome rehearsal (`scripts/rehearse_phase_b.py`), and `PHASE_B_ACCEPTANCE_REPORT.md`.

## Institutional Transformation Phase C1 — Critical Care Vertical Slice · 2026-12-10

Dedicated branch `feature/critical-care-vertical-slice` (branched from owner-integrated `develop` at `ac6979ade389278dcc530bdf657591eebdf4a4f7`):
- [x] Additive dialect-specific `v6` Critical Care schema (`backend/gothi/sql/{sqlite,postgres}/v6_critical_care.sql` and `v6_critical_care_rollback.sql`) introducing `kpi_definitions_v2` (13 provisional Critical Care KPIs), SHA-256-sealed `calculation_snapshots`, relational `calculated_kpi_results`, and official 4-category `institutional_observations`.
- [x] Deterministic Critical Care KPI engine (`backend/gothi/critical_care_kpis.py`) validated with `0.00`-tolerance parity against `tests/fixtures/institutional_critical_care_synthetic.json` (Intensive `76.34%` occupancy / `8.24%` mortality / `6.68` ALOS / `3.54` turnover; Intermediate `75.0%` occupancy / `10.0%` mortality / `9.3` ALOS / `2.5` turnover), preserving `>100%` audit anomalies, excluding inactive beds from occupancy denominators, returning `NULL` on zero denominators, blocking snapshot approval on unresolved `REC-CC-01` conflicts, and enforcing fail-closed facility grants and two-person separation of duties.
- [x] Single-snapshot White & Gold exporters (`backend/gothi/critical_care_export.py`) producing formula-safe `.xlsx`, HarfBuzz `.pdf`, and native editable `.pptx` decks bound to one sealed `calculation_snapshot_id` with exact UI == XLSX == PDF == PPTX numeric parity.
- [x] Bilingual White & Gold Critical Care Intelligence dashboard (`frontend/src/CriticalCareDashboard.tsx`, `criticalCareApi.ts`) integrated into the simplified 6-section `الرعايات` workspace with multi-period filtering, facility cross-filtering, financial coverage donut, historical trends, interactive Facility × Specialty occupancy heatmap, clickable Cell-Level Provenance `<dialog>`, and evidence-linked official 4-category observations.
- [x] Full verification: `tests/test_critical_care_phase_c1.py`, `114 passed, 1 skipped` (live PG on CI) backend suite, `16/16` frontend Vitest files (`39/39` tests), 4-viewport Chromium acceptance (`scripts/rehearse_phase_c1.py`, 5 screenshots, 0 px overflow, 0 serious WCAG violations), zero regressions on `rehearse_b2_redesign`, `rehearse_phase_b`, `rehearse_ui --visual`, and `rehearse_studio`, and `PHASE_C1_ACCEPTANCE_REPORT.md`.
- [x] Local Runtime Recovery, Windows Launcher (`START_GOTHI.bat`, `scripts/start_local.ps1`), Dynamic Build Identity (`GET /v1/version`, `BuildIdentityPanel.tsx`), and Modular Google Drive Source Provider (`backend/gothi/source_providers.py`, `/v2/sources/*`, `.env.gdrive.example`, unified `رفع ملف محلي` + `استيراد من Google Drive` inside `InstitutionalDataHub.tsx`), verified live on `http://127.0.0.1:8000` + `http://127.0.0.1:5173` (`LOCAL_RUNTIME_RECOVERY_REPORT.md`, `SOURCE_PROVIDER_ARCHITECTURE.md`, `GOOGLE_DRIVE_INTEGRATION_SPEC.md`, `DATA_SYNCHRONIZATION_POLICY.md`).
- [x] **Checkpoint B2 — Premium White & Gold Institutional Upgrade & Official Terminology Standard (`feature/institutional-data-foundation`):** Feature disposition audit (`FEATURE_DISPOSITION_MATRIX.md`), product scope (`PRODUCT_SCOPE.md`), Premium White & Gold design system (`DESIGN_SYSTEM.md`, `institutionalTheme.css`, `InstitutionalPrimitives.tsx`), official `الملاحظات`/`Observations` terminology standard (`INSTITUTIONAL_TERMINOLOGY.md`, `terminology.py`, `terminology.ts`, regression tests), simplified 6+2 business navigation + white sidebar + global search + contextual Copilot + Executive Presentation Mode (`App.tsx`, `ExecutiveOverview.tsx`, `DomainWorkspaces.tsx`), White & Gold report export upgrade (`studio_render.py`, `exporting.py`), 4-viewport Chromium visual acceptance (`VISUAL_ACCEPTANCE_REPORT.md`, 0 px overflow, 0 WCAG 2.1 AA violations), and full regression verification (`rehearse_ui --visual`, `rehearse_studio`, `rehearse_phase_b`, 15 Vitest files / 38 tests, full backend pytest suite).
- [ ] Confirm remote GitHub Actions CI (`backend`, `frontend`, live `postgres-migration`) passes on `feature/institutional-data-foundation` and obtain owner review before beginning Checkpoint C1 (Critical Care Deterministic KPI Engine & Dashboard).

## Phase 0 Baseline Verification & Phase 1A Agent-First Core Foundation · 2026-12-10

- [x] **Phase 0 Baseline Gate (`feature/critical-care-vertical-slice` @ `a2f1c4fd20ece99ff46f059467ec5915ad6c0f84`):** Verified matching remote SHA, GitHub Actions Run #49 (`backend`, `postgres-migration` live v6 migration/rollback, `frontend` all `success`), `118 passed, 1 skipped` backend tests, `0.00`-tolerance Critical Care golden-oracle parity, and `17/17` frontend test files (`43/43` tests) + lint/typecheck/build.
- [x] **Isolated Phase 1A Branch (`feature/agent-core-foundation`):** Branched cleanly in isolated worktree without modifying `main`, `develop`, `feature/critical-care-vertical-slice`, or the dirty OneDrive checkout.
- [x] **Additive Schema `v7` (`sql/{sqlite,postgres}/v7_agent_core.sql` + rollback):** Added `agent_tasks`, `agent_task_checkpoints`, `agent_task_traces`, and `institutional_policy_versions` with forward migration and `v7 → v6` rollback tests.
- [x] **Model-Independent `LLMProvider` & Deterministic Fallback (`backend/gothi/agent_provider.py`):** Implemented `LLMProvider`, `DeterministicAgentProvider`, `ScriptedMockLLMProvider`, `OpenAICompatibleLLMProvider`, and `assert_egress_safe` pre-egress guard.
- [x] **Closed Typed Tool Registry & Checkpointed Orchestrator (`agent_tools.py`, `agent_runtime.py`, `agent_verify.py`, `agent_api.py`):** Added 9 typed v2 tools (`AGENT_TOOLS`), `/v2/agent/*` routes, checkpointed pause/resume, bounded replanning, transient retry, cancellation, confirmation-gated snapshot proposals, and numeric hallucination / ADR-028 terminology / clinical disclaimer verification.
- [x] **Institutional Policy Engine (`backend/gothi/institutional_policies.py`):** Implemented `Decimal`/`ROUND_HALF_UP`, C19 dual baseline rounding visibility, C01 configurable synthetic threshold, C02 effective-date versioned lookup, C13/C24 profile resolution, and C01–C24 official-claim abstention gate.
- [x] **Phase 1A Release Qualification (`feature/agent-core-foundation` @ `61f2d56cafe05d8f7d69286dade38f6198742b6c`, Run #50 PASS):** Sanitized branch security audit, claim-level semantic verification (`verifier_version = 2.1.0`, `VerifiedClaim`, 8 adversarial failure tests), 11 runtime reliability & hardening checks, 4-layer external model egress boundary, expanded live PostgreSQL stateful `v6 -> v7 -> v6 -> v7` + `/v2/agent/*` tests, provider-independent evaluation harness (`scripts/evaluate_agent_phase1a.py` with `AG01`–`AG12`), and sanitized `T01`–`T22` traceability matrix (`12` implemented/passed, `2` blocked by policy, `2` deferred, `6` out-of-domain).

## Phase 1B Institutional Medical Analytical Intelligence · 2026-12-10

Dedicated branch `feature/medical-analytical-intelligence` (branched from qualified Phase 1A baseline `61f2d56cafe05d8f7d69286dade38f6198742b6c`):
- [x] **Additive Schema `v8` (`sql/{sqlite,postgres}/v8_medical_intelligence.sql` + rollback):** Added `operational_context_events`, `facility_service_applicability`, `analytical_findings`, and `analyst_corrections`, seeded `NICU_INCUBATORS` (`T20`), and verified forward `v7 -> v8` migration + `v8 -> v7 -> v6` rollback/re-migration preservation.
- [x] **Executable Knowledge Engine & Medical Analytical Classification (`backend/gothi/institutional_knowledge.py`):** Integrated `P1`–`P11` institutional priorities, operational input taxonomy, `T16` facility/service non-applicability suppression, `BR-009` documented repair rebound guard, 9 analytical finding classifications, DrEssam-benchmarked ADR-028 Arabic preview, and separated internal discrepancy register.
- [x] **Cell-Level Provenance, Intelligent `REC-CC-01` Diagnosis & 13 Closed Tools (`institutional_reconciliation.py`, `agent_tools.py`):** Added `retrieve_institutional_knowledge`, `inspect_cell_evidence`, `diagnose_discrepancies`, and confirmation-gated `propose_discrepancy_resolution` (`AWAITING_CONFIRMATION` -> `/confirm` without mutating raw `validated_observations`).
- [x] **Non-Destructive Analyst Feedback & Semantic Verifier `v2.2.0` (`analyst_feedback.py`, `agent_verify.py`, `agent_api.py`, `agent_contracts.py`):** Added versioned `analyst_corrections` (`v1 -> v2`, `promotes_to_global_policy = False`), `/v2/agent/{operational-context,service-applicability,tasks/{id}/findings,tasks/{id}/preview,findings/{id}/corrections}`, verifier checks across `StructuredAnalyticalFinding`, and `UnifiedAnalyticalOutputContract`.
- [x] **Phase 1B Evaluation, Live Local LLM Integration Probe & 15-Step Synthetic Demo (`scripts/evaluate_agent_phase1b.py`, `scripts/demo_phase1b_critical_care.py`, `tests/test_agent_phase_1b_intelligence.py`):** Verified `12/12` unseen deterministic scenarios, executed real local `Ollama gemma3:4b` evaluation with strict non-fallback separation (`0` non-fallback passes / `12` safe deterministic fallbacks due to >90s CPU latency), updated `T01`–`T22` (`14` passed including `T16` & `T20`), and verified `PHASE_1B_MEDICAL_INTELLIGENCE_REPORT.md`.
## Single-Branch Main Consolidation & Next Tasks · 2026-12-10

- [x] **Owner-Authorized Consolidation into `main` (`ADR-034`):** Integrated Phase 1B (`feature/medical-analytical-intelligence` @ `c61cac2`) alongside all prior verified capabilities onto `main`, added `pytest.ini` (safe extraction from `5300f95` without restricted content) and `.gitignore` protection for `GOTHI_Knowledge_Pack_v1/`, retired all non-main branches and redundant worktrees, and established `main` as the single authoritative development branch.
- [ ] **Phase 1C (Next Task on `main` — Institutional Output Intelligence):** Render production-grade Excel workbooks, official Arabic Word (`.docx`) and linked PDF reports, native PowerPoint decks, analytical charts, executive summaries, and separated internal discrepancy registers directly from one sealed `UnifiedAnalyticalOutputContract`, followed by Phase 1D interactive analyst workspace enhancements and GPU/enterprise live LLM evaluation.
