# GOTHI Intelligence — Phase 1A Release Qualification Report

**Date:** 2026-12-10  
**Data Classification:** `synthetic_demonstration` (strictly synthetic fixtures; zero restricted Knowledge Pack verbatim rules, real institutional records, patient data, or credentials)  
**Branch Under Qualification:** `feature/agent-core-foundation`  
**Parent Baseline:** `feature/critical-care-vertical-slice` @ `a2f1c4fd20ece99ff46f059467ec5915ad6c0f84`  
**Preserved Branches:** `main` (`b4ef947e982af67cc7e71cf40f6c24ae1e7325c6`), `develop` (`ac6979ade389278dcc530bdf657591eebdf4a4f7`), `feature/critical-care-vertical-slice` (`a2f1c4fd20ece99ff46f059467ec5915ad6c0f84`)

---

## 1. Diff & Security Review Gate

- **Repository Visibility Check:** `Sleem13/GOTHI-Intelligence` verified as **PUBLIC**, requiring strict public-safe hygiene on every artifact pushed to `feature/agent-core-foundation`.
- **Branch Diff Audit (`a2f1c4fd..39f1d285` and qualification hardening commits):**
  - Zero restricted Knowledge Pack YAML/markdown excerpts, real hospital names, patient records, internal operational documents, or API keys/tokens detected.
  - **Finding Remediated Prior to Push:** Literal local workstation paths in [PHASE_1A_AGENT_CORE_REPORT.md](PHASE_1A_AGENT_CORE_REPORT.md) lines 15–16 were replaced with neutral placeholders (`<isolated-worktree>`, `<legacy-onedrive-checkout>`).
  - **Closed Tool Surface Confirmed:** `AGENT_TOOLS` contains 9 typed Pydantic read/proposal tools with zero arbitrary shell, filesystem, SQL, `eval`/`exec`, or network tools.

---

## 2. Claim-Level Semantic Evidence Verification (`verifier_version = 2.1.0`)

Upgraded [backend/gothi/agent_verify.py](backend/gothi/agent_verify.py) and [backend/gothi/agent_contracts.py](backend/gothi/agent_contracts.py) with structured `VerifiedClaim` verification against an `AuthoritativeEvidenceLedger` built exclusively from verified tool outputs:

- **Bound Claim Fields:** `metric_id`, `facility_code`/`facility_id`, `care_type`, `period_key`, `value`, `unit`, `baseline_period_key`, `baseline_value`, `direction`, `snapshot_id`, `source_evidence_ids`, `policy_version`.
- **Adversarial Qualification Coverage ([tests/test_agent_phase_1a_qualification.py](tests/test_agent_phase_1a_qualification.py)):**
  1. Positive control passes (`verifier_version == "2.1.0"`, `claims_checked_count >= 1`).
  2. Swapped ICU occupancy (`76.34%`) and mortality (`8.24%`) values — **rejected** (`value_binding_mismatch`).
  3. Valid number (`103.23%` from `SYN-HOSP-NORTH`) assigned to `SYN-HOSP-CENTRAL-A` — **rejected** (`value_binding_mismatch`).
  4. Valid number attributed to wrong month (`2026-09` instead of `2026-10`) — **rejected** (`value_binding_mismatch`).
  5. Percentage vs. count unit confusion (`unit="cases"` on `CC_OCCUPANCY_PCT`) — **rejected** (`unit_mismatch`).
  6. Incorrect baseline period (`2026-08`) or fabricated baseline value (`99.99`) — **rejected** (`baseline_mismatch` / `baseline_value_mismatch`).
  7. Incorrect direction of change (`"decrease"` when current > baseline) — **rejected** (`direction_mismatch`).
  8. Unsupported Arabic/English causal explanations — **rejected** (`causal_violations`).
  9. Fabricated evidence/snapshot/source IDs (`SNAP-FAKE-999`, `DOC-FAKE-999`) + end-to-end `ScriptedMockLLMProvider` rejection (`FAILED`).

---

## 3. Agent Runtime Reliability & Hardening Results

All 11 runtime reliability qualification tests pass in [tests/test_agent_phase_1a_qualification.py](tests/test_agent_phase_1a_qualification.py):

1. Crash & restart recovery from expired `RUNNING` lease with saved checkpoint to `PAUSED` (`worker_interrupted_recoverable`) and `resume` to `SUCCEEDED`.
2. Active cancellation during live execution (`POST /v2/agent/tasks/{id}/cancel`) transitions cleanly to `CANCELLED` without executing remaining steps.
   - **Hardening fix applied during qualification:** Checkpoint commits in `agent_runtime.py` now require `WHERE id = ? AND state IN ('PLANNING', 'RUNNING')` so completing an in-flight step never overwrites a concurrent `CANCELLED` transition.
3. Duplicate `POST /v2/agent/tasks/{id}/resume` returns HTTP `409` atomically (`worker_active = 0` guard).
4. Idempotent snapshot sealing reuses an identical `DRAFT` `calculation_snapshots` row (`snapshot_sha256` match, zero duplicate rows).
5. Duplicate `POST /v2/agent/tasks/{id}/confirm` returns HTTP `409` atomically (`AWAITING_CONFIRMATION` guard).
6. Concurrent multi-actor task execution completes cleanly, while exceeding `MAX_PER_ACTOR` (`2`) returns HTTP `429`.
7. Mid-task facility grant revocation denies `resume` (`403` / `facility_scope_denied`) without leaking unpermitted facility numbers.
8. Loopback HTTP provider malformed JSON and HTTP `504` timeout fall back gracefully to `deterministic` execution without HTTP `500`.
9. Bounded replanning exhaustion (`max_replans`) terminates cleanly in `ABSTAINED` (`replan_budget_exhausted`).
10. Invalid extra request fields (`422`), unauthorized facility hints (`REFUSED`), unknown tool execution, and extra tool arguments fail closed.
11. Indirect prompt injection embedded in facility metadata (`facility_comparison`, `over_100_anomalies`, `facilities`) is neutralized via `sanitize_untrusted_text` before entering `working_memory` or LLM payloads.
    - **Hardening fix applied during qualification:** Extended `_record_tool_memory` sanitization to `compute_critical_care_kpis` facility comparison and anomaly records.

---

## 4. External Model 4-Layer Security Boundary

Enforced in [backend/gothi/agent_provider.py](backend/gothi/agent_provider.py) and [backend/gothi/agent_runtime.py](backend/gothi/agent_runtime.py):

1. **Explicit Policy Object:** `ExternalProviderPolicy(authorized=True, ...)`.
2. **Environment Opt-In:** `GOTHI_AGENT_ALLOW_EXTERNAL_EGRESS=1`.
3. **Allowlisted Endpoint & Model:** Origin URL and model identifier must match approved allowlists.
4. **DB-Computed Trusted Dataset Classification:** `_trusted_dataset_classification(db, mode)` queries persisted `facilities` and `source_documents` classifications rather than trusting caller payload flags, blocking egress if any non-synthetic record is present even when `mode="synthetic"`.
5. **Allowlisted Outbound Schemas:** `OutboundPlanPayload`, `OutboundReplanPayload`, `OutboundSynthesisPayload` (`extra="forbid"`).

---

## 5. Actual LLM Evaluation Status

- **Status:** **`BLOCKED`**
- No live local (`Ollama`/`vLLM`/`LM Studio`) or authorized external LLM model endpoint is active or authorized in the execution environment.
- Offline `DeterministicAgentProvider`, `ScriptedMockLLMProvider`, and loopback mock `OpenAICompatibleLLMProvider` tests verify contracts, fallbacks, and safety guards, and are **strictly excluded** from live LLM capability claims.
- `scripts/evaluate_agent_phase1a.py` now supports `--provider-mode local|external --endpoint ... --model ...` to evaluate an authorized live model immediately once available.

---

## 6. Sanitized T01–T22 Evaluation Traceability Matrix

| Case ID | Status | Domain / Sanitized Verification Basis |
| --- | --- | --- |
| T01 | Implemented and passed | Critical Care ICU weighted occupancy golden oracle (`76.34%`). |
| T02 | Implemented and passed | Over-100% occupancy anomaly surfaced uncapped (`103.23%`). |
| T03 | Implemented and passed | Zero active beds yields undefined/`NULL` occupancy without division by zero. |
| T04 | Implemented and passed | Critical Care ALOS (`6.68` days golden slice). |
| T05 | Implemented and passed | Critical Care bed turnover rate (`3.54` golden slice). |
| T06 | Not applicable to current domain | Medical Activity capacity formula (deferred to Phase 2+). |
| T07 | Not applicable to current domain | Medical Activity session utilization (deferred to Phase 2+). |
| T08 | Not applicable to current domain | Target completion ratio (deferred to Phase 2+). |
| T09 | Blocked by institutional policy | `C01` official severity classification blocked pending ratification; synthetic test evaluation implemented (`>= 25%`). |
| T10 | Implemented and passed | Large change (`>= 100%`) preserved and flagged (`large_change_review_required=True`); official severity pending `C01`. |
| T11 | Implemented and passed | Decimal `ROUND_HALF_UP` rounding (`35.5 -> 36`), unrounded values preserved, `C19` baseline conflict exposed explicitly. |
| T12 | Blocked by institutional policy | Small baseline count (`< 10`) flagged (`small_count_pending_policy=True`) pending domain policy decision. |
| T13 | Implemented and passed | Competing sources preserved alongside difference (`REC-CC-01`) with zero silent overwrite. |
| T14 | Implemented and passed | 9-state observation intake distinguishes missing/null periods from reported zero. |
| T15 | Implemented and passed | Crude mortality rate (`8.24%` ICU) paired with mandatory clinical-context guardrail. |
| T16 | Deferred | Non-applicable service suppression via `facility_domain_participation` scheduled for Phase 1B. |
| T17 | Not applicable to current domain | Waiting Lists duplicate-window rule (Phase 2+). |
| T18 | Implemented and passed | Missing historical baseline source leaves comparison empty without fabricated baseline figures. |
| T19 | Implemented and passed | Unconfirmed causal explanations blocked by runtime abstention & verifier `causal_violations` guard. |
| T20 | Deferred | Neonatal / incubator weighted occupancy specialization scheduled for Phase 1B/2. |
| T21 | Not applicable to current domain | Medical equipment fault-rate domain (Phase 2+). |
| T22 | Not applicable to current domain | Diagnostic vs. therapeutic activity ratio (Phase 2+). |

Summary across `T01`–`T22`: **12 implemented & passed**, **2 blocked by institutional policy** (`T09`, `T12`), **2 deferred** (`T16`, `T20`), **6 not applicable to current Critical Care domain** (`T06`–`T08`, `T17`, `T21`–`T22`). Phase 1A scenario checks (`AG01`–`AG12` + `M01` + `L01`) test agent planning, routing, semantic verification, safety refusals, and fallback behavior without implying full `T01`–`T22` completion.

---

## 7. Focused Phase 1B Implementation Plan — Critical Care Institutional Analytical Intelligence

Phase 1B connects the qualified Phase 1A agent core deeply to Critical Care discrepancy diagnostics, cell-level evidence, non-destructive analyst corrections, and publication-grade structured findings:

1. **Cell-Level Evidence & Discrepancy Diagnosis (`agent_tools.py` + `institutional_reconciliation.py`):**
   - Add typed closed read tools to inspect sheet/row/cell provenance (`row_evidence_v2` / workbook lineage) and diagnose exact `REC-CC-01` variances (date mismatch, unit/specialty boundary mismatch, capacity vs. treatment-days divergence, missing month vs. zero).
2. **Approved Source-Precedence & Resolution Proposals (`agent_runtime.py` + `confirmation` gate):**
   - Apply approved precedence rules (blocking auto-resolution wherever an institutional conflict `C01`–`C24` remains unratified) and propose traceable discrepancy resolution records requiring explicit analyst confirmation; never overwrite raw imported source figures.
3. **Structured Arabic Institutional Observations (`agent_contracts.py` + `agent_verify.py`):**
   - Enforce typed observation classification separating: **clinical/service operational findings**, **data-quality & reconciliation issues**, **domain operational capacity constraints**, and **blocked/unsupported claims**.
   - Suppress false-positive missing-service findings via `facility_domain_participation` (`T16`).
4. **Partial-Block Continuation & Non-Destructive Analyst Corrections (`v8` additive migration if needed):**
   - When individual facilities or months are blocked by open `REC-CC-01` conflicts or unresolved policy rules, continue verified analytical work for unaffected scope while tagging blocked segments clearly (`draft_finding` vs. `approved_claim`).
   - Support recorded analyst clarifications/corrections as append-only overlay notes rather than altering immutable raw source rows.
5. **Sealed Analytical Result Contract for Phase 1C Output Rendering + Live LLM Evaluation:**
   - Produce a versioned, semantically verified `AgentTaskResult` bundle (structured KPI tables, facility comparisons, `VerifiedClaim` ledger, discrepancy register, and bilingual executive/technical narratives) ready for single-source-of-truth Excel, Word, PDF, and PowerPoint rendering in Phase 1C.
   - Execute `scripts/evaluate_agent_phase1a.py --provider-mode ...` against an explicitly authorized local or enterprise LLM once provisioned.
