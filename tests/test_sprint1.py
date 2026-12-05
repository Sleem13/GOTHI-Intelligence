import json
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime
from io import BytesIO
from zipfile import ZIP_BZIP2, ZIP_DEFLATED, ZipFile

import pytest
from fastapi.testclient import TestClient
from openpyxl import Workbook

from backend.gothi.api import create_app


SCOPE = {"start": "2026-01-01", "end": "2026-01-02", "expected_units": ["DEMO-A", "DEMO-B"]}
MAPPING = {"unit": "ward", "day": "date", "beds": "capacity", "occupied": "used"}
CSV_HEADER = b"ward,date,capacity,used\n"
GOLDEN = CSV_HEADER + b"DEMO-A,2026-01-01,100,50\nDEMO-B,2026-01-01,10,10\nDEMO-A,2026-01-02,0,0\n"


def headers(content_type="text/csv", **overrides):
    metadata = {"scope": SCOPE, "mapping": MAPPING, "synthetic_only": True, **overrides}
    return {"content-type": content_type, "x-gothi-import": json.dumps(metadata)}


@pytest.fixture
def client(tmp_path):
    with TestClient(create_app(tmp_path / "runs.sqlite3")) as instance:
        yield instance


def test_gold_preview_store_reload_and_pagination(client):
    preview = client.post("/v1/imports/preview", headers=headers(), content=GOLDEN)
    assert preview.status_code == 200
    assert preview.json()["quality"] == {"input_rows": 3, "valid_rows": 3, "quarantined_rows": 0, "issue_count": 0}
    assert client.get("/v1/runs").json()["total"] == 0

    result = client.post("/v1/runs/import", headers=headers(), content=GOLDEN)
    assert result.status_code == 201
    run = result.json()
    assert run["schema_version"] == "1.0"
    assert run["source"]["columns"] == {"unit": 1, "day": 2, "beds": 3, "occupied": 4}
    assert run["status"] == "analyzed"
    assert run["metrics"]["expected_unit_days"] == 4
    assert run["metrics"]["completeness_pct"] == 75
    assert run["metrics"]["period"] == {"bed_days": 110, "occupied_bed_days": 60, "occupancy_pct": 54.55}
    assert run["metrics"]["latest_day"] == {"beds": 0, "occupied": 0, "occupancy_pct": None, "reporting_units": 1}
    assert client.get(f"/v1/runs/{run['id']}").json() == run
    assert [event["status"] for event in run["audit"]] == ["validated", "analyzed"]
    assert client.get(f"/v1/runs/{run['id']}/rows?limit=1&offset=1").json()["items"][0]["line"] == 3
    assert client.get(f"/v1/runs/{run['id']}/gaps").json()["items"] == [
        {"unit": "DEMO-B", "day": "2026-01-02", "status": "missing"},
    ]
    other = client.post("/v1/runs/import", headers=headers(), content=GOLDEN).json()
    assert other["id"] != run["id"]
    assert other["source"]["sha256"] == run["source"]["sha256"]
    page = client.get("/v1/runs?limit=1&offset=1").json()
    assert page["total"] == 2
    assert page["items"][0]["id"] == run["id"]


def test_invalid_duplicates_and_source_lines(client):
    data = CSV_HEADER + (
        b"DEMO-A,2026-01-01,10,3\nDEMO-A,2026-01-01,10,3.0\n"
        b"DEMO-B,2026-01-01,5,-1\nDEMO-B,2026-01-02,7,8\n"
        b"DEMO-A,,4,2\nUNKNOWN-SECRET,2026-01-02,8,3\nDEMO-B,2026-01-03,8,3\n"
    )
    response = client.post("/v1/runs/import", headers=headers(), content=data)
    assert response.status_code == 201
    run = response.json()
    assert run["metrics"]["period"] == {"bed_days": None, "occupied_bed_days": None, "occupancy_pct": None}
    assert run["metrics"]["completeness_pct"] == 0
    issues = client.get(f"/v1/runs/{run['id']}/issues")
    assert "UNKNOWN-SECRET" not in issues.text
    assert {(item["line"], item["code"]) for item in issues.json()["items"]} == {
        (2, "duplicate_unit_day"), (3, "duplicate_unit_day"), (3, "invalid_integer"),
        (4, "negative_value"), (5, "occupied_exceeds_capacity"), (6, "missing_value"),
        (7, "unknown_unit"), (8, "date_out_of_scope"),
    }
    gaps = client.get(f"/v1/runs/{run['id']}/gaps").json()["items"]
    assert sum(item["status"] == "invalid" for item in gaps) == 3
    assert sum(item["status"] == "missing" for item in gaps) == 1


@pytest.mark.parametrize(("payload", "status", "code"), [
    (b"\xff", 422, "malformed_csv"),
    (CSV_HEADER + b'"unterminated', 422, "malformed_csv"),
    (b"ward,date,capacity,capacity\n", 422, "header_mismatch"),
    (CSV_HEADER + b"a,b,c,d,e\n", 422, "malformed_csv"),
    (CSV_HEADER + b"\n" * 1001, 422, "row_limit"),
    (b"a" * (1024 * 1024 + 1), 413, "file_too_large"),
])
def test_malformed_or_bounded_csv(client, payload, status, code):
    result = client.post("/v1/imports/preview", headers=headers(), content=payload)
    assert result.status_code == status
    assert result.json()["error"]["code"] == code


def xlsx(rows):
    workbook = Workbook()
    sheet = workbook.active
    sheet.append(list(MAPPING.values()))
    for row in rows:
        sheet.append(row)
    buffer = BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()


XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def test_workbook_strict_int_and_formula_rejection(client):
    sample = xlsx([("DEMO-A", "2026-01-01", 10, True), ("DEMO-B", "2026-01-01", 6, 4)])
    response = client.post("/v1/imports/preview", headers=headers(XLSX), content=sample)
    assert response.status_code == 200
    assert response.json()["quality"]["valid_rows"] == 1
    assert response.json()["issues"][0]["code"] == "invalid_integer"

    formula = xlsx([("DEMO-A", "2026-01-01", "=5+5", 4)])
    result = client.post("/v1/runs/import", headers=headers(XLSX), content=formula)
    assert result.status_code == 422
    assert result.json()["error"]["code"] == "unsupported_workbook"
    assert client.get("/v1/runs").json()["total"] == 0


def test_workbook_error_cells_do_not_enter_capacity_kpis(client):
    workbook = Workbook()
    sheet = workbook.active
    sheet.append(list(MAPPING.values()))
    sheet.append(("DEMO-A", "2026-01-01", 10, "9"))
    sheet["D2"].data_type = "e"
    sheet.append(("DEMO-B", "2026-01-01", 10, 2))
    buffer = BytesIO()
    workbook.save(buffer)

    response = client.post("/v1/runs/import", headers=headers(XLSX), content=buffer.getvalue())
    assert response.status_code == 201
    run = response.json()
    assert run["metrics"]["period"] == {"bed_days": 10, "occupied_bed_days": 2, "occupancy_pct": 20}
    assert client.get(f"/v1/runs/{run['id']}/issues").json()["items"] == [
        {"line": 2, "code": "invalid_integer", "field": "occupied"},
    ]


def test_workbook_archive_restrictions_and_preview_errors(client):
    buffer = BytesIO()
    with ZipFile(buffer, "w") as archive:
        archive.writestr("xl/vbaProject.bin", b"synthetic fixture")
    for body in (buffer.getvalue(), b"not a workbook"):
        assert client.post("/v1/imports/preview", headers=headers(XLSX), content=body).status_code == 422

    rejected = client.post("/v1/runs/import", headers=headers(synthetic_only=False), content=GOLDEN)
    assert rejected.status_code == 422
    invalid_scope = {**SCOPE, "expected_units": ["SENSITIVE-UNVERIFIED"]}
    rejected = client.post("/v1/runs/import", headers=headers(scope=invalid_scope), content=GOLDEN)
    assert rejected.status_code == 422
    assert "SENSITIVE-UNVERIFIED" not in rejected.text
    assert client.get("/v1/runs?limit=1000").status_code == 422


def test_demo_persists_across_app_restarts_and_blocks_remote_browser_origin(tmp_path):
    db = tmp_path / "demo.sqlite3"
    with TestClient(create_app(db)) as client:
        remote = client.post("/v1/runs/demo", headers={"origin": "https://example.invalid"})
        assert remote.status_code == 403
        run = client.post("/v1/runs/demo").json()
        assert run["metrics"]["valid_unit_days"] == 267
        assert run["metrics"]["period"] == {"bed_days": 17760, "occupied_bed_days": 13254, "occupancy_pct": 74.63}
        assert run["metrics"]["latest_day"] == {"beds": 200, "occupied": 139, "occupancy_pct": 69.5, "reporting_units": 3}
        assert run["metrics"]["completeness_pct"] == 98.89
        assert run["report_status"] == "draft_requires_human_review"
    with TestClient(create_app(db)) as reopened:
        assert reopened.get(f"/v1/runs/{run['id']}").json() == run


def test_mapped_csv_physical_lines_and_missing_last_day(client):
    data = (
        b'\xef\xbb\xbfused,capacity,ward,date\r\n'
        b'2,4,"DEMO-\r\nA",2026-01-01\r\n'
        b'3,6,DEMO-A,2026-01-01\r\n'
    )
    run = client.post("/v1/runs/import", headers=headers(), content=data).json()
    assert run["source"]["columns"] == {"unit": 3, "day": 4, "beds": 2, "occupied": 1}
    assert run["quality"]["input_rows"] == 2
    assert run["metrics"]["period"]["occupancy_pct"] == 50
    assert run["metrics"]["latest_day"] == {"beds": None, "occupied": None, "occupancy_pct": None, "reporting_units": 0}
    assert client.get(f"/v1/runs/{run['id']}/issues").json()["items"][0]["line"] == 2
    assert client.get(f"/v1/runs/{run['id']}/rows").json()["items"][0]["line"] == 4


def test_xlsx_native_date_and_non_midnight_quarantine(client):
    data = xlsx([("DEMO-A", date(2026, 1, 1), 8, 4), ("DEMO-B", datetime(2026, 1, 2, 13), 20, 2)])
    response = client.post("/v1/runs/import", headers=headers(XLSX), content=data)
    assert response.status_code == 201
    run = response.json()
    assert run["metrics"]["period"]["occupancy_pct"] == 50
    assert client.get(f"/v1/runs/{run['id']}/issues").json()["items"] == [
        {"line": 3, "code": "invalid_date", "field": "day"},
    ]


def test_upload_limits_and_host_guard(client):
    def oversized_chunks():
        for _ in range(17):
            yield b" " * (64 * 1024)

    streamed = client.post("/v1/imports/preview", headers=headers(), content=oversized_chunks())
    assert streamed.status_code == 413
    assert streamed.json()["error"]["code"] == "file_too_large"

    for codec, worksheet in (
        (ZIP_DEFLATED, b" " * (8 * 1024 * 1024 + 1)),
        (ZIP_BZIP2, b"<worksheet/>"),
    ):
        buffer = BytesIO()
        with ZipFile(buffer, "w", compression=codec) as archive:
            archive.writestr("xl/worksheets/sheet1.xml", worksheet)
        result = client.post("/v1/imports/preview", headers=headers(XLSX), content=buffer.getvalue())
        assert result.status_code == 422
        assert result.json()["error"]["code"] == "unsupported_workbook"

    result = client.get("/v1/runs", headers={"host": "foreign.invalid"})
    assert result.status_code == 400
    assert result.headers["cache-control"] == "no-store"


def test_evidence_insert_failure_rolls_back_whole_run(tmp_path):
    db = tmp_path / "rollback.sqlite3"
    with TestClient(create_app(db)) as client:
        with sqlite3.connect(db, autocommit=True) as connection:
            connection.execute(
                "CREATE TRIGGER fail_evidence BEFORE INSERT ON evidence BEGIN SELECT RAISE(ABORT, 'test-only'); END",
            )
        failed = client.post("/v1/runs/demo")
        assert failed.status_code == 503
        assert "test-only" not in failed.text
        assert client.get("/v1/runs").json()["total"] == 0
        with sqlite3.connect(db, autocommit=True) as connection:
            assert connection.execute("SELECT COUNT(*) FROM runs").fetchone()[0] == 0
            assert connection.execute("SELECT COUNT(*) FROM audit_events").fetchone()[0] == 0
            connection.execute("DROP TRIGGER fail_evidence")
        assert client.post("/v1/runs/demo").status_code == 201


def test_concurrent_run_creations_are_complete_and_distinct(client):
    def create(_: int):
        return client.post("/v1/runs/demo")

    with ThreadPoolExecutor(max_workers=4) as pool:
        responses = list(pool.map(create, range(4)))
    assert all(response.status_code == 201 for response in responses)
    ids = {response.json()["id"] for response in responses}
    assert len(ids) == client.get("/v1/runs").json()["total"] == 4
    for run_id in ids:
        assert client.get(f"/v1/runs/{run_id}/rows").json()["total"] == 267


def test_error_envelope_matches_openapi(client):
    schema = client.get("/openapi.json").json()
    error = schema["paths"]["/v1/imports/preview"]["post"]["responses"]["422"]
    assert error["content"]["application/json"]["schema"]["$ref"] == "#/components/schemas/ErrorBody"
    rejected = client.get("/v1/imports/preview")
    assert rejected.status_code == 405
    assert rejected.json()["error"]["code"] == "method_not_allowed"
    assert rejected.headers["allow"] == "POST"


def test_workbook_unsupported_package_paths_are_rejected(client):
    buffer = BytesIO()
    with ZipFile(buffer, "w") as archive:
        archive.writestr("xl/worksheets/sheet1.xml", b"<worksheet/>")
        archive.writestr("../outside.xml", b"<synthetic/>")
    response = client.post("/v1/imports/preview", headers=headers(XLSX), content=buffer.getvalue())
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "unsupported_workbook"


def test_persistence_excludes_rejected_source_values_and_headers(tmp_path):
    db = tmp_path / "redacted.sqlite3"
    custom_mapping = {"unit": "unit_label", "day": "recorded_day", "beds": "bed_qty", "occupied": "count_used"}
    content = b"unit_label,recorded_day,bed_qty,count_used\nSYNTHETIC-REJECTED-TEXT,2026-01-01,10,2\n"
    with TestClient(create_app(db)) as client:
        result = client.post("/v1/runs/import", headers=headers(mapping=custom_mapping), content=content)
        assert result.status_code == 201
        assert result.json()["quality"]["quarantined_rows"] == 1
        run_id = result.json()["id"]
        assert client.get(f"/v1/runs/{run_id}/issues").json()["items"] == [
            {"line": 2, "code": "unknown_unit", "field": "unit"},
        ]
    database = db.read_bytes()
    assert b"SYNTHETIC-REJECTED-TEXT" not in database
    assert all(header.encode() not in database for header in custom_mapping.values())
