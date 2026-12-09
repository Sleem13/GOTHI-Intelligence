# Institutional UI & Workspace Workflow Specification

**Phase:** A — Institutional Discovery & Architecture  
**Design Continuity [Confirmed Requirement]:** Incrementally extend the existing bilingual Arabic (RTL) / English (LTR) React + TypeScript + Vite application (`frontend/src/i18n.tsx`, `CommandWorkspace.tsx`, `PerformanceAnalytics.tsx`, `ReportingStudio.tsx`, `QualityView.tsx`, `Copilot.tsx`, `Governance.tsx`) using the established GOTHI Signature Design System (Navy `#102737`, Teal `#087F83`, Gold `#D4B46C`, bundled local `Noto Sans Arabic`, zero third-party CDNs, WCAG AA accessibility, `prefers-reduced-motion`).

---

## 1. Ten-Workspace Information Architecture **[Confirmed Requirement]**

Map the 10 required institutional workspaces directly onto existing components (reuse + targeted extension, zero full rebuild):

| # | Workspace (EN / AR) | Existing Base Component(s) | Phase | Core Functional Views & Evidence-Linked Controls |
| --- | --- | --- | --- | --- |
| 1 | **Executive Command Center** (`مركز القيادة التنفيذي`) | `CommandWorkspace.tsx`, `PerformanceAnalytics.tsx`, `Geography.tsx` | Existing → C–E | Approved-snapshot KPI header cards across active domains, network completeness & pending approvals badge, interactive Egypt geospatial selector, top-level urgent/chronic findings feed, one-click provenance drawer. |
| 2 | **Institutional Data Hub** (`مركز البيانات المؤسسي`) | `ImportView.tsx` | B | Monthly collection completeness calendar (period × expected facility × template family), drag-and-drop `.xlsx` preflight & template recognition card, version history table with SHA-256 digests, hidden-sheet & schema-drift preview before committing batch. |
| 3 | **Data Quality & Reconciliation** (`جودة البيانات والمطابقة`) | `QualityView.tsx` | B–C | Split-screen workbench: (Tab A) Validation & Quarantine issues (`spreadsheet_error_cell`, `subtotal_checksum_mismatch`, `occupancy_exceeds_100_pct`, `unknown_facility_alias` mapper); (Tab B) Cross-Source Reconciliation Queue mirroring `مراجعة البيانات` (Source A cell vs Source B cell, signed diff, `% diff`, policy recommendation, manual decision + justification form, revision history). |
| 4 | **Medical Activity Intelligence** (`ذكاء الأنشطة الطبية`) | New view extending `PerformanceAnalytics.tsx` patterns | D | Facility / Reporting-Group selector (supporting combined multi-branch toggle), 22-domain monthly trend table (Jan–current + H1 avg + prior-year avg), MoM & vs-H1 variance badges, linked equipment/waiting-list cross-checks. |
| 5 | **Critical Care Intelligence** (`ذكاء الرعايات المركزة والمتوسطة`) | New Phase C vertical-slice workspace | **C (Priority 1)** | Care-type switcher (`المركزة` / `المتوسطة` / Side-by-Side), active vs inactive bed strip, admissions clustered column chart (Current vs H1 avg), 22-month area trend, 4-bucket financial coverage doughnut (`مجاني / نفقة / تأمين / نقدي`), **interactive Facility × Specialty occupancy heatmap matrix** (`DOC-08` Slides 5 & 7) with `>100%` warning markers, ranked facility scorecards (occupancy, mortality with mandatory clinical-context banner, ALOS, bed turnover), cell-level provenance inspector. |
| 6 | **Waiting List Intelligence** (`ذكاء قوائم الانتظار`) | New Phase E workspace | E | 11-specialty completed vs waiting stacked/paired charts, clearance ratio & target achievement bands (once targets ratified), explicit `NA` (not offered) vs `0` visual distinction, wait-duration distribution chart, Master-vs-Waiting-List reconciliation link. |
| 7 | **Equipment & Service Availability** (`جاهزية الأجهزة وتوافر الخدمات`) | New Phase E workspace | E | Service-stopped alert cards, faults-without-backup priority table, downtime duration histogram, department/modality availability matrix; **`T3` serial numbers and procurement prices strictly masked by default** (revealed only for authorized biomedical admin role with audit log). |
| 8 | **Findings & Follow-Up** (`الملاحظات والمتابعة المؤسسية`) | New Phase C/E workspace | C → E | Four-tab institutional board matching `DOC-06` Table 1 (`السلبيات هامة وعاجلة`, `السلبيات المزمنة`, `السلبيات هامة وغير عاجلة`, `الإيجابيات`), recurrence badge (`Occurred in N prior months`), inline Evidence Card (observed metric, reference value, source cell), Hospital Clarification thread panel, Follow-Up Action tracker (owner, due date, closure verification). |
| 9 | **Official Reporting Studio** (`استوديو التقارير الرسمية`) | `Reporting.tsx`, `ReportingStudio.tsx` | C → E | Unified report review (`DRAFT → SUBMITTED → APPROVED → SUPERSEDED`) + export generator bound strictly to one `calculation_snapshot_id`. One-click preview and download of editable `.docx`, `.pdf`, `.xlsx`, and `.pptx` (`DOC-06/07/08` templates) in Arabic RTL or English LTR with visible SHA-256 seal verification badge. |
| 10 | **Institutional AI Copilot** (`المساعد الذكي المؤسسي`) | `Copilot.tsx`, `AgentControl.tsx` | C → E | Scoped Q&A + Draft Finding Assistant + Reconciliation Anomaly Explainer. Displays deterministic tool trace, source cell citations, explicit `DRAFT — REQUIRES HUMAN REVIEW` banners on any generated narrative, and mandatory confirmation button before creating draft findings or reports. |

---

## 2. Mandatory UX, RTL & Provenance Interaction Rules **[Confirmed Requirement]**

1. **Universal Provenance Drawer (`EvidenceDrawer.tsx` Upgrade):** Clicking ANY numeric KPI card, matrix cell, chart data point, or finding opens a slide-over Provenance Drawer showing:
   - Exact formula, numerator, denominator, and KPI definition version + approval status (`Provisional` / `Approved`).
   - Exact source workbook version (SHA-256 prefix), sheet name, cell coordinate(s), raw cell text, and any reconciliation override decision.
   - Calculation snapshot ID and seal status.
2. **Explicit Semantic Rendering (Never Ambiguous Blank/Zero):**
   - `reported_zero` → `0` or `0.00%`
   - `zero_denominator` → `—` with tooltip `"غير محدد (المقام = 0) / Undefined (zero denominator)"`
   - `not_applicable` → `غير متوفر / N/A` muted chip (never `0`)
   - `inactive_capacity` → `غير مفعل / Inactive` amber badge showing inactive bed count
   - `occupancy_exceeds_100_pct` → exact computed % (e.g., `103.23%`) with amber warning icon linking to clarification status
   - `missing` → `بيانات ناقصة / Missing` rose badge
3. **Clinical Context Guardrail Banner:** Every view displaying `CC_MORTALITY_RATE_PCT` MUST render a persistent informational banner in Arabic/English stating that crude mortality percentages are descriptive operational indicators that require clinical case-mix and severity review and do not represent standalone quality-of-care conclusions.
4. **Role-Aware Navigation:**
   - `executive` sees approved-snapshot workspaces only (Command Center, Critical Care, Medical Activity, Waiting Lists, Equipment Summary, Approved Findings, Official Reporting Studio downloads, Read-Only Copilot); Data Hub & raw Reconciliation edit queues are hidden server- and client-side.
   - `facility_contributor` sees own-facility clarifications, own-facility quality/reconciliation items, and follow-up actions only.
5. **Bilingual RTL/LTR Fidelity:** Arabic RTL default (`dir="rtl"`), clean English LTR toggle (`dir="ltr"`), tabular numerals (`font-variant-numeric: tabular-nums`), accessible HTML data-table fallback for every SVG/canvas chart, responsive desktop + tablet + mobile layouts (`0 px` horizontal overflow).
