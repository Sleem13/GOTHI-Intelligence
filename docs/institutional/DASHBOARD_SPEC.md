# Institutional Dashboard & Domain Specification

**Checkpoint:** B2 — Product Refocusing & Executive Dashboard Redesign  
**Data Governance Rule [Confirmed Requirement]:** Every metric shown in any dashboard MUST originate from verified deterministic calculations on authorized validated/approved data. Where a domain or KPI engine is not yet implemented, render an explicit honest unavailable state — NEVER fabricate metrics or thresholds.

---

## 1. Executive Overview (`الرئيسية`)

### 1.1 Eight Executive Questions Answered

| # | Executive Question | Data Backing (B2 Current) | Target Data Backing (C2–E) | Component / Drill-Down |
| --- | --- | --- | --- | --- |
| 1 | **What is the current reporting period?** | Active approved report period (`/v1/reports`) or active Phase B reporting period (`/v2/periods`) | Active institutional `reporting_periods` record | `DataStatusStrip` + period selector |
| 2 | **Which units have submitted and validated their data?** | Live unit completeness from `/v1/command/view` (`valid_unit_days / expected_unit_days`) + `/v2/documents` registered batches | Monthly facility × template submission matrix | Data Completeness KPI + Facility Submission Status table → links to `إدارة ومراجعة البيانات` |
| 3 | **How is institutional medical activity performing?** | Validated synthetic capacity/occupancy baseline (`/v1/command/view`) + honest Phase D notice for 22-domain Medical Activity | Approved Phase D Medical Activity snapshot | Executive KPI strip + Monthly/Daily Trend chart + Facility comparison bar chart |
| 4 | **Which indicators require attention?** | Live quarantined records, coverage gaps, open `REC-CC-01` reconciliation conflicts (`/v2/reconciliation/issues`), and operational alerts | Deterministic variance & chronic recurrence indicators | Attention & Data Quality panel → drill-down to `جودة التغطية` or `إدارة ومراجعة البيانات` |
| 5 | **Which services are unavailable or interrupted?** | Honest domain readiness matrix showing active vs unavailable domains (Medical Activity Phase D, Waiting Lists Phase E, Equipment Phase E) | Phase E `service_availability_observations` + inactive bed capacity | Service & Domain Availability cards (no fabricated outage counts) |
| 6 | **What are the significant observations and positive findings?** | Structured 4-category institutional observations summary (`الملاحظات الهامة والعاجلة`, `الملاحظات المزمنة`, `الملاحظات الهامة وغير العاجلة`, `الإيجابيات`) driven by centralized `terminology.ts` + active snapshot alerts | Approved `analyst_findings` records | `ExecutiveObservationsList` card → links to `التقارير والمتابعة` |
| 7 | **How does current performance compare with historical reference periods?** | Prior-period delta (`briefing.previous.points`) when a complete comparable prior period exists in `/v1/command/view`; explicit "no comparable prior period" notice otherwise | Multi-month H1 & prior-year baselines (`calculation_snapshots`) | Historical Comparison KPI card & trend line |
| 8 | **Which approved reports are available?** | Live list of `APPROVED` reports from `/v1/reports` with version, period, direct PDF/Excel download, and one-click Reporting Studio launcher (`إعداد تقرير أو عرض تنفيذي`) | Approved institutional `.xlsx`, `.docx`, `.pdf`, `.pptx` snapshots | Approved Reports panel → links to `التقارير والمتابعة` |

### 1.2 Executive Sub-Views (Keeping Sidebar Clean)
Inside `الرئيسية`, a clean sub-tab bar provides instant access without adding sidebar sprawl:
- `نظرة تنفيذية` (`Executive Summary`) — Default executive overview answering all 8 questions.
- `اللقطة التنفيذية` (`Run Snapshot`) — Approved report evidence snapshot (`ExecutiveDashboard`) for executives, or active run capacity overview (`Dashboard`) + demo loader for analysts.
- `تحليلات السعة والمنشآت` (`Capacity & Facilities Analytics`) — Embedded `CommandWorkspace` (`مركز القيادة`, `تحليل السعة`, `دليل المنشآت`, `جودة التغطية`, `الذكاء الجغرافي`, `الموجز التنفيذي`).

---

## 2. Critical Care Dashboard (`الرعايات` — Priority #1 Domain)

### 2.1 Checkpoint B2 Implementation (Current)
- **Live Phase B Data Connection:** Queries `/v2/facilities`, `/v2/documents`, and `/v2/reconciliation/issues` (for authorized staff) to display live Critical Care source intake readiness, registered facilities, and open `REC-CC-01` reconciliation conflicts.
- **Role Safety:** For `executive` users (who cannot access raw `/v2` intake queues), displays approved readiness metadata and explicitly gates raw reconciliation queues.
- **Interactive Scope Filters (Wired & Functional):** Reporting Month, Reference Period, Facility, Reporting Group, Care Category (`الكل` / `عناية مركزة` / `رعاية متوسطة`), and Specialty.
- **Clinical Context Guardrail:** Persistent informational banner explaining that mortality counts and rates require clinical case-mix review and never serve as standalone quality-of-care verdicts.
- **Explicit C1 KPI Engine Gate:** Clearly labels the 13 Critical Care KPIs (Active/Inactive beds, Admissions by coverage, Discharges, Mortality count/rate, Treatment days, Occupancy, ALOS, Bed turnover, Facility × Specialty occupancy matrix) as **awaiting Checkpoint C1 deterministic KPI engine & owner KPI definition approval** — zero fabricated numbers.

### 2.2 Checkpoint C1 Target Capabilities
- Full deterministic calculation via `critical_care_kpis.py` backed by `v6` schema and `calculation_snapshots`.
- Interactive Facility × Specialty occupancy heatmap matrix with `>100%` anomaly badges, `0` vs `—` (zero denominator) vs `غير مفعل` (inactive) semantics, and click-to-inspect cell provenance drawer.

---

## 3. Medical Activity Dashboard (`الأنشطة الطبية` — Reusable Architecture)

- **Checkpoint B2:** Implements the reusable domain dashboard layout (`SectionHeader`, filter bar for Reporting Period / Facility / Reporting Group / Service Category, and structured 9+ service taxonomy grid covering Outpatient, Emergency, Inpatient, Surgery, Radiology, Laboratories, Dialysis, Endoscopy, and Neonatal services).
- **Honest Unavailable State:** Displays an explicit Phase D source-mapping status panel with zero fabricated volumes or speculative calculations.

---

## 4. Waiting Lists (`قوائم الانتظار`) & Equipment Intelligence (`الأجهزة والأعطال`)

- **Checkpoint B2:** Both workspaces render structured, informative `DomainUnavailablePanel` views documenting their exact institutional source dependencies (`إحصائية قوائم الانتظار` and `الأعطال`), privacy/security rules (`T3` equipment serial/price masking), and Phase E delivery target. Zero fake numbers or placeholder charts.

---

## 5. Reporting & Follow-up (`التقارير والمتابعة`)

Consolidated three-tab institutional workspace:
1. **`التقارير الرسمية` (`Official Reports`):** Versioned report library, draft creation (for editors), editable Excel / Word / PowerPoint / PDF exports via `ReportingStudio`, and provenance hashes.
2. **`المراجعة والاعتماد` (`Review & Approval`):** Independent reviewer queue (`admin`, `reviewer`) enforcing mandatory review comments and separation of duties.
3. **`النتائج والمتابعة` (`Observations & Follow-up`):**
   - 4-category institutional observations board (`الملاحظات الهامة والعاجلة`, `الملاحظات المزمنة`, `الملاحظات الهامة وغير العاجلة`, `الإيجابيات` — English: `Important & Urgent Observations`, `Chronic Observations`, `Important & Non-Urgent Observations`, `Positive Findings`) with semantic status dots (`#B93838`, `#B7791F`, `#3973AC`, `#16846B`) alongside live operational alerts & acknowledgment tracking (`AlertsView` for staff).
