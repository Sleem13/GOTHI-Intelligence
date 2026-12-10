# Institutional UI & Workspace Workflow Specification

**Phase:** B2 — Product Refocusing & Simplified Information Architecture (superseding Phase A 10-item sidebar with the refined 6 + 2 + Contextual Copilot architecture)  
**Design Continuity [Confirmed Requirement]:** Built on the existing bilingual Arabic (RTL) / English (LTR) React + TypeScript + Vite application (`frontend/src/i18n.tsx`, `terminology.ts`, `institutionalTheme.css`, `InstitutionalPrimitives.tsx`, `CommandWorkspace.tsx`, `ReportingStudio.tsx`, `InstitutionalDataHub.tsx`, `Copilot.tsx`, `Governance.tsx`) using the GOTHI Premium White & Gold Institutional Design System (`#FFFFFF` crisp surfaces, `#FAF9F6` warm ivory canvas, `#B89A50`/`#8C6B26`/`#6D5117` calibrated gold accents, `#25282D` charcoal ink, bundled local `IBM Plex Sans Arabic`, zero external CDNs, WCAG 2.1 AA accessibility, `prefers-reduced-motion`).

---

## 1. Simplified Information Architecture (6 Business + 2 Supporting + Contextual Copilot) **[Confirmed Requirement]**

To eliminate technical sprawl and serve the actual Technical Office and Executive workflow, top-level navigation is consolidated into **six primary business sections**, **two role-gated supporting workspaces**, and a **contextual Copilot**:

### Primary Business Sections (`مساحات العمل` / `Workspaces`)

| # | Navigation Section (AR / EN) | Purpose & Sub-Tabs | Roles | Current Phase Status |
| --- | --- | --- | --- | --- |
| 1 | **`الرئيسية` / `Executive Overview`** | Default landing workspace. Sub-tabs: (a) `نظرة تنفيذية` answering all 8 executive questions + approved Studio launcher; (b) `اللقطة التنفيذية` (approved report snapshot or active run overview); (c) `تحليلات السعة والمنشآت` (`CommandWorkspace`: capacity simulation, coverage quality, facility directory, briefing, secondary geographic lens). | All roles | **Live (B2)** → Expanded in C2 |
| 2 | **`الأنشطة الطبية` / `Medical Activity`** | Reusable domain dashboard architecture for Outpatient, Emergency, Inpatient, Surgery, Radiology, Laboratories, Dialysis, Endoscopy, and Neonatal activity. | All roles | **Blueprint + Honest Unavailable State (B2)** → Live in Phase D |
| 3 | **`الرعايات` / `Critical Care`** | **Priority #1 Domain.** Intensive & intermediate care filters, live Phase B `/v2` source intake & `REC-CC-01` reconciliation readiness cards, clinical-context mortality notice, and structured C1 deterministic KPI blueprint. | All roles (raw `/v2` queues staff-only) | **Phase B Readiness Live (B2)** → Full KPI Engine in Checkpoint C1 |
| 4 | **`قوائم الانتظار` / `Waiting Lists`** | Waiting-list completion, specialty demand, and target achievement tracking (`إحصائية قوائم الانتظار`). | All roles | **Honest Unavailable State (B2)** → Live in Phase E |
| 5 | **`الأجهزة والأعطال` / `Equipment Intelligence`** | Medical equipment faults (`الأعطال`), downtime analysis, and service availability with `T3` serial/cost masking. | All roles | **Honest Unavailable State (B2)** → Live in Phase E |
| 6 | **`التقارير والمتابعة` / `Reporting & Follow-up`** | Consolidated workspace with sub-tabs: (a) `التقارير الرسمية` (Reporting + Studio `.xlsx`/`.docx`/`.pdf`/`.pptx`); (b) `المراجعة والاعتماد` (`admin`/`reviewer`); (c) `النتائج والمتابعة` (4-category institutional findings board + operational alerts). | All roles (queue/alerts role-gated) | **Live Reports/Queue/Alerts + C3 Findings Blueprint (B2)** → Full Findings CRUD in C3 |

### Supporting Workspaces (`إدارة العمل` / `Operations & Governance` — Role-Gated)

| # | Navigation Section (AR / EN) | Consolidated Sub-Tabs | Roles | Current Phase Status |
| --- | --- | --- | --- | --- |
| 7 | **`إدارة ومراجعة البيانات` / `Data Management & Reconciliation`** | (a) `مركز البيانات والمطابقة` (Phase B Institutional Data Hub: source registration, Excel preflight, facility alias mapping, quarantined rows, `REC-CC-01` queue, cell provenance); (b) `مجموعات البيانات والاستيراد` (`/v1` saved datasets + CSV/XLSX import); (c) `جودة البيانات` (`QualityView`). | `admin`, `analyst`, `reviewer` (**Hidden from `executive`**) | **Live (Phase B1 + B2)** |
| 8 | **`الإعدادات والصلاحيات` / `Administration & Permissions`** | (a) `المستخدمون والصلاحيات` (`Administration`); (b) `دليل المؤشرات` (`RegistryView`); (c) `سجل التدقيق` (`AuditView`); (d) `التشخيص والقدرات الذكية` (`AgentControl` — developer/ops diagnostics moved out of normal navigation); (e) `عن المنصة` (`About`). | `admin` only (**Hidden from non-admins**) | **Live (B2)** |

### Contextual Top-Bar & Sidebar Controls

- **Global Workspace Search (`بحث في المساحات…` / `Search workspaces…`):** Filters and navigates directly to any role-authorized business section or analytical sub-view.
- **Contextual Copilot (`المساعد الذكي` in top bar + `المساعد التحليلي / GOTHI Copilot` card at sidebar footer):** Accessible from any business page; opens the governed Copilot workspace pre-seeded with the active workspace context and provides a clear button to return to the previous business section.
- **`وضع العرض` / `Presentation Layout`:** Toggles clean executive presentation layout (`data-presentation="true"`) hiding the sidebar and emphasizing executive hierarchy for leadership reviews.
- **`English` / `العربية`:** Instant bidirectional RTL ↔ LTR toggle.
- **Role-Scoped Profile Menu:** Displays username, Arabic/English role title, and `خروج` / `Sign out`.

---

## 2. Mandatory UX, RTL & Provenance Interaction Rules **[Confirmed Requirement]**

1. **Universal Provenance Inspection:** Clicking any KPI provenance chip, evidence button, or reconciliation cell opens provenance metadata (source document version, SHA-256 prefix, sheet name, cell coordinate, raw text, and approval status).
2. **Explicit Semantic Rendering (Never Ambiguous Blank/Zero):**
   - `reported_zero` → `0` or `0.00%`
   - `zero_denominator` → `—` with explicit label `"غير محدد (المقام = 0) / Undefined (zero denominator)"`
   - `not_applicable` → `غير متوفر / N/A` muted chip
   - `inactive_capacity` → `غير مفعل / Inactive` amber badge
   - `missing` → `بيانات ناقصة / Missing` alert badge
   - Unimplemented domains → Explicit `DomainUnavailablePanel` (never zero-filled fake charts)
3. **Clinical Context Guardrail Banner:** Every Critical Care view displaying or referencing mortality metrics renders a persistent bilingual clinical-context notice.
4. **Authorization Isolation:** Both client navigation and backend FastAPI endpoints enforce strict role boundaries (`executive` cannot access `/v1/runs`, `/v2/batches`, `/v2/reconciliation/issues`, or `/v1/governance/users`; non-admins cannot access `الإعدادات والصلاحيات` or `AgentControl`).
5. **Visual Acceptance Requirements:** Verified in real Chromium across `1920×1080`, `1440×900`, `1366×768`, and `768×1024` (tablet) in both Arabic RTL and English LTR with `0 px` horizontal overflow and `0` serious/critical WCAG 2.1 AA violations.
