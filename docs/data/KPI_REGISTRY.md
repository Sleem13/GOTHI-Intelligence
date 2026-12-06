# Sprint 2 KPI data dictionary

The five provisional definitions are available from `GET /v1/kpis` with Arabic and English labels, stable identifiers and definition version `1.0.0`. Each report freezes the definitions and active settings in its evidence snapshot.

| KPI identifier | Arabic label | Calculation and units | Missing or undefined values |
| --- | --- | --- | --- |
| `weighted_occupancy` | الإشغال المرجّح | Sum of occupied beds ÷ sum of available beds × 100, percent, two decimals | Exclude missing or invalid rows. Zero summed capacity yields null. |
| `coverage` | اكتمال البيانات | Unique valid unit-days ÷ (expected units × inclusive calendar days) × 100, percent, two decimals | Missing or invalid unit-days remain in the denominator. The scope always has at least one expected unit-day. |
| `bed_days` | أيام الأسرة المتاحة | Sum of `beds` across validated unit-days, bed-days | No validated unit-days yields null. A submitted zero is retained. |
| `occupied_bed_days` | أيام الأسرة المشغولة | Sum of `occupied` across validated unit-days, bed-days | Same count semantics as available bed-days. |
| `daily_occupancy_change` | التغير اليومي في الإشغال | Absolute difference between adjacent published daily weighted rates, percentage points | Skip if either day has incomplete coverage or an undefined rate. |

Canonical fields are `unit` (selected fictional unit), `day` (date in scope), `beds` and `occupied` (whole numbers). A valid unit-day has exactly one record and satisfies `0 ≤ occupied ≤ beds ≤ 1,000,000`. Duplicate unit-days are quarantined. Facility and daily report groups are calculated from their own scope and validated evidence. Independent gold examples are in the [benchmark](../evaluation/POV_BENCHMARK.md).

Missing submissions and invalid records are detected from validated gaps and issue evidence. Admins may enable a period occupancy threshold and an adjacent-day change threshold through Governance Policy. Both are disabled by default. Limits are inclusive. Acknowledging an alert records the actor and timestamp. The quality facts continue to apply to approval. Thresholds are provisional and alerts require human interpretation.
