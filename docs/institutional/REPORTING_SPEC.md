# Official Institutional Reporting & Presentation Specification

**Updated:** White & Gold Institutional Report Design Upgrade & Official Terminology Standard (`الملاحظات` / `Observations`)  
**Visual Identity [Confirmed Requirement]:** All newly generated Excel (`.xlsx`), PDF (`.pdf`), PowerPoint (`.pptx`), SVG, PNG, and planned Word (`.docx`) outputs apply the official White & Gold palette (`#FFFFFF` surfaces, `#FAF9F6` warm background, `#B89A50` / `#8C6B26` institutional gold accents & headers, `#E9E5DC` borders, `#25282D` charcoal ink, authentic GOTHI emblem, and Technical Office identity `المكتب الفني — فريق تحليل البيانات`).  
**Reference Blueprints:** Real institutional output structures verified from `DOC-06` (Word `.docx`), `DOC-07` (PDF `.pdf`), `DOC-08` (PowerPoint `.pptx`), and `DOC-04`/`DOC-05` (analytical Excel `.xlsx`).

---

## 1. Single-Source Snapshot & Governance Guarantee **[Confirmed Requirement]**

1. **Exact Numeric Parity:** Every exported `.xlsx`, `.docx`, `.pdf`, and `.pptx` MUST be rendered strictly from one immutable `calculation_snapshot_id` (plus its bound approved `analyst_findings` set). Dashboard screens and downloaded files read identical calculated KPI values.
2. **Release Watermarking & Sealing:**
   - `DRAFT` / `SUBMITTED` / `CHANGES_REQUESTED` snapshots carry a prominent diagonal/header watermark (`مسودة غير معتمدة — للمراجعة الداخلية فقط / UNAPPROVED DRAFT — INTERNAL REVIEW ONLY`).
   - `APPROVED` snapshots verify `approval_seals` SHA-256 integrity before rendering, embed snapshot ID, approval timestamp, approver identity, KPI registry version, and data classification tier, and log every download in append-only `governance_audit`.
3. **Offline Deterministic Rendering:** All 4 formats render locally on CPU with zero external cloud services (`openpyxl`, `python-docx` [to be evaluated/added in Phase C under pinned constraints] or pure OOXML Word generator, `fpdf2` + `uharfbuzz` + bundled `NotoSansArabic`, `python-pptx`).

---

## 2. Four Required Export Formats & Institutional Templates **[Source-Derived Finding & Proposed Engineering Decision]**

### 2.1 Editable PowerPoint Executive Presentation (`.pptx`) — Phase C Priority (`DOC-08` Blueprint)

Reproduces the exact 8-slide widescreen (`13.33 × 7.5 in`, 16:9) executive cadence observed in `DOC-08` (`تحليل أداء الرعايات المركزة والمتوسطة`), with native editable `python-pptx` charts (never raster screenshots where native charts apply):

| Slide | Institutional Section (`DOC-08`) | Required Components | Data Source (Approved Snapshot) |
| --- | --- | --- | --- |
| **1** | Cover Slide | Institutional emblem, GOTHI Arabic/English header, report title (`تحليل أداء الرعايات المركزة والمتوسطة`), reporting period, approval seal / version footer. | `calculation_snapshots` metadata |
| **2** | Intermediate Care Overview (`الرعاية المتوسطة`) | Overall occupancy % KPI badge + total active beds; 1-row active beds table per facility; Clustered Column chart (Current month admissions vs H1 monthly average); Area chart (22-month admission trend); approved analyst notes box. | `calculated_kpi_results` (`care_type = intermediate`) + approved `analyst_findings` |
| **3** | Intensive Care Overview (`الرعاية المركزة`) | Same executive layout as Slide 2 for Intensive Care (`مركزة`), explicitly noting facilities with 0 active beds / inactive-only capacity. | `calculated_kpi_results` (`care_type = intensive`) + approved `analyst_findings` |
| **4** | Intermediate Care Occupancy & Coverage | Clustered Column chart (Occupancy % by Facility: Current vs H1 avg); Clustered Bar chart (Occupancy % by Specialty: Current vs H1 avg); Doughnut chart (Admissions share by 4 financial coverage types: `مجاني / نفقة / تأمين / نقدي`). | `calculated_kpi_results` + `admission_discharge_observations` |
| **5** | Intermediate Care Reference Matrix (`مرجع الرعاية المتوسطة`) | Native editable Facility × Specialty occupancy matrix table + `إجمالي الوحدة` column + footnotes documenting inactive beds (`غير مفعلة`) and low-occupancy callouts. | `calculated_kpi_results` (facility × specialty matrix) |
| **6** | Intensive Care Occupancy & Coverage | Same 3-chart executive layout as Slide 4 for Intensive Care (`مركزة`) with Exploded Doughnut coverage chart. | `calculated_kpi_results` + `admission_discharge_observations` |
| **7** | Intensive Care Reference Matrix (`مرجع الرعاية المركزة`) | Native editable Facility × Specialty occupancy matrix table + footnotes explicitly citing any `>100%` raw occupancy anomalies and hospital clarification status. | `calculated_kpi_results` + `institutional_clarifications` |
| **8** | Mortality Overview (`الوفيات`) | Two Clustered Bar charts (Intermediate & Intensive mortality % of total discharges: Current vs H1 avg); network summary callouts; zero-mortality facilities strip; **mandatory clinical-context disclaimer** in footer/speaker notes. | `calculated_kpi_results` (`CC_MORTALITY_RATE_PCT`, `CC_DEATHS`) |

### 2.2 Editable Official Word Report (`.docx`) — Phase C/D (`DOC-06` Blueprint)

Reproduces the official GOTHI Technical Office Word layout observed in `DOC-06`:
- **Running Header & Footer:** Institutional emblem + bilingual header (`الهيئة العامة للمستشفيات والمعاهد التعليمية — المكتب الفني | THE GENERAL ORGANIZATION FOR TEACHING HOSPITALS AND INSTITUTES — TECHNICAL OFFICE`), RTL page numbering, report version & SHA-256 footer.
- **Section 1 — Executive Observations Summary Table (`Table 1`):** Structured strictly into the 4 owner-approved institutional observation blocks (superseding legacy `السلبيات` wording):
  1. `الملاحظات الهامة والعاجلة - {period}` (`Important & Urgent Observations`)
  2. `الملاحظات المزمنة - {period}` (`Chronic Observations`)
  3. `الملاحظات الهامة وغير العاجلة - {period}` (`Important & Non-Urgent Observations`)
  4. `الإيجابيات - {period}` (`Positive Findings`)
  Columns: `الخدمة` (Service / Specialty) and `الملاحظة` (Evidence-linked finding + optional hospital clarification status).
- **Section 2 — Detailed Monthly Analytical Table (`Table 2`):**
  - For Phase C (Critical Care): Facility & Specialty KPI tables (Active/Inactive beds, Admissions by coverage, Discharges, Deaths, Treatment Days, Occupancy %, Mortality %, ALOS, Turnover, vs H1 average).
  - For Phase D (Medical Activity): 14-column historical table (`النشاط`, `Jan..Current Month`, `المتوسط الشهري النصف سنوي`, `المتوسط الشهري للعام السابق`, `الملاحظات`) grouped across all 22 clinical service banners.
- **Section 3 — Provenance, Reconciliation Summary & Approval Block:** Source workbook versions, resolved discrepancy count, KPI definition versions, author & approver sign-off table.

### 2.3 Official Immutable PDF Report (`.pdf`) — Phase C/D (`DOC-07` Blueprint)

- Mirrors the exact section order, bilingual Technical Office branding, Arabic typography (`fpdf2` + `uharfbuzz` + bundled `NotoSansArabic`), RTL table alignment, and vector charts of the Word report, cryptographically bound to the approved snapshot digest.
- Existing `backend/gothi/studio_render.py` PDF engine is extended with multi-page RTL institutional tables, 4-category finding callout tables, and the Critical Care Facility × Specialty matrix.

### 2.4 Editable Analytical Excel Workbook (`.xlsx`) — Phase C/D (`DOC-04`/`DOC-05` Blueprint)

Extends `backend/gothi/studio_render.py` (`openpyxl`, formula-safe string cells via `data_type="s"` for all free-text fields to block CSV/Excel formula injection):
- **Critical Care Analytical Workbook Export (Phase C):**
  1. `ملخص شهري` — Network monthly trend table + native editable charts.
  2. `مقارنة الوحدات والترتيب` — Ranked facility comparison (Current vs H1 avg) with conditional formatting.
  3. `مصفوفة الإشغال` — Facility × Specialty matrices (Intensive & Intermediate) with >100% anomaly highlighting.
  4. `قاعدة البيانات المعتمدة` — Normalized, non-subtotal approved fact table (with explicit `is_subtotal = false` guarantee) + source row provenance.
  5. `مراجعة البيانات` — Exported reconciliation audit log (Source A cell, Source B cell, diff, approved value, reviewer comment).
  6. `الملاحظات والمصدر` — Approved findings (4 categories), KPI definitions, and SHA-256 snapshot provenance metadata.
- **Medical Activity Workbook Export (Phase D):** Mirrors `DOC-04` (`{Period}` 22-domain historical table, `قوائم الانتظار`, `مطابقة الأعطال`, `خلاصة الإحصاء`).

---

## 3. Dependency & Verification Note **[Proposed Engineering Decision]**

- `.xlsx` (`openpyxl`), `.pdf` (`fpdf2` + `uharfbuzz`), and `.pptx` (`python-pptx`) are **already pinned and verified** in `requirements.txt` / `constraints.txt`.
- Editable `.docx` generation can either add pinned `python-docx` (following `pip-audit` CI check) OR emit clean RTL OOXML `.docx` via `lxml`/`zipfile` (both `lxml` and `defusedxml` are already pinned). **Recommendation:** Evaluate pinned `python-docx` in Phase C with full `pip-audit` verification and Microsoft Word + LibreOffice RTL visual inspection.
- **Desktop Office Verification Gate:** All 4 formats require manual desktop Microsoft Office RTL inspection (extending existing `OFFICE_MANUAL_ACCEPTANCE_CHECKLIST.md`) before institutional pilot sign-off.
