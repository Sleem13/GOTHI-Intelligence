# Real Business Workflow Gap Analysis

**Phase:** A — Institutional Discovery & Architecture  
**Objective:** Compare current GOTHI Intelligence platform capabilities (unified RC baseline `6f109cb` + Phase 5.1 PostgreSQL branch `ed00037`) against actual institutional workflow requirements derived from `DOC-01` through `DOC-08`.

---

## 1. Existing Capabilities Ready for Direct Reuse **[Source-Derived Finding]**

Do **not** rebuild these verified foundations:
1. **Governance & Security Core:** Argon2id identity & session management (`identity.py`), CSRF & Host/Origin guards (`api.py`), server-side per-facility access boundary (`facility_access.py`), append-only audit trail with DB triggers & signed prefix receipts (`audit.py`, `audit_anchor.py`), SHA-256 approval sealing (`approval_integrity.py`).
2. **Report Approval State Machine:** Immutable frozen snapshots and two-person separation-of-duties workflow (`DRAFT → SUBMITTED → CHANGES_REQUESTED / APPROVED → SUPERSEDED` in `reporting.py`).
3. **Dual-Backend Persistence Architecture:** `db_adapter.py` + `postgres_store.py` (`psycopg_pool`, advisory-locked migrations, append-only PG triggers) — reusable once remote CI verifies `ed00037`.
4. **Deterministic Analytics & KPI Framework:** Versioned KPI metadata registry (`kpis.py`), deterministic CPU analytics (`core.py`, `performance.py`), zero-fabrication policy thresholds.
5. **Bilingual RTL/LTR UI & Offline Studio Exporters:** React/Vite bilingual shell (`i18n.tsx`), GOTHI design system (`executive.css`, `gothi-emblem.png`), bounded subprocess Studio worker (`studio_api.py`, `studio_worker.py`), offline Arabic PDF/Excel/PPTX/PNG renderers (`studio_render.py`, `arabic_shape.py`).
6. **Governed Deterministic Copilot Runtime:** Typed closed tool registry, scoped authorization, strict numeric verification (`agent_runtime.py`, `agent_verify.py`, 98/98 regression cases).

---

## 2. Architecture & Workflow Gap Matrix

| Domain | Current Platform (`6f109cb` / `ed00037`) | Real Institutional Requirement (`DOC-01..08`) | Gap Severity | Remediation Phase |
| --- | --- | --- | --- | --- |
| **1. Facility Registry & Hierarchy** | Hardcoded 3 fictional units (`DEMO-A/B/C`) in `contracts.py`, `facility_registry.py`, and SQL `CHECK` constraint (`MIGRATION_3`). | 26+ teaching hospitals & institutes, multi-branch reporting groups (e.g., combined hospital pairs, main/airport cardiac branches), cross-workbook Arabic aliases, domain participation matrix. | **P0 (Critical)** | Phase B (`v5`) |
| **2. Excel Intake & Template Recognition** | Single visible sheet, 4 ASCII columns (`A-D`), 1 MiB / 1,000 rows, zero formulas, zero merges (`intake.py`). | Up to ~10 MiB (`DOC-01`), 32 sheets (4 hidden), 1,542 rows × 95 cols, 530 merges/sheet, 9,500+ formulas (`INDIRECT`/`SUM`), row-offset drift, 24-sheet schema drift (`DOC-03`), inverted boolean headers (`غير متوقف`). | **P0 (Critical)** | Phase B |
| **3. Double-Counting Prevention** | Simple unique `(unit, day)` duplicate check on 4-column flat file. | Must separate facility detail sheets from consolidated (`اكتوبر`, `Total`, `الاجمالى`), exclude `إجمالي الوحدة` subtotal rows inside flat tables (`قاعدة البيانات`), and prevent branch + group double counting. | **P0 (Critical)** | Phase B–C |
| **4. Value Semantics & Anomalies** | Distinguishes valid, zero, missing, invalid; strictly rejects `occupied > beds`. | Must distinguish `reported_zero`, `not_applicable` (`NA`), `inactive_capacity` (`غير مفعل`), `zero_denominator` (`-`), `spreadsheet_error` (`#NAME?`/`#REF!`/`#VALUE!`), AND allow flagging `occupancy > 100%` for clarification without silently dropping rows. | **P0 (Critical)** | Phase B–C |
| **5. Cross-Source Reconciliation** | Not implemented (single-source runs only). | Full cell-level cross-source comparison (`DOC-05` `مراجعة البيانات` 437 rows, `DOC-04` waiting-list & equipment checks), signed/pct diffs, scoped authority rule (Master authoritative for Critical Care), manual override + revision history. | **P0 (Critical)** | Phase B–C |
| **6. Multi-Domain Canonical Schema** | Daily `(unit, day, beds, occupied)` aggregate table stored inside JSON `evidence` payloads. | Monthly multi-domain relational schema covering 27 entities: Critical Care (4 financial coverages × 22 specialties × 2 care types), 22 Medical Activity groups, 11 Waiting-List specialties, Equipment Faults + `T3` vault, Findings, Clarifications, Follow-Up. | **P0 (Critical)** | Phase B–E (`v5–v7`) |
| **7. Institutional KPI Dictionary** | 5 synthetic capacity KPIs (`weighted_occupancy`, `coverage`, `bed_days`, `occupied_bed_days`, `daily_occupancy_change`). | 25+ institutional KPIs: Critical Care occupancy/mortality/ALOS/turnover/coverage shares, H1 & prior-year comparisons, MoM bed changes, Activity volumes, Waiting-List clearance/targets, Equipment downtime/availability. | **P0 (Critical)** | Phase C–E |
| **8. Findings, Clarifications & Follow-Up** | Simple automated `alerts` + basic `StudioFinding` (`info`/`warning`). | 4 official institutional observation categories (`الملاحظات الهامة والعاجلة`, `الملاحظات المزمنة`, `الملاحظات الهامة وغير العاجلة`, `الإيجابيات`), recurrence tracking, Hospital Clarification loop (`facility_contributor` role), Follow-Up action closure tracking. | **P1 (High)** | Phase C–E |
| **9. Official Reporting Studio** | Generic synthetic Excel/PDF/PPTX/SVG/PNG templates (no `.docx` export yet). | Institutional `.docx` (`DOC-06` 4-category findings + 22-domain table), `.pdf` (`DOC-07`), `.pptx` (`DOC-08` 8-slide 12-chart Critical Care deck + specialty matrices), analytical `.xlsx` (`DOC-04`/`DOC-05` + `مراجعة البيانات` tab). | **P1 (High)** | Phase C–E |
| **10. Sensitive Data Protection (`T3`)** | Synthetic-only attestation; no field-level encryption/vault. | `DOC-03` contains equipment serial numbers, procurement prices, and vendor contracts; requires `T3` vault isolation, masking, RBAC, TLS 1.3, and KMS at-rest encryption. | **P0 (Critical for real data)** | Phase B/E/F |
| **11. Phase 5.1 PostgreSQL Verification** | Code committed at `ed00037`; CI Run #38 & #39 remediated locally; live PG CI pass on `ed00037` unconfirmed; `_pg_ddl` uses string replacement. | Verified live PostgreSQL CI pass, side-by-side concurrency benchmark, and dedicated dialect-clean SQL migration scripts for `v5–v7`. | **P0 (Gate before Phase B DB work)** | Phase 5.1 Gate → B |
| **12. Institutional Identity, Audit Sink & Infra** | Local Argon2id accounts, local SQLite/PG audit table, loopback HTTP. | Institutional OIDC/SSO + MFA, external WORM/SIEM audit sink, automated encrypted PG backups + DR drills, hardened TLS reverse proxy, parallel-run pilot acceptance. | **P0 (Gate before production)** | Phase F (Track B) |
