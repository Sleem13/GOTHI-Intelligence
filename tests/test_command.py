"""Command Center HTTP contract and scoped numerical oracles."""

from secrets import token_urlsafe
from uuid import uuid4

from scripts.evaluate_sprint02 import BODY, HEADERS, check, sign_in


def test_scoped_run_and_revocation(client_factory, tmp_path):
    path = tmp_path / "scope.db"
    with client_factory(path) as admin, client_factory(path, authenticate=False) as analyst:
        run = check(admin.post("/v1/runs/import", headers=HEADERS, content=BODY), 201)
        secret = token_urlsafe(22)
        actor = check(admin.post("/v1/governance/users", json={
            "username": "exercise-reader", "role": "analyst", "password": secret}), 201)
        uri = "/v1/command/view"
        assert analyst.get(uri, params={"run_id": run["id"]}).status_code == 401
        sign_in(analyst, "exercise-reader", secret)
        grant = f"/v1/copilot/facilities/{actor['id']}"
        check(admin.put(grant, json={"facilities": ["DEMO-B"]}))
        cat = check(analyst.get("/v1/command/catalog"))
        assert [f["id"] for f in cat["facilities"]] == ["DEMO-B"]
        assert [r["id"] for r in cat["runs"]] == [run["id"]]
        params = {"run_id": run["id"], "start": "2026-02-01", "end": "2026-02-02"}
        data = check(analyst.get(uri, params=params))
        assert data["metrics"]["period"] == {"bed_days": 20, "occupied_bed_days": 18, "occupancy_pct": 90}
        assert data["metrics"]["completeness_pct"] == 100
        assert data["source_lines"] == [3, 5]
        assert [d["metrics"]["period"]["occupied_bed_days"] for d in data["trend"]] == [10, 8]
        assert data["briefing"]["highest"] == data["briefing"]["lowest"] == ["DEMO-B"]
        later = check(analyst.get(uri, params={**params, "start":"2026-02-02","end":"2026-02-02"}))
        assert later["briefing"]["previous"]["points"] == -20
        assert later["briefing"]["previous"]["source_lines"] == [3]
        denied = analyst.get(uri, params={**params, "facility": "DEMO-A"})
        missing = analyst.get(uri, params={"run_id": str(uuid4())})
        assert denied.status_code == missing.status_code == 404
        assert denied.json()["error"]["code"] == missing.json()["error"]["code"]
        check(admin.put(grant, json={"facilities": []}))
        assert analyst.get(uri, params=params).status_code == 404
        assert check(analyst.get("/v1/command/catalog"))["runs"] == []


def test_report_is_frozen_and_requires_full_authorized_scope(client_factory, tmp_path):
    import sqlite3

    path = tmp_path / "report.db"
    with client_factory(path) as admin, client_factory(path, authenticate=False) as reviewer:
        run = check(admin.post("/v1/runs/import", headers=HEADERS, content=BODY), 201)
        info = check(admin.post("/v1/reports", json={"run_id": run["id"]}), 201)
        report = f"/v1/reports/{info['report_id']}/1"
        params = {"report_id": info["report_id"], "version": 1, "facility": "DEMO-A",
                  "start": "2026-02-02", "end": "2026-02-03"}
        assert admin.get("/v1/command/view", params=params).status_code == 404
        reviewer_secret = token_urlsafe(20)
        actor = check(admin.post("/v1/governance/users", json={
            "username": "exercise-reviewer", "role": "reviewer", "password": reviewer_secret}), 201)
        check(admin.put(f"/v1/copilot/facilities/{actor['id']}", json={"facilities":["DEMO-A","DEMO-B"]}))
        sign_in(reviewer, "exercise-reviewer", reviewer_secret)
        check(admin.post(report + "/submit"))
        check(reviewer.post(report + "/review/approve", json={}))
        snapshot = check(admin.get(report))
        assert "observations" not in snapshot["snapshot"]
        with sqlite3.connect(path) as db:
            db.execute("DELETE FROM evidence WHERE run_id=?", (run["id"],))
        uri = "/v1/command/view"
        frozen = check(admin.get(uri, params=params))
        assert frozen["metrics"]["period"]["occupancy_pct"] == 90
        assert frozen["metrics"]["valid_unit_days"] == 2
        assert frozen["source_lines"] == [4, 6]
        assert [d["metrics"]["period"]["occupancy_pct"] for d in frozen["trend"]] == [100, 80]
        assert frozen["source"]["sha256"] == snapshot["evidence_sha256"]
        check(admin.put(f"/v1/copilot/facilities/{actor['id']}", json={"facilities": ["DEMO-A"]}))
        assert check(reviewer.get("/v1/command/catalog"))["reports"] == []
        assert reviewer.get(uri, params=params).status_code == 404
        assert admin.get(uri, params={**params, "run_id": run["id"]}).status_code == 422
        assert admin.get(uri, params={**params, "start": "2026-01-30"}).status_code == 422
        with sqlite3.connect(path) as db:
            db.execute("UPDATE report_versions SET snapshot=json_remove(snapshot,'$.observations')")
        assert admin.get(uri, params=params).status_code == 409
        assert admin.get(report).status_code == 409
        assert admin.get(report + "/export/pdf").status_code == 409
        # Recreate an authentic v3 layout, then upgrade the historical snapshot.
        with sqlite3.connect(path) as db:
            for statement in ("DROP TABLE approval_seals","DROP TRIGGER governance_audit_no_update",
                              "DROP TRIGGER governance_audit_no_delete","DROP INDEX report_version_run",
                              "DROP INDEX alert_run","PRAGMA user_version=3"):
                db.execute(statement)
        from backend.gothi.storage import SqliteRuns
        SqliteRuns(path).migrate()
        with sqlite3.connect(path) as db:
            assert db.execute("SELECT origin FROM approval_seals").fetchone() == ("migration_baseline",)
        legacy = check(admin.get(uri, params=params))
        assert legacy["metrics"] is None and legacy["trend"] == []
        historical = check(admin.get(uri, params={"report_id": info["report_id"], "version": 1}))
        assert historical["metrics"]["period"]["occupancy_pct"] == 75.68


def test_quality_visibility_and_missing_observations(client_factory, tmp_path):
    from scripts.evaluate_sprint02 import DIRTY

    with client_factory(tmp_path / "issues.db") as admin:
        run = check(admin.post("/v1/runs/import", headers=HEADERS, content=DIRTY), 201)
        uri = "/v1/command/view"
        full = check(admin.get(uri, params={"run_id": run["id"]}))
        ranked = set(full["briefing"]["highest"] + full["briefing"]["lowest"])
        assert all(item["id"] not in ranked for item in full["facilities"] if item["metrics"]["completeness_pct"] < 100)
        assert {issue["line"] for issue in full["issues"]} == {4, 9, 10, 11}
        subset = check(admin.get(uri, params={"run_id": run["id"], "facility": "DEMO-B",
                                             "start": "2026-02-04", "end": "2026-02-04"}))
        assert subset["issues_available"] is False and subset["issues"] == []
        assert subset["metrics"]["period"]["occupancy_pct"] is None
        assert subset["metrics"]["completeness_pct"] == 0
        assert subset["source_lines"] == [] and subset["source"]["sha256"] is None
        assert subset["briefing"]["highest"] == []
        assert subset["gaps"] == [{"unit": "DEMO-B", "day": "2026-02-04", "status": "invalid"}]
