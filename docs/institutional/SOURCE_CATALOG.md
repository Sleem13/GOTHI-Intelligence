# Institutional Source Catalog & Structural Analysis

**Phase:** A — Institutional Discovery & Architecture  
**Classification:** Sanitized structural discovery metadata only. Contains zero real institutional operational records, patient data, staff PII, equipment serial numbers, procurement values, or private Drive links.  
**Discovery Tool:** `scripts/discover_institutional_sources.py` (read-only, zero macro execution, zero external link resolution)

---

## Governance Epistemic Legend

All Phase A specifications under `docs/institutional/` explicitly tag statements across five categories:
- **[Confirmed Requirement]** — Explicitly mandated by the institutional owner or project governance rules (`AGENTS.md`, strategic transformation mandate).
- **[Source-Derived Finding]** — Verified structurally via local read-only inspection of the 8 authorized source document archetypes.
- **[Proposed Engineering Decision]** — Technical architecture choice proposed for Phase B–F implementation; reversible until owner approval.
- **[Unresolved Institutional Decision]** — Business rule, policy threshold, source-authority rule, or organizational mapping requiring formal GOTHI owner sign-off.
- **[Missing Source Material]** — Referenced upstream/downstream institutional document not yet supplied to the discovery environment.

---

## 1. Authorized Source Document Inventory (8 Categories)

Local read-only inspection profiled 8 institutional document archetypes covering a representative monthly reporting cycle (October 2026 baseline with Jan–Oct 2026 and 2025 historical baselines). All 8 files passed container safety inspection (`has_vba_macros = false`, `has_external_links = false`, `has_pivot_tables = false`, `has_encrypted_entries = false`).

| Doc ID | Institutional Category | Format | Approx. Size | Structural Topology **[Source-Derived Finding]** | Ingestion Role **[Proposed Engineering Decision]** |
| --- | --- | --- | --- | --- | --- |
| `DOC-01` | Monthly Master Statistical Workbook (`الإحصاء الأم`) | `.xlsx` | ~9.57 MiB | 32 worksheets: 26 visible facility sheets (~1,029–1,094 rows × 77–95 cols; ~525–530 merged ranges & ~888 formulas/sheet), 1 visible consolidated sheet (`اكتوبر`, 1,542×87, ~9,588 `INDIRECT` formulas), 1 visible working sheet (`Sheet13`, 321×87, 344 cached `#REF!` errors), 4 hidden sheets (`helper`, `Total`, `Standered`, `Detailed Results`), 7 defined names (`monthDays`, `monthName`, etc.). | **Primary raw operational source** for all 28 service sections; **authoritative source for Critical Care** per verified review rule. Ingest facility sheets only; never ingest consolidated/hidden/working sheets as independent observations. |
| `DOC-02` | Monthly Waiting-List Statistics (`إحصائية قوائم الانتظار`) | `.xlsx` | ~13.5 KiB | 1 visible worksheet (23×24, 134 merged cells, 40 formulas). 17 facility rows + 1 total row across 11 surgical/interventional specialties × 2 paired columns (`ما تم` completed, `حالات الانتظار` waiting) + row total `الاجمالى` summing completed counts only. Uses `NA` (118 occurrences) for unavailable specialties. Legend row cites `>80%` and `<60%` target bands. | **Primary source for waiting-list queues** and specialty availability matrix. Must cross-reconcile completed counts against `DOC-01` (`الإحصاء الأم`). |
| `DOC-03` | Medical Equipment Fault Register (`الأعطال`) | `.xlsx` | ~278 KiB | 25 visible worksheets (24 facility tabs + empty `Sheet1`), 0 formulas, 2 comments. Severe cross-sheet schema drift (13 to 33 columns per sheet; column ordering varies; one sheet starts data at col 19 after 16 placeholder `Column1..Column16` headers; one sheet has trailing spaces in tab name; one sheet uses inverted stoppage header `غير متوقف` instead of `العمل متوقف`; several title banners carry stale dates from prior month/year). Contains **restricted asset serial numbers and procurement prices**. | **Primary source for equipment fault events and service stoppage impact.** Requires header-semantic mapper per sheet + strict redaction/RBAC protection for restricted asset identifiers & procurement values. |
| `DOC-04` | Hospital Medical Activity Analysis Workbook (`تحليل أداء الأنشطة الطبية`) | `.xlsx` | ~42.4 KiB | 4 visible worksheets: monthly historical table (`أكتوبر 2026`, 157×14 across Jan–Oct 2026 + H1 2026 avg + 2025 avg + notes across 22 clinical domains), waiting-list reconciliation tab (`قوائم الانتظار`, 24×7 with `=D-B` diff formulas and waiting-time band subtable), equipment reconciliation tab (`مطابقة الأعطال`, 26×10 comparing `الإحصاء الأم` vs equipment inventory register), and master extract tab (`اكتوبر - الإحصاء`, 389×5 combining two branches of one reporting group). | **Analytical & reconciliation reference template** demonstrating multi-branch grouping (Branch A + Branch B → Reporting Group) and 3-way reconciliation across Master, Waiting Lists, and Equipment Inventory. Downstream output target for Phase D. |
| `DOC-05` | Critical & Intermediate Care Analytical Workbook (`تحليل الرعايات`) | `.xlsx` | ~1.32 MiB | 25 visible worksheets, 0 formulas (pasted values): consolidated `الاجمالى` (407×45, 209 merges), flat database `قاعدة البيانات` (1,264×21 across 10 months × 19 facilities × 2 care types × 22 specialties + `إجمالي الوحدة` total rows + `صف الإحصاء الأم` row provenance), `ملخص شهري` (30×12), `مقارنة الوحدات والترتيب` (42×13), `ملاحظات أكتوبر` (21×2), **reconciliation log `مراجعة البيانات` (437×8)** comparing Activity file vs Master file cell-by-cell, plus 19 individual facility sheets (407×45 each). | **Authoritative template blueprint for Phase C Critical Care Vertical Slice** and reconciliation audit model (`مراجعة البيانات`). Never naively sum `قاعدة البيانات` without excluding `إجمالي الوحدة` rows. |
| `DOC-06` | Official Institutional Word Report (`تحليل أداء الأنشطة الطبية`) | `.docx` | ~119 KiB | Bilingual Technical Office header + institutional emblem; 2 core tables: Table 1 (28 rows) structured into the 4 official finding categories (`السلبيات هام وعاجل`, `السلبيات المزمنة`, `السلبيات هام وغير عاجل`, `الإيجابيات`); Table 2 (156 rows × 14 cols) covering 22 medical activity sections across Jan–Oct 2026 + H1 2026 & 2025 averages + notes. | **Official Word output specification** for Phase D Reporting Studio (`REPORTING_SPEC.md`). |
| `DOC-07` | Official Institutional PDF Report (`تحليل أداء الأنشطة الطبية`) | `.pdf` | ~570 KiB | 8-page PDF exported from Microsoft Word 365 matching `DOC-06` layout and branding. | **Official PDF output specification** confirming exact parity between editable `.docx` and immutable `.pdf` release snapshots. |
| `DOC-08` | Executive PowerPoint Presentation (`تحليل أداء الرعايات المركزة والمتوسطة`) | `.pptx` | ~2.12 MiB | 8 widescreen (16:9, `13.33×7.5 in`) slides containing 12 native editable charts (Clustered Column, Area 22-month trend, Clustered Bar, Doughnut/Exploded Doughnut) and 3 structured tables (active-bed strips + Facility × Specialty occupancy reference matrices for Intermediate and Intensive care). | **Official PowerPoint output specification** for Phase C Critical Care Vertical Slice (`REPORTING_SPEC.md`). |

---

## 2. Structural Hazards & Data-Quality Traps Discovered **[Source-Derived Finding]**

1. **Row-Offset Drift Inside `DOC-01` (`الإحصاء الأم`):** The hidden `Standered` template places the `الرعايات` banner at row 458 (first specialty at row 464, total at row 490), whereas active facility sheets place the first specialty at row 466 and total at row 489, and one facility sheet has 1,029 rows vs 1,094 on the remaining 25 sheets. Fixed row-coordinate parsing will fail silently across months or hospitals.
2. **Double-Counting Hazards Across Multiple Layers:**
   - `DOC-01` mixes 26 detail facility sheets with visible consolidated (`اكتوبر`), hidden legacy consolidated (`Total`, pointing to outdated 2025 row offsets), and broken draft (`Sheet13`, 344 `#REF!` errors) sheets.
   - `DOC-05` mixes specialty observations AND `إجمالي الوحدة` (facility subtotal) rows inside the same `قاعدة البيانات` table, alongside `الاجمالى` and 19 facility tabs.
   - Multi-branch hospitals appear as separate sheets in `DOC-01`/`DOC-03`/`DOC-05` but as combined single rows/reports in `DOC-02`/`DOC-04`/`DOC-06`.
3. **Spreadsheet Formula & Cached Errors:** Every facility sheet in `DOC-01` exhibited 1 cached `#NAME?` error; hidden `Total` exhibited 5 `#VALUE!` errors; visible `Sheet13` exhibited 344 `#REF!` errors.
4. **Non-Numeric Semantic Tokens:** Workbooks use `NA`, `-`, `غير مفعل`, `لا يوجد`, and blank cells with distinct operational meanings (service unavailable vs zero denominator vs inactive capacity vs unreported). Coercing any of these to `0` corrupts occupancy, mortality, and completeness denominators.
5. **Schema Drift & Inverted Booleans in `DOC-03` (`الأعطال`):** Column counts range from 13 to 33 across 24 hospital sheets; tab names contain trailing whitespace; some sheets carry stale period banners from prior months/years; one sheet inverts the service-stoppage header (`غير متوقف` instead of `العمل متوقف`).
6. **Raw Occupancy > 100% Anomalies:** `DOC-08` footnotes confirm that submitted monthly treatment days can exceed `active_beds × days_in_month` (occupancy > 100%). The platform must preserve raw evidence and flag for analyst/facility clarification rather than silently capping at 100% or discarding the row.
7. **Sensitive Restricted Columns in `DOC-03`:** Equipment fault registers include serial numbers (`رقم الجهاز` / `رقم المسلسل` / `الرقم التسلسلي`), procurement prices (`سعر الشراء` / `القيمة`), and vendor contract narratives. These require strict field-level classification and exclusion from executive/public exports.

---

## 3. Missing Source Materials **[Missing Source Material]**

The following institutional artifacts are referenced by the 8 inspected documents or required for full Phase B–F operation, but are **not yet present** in the local discovery directory:

| Missing Artifact | Evidence of Need | Impacted Phase |
| --- | --- | --- |
| **Equipment Inventory Register (`بيان أجهزة وحدات الهيئة`)** | Explicitly referenced in `DOC-04` (`مطابقة الأعطال` sheet) to reconcile working vs faulty equipment counts against `DOC-01`. | Phase E (Equipment Reconciliation) |
| **Monthly Waiting-List Targets & Wait-Time Band Source** | Referenced by `DOC-02` legend (`>80%` / `<60%` of target) and `DOC-04` (`قوائم الانتظار` sheet target % and waiting-duration distribution), but monthly target values per facility/specialty are absent from `DOC-02`. | Phase E (Waiting List Analytics) |
| **Historical Monthly Master Workbooks (Jan–Sep 2026 & 2025)** | Required to compute H1 2026 averages, 2025 baselines, and 22-month trends natively from authoritative raw sources instead of pre-computed extracts. | Phase C/D (Historical Baselines) |
| **Official Facility Master Registry & Org Chart** | Required to ratify canonical facility IDs, branch-to-group hierarchies, governorates, effective dates, and RBAC ownership boundaries. | Phase B (Facility Registry) |
| **Hospital Clarification & Follow-Up Tracker Templates** | Required to validate exact fields used when Technical Office requests clarification from hospitals and tracks remediation closures. | Phase C/E (Findings & Follow-Up) |
| **Institutional Google Drive Archive (Authorized Scope)** | Mentioned as a potential future source pending formal authorization; not accessed or linked during Phase A. | Future Authorized Phase |

---

## 4. Unresolved Institutional Decisions **[Unresolved Institutional Decision]**

1. Confirm whether `الإحصاء الأم` (`DOC-01`) is authoritative only for Critical Care (currently verified in `DOC-05` `مراجعة البيانات`) or across all medical activity, waiting-list, and equipment domains.
2. Confirm official retention, redaction, and role-visibility rules for equipment serial numbers, procurement values, and vendor contract notes in `DOC-03`.
3. Confirm whether historical 2025/H1-2026 baseline tables will be bulk-imported via validated historical snapshots or computed from archived monthly `DOC-01` workbooks.
