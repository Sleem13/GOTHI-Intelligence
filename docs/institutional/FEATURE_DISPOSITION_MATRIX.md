# Feature Audit & Disposition Matrix

**Checkpoint:** B2 — Product Refocusing & Executive Dashboard Redesign  
**Principle [Confirmed Requirement]:** Simplify navigation and consolidate redundant pages WITHOUT deleting working backend components, security controls, governance mechanisms, audit trails, or automated test coverage. Technical and administrative features are relocated behind role-gated tabs rather than deleted prematurely.

---

## 1. Frontend Views & Navigation Disposition

| Former Top-Level Route / View | Arabic Label | Classification | Disposition in Checkpoint B2 | New Location & Role Access | Backend / Test Impact |
| --- | --- | --- | --- | --- | --- |
| `overview` | الرئيسية | **Core business** | **Refocused & Enhanced** | Primary #1 `الرئيسية` (Default tab: `نظرة تنفيذية` + sub-tab `اللقطة التنفيذية`) — All roles | Preserved `/v1/runs`, `/v1/reports`, `/v1/command/view`, `/v2/*` |
| `command` | مركز القيادة | **Redundant** (split from `overview`) | **Consolidated** | Sub-lens inside Primary #1 `الرئيسية` → `تحليلات السعة والمنشآت` — All roles | Preserved `/v1/command/catalog`, `/v1/command/view` |
| `capacity` | تحليل السعة | **Core business** (analytical lens) | **Consolidated** | Sub-lens inside Primary #1 `الرئيسية` → `تحليلات السعة والمنشآت` — All roles | Preserved `VisualAnalytics.tsx` & simulation |
| `coverage` | جودة التغطية | **Supporting** (analytical lens) | **Consolidated** | Sub-lens inside Primary #1 `الرئيسية` → `تحليلات السعة والمنشآت` — All roles | Preserved `VisualAnalytics.tsx` coverage matrix |
| `directory` + `profile` | دليل المنشآت / ملف المنشأة | **Core business** (analytical lens) | **Consolidated** | Sub-lens inside Primary #1 `الرئيسية` → `تحليلات السعة والمنشآت` — All roles | Preserved `PerformanceAnalytics.tsx` & facility 360 |
| `brief` | الموجز التنفيذي | **Core business** (executive output) | **Consolidated** | Sub-lens inside Primary #1 `الرئيسية` → `تحليلات السعة والمنشآت` — All roles | Preserved printable briefing & evidence dialog |
| `map` | الذكاء الجغرافي | **Deferred** (standalone module) | **Demoted from top-level nav** | Secondary sub-lens inside `تحليلات السعة والمنشآت` — All roles | Preserved `Geography.tsx` & tests; zero top-level nav footprint |
| *(New)* `medicalActivity` | الأنشطة الطبية | **Core business** (Phase D domain) | **Added (Blueprint + Unavailable State)** | Primary #2 `الأنشطة الطبية` — All roles | Honest unavailable state until Phase D source mapping |
| *(New)* `criticalCare` | الرعايات | **Core business** (Priority #1 domain) | **Added (Live Phase B Readiness + C1 Gate)** | Primary #3 `الرعايات` — All roles | Wired to `/v2/documents`, `/v2/reconciliation/issues`, `/v2/facilities` |
| *(New)* `waitingLists` | قوائم الانتظار | **Deferred** (Phase E domain) | **Added (Honest Unavailable State)** | Primary #4 `قوائم الانتظار` — All roles | Honest unavailable state until Phase E |
| *(New)* `equipment` | الأجهزة والأعطال | **Deferred** (Phase E domain) | **Added (Honest Unavailable State)** | Primary #5 `الأجهزة والأعطال` — All roles | Honest unavailable state until Phase E |
| `reports` | مركز التقارير | **Core business** | **Consolidated** | Primary #6 `التقارير والمتابعة` → Tab `التقارير الرسمية` — All roles | Preserved `Reporting.tsx` + `ReportingStudio.tsx` |
| `queue` | المراجعة والاعتماد | **Core business** (governance workflow) | **Consolidated** | Primary #6 `التقارير والمتابعة` → Tab `المراجعة والاعتماد` — `admin`, `reviewer` | Preserved two-person approval workflow |
| `alerts` | التنبيهات | **Core business** (follow-up) | **Consolidated** | Primary #6 `التقارير والمتابعة` → Tab `النتائج والمتابعة` (alongside 4-category findings blueprint) — `staff` | Preserved `AlertsView` & acknowledgment persistence |
| `dataHub` | مركز البيانات المؤسسي | **Supporting** (institutional intake) | **Consolidated** | Supporting #1 `إدارة ومراجعة البيانات` → Tab `مركز البيانات والمطابقة` — `staff` | Preserved `InstitutionalDataHub.tsx` & `/v2/*` |
| `data` + `import` | إدارة البيانات / استيراد البيانات | **Supporting** (legacy `/v1` intake) | **Consolidated** | Supporting #1 `إدارة ومراجعة البيانات` → Tab `مجموعات البيانات والاستيراد` — `admin`, `analyst` | Preserved `ImportView.tsx` & `/v1/runs/import` |
| `quality` | جودة البيانات | **Supporting** (validation) | **Consolidated** | Supporting #1 `إدارة ومراجعة البيانات` → Tab `جودة البيانات` — `staff` | Preserved `QualityView.tsx` & `/v1/runs/{id}` |
| `copilot` | المساعد الذكي | **Supporting** (contextual assistant) | **Relocated to Contextual Header** | Top-bar contextual button `المساعد الذكي` accessible from any business page — All roles | Preserved `Copilot.tsx`, `EvidenceDrawer.tsx`, `/v1/copilot/*` |
| `admin` | الإدارة والحوكمة | **Administrative** | **Consolidated** | Supporting #2 `الإعدادات والصلاحيات` → Tab `المستخدمون والصلاحيات` — `admin` only | Preserved `Administration` & `/v1/governance/*` |
| `registry` | التحليلات والمؤشرات | **Administrative / Reference** | **Consolidated** | Supporting #2 `الإعدادات والصلاحيات` → Tab `دليل المؤشرات` — `admin` (also inspectable via provenance links) | Preserved `RegistryView` & `/v1/governance/registry` |
| `audit` | سجل التدقيق | **Administrative** | **Consolidated** | Supporting #2 `الإعدادات والصلاحيات` → Tab `سجل التدقيق` — `admin` only | Preserved `AuditView` & `/v1/governance/audit` |
| `agentControl` | مركز العمليات الذكية | **Developer-only / Technical Ops** | **Relocated out of normal navigation** | Supporting #2 `الإعدادات والصلاحيات` → Tab `التشخيص والقدرات الذكية` — `admin` only | Preserved `AgentControl.tsx` & facility grant UI; hidden from business users |
| `about` | عن المشروع | **Supporting** (metadata) | **Consolidated** | Supporting #2 `الإعدادات والصلاحيات` → Tab `عن المنصة` — `admin` (emblem & provenance notice always visible in chrome) | Preserved institutional attribution |

---

## 2. Navigation Complexity Reduction Summary

- **Before Checkpoint B2:** **21** individual views exposed across 5 sidebar groups (up to **19** sidebar buttons simultaneously for `admin`, **11** for `executive` including redundant `مركز القيادة` + `الرئيسية` + `تحليل السعة` + `جودة التغطية` + `دليل المنشآت` + `الذكاء الجغرافي` + `الموجز التنفيذي` + `التحليلات والمؤشرات` + `المساعد الذكي` + `مركز التقارير` + `عن المشروع`).
- **After Checkpoint B2:**
  - **`executive`:** **6** clean business sections only (`الرئيسية`, `الأنشطة الطبية`, `الرعايات`, `قوائم الانتظار`, `الأجهزة والأعطال`, `التقارير والمتابعة`) + contextual header Copilot & Presentation Mode.
  - **`analyst` / `reviewer`:** **6** business sections + **1** supporting section (`إدارة ومراجعة البيانات`) = **7** sidebar items.
  - **`admin`:** **6** business sections + **2** supporting sections (`إدارة ومراجعة البيانات`, `الإعدادات والصلاحيات`) = **8** sidebar items.

---

## 3. Backend Capabilities & Security Controls Disposition

| Backend Capability | Classification | Disposition |
| --- | --- | --- |
| Auth sessions, CSRF, RBAC (`auth.py`, `governance_api.py`) | **Core security** | **Preserved unchanged** |
| `/v1/runs`, `/v1/reports`, `/v1/command/*`, `/v1/studio/*` | **Core business (backward compatible)** | **Preserved unchanged** |
| `/v2/facilities`, `/v2/documents`, `/v2/batches`, `/v2/reconciliation/*`, `/v2/grants/*` | **Core institutional foundation** | **Preserved unchanged** |
| PostgreSQL + SQLite `RunStore` & `v1`–`v5` migrations (`db_adapter.py`, `postgres_store.py`, `storage.py`) | **Core persistence** | **Preserved unchanged** |
| Deterministic Copilot runtime & facility grants (`agent_runtime.py`, `copilot_api.py`) | **Supporting (contextual)** | **Preserved unchanged**; surfaced contextually |
| Static/print exports (`reporting.py`, `studio_export.py`) | **Core business** | **Preserved unchanged** |
