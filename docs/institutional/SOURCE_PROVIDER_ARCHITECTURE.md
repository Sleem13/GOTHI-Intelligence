# Modular Institutional Source-Provider Architecture

**Status:** Implemented (`backend/gothi/source_providers.py`, `/v2/sources/*`, `InstitutionalDataHub.tsx`)  
**Scope:** Unified source abstraction connecting Local Uploads, Mocked Google Drive, Native Google Sheets, and future institutional repositories to the **single** Phase B ingestion and PostgreSQL persistence pipeline.

---

## 1. End-to-End Governed Data Flow

```text
Authorized Source (Local .xlsx Upload | Google Drive Excel | Native Google Sheet | Future Provider)
  → SourceProvider.list_folders() / list_files() [Allowlist + Read-Only]
  → Version & Duplicate Comparison against source_documents / source_document_versions (SHA-256)
  → Manual Operator Preflight Preview (preflight_workbook — ephemeral, zero DB writes)
  → Manual Operator-Approved Import (register_and_import_workbook — new version, never overwrites history)
  → Validation & Quarantine (validated_observations, 9-state semantics, row_grain isolation)
  → Cross-Source Reconciliation (REC-CC-01 — zero silent overwrites)
  → PostgreSQL / SQLite Canonical Store (v6)
  → Deterministic KPI Engine & SHA-256-Sealed Calculation Snapshots
  → Bilingual Dashboards, Two-Person Reviewed Observations & Single-Snapshot Official Reports
```

**Non-Negotiable Architectural Rule:** Google Drive is strictly a **read-only upstream source document repository**. It NEVER replaces PostgreSQL, NEVER bypasses Phase B validation/quarantine/reconciliation, and NEVER silently modifies approved calculation snapshots.

---

## 2. `SourceProvider` Interface (`backend/gothi/source_providers.py`)

| Provider ID | Mode | Current Status | Capabilities |
| --- | --- | --- | --- |
| `local_upload` | `local_file` | **Connected** | Direct operator `.xlsx` upload via `/v2/documents/preflight` and `/v2/documents/register`. |
| `google_drive_mock` | `mock_synthetic` | **Synthetic Mock Only** (`live_authenticated: false`) | Sandboxed synthetic mirror of confirmed institutional folders (`الإحصاء الشهري للوحدات`, `إحصائيات الرعايات`, `تقييم أداء الوحدات في الأنشطة الطبية`, `تحليل بيانات قوائم الانتظار`, `الصيانة الطبية`); builds fictional `DOC-01`/`DOC-05` Excel and native Google Sheet fixtures on demand. |
| `google_drive_live` | `live_api_v3` | **Not Configured / Blocked by Institutional Authorization** (`live_authenticated: false`) | Least-privilege read-only Google Drive API v3 adapter gated on out-of-repo credentials, explicit folder allowlist, and formal institutional security authorization. |

---

## 3. Document & Version Provenance

Every Drive-originated preview and import records:
- `provider_id`, `external_file_id`, `source_kind` (`excel_workbook` vs `google_sheet`), `mime_type`, `version_token`, `modified_time`, `checksum_sha256`, and `logical_key`.
- Explicit append-only audit events (`source_provider.drive_preview` and `source_provider.drive_import`) linked to the resulting `source_version_id` and `batch_id`.
- Cell-level provenance inside `raw_observations` (`sheet_name`, `row_index`, `col_index`, `cell_ref`, `raw_text`, `formula_text`).
