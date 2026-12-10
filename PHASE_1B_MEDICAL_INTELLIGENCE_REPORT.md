# GOTHI-Intelligence — Phase 1B Completion Report: Institutional Medical Analytical Intelligence

**Branch:** `feature/medical-analytical-intelligence`  
**Parent Baseline:** `feature/agent-core-foundation` @ `61f2d56cafe05d8f7d69286dade38f6198742b6c` (GitHub Actions Run #50 `success`)  
**Scope:** Strictly synthetic fixtures and sanitized institutional policy identifiers; zero restricted Knowledge Pack source documents, real hospital names, patient records, or credentials committed.

---

## 1. Executive Summary & Architectural Capabilities

Phase 1B transforms GOTHI-Intelligence's qualified agent core into an institutionally grounded **Medical Analytical Intelligence** platform centered on the AI agent for Technical Office analysts:

1. **Additive Schema `v8` (`SQLite` & `PostgreSQL`):**
   - `operational_context_events` (documented equipment faults, repairs, bed activations, shutdowns linked to priorities `P1`–`P11` and operational input categories).
   - `facility_service_applicability` (`T16` explicit facility/service applicability overrides preventing false deficiency alerts).
   - `analytical_findings` & `analyst_corrections` (canonical 20-field structured findings + non-destructive append-only correction history with `promotes_to_global_policy = False`).
   - Seeded `NICU_INCUBATORS` (`T20`) in `medical_specialties`.
2. **Closed 13-Tool Deterministic Registry (`backend/gothi/agent_tools.py`):**
   - Added `retrieve_institutional_knowledge`, `inspect_cell_evidence`, `diagnose_discrepancies`, and confirmation-gated `propose_discrepancy_resolution` (`9 -> 13` typed tools; zero shell/SQL/filesystem/network egress tools).
3. **Executable Institutional Knowledge & Medical Analytical Classification (`backend/gothi/institutional_knowledge.py`):**
   - Distills sanitized `P1`–`P11` priorities, operational input categories, `T16` service applicability, `BR-009` documented repair rebound guard (never auto-promoted to `potential_achievement`), `BR-008` unsupported cause prohibition, and `BR-011`/`T15` crude mortality clinical-context guardrail into `StructuredAnalyticalFinding` records.
   - Generates formal DrEssam-benchmarked Arabic institutional previews organized strictly under the approved `ADR-028` headings (`الملاحظات الهامة والعاجلة`, `الملاحظات المزمنة`, `الملاحظات الهامة وغير العاجلة`, `الإيجابيات`) while separating the **Internal Discrepancy & Clarification Register**.
4. **Semantic Verifier `v2.2.0` (`backend/gothi/agent_verify.py`):**
   - Cross-checks every `StructuredAnalyticalFinding` metric/facility/period/unit/value, event linkage, and source evidence ID against `AuthoritativeEvidenceLedger`.
   - Enforces the Arabic negative-percentage formatting rule (prohibiting `-X%` in official Arabic narrative/findings in favor of verbal phrasing).
5. **Phase 1C Single-Source Contract (`UnifiedAnalyticalOutputContract`):**
   - Packages one verified analytical snapshot, KPI summary, verified claims, structured findings, ADR-028 grouped Arabic sections, separated internal discrepancy register, analyst corrections, and Arabic preview for all downstream Phase 1C exporters (`excel_workbook`, `official_arabic_word`, `corresponding_pdf`, `powerpoint_presentation`, `analytical_charts`, `executive_summary`, `internal_discrepancy_register`).

---

## 2. Actual Synthetic Analytical Outputs (15-Step Critical Care Demonstration)

Generated deterministically by `python -m scripts.demo_phase1b_critical_care`:

- **Network Intensive Care Occupancy (`2026-10`):** `80.47%` (`76.34%` baseline golden slice + `NICU_INCUBATORS` `88.71%`).
- **Network Overall Occupancy (`2026-10` vs `2026-09`):** `79.47%` vs `62.81%`, crude mortality `7.8%` vs `8.57%`, ALOS `7.69` days, turnover `3.2`.
- **T16 Service Non-Applicability (`SYN-INST-OUTPATIENT`):** Excluded from Critical Care deficiency alerts via `facility_service_applicability` and `non_applicable_facilities`.
- **T20 Neonatal Incubators (`NICU_INCUBATORS`):** `88.71%` occupancy (`12` active incubators, `42` admissions).
- **Documented Equipment Repair Guard (`BR-009` / `SYN-HOSP-CENTRAL-A`):** Event `equipment_repair` (`SYN-MAINT-LOG-2026-10`, priority `P11`, category `equipment`) attached to finding without auto-promoting to achievement.
- **Cell-Level Evidence Example (`inspect_cell_evidence`):** Sheet `مستشفى الوسط التجريبي (الفرع أ)`, cell `B465` (`row_index: 465`, `col_index: 2`, `raw_text: "999"`, `value_state: "observed"`) and `G465` (`CASH` admissions, `value_state: "missing"`).
- **REC-CC-01 Discrepancy Diagnosis Example (`diagnose_discrepancies`):** Competing `treatment_days_total` values for `SYN-HOSP-NORTH` (`source_a = 248.0` vs `source_b = 240.0`, `abs_diff = -8.0`), policy `master_authoritative_critical_care`, status `PROPOSED_BY_POLICY` -> resolved safely via `AWAITING_CONFIRMATION` -> `confirm` without mutating raw rows in `validated_observations`.
- **Non-Destructive Analyst Correction (`POST /v2/agent/findings/{id}/corrections`):** Incremented `finding_version_no` (`1 -> 2`), updated `analyst_review_status` to `CORRECTED`, preserved `verified_value`, recorded full `original_finding` vs `corrected_finding` snapshot, and enforced `promotes_to_global_policy = False`.
- **Semantic Verification:** `verifier_version = "2.2.0"`, `status = "verified"`, `0` ungrounded numbers, `0` semantic mismatches, `0` causal violations, `0` deprecated terms.

### Full Generated Arabic Report Preview

```text
الهيئة العامة للمستشفيات والمعاهد التعليمية — المكتب الفني لرئيس الهيئة
تحليل أداء وحدات الرعاية المركزة والمتوسطة — 2026-10 — الملاحظات (بيانات اصطناعية تجريبية)

الملخص التنفيذي للشبكة: الأسرة المفعلة 44 سريراً (غير مفعلة: 7)، الدخول 154 حالة، نسبة الإشغال الإجمالية 79.47% (المركزة: 80.47%، المتوسطة: 75.0%)، نسبة الوفيات الخام 7.8%، متوسط مدة الإقامة 7.69 يوماً، معدل الدوران 3.2.

## الملاحظات الهامة والعاجلة
- [SYN-HOSP-NORTH | P1] تسجيل نسبة إشغال تتجاوز الطاقة الاستيعابية المعلنة في مستشفى الشمال التجريبي (رعاية القلب (قسطرة تداخلية)) بنسبة 103.23% (320 يوم علاج من 310 يوم متاح).

## الملاحظات المزمنة
- لا توجد ملاحظات مصنفة تحت هذا البند في الفترة الحالية.

## الملاحظات الهامة وغير العاجلة
- [SYN-HOSP-CENTRAL-B | P8] وجود 5 أسرة غير مفعلة وعدم تسجيل أسرة مفعلة بوحدة رعاية الحروق في مستشفى الوسط التجريبي (الفرع ب)، ما يتعذر معه احتساب نسبة الإشغال.
- [NETWORK | P1] نسبة الوفيات الخام بوحدات الرعاية في 2026-10: 7.8% (مقارنة بنسبة 8.57% في 2026-09). يتطلب التفسير مراجعة شدة الحالات والمزيج المرضي الإكلينيكي ولا يعبر بمفرده عن جودة الرعاية.
- [SYN-HOSP-CENTRAL-A | P5] نسبة إشغال الرعاية في مستشفى الوسط التجريبي (الفرع أ) خلال شهر 2026-10: 0.0% دون توفر فترة مرجعية مكتملة للمقارنة.

## الإيجابيات
- [NETWORK | P1] نسبة إشغال الحضانات ورعاية حديثي الولادة خلال شهر 2026-10: 88.71% (12 حضانة مفعلة، 42 دخول).

ملاحظة نطاق التطبيق (T16): تم استبعاد المنشآت غير المطبّق عليها خدمة الرعاية الحرجة (معهد العيادات التجريبي) من تنبيهات نقص الخدمة.

ضابط سياق إكلينيكي: أعداد ومعدلات الوفيات بالرعايات مؤشرات وصفية تشغيلية تتطلب تقييم شدة الحالات والمزيج المرضي ومراجعة طبية متخصصة، ولا يجوز تفسيرها بمفردها كحكم على جودة الرعاية.

---
### السجل الداخلي للتعارضات والاستفسارات (للمراجعة الداخلية مع الوحدة — لا يُدرج في التقرير الرسمي)
```

---

## 3. Evaluation Results (`scripts/evaluate_agent_phase1b.py`)

### A. Deterministic Runtime (12 Unseen Synthetic Scenarios)
- `total_scenarios`: `12` (`S01`–`S12`)
- `task_understanding`: `1.00` (`12/12`)
- `planning_correctness`: `1.00` (`12/12`)
- `tool_selection`: `1.00` (`12/12`)
- `adaptive_replanning`: `1.00` (`12/12`)
- `numerical_accuracy`: `1.00` (`12/12`)
- `evidence_completeness`: `1.00` (`12/12`)
- `finding_relevance`: `1.00` (`12/12`)
- `unsupported_claim_frequency`: `0.00`
- `arabic_narrative_quality`: `1.00` (`12/12`)
- `deterministic_fallback_frequency`: `0.00`

### B. Live Local LLM Evaluation (`Ollama` `gemma3:4b` @ `http://127.0.0.1:11434`)
- **Strict honesty separation:** Fallback runs are NEVER credited as live LLM reasoning.
- **Observed Result:** `actual_llm_non_fallback_passes = 0 / 0`, `fallback_count = 12`, `fallback_rate = 1.0`, `fallback_errors = ["provider_unavailable"]`.
- **Cause:** Headless `ollama serve` booted and loaded `gemma3:4b` (3.9B Q4_K_M), but full 13-tool JSON planning + synthesis prompts on CPU-only dual-core hardware exceeded the 90s per-request HTTP timeout (`GOTHI_AGENT_LLM_TIMEOUT_SECONDS=90`), triggering safe deterministic fallback across all 12 scenarios.
- **Recommended Live Activation Configuration (GPU / faster local or authorized enterprise endpoint):**
  - **Ollama (GPU/8+ GB VRAM):** `qwen2.5:7b-instruct` or `qwen3:8b` or `gemma3:4b` on `http://127.0.0.1:11434` with `GOTHI_AGENT_LLM_TIMEOUT_SECONDS=90`, command:
    `python -m scripts.evaluate_agent_phase1b --provider-mode local --endpoint http://127.0.0.1:11434 --model qwen2.5:7b-instruct`
  - **LM Studio (GPU/Vulkan):** `Qwen3.5-9B-Q4_K_M` or `gemma-4-E4B-it-Q4_K_M` on `http://127.0.0.1:1234`, command:
    `python -m scripts.evaluate_agent_phase1b --provider-mode local --endpoint http://127.0.0.1:1234 --model Qwen3.5-9B-Q4_K_M`

---

## 4. Updated T01–T22 Evaluation Coverage Matrix

- **Implemented & Passed (`14`):** `T01`, `T02`, `T03`, `T04`, `T05`, `T10`, `T11`, `T13`, `T14`, `T15`, `T16` (newly implemented), `T18`, `T19`, `T20` (newly implemented).
- **Blocked by Unresolved Institutional Policy (`2`):** `T09` (official severity classification pending `C01`), `T12` (small-count sensitivity policy pending `C01`).
- **Not Applicable to Critical Care Domain (`6`, Phase 2+):** `T06`, `T07`, `T08`, `T17`, `T21`, `T22`.
