# GOTHI Intelligence — Local Runtime Recovery Report

**Date:** 2026-12-10  
**Severity:** P0 — Outdated Local UI Displayed on Owner Launch  
**Status:** **VERIFIED PASS** (Live White & Gold interface + Build Identity + Windows Launcher verified on `http://127.0.0.1:8000` and `http://127.0.0.1:5173`)

---

## 1. Confirmed Forensic Root Cause

Direct inspection of all 9 local Git worktrees, primary repository state, frontend build artifacts, listening TCP ports (`8000`, `5173`, `4173`), and running OS processes established two compound causes:

1. **Outdated Branch & Build in Primary OneDrive Checkout (`C:\Users\RA\OneDrive\Documents\GitHub\GOTHI-Intelligence`):**
   - Checked out on `codex/readme-executive-guide` at commit `5300f952bb188e50c26f5be537d6f2d0a635e7ce` (branched from old `develop` `09d0310` on **December 6, 2026** — 22 commits behind integrated `origin/develop` `ac6979ade389278dcc530bdf657591eebdf4a4f7`).
   - That checkout does **not** contain `frontend/src/institutionalTheme.css`, `ExecutiveOverview.tsx`, `DomainWorkspaces.tsx`, or `CriticalCareDashboard.tsx`. Its `frontend/dist/index.html` dated from **2026-12-06 18:21:29**, and its `.venv` lacked `python-pptx==1.0.2`.
   - It retains an uncommitted 1-line local edit (`M README.md`) from another agent's work; per repository governance rules, that checkout and uncommitted change were **preserved untouched** (no reset, stash, or forced branch switch).
2. **Stale Vite Dev Process Serving the Old Checkout on Port `5173`:**
   - Process PID `11588` (`npm-cli.js run dev -- host`) spawned PID `7712` (`node C:\Users\RA\OneDrive\Documents\GitHub\GOTHI-Intelligence\frontend\node_modules\.bin\..\vite\bin\vite.js host`) listening on `[::1]:5173`.
   - No backend Uvicorn server was listening on port `8000`.
   - Local `develop` branch ref was also lagging at `09d0310` (22 commits behind `origin/develop` `ac6979a`).

---

## 2. Non-Destructive Resolution Executed

1. **Synchronized Local `develop` Ref Safely:** Fast-forwarded local `develop` ref (`09d0310..ac6979a`) to match `origin/develop` (`ac6979ade389278dcc530bdf657591eebdf4a4f7`) without modifying any checked-out working tree.
2. **Stopped Only Positively Identified Stale GOTHI Processes:** Stopped PIDs `7712` and `11588` (stale Dec 6 Vite server) and verified port `5173` was freed cleanly with zero impact on unrelated processes.
3. **Preserved All Uncommitted Work & Worktrees:** Left `C:\Users\RA\OneDrive\Documents\GitHub\GOTHI-Intelligence` (`codex/readme-executive-guide`, `M README.md`) and all prior Codex/Antigravity worktrees untouched.
4. **Implemented Reusable Windows Launcher (`START_GOTHI.bat` + `scripts/start_local.ps1`):**
   - Resolves repo root from its own location, prints active Git branch/commit, warns without discarding dirty changes, clears stale `node_modules/.vite` cache on commit changes, validates Python/Node/npm dependencies, detects port conflicts and stale GOTHI processes safely (refusing to kill unrelated processes), starts loopback Uvicorn (`127.0.0.1:8000`) and Vite (`127.0.0.1:5173` dev or `127.0.0.1:4173` preview), verifies `/health` and `/v1/version` through the frontend proxy, opens the verified URL, and handles clean Ctrl+C shutdown.
5. **Implemented Non-Sensitive Application Build Identity (`GET /v1/version` + `BuildIdentityPanel.tsx`):**
   - Dynamically resolves Git branch, commit SHA, build timestamp, frontend build ID, and backend runtime ID without hardcoding commits or leaking paths/secrets; flags frontend/backend commit mismatches immediately in `الإعدادات والصلاحيات → عن المنصة` (and subtly in the sidebar footer).

---

## 3. Verified Live Runtime Evidence

Executed directly via `scripts/start_local.ps1 -Mode dev -NoBrowser` against `C:\Users\RA\.gemini\antigravity\scratch\GOTHI-Intelligence-phase-c1` (`feature/critical-care-vertical-slice`):

- **Verified Workspace Path:** `C:\Users\RA\.gemini\antigravity\scratch\GOTHI-Intelligence-phase-c1`
- **Verified Endpoints:**
  - Backend: `http://127.0.0.1:8000` (`/health` HTTP `200`, `/v1/version` HTTP `200`, schema `v6`)
  - Frontend Dev: `http://127.0.0.1:5173` (verified proxy to `/v1/version`, Build Identity **`متوافق / Compatible`**)
- **Fresh Real-Browser Screenshots (`docs/demo/RUNTIME_RECOVERY/screenshots/`):**
  1. `01_LIVE_EXECUTIVE_OVERVIEW_AR.png` — `1920×1080` AR RTL White & Gold Executive Overview, authentic GOTHI emblem, white sidebar, 6-section business nav, official Observations terminology (`0` deprecated terms).
  2. `02_LIVE_PRESENTATION_MODE_AR.png` — `1440×900` AR RTL Executive Presentation Mode.
  3. `03_LIVE_EXECUTIVE_OVERVIEW_EN.png` — `1440×900` EN LTR Executive Overview.
  4. `04_LIVE_DATA_HUB_GDRIVE_AR.png` — `1440×900` AR RTL Institutional Data Hub (`رفع ملف محلي` + `استيراد من Google Drive`, honest `غير مهيأ` live Drive card + `محاكاة اصطناعية فقط` mock card + template recognition preflight).
  5. `05_LIVE_BUILD_IDENTITY_ADMIN_AR.png` — `1440×900` AR RTL Administration → About tab showing live **Build Identity & Compatibility** (`متوافق`, branch, commit SHA, frontend build ID, backend runtime ID).
- **Accessibility & Layout Checks:** `0px` horizontal overflow across all 5 live captures; `0` serious/critical WCAG 2.1 AA axe-core violations; `0` console/page errors.

---

## 4. Recommended Owner Action for OneDrive Primary Checkout

To switch `C:\Users\RA\OneDrive\Documents\GitHub\GOTHI-Intelligence` to the latest `develop` (`ac6979a`) when ready, first review or commit the 1-line edit in `README.md` on `codex/readme-executive-guide`, then checkout `develop` and double-click `START_GOTHI.bat` (or double-click `START_GOTHI.bat` directly from `C:\Users\RA\.gemini\antigravity\scratch\GOTHI-Intelligence-phase-c1` for the Phase C1 Critical Care + Google Drive Data Hub build).
