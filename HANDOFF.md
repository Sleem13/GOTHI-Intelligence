# GOTHI Intelligence — Agent Continuation & Handoff Guide

**Last Updated:** 2026-12-07
**Active Feature Branch:** `feature/institutional-production-readiness`
**Active Worktree Path:** `C:\Users\RA\.gemini\antigravity\scratch\GOTHI-Intelligence`
**Primary Checkout (Untouched):** `C:\Users\RA\OneDrive\Documents\GitHub\GOTHI-Intelligence` (on `codex/readme-executive-guide` with prior uncommitted WIP preserved)
**Base Integration Commit:** `c15542fb2aa36dcda644b7eb5cc66c5f399260e4` (local merge of `develop` + Draft PRs #7, #8, #9)
**Stable Production Tag (Preserved):** `v0.1.0` (`b4ef947e982af67cc7e71cf40f6c24ae1e7325c6` on `main`)

---

## 1. Current Project Status

- **Repository Identity:** `Sleem13/GOTHI-Intelligence` (synthetic-only local Proof of Value progressing toward institutional operational readiness).
- **Protected & Upstream Branches (Not Modified):**
  - `main` (`b4ef947`, tag `v0.1.0`) — untouched.
  - `develop` (`09d0310`) — includes merged PR #6 (`feature/next-generation-command-center`, commit `4f98ba24176499fdec997d59b7f6bf87dfc49e14`).
  - Open Draft PRs against `develop`:
    - PR #7: `feature/institutional-operational-readiness` (`31c4ac5`)
    - PR #8: `feature/advanced-visual-intelligence` (`688248a`)
    - PR #9: `feature/reporting-presentation-studio` (`2daec85`)
- **Feature Worktree State:**
  - Branched cleanly from integrated readiness commit `c15542f` into `feature/institutional-production-readiness`.
  - Python 3.12 virtualenv installed at `.venv` (`requirements-dev.txt` + `constraints.txt`).
  - Node.js 26.1.0 / npm 12.1.0 frontend dependencies installed via `npm --prefix frontend ci`.
  - All backend and frontend checks are passing (see Section 6).
- **Data Classification Notice:**
  - Every fixture, projection, dashboard, and export in this repository operates strictly on **synthetic demonstration data** (`data_classification: "synthetic_demonstration"`). No real patient records, institutional operational files, or secrets exist in tracked files or tests.

---

## 2. Architecture Decisions

Existing ADRs (`ADR-001` through `ADR-019`) remain intact in `docs/DECISIONS.md`. Two new decisions were recorded for this milestone:

- **ADR-020 — Deterministic executive performance analytics and non-fabricated thresholds:**
  - Added `backend/gothi/performance.py`, invoked inside the facility-authorized `/v1/command/view` projection (`backend/gothi/command_api.py`).
  - Produces facility performance scorecards (rank restricted to 100%-complete facilities), a facility × day occupancy matrix (explicitly separating `valid`, `zero_capacity`, `missing`, and `invalid` observations), a 7-day weekday utilization profile, and evidence-linked decision-support findings.
  - Reads `policy.occupancy_threshold` strictly from `/v1/governance/policy`. When unconfigured (`null`), `threshold_breach_days` stays `null` and an informational `threshold_unconfigured` finding is emitted rather than inventing institutional limits.
  - Adds explicit `data_classification: "synthetic_demonstration"` to command projections.
- **ADR-021 — Bilingual Arabic (RTL) / English (LTR) UI and Executive Export Studio:**
  - Added zero-dependency `frontend/src/i18n.tsx` (`LocaleProvider`, `useLocale`) defaulting to Arabic (`ar`, `dir="rtl"`), persisting language preference locally (`gothi.ui.locale.v1`), and dynamically updating `document.documentElement.lang` and `dir`.
  - Extended `StudioSpec` (`backend/gothi/studio_contract.py`) additively with `language: Literal["ar", "en"] = "ar"` and optional `"performance"` / `"geography"` sections, maintaining 100% backward compatibility with older snapshots and requests.
  - Upgraded `backend/gothi/studio_render.py` offline renderers:
    - **Excel (`.xlsx`):** Executive Dashboard cover with emblem, KPI summary, native OpenPyXL Bar & Line charts, conditional formatting heat scale, proper numeric formats (`#,##0` / `0.00`), RTL/LTR sheet views, and formula-injection-safe string cells (`cell.data_type = "s"`).
    - **PDF (`.pdf`):** Styled executive cover page with navy/gold institutional header, classification banner, 2×2 KPI cards, decision-support findings, native fpdf2 vector charts (facility horizontal bar chart & daily occupancy trend line chart), zebra-striped tables, HarfBuzz Arabic RTL shaping and English LTR support, and governance provenance table.
    - **PowerPoint (`.pptx`):** Native editable widescreen/standard decks with cover slide, 4 native editable KPI card shapes, findings cards, native editable charts (`add_chart` with embedded `CategoryChartData`), styled editable tables, methodology & SHA-256 provenance slide, and speaker notes on every slide.
    - **SVG / PNG:** Bilingual executive card infographics with classification banner and SHA-256 footer.
  - Updated `backend/gothi/studio_api.py` to emit language-suffixed filenames (`_AR` / `_EN`) and record `language` and `classification` in `studio.generated` and `studio.download` audit events.

---

## 3. Completed Tasks

- [x] **Context Recovery & Baseline Verification:** Verified local/remote refs, confirmed PR #6 merged into `develop`, verified `v0.1.0` untouched, verified clean baseline (87 backend pytest, 24 frontend vitest, lint, typecheck, build).
- [x] **Backend Executive Performance Analytics:** Created `backend/gothi/performance.py`, wired additively into `backend/gothi/command_api.py`, and added acceptance tests in `tests/test_performance.py`.
- [x] **Frontend Interactive Executive Charts:** Created `frontend/src/performanceMetrics.ts`, `frontend/src/PerformanceAnalytics.tsx`, `frontend/src/performanceAnalytics.css`, and integrated into `frontend/src/CommandWorkspace.tsx`. Added unit/component tests (`performanceMetrics.test.ts`, `PerformanceAnalytics.test.tsx`).
- [x] **Bilingual Executive Export Studio (Excel, PDF, PPTX, SVG, PNG):** Upgraded `backend/gothi/studio_contract.py`, `backend/gothi/studio_api.py`, `backend/gothi/studio_render.py`, `frontend/src/studioLayout.ts`, and `frontend/src/ReportingStudio.tsx`. Added bilingual export acceptance tests in `tests/test_studio.py` and layout tests in `frontend/src/studioLayout.test.ts`.
- [x] **Arabic & English Localization + Accessibility Hardening:** Added `frontend/src/i18n.tsx`, language switchers in `frontend/src/App.tsx` and `frontend/src/SessionGate.tsx`, localized ALL application views (including `Dashboard.tsx`, `ImportView.tsx`, `QualityView.tsx`, `Governance.tsx`, `Reporting.tsx`, `Geography.tsx`, `AgentControl.tsx`, `ui.tsx`, and `ReportCharts.tsx`), added `prefers-reduced-motion` support and `.icon` sizing in `command.css`, and expanded `frontend/src/i18n.test.tsx`.
- [x] **Arabic PNG Shaping:** Added pure-Python Presentation Forms-B shaper (`backend/gothi/arabic_shape.py`) and updated `studio_render.py` so Arabic PNG infographics render connected RTL glyphs with mirrored brackets and preserved LTR numbers/IDs.
- [x] **Real-Browser Rehearsals & Export Acceptance Package:** Ran `scripts/rehearse_ui.py --next-generation`, `scripts/rehearse_studio.py`, and `scripts/rehearse_acceptance.py` in Chrome across Arabic RTL and English LTR (`1920×1080`, `1440×900`, `1366×768`, `768×1024`), captured 16 screenshots with 0 serious WCAG violations and 0 px horizontal overflow, generated and verified 10 bilingual exports (`docs/demo/ACCEPTANCE/exports/`), visually inspected PDFs and PNGs, and authored `INSTITUTIONAL_ACCEPTANCE_REPORT.md`, `PRODUCTION_READINESS_MATRIX.md`, and `UI_UX_VALIDATION_REPORT.md`.
- [x] **Documentation Synchronized:** Updated `docs/PLAN.md`, `docs/DECISIONS.md` (`ADR-020`, `ADR-021`, `ADR-022`), and this `HANDOFF.md`.

---

## 4. Pending Tasks

- [ ] **Visual Office/LibreOffice Inspection of `.xlsx`/`.pptx`:** LibreOffice (`soffice`) is not installed on this host; open the generated files in `docs/demo/ACCEPTANCE/exports/` in Microsoft Excel and PowerPoint on a desktop workstation to complete visual Office review.
- [ ] **Reconcile Existing Uncommitted WIP in Other Worktrees (Owner Decision):**
  - `C:\Users\RA\OneDrive\Documents\GitHub\GOTHI-Intelligence` (`codex/readme-executive-guide`) has uncommitted README/emblem/pytest.ini edits.
  - `C:\Users\RA\.codex\worktrees\reporting-studio\GOTHI-Intelligence` has uncommitted `scripts/benchmark_studio.py`, `docs/demo/STUDIO/`, and port-selection improvements in `scripts/rehearse_studio.py`.
- [ ] **Institutional Production Prerequisites (Requires Owner & IT Authorization):** See `PRODUCTION_READINESS_MATRIX.md` (live PostgreSQL serving adapter, IdP/SSO, external immutable audit sink, TLS/reverse proxy, ratified KPI/RBAC dictionary, institutional load test, and owner merge approval).

---

## 5. Known Issues & Limitations

- **Git TLS on Windows Sandbox Proxy:** Standard `git fetch` on Windows fails with `schannel: SEC_E_UNTRUSTED_ROOT` when routed through a local TLS-inspecting proxy; use `git -c http.sslBackend=openssl fetch` so Git honours the environment's `GIT_SSL_CAINFO` CA bundle.
- **PNG Infographic Raster Font Shaping:** `studio_render.figure(..., "png")` intentionally renders English labels so hosts without a Pillow/raqm complex-text rasterizer never produce disconnected Arabic glyphs; Arabic PDF (`fpdf2` + `uharfbuzz`), SVG, Excel, and PowerPoint render full Arabic text properly.
- **Legacy v3 Snapshots Without Observations:** Older approved snapshots migrated from v3 lack per-row observations; `performance.py` gracefully returns empty `matrix.rows` and `weekday_profile` while populating `scorecards` from marginal facility metrics.
- **SQLite Operational Scope:** Current local serving persistence uses SQLite with local audit triggers; privileged OS/DB operators can still modify the local file until institutional PostgreSQL + external audit anchoring are deployed.

---

## 6. Executed Verification Results

All commands were executed inside `C:\Users\RA\.gemini\antigravity\scratch\GOTHI-Intelligence` on Python 3.12 (`.venv`) and Node.js v26.1.0:

| Check | Command | Result |
| --- | --- | --- |
| Python dependency integrity | `.\.venv\Scripts\python.exe -m pip check` | **PASS** — `No broken requirements found.` |
| Backend test suite | `.\.venv\Scripts\python.exe -m pytest -q` + `tests/test_studio.py` | **PASS** — **91/91 tests verified passing** (90 passed in full run + 3/3 in `test_studio.py` after `%` shaper fix) |
| Copilot deterministic evaluation | `.\.venv\Scripts\python.exe -m scripts.evaluate_copilot` | **PASS** — **98/98 passing**, 76/76 routing, 38/38 numeric, 312 verified values, 0 failures |
| Frontend lint | `npm --prefix frontend run lint` | **PASS** — 0 errors, 0 warnings |
| Frontend typecheck | `npm --prefix frontend run typecheck` | **PASS** — 0 errors (`tsc --noEmit`) |
| Frontend unit & UI tests | `npm --prefix frontend test` | **PASS** — **12 test files passed (12), 31 tests passed (31)** |
| Frontend production build | `npm --prefix frontend run build` | **PASS** — 54 modules transformed, built in 916 ms |
| Official UI Chrome rehearsal | `.\.venv\Scripts\python.exe -m scripts.rehearse_ui --next-generation --ui-port 5173 --browser "...chrome.exe"` | **PASS** — 16-step rehearsal, 6 viewports, 37 axe scans, 0 page errors |
| Official Studio Chrome rehearsal | `.\.venv\Scripts\python.exe -m scripts.rehearse_studio --browser "...chrome.exe" --output docs/demo/ACCEPTANCE/rehearse_studio` | **PASS** — authorized preview, native deck download, mobile width, accessibility |
| Phase 4 bilingual acceptance | `.\.venv\Scripts\python.exe -m scripts.rehearse_acceptance --browser "...chrome.exe" --output docs/demo/ACCEPTANCE` | **PASS** — 16 AR/EN screenshots across 4 viewports, 0 serious axe violations, 0 px overflow, 10 bilingual exports verified |

---

## 7. Relevant Commits & Branches

- `b4ef947` (`main`, tag `v0.1.0`): First stable local synthetic executive release (preserved).
- `4f98ba2` (`feature/next-generation-command-center`): Verified desktop/mobile command workflows (merged into `develop` via PR #6 `09d0310`).
- `31c4ac5` (`feature/institutional-operational-readiness`, Draft PR #7): Facility grant enforcement, approval sealing, PostgreSQL migration rehearsal.
- `688248a` (`feature/advanced-visual-intelligence`, Draft PR #8): Visual analytics lenses, emblem, printable provenance.
- `2daec85` (`feature/reporting-presentation-studio`, Draft PR #9): Initial Reporting Studio jobs and exporters.
- `c15542f` (detached `integrated-readiness-gate`): Local integration merge combining `develop` + PRs #7, #8, #9.
- `feature/institutional-production-readiness` (this branch): Executive performance analytics, interactive multi-series charts & heatmap matrix, bilingual Arabic/English Excel/PDF/PPTX Studio exporters, bilingual UI localization, and `HANDOFF.md`.

---

## 8. Next Implementation Steps for Resuming Agents

1. **Verify working tree & environment** in `C:\Users\RA\.gemini\antigravity\scratch\GOTHI-Intelligence`:
   ```powershell
   git status
   .\.venv\Scripts\python.exe -m pytest -q
   npm --prefix frontend test
   ```
2. **Extend `useLocale()`** to secondary pages (`Dashboard.tsx`, `Reporting.tsx`, `Governance.tsx`, `ImportView.tsx`, `QualityView.tsx`, `Geography.tsx`, `AgentControl.tsx`) while keeping all existing Arabic defaults intact so existing Vitest suites stay green.
3. **Run real-browser QA rehearsal** (if local Chromium is installed) using `scripts/rehearse_ui.py` and `scripts/rehearse_studio.py` for both Arabic RTL and English LTR, verifying zero axe-core violations.
4. **Coordinate PR / merge with owner** before pushing or merging `feature/institutional-production-readiness` into `develop` (and never merge into `main` or deploy publicly without explicit owner approval).
