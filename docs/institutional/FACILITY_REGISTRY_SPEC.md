# Institutional Facility Registry & Hierarchy Specification

**Phase:** A — Institutional Discovery & Architecture  
**Purpose:** Replace the hardcoded synthetic 3-facility `DEMO_UNITS` enum (`backend/gothi/contracts.py`, `facility_registry.py`, `MIGRATION_3` `CHECK` constraint) with a governed, effective-dated, alias-aware institutional facility hierarchy while preserving 100% backward compatibility for synthetic PoV tests.

---

## 1. Key Structural Findings Across Source Workbooks **[Source-Derived Finding]**

Cross-workbook structural analysis of `DOC-01` (26 facility sheets), `DOC-02` (17 rows), `DOC-03` (24 facility sheets), `DOC-04` (combined multi-branch report), and `DOC-05` (19 critical-care facility sheets) exposed five critical entity-resolution challenges:

1. **Multi-Branch Reporting Groups (Combined vs Split Granularity):**
   - **Dual-Hospital Reporting Group Pattern:** Two teaching hospitals appear as **separate individual facility worksheets** in `DOC-01` (`الإحصاء الأم`), `DOC-03` (`الأعطال`), and `DOC-05` (`تحليل الرعايات`), yet are aggregated into **one combined reporting group** in `DOC-04`/`DOC-06` (Hospital Medical Activity report) and reported under a **single merged row** in `DOC-02` (`قوائم الانتظار`).
   - **Main + Branch Institute Pattern:** A national cardiac institute appears as **two separate branch worksheets** (Main Campus + Airport Branch) in `DOC-01` and `DOC-05`, yet appears as **one combined entity** in `DOC-02` and `DOC-03`.
   - **Dual-Campus Hepatology Pattern:** Two distinct sites appear under a legacy fever-hospital worksheet name in `DOC-01`/`DOC-03` vs a branch-qualified institute name in `DOC-05`, alongside the main campus hepatology institute.
2. **Cross-Workbook Naming Aliases:** The exact same physical facility carries 2–4 distinct Arabic labels across workbooks:
   - Prefix/suffix variation: bare short name vs `م ...` vs `مستشفى ... التعليمي` vs `معهد ... القومي`.
   - Institutional renaming / functional aliases: e.g., legacy site name vs specialty institute name (dermatology hospital vs dermatology institute; motor/rehabilitation institute label variants; oncology prefix added or omitted).
   - Orthographic drift: Alef hamza (`أحمد` vs `احمد`, `الأحرار` vs `الاحرار`, `الإسماعيلية` vs `الاسماعيلية`), Teh Marbuta (`المطرية` vs `المطريه`, `المحلة` vs `المحله`), Alef Maksura (`الكلى` vs `الكلي`, `الرئيسى` vs `الرئيسي`, `التعليمى` vs `التعليمي`), missing internal spaces (compound city/specialty names concatenated without space), and **trailing whitespace in Excel sheet names** (observed double trailing space on one ophthalmology institute tab).
3. **Domain Coverage Asymmetry (Not Every Facility Appears in Every Workbook):**
   - `DOC-01` (`الإحصاء الأم`): 26 facility worksheets (full network baseline).
   - `DOC-03` (`الأعطال`): 24 facility worksheets (some institutes combine branches; at least one hospital absent).
   - `DOC-05` (`تحليل الرعايات`): 19 facility worksheets (7 facilities/institutes without ICU/IMCU beds—such as Ophthalmology, Hearing & Speech, Nutrition, Entomology Research, Dermatology, Motor Rehab, and one small hospital—are legitimately absent).
   - `DOC-02` (`قوائم الانتظار`): 17 rows (only facilities participating in national waiting-list surgical/catheterization specialties).

---

## 2. Canonical Registry Data Model **[Proposed Engineering Decision]**

### 2.1 Entity Hierarchy

```mermaid
flowchart TD
    ORG["Organization (GOTHI / الهيئة)"] --> RG["Reporting Group (e.g., Combined Hospital Pair or Single Facility)"]
    RG --> FAC["Canonical Facility / Branch (Immutable UUID + Stable Code)"]
    FAC --> DEPT["Department / Care Unit (e.g., ICU, IMCU, ER, Radiology)"]
    FAC --> ALIAS["Facility Alias Registry (Source-Scoped Normalized Aliases)"]
    FAC --> DOM["Domain Participation Matrix (Effective-Dated Expected Domains)"]
```

### 2.2 Core Attributes

- **`facilities`**:
  - `facility_id` (`UUID`, immutable surrogate PK)
  - `facility_code` (`TEXT UNIQUE`, stable ASCII code, e.g., `SYN-HOSP-NORTH` in synthetic mode; owner-ratified `GOTHI-*` codes in institutional mode)
  - `name_ar` / `name_en` (official ratified names)
  - `facility_type` (`teaching_hospital`, `specialized_institute`, `specialized_center`, `branch`, `synthetic_exercise_site`)
  - `parent_facility_id` (`UUID NULL`, self-FK for campus/branch hierarchy)
  - `governorate_code`, `region_code`, `latitude`, `longitude` (optional geospatial fields preserving existing `Geography.tsx` compatibility)
  - `status` (`active`, `inactive`, `merged`, `retired`), `effective_from`, `effective_to`
  - `registry_version`, `steward`, `verification_status` (`synthetic_fixture` | `provisional` | `ratified`)
- **`reporting_groups` & `reporting_group_members`**:
  - Maps one or more `facilities` into a governed `reporting_group` with `group_scope` (`all_domains`, `medical_activity`, `waiting_lists`, `equipment_faults`) and effective dates.
  - Prevents double-counting by ensuring aggregate rollups ALWAYS sum leaf `facilities` once, while allowing domain-specific reconciliation at the `reporting_group` level when a source (`DOC-02`, `DOC-04`) reports combined totals!
- **`facility_aliases`**:
  - `alias_id`, `facility_id` (or `reporting_group_id`), `source_family` (`master_statistical_workbook`, `critical_care_analysis`, `waiting_list_statistics`, `equipment_fault_register`, `any`), `raw_alias`, `normalized_alias` (produced by `normalize_arabic_label()`), `effective_from`, `effective_to`, `approved_by`.
  - Unique constraint on `(source_family, normalized_alias)` for active aliases to guarantee deterministic 1-to-1 resolution.
- **`facility_domain_participation`**:
  - Explicit matrix declaring which facilities are expected to report in each domain (`critical_care`, `intermediate_care`, `waiting_lists`, `equipment_faults`, `medical_activity`) for a given reporting period.
  - Solves completeness denominators cleanly: a non-ICU institute (e.g., Nutrition or Entomology) is **not penalized** as "missing" in Critical Care completeness!

---

## 3. Deterministic Alias Resolution Pipeline **[Proposed Engineering Decision]**

1. **Normalize Input Label:** Apply `normalize_arabic_label()` (`scripts/discover_institutional_sources.py`): strip Unicode diacritics and Tatweel (`ـ`), map `أ/إ/آ/ٱ → ا`, `ة → ه`, `ى → ي`, collapse internal whitespace, trim leading/trailing whitespace.
2. **Exact Source-Scoped Lookup:** Match `(source_family, normalized_alias)` in active `facility_aliases`.
3. **Global Fallback Lookup:** Match `('any', normalized_alias)` in active `facility_aliases`.
4. **Quarantine Unresolved Labels (Zero Silent Guessing):** If unresolved, quarantine the sheet/row with issue code `unknown_facility_alias`, surface the unmatched label in the Data Quality & Reconciliation UI, and require an authorized `admin`/`analyst` to map it to an approved alias or register a new facility. **Never fuzzy-merge facilities automatically without human approval.**

---

## 4. Backward Compatibility With Synthetic PoV **[Confirmed Requirement]**

- Existing `DEMO-A`, `DEMO-B`, `DEMO-C` records remain seeded in `facilities` under `verification_status = 'synthetic_fixture'` so all existing v1–v4 tests, Copilot evaluations (98/98), and Chrome rehearsals continue passing untouched.
- Replace the hardcoded SQL `CHECK(facility IN ('DEMO-A','DEMO-B','DEMO-C'))` on `agent_facility_grants` with an additive foreign key / governed `facility_grants` table in Phase B migration `v5`, while preserving synthetic-mode API guards when `GOTHI_RUNTIME_PROFILE=synthetic_pov`.

---

## 5. Unresolved Institutional Decisions **[Unresolved Institutional Decision]**

1. Provide the official GOTHI Master Facility List (canonical Arabic/English names, stable facility codes, governorate, facility type, parent-branch relationships).
2. Ratify exact branch-to-reporting-group aggregation rules (especially for combined teaching hospitals and dual-campus institutes) across each reporting domain.
3. Confirm expected domain participation per facility (which facilities operate ICU, IMCU, NICU, Waiting-List specialties, and Equipment Fault reporting).
4. Designate the institutional steward authorized to approve facility additions, renamings, mergers, and alias registrations.
