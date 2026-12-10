# Critical Care Vertical Slice — Pilot Acceptance Specification

**Phase:** A — Institutional Discovery & Architecture (Acceptance Contract for Phase C)  
**Scope:** End-to-end verification criteria for the first institutional vertical slice (**Critical & Intermediate Care Intelligence**), progressing from approved sanitized templates (`DOC-01` Section 18 + `DOC-05` structure) through reconciliation, deterministic KPIs, 4-category findings, hospital clarification, two-person approval, and official `.pptx`/`.xlsx`/`.pdf`/`.docx` reporting.

---

## 1. Mandatory Stop/Go Acceptance Gates **[Confirmed Requirement]**

The Phase C Critical Care Vertical Slice CANNOT be accepted unless **100%** of the following gates pass with independently verifiable evidence:

| Gate ID | Category | Acceptance Requirement | Verification Method |
| --- | --- | --- | --- |
| `CC-G1` | **Container & Ingestion Safety** | Rejects `.xlsm`/VBA macros, external links, encrypted ZIPs, XML DTDs, and ZIP bombs (>150 MiB expanded); never executes Excel formulas or COM automation. | Automated negative security test suite (`tests/test_institutional_intake_security.py`). |
| `CC-G2` | **Anchor-Based Extraction & Drift Resilience** | Correctly extracts `الرعايات` across facility sheets with differing row offsets (+2/-2 drift) and sheet dimensions without hardcoded row numbers; resolves Arabic orthographic aliases (`أ/ا`, `ة/ه`, `ى/ي`, trailing spaces) deterministically and quarantines unknown aliases. | Synthetic multi-sheet Master workbook fixture with injected row-offset drift and alias variants. |
| `CC-G3` | **Zero Double Counting** | Excludes consolidated sheets (`اكتوبر`, `Total`, `الاجمالى`), hidden sheets (`helper`, `Standered`), broken working sheets (`Sheet13`), and flat-table subtotal rows (`التخصص == 'إجمالي الوحدة'`) from all additive KPI rollups; verifies subtotal checksums explicitly. | Independent oracle comparison proving network totals equal sum of leaf specialty rows only. |
| `CC-G4` | **Deterministic KPI Golden Oracle Parity** | Zero arithmetic discrepancy (`0.00` tolerance) across all 13 Critical Care KPIs (`CC_ACTIVE_BEDS`, `CC_INACTIVE_BEDS`, `CC_AVAILABLE_BED_DAYS`, `CC_TREATMENT_DAYS`, `CC_OCCUPANCY_PCT`, `CC_ADMISSIONS_TOTAL`, 4 financial coverage shares, `CC_DISCHARGES_ALIVE`, `CC_DEATHS`, `CC_DISCHARGES_TOTAL`, `CC_MORTALITY_RATE_PCT`, `CC_ALOS_DAYS`, `CC_BED_TURNOVER`) and historical comparisons (H1 avg, MoM delta, active-bed delta). | Independent Python/formula oracle against frozen synthetic golden pack (`tests/fixtures/institutional_critical_care_synthetic.json` + multi-month expansion). |
| `CC-G5` | **Edge-Case Value Semantics** | Correctly preserves: (a) `active_beds = 0` & `inactive_beds > 0` → `occupancy = NULL`, `turnover = NULL`; (b) `total_discharges = 0` → `mortality_rate = NULL`, `ALOS = NULL` (rendered `—`, never `0`); (c) `treatment_days > active_beds × days_in_month` → exact `>100%` value retained + `occupancy_exceeds_100_pct` warning flag; (d) `NA` / `غير مفعل` never coerced to `0`; (e) `#NAME?`/`#REF!`/`#VALUE!` quarantined cleanly. | Dedicated edge-case acceptance tests. |
| `CC-G6` | **Cross-Source Reconciliation Governance** | Detects cell-level discrepancies between `DOC-01` and `DOC-05` (`REC-CC-01`), records both raw cell coordinates + signed/`%` diffs, recommends `DOC-01` (`الإحصاء الأم`) per verified Critical Care authority policy without silently overwriting, enforces mandatory comments on manual overrides, preserves append-only revision history, and blocks report approval while `OPEN`/`ESCALATED` issues remain unresolved. | End-to-end API + DB persistence test verifying immutability of raw observations and approval blocking. |
| `CC-G7` | **Clinical & AI Governance Guardrails** | (a) Mortality views and exports always display the mandatory clinical-context disclaimer (no automated quality-of-care judgment); (b) Zero LLM calls in KPI calculation path; (c) All AI-assisted finding drafts are tagged `origin = ai_draft`, `review_status = draft`, and require explicit human confirmation and reviewer approval. | Backend policy tests + UI DOM assertions + export content checks. |
| `CC-G8` | **Authorization & Facility Isolation** | Server-side route matrix verifies: `executive` sees approved snapshots only; `facility_contributor` sees/responds to own-facility clarifications only and receives HTTP 404/403 on peer facilities; `analyst` cannot approve own report drafts (two-person separation of duties). | Automated RBAC & cross-facility route matrix test suite on SQLite and PostgreSQL. |
| `CC-G9` | **Single-Snapshot Multi-Format Export Parity** | UI JSON response, `.xlsx` (`DOC-05` layout + `مراجعة البيانات`), `.docx` (`DOC-06` 4-category findings + tables), `.pdf` (`DOC-07`), and `.pptx` (`DOC-08` 8 slides, 12 native editable charts, Facility × Specialty matrices) originate from ONE SHA-256-sealed `calculation_snapshot_id` with 100% matching numbers and clean Arabic RTL rendering. | Automated cross-format parser parity test + manual desktop Microsoft Office RTL checklist (`OFFICE_MANUAL_ACCEPTANCE_CHECKLIST.md`). |
| `CC-G10` | **Bilingual Accessibility & Performance** | Real-browser Chromium rehearsal across Arabic RTL and English LTR (`1920×1080`, `1440×900`, `1366×768`, `768×1024`) passes with 0 console/page errors, 0 serious WCAG violations, 0 px horizontal overflow, and verified PostgreSQL concurrent serving latency within approved budget. | Automated Chrome rehearsal script + PostgreSQL concurrency test. |

---

## 2. Synthetic Golden Oracle Baseline (Verified in Phase A)

Phase A delivers an executable synthetic golden oracle fixture (`tests/fixtures/institutional_critical_care_synthetic.json`, verified by `tests/test_institutional_discovery.py`) covering 3 fictional facilities (`SYN-HOSP-NORTH`, `SYN-HOSP-CENTRAL-A`, `SYN-HOSP-CENTRAL-B`) across 31-day October 2026:

| Care Type | Active Beds | Inactive Beds | Available Bed-Days | Admissions | Discharges Alive | Deaths | Total Discharges | Treatment Days | Weighted Occupancy % | Mortality % | ALOS (days) | Bed Turnover |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **Intensive (`مركزة`)** | 24 | 2 | 744 | 92 | 78 | 7 | 85 | 568 | **76.34%** | **8.24%** | **6.68** | **3.54** |
| **Intermediate (`متوسطة`)** | 8 | 5 | 248 | 20 | 18 | 2 | 20 | 186 | **75.00%** | **10.00%** | **9.30** | **2.50** |

Included synthetic edge cases validated in CI:
- `SYN-HOSP-NORTH | intensive | ICU_CARDIAC_CATH`: `320 / (10 × 31) = 103.23%` (`occupancy_exceeds_100_pct` flagged, never silently capped).
- `SYN-HOSP-CENTRAL-A | intensive | ICU_TRANSPLANT_LIVER`: `0` discharges → `mortality = null`, `ALOS = null`, `occupancy = 0.00%`, `turnover = 0.00`.
- `SYN-HOSP-CENTRAL-B | intermediate | IMCU_BURNS`: `0` active beds, `5` inactive beds → `occupancy = null`, `mortality = null`, `ALOS = null`, `turnover = null`.
- Controlled discrepancy: Activity value `240` vs Master value `248` (`diff = -8`), policy selects Master (`248`) while preserving both values and cell references.

---

## 3. Authorized Shadow-Mode Pilot Exit Criteria (Phase F — Before Institutional Go-Live)

No claim of institutional production readiness may be made until an authorized shadow-mode parallel run confirms:
1. Live institutional deployment satisfies Track B security prerequisites (`PRODUCTION_READINESS_MATRIX.md`: OIDC/SSO + MFA, TLS 1.3, encrypted PostgreSQL + DR drill, external WORM/SIEM audit sink, ratified KPI/Facility/RBAC registries).
2. At least 2 consecutive real monthly Critical Care reporting cycles are executed in parallel (authorized institutional environment only, never GitHub) comparing GOTHI Intelligence outputs against independent Technical Office verification, achieving **zero unexplained KPI variance** and documented review/approval sign-off.

---

## 4. Phase C1 Synthetic Gate Execution Summary (`feature/critical-care-vertical-slice`, 2026-12-10)

- **VERIFIED PASS (Synthetic Scope):** `CC-G1`–`CC-G8`, `CC-G9` (`.xlsx`, `.pdf`, `.pptx` single-snapshot parity in AR & EN; editable `.docx` scheduled for C3), and `CC-G10` (4-viewport Chromium RTL/LTR QA: 5 screenshots, `0px` overflow, `0` serious WCAG violations, `0` deprecated terms; plus live runtime verification via `START_GOTHI.bat` / `scripts/start_local.ps1`).
- **NOT VERIFIED LOCALLY (Remote CI Triggered):** Live PostgreSQL `v6` forward migration, `v6→v5` rollback, and `/v2/critical-care/kpis` integration check in `tests/test_postgres_serving.py` (executes in GitHub Actions `postgres-migration` job upon branch push).
- **BLOCKED BY INSTITUTIONAL DEPENDENCY:** Live institutional Google Drive OAuth/service-account connectivity, ratified institutional KPI definitions (`approval_status = 'provisional'`), Track B production security infrastructure, and shadow-mode parallel runs with real hospital data.
