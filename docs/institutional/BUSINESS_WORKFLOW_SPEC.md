# Institutional Business Workflow Specification

**Phase:** A — Institutional Discovery & Architecture  
**Scope:** End-to-end monthly analytical, review, reporting, and follow-up cycle for GOTHI Technical Office, Data Analysis Team, Executive Leadership, and Hospital/Institute Personnel.

---

## 1. Confirmed Monthly Institutional Lifecycle **[Confirmed Requirement]**

The GOTHI Intelligence platform supports the complete 15-stage monthly operating cycle rather than isolated dashboard rendering:

```mermaid
flowchart TD
    S1["1. Source Collection"] --> S2["2. Document Registration & Versioning"]
    S2 --> S3["3. Template Recognition & Safety Preflight"]
    S3 --> S4["4. Structured Data Extraction"]
    S4 --> S5["5. Data Quality Validation & Quarantine"]
    S5 --> S6["6. Cross-Source Reconciliation"]
    S6 --> S7["7. Analyst Review & Override Governance"]
    S7 --> S8["8. Deterministic Approved KPI Calculation"]
    S8 --> S9["9. Comparative & Historical Analysis"]
    S9 --> S10["10. Draft Findings Classification"]
    S10 --> S11["11. Hospital Clarification Loop"]
    S11 --> S12["12. Technical Office Review & Approval"]
    S12 --> S13["13. Official Reporting (Word / PDF / Excel)"]
    S12 --> S14["14. Executive Presentation (PowerPoint)"]
    S13 --> S15["15. Follow-Up & Chronic Issue Monitoring"]
    S14 --> S15
```

---

## 2. Stage-by-Stage Responsibilities, Artifacts & Governance Gates

| Stage | Primary Actor(s) | Inputs | Deterministic System Actions **[Proposed Engineering Decision]** | Human Governance Gate | Reusable Existing Platform Capability |
| --- | --- | --- | --- | --- | --- |
| **1. Source Collection** | Hospital Statistical Units, Central Technical Office | Monthly Excel workbooks (`DOC-01..05`) | Track expected submissions per reporting period & facility; flag late or stale-period files (`period_mismatch`). | Technical Office confirms collection completeness. | Scope & gap tracking patterns (`contracts.py`, `core.py`). |
| **2. Document Registration & Versioning** | Data Analyst, Technical Office | Raw `.xlsx` uploads | Compute SHA-256 digest, assign immutable `source_document_id` and `version_no`, record uploader, timestamp, reporting period, classification tier. Never overwrite prior versions. | Analyst attests document category and reporting period. | Immutable run/provenance digests (`storage.py`, `audit.py`). |
| **3. Template Recognition & Preflight** | Automated Intake Service | Registered `.xlsx` | Verify OOXML ZIP safety (block macros, external links, encrypted archives, XML DTDs); fingerprint template family (`discover_institutional_sources.py`); detect hidden sheets, schema drift, and restricted columns. | Analyst confirms detected template profile if confidence < 0.95 or schema drift warnings appear. | Safe XML/ZIP preflight architecture (`intake.py`, `defusedxml`). |
| **4. Structured Extraction** | Automated Extractor | Recognized workbook + Mapping Profile | Anchor-based semantic extraction into `raw_observations` preserving `(workbook_version, sheet_name, cell_ref, raw_text, formula_text, cached_value)`. Exclude consolidated/hidden/working sheets from additive facts. | Automated; extraction trace inspectable per cell. | Explicit column/coordinate provenance (`contracts.py`). |
| **5. Data Quality Validation** | Automated Validator | `raw_observations` | Distinguish `valid`, `reported_zero`, `not_applicable` (`NA`), `inactive_capacity`, `unavailable_service`, `missing`, and `invalid` (`#REF!`, `#NAME?`, negative counts, >100% occupancy anomaly, arithmetic subtotal mismatch). | Quarantine blocking issues; never coerce missing/NA to zero. | Quarantine + gap separation (`workflow.py`, `alerts.py`). |
| **6. Cross-Source Reconciliation** | Automated Reconciliation Engine + Analyst | Validated observations across `DOC-01..05` | Match comparable `(period, facility/group, domain, specialty, metric)` pairs across sources; compute absolute & % deltas; apply verified source-authority rule (Master workbook for Critical Care). | **Never silently overwrite.** Every discrepancy enters review queue with cell evidence (`مراجعة البيانات` pattern). | Audit & evidence lineage tables (`migrations.py`). |
| **7. Analyst Review** | Data Analysis Team | Validation warnings & reconciliation conflicts | Record selected authoritative value, justification comment, and revision lineage; optionally request hospital clarification. | Analyst signs off validated dataset snapshot (`READY_FOR_CALCULATION`). | Separate author/reviewer accountability (`reporting.py`). |
| **8. Approved KPI Calculation** | Deterministic KPI Engine | Reviewed `validated_observations` + Versioned KPI Registry | Compute occupancy, mortality, ALOS, bed turnover, activity volumes, waiting-list completion, equipment downtime deterministically on CPU. Zero LLM arithmetic. | Bind exact `kpi_definition_version` and `calculation_snapshot_id` (SHA-256). | Deterministic KPI engine (`kpis.py`, `core.py`, `performance.py`). |
| **9. Comparative Analysis** | Deterministic Analytics Engine | Current + Historical calculation snapshots | Compute MoM deltas, current month vs H1 monthly average, vs prior-year monthly average, 22-month trends, facility rankings (complete reporters only), and Facility × Specialty matrices. | Analyst reviews statistical outliers and structural changes (e.g., active bed count changes). | Period comparison & scorecard engine (`command_api.py`, `performance.py`). |
| **10. Draft Findings** | Analyst + Optional Governed AI Copilot | Approved KPIs, deltas, reconciliation notes, fault stoppages | Propose structured observations tagged into the 4 official institutional categories (`الملاحظات الهامة والعاجلة`, `الملاحظات المزمنة`, `الملاحظات الهامة وغير العاجلة`, `الإيجابيات`) with linked metric & prior-occurrence evidence. | All AI-assisted or rule-suggested findings start as `DRAFT`. No causal attribution without documented evidence. | Scoped Copilot runtime (`agent_runtime.py`, `agent_verify.py`). |
| **11. Hospital Clarification** | Hospital Personnel ↔ Technical Office | Draft findings & anomaly flags (e.g., >100% occupancy, bed deactivation, chronic drops) | Route facility-scoped clarification requests; capture formal hospital response, supporting note, and timestamp. | Hospital responds within authorized facility scope only; Technical Office evaluates response. | Server-side per-facility grant isolation (`facility_access.py`). |
| **12. Technical Office Approval** | Technical Office Reviewer (distinct from author) | Calculation snapshot + Findings + Clarifications | Two-person approval workflow (`DRAFT → SUBMITTED → CHANGES_REQUESTED / APPROVED → SUPERSEDED`) with cryptographic approval seal (`approval_seals`). | Mandatory human separation of duties; blocking unresolved conflicts prevent approval unless formally waived with audit reason. | Existing report review state machine & SHA-256 sealing (`reporting.py`, `approval_integrity.py`). |
| **13. Official Reporting** | Reporting Studio | Approved Calculation Snapshot + Approved Findings | Render editable `.docx`, immutable `.pdf`, and editable `.xlsx` directly from the same sealed snapshot (`DOC-06`/`DOC-07` conventions). | Watermark drafts clearly; only `APPROVED` snapshots emit official release versions. | Offline Arabic/English Studio renderers (`studio_render.py`, `studio_api.py`). |
| **14. Executive Presentation** | Reporting Studio | Same Approved Calculation Snapshot | Render native editable 16:9 `.pptx` executive deck (`DOC-08` conventions: KPI strips, clustered column/bar/area/doughnut charts, specialty occupancy matrices). | Same sealed snapshot digest ensures 100% numeric parity between UI, Word, PDF, Excel, and PowerPoint. | Existing native `python-pptx` renderer (`studio_render.py`). |
| **15. Follow-Up & Monitoring** | Technical Office + Hospital Leads | Approved findings & action plans | Track open actions, responsible parties, due dates, recurrence counts across consecutive months (auto-flagging chronic recurrence candidates for analyst review). | Technical Office verifies closure evidence before marking actions `CLOSED`. | Alert & audit infrastructure (`alerts.py`, `audit.py`). |

---

## 3. Institutional Role Taxonomy **[Unresolved Institutional Decision]**

Existing PoV roles (`admin`, `analyst`, `reviewer`, `executive`) must be mapped to ratified GOTHI institutional personas before pilot launch:

| Proposed Institutional Role | Mapped Baseline Role | Scope Boundary | Key Permissions |
| --- | --- | --- | --- |
| **System Administrator** | `admin` | Platform-wide (config/grants only; optional separation from clinical sign-off) | Facility registry maintenance, user/IdP role grants, policy configuration, audit inspection. |
| **Data Analysis Team** | `analyst` | Assigned domains / facilities | Upload source files, run extraction/reconciliation, review anomalies, draft findings and reports, submit for review. |
| **Technical Office Reviewer / Approver** | `reviewer` | Assigned domains / network-wide | Review reconciliations & findings, issue clarification requests, approve/reject/supersede official reports (cannot approve own drafts). |
| **Executive Leadership** | `executive` | Network-wide or regional (read-only approved) | View approved dashboards, approved official reports, executive decks, and read-only evidence-backed Copilot summaries. |
| **Hospital / Institute Focal Point** | *(New Phase B role: `facility_contributor`)* | Strictly own facility / reporting group | View own-facility quality issues & clarification requests, submit formal clarifications and follow-up updates; cannot view peer hospitals or approve official reports. |
| **Internal Auditor / Compliance** | *(New Phase F role: `auditor`)* | Read-only audit & lineage | Inspect immutable audit trails, approval seals, reconciliation histories, and data exports; no write permissions. |

---

## 4. Operational Guardrails **[Confirmed Requirement]**

1. **Single Approved Snapshot Principle:** UI dashboards, Word reports, PDFs, Excel exports, and PowerPoint presentations MUST read from the same frozen, SHA-256-sealed calculation snapshot.
2. **Non-Destructive Conflict Resolution:** Reconciling `DOC-05` against `DOC-01` preserves both raw values, source cell coordinates, delta, selected authority, and reviewer rationale.
3. **Clinical Context Guardrail:** Mortality rate variations across hospitals or specialties are presented strictly as descriptive statistical indicators requiring clinical case-mix context and human review—never automated clinical quality judgments.
4. **No Mandatory External AI:** Stages 1–15 operate 100% deterministically on CPU without external LLM calls. AI drafting assistance in Stages 3, 6, 10, 13, and 15 is optional, strictly evidence-bounded, and produces `DRAFT` outputs only.
