"""Acceptance tests for modular SourceProvider abstraction & mocked Google Drive integration."""

from __future__ import annotations

import json
from pathlib import Path

from fastapi.testclient import TestClient

from backend.gothi.agent_provider import DeterministicProvider
from backend.gothi.api import create_app
from backend.gothi.source_providers import GoogleDriveApiProvider
from scripts.evaluate_sprint02 import check, sign_in
from tests.test_critical_care_phase_c1 import GOLDEN_PATH


def test_live_drive_provider_honestly_reports_unconfigured_and_auth_states(monkeypatch, tmp_path: Path) -> None:
    provider = GoogleDriveApiProvider()
    for var in (
        "GOTHI_GDRIVE_CREDENTIALS_FILE",
        "GOTHI_GDRIVE_ALLOWED_FOLDERS",
        "GOTHI_GDRIVE_INSTITUTIONAL_AUTHORIZED",
        "GOTHI_GDRIVE_TOKEN_EXPIRED",
    ):
        monkeypatch.delenv(var, raising=False)

    st = provider.status()
    assert st["connection_status"] == "not_configured"
    assert st["live_authenticated"] is False
    assert st["scheduled_sync_enabled"] is False

    # Configured placeholders without institutional authorization -> access_unavailable
    cred = tmp_path / "dummy.json"
    cred.write_text("{}", encoding="utf-8")
    monkeypatch.setenv("GOTHI_GDRIVE_CREDENTIALS_FILE", str(cred))
    monkeypatch.setenv("GOTHI_GDRIVE_ALLOWED_FOLDERS", "folder_a,folder_b")
    st2 = provider.status()
    assert st2["connection_status"] == "access_unavailable"
    assert st2["live_authenticated"] is False

    # Token expired -> auth_expired
    monkeypatch.setenv("GOTHI_GDRIVE_INSTITUTIONAL_AUTHORIZED", "true")
    monkeypatch.setenv("GOTHI_GDRIVE_TOKEN_EXPIRED", "true")
    st3 = provider.status()
    assert st3["connection_status"] == "auth_expired"
    assert st3["live_authenticated"] is False


def test_mocked_drive_source_workflow_reuses_phase_b_intake_and_versioning(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("GOTHI_BOOTSTRAP_ADMIN", "demo-admin")
    monkeypatch.setenv("GOTHI_BOOTSTRAP_PASSWORD", "Synthetic-GDrive-Admin-2026!")
    monkeypatch.setenv("GOTHI_GDRIVE_MODE", "mock")

    golden = json.loads(GOLDEN_PATH.read_text(encoding="utf-8"))
    app = create_app(tmp_path / "drive.sqlite3", provider=DeterministicProvider())

    with TestClient(app) as admin, TestClient(app) as executive:
        sign_in(admin, "demo-admin", "Synthetic-GDrive-Admin-2026!")

        # Register golden synthetic facilities so Drive workbooks resolve cleanly
        for f in golden["synthetic_facilities"]:
            check(admin.post("/v2/facilities", json={
                "facility_code": f["facility_code"],
                "name_ar": f["name_ar"][:31],
                "name_en": f["name_en"],
                "facility_type": "teaching_hospital",
                "verification_status": "synthetic_fixture",
            }), 201)

        # Create executive user to confirm staff-only boundary on Drive endpoints
        check(admin.post("/v1/governance/users", json={
            "username": "demo-exec-drive", "password": "Synthetic-Exec-Drive-2026!", "role": "executive",
        }), 201)
        sign_in(executive, "demo-exec-drive", "Synthetic-Exec-Drive-2026!")
        assert executive.get("/v2/sources/providers").status_code == 403
        assert executive.post("/v2/sources/drive/import", json={"file_id": "syn-gdrive-master-2026-10-v1"}).status_code == 403

        # 1. List providers & folders
        providers = check(admin.get("/v2/sources/providers"))["items"]
        by_id = {p["provider_id"]: p for p in providers}
        assert by_id["local_upload"]["connection_status"] == "connected"
        assert by_id["google_drive_mock"]["connection_status"] == "mock_connected"
        assert by_id["google_drive_mock"]["live_authenticated"] is False
        assert by_id["google_drive_live"]["connection_status"] == "not_configured"
        assert by_id["google_drive_live"]["live_authenticated"] is False

        folders = check(admin.get("/v2/sources/drive/folders"))["items"]
        assert any(f["name_ar"] == "الإحصاء الشهري للوحدات" for f in folders)
        assert any(f["name_ar"] == "إحصائيات الرعايات" for f in folders)

        # Non-allowlisted folder rejected fail-closed
        assert admin.get("/v2/sources/drive/files?folder_id=unauthorized-folder").status_code == 403

        # 2. List files -> initially new_document; distinguishes Excel vs native Google Sheet
        files_before = check(admin.get("/v2/sources/drive/files?period_key=2026-10"))["items"]
        f_v1 = next(x for x in files_before if x["file_id"] == "syn-gdrive-master-2026-10-v1")
        f_sheet = next(x for x in files_before if x["file_id"] == "syn-gdrive-cc-2026-10-gsheet")
        assert f_v1["sync_state"] == "new_document"
        assert f_v1["source_kind"] == "excel_workbook"
        assert f_sheet["source_kind"] == "google_sheet"
        assert f_sheet["conversion_note_en"]

        # 3. Preview Drive workbook through Phase B preflight (read-only)
        prev = check(admin.post("/v2/sources/drive/preview", json={"file_id": "syn-gdrive-master-2026-10-v1"}))
        assert prev["preview"]["template_recognition"]["family"] == "master_statistical_workbook"
        assert prev["file"]["sync_state"] == "new_document"

        # 4. Manual operator-approved import -> version 1 registered
        imp1 = check(admin.post("/v2/sources/drive/import", json={"file_id": "syn-gdrive-master-2026-10-v1"}), 201)
        assert imp1["version_no"] == 1
        assert imp1["source_provider"]["external_file_id"] == "syn-gdrive-master-2026-10-v1"

        # 5. Re-listing files shows v1 as previously_imported and v2 (same logical_key, new SHA) as updated_version!
        files_after = check(admin.get("/v2/sources/drive/files?period_key=2026-10"))["items"]
        f_v1_after = next(x for x in files_after if x["file_id"] == "syn-gdrive-master-2026-10-v1")
        f_v2_after = next(x for x in files_after if x["file_id"] == "syn-gdrive-master-2026-10-v2")
        assert f_v1_after["sync_state"] == "previously_imported"
        assert f_v2_after["sync_state"] == "updated_version"

        # 6. Importing v2 creates version 2 without deleting version 1
        imp2 = check(admin.post("/v2/sources/drive/import", json={"file_id": "syn-gdrive-master-2026-10-v2"}), 201)
        assert imp2["version_no"] == 2
        assert imp2["source_version_id"] != imp1["source_version_id"]

        # 7. Native Google Sheet imports cleanly through the exact same pipeline
        imp_sheet = check(admin.post("/v2/sources/drive/import", json={"file_id": "syn-gdrive-cc-2026-10-gsheet"}), 201)
        assert imp_sheet["summary"]["template_family"] == "critical_care_analysis"
        assert imp_sheet["source_provider"]["source_kind"] == "google_sheet"
