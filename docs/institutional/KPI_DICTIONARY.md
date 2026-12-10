# Deterministic Institutional KPI Dictionary

**Phase:** A — Institutional Discovery & Architecture  
**Governance Status:** **PROVISIONAL** — All inferred formulas and observed thresholds below remain `approval_status = "provisional"` until formally ratified by the GOTHI institutional owner.  
**Execution Rule [Confirmed Requirement]:** Every KPI MUST be calculated deterministically in typed Python (`backend/gothi/kpis.py` + Phase B/C calculators). LLMs are strictly prohibited from computing, rounding, or overriding KPI values.

---

## 1. KPI Registry Metadata Contract **[Confirmed Requirement]**

Every registered KPI definition extends existing `backend/gothi/kpis.py::Definition` to carry:
`kpi_code`, `version`, `name_ar`, `name_en`, `domain`, `business_definition`, `numerator_expr`, `denominator_expr`, `unit`, `aggregation_method`, `reporting_period_grain`, `rounding_rule`, `missing_data_behavior`, `zero_denominator_behavior`, `source_priority_policy`, `validation_rules`, `approval_status` (`provisional` | `approved` | `deprecated`), `approved_by`, `approved_at`.

---

## 2. Critical & Intermediate Care KPIs (Phase C First Vertical Slice) **[Source-Derived Finding — Provisional]**

All formulas verified structurally against `DOC-05` (`ملخص شهري`, `قاعدة البيانات`, `مقارنة الوحدات والترتيب`) and `DOC-08` (Executive Deck). **Source priority for Critical Care:** `DOC-01` (`الإحصاء الأم`) is verified authoritative (`DOC-05` `مراجعة البيانات`).

| Code | Arabic Name | English Name | Numerator | Denominator | Unit | Aggregation | Rounding | Missing Data | Zero Denominator | Validation & Clinical Guardrail |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `CC_ACTIVE_BEDS` | الأسرة المفعلة | Active Beds | Sum of `active_beds` across non-subtotal specialty rows | N/A (count) | beds | Additive across specialties/facilities (exclude `إجمالي الوحدة` rows) | Integer | Exclude missing; retain `0` | N/A | `>= 0`; compare MoM to detect bed activations/deactivations. |
| `CC_INACTIVE_BEDS` | الأسرة غير المفعلة | Inactive Beds | Sum of `inactive_beds` across non-subtotal rows | N/A (count) | beds | Additive (exclude subtotals) | Integer | Exclude missing; retain `0` | N/A | `>= 0`; never add into occupancy denominator. |
| `CC_AVAILABLE_BED_DAYS` | أيام الأسرة المتاحة (المفعلة) | Available Active Bed-Days | `SUM(active_beds × days_in_month)` | N/A (count) | bed-days | Weighted by calendar `days_in_month` (`28..31`) | Integer | Exclude missing | N/A | Exact calendar day count per period. |
| `CC_TREATMENT_DAYS` | أيام العلاج | Treatment Days (Occupied Bed-Days) | `SUM(treatment_days)` | N/A (count) | bed-days | Additive across non-subtotal rows | Integer | Exclude missing; retain `0` | N/A | Must equal sum of 4 financial coverage treatment-day columns in `DOC-01`. |
| `CC_OCCUPANCY_PCT` | نسبة إشغال الأسرة | Bed Occupancy Rate | `SUM(treatment_days) × 100` | `SUM(active_beds × days_in_month)` | `%` | **Ratio of sums** (weighted; never arithmetic mean of ratios) | 2 decimals (UI/tables), 4 decimals raw ratio (`0.xxxx`) | Exclude missing/invalid; retain `0` | `NULL` (rendered `-`) | If `> 100.0%`, **retain exact value and emit `occupancy_exceeds_100_pct` anomaly flag** for analyst/hospital review (confirmed by `DOC-08` Slide 7). |
| `CC_ADMISSIONS_TOTAL` | إجمالي حالات الدخول | Total Admissions | `SUM(adm_free + adm_state + adm_ins + adm_cash)` | N/A (count) | cases | Additive across non-subtotal rows | Integer | Exclude missing | N/A | Checksum against `DOC-01` `الاجمالى` admission cell. |
| `CC_ADMISSIONS_COVERAGE_SHARE` | توزيع الدخول حسب الوعاء المالي | Admissions Share by Financial Coverage | `SUM(admissions_{coverage}) × 100` | `SUM(admissions_total)` | `%` | Ratio of sums per coverage (`مجانى`, `نفقة`, `تأمين`, `نقدى`) | 2 decimals (whole % in deck) | Exclude missing | `NULL` | Four shares sum to `100.0%` (± rounding tolerance `0.02%`). |
| `CC_DISCHARGES_ALIVE` | حالات الخروج أحياء | Discharged Alive | `SUM(discharges_alive)` | N/A (count) | cases | Additive | Integer | Exclude missing | N/A | `>= 0`. |
| `CC_DEATHS` | حالات الوفيات | Mortality Count | `SUM(deaths)` | N/A (count) | cases | Additive | Integer | Exclude missing | N/A | `>= 0`. |
| `CC_DISCHARGES_TOTAL` | إجمالي حالات الخروج | Total Discharges | `SUM(discharges_alive + deaths)` | N/A (count) | cases | Additive | Integer | Exclude missing | N/A | Denominator for mortality rate and ALOS. |
| `CC_MORTALITY_RATE_PCT` | نسبة الوفيات من إجمالي الخروج | Crude Mortality Rate | `SUM(deaths) × 100` | `SUM(discharges_total)` | `%` | **Ratio of sums** | 2 decimals | Exclude missing; retain `0` | `NULL` (rendered `-`) | **Mandatory Clinical Disclaimer:** Descriptive statistic only; must never be interpreted as care-quality proof without clinical case-mix review. |
| `CC_ALOS_DAYS` | متوسط مدة الإقامة | Average Length of Stay (ALOS) | `SUM(treatment_days)` | `SUM(discharges_total)` | days | Ratio of sums | 2 decimals | Exclude missing | `NULL` (rendered `-`) | Flag extreme outliers (e.g., high treatment days with near-zero discharges) for review. |
| `CC_BED_TURNOVER` | معدل دوران السرير | Bed Turnover Rate | `SUM(discharges_total)` | `SUM(active_beds)` | patients / bed / month | Ratio of sums | 2 decimals | Exclude missing | `NULL` (rendered `-`) | Uses `active_beds` only (confirmed in `DOC-05` `قاعدة البيانات` & `ملخص شهري`). |

---

## 3. Comparative & Historical KPIs **[Source-Derived Finding — Provisional]**

Observed in `DOC-04`, `DOC-05` (`مقارنة الوحدات والترتيب`), `DOC-06`, and `DOC-08`:

| Code | Arabic Name | English Name | Formula | Unit | Zero / Missing Behavior |
| --- | --- | --- | --- | --- | --- |
| `HIST_H1_MONTHLY_AVG` | المتوسط الشهري النصف سنوي | H1 Monthly Average | `SUM(Jan..Jun metric) / count_valid_months` (for counts) or ratio-of-sums across Jan–Jun (for rates — **needs owner ratification**, see Section 7) | Metric unit | Require minimum valid months (default all 6; flag partial H1 coverage). |
| `HIST_PRIOR_YEAR_AVG` | المتوسط الشهري للعام السابق | Prior-Year Monthly Average | `SUM(Prior Year Jan..Dec metric) / count_valid_months` (or ratio-of-sums for rates) | Metric unit | `NULL` if prior-year baseline absent. |
| `COMP_VS_H1_PCT_CHANGE` | نسبة التغير مقارنة بمتوسط النصف الأول | Change vs H1 Monthly Average (%) | `((current - h1_avg) / h1_avg) × 100` | `%` | `NULL` if `h1_avg == 0` or `NULL`. Displayed with direction (`ارتفاع X%` / `انخفاض X%`). |
| `COMP_VS_H1_PP_CHANGE` | فرق نقاط مئوية مقارنة بالنصف الأول | Rate Delta vs H1 (pp) | `current_rate_pct - h1_rate_pct` | percentage points (pp) | `NULL` if either rate undefined. |
| `COMP_MOM_CHANGE_PCT` | التغير الشهري | Month-over-Month Change (%) | `((current - prior_month) / prior_month) × 100` | `%` | `NULL` if prior month `0` or missing. |
| `COMP_ACTIVE_BED_DELTA` | تغير الأسرة المفعلة | Active Bed Count Change (MoM) | `active_beds_current - active_beds_prior` | beds | Reported in `DOC-05` `مراجعة البيانات` (`سبتمبر ← أكتوبر`). |

---

## 4. Medical Activity KPIs (Phase D) **[Source-Derived Finding — Provisional]**

| Code | Arabic Name | English Name | Numerator / Formula | Denominator | Unit | Source Priority |
| --- | --- | --- | --- | --- | --- | --- |
| `ACT_VOLUME_MONTHLY` | حجم النشاط الشهري | Monthly Service Activity Volume | `SUM(service_count)` across 22 activity domains (ER visits, OPD, surgeries, dialysis sessions, cath labs, endoscopies, imaging, labs, etc.) | N/A | visits / procedures / tests / sessions | Provisional: `DOC-01` (facility/group sheets). |
| `INP_OCCUPANCY_PCT` | نسبة إشغال الأقسام الداخلية | Inpatient Ward Occupancy Rate | `SUM(inpatient_treatment_days) × 100` | `SUM(inpatient_active_beds × days_in_month)` | `%` | Provisional: `DOC-01` Section 17 (`الداخلى`). |
| `NICU_OCCUPANCY_PCT` | نسبة إشغال الحضانات | NICU Incubator Occupancy Rate | `SUM(nicu_treatment_days) × 100` | `SUM(active_incubators × days_in_month)` | `%` | Provisional: `DOC-01` Section 19 (`الحضانات`). |

---

## 5. Waiting-List KPIs (Phase E) **[Source-Derived Finding — Provisional]**

| Code | Arabic Name | English Name | Numerator | Denominator | Unit | Missing / Zero Behavior |
| --- | --- | --- | --- | --- | --- | --- |
| `WL_COMPLETED` | ما تم تنفيذه من قوائم الانتظار | Completed Waiting-List Cases | `SUM(completed_cases)` excluding `NA` | N/A | cases | `NA` excluded (unavailable specialty); `0` retained. |
| `WL_BACKLOG` | حالات الانتظار القائمة | Active Waiting-List Backlog | `SUM(waiting_cases)` excluding `NA` | N/A | cases | `NA` excluded; `0` retained. |
| `WL_COMPLETION_RATIO_PCT` | نسبة الإنجاز من إجمالي القائمة | Waiting-List Clearance Ratio | `completed_cases × 100` | `completed_cases + waiting_cases` | `%` | `NULL` if `completed + waiting == 0` or `NA`. |
| `WL_TARGET_ACHIEVEMENT_PCT` | نسبة تحقيق المستهدف الشهري | Monthly Target Achievement (%) | `completed_cases × 100` | `monthly_target` | `%` | `NULL` if `monthly_target` missing or `0`. *(Note: `DOC-02` legend cites `>80%` high / `<60%` low bands — **provisional until ratified**).* |

---

## 6. Equipment & Service Availability KPIs (Phase E) **[Source-Derived Finding — Provisional]**

| Code | Arabic Name | English Name | Numerator | Denominator | Unit | Notes |
| --- | --- | --- | --- | --- | --- | --- |
| `EQ_FAULT_COUNT` | عدد الأجهزة المعطلة | Faulty Equipment Count | Count of active fault events in reporting period | N/A | devices | De-duplicate by facility + equipment reference where possible. |
| `EQ_SERVICE_STOPPED_COUNT` | عدد الأعطال المسببة لتوقف الخدمة | Service-Stopping Fault Count | Count of faults where `service_stopped = true` | N/A | events | Account for inverted `غير متوقف` header polarity. |
| `EQ_NO_BACKUP_COUNT` | أعطال بدون بديل | Faults Without Backup Device | Count of faults where `has_alternative = false` | N/A | events | High-priority risk indicator for Technical Office. |
| `EQ_DOWNTIME_DAYS` | مدة العطل بالأيام | Equipment Downtime Duration | `(period_end_or_repair_date - fault_date)` in calendar days | N/A | days | `NULL` if `fault_date` missing/unparseable; flag negative durations. |
| `EQ_AVAILABILITY_PCT` | نسبة جاهزية الأجهزة | Modality / Dept Equipment Availability | `(working_devices) × 100` | `working_devices + faulty_devices` | `%` | Reconciled between `DOC-01` and missing Equipment Inventory Register. |
| `SVC_AVAILABILITY_STATUS` | توافر الخدمة | Service Availability Status | Categorical (`available`, `inactive_capacity`, `stopped_by_fault`, `not_applicable`) | N/A | status | Combines `DOC-01` `NA`/`غير مفعل`, `DOC-02` `NA`, and `DOC-03` `service_stopped`. |

---

## 7. Unresolved Institutional KPI Decisions Requiring Owner Approval **[Unresolved Institutional Decision]**

1. **H1 & Annual Rate Aggregation Rule:** Confirm whether H1/Annual rate benchmarks (e.g., `نسبة الإشغال نصف سنوي 2026`, `نسبة الوفيات نصف سنوي 2026`) must be computed as **weighted ratio-of-sums** (`SUM(Jan..Jun treatment_days) / SUM(Jan..Jun available_bed_days)`) or arithmetic mean of monthly rates. *(Recommended: weighted ratio-of-sums to preserve mathematical consistency across varying month lengths 28/30/31 and active bed changes.)*
2. **Occupancy > 100% Display & Rollup Rule:** Confirm whether anomalous >100% specialty treatment days remain included unmodified in network-level weighted occupancy rollups while flagged, or are excluded pending hospital correction.
3. **Waiting-List Target Thresholds:** Formally ratify or modify the `>80%` / `<60%` target bands observed in `DOC-02` Row 23 and supply authoritative monthly target schedules.
4. **Observation Severity & Chronic Recurrence Thresholds:** Do **NOT** invent arbitrary % drop thresholds (e.g., `-20%`) or recurrence counts (e.g., `>=3 consecutive months`) for classifying `الملاحظات الهامة والعاجلة` vs `الملاحظات المزمنة` vs `الملاحظات الهامة وغير العاجلة` until the Technical Office ratifies formal criteria.
5. **Non-Critical-Care Source Priority:** Confirm authoritative source hierarchy for Waiting Lists (`DOC-02` vs `DOC-01`) and Equipment Counts (`DOC-01` vs `DOC-03` vs Equipment Inventory Register).
