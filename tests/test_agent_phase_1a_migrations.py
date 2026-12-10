"""Phase 1A schema v7 migration, rollback, and PostgreSQL dialect verification tests."""

from __future__ import annotations

import json
from pathlib import Path
from secrets import token_urlsafe

import pytest
from fastapi.testclient import TestClient

from backend.gothi.db_adapter import CURRENT_SCHEMA_VERSION, load_sql_migration
from backend.gothi.storage import SqliteRuns
from scripts.evaluate_sprint02 import check, sign_in
from tests.test_critical_care_phase_c1 import GOLDEN_PATH, _build_master_from_golden
from tests.test_institutional_phase_b import XLSX_MIME


def test_sqlite_v7_migration_preserves_v6_data_and_supports_clean_rollback(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    db_path = tmp_path / "phase1a_v7.sqlite3"
    admin_pw = token_urlsafe(24)
    monkeypatch.setenv("GOTHI_BOOTSTRAP_ADMIN", "mig-admin")
    monkeypatch.setenv("GOTHI_BOOTSTRAP_PASSWORD", admin_pw)

    from backend.gothi.api import create_app

    app = create_app(db_path)
    with TestClient(app) as admin:
        sign_in(admin, "mig-admin", admin_pw)
        run = check(admin.post("/v1/runs/demo"), 201)
        golden = json.loads(GOLDEN_PATH.read_text(encoding="utf-8"))
        for fac in golden["synthetic_facilities"]:
            check(admin.post("/v2/facilities", json={
                "facility_code": fac["facility_code"],
                "name_ar": fac["name_ar"],
                "name_en": fac["name_en"],
                "verification_status": "synthetic_fixture",
                "domains": ["critical_care"],
            }), 201)
        check(admin.post("/v2/periods", json={"period_key": "2026-10"}), 201)
        master_bytes = _build_master_from_golden(golden)
        check(admin.post(
            "/v2/documents/register",
            headers={
                "Content-Type": XLSX_MIME,
                "X-Gothi-Institutional-Import": json.dumps({
                    "period_key": "2026-10",
                    "logical_key": "2026-10:master",
                    "data_classification": "synthetic_demonstration",
                }),
            },
            content=master_bytes,
        ), 201)
        snap = check(admin.post("/v2/critical-care/snapshots", json={"period_key": "2026-10"}), 201)

    store = SqliteRuns(db_path)
    with store.transaction() as db:
        assert store.schema_version(db) == CURRENT_SCHEMA_VERSION == 8
        assert db.execute("SELECT COUNT(*) FROM institutional_policy_versions").fetchone()[0] == 6
        assert db.execute("SELECT COUNT(*) FROM kpi_definitions_v2 WHERE domain_code='critical_care'").fetchone()[0] == 13
        assert db.execute("SELECT COUNT(*) FROM calculation_snapshots WHERE id=?", (snap["id"],)).fetchone()[0] == 1

    # Roll back v8 -> v7 -> v6 and verify v1-v6 data remains intact while v7 tables are removed
    assert store.rollback_migration(6) == 6
    with store.transaction() as db:
        assert store.schema_version(db) == 6
        tables = {r[0] for r in db.execute("SELECT name FROM sqlite_schema WHERE type='table'").fetchall()}
        assert "agent_tasks" not in tables
        assert "agent_task_checkpoints" not in tables
        assert "agent_task_traces" not in tables
        assert "institutional_policy_versions" not in tables
        assert db.execute("SELECT COUNT(*) FROM runs WHERE id=?", (run["id"],)).fetchone()[0] == 1
        assert db.execute("SELECT COUNT(*) FROM calculation_snapshots WHERE id=?", (snap["id"],)).fetchone()[0] == 1

    # Re-migrate forward v6 -> v8 cleanly
    store.migrate()
    with store.transaction() as db:
        assert store.schema_version(db) == 8
        assert db.execute("SELECT COUNT(*) FROM institutional_policy_versions").fetchone()[0] == 6
        assert db.execute("SELECT COUNT(*) FROM calculation_snapshots WHERE id=?", (snap["id"],)).fetchone()[0] == 1


def test_postgres_v7_sql_dialect_and_rollback_files_are_clean() -> None:
    pg_up = load_sql_migration("postgres", "v7_agent_core.sql")
    pg_down = load_sql_migration("postgres", "v7_agent_core_rollback.sql")
    sq_up = load_sql_migration("sqlite", "v7_agent_core.sql")
    sq_down = load_sql_migration("sqlite", "v7_agent_core_rollback.sql")

    assert len(pg_up) >= 8
    assert len(pg_down) == 8
    assert len(sq_up) >= 9
    assert len(sq_down) == 9

    joined_pg = "\n".join(pg_up)
    assert "PRAGMA" not in joined_pg.upper()
    assert "INSERT OR IGNORE" not in joined_pg.upper()
    assert "DOUBLE PRECISION" in joined_pg.upper()
    assert "ON CONFLICT (policy_id, version) DO NOTHING" in joined_pg
    assert any("DROP TABLE IF EXISTS agent_tasks" in stmt for stmt in pg_down)
