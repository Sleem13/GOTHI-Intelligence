# Institutional Excel Mapping & Safe Ingestion Specification

**Phase:** A — Institutional Discovery & Architecture  
**Purpose:** Define deterministic, security-hardened, anchor-based extraction specifications for all 5 real institutional Excel workbook families (`DOC-01` through `DOC-05`) while keeping existing `backend/gothi/intake.py` (`1 MiB / 1,000 rows / 4 cols`) untouched for legacy v1 synthetic endpoints.

---

## 1. Security & Container Preflight Rules **[Confirmed Requirement]**

Institutional workbooks reach ~10 MiB (`DOC-01` = 9.57 MiB, 32 sheets, >10,000 formulas). A new dedicated institutional intake module (`backend/gothi/institutional_intake.py` in Phase B) MUST enforce:

| Control | Legacy v1 Synthetic (`intake.py`) | Proposed Institutional Intake (Phase B) **[Proposed Engineering Decision]** |
| --- | --- | --- |
| Max compressed upload size | `1 MiB` | `25 MiB` (configurable per template family; `DOC-01` ~9.6 MiB) |
| Max expanded OOXML bytes | `8 MiB` | `150 MiB` with streaming decompression cap (ZIP-bomb guard) |
| Max archive entries | `32` | `256` (accommodates 32+ sheets, sharedStrings, styles, comments) |
| Macros (`vbaProject.bin`, `.xlsm`) | Reject | **Hard Reject** (`macros_prohibited`) — never execute macros |
| External links (`externalLink`, `TargetMode="External"`) | Reject | **Hard Reject** (`external_links_prohibited`) — never fetch external links |
| XML DTD / Entity Expansion | `defusedxml` forbid DTD | **Hard Reject** (`defusedxml` with `forbid_dtd=True`) |
| Encrypted / password-protected ZIP | Reject | **Hard Reject** (`encrypted_archive_prohibited`) |
| Formulas | Reject all `<f>` tags | **Allow read-only inspection** (`data_only=False` for formula text + `data_only=True` for cached values); **never evaluate untrusted Excel formulas via Excel COM**. Recompute all KPIs deterministically in Python from raw numeric inputs and flag any cached-vs-recomputed discrepancy! |
| Hidden worksheets | Reject | **Detect and classify** (`visible` vs `hidden` vs `veryHidden`); exclude hidden sheets from operational fact extraction unless explicitly referenced for metadata (e.g., `helper` month-days cross-check). |

---

## 2. Double-Counting Prevention Rules **[Confirmed Requirement & Source-Derived Finding]**

Every template mapping profile MUST declare a `sheet_role` and `row_role` classifier:

1. **Sheet-Level Exclusion:**
   - In `DOC-01` (`الإحصاء الأم`): ONLY sheets resolving to a registered canonical `facility_id` in `visible` state are extracted as `detail_fact` sheets. Consolidated sheets (`اكتوبر`), hidden templates/helpers (`helper`, `Standered`, `Total`, `Detailed Results`), and ad-hoc working tabs (`Sheet13`) are classified `consolidated` / `metadata` / `ignored` and **NEVER added into fact aggregates** (consolidated cells may be read ONLY for checksum cross-verification).
   - In `DOC-05` (`تحليل الرعايات`): `الاجمالى`, `ملخص شهري`, `مقارنة الوحدات والترتيب`, `ملاحظات أكتوبر` are classified `derived_summary`; `مراجعة البيانات` is classified `reconciliation_log`; `قاعدة البيانات` is parsed ONLY with row-level subtotal exclusion (`التخصص != 'إجمالي الوحدة'`).
2. **Row-Level Subtotal Exclusion & Checksum Verification:**
   - Rows whose normalized specialty/activity label matches subtotal patterns (`الاجمالي`, `اجمالي الوحده`, `المجموع`, `الاجمالى`) are flagged `is_subtotal = true`.
   - Subtotals are **excluded from all additive SQL/Python rollups**, and instead used as **deterministic checksum assertions**: `ABS(SUM(detail_rows) - subtotal_row) == 0`. Any non-zero delta emits a `subtotal_checksum_mismatch` quality issue!

---

## 3. Template Family Mapping Specifications **[Source-Derived Finding]**

### 3.1 `DOC-01`: Master Statistical Workbook (`الإحصاء الأم`)

- **Recognition Anchors:** Hidden `helper` / `Standered` / `Total` sheets, defined names (`monthDays`, `monthName`), multi-facility sheets containing 28 section banners (`الخارجى` .. `التطوير والانجازات`), consolidated sheet with `INDIRECT` formulas.
- **Period Resolution:** Extract reporting year/month from consolidated banner (`=monthName` + year cell) and `monthDays` (`helper!G1`), cross-checked against user-declared upload period. Mismatch triggers `period_header_mismatch`.
- **Anchor-Based Critical Care Block Extraction (`الرعايات` — Phase C Priority):**
  - Do **NOT** hardcode row `458` or `464` (observed +2 row drift between `Standered` and facility sheets, plus differing sheet heights 1,029 vs 1,094 rows).
  - Step 1: Locate section anchor row in Column A where `normalize_arabic_label(cell) in {'الرعايات', 'بيان الرعايات'}`.
  - Step 2: Locate the 4-row merged header structure immediately below:
    - Tier 1 (`الفئة/التخصص` | `الرعايات المتوسطة` [Cols B–W, indices 2–23] | `الرعايات المركزة` [Cols X–AS, indices 24–45])
    - Tier 2 (`عدد أسرة ...` | `اشغال ...`)
    - Tier 3 (`مفعلة`, `غير مفعلة`, `عدد حالات دخول`, `عدد حالات خروج أحياء`, `عدد حالات خروج وفيات`, `عدد أيام العلاج`)
    - Tier 4 (5-column financial coverage groups: `مجانى`, `نفقة`, `تأمين`, `نقدى`, `الاجمالى`)
  - Step 3: Verify exact column indices dynamically from Tier 3 + Tier 4 header cells (do not assume fixed letters if a hospital inserts/deletes a column).
  - Step 4: Iterate specialty rows until normalized Column A matches `الاجمالي`:
    - Extract **two atomic observation records per specialty row** (one for `intermediate`, one for `intensive`), preserving `source_sheet`, `source_row`, and exact cell coordinate per metric.
    - Check facility availability flag on banner row (`هل يوجد رعايات متوسطة` / `هل يوجد رعايات مركزة`: `"NA"` → `unavailable_service`).
    - Check row-level horizontal checksums (`free + state_expense + insurance + cash == total` for admissions, alive discharges, deaths, and treatment days).
  - Step 5: Verify vertical checksum against `الاجمــــالى` row (`is_subtotal = true`) and cross-check `Row + 1` combined ICU+IMCU summary row.
- **Anchor-Based Critical Care Capabilities Extraction (`امكانيات الرعايات`):**
  - Locate anchor `امكانيات الرعايات`, verify paired `يعمل` / `لا يعمل` equipment columns and `قائم` / `غير قائم` staffing columns, iterate until `الاجمالى`.
- **Remaining 26 Sections (Phase D):** Use the same anchor-banner detection strategy referencing the 28-section catalog observed in `helper` (`A5`..`A701`) with per-section header-signature validation.

### 3.2 `DOC-05`: Critical & Intermediate Care Analytical Workbook (`تحليل الرعايات`)

- **Recognition Anchors:** Presence of `قاعدة البيانات` (21 columns), `مراجعة البيانات` (8 columns), `ملخص شهري`, `مقارنة الوحدات والترتيب`.
- **Extraction Rules:**
  - `قاعدة البيانات`: Map by normalized Arabic column header (all 21 columns). Tag rows with `التخصص == 'إجمالي الوحدة'` as `is_subtotal = true`. Preserve `صف الإحصاء الأم` as `linked_master_row`. Convert `'-'` in derived columns (`نسبة الوفيات`, `متوسط مدة الإقامة`) to `value_state = 'zero_denominator'` (`NULL`).
  - `مراجعة البيانات`: Parse rows following the header row (`الشهر`, `الوحدة`, `البند`, `الرقم1`, `قيمة الرقم1`, `الرقم2`, `قيمة الرقم2`, `الفرق`) into `reconciliation_issues` as historical/imported discrepancy records. Parse the secondary `تغير الأسرة المفعلة` sub-table cleanly by detecting its banner header row.
  - Individual 19 facility tabs (407×45, stacked 10 monthly blocks): Parse only if explicitly selected as secondary source; verify against `قاعدة البيانات` and `DOC-01`.

### 3.3 `DOC-02`: Monthly Waiting-List Statistics (`إحصائية قوائم الانتظار`)

- **Recognition Anchors:** Merged 2-row header pairing 11 specialties with `ما تم` + `حالات الانتظار` columns + rightmost `الاجمالى` summing odd columns only.
- **Unpivoting Rule:** Unmerge/propagate Row 2 specialty header across each `(col, col+1)` pair; emit 1 canonical `waiting_list_observation` per `(facility_or_group, specialty)` with `completed_cases` and `waiting_cases`.
- **`NA` Handling:** Merged `NA` across `(completed, waiting)` emits `value_state = 'not_applicable'` (`completed = NULL, waiting = NULL`), never `0`.
- **Checksum:** Verify `الاجمالى` column matches sum of numeric `completed_cases` per row, and bottom `الاجمالي` row matches column sums. Ignore legend row (`>80%` / `<60%`) during data extraction (parse into metadata note).

### 3.4 `DOC-03`: Medical Equipment Fault Register (`الأعطال`)

- **Severe Schema-Drift Strategy [Proposed Engineering Decision]:** Because column positions vary wildly (13 to 33 columns across 24 sheets, including 16 empty `Column1..Column16` prefix columns on one sheet), extraction MUST use a **per-sheet Header Row Detector + Semantic Column Classifier**:
  1. Skip empty sheets (e.g., `Sheet1` with 1×1 dimensions).
  2. Trim sheet tab names (`strip()`) and record `sheet_name_edge_whitespace` warning; resolve via Facility Registry alias table.
  3. Scan rows 1–6 to extract title banner text and check for stale reporting month/year (`stale_period_banner_warning`).
  4. Identify the data header row as the first row matching `>= 4` canonical fault header synonyms (`القسم`, `اسم الجهاز`, `الماركة`, `الموديل`, `تاريخ العطل`, `يوجد بديل`, `العمل متوقف`/`غير متوقف`).
  5. Map each column semantically using normalized Arabic synonym dictionary (handling typos observed in source, e.g., `اجمالي العع بالقسم`, `يوجدبديل`, `العمل توقف`).
  6. **Boolean Polarity Rule:** If the stoppage column header normalizes to `غير متوقف` / `العمل غير متوقف`, set `invert_boolean = true` and log `polarity_inverted` in lineage metadata so `service_stopped` has uniform polarity across all 24 facilities.
  7. **Restricted Field Routing (`T3`):** Route serial-number columns (`رقم الجهاز`, `رقم المسلسل`, `الرقم التسلسلي`) and price columns (`سعر الشراء`, `القيمة`) into restricted/masked storage only.

### 3.5 `DOC-04`: Hospital Medical Activity Analysis Workbook (`تحليل أداء الأنشطة الطبية`)

- Used primarily as the **target output format** for Phase D, and optionally ingestible as a historical baseline seed:
  - `أكتوبر 2026`: 157×14 historical monthly matrix across 22 section banner rows.
  - `قوائم الانتظار`: Waiting-list cross-check tab (`=D-B`) + wait-duration distribution subtable.
  - `مطابقة الأعطال`: Equipment working/faulty count comparison (`الإحصاء الأم` vs Equipment Inventory).
  - `اكتوبر - الإحصاء`: Branch A + Branch B summation extract referencing exact Master row numbers.

---

## 4. Error & Edge-Case Handling Matrix **[Confirmed Requirement]**

| Detected Condition | Issue Code | Severity | Behavior |
| --- | --- | --- | --- |
| Macro / external link / encrypted ZIP / DTD | `unsafe_workbook_container` | **Blocking** | Reject upload (HTTP 422), write `data.validation_rejected` audit event. |
| Sheet tab fails Facility Registry alias resolution | `unknown_facility_alias` | **Blocking** | Quarantine sheet; surface alias mapping UI for admin/analyst. |
| Spreadsheet error cell (`#DIV/0!`, `#REF!`, `#NAME?`, `#VALUE!`) | `spreadsheet_error_cell` | **Blocking** (if in extracted metric cell) / **Warning** (if in ignored sheet) | Preserve raw error token & cell coord; never coerce to `0`. |
| Row or vertical subtotal mismatch (`SUM(details) != subtotal`) | `subtotal_checksum_mismatch` | **Warning / Review** | Preserve detail rows + discrepancy evidence; require analyst sign-off. |
| `treatment_days > active_beds × days_in_month` | `occupancy_exceeds_100_pct` | **Warning / Clarification** | Retain exact raw value & computed >100% rate; trigger hospital clarification workflow. |
| Stale date/month in sheet banner (`DOC-03`) | `stale_period_banner` | **Warning** | Allow staged extraction with explicit analyst confirmation required. |
| Missing expected facility sheet for domain | `missing_facility_submission` | **Warning** | Record completeness gap in `unit_period_gaps`; exclude from numerator. |
