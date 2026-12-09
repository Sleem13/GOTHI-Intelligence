# Institutional Data Dictionary

**Phase:** A — Institutional Discovery & Architecture  
**Classification:** Sanitized field & domain definitions derived from structural inspection of `DOC-01` through `DOC-08`. Zero real operational values or personal records included.

---

## 1. Data Classification Tiers **[Confirmed Requirement / Proposed Engineering Decision]**

| Tier | Label | Examples | Storage & Export Policy |
| --- | --- | --- | --- |
| `T0` | `synthetic_demonstration` | Fictional `DEMO-A/B/C` and `SYN-*` fixtures | Safe for public Git, CI, and local demos. |
| `T1` | `institutional_aggregate_internal` | Monthly facility/specialty aggregate counts, bed counts, occupancy/mortality rates, waiting-list aggregates | Authorized institutional database only; facility-scoped RBAC; never committed to public Git. |
| `T2` | `institutional_operational_sensitive` | Draft findings, hospital clarification narratives, unresolved reconciliation disputes, chronic defect trackers | Restricted to authorized Technical Office, Analysts, and owning Facility Focal Points. |
| `T3` | `institutional_restricted_asset_or_pii` | Equipment serial numbers (`رقم الجهاز` / `رقم المسلسل` / `الرقم التسلسلي`), procurement prices (`سعر الشراء` / `القيمة`), vendor contract details, individual contact names/phones if any | **Strict access control & redaction.** Masked or excluded from executive dashboards, PDF/PPTX exports, AI prompts, and logs. Never published. |

---

## 2. Core Value Semantics & Null/Zero Distinction **[Confirmed Requirement & Source-Derived Finding]**

The platform MUST strictly preserve semantic distinctions observed across institutional workbooks:

| Raw Workbook Representation | Canonical `value_state` | Numeric Value Stored | Effect on Denominators / KPIs |
| --- | --- | --- | --- |
| Valid non-negative number (`> 0`) | `observed` | Exact numeric value | Included in numerator & denominator. |
| Explicit zero (`0`) on active service | `reported_zero` | `0` | Included in numerator & denominator (e.g., 0 deaths with >0 discharges → 0.00% mortality; 0 treatment days with >0 active beds → 0.00% occupancy). |
| `NA` / `N/A` / `غير متوفر` / `لا يوجد` (service not offered) | `not_applicable` | `NULL` | Excluded from facility/specialty numerator & denominator; distinguished from missing submission. |
| `غير مفعل` / `0` active beds with `>0` inactive beds | `inactive_capacity` | `0` (active), `>0` (inactive) | Active bed-days = 0 → occupancy & turnover undefined (`NULL`); tracked separately in inactive-capacity KPIs. |
| Blank cell on expected active service | `missing` | `NULL` | Flagged as completeness gap; **never imputed as zero**. |
| `-` / `--` in derived ratio column (`نسبة الوفيات`, `متوسط مدة الإقامة`) | `zero_denominator` | `NULL` | Expected when denominator (e.g., total discharges) = 0; never coerced to `0`. |
| `#DIV/0!`, `#REF!`, `#VALUE!`, `#NAME?`, `#N/A`, `#NUM!` | `spreadsheet_error` | `NULL` (raw token preserved) | Quarantined as `invalid` with exact cell reference; blocks silent calculation. |
| Text inside numeric column or negative count | `invalid_format` / `domain_violation` | `NULL` (raw text preserved) | Quarantined with rule code for analyst review. |

---

## 3. Domain Dictionaries

### 3.1 Critical & Intermediate Care Domain (`DOC-01` Section 18 `الرعايات` & `DOC-05` `قاعدة البيانات`) **[Source-Derived Finding]**

| Field Key | Arabic Header (`DOC-01` / `DOC-05`) | Data Type | Unit | Constraints / Rules | Tier |
| --- | --- | --- | --- | --- | --- |
| `period_key` | `الشهر` + year | `CHAR(7)` (`YYYY-MM`) | Month | Must map to valid calendar month with `days_in_month` (`28..31`). | `T1` |
| `days_in_month` | `أيام الشهر` / `عدد ايام الشهر` | `SMALLINT` | Calendar days | Derived deterministically from calendar (`28, 29, 30, 31`); cross-checked against workbook `monthDays`. | `T1` |
| `facility_id` | Sheet name / `الوحدة` | `UUID` / Canonical Code | Entity | Resolved via Facility Registry alias table; never raw unnormalized string. | `T1` |
| `care_type` | `نوع الرعاية` (`مركزة` / `متوسطة`) | `ENUM('intensive','intermediate')` | Category | Strictly 2 levels; never summed blindly into mixed occupancy without explicit care-type stratification. | `T1` |
| `specialty_code` | `التخصص` / `الفئة/التخصص` | Canonical Specialty Code | Category | 22 clinical ICU/IMCU specialties observed (plus `إجمالي الوحدة` subtotal row marked `is_subtotal=true` and excluded from additive sums). | `T1` |
| `active_beds` | `أسرة مفعلة` / `مفعلة` | `INTEGER` | Beds | `>= 0`. Denominator base for occupancy & bed turnover. | `T1` |
| `inactive_beds` | `أسرة غير مفعلة` / `غير مفعلة` | `INTEGER` | Beds | `>= 0`. Excluded from active occupancy denominator; tracked for dormant capacity analysis. | `T1` |
| `admissions_free` | `دخول مجانى` | `INTEGER` | Cases | `>= 0`. Financial coverage: Free (`FREE`). | `T1` |
| `admissions_state_expense` | `دخول نفقة` | `INTEGER` | Cases | `>= 0`. Financial coverage: State Expense (`STATE_EXPENSE`). | `T1` |
| `admissions_insurance` | `دخول تأمين` | `INTEGER` | Cases | `>= 0`. Financial coverage: Health Insurance (`INSURANCE`). | `T1` |
| `admissions_cash` | `دخول نقدى` | `INTEGER` | Cases | `>= 0`. Financial coverage: Cash/Paid (`CASH`). | `T1` |
| `admissions_total` | `إجمالي الدخول` | `INTEGER` | Cases | Checksum rule: must equal sum of 4 coverage buckets (`warning`/`error` on mismatch). | `T1` |
| `discharges_alive_{cov}` | `خروج أحياء` (+ 4 coverage cols in `DOC-01`) | `INTEGER` | Cases | `>= 0`. Granular by 4 financial coverage types in `DOC-01`; total in `DOC-05`. | `T1` |
| `deaths_{cov}` | `وفيات` (+ 4 coverage cols in `DOC-01`) | `INTEGER` | Cases | `>= 0`. Granular by 4 financial coverage types in `DOC-01`; total in `DOC-05`. | `T1` |
| `discharges_total` | `إجمالي الخروج` | `INTEGER` | Cases | Checksum rule: `discharges_alive_total + deaths_total`. Denominator for mortality rate & ALOS. | `T1` |
| `treatment_days_{cov}` | `أيام العلاج` (+ 4 coverage cols in `DOC-01`) | `INTEGER` | Bed-days | `>= 0`. Granular by 4 financial coverage types in `DOC-01`. If `> active_beds × days_in_month`, flag `occupancy_exceeds_100_pct` (do not silently cap). | `T1` |
| `source_row_ref` | `صف الإحصاء الأم` | `INTEGER` | Row index | Provenance anchor to Master Workbook sheet row (e.g., 466..489). | `T1` |

**Observed 22 Canonical Critical/Intermediate Care Specialties (`DOC-01` & `DOC-05`):**
`رعاية عامة`, `رعاية الباطنة التخصصية`, `رعاية الكبد والجهاز الهضمي`, `رعاية الأطفال`, `رعاية جراحة الأطفال`, `رعاية جراحة عامة`, `رعاية مخ وأعصاب`, `رعاية جراحة المخ والأعصاب`, `رعاية السكتة الدماغية`, `رعاية الحروق`, `رعاية النساء والولادة`, `رعاية الزرع (كبد / كلى)`, `رعاية الزرع (الكلى)`, `رعاية الزرع (كبد)`, `رعاية القلب`, `رعاية قلب الأطفال`, `رعاية جراحة قلب الأطفال`, `رعاية القلب (قسطرة تداخلية)`, `رعاية أمراض التهاب الصمامات القلبية`, `رعاية كهرباء القلب`, `رعاية جراحة القلب والصدر`, `رعاية الأمراض العصبية`, plus `رعاية العزل` (present in `Standered` row 486).

---

### 3.2 Critical Care Capabilities (`DOC-01` Section 25 `امكانيات الرعايات`) **[Source-Derived Finding]**

Tracks per-unit critical care equipment readiness (`يعمل` working vs `لا يعمل` non-working) and staffing presence (`قائم` active vs `غير قائم` inactive):
- **Equipment counts (working / non-working):** Ventilators (`أجهزة التنفس الصناعي`), Infusion/Syringe pumps (`مضخة تحاليل/محاليل`), Defibrillators (`صدمات كهربائية`), Monitors (`مونيتور`), Central Stations (`محطة مركزية`), Electric Beds (`سرير كهربائي`), Blood Gas Analyzers (`أجهزة غازات الدم`).
- **Staffing counts (active / inactive):** Physicians (`الأطباء`), Nursing Supervisors (`المشرفات`), Nursing Technicians (`الفنيين`).

---

### 3.3 Medical Activity Domain (`DOC-01` 28 Sections & `DOC-04`/`DOC-06` 22 Activity Groups) **[Source-Derived Finding]**

Observed 22 analytical activity groups spanning outpatient, diagnostics, surgical, and inpatient services:
1. `نشاط الخدمات الخارجية` (Emergency/ER beds & visits, Outpatient clinics, Dental, Physiotherapy, Obesity, Disability)
2. `نشاط غسيل الكلى الصناعي` (Dialysis machines & sessions)
3. `نشاط علاج الأورام` (Oncology / Chemotherapy / Radiotherapy)
4. `نشاط جهاز القسطرة التداخلية` (Cardiac / Peripheral / Neuro Catheterization)
5. `نشاط مناظير الجهاز الهضمي والكبد` (GI/Hepatology Endoscopy)
6. `نشاط مناظير جراحة العظام` (Orthopedic Arthroscopy)
7. `نشاط مناظير جراحة المسالك البولية` (Urology Endoscopy)
8. `نشاط مناظير الأنف والأذن` (ENT Endoscopy)
9. `نشاط مناظير الجراحة العامة` (General Surgery Laparoscopy)
10. `نشاط مناظير النساء` (Gynecology Endoscopy)
11. `نشاط العمليات` (Surgeries by skill grade/coverage)
12. `عمليات قوائم الانتظار` (Waiting-list surgeries summary)
13. `نشاط الأقسام الداخلية` (Inpatient wards: beds, admissions, discharges, treatment days, occupancy)
14. `نشاط اليوم الواحد` (One-day surgery/care)
15. `الرعايات المتوسطة` (Intermediate Care)
16. `الرعايات المركزة` (Intensive Care)
17. `نشاط الحضانات` (NICU Incubators & devices)
18. `نشاط الأشعة الطبية` (X-Ray, CT, MRI, Fluoroscopy, Ultrasound, Mammography, Echo)
19. `فحوصات الرمد` (Ophthalmology diagnostics)
20. `رسم القلب` (ECG / Stress / Holter)
21. `نشاط التحاليل الطبية` (Clinical Pathology / Lab tests)
22. `نشاط الخدمات النوعية المتميزة` (Specialized high-complexity services & Blood Bank)

---

### 3.4 Waiting-List Domain (`DOC-02` & `DOC-04` `قوائم الانتظار`) **[Source-Derived Finding]**

| Field Key | Arabic Header | Data Type | Notes | Tier |
| --- | --- | --- | --- | --- |
| `facility_or_group_id` | `الوحدة` | Canonical ID | Note: multi-branch groups may appear as a single combined row (`DOC-04` explicitly notes one hospital pair shares a single waiting-list row). | `T1` |
| `wl_specialty_code` | Row 2 merged headers (11 specialties) | Enum/Code | `جراحة أورام`, `جراحة عظام`, `جراحة عيون`, `جراحة مخ وأعصاب`, `قسطرة طرفية`, `قسطرة قلبية`, `قلب مفتوح`, `زراعة قوقعة`, `زراعة كبد`, `زراعة كلى`, `قسطرة مخية`. | `T1` |
| `completed_cases` | `ما تم` | `INTEGER` / `NULL` | `NA` indicates specialty unavailable at facility (`value_state = not_applicable`). | `T1` |
| `waiting_cases` | `حالات الانتظار` | `INTEGER` / `NULL` | Active backlog count as of month end. | `T1` |
| `monthly_target` | *(External target input)* | `INTEGER` / `NULL` | **[Missing Source Material]** Required to compute `نسبة تحقيق المستهدف الشهري`. | `T1` |
| `wait_duration_band` | *(Subtable in `DOC-04`)* | Band Enum | Distribution of waiting cases by waiting duration up to cutoff date (exact band boundaries require owner confirmation). | `T1` |

---

### 3.5 Equipment Fault & Service Availability Domain (`DOC-03` & `DOC-04` `مطابقة الأعطال`) **[Source-Derived Finding]**

| Field Key | Observed Arabic Header Variants | Data Type | Security & Normalization Rules | Tier |
| --- | --- | --- | --- | --- |
| `department_name` | `القسم` | `TEXT` | Normalized against department catalog. | `T1` |
| `equipment_name` | `اسم الجهاز` | `TEXT` | Equipment class/modality. | `T1` |
| `brand` / `model` | `الماركة`/`ماركة`, `الموديل`/`موديل` | `TEXT` | Normalized uppercase trim. | `T2` |
| `equipment_serial_no` | `رقم الجهاز`, `رقم المسلسل`, `رقم المتسلسل`, `الرقم التسلسلي`, `المسلسل` | `TEXT` (encrypted/masked) | **RESTRICTED (`T3`).** Hash or vault-protect; never expose in executive exports or AI context. | `T3` |
| `procurement_value` | `سعر الشراء`, `القيمة` | `NUMERIC` | **RESTRICTED (`T3`).** Present only on subset of hospital sheets. | `T3` |
| `maintenance_contract_status` | `عقد صيانة`, `عقد صيانة - لا يوجد`, `موقف الصيانة`, `موقف الضمان` | Normalized Enum + Note | Free-text vendor details classified `T3`; canonical boolean (`under_contract`, `under_warranty`, `none`, `expired`) classified `T1`. | `T1/T3` |
| `dept_total_devices` | `إجمالي العدد بالقسم`, `العدد الإجمالي`, `اجمالي العع بالقسم` (typo observed) | `INTEGER` | Used for departmental availability ratio. | `T1` |
| `supply_date` / `fault_date` / `withdrawal_date` | `تاريخ التوريد`, `تاريخ العطل`, `تاريخ الخروج`/`تاريخ سحب الجهاز` | `DATE` | Parse Excel serial dates and `DD/MM/YYYY` strings safely; flag invalid dates without dropping record. | `T1` |
| `has_alternative` | `يوجد بديل` / `يوجدبديل` | `BOOLEAN` / `NULL` | Normalize `نعم`/`يوجد` → `true`, `لا`/`لا يوجد` → `false`. | `T1` |
| `service_stopped` | `العمل متوقف` / `العمل توقف` / **inverted `غير متوقف`** | `BOOLEAN` / `NULL` | **Critical inversion rule:** when source header normalizes to `غير متوقف`, invert polarity (`غير متوقف` / `نعم` → `service_stopped = false`) and record transformation rule in lineage! | `T1` |
| `action_taken` | `الإجراء المتخذ`, `ما تم اتخاذه`, `الإجراءات المتخذة نحو الإصلاح` | `TEXT` | Operational maintenance status (`T2`). | `T2` |

---

## 4. Unresolved Institutional Decisions **[Unresolved Institutional Decision]**

1. Ratify exact canonical waiting-time duration bands (`<1 month`, `1-3 months`, etc.) for `waiting_list_observations`.
2. Confirm whether `T3` equipment serial numbers should be stored in a restricted vault table (accessible only to Biomedical Engineering / Technical Office admins) or stored solely as salted HMAC hashes for cross-month recurrence tracking.
3. Confirm whether `رعاية العزل` (row 486 of `Standered`) and `رعاية الزرع (كبد / كلى)` combined row remain active specialties or are deprecated in favor of separate Liver and Kidney transplant ICU codes.
