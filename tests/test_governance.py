"""Sprint 2 authorization, migration and synthetic workflow acceptance."""

import sqlite3
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
from secrets import token_urlsafe
from uuid import uuid4

from openpyxl import load_workbook

from backend.gothi.exporting import xlsx_report
from backend.gothi.storage import MIGRATION_1
from backend.gothi.workflow import demo_workflow


HEADER = {"content-type": "text/csv", "X-Gothi-Import": (
    '{"synthetic_only":true,"scope":{"start":"2026-02-01","end":"2026-02-02",'
    '"expected_units":["DEMO-A","DEMO-B"]},"mapping":{"unit":"unit","day":"day","beds":"beds","occupied":"occupied"}}'
)}
CLEAN = (b"unit,day,beds,occupied\nDEMO-A,2026-02-01,100,50\nDEMO-B,2026-02-01,10,10\n"
         b"DEMO-A,2026-02-02,100,100\nDEMO-B,2026-02-02,10,8\n")
DIRTY = CLEAN + b"DEMO-A,2026-02-02,100,99\n"


def account(admin, username, role):
    credentials = {"username": username, "password": token_urlsafe(20)}
    response = admin.post("/v1/governance/users", json=dict(credentials, role=role))
    assert response.status_code == 201
    assert admin.put(f"/v1/copilot/facilities/{response.json()['id']}", json={"facilities":["DEMO-A","DEMO-B","DEMO-C"]}).status_code == 200
    return credentials, response.json()["id"]


def login(client, credentials):
    auth = client.post("/v1/session/login", json=credentials)
    assert auth.status_code == 200
    client.headers["X-Gothi-CSRF"] = auth.json()["csrf"]


def import_run(client, content=CLEAN):
    response = client.post("/v1/runs/import", headers=HEADER, content=content)
    assert response.status_code == 201, response.text
    return response.json()["id"]


def submit(client, run_id):
    response = client.post("/v1/reports", json={"run_id": run_id})
    assert response.status_code == 201
    report = response.json()
    url = f"/v1/reports/{report['report_id']}/{report['version']}"
    assert client.post(f"{url}/submit").status_code == 200
    return url


def test_rbac_and_session_controls(tmp_path, client_factory):
    db = tmp_path / "rbac.sqlite3"
    with client_factory(db) as admin, client_factory(db, authenticate=False) as client:
        assert client.get("/v1/runs").status_code == 401
        assert client.post("/v1/runs/import", content=b"different format").status_code == 401
        credentials, user_id = account(admin, "demo-viewer", "executive")
        login(client, credentials)
        assert client.get("/v1/session").json()["user"]["role"] == "executive"
        assert client.get("/v1/runs").status_code == 403
        assert client.get("/v1/governance/audit").status_code == 403
        assert client.post("/v1/governance/users", json={"role": "admin", **credentials}).status_code == 403
        assert client.post("/v1/reports", json={"run_id": str(uuid4())}).status_code == 403
        assert client.get(f"/v1/reports/{uuid4()}/1").status_code == 404
        assert admin.post("/v1/runs/demo", headers={"X-Gothi-CSRF": "incorrect"}).status_code == 403
        assert admin.post(f"/v1/governance/users/{user_id}/deactivate").status_code == 204
        assert client.get("/v1/session").status_code == 401
        assert admin.post("/v1/session/logout").status_code == 204
        assert admin.get("/v1/session").status_code == 401


def test_expiry_and_login_limiter(tmp_path, client_factory):
    db = tmp_path / "timeout.sqlite3"
    with client_factory(db) as admin, client_factory(db, authenticate=False) as client:
        credentials, _ = account(admin, "demo-analyst", "analyst")
        login(client, credentials)
        token = client.cookies.get("gothi_session")
        with sqlite3.connect(db) as sql:
            assert token.encode().hex() not in repr(sql.execute("SELECT digest FROM sessions").fetchall())
            assert all(row[0] != token for row in sql.execute("SELECT digest FROM sessions"))
            sql.execute("UPDATE sessions SET expires=0")
        assert client.get("/v1/session").status_code == 401
        for _ in range(6):
            assert client.post("/v1/session/login", json={
                "username": credentials["username"], "password": token_urlsafe(20),
            }).status_code == 401
        assert client.post("/v1/session/login", json=credentials).status_code == 429


def test_full_governance_with_exports_and_concurrent_approval(tmp_path, client_factory):
    db = tmp_path / "workflow.sqlite3"
    with (client_factory(db) as admin, client_factory(db, authenticate=False) as analyst,
          client_factory(db, authenticate=False) as reviewer, client_factory(db, authenticate=False) as executive):
        for client, name, role in ((analyst, "demo-analyst", "analyst"), (reviewer, "demo-reviewer", "reviewer"),
                                   (executive, "demo-viewer", "executive")):
            login(client, account(admin, name, role)[0])

        assert admin.put("/v1/governance/policy", json={
            "occupancy_threshold": 75, "change_threshold": 20, "blocking_codes": ["duplicate_unit_day"],
        }).status_code == 200
        bad = submit(analyst, import_run(analyst, DIRTY))
        assert executive.get(bad).status_code == 404
        assert executive.get(f"{bad}/export/pdf").status_code == 404
        assert reviewer.post(f"{bad}/review/approve", json={}).json()["error"]["code"] == "quality_blocked"
        assert reviewer.post(f"{bad}/review/changes", json={}).status_code == 422
        assert reviewer.post(f"{bad}/review/changes", json={"comment": "صحّح التكرار"}).status_code == 200
        run = import_run(analyst)
        form = {"run_id": run}
        revision = analyst.post(f"{bad}/revise", json=form)
        assert revision.status_code == 201
        url = f"/v1/reports/{revision.json()['report_id']}/2"
        draft = analyst.get(f"{url}/export/xlsx")
        assert draft.status_code == 200
        assert load_workbook(BytesIO(draft.content)).worksheets[0]["B4"].value == "مسودة"
        assert analyst.post(f"{url}/submit").status_code == 200
        assert analyst.post(f"{url}/review/approve", json={}).status_code == 403

        def approve(_):
            return reviewer.post(f"{url}/review/approve", json={}).status_code

        with ThreadPoolExecutor(max_workers=2) as threads:
            assert sorted(threads.map(approve, range(2))) == [200, 409]
        result = executive.get(url).json()
        assert result["status"] == "APPROVED"
        assert result["snapshot"]["period"]["metrics"]["period"] == {
            "bed_days": 220, "occupied_bed_days": 168, "occupancy_pct": 76.36,
        }
        assert result["snapshot"]["period"]["metrics"]["completeness_pct"] == 100
        assert result["snapshot"]["facilities"][0]["metrics"]["period"]["occupancy_pct"] == 75
        assert [item["metrics"]["period"]["occupancy_pct"] for item in result["snapshot"]["trend"]] == [54.55, 98.18]
        assert result["snapshot"]["period"]["source_lines"] == [2, 3, 4, 5]
        assert {item["code"] for item in result["snapshot"]["alerts"]} == {"occupancy_threshold", "operational_change"}
        assert result["snapshot"]["run"]["id"] == run
        assert result["snapshot"]["definitions"][0]["version"] == "1.0.0"
        assert len(result["evidence_sha256"]) == 64
        assert analyst.get(bad).json()["status"] == "CHANGES_REQUESTED"
        pdf = executive.get(f"{url}/export/pdf")
        assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF")
        xlsx = executive.get(f"{url}/export/xlsx")
        book = load_workbook(BytesIO(xlsx.content))
        assert all(sheet.sheet_view.rightToLeft for sheet in book.worksheets)
        assert not any(cell.data_type == "f" for sheet in book for row in sheet for cell in row)
        formula_like = ("=1+1", "+1+1", "-1+1", "@SUM(1)")
        projection = {**result, "snapshot": {**result["snapshot"], "limitations": formula_like}}
        projected_book = load_workbook(BytesIO(xlsx_report(projection)))
        assert [c.value for row in projected_book.worksheets[0] for c in row
                if c.data_type == "s" and c.value in formula_like] == list(formula_like)
        alerts = analyst.get("/v1/alerts").json()
        alert = next(item for item in alerts if item["run_id"] == run)
        assert reviewer.post(f"/v1/alerts/{alert['id']}/acknowledge").status_code == 204
        assert any(item["id"] == alert["id"] and item["status"] == "ACKNOWLEDGED"
                   for item in analyst.get("/v1/alerts").json())
        assert executive.get(url).json()["evidence_sha256"] == result["evidence_sha256"]
        third = analyst.post(f"{url}/revise", json=form)
        assert third.status_code == 201
        next_url = f"/v1/reports/{revision.json()['report_id']}/3"
        assert analyst.post(f"{next_url}/submit").status_code == 200
        assert executive.get(url).json()["status"] == "APPROVED"
        assert reviewer.post(f"{next_url}/review/approve", json={}).status_code == 200
        assert executive.get(url).json()["status"] == "SUPERSEDED"
        assert executive.get(url).json()["evidence_sha256"] == result["evidence_sha256"]
        audit = admin.get("/v1/governance/audit?limit=100").json()
        events = {item["action"] for item in audit}
        assert {"auth.login", "data.imported", "data.validated", "analytics.completed",
                "report.created", "report.revised", "report.changes_requested", "report.approved",
                "report.superseded", "report.exported", "admin.policy_updated"} <= events
        assert all(item["correlation_id"] for item in audit)
        approval = next(event for event in audit if event["action"] == "report.approved")
        assert approval["metadata"]["blocking_codes"] == "duplicate_unit_day"


def test_invalid_import_audits_only_its_error_code(tmp_path, client_factory):
    with client_factory(tmp_path / "rejected.sqlite3") as client:
        response = client.post("/v1/imports/preview", headers=HEADER, content=b"unmapped,private_fixture_marker")
        assert response.status_code == 422
        event = client.get("/v1/governance/audit").json()[0]
        assert event["action"] == "data.validation_rejected"
        assert event["outcome"] == "rejected"
        assert event["correlation_id"] == response.headers["x-request-id"]
        assert event["metadata"] == {"code": response.json()["error"]["code"]}


def test_admin_cannot_approve_own_report(tmp_path, client_factory):
    with client_factory(tmp_path / "self.sqlite3") as admin:
        url = submit(admin, import_run(admin))
        assert admin.post(f"{url}/review/approve", json={}).json()["error"]["code"] == "self_review"


def test_migration_preserves_version_one_run_and_evidence(tmp_path, client_factory):
    db = tmp_path / "legacy.sqlite3"
    run_id = str(uuid4())
    workflow = demo_workflow()
    summary = {
        "id": run_id, "created_at": "2026-12-01T00:00:00Z", "source": workflow.source.model_dump(mode="json"),
        "scope": workflow.scope.model_dump(mode="json"), "quality": workflow.validation.quality.model_dump(),
    }
    from json import dumps

    with sqlite3.connect(db) as sql:
        for statement in MIGRATION_1:
            sql.execute(statement)
        sql.execute("INSERT INTO runs VALUES(?,?,'analyzed',?,?)",
                    (run_id, summary["created_at"], dumps(summary),
                     dumps({**summary, "metrics": workflow.analyze().model_dump()})))
        sql.executemany("INSERT INTO evidence VALUES(?,?,?,?)", (
            (run_id, "row", index, row.model_dump_json()) for index, row in enumerate(workflow.validation.rows)
        ))
    with client_factory(db) as admin:
        assert admin.get(f"/v1/runs/{run_id}").json()["metrics"]["valid_unit_days"] == 267
        rows = admin.get(f"/v1/runs/{run_id}/rows?limit=1").json()
        assert rows["total"] == 267 and rows["items"][0]["unit"] == "DEMO-A"
        assert admin.post("/v1/reports", json={"run_id": run_id}).status_code == 201
    with sqlite3.connect(db) as sql:
        assert sql.execute("PRAGMA user_version").fetchone() == (6,)
        assert sql.execute("SELECT summary FROM runs WHERE id=?", (run_id,)).fetchone() == (dumps(summary),)
