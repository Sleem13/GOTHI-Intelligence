# GOTHI Intelligence — Institutional Product Scope

**Checkpoint:** B2 — Product Refocusing & Executive Dashboard Redesign  
**Applies to:** General Organization for Teaching Hospitals and Institutes (GOTHI) — Technical Office, Data Analysis Team, Authorized Executive Leadership, and Authorized Hospital / Institute Personnel.  
**Data Policy [Confirmed Requirement]:** Synthetic data only in public source code, fixtures, CI, and screenshots; authorized real institutional processing requires separate governance sign-off and isolated institutional hosting.

---

## 1. Institutional Product Objective **[Confirmed Requirement]**

Transform monthly hospital and institute statistical submissions into **validated, evidence-grounded analytics, executive dashboards, actionable institutional findings, and official reports** (`.xlsx`, `.docx`, `.pdf`, `.pptx`).

GOTHI Intelligence is a **governed institutional healthcare intelligence platform** designed for the daily and monthly workflow of the Technical Office and Data Analysis Team — not an AI experimentation console, developer sandbox, or collection of disconnected technical modules.

### End-to-End Analyst & Executive Success Criteria

1. **Technical Office Analyst Workflow:**
   - Select a reporting period.
   - Import authorized monthly statistical workbooks (bounded, hardened intake with template recognition and cell-level provenance).
   - Review data-quality quarantine items and cross-source reconciliation conflicts (`REC-CC-01`).
   - Analyze deterministic, approval-aware domain indicators (starting with Critical Care).
   - Review evidence-linked positive and negative institutional findings and track hospital clarifications.
   - Generate official institutional reports and executive presentations from the exact same approved calculation snapshot.
2. **Executive Leadership Workflow:**
   - Understand institutional status immediately on the Executive Overview without navigating developer screens, technical run IDs, or AI agent controls.
   - Inspect current reporting period, submission completeness, active domain indicators, unavailable domains, significant findings, historical comparisons, and approved reports.
   - Drill down into verified facility evidence or switch cleanly into distraction-free Presentation Mode.

---

## 2. Product Boundaries & Scope Classification

### In Scope (Active Institutional Core)
- **Monthly Data Collection, Validation & Reconciliation** (`إدارة ومراجعة البيانات`): versioned source documents, dynamic database-backed facility/alias registry, hardened Excel intake, 9-state data semantics, row-grain double-count protection, and governed cross-source reconciliation (`REC-CC-01`).
- **Executive Overview** (`الرئيسية`): role-aware institutional summary answering the 8 core executive questions using strictly validated/approved data, plus clean drill-down into capacity, coverage, facility directory, and executive briefing.
- **Critical & Intermediate Care Intelligence** (`الرعايات` — **Priority 1 Domain**): Phase B validated intake & reconciliation readiness live now; full deterministic Critical Care KPI engine, Facility × Specialty occupancy matrix, and official reporting scheduled in Checkpoints C1–C3.
- **Reporting & Institutional Follow-up** (`التقارير والمتابعة`): unified workspace for Official Reports, Two-Person Review & Approval (`DRAFT → SUBMITTED → APPROVED`), 4-category institutional observations (`الملاحظات الهامة والعاجلة`, `الملاحظات المزمنة`, `الملاحظات الهامة وغير العاجلة`, `الإيجابيات`), operational alerts, and White & Gold Reporting Studio exports (`.xlsx`, `.pdf`, `.pptx`, `.svg`, `.png`, plus `.docx` blueprint).
- **Contextual Governed AI Copilot** (`المساعد الذكي`): optional read-only/confirmation-gated contextual assistant invoked from relevant business pages, never mandatory for statistical computation.
- **Administration & Permissions** (`الإعدادات والصلاحيات`): exposed strictly to `admin` role for account governance, facility grants, KPI registry governance, audit trail, and isolated system diagnostics.

### Honest Unavailable / Phased Domains (No Artificial Dashboards)
- **Medical Activity Intelligence** (`الأنشطة الطبية`): reusable domain dashboard shell ready in B2; full 28-section `الإحصاء الأم` extraction and 22-domain rollups scheduled in **Phase D**. Displays an explicit unavailable state rather than fabricated metrics.
- **Waiting Lists Intelligence** (`قوائم الانتظار`): scheduled in **Phase E** (`إحصائية قوائم الانتظار`, target achievement, wait bands). Displays an explicit unavailable state.
- **Equipment & Service Availability** (`الأجهزة والأعطال`): scheduled in **Phase E** (`الأعطال` registers, downtime, service availability, `T3` vault masking). Displays an explicit unavailable state.

### Explicitly Deferred / Relocated Out of Primary Navigation
- **Agent Control Center / Developer Diagnostics** (`مركز العمليات الذكية`): preserved intact on backend and frontend, relocated inside `الإعدادات والصلاحيات` (Admin-only sub-tab) so business analysts and executives are never required to visit agent-management screens.
- **Standalone Geographic Intelligence** (`الذكاء الجغرافي`): preserved intact as a secondary analytical lens inside `الرئيسية` → `تحليلات السعة والمنشآت`, removed from top-level sidebar navigation until institutional geospatial governance is prioritized.
- **Predictive / ML Forecasting & Unrequested AI Expansion**: deferred; deterministic statistics and human-approved reporting take strict precedence.
- **Unapproved Performance Thresholds & Fabricated Metrics**: strictly prohibited across all screens and exports.

---

## 3. Role-Scoped Access Summary **[Confirmed Requirement]**

| Role | Primary Business Sections (6) | Data Management & Reconciliation | Administration & Permissions | Contextual Copilot |
| --- | --- | --- | --- | --- |
| `executive` | Full read access to approved snapshots & honest unavailable states | **Hidden (Denied)** | **Hidden (Denied)** | Read-only scoped to approved reports |
| `analyst` | Full domain analysis + draft report creation | Full access (Data Hub, Import, Quality, REC-CC-01) | **Hidden (Denied)** | Scoped to authorized facility runs |
| `reviewer` | Full domain analysis + independent report review/approval | Read + Reconciliation review | **Hidden (Denied)** | Scoped to authorized runs & reports |
| `admin` | Full domain access | Full access | Full access (Users, KPI Registry, Audit, System Diagnostics) | Scoped to authorized runs & reports |

---

## 4. Checkpoint Delivery Sequence **[Confirmed Requirement]**

- **Checkpoint B1 (Complete — `821af10`):** Integrated PostgreSQL + Phase A baseline, `v5` institutional schema, Facility Registry & `facility_grants_v2`, hardened Excel intake, `REC-CC-01` reconciliation, and Institutional Data Hub.
- **Checkpoint B2 (Current — White & Gold Institutional Upgrade):** Feature audit & disposition matrix, simplified 6+2 business navigation + contextual Copilot, Premium White & Gold Institutional Design System (`#B89A50` / `#8C6B26` / `#FAF9F6` / `#FFFFFF` / `#25282D`), centralized official `الملاحظات` / `Observations` terminology standard, world-class analytical dashboard primitives, redesigned Executive Overview, Critical Care readiness workspace, White & Gold report export upgrades, and 4-viewport Chromium visual acceptance.
- **Checkpoint C1:** Complete Critical Care deterministic KPI engine (`v6` schema) and Critical Care Intelligence dashboard using verified synthetic fixtures.
- **Checkpoint C2:** Connect Executive Overview dynamically to approved Critical Care calculation snapshots and multi-period trend comparisons.
- **Checkpoint C3:** Complete universal cell-level evidence drill-down, 4-category findings & hospital clarification workflow, and snapshot-bound official reporting (`.xlsx`, `.docx`, `.pdf`, `.pptx`).
