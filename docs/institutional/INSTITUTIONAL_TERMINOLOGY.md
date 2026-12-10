# GOTHI Intelligence — Official Institutional Terminology Standard & Audit

**Status:** Owner-Mandated Standard (Effective Immediately)  
**Centralized Registries:**
- Backend: `backend/gothi/terminology.py`
- Frontend: `frontend/src/terminology.ts`

---

## 1. Mandatory Terminology Revision

The project owner has mandated replacement of every user-facing institutional occurrence of **`السلبيات`** with **`الملاحظات`**, and **`Negative Findings`** with **`Observations`** where referring to official institutional report categories.

### Approved Official Category Labels

| Canonical Internal Key | Backward-Compatible Legacy Aliases | Approved Arabic Display Label | Approved English Display Label | Semantic Status Token |
| --- | --- | --- | --- | --- |
| `important_urgent_observation` | `urgent_negative`, `urgent`, legacy DOCX heading `السلبيات هام وعاجل` | **`الملاحظات الهامة والعاجلة`** | **`Important & Urgent Observations`** | `--status-critical` (`#B93838`) |
| `chronic_observation` | `chronic_negative`, `chronic`, legacy DOCX heading `السلبيات المزمنه` | **`الملاحظات المزمنة`** | **`Chronic Observations`** | `--status-warning` (`#B7791F`) |
| `important_non_urgent_observation` | `important_non_urgent_negative`, `important`, legacy DOCX heading `السلبيات هام وغير عاجل` | **`الملاحظات الهامة وغير العاجلة`** | **`Important & Non-Urgent Observations`** | `--status-information` (`#3973AC`) |
| `positive_finding` | `positive`, legacy DOCX heading `الايجابيات` | **`الإيجابيات`** | **`Positive Findings`** | `--status-positive` (`#16846B`) |

### Institutional Identity Labels

- **Product Identity:** `GOTHI Intelligence`
- **Organization (AR / EN):** `الهيئة العامة للمستشفيات والمعاهد التعليمية` / `General Organization for Teaching Hospitals and Institutes`
- **Technical Office (AR / EN):** `المكتب الفني — فريق تحليل البيانات` / `Technical Office — Data Analysis Team`
- **Executive Section Title (AR / EN):** `الملاحظات التنفيذية` / `Executive Observations`

---

## 2. Backward Compatibility & Exclusion Rules

- **Preserved Historical & Technical Terms:**
  - Technical validation codes (`negative_value` for numeric validation, negative unit tests, mathematical negative deltas such as `-12.35%`) are **NOT** renamed.
  - Historical `.docx` structural profiling (`scripts/discover_institutional_sources.py`) retains recognition of legacy headings in archived Word documents while mapping them cleanly to the new official display labels.
  - Historical approved snapshots and append-only audit logs remain immutable.

---

## 3. System-Wide Audit Results

| Surface Audited | Action Taken | Verification |
| --- | --- | --- |
| Frontend UI Components (`App.tsx`, `ExecutiveOverview.tsx`, `DomainWorkspaces.tsx`, `InstitutionalPrimitives.tsx`) | Centralized via `frontend/src/terminology.ts`; all 4 observation categories and Technical Office identity use approved labels. | Verified in `frontend/src/terminology.test.ts`, `InstitutionalShell.test.tsx`, `tests/test_institutional_terminology.py`, and live DOM assertion in `frontend/qa/b2_redesign.mjs`. |
| Backend Exporters (`studio_render.py`, `exporting.py`) | Excel worksheet renamed to `Executive Observations`; PDF & PPTX observation sections display `الملاحظات التنفيذية` / `Executive Observations` and Technical Office identity. | Verified in `tests/test_studio.py` and `tests/test_institutional_terminology.py` across AR & EN (`svg`, `xlsx`, `pdf`, `pptx`, `png`). |
| Active Institutional Documentation (`docs/institutional/*.md`, `PHASE_B_ACCEPTANCE_REPORT.md`) | Updated all active workflow, dashboard, design, KPI, gap-analysis, and reporting specs to `الملاحظات` / `Observations`; preserved historical `DOC-06` source observation note in `SOURCE_CATALOG.md`. | Audited via repository-wide regex scan. |
| Automated Regression Guard | `tests/test_institutional_terminology.py` fails CI if any non-test production file in `frontend/src/` or any newly generated Studio export contains `السلبيات`, `سلبيات`, `Negative Findings`, `Urgent Negatives`, `Chronic Negatives`, or `Non-Urgent Negatives`. | Active in `pytest -q` and `vitest run`. |
