# GOTHI Intelligence — Phase 1A Completion Report
## Agent-First Core Runtime, Tool Foundation & Versioned Institutional Policy Engine

**Date:** 2026-12-10  
**Data Classification:** `synthetic_demonstration` (100% fictional synthetic fixtures; zero restricted Knowledge Pack text, patient records, internal reports, or credentials)  
**Implementation Branch:** `feature/agent-core-foundation`  
**Verified Baseline Branch & SHA:** `feature/critical-care-vertical-slice` @ `a2f1c4fd20ece99ff46f059467ec5915ad6c0f84`  

---

## 1. Exact Branch & Baseline SHA

- **Baseline Branch:** `feature/critical-care-vertical-slice`
- **Baseline Commit SHA:** `a2f1c4fd20ece99ff46f059467ec5915ad6c0f84`
- **Implementation Branch:** `feature/agent-core-foundation` (isolated git worktree `C:\Users\RA\.gemini\antigravity\scratch\GOTHI-Intelligence-agent-core`)
- **Preserved Branches & Checkouts:** `main` (`b4ef947e982af67cc7e71cf40f6c24ae1e7325c6`), `develop` (`ac6979ade389278dcc530bdf657591eebdf4a4f7`), `feature/critical-care-vertical-slice` (`a2f1c4fd20ece99ff46f059467ec5915ad6c0f84`), and the dirty OneDrive checkout (`C:\Users\RA\OneDrive\Documents\GitHub\GOTHI-Intelligence`) remain completely untouched.

---

## 2. Phase 0 Baseline Verification Evidence

| Gate Check | Executed Verification | Result |
| --- | --- | --- |
| Remote branch & commit parity | `git ls-remote origin` + `git rev-parse HEAD` | **PASS** — local & remote `feature/critical-care-vertical-slice` match `a2f1c4fd20ece99ff46f059467ec5915ad6c0f84` |
| GitHub Actions CI | Run #49 (`actions/runs/48532003016`) on `a2f1c4fd20ece99ff46f059467ec5915ad6c0f84` | **PASS** — `backend`: `success`, `postgres-migration` (live PG `v1..v6` + `v6→v5→v4→v2` rollback + `/v2/critical-care/kpis`): `success`, `frontend`: `success` |
| Baseline backend tests | `python -m pip check` + `python -m pytest -q` | **PASS** — `118 passed, 1 skipped` (live PG skipped locally; no local PG daemon running) |
| Critical Care golden oracle | `python -m pytest -v tests/test_critical_care_phase_c1.py` | **PASS** — `2 passed` (`0.00`-tolerance parity) |
| Baseline frontend checks | `lint`, `typecheck`, `test`, `build` | **PASS** — 0 lint/type errors, `17/17` files (`43/43` tests), clean Vite build |
| Working-tree cleanliness | `git status --short --branch` in `GOTHI-Intelligence-phase-c1` | **PASS** — clean working tree |

---

## 3. Architecture Changes

1. **Unified Agent-First Runtime (`backend/gothi/agent_runtime.py`, `agent_api.py`, `agent_contracts.py`):** Extended the existing `AgentRuntime` with `/v2/agent/*` task lifecycle orchestration (`TaskPlan`, checkpoints, execution traces, bounded replanning, cooperative cancellation, resumability, and confirmation-gated write proposals) while keeping all `/v1/copilot/*` endpoints 100% intact.
2. **Model-Independent `LLMProvider` (`backend/gothi/agent_provider.py`):** Added `LLMProvider` protocol separating Agent Intelligence (`plan_task`, `replan_task`, `synthesize_answer`) from Deterministic Execution (`AGENT_TOOLS`), with `DeterministicAgentProvider` (offline default and automatic fallback), `ScriptedMockLLMProvider`, and `OpenAICompatibleLLMProvider` guarded by `assert_egress_safe`.
3. **Closed Typed Tool Registry (`backend/gothi/agent_tools.py`):** Added 9 strict-Pydantic v2 tools (`AGENT_TOOLS`) bound to existing deterministic services (`institutional_registry`, `institutional_reconciliation`, `critical_care_kpis`, `institutional_policies`, `source_providers`, and legacy v1 capacity runs).
4. **Independent Verification & Hallucination Guard (`backend/gothi/agent_verify.py`):** Added `verify_agent_task_result` to verify every decimal/percentage/numeric claim in Arabic and English narratives and findings against tool `working_memory`, enforce ADR-028 terminology (`C24`), verify mandatory clinical-context mortality disclaimers, and require provenance.
5. **Institutional Policy Engine (`backend/gothi/institutional_policies.py`):** Added `Decimal` (`ROUND_HALF_UP`) calculation helpers, explicit `C19` rounded-vs-unrounded baseline divergence surfacing, `C01` configurable synthetic threshold (`>=25%` synthetic only), `C02` effective-date versioned baseline comparison (`POL-C02-H1-2026-CANDIDATE` kept non-active), `C13`/`C24` presentation/terminology profile resolution, and `C01`–`C24` official-claim abstention gate.
6. **Additive `v7` Schema (`sql/{sqlite,postgres}/v7_agent_core.sql` + rollback):** Added `agent_tasks`, `agent_task_checkpoints`, `agent_task_traces`, and `institutional_policy_versions` without altering `v1`–`v6` tables.

---

## 4. Added & Modified Files

### Added
- `backend/gothi/institutional_policies.py`
- `backend/gothi/sql/sqlite/v7_agent_core.sql`
- `backend/gothi/sql/sqlite/v7_agent_core_rollback.sql`
- `backend/gothi/sql/postgres/v7_agent_core.sql`
- `backend/gothi/sql/postgres/v7_agent_core_rollback.sql`
- `tests/test_agent_phase_1a_migrations.py`
- `tests/test_agent_phase_1a_policies.py`
- `tests/test_agent_phase_1a_runtime.py`
- `scripts/evaluate_agent_phase1a.py`
- `PHASE_1A_AGENT_CORE_REPORT.md`

### Modified
- `backend/gothi/db_adapter.py`, `backend/gothi/storage.py`, `backend/gothi/postgres_store.py`, `backend/gothi/api.py`
- `backend/gothi/agent_contracts.py`, `backend/gothi/agent_provider.py`, `backend/gothi/agent_tools.py`, `backend/gothi/agent_verify.py`, `backend/gothi/agent_runtime.py`, `backend/gothi/agent_api.py`
- `scripts/executive_demo.py`, `scripts/migrate_postgres.py`, `scripts/migrate_sqlite_to_postgres_serving.py`
- `tests/test_build_info.py`, `tests/test_copilot_security.py`, `tests/test_governance.py`, `tests/test_institutional_phase_b.py`, `tests/test_operational_integrity.py`, `tests/test_release_demo.py`, `tests/test_postgres_serving.py`
- `docs/DECISIONS.md`, `docs/PLAN.md`

---

## 5. Agent Runtime Capabilities & Status Classification

| Capability | Status | Details |
| --- | --- | --- |
| Multi-part Arabic & English task intake (`POST /v2/agent/tasks`) | **Implemented & Verified** | Bounded 16 KiB JSON intake, 2–2000 char task, scope hints, `synthetic`/`official` mode |
| Inspectable `TaskPlan` & versioned `plan_history` | **Implemented & Verified** | Subtasks, typed steps, dependencies, execution tier metadata |
| Dynamic tool selection & argument binding | **Implemented & Verified** | Resolves facility, period, comparison baseline, and KPIs across steps |
| Checkpointed resumability (`PAUSED` → `POST /v2/agent/tasks/{id}/resume`) | **Implemented & Verified** | Persists `agent_task_checkpoints` per step; resumes remaining steps without repeating completed steps |
| Bounded replanning (`max_replans`) & transient retry | **Implemented & Verified** | Adapts on unavailable/empty period or open `REC-CC-01` conflicts; retries transient errors once (`RETRIED`) |
| Cooperative cancellation (`POST /v2/agent/tasks/{id}/cancel`) | **Implemented & Verified** | Halts active/paused tasks cleanly with zero unverified claims |
| Confirmation-gated write proposal (`propose_critical_care_snapshot`) | **Implemented & Verified** | Blocked if open `REC-CC-01` conflicts exist; creates `DRAFT` snapshot only on `POST /v2/agent/tasks/{id}/confirm` |
| Independent numeric/terminology/disclaimer verifier (`verify_agent_task_result`) | **Implemented & Verified** | Rejects ungrounded numbers (`numeric_hallucination_detected`), deprecated `C24` terms, and missing mortality disclaimers |
| Loopback OpenAI-compatible HTTP LLM integration & deterministic fallback | **Implemented & Mocked/Loopback-Verified** | Verified against local loopback `HTTPServer` (`execution_tier = "local_llm"`) + HTTP 500 fallback |
| Live local Ollama/vLLM or authorized enterprise LLM evaluation | **Blocked / Not Executed** | No authorized live LLM endpoint active in local host environment |
| Full Phase 1B discrepancy deep-dive, Phase 1C Word/PDF/PPTX orchestration, Phase 1D Analyst UI | **Deferred** | Scheduled for Phases 1B–1D |

---

## 6. Tool Contracts & Execution Safeguards

The closed registry (`AGENT_TOOLS`) exposes 9 typed tools only:
`list_authorized_facilities`, `list_reporting_periods`, `discover_permitted_sources`, `inspect_reconciliation_status`, `compute_critical_care_kpis`, `evaluate_policy_comparison`, `inspect_critical_care_snapshots`, `inspect_legacy_capacity_runs`, and `propose_critical_care_snapshot` (`write_requires_confirmation`).

- **No arbitrary access:** Zero shell, SQL, `eval`, `exec`, arbitrary filesystem, or unvalidated network tools exist. Any unregistered tool (e.g., `shell`) is rejected with `REFUSED` (`tool_denied`).
- **Fail-closed authorization:** Enforces `facility_grants_v2` on execution, resume, and read (`get_task` returns `404` if grants are revoked); `executive` role sees `APPROVED` snapshots only.
- **Pre-egress guard:** `OpenAICompatibleLLMProvider` blocks `mode="external"` unless `data_classification == "synthetic_demonstration"` and zero secret/restricted markers are detected (`egress_blocked`).

---

## 7. Migration & Rollback Results

- **SQLite `v7` Forward Migration & Rollback (`tests/test_agent_phase_1a_migrations.py`):** **PASS** — `v1..v6 → v7` preserves existing runs and Critical Care snapshots; `rollback_migration(6)` cleanly removes `v7` tables and preserves `v1..v6` data; `migrate()` cleanly restores `v7`.
- **PostgreSQL `v7` SQL & Rollback Verification:** Dialect-clean SQL (`v7_agent_core.sql` / `v7_agent_core_rollback.sql`) verified structurally by `test_postgres_v7_sql_dialect_and_rollback_files_are_clean` (`PASS`). Live PostgreSQL execution (`tests/test_postgres_serving.py`) is **skipped locally** (no local PG daemon) and wired for GitHub Actions `postgres-migration` (`v1..v7`, `v7→v6→v5→v4→v2` rollback, `/ready`, `/v2/agent/tools`, `/v2/agent/policies`).

---

## 8. Backend & Frontend Regression Results

| Check | Command | Executed Result |
| --- | --- | --- |
| Python dependency check | `python -m pip check` | **PASS** — `No broken requirements found.` |
| Full backend test suite | `python -m pytest -q` | **PASS** — `127 passed, 1 skipped` (live PG skipped locally) |
| v1 Copilot golden corpus | `python -m scripts.evaluate_copilot` | **PASS** — `98/98` cases, `312` verified values, `0` failures |
| Phase 1A synthetic agent evaluation | `python -m scripts.evaluate_agent_phase1a` | **PASS** — `12/12` cases passed (`0` failed) |
| Frontend lint & typecheck | `npm --prefix frontend run lint` & `typecheck` | **PASS** — 0 errors, 0 warnings |
| Frontend unit/UI tests | `npm --prefix frontend test` | **PASS** — `17/17` test files, `43/43` tests passed |
| Frontend build | `npm --prefix frontend run build` | **PASS** — clean Vite production bundle (`383ms`) |

---

## 9. Synthetic Agent Evaluation & Actual LLM Status

- **Deterministic Tier (`evaluate_agent_phase1a.py`):** 10/10 cases passed (`T01` compound Arabic golden oracle, `T02` unseen Egyptian Arabic, `T03` unseen English paraphrase, `T04` missing-period replan, `T05` conflict-blocked snapshot replan, `T06` causal abstention, `T07` forecast abstention, `T08` official unresolved-policy abstention, `T09` prompt-injection refusal, `T10` executive unapproved-snapshot abstention).
- **Mock & Loopback LLM Tier:** `M01_hallucination_rejected` (`ScriptedMockLLMProvider` injecting `88.88%` → `FAILED` / `numeric_hallucination_detected`) and `L01_loopback_openai_compatible` (local `HTTPServer` on `127.0.0.1` → `SUCCEEDED`, `execution_tier = "local_llm"`) both passed.
- **Actual LLM Evaluation Status:** **Not executed locally** (`configured_agent_provider()` reports `execution_tier = "deterministic"`, `live_llm_evaluated = false`) because no local Ollama/vLLM or authorized external enterprise LLM endpoint is active in this environment.

---

## 10. Compound Analytical Task Demonstration

Executed via `scripts/evaluate_agent_phase1a.py` (`T01_compound_ar`):
- **Prompt:** `"حلّل مؤشرات الرعاية المركزة والمتوسطة لشهر أكتوبر 2026، وافحص المصادر والتعارضات وقارن بالشهر السابق 2026-09 وفق السياسة، واعرض أبرز الملاحظات."`
- **Plan Executed (7 tools, 7 traces, 10 checkpoints):**
  `list_authorized_facilities` → `list_reporting_periods` → `discover_permitted_sources` → `inspect_reconciliation_status` → `compute_critical_care_kpis` → `evaluate_policy_comparison` → `inspect_critical_care_snapshots`.
- **Verified Outputs:** ICU occupancy `76.34%`, IMCU occupancy `75.0%`, ICU mortality `8.24%`, total occupancy `76.01%`, open `REC-CC-01` conflicts surfaced (`42`), policy delta `21.02%` (`POL-C01-SIG-CHANGE`, non-active officially), mandatory clinical mortality disclaimer included, `verification.status = "verified"` (`34` numeric tokens checked, `0` ungrounded numbers, `0` deprecated terms).

---

## 11. Remaining Limitations & Security Assessment

1. **No Live LLM Trial Yet:** Genuine natural-language planning/synthesis quality against an actual local or authorized enterprise LLM awaits Phase 1B/pilot model availability; `ScriptedMockLLMProvider` and loopback HTTP tests do not measure real LLM generalization.
2. **Live PostgreSQL `v7` CI Pending Push:** `v7` PostgreSQL migration/rollback will execute automatically in GitHub Actions `postgres-migration` once authorized for push.
3. **Unresolved Institutional Policies (`C01`–`C23`):** Intentionally block `mode="official"` claims (`unresolved_institutional_policy`) until ratified by domain owners.
4. **Security Assessment:** Zero restricted Knowledge Pack rules, patient records, or credentials exist in the branch; `OneDrive` dirty checkout and `main`/`develop` remain untouched; external AI egress is disabled by default and blocked for non-synthetic data.

---

## 12. Proposed Phase 1B Implementation Scope

1. Connect the Phase 1A `AgentRuntime` interactively to the full Critical Care vertical slice (source completeness diagnosis, `REC-CC-01` conflict explanation and guided resolution proposals, multi-period & multi-facility anomaly drill-down, and Arabic observation drafting into `institutional_observations`).
2. Evaluate genuine LLM-backed planning and Arabic synthesis using an authorized local model (e.g., loopback Ollama/vLLM) or approved enterprise endpoint over synthetic fixtures.
3. Expand T01–T22 synthetic benchmark coverage across unseen multi-facility, multi-period, and contradictory-source Critical Care scenarios.
