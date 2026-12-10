# GOTHI Intelligence — UI/UX Validation Report (Phase 4)

**Date:** 2026-12-07
**Branch:** `feature/institutional-production-readiness`
**Validation Scope:** Real-browser headless Chrome (Playwright + `axe-core` WCAG 2.0/2.1 AA) across Arabic RTL and English LTR on synthetic Exercise A data (`480` bed-days, `343` occupied, `71.46%` weighted occupancy, `100%` completeness).

---

## 1. Persona-Based Evaluation

> Note: These are evaluation personas used to review usability and governance fit, not confirmed institutional RBAC assignments.

| Evaluation Persona | Key Workflows Validated | Observed Strengths | Defects Found & Fixed in Phase 4 |
| --- | --- | --- | --- |
| **Executive Leadership** | Command Center (`ar` / `en`), KPI cards + sparkline, Decision-Support Findings, Executive Briefing, Approved Report view | Clear top-level KPI hierarchy (`71.46%`, `100%`, `343`, `480`), explicit synthetic data banner, one-click evidence drawer, printable briefing | Fixed oversized `.icon` in `.sidebar-footer` and `.quick-questions`; fixed WCAG 2.5.3 `label-content-name-mismatch` on language toggle and facility directory cards |
| **Technical Office** | Multi-Facility Daily Occupancy Trend, Facility Performance Scorecard, Facility × Day Matrix, Capacity Simulation | Interactive series toggling, day crosshair readout, accessible data-table toggle, strict 100%-complete ranking rule | Fixed `.perf-cell-mid` contrast ratio (`#3c8c89` → `#0c6e71`, >4.5:1 AA); aligned visible cell text (`pct`) with `aria-label` |
| **Hospital Management** | Facility Directory, Facility 360 Profile, Peer Facility Comparison, Offline Egypt Map (`Geography.tsx`) | Keyboard-accessible map pins, region filter, instant drill-down from scorecard/matrix/map to Facility 360 | Localized `Geography.tsx` (`name_en`, controls, aria-labels, region filter) so English LTR matches Arabic RTL |
| **Data Analysis Team** | Synthetic CSV/XLSX Import (`ImportView.tsx`), Quality Evidence (`QualityView.tsx`), KPI Registry (`Governance.tsx`), Legacy Dashboard (`Dashboard.tsx`) | Explicit 5-step intake flow, mandatory preview before save, quarantine distinction (`missing` vs `invalid` vs `zero_capacity`) | Completed `useLocale()` localization across `Dashboard.tsx`, `ImportView.tsx`, `QualityView.tsx`, `Governance.tsx`, `ui.tsx`, and `ReportCharts.tsx` |
| **Reporting & Governance Users** | Report Center & Review Queue (`Reporting.tsx`), Two-Person Approval, Executive Reporting Studio (`ReportingStudio.tsx`), Agent Control (`AgentControl.tsx`) | Immutable snapshot evidence, SHA-256 provenance, bilingual Excel/PDF/PPTX/SVG/PNG studio with language persistence | Added Export Language (`Arabic RTL` / `English LTR`) selector, Performance Scorecard & Geographic Overview sections, and localized `Reporting.tsx` & `AgentControl.tsx` |

---

## 2. Multi-Viewport & Accessibility Validation Results

Executed via `scripts/rehearse_ui.py --next-generation`, `scripts/rehearse_studio.py`, and `scripts/rehearse_acceptance.py` against the production Vite build served on loopback with a disposable FastAPI + SQLite backend:

| Harness | Viewports Tested | Accessibility (`axe-core`) | Horizontal Overflow | Result |
| --- | --- | --- | --- | --- |
| `rehearse_ui.py --next-generation` | 6 viewports (desktop 1440×900, 1280×800, 1024×768, 768×1024, 390×844 mobile, print media) | 37 scans — **0 violations** | 0 px | **PASS** |
| `rehearse_studio.py` | Desktop + mobile width | Automated accessibility passed | 0 px | **PASS** |
| `rehearse_acceptance.py` (AR RTL + EN LTR) | `1920×1080`, `1440×900`, `1366×768`, `768×1024` (tablet) across 16 screen states | 16 WCAG 2.0/2.1 AA scans — **0 violations** (0 serious/critical) | **0 px** across all 16 captures | **PASS** |

> Note on console logs: `browser_acceptance_report.json` recorded 1 expected `401 (Unauthorized)` network response on initial unauthenticated `GET /v1/session` before login (normal session-gate bootstrap behavior) and **0 uncaught page errors**.

---

## 3. Real Defects Caught by Visual & Browser Inspection and Remediated

1. **WCAG 2.5.3 Label-in-Name Mismatch & Selector Collision on `.lang-toggle`:** Initial `aria-label="التبديل إلى اللغة الإنجليزية"` mismatched visible text `EN` and collided with Copilot's `اللغة` select label. Fixed by using matching visible text (`English` / `العربية`) with `title` tooltip.
2. **WCAG 2.1 AA Color Contrast on `.perf-cell-mid`:** `#3c8c89` with white text fell slightly below 4.5:1. Darkened to `#0c6e71` and lightened `.perf-cell-high` gold text to `#f3d794`.
3. **WCAG 2.5.3 Label-in-Name Mismatch on `.perf-cell` & `.cmd-directory button`:** Aligned heatmap cell visible text (`pct`) with its `aria-label` and removed conflicting `aria-label` overrides on directory buttons.
4. **Unsized SVG Icons in `.sidebar-footer` and `.quick-questions`:** Visual inspection of `04_command_en_1440x900.png` and `08_studio_en.png` revealed unstyled `.icon` SVGs expanding to container width. Added a base `.icon { width: 1.1rem; height: 1.1rem; flex: none; }` rule in `command.css` and verified visually in recaptured screenshots.
5. **Arabic PNG Bracket Mirroring (`)%(`):** Visual inspection of `GOTHI_Executive_Infographic_AR.png` caught unmirrored parentheses in `arabic_shape.py`. Added paired bracket mirroring (`()[]{}`) and visually verified `الإشغال المرجح حسب المنشأة (%)`.
6. **Loopback Proxy Resilience in Rehearsal Scripts:** Local sandbox `http_proxy` intercepted `127.0.0.1` readiness checks in `rehearse_ui.py`; updated `serve()` to use `ProxyHandler({})` and retry transient Windows socket resets (`OSError`).

---

## 4. Visual Evidence Inventory

All screenshots were captured from the live built application on loopback in headless Chrome (`docs/demo/ACCEPTANCE/screenshots/`):

- Login Gate: `01_login_ar.png` (AR RTL), `02_login_en.png` (EN LTR)
- Command Center + Executive Performance Analytics (AR RTL): `03_command_ar_1920x1080.png`, `03_command_ar_1440x900.png`, `03_command_ar_1366x768.png`, `03_command_ar_tablet-768x1024.png`
- Command Center + Executive Performance Analytics (EN LTR): `04_command_en_1920x1080.png`, `04_command_en_1440x900.png`, `04_command_en_1366x768.png`, `04_command_en_tablet-768x1024.png`
- Secondary & Studio Views (EN LTR): `05_capacity_en.png`, `06_geography_en.png`, `07_executive_report_en.png`, `08_studio_en.png`, `09_dashboard_en.png`, `10_registry_en.png`
- Official Rehearsal Galleries: `docs/demo/ACCEPTANCE/rehearse_ui/` and `docs/demo/ACCEPTANCE/rehearse_studio/`
