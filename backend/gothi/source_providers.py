"""Modular institutional source-provider abstraction & mocked Google Drive connector.

Design & security guarantees:
- Reuses the single Phase B ingestion, validation, quarantine, versioning, and REC-CC-01
  reconciliation pipeline (``institutional_intake.py``). Google Drive NEVER replaces
  PostgreSQL or bypasses human import approval.
- Distinguishes native Google Sheets (``application/vnd.google-apps.spreadsheet``,
  subject to XLSX export conversion & formula-cache caveats) from uploaded ``.xlsx`` files.
- Never hardcodes real institutional Drive URLs, folder IDs, credentials, or tokens.
- Never displays a live ``connected`` status unless credentials, folder allowlist, and
  explicit institutional authorization are verified; defaults to explicit ``not_configured``
  for live Drive and sandboxed ``mock_connected`` for fictional synthetic fixtures.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from typing import Any, Literal, Protocol

from openpyxl import Workbook

from .identity import AccessError

XLSX_MIME = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
GSHEET_MIME = "application/vnd.google-apps.spreadsheet"

ConnectionStatus = Literal[
    "not_configured",
    "connected",
    "mock_connected",
    "access_unavailable",
    "auth_expired",
]

DocumentSyncState = Literal[
    "new_document",
    "updated_version",
    "previously_imported",
    "awaiting_review",
    "quarantined",
    "approved",
]


@dataclass(frozen=True)
class SourceFolder:
    folder_id: str
    name_ar: str
    name_en: str
    domain_code: str
    allowlisted: bool = True
    read_only: bool = True


@dataclass(frozen=True)
class SourceFileDescriptor:
    file_id: str
    folder_id: str
    name: str
    mime_type: str
    source_kind: Literal["excel_workbook", "google_sheet"]
    template_hint: str
    period_key: str
    logical_key: str
    modified_time: str
    version_token: str
    size_bytes: int
    checksum_sha256: str
    conversion_note_ar: str | None = None
    conversion_note_en: str | None = None


class SourceProvider(Protocol):
    provider_id: str
    provider_type: Literal["local_upload", "google_drive"]

    def status(self) -> dict[str, Any]: ...
    def list_folders(self) -> list[SourceFolder]: ...
    def list_files(self, folder_id: str | None = None, period_key: str | None = None) -> list[SourceFileDescriptor]: ...
    def fetch_file_bytes(self, file_id: str) -> tuple[SourceFileDescriptor, bytes]: ...


# Confirmed institutional taxonomy (names only — ZERO real Drive IDs or URLs!)
SYNTHETIC_DRIVE_FOLDERS: tuple[SourceFolder, ...] = (
    SourceFolder("syn-folder-master", "الإحصاء الشهري للوحدات", "Monthly Unit Statistics (Master)", "critical_care"),
    SourceFolder("syn-folder-cc", "إحصائيات الرعايات", "Critical & Intermediate Care Statistics", "critical_care"),
    SourceFolder("syn-folder-activity", "تقييم أداء الوحدات في الأنشطة الطبية", "Medical Activity Performance", "medical_activity"),
    SourceFolder("syn-folder-waiting", "تحليل بيانات قوائم الانتظار", "Waiting List Analytics (2024–2026)", "waiting_lists"),
    SourceFolder("syn-folder-equipment", "الصيانة الطبية", "Medical Equipment & Maintenance", "equipment_faults"),
)

_GOLDEN_PATH = Path(__file__).resolve().parents[2] / "tests" / "fixtures" / "institutional_critical_care_synthetic.json"


def _build_synthetic_master_xlsx(*, treatment_scale: float = 1.0) -> bytes:
    """Build deterministic fictional Master Statistical Workbook (DOC-01) bytes on demand."""
    golden = json.loads(_GOLDEN_PATH.read_text(encoding="utf-8"))
    wb = Workbook()
    wb.remove(wb.active)

    by_fac: dict[str, list[dict[str, Any]]] = {}
    for row in golden["critical_care_observations"]:
        by_fac.setdefault(row["facility_code"], []).append(row)

    fac_names = {f["facility_code"]: f["name_ar"] for f in golden["synthetic_facilities"]}
    for fac_code, obs_list in by_fac.items():
        ws = wb.create_sheet(fac_names[fac_code][:31])
        r0 = 460
        ws.cell(r0, 1, "الرعايات")
        ws.cell(r0 + 1, 1, "التخصص")

        def write_care_header(start_col: int, care_label: str) -> None:
            ws.merge_cells(start_row=r0 + 1, start_column=start_col, end_row=r0 + 1, end_column=start_col + 16)
            ws.cell(r0 + 1, start_col, care_label)
            ws.cell(r0 + 2, start_col, "الأسرة")
            ws.cell(r0 + 3, start_col, "مفعلة")
            ws.cell(r0 + 3, start_col + 1, "غير مفعلة")
            ws.merge_cells(start_row=r0 + 2, start_column=start_col + 2, end_row=r0 + 2, end_column=start_col + 6)
            ws.cell(r0 + 2, start_col + 2, "دخول")
            for idx, cov in enumerate(("مجاني", "نفقة", "تأمين", "نقدي", "الإجمالي")):
                ws.cell(r0 + 3, start_col + 2 + idx, cov)
            ws.merge_cells(start_row=r0 + 2, start_column=start_col + 7, end_row=r0 + 2, end_column=start_col + 11)
            ws.cell(r0 + 2, start_col + 7, "خروج أحياء")
            ws.cell(r0 + 3, start_col + 11, "الإجمالي")
            ws.merge_cells(start_row=r0 + 2, start_column=start_col + 12, end_row=r0 + 2, end_column=start_col + 15)
            ws.cell(r0 + 2, start_col + 12, "وفيات")
            ws.cell(r0 + 3, start_col + 15, "الإجمالي")
            ws.cell(r0 + 2, start_col + 16, "أيام العلاج")
            ws.cell(r0 + 3, start_col + 16, "الإجمالي")

        write_care_header(2, "العناية المركزة")
        write_care_header(19, "الرعاية المتوسطة")

        row_cursor = r0 + 4
        by_spec: dict[str, list[dict[str, Any]]] = {}
        for item in obs_list:
            by_spec.setdefault(item["specialty_ar"], []).append(item)

        for spec_ar, spec_items in by_spec.items():
            ws.cell(row_cursor, 1, spec_ar)
            for item in spec_items:
                base_col = 2 if item["care_type"] == "intensive" else 19
                adm = item["admissions"]
                adm_total = adm["free"] + adm["state_expense"] + adm["insurance"] + adm["cash"]
                tdays = int(round(item["treatment_days"] * treatment_scale))
                ws.cell(row_cursor, base_col, item["active_beds"])
                ws.cell(row_cursor, base_col + 1, item["inactive_beds"])
                ws.cell(row_cursor, base_col + 2, adm["free"])
                ws.cell(row_cursor, base_col + 3, adm["state_expense"])
                ws.cell(row_cursor, base_col + 4, adm["insurance"])
                ws.cell(row_cursor, base_col + 5, adm["cash"])
                ws.cell(row_cursor, base_col + 6, adm_total)
                ws.cell(row_cursor, base_col + 11, item["discharges_alive"])
                ws.cell(row_cursor, base_col + 15, item["deaths"])
                ws.cell(row_cursor, base_col + 16, tdays)
            row_cursor += 1

    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()


def _build_synthetic_cc_analysis_xlsx(*, delta_days: int = -8) -> bytes:
    """Build deterministic fictional Critical Care Analysis workbook (DOC-05) bytes."""
    wb = Workbook()
    ws = wb.active
    ws.title = "قاعدة البيانات"
    ws.append([
        "الشهر", "أيام الشهر", "الوحدة", "نوع الرعاية", "التخصص",
        "أسرة مفعلة", "أسرة غير مفعلة",
        "دخول مجانى", "دخول نفقة", "دخول تأمين", "دخول نقدى", "إجمالي الدخول",
        "خروج أحياء", "وفيات", "إجمالي الخروج", "أيام العلاج",
    ])
    ws.append([
        "اكتوبر", 31, "SYN-HOSP-NORTH", "مركزة", "رعاية عامة",
        10, 2, 12, 20, 8, 0, 40, 30, 5, 35, 248 + delta_days,
    ])
    ws.append([
        "اكتوبر", 31, "SYN-HOSP-NORTH", "مركزة", "إجمالي الوحدة",
        10, 2, 12, 20, 8, 0, 40, 30, 5, 35, 248 + delta_days,
    ])
    wb.create_sheet(title="مراجعة البيانات")["A1"] = "مراجعة البيانات"
    wb.create_sheet(title="ملخص شهري")["A1"] = "ملخص شهري"
    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()


class MockGoogleDriveProvider:
    """Sandboxed synthetic Google Drive provider mirroring institutional taxonomy without real data."""

    provider_id = "google_drive_mock"
    provider_type: Literal["google_drive"] = "google_drive"

    def __init__(self) -> None:
        self._payloads: dict[str, bytes] = {
            "syn-gdrive-master-2026-10-v1": _build_synthetic_master_xlsx(treatment_scale=1.0),
            "syn-gdrive-master-2026-10-v2": _build_synthetic_master_xlsx(treatment_scale=1.02),
            "syn-gdrive-master-2026-09-v1": _build_synthetic_master_xlsx(treatment_scale=0.90),
            "syn-gdrive-cc-2026-10-gsheet": _build_synthetic_cc_analysis_xlsx(delta_days=-8),
        }
        self._files: tuple[SourceFileDescriptor, ...] = (
            SourceFileDescriptor(
                file_id="syn-gdrive-master-2026-10-v1",
                folder_id="syn-folder-master",
                name="SYNTHETIC_Master_Stats_2026_10_v1.xlsx",
                mime_type=XLSX_MIME,
                source_kind="excel_workbook",
                template_hint="DOC-01",
                period_key="2026-10",
                logical_key="2026-10:gdrive:master",
                modified_time="2026-10-31T09:15:00Z",
                version_token="rev-2026-10-001",
                size_bytes=len(self._payloads["syn-gdrive-master-2026-10-v1"]),
                checksum_sha256=sha256(self._payloads["syn-gdrive-master-2026-10-v1"]).hexdigest(),
            ),
            SourceFileDescriptor(
                file_id="syn-gdrive-master-2026-10-v2",
                folder_id="syn-folder-master",
                name="SYNTHETIC_Master_Stats_2026_10_v2_revised.xlsx",
                mime_type=XLSX_MIME,
                source_kind="excel_workbook",
                template_hint="DOC-01",
                period_key="2026-10",
                logical_key="2026-10:gdrive:master",
                modified_time="2026-11-02T11:30:00Z",
                version_token="rev-2026-10-002",
                size_bytes=len(self._payloads["syn-gdrive-master-2026-10-v2"]),
                checksum_sha256=sha256(self._payloads["syn-gdrive-master-2026-10-v2"]).hexdigest(),
            ),
            SourceFileDescriptor(
                file_id="syn-gdrive-master-2026-09-v1",
                folder_id="syn-folder-master",
                name="SYNTHETIC_Master_Stats_2026_09_v1.xlsx",
                mime_type=XLSX_MIME,
                source_kind="excel_workbook",
                template_hint="DOC-01",
                period_key="2026-09",
                logical_key="2026-09:gdrive:master",
                modified_time="2026-09-30T14:00:00Z",
                version_token="rev-2026-09-001",
                size_bytes=len(self._payloads["syn-gdrive-master-2026-09-v1"]),
                checksum_sha256=sha256(self._payloads["syn-gdrive-master-2026-09-v1"]).hexdigest(),
            ),
            SourceFileDescriptor(
                file_id="syn-gdrive-cc-2026-10-gsheet",
                folder_id="syn-folder-cc",
                name="SYNTHETIC_Critical_Care_Sheet_2026_10",
                mime_type=GSHEET_MIME,
                source_kind="google_sheet",
                template_hint="DOC-05",
                period_key="2026-10",
                logical_key="2026-10:gdrive:cc_analysis",
                modified_time="2026-10-31T13:45:00Z",
                version_token="gsheet-rev-42",
                size_bytes=len(self._payloads["syn-gdrive-cc-2026-10-gsheet"]),
                checksum_sha256=sha256(self._payloads["syn-gdrive-cc-2026-10-gsheet"]).hexdigest(),
                conversion_note_ar="ملف Google Sheets أصلي: يتم تصديره للقراءة فقط بصيغة XLSX عند المعاينة؛ يجب التحقق من القيم المحسوبة للخلايا المحتوية على صيغ.",
                conversion_note_en="Native Google Sheet: exported read-only to XLSX on preview; formula cached values must be verified before approval.",
            ),
        )

    def status(self) -> dict[str, Any]:
        return {
            "provider_id": self.provider_id,
            "provider_type": self.provider_type,
            "mode": "mock_synthetic",
            "connection_status": "mock_connected",
            "live_authenticated": False,
            "read_only": True,
            "scheduled_sync_enabled": False,
            "allowlisted_folder_count": len(SYNTHETIC_DRIVE_FOLDERS),
            "label_ar": "Google Drive (بيئة محاكاة اصطناعية — بدون اتصال حي)",
            "label_en": "Google Drive (Sandboxed Synthetic Mock — Not Live)",
            "notice_ar": "يستخدم هذا الوضع عينات اصطناعية فقط ولا يتصل بمجلد الهيئة الفعلي حتى اعتماد الصلاحيات الأمنية.",
            "notice_en": "Uses fictional synthetic fixtures only; live institutional Drive access requires separate security authorization.",
        }

    def list_folders(self) -> list[SourceFolder]:
        return list(SYNTHETIC_DRIVE_FOLDERS)

    def list_files(self, folder_id: str | None = None, period_key: str | None = None) -> list[SourceFileDescriptor]:
        items = list(self._files)
        if folder_id:
            if not any(f.folder_id == folder_id and f.allowlisted for f in SYNTHETIC_DRIVE_FOLDERS):
                raise AccessError(403, "folder_not_allowlisted", "Requested folder is outside the authorized allowlist.")
            items = [f for f in items if f.folder_id == folder_id]
        if period_key:
            items = [f for f in items if f.period_key == period_key]
        return items

    def fetch_file_bytes(self, file_id: str) -> tuple[SourceFileDescriptor, bytes]:
        for desc in self._files:
            if desc.file_id == file_id:
                return desc, self._payloads[file_id]
        raise AccessError(404, "drive_file_not_found", "Requested source file was not found in allowlisted folders.")


class GoogleDriveApiProvider:
    """Least-privilege read-only Google Drive API v3 provider (strictly gated on local config).

    Never claims ``connected`` unless OAuth/service credentials, explicit folder allowlist,
    and institutional processing authorization are present and validated.
    """

    provider_id = "google_drive_live"
    provider_type: Literal["google_drive"] = "google_drive"

    def status(self) -> dict[str, Any]:
        creds_path = os.environ.get("GOTHI_GDRIVE_CREDENTIALS_FILE", "").strip()
        folders_raw = os.environ.get("GOTHI_GDRIVE_ALLOWED_FOLDERS", "").strip()
        authorized = os.environ.get("GOTHI_GDRIVE_INSTITUTIONAL_AUTHORIZED", "").strip().lower() == "true"
        token_expired = os.environ.get("GOTHI_GDRIVE_TOKEN_EXPIRED", "").strip().lower() == "true"

        conn_state: ConnectionStatus
        if not creds_path or not folders_raw:
            conn_state = "not_configured"
            msg_ar = "غير مهيأ: يلزم ضبط بيانات الاعتماد المحلية وقائمة المجلدات المصرح بها خارج مستودع الكود."
            msg_en = "Not configured: local OAuth/service credentials and folder allowlist must be configured outside version control."
        elif not authorized:
            conn_state = "access_unavailable"
            msg_ar = "الوصول المؤسسي غير مفعّل: يلزم اعتماد أمني ومؤسسي مستقل قبل قراءة ملفات Google Drive الفعلية."
            msg_en = "Institutional access unavailable: independent institutional security authorization is required before reading live Drive files."
        elif token_expired:
            conn_state = "auth_expired"
            msg_ar = "انتهت صلاحية جلسة المصادقة: يرجى تجديد رمز Google Drive للقراءة فقط."
            msg_en = "Authentication expired: refresh the read-only Google Drive OAuth token."
        elif not Path(creds_path).exists():
            conn_state = "access_unavailable"
            msg_ar = "ملف بيانات الاعتماد غير موجود في المسار المحدد محلياً."
            msg_en = "Configured local credentials file is unavailable."
        else:
            # Even with local file present, require actual verified API client activation (never fake connected)
            conn_state = "access_unavailable"
            msg_ar = "موصل Google Drive الحي مقيّد لحين تفعيل حزمة المصادقة المعتمدة."
            msg_en = "Live Google Drive transport remains disabled until authorized institutional OAuth client verification."

        folder_count = len([x for x in folders_raw.split(",") if x.strip()]) if folders_raw else 0
        return {
            "provider_id": self.provider_id,
            "provider_type": self.provider_type,
            "mode": "live_api_v3",
            "connection_status": conn_state,
            "live_authenticated": False,
            "read_only": True,
            "scheduled_sync_enabled": False,
            "allowlisted_folder_count": folder_count,
            "label_ar": "Google Drive المؤسسي (API v3 — للقراءة فقط)",
            "label_en": "Institutional Google Drive (API v3 — Read-Only)",
            "notice_ar": msg_ar,
            "notice_en": msg_en,
        }


_MOCK_DRIVE = MockGoogleDriveProvider()
_LIVE_DRIVE = GoogleDriveApiProvider()


def get_active_drive_provider() -> MockGoogleDriveProvider:
    """Return the active Drive provider (mock synthetic by default until live authorization)."""
    mode = os.environ.get("GOTHI_GDRIVE_MODE", "mock").strip().lower()
    if mode == "disabled":
        raise AccessError(503, "drive_provider_disabled", "Google Drive source provider is disabled in this environment.")
    if mode == "live":
        st = _LIVE_DRIVE.status()
        raise AccessError(503, f"drive_{st['connection_status']}", st["notice_en"])
    return _MOCK_DRIVE


def list_source_providers() -> list[dict[str, Any]]:
    """Return status cards for Local Upload, Mocked Google Drive, and Live Google Drive API."""
    return [
        {
            "provider_id": "local_upload",
            "provider_type": "local_upload",
            "mode": "local_file",
            "connection_status": "connected",
            "live_authenticated": True,
            "read_only": True,
            "scheduled_sync_enabled": False,
            "allowlisted_folder_count": 0,
            "label_ar": "رفع ملف محلي (.xlsx)",
            "label_en": "Local File Upload (.xlsx)",
            "notice_ar": "جاهز للرفع المباشر لملفات Excel المعتمدة مع فحص القوالب والمطابقة.",
            "notice_en": "Ready for direct upload of authorized Excel workbooks with template recognition and reconciliation.",
        },
        _MOCK_DRIVE.status(),
        _LIVE_DRIVE.status(),
    ]


def resolve_document_sync_state(db: Any, desc: SourceFileDescriptor) -> dict[str, Any]:
    """Compare a Drive file against registered source_documents & source_document_versions."""
    doc_row = db.execute(
        "SELECT id FROM source_documents WHERE logical_key = ?",
        (desc.logical_key,),
    ).fetchone()
    if not doc_row:
        return {
            "sync_state": "new_document",
            "imported_version_no": None,
            "imported_batch_id": None,
            "imported_sha256": None,
        }

    doc_id = doc_row[0]
    exact_ver = db.execute(
        """SELECT v.id, v.version_no, v.sha256, v.status, b.id, b.status, b.quarantined_count
           FROM source_document_versions AS v
           LEFT JOIN import_batches AS b ON b.source_version_id = v.id
           WHERE v.source_document_id = ? AND v.sha256 = ?
           ORDER BY v.version_no DESC LIMIT 1""",
        (doc_id, desc.checksum_sha256),
    ).fetchone()

    if exact_ver:
        batch_id, batch_status, quarantined = exact_ver[4], exact_ver[5], int(exact_ver[6] or 0)
        # Check whether an approved calculation snapshot already references this version
        approved_snap = db.execute(
            """SELECT id FROM calculation_snapshots
               WHERE period_key = ? AND status = 'APPROVED' AND source_version_ids_json LIKE ?
               LIMIT 1""",
            (desc.period_key, f"%{exact_ver[0]}%"),
        ).fetchone()
        state: DocumentSyncState
        if approved_snap:
            state = "approved"
        elif quarantined > 0 or batch_status == "quarantined":
            state = "quarantined"
        elif batch_status == "completed":
            # Check if open reconciliation issues exist for this period
            open_rec = db.execute(
                """SELECT COUNT(*) FROM reconciliation_issues
                   WHERE period_key = ? AND status IN ('OPEN', 'PROPOSED_BY_POLICY', 'PENDING_CLARIFICATION', 'ESCALATED')""",
                (desc.period_key,),
            ).fetchone()[0]
            state = "awaiting_review" if open_rec > 0 else "previously_imported"
        else:
            state = "previously_imported"
        return {
            "sync_state": state,
            "imported_version_no": exact_ver[1],
            "imported_batch_id": batch_id,
            "imported_sha256": exact_ver[2],
        }

    latest_ver = db.execute(
        """SELECT v.version_no, v.sha256, b.id
           FROM source_document_versions AS v
           LEFT JOIN import_batches AS b ON b.source_version_id = v.id
           WHERE v.source_document_id = ?
           ORDER BY v.version_no DESC LIMIT 1""",
        (doc_id,),
    ).fetchone()
    return {
        "sync_state": "updated_version",
        "imported_version_no": latest_ver[0] if latest_ver else None,
        "imported_batch_id": latest_ver[2] if latest_ver else None,
        "imported_sha256": latest_ver[1] if latest_ver else None,
    }
