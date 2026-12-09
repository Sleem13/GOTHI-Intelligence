# Cross-Source Data Reconciliation Specification

**Phase:** A — Institutional Discovery & Architecture  
**Foundation:** Modeled directly on the real GOTHI reconciliation workflow observed in `DOC-05` (`مراجعة البيانات`, 437 audited cell discrepancies) and `DOC-04` (`قوائم الانتظار` and `مطابقة الأعطال` reconciliation tabs).

---

## 1. Core Governance Principles **[Confirmed Requirement]**

1. **Zero Silent Overwrites:** Conflicting values between two institutional sources MUST NEVER be silently replaced. Both original values, exact source provenance `(source_document_id, version, sheet_name, cell_ref)`, absolute difference, percentage difference, and resolution lineage MUST be persisted immutably.
2. **Scoped Authority Policy:** The verified Critical Care rule—**Master Statistical Workbook (`الإحصاء الأم`, `DOC-01`) is the authoritative calculation source**—applies **strictly to the Critical & Intermediate Care domain** until the GOTHI owner formally ratifies broader source-priority rules for Waiting Lists, Equipment, and Medical Activity.
3. **Human Oversight & Auditability:** Automated rule proposals (`PROPOSED_AUTO`) require analyst/Technical Office confirmation before a reporting period snapshot can be sealed as `APPROVED`.

---

## 2. Verified Cross-Source Reconciliation Pairs **[Source-Derived Finding]**

| Rule ID | Domain | Source A (Primary Candidate) | Source B (Comparison Source) | Matching Grain | Verified Authority Rule |
| --- | --- | --- | --- | --- | --- |
| `REC-CC-01` | Critical & Intermediate Care (Phase C) | `DOC-01` (`الإحصاء الأم` — facility sheets, Section 18 `الرعايات`) | `DOC-05` (`تحليل الرعايات` — facility sheets & `قاعدة البيانات`) | `(period_key, facility_id, care_type, specialty_code, metric_key, financial_coverage)` | **Verified:** `DOC-01` (`الإحصاء الأم`) is authoritative (*"المعتمد في كل الحسابات: الإحصاء الأم"*). |
| `REC-CC-02` | Critical Care Period-to-Period Capacity (Phase C) | `DOC-01` current month (`active_beds`) | `DOC-01` prior month (`active_beds`) | `(facility_id, care_type, specialty_code)` | Change alert (not conflict): emit capacity-change audit record (`سبتمبر ← أكتوبر`) for analyst verification. |
| `REC-WL-01` | Waiting Lists (Phase E) | `DOC-02` (`إحصائية قوائم الانتظار` — `ما تم`) | `DOC-01` (`الإحصاء الأم` — waiting-list surgery rows summed per reporting group) | `(period_key, reporting_group_id, wl_specialty_code)` | **[Unresolved Institutional Decision]** — Default to `MANUAL_REVIEW` until owner ratifies authority between `DOC-02` and `DOC-01`. |
| `REC-EQ-01` | Equipment Working/Faulty Counts (Phase E) | `DOC-01` (`الإحصاء الأم` — equipment modality working/faulty counts) | Equipment Inventory Register (`بيان أجهزة وحدات الهيئة`) & `DOC-03` (`الأعطال`) | `(period_key, facility_id, equipment_category)` | **[Unresolved Institutional Decision]** & **[Missing Source Material]** — Default to `MANUAL_REVIEW`. |

---

## 3. Discrepancy Detection & Calculation Rules **[Proposed Engineering Decision]**

For each matched comparison key `K = (period, entity, domain, specialty, metric)`:
- `value_a`: numeric value from Source A (with `source_a_doc_id`, `source_a_sheet`, `source_a_cell`, `value_a_state`)
- `value_b`: numeric value from Source B (with `source_b_doc_id`, `source_b_sheet`, `source_b_cell`, `value_b_state`)
- **Comparison Outcome:**
  - `MATCHED`: Both numeric and `value_a == value_b`, OR both `not_applicable`.
  - `VALUE_CONFLICT`: Both numeric and `value_a != value_b`. Compute:
    - `abs_diff = value_b - value_a` (preserving exact signed convention matching `DOC-05` `الفرق (1 - 2)`)
    - `pct_diff = ((value_b - value_a) / value_a) * 100` when `value_a != 0`, else `NULL`
  - `PRESENCE_CONFLICT`: Present in one source and `missing` or `not_applicable` in the other (e.g., specialty exists in `DOC-01` but omitted from `DOC-05`, or multi-branch facility missing separate row in `DOC-02`).
  - `STATE_CONFLICT`: E.g., `reported_zero` in Source A vs `inactive_capacity` or `spreadsheet_error` in Source B.
- **Granularity Alignment (Multi-Branch Rule):** When Source A is facility-level (e.g., Branch A + Branch B in `DOC-01`) and Source B is reporting-group-level (e.g., combined row in `DOC-02`), the engine aggregates Source A across active group members **using `reporting_group_members`**, records the constituent member cell references as evidence, and compares at the group grain—never comparing one branch alone against a combined group total!

---

## 4. Reconciliation Resolution Lifecycle **[Proposed Engineering Decision]**

```mermaid
stateDiagram-v2
    [*] --> OPEN: Conflict detected by engine
    OPEN --> PROPOSED_BY_POLICY: Verified authority rule exists (e.g. REC-CC-01)
    OPEN --> PENDING_CLARIFICATION: Hospital clarification requested
    PROPOSED_BY_POLICY --> PENDING_CLARIFICATION: Analyst requests facility check
    PROPOSED_BY_POLICY --> RESOLVED: Analyst/Reviewer confirms authoritative value
    OPEN --> RESOLVED: Manual value selection + justification
    PENDING_CLARIFICATION --> RESOLVED: Facility responds & Technical Office approves
    OPEN --> ESCALATED: Material variance or unresolved deadline breach
    PENDING_CLARIFICATION --> ESCALATED: Overdue or disputed hospital response
    ESCALATED --> RESOLVED: Technical Office Director override + audit note
    RESOLVED --> SUPERSEDED: New source document version uploaded
```

### Required Resolution Record Fields
- `reconciliation_issue_id` (`UUID`)
- `rule_id`, `period_key`, `facility_id` / `reporting_group_id`, `domain`, `specialty_code`, `metric_key`
- `conflict_type` (`value_conflict`, `presence_conflict`, `state_conflict`, `subtotal_mismatch`, `over_100_occupancy`)
- `source_a_ref` (`doc_version_id`, `sheet`, `cell`, `raw_value`), `source_b_ref` (`doc_version_id`, `sheet`, `cell`, `raw_value`)
- `abs_diff`, `pct_diff`
- `policy_recommended_source` (`source_a` | `source_b` | `manual_only`)
- `status` (`OPEN`, `PROPOSED_BY_POLICY`, `PENDING_CLARIFICATION`, `ESCALATED`, `RESOLVED`, `SUPERSEDED`)
- `selected_source` (`source_a`, `source_b`, `manual_override`)
- `approved_value` (`NUMERIC NULL`)
- `reviewer_id`, `reviewer_comment` (mandatory for `manual_override` and `ESCALATED` resolutions), `resolved_at`
- `revision_no` + append-only `reconciliation_revisions` history table (never lose prior decisions).

---

## 5. Escalation & Approval Gate Policy **[Proposed Engineering Decision / Unresolved Institutional Decision]**

- **Report Approval Blocking Rule:** By default, any `OPEN` or `ESCALATED` reconciliation issue in the report's scope blocks `report_versions` transition to `APPROVED` unless resolved (mirrors existing `blocking_codes` enforcement in `backend/gothi/reporting.py`).
- **Auto-Escalation Thresholds:** **[Unresolved Institutional Decision]** — Do NOT hardcode arbitrary escalation thresholds (e.g., `abs_diff >= 50` or `pct_diff >= 10%`); make them configurable via `/v1/governance/policy` once ratified by the Technical Office.
- **Reconciliation Export:** Every approved report package can export a `مراجعة البيانات` audit worksheet/appendix listing every discrepancy resolved during that reporting cycle, preserving full parity with GOTHI's current yellow-highlighted cell-audit discipline.
