# Institutional Google Drive Integration Specification

**Status:** Architecture & Sandboxed Synthetic Connector Implemented; Live Institutional Connectivity **BLOCKED BY INSTITUTIONAL DEPENDENCY**  
**Confirmed Repository Taxonomy (Metadata Only):** `Data Base/Data Analysis` (39 top-level folders confirmed by owner; private URL and actual folder IDs are strictly excluded from Git and supplied only via local configuration outside version control — see `.env.gdrive.example`).

---

## 1. Confirmed High-Priority Institutional Source Folders

| Arabic Folder Name | Domain Scope | Target Phase |
| --- | --- | --- |
| `الإحصاء الشهري للوحدات` / `الإحصاء الشهرية` | Monthly Master Statistical Workbooks (`DOC-01`) | **Phase C1 (Critical Care)** → Phase D (Medical Activity) |
| `إحصائيات الرعايات` | Critical & Intermediate Care Analytical Workbooks (`DOC-05`) | **Phase C1 (Active Vertical Slice)** |
| `تقييم أداء الوحدات في الأنشطة الطبية` / `القدرة الإستيعابية` / `القدرة الاستيعابية يومي` | Monthly Medical Activity & Capacity | Phase D |
| `تحليل بيانات قوائم الانتظار` (2024–2026) / `تحليل العمليات الجراحية` | Waiting Lists & Surgical Analysis | Phase E |
| `الصيانة الطبية` / `الصيانة غير الطبية` / `الأنظمة الكهروميكانيكية` | Equipment Faults & Maintenance (`T3` masked) | Phase E |
| `الحصاد` / `التقارير الشهرية للإدارات` / `عروض` / `Orientation` | Institutional Reports & Executive Presentations | Reference / Reporting Templates |

---

## 2. Excel Workbooks vs. Native Google Sheets Handling

| Source Format | MIME Type | Retrieval Strategy | Formula-Cache & Conversion Guardrails |
| --- | --- | --- | --- |
| **Uploaded Excel Workbook (`.xlsx`)** | `application/vnd.openxmlformats-officedocument.spreadsheetml.sheet` | Read-only binary download (`files.get?alt=media`) | Passed directly through Phase B OOXML ZIP bomb, DTD, macro, and external-link rejection. Missing formula caches remain `formula_no_cache` (never coerced to `0`). |
| **Native Google Sheet** | `application/vnd.google-apps.spreadsheet` | Read-only export (`files.export?mimeType=application/vnd.openxmlformats-officedocument.spreadsheetml.sheet`) | Explicitly tagged `source_kind: "google_sheet"` with a mandatory conversion caveat in UI preview & provenance. Operators MUST inspect formula-evaluated values and unresolved aliases before approval. |

---

## 3. Authentication, Least Privilege & Security Boundaries

1. **Read-Only Scope Only:** `https://www.googleapis.com/auth/drive.readonly` — the application NEVER writes, renames, moves, or deletes source files on Google Drive.
2. **Explicit Folder Allowlist:** Only folder IDs explicitly configured in `GOTHI_GDRIVE_ALLOWED_FOLDERS` are browseable; any request outside the allowlist returns HTTP `403 folder_not_allowlisted`.
3. **Authentication Options (Pending Institutional IT Decision):**
   - *Option A (Recommended for Technical Office Desktop/Pilot):* Delegated OAuth 2.0 with PKCE tied to an authorized Technical Office Google account, short-lived access tokens, and OS-protected revocable token storage outside the repository.
   - *Option B (Recommended for Institutional Server Deployment):* Dedicated institutionally managed service account granted read-only viewer access strictly to approved subfolders (never public sharing).
4. **Honest Connection State Enforcement:** The UI and `/v2/sources/providers` MUST report `not_configured`, `access_unavailable`, `auth_expired`, or `mock_connected` truthfully and NEVER display `connected` for live Drive unless actual authentication has succeeded.
5. **No Implicit Agent Inheritance:** Owner access to Google Drive does NOT authorize coding agents, external LLMs, or public CI to access or process real institutional files.
