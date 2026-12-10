"""Unit and live integration tests for the PostgreSQL serving persistence adapter."""

from __future__ import annotations

import concurrent.futures
import http.cookiejar
import json
import os
import socket
import sys
import threading
import time
import types
import urllib.error
import urllib.request
from collections.abc import Mapping
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from secrets import token_urlsafe
from uuid import uuid4

import pytest
import uvicorn
from fastapi.testclient import TestClient

from backend.gothi import api as api_mod
from backend.gothi.api import create_app
from backend.gothi.db_adapter import (
    is_postgres,
    json_array_each_sql,
    json_extract_text,
    json_param_each_sql,
    report_visible_sql,
    run_visible_sql,
    translate_qmark_to_pg,
)
from backend.gothi.postgres_store import PostgresConfig, PostgresRuns, _pg_ddl
from backend.gothi.storage import SqliteRuns, create_store
from scripts.evaluate_sprint02 import BODY, HEADERS, check, sign_in
from scripts.migrate_sqlite_to_postgres_serving import migrate_sqlite_to_serving


class _FakePgDb:
    dialect = "postgresql"


class _CaseInsensitiveHeaders(Mapping[str, str]):
    """Case-insensitive HTTP response headers preserving RFC 9110 semantics."""

    def __init__(self, items):
        self._store: dict[str, str] = {k.lower(): v for k, v in items}

    def __getitem__(self, key: str) -> str:
        return self._store[key.lower()]

    def __iter__(self):
        return iter(self._store)

    def __len__(self) -> int:
        return len(self._store)


@dataclass
class _HttpResp:
    status_code: int
    headers: _CaseInsensitiveHeaders
    body: bytes

    def json(self):
        return json.loads(self.body.decode("utf-8"))

    @property
    def text(self) -> str:
        return self.body.decode("utf-8", errors="replace")


class _LoopbackClient:
    """Dependency-free loopback HTTP client bypassing proxy env vars."""

    def __init__(self, base_url: str, *, cookies: dict[str, str] | None = None, timeout: float = 15.0):
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.headers: dict[str, str] = {}
        self._jar = http.cookiejar.CookieJar()
        self._opener = urllib.request.build_opener(
            urllib.request.ProxyHandler({}),
            urllib.request.HTTPCookieProcessor(self._jar),
        )
        self._extra_cookies = dict(cookies or {})

    @property
    def cookies(self) -> dict[str, str]:
        out = dict(self._extra_cookies)
        for c in self._jar:
            out[c.name] = c.value
        return out

    def _request(self, method: str, path: str, *, json_body=None, content: bytes | None = None, headers=None) -> _HttpResp:
        hdrs = dict(self.headers)
        if headers:
            hdrs.update(headers)
        if self._extra_cookies and "Cookie" not in hdrs:
            hdrs["Cookie"] = "; ".join(f"{k}={v}" for k, v in self._extra_cookies.items())
        data = content
        if json_body is not None:
            data = json.dumps(json_body).encode("utf-8")
            hdrs.setdefault("Content-Type", "application/json")
        req = urllib.request.Request(self.base_url + path, data=data, headers=hdrs, method=method)
        try:
            with self._opener.open(req, timeout=self.timeout) as resp:
                return _HttpResp(resp.status, _CaseInsensitiveHeaders(resp.headers.items()), resp.read())
        except urllib.error.HTTPError as err:
            return _HttpResp(err.code, _CaseInsensitiveHeaders(err.headers.items()), err.read())

    def get(self, path: str, **kw) -> _HttpResp:
        return self._request("GET", path, **kw)

    def post(self, path: str, *, json=None, content=None, headers=None) -> _HttpResp:
        return self._request("POST", path, json_body=json, content=content, headers=headers)

    def put(self, path: str, *, json=None, content=None, headers=None) -> _HttpResp:
        return self._request("PUT", path, json_body=json, content=content, headers=headers)

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False


@contextmanager
def _serve_app(app):
    """Run one FastAPI app lifespan on a loopback ephemeral port for real concurrent HTTP tests."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]

    config = uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning")
    server = uvicorn.Server(config)
    server.install_signal_handlers = lambda: None  # type: ignore[method-assign]
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    deadline = time.monotonic() + 15.0
    while not server.started:
        if not thread.is_alive():
            raise RuntimeError("Local ASGI test server exited before startup completed.")
        if time.monotonic() > deadline:
            server.should_exit = True
            raise TimeoutError("Timed out waiting for local ASGI test server startup.")
        time.sleep(0.02)
    try:
        yield f"http://127.0.0.1:{port}"
    finally:
        server.should_exit = True
        thread.join(timeout=15.0)


# ---------------------------------------------------------------------------
# Unit tests (always run — no PostgreSQL server required)
# ---------------------------------------------------------------------------


def test_translate_qmark_preserves_string_literals_and_escapes_percent():
    assert translate_qmark_to_pg("SELECT * FROM t WHERE id=? AND name='a?b'") == (
        "SELECT * FROM t WHERE id=%s AND name='a?b'"
    )
    assert translate_qmark_to_pg("SELECT 'it''s ?' AS lbl, x FROM t WHERE y LIKE '%foo%' AND z=?") == (
        "SELECT 'it''s ?' AS lbl, x FROM t WHERE y LIKE '%%foo%%' AND z=%s"
    )
    assert translate_qmark_to_pg("CREATE FUNCTION f() AS $$ BEGIN RAISE EXCEPTION 'err?'; END; $$") == (
        "CREATE FUNCTION f() AS $$ BEGIN RAISE EXCEPTION 'err?'; END; $$"
    )


def test_dialect_sql_helpers_generate_valid_sqlite_and_postgres_expressions():
    pg = _FakePgDb()
    assert is_postgres(pg) is True
    assert is_postgres(object()) is False

    assert "json_extract(summary, '$.scope.start')" == json_extract_text(object(), "summary", ("scope", "start"))
    assert "((summary::jsonb) #>> '{scope,start}')" == json_extract_text(pg, "summary", ("scope", "start"))
    assert "json_each(" in json_array_each_sql(object(), "summary", ("scope", "expected_units"))
    assert "jsonb_array_elements_text(" in json_array_each_sql(pg, "summary", ("scope", "expected_units"))
    assert "json_each(?)" in json_param_each_sql(object())
    assert "jsonb_array_elements_text((?)::jsonb)" in json_param_each_sql(pg)
    assert "jsonb_array_length" in run_visible_sql(pg)
    assert "jsonb_array_length" in report_visible_sql(pg)

    with pytest.raises(ValueError):
        json_extract_text(pg, "summary; DROP TABLE runs", ("scope",))
    with pytest.raises(ValueError):
        json_extract_text(pg, "summary", ("scope; DROP",))


def test_postgres_config_validation_and_store_factory(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    with pytest.raises(ValueError):
        PostgresConfig(dsn="")
    with pytest.raises(ValueError):
        PostgresConfig(dsn="postgresql://localhost/db", schema="bad-schema!")
    with pytest.raises(ValueError):
        PostgresConfig(dsn="postgresql://localhost/db", pool_min=10, pool_max=4)

    cfg = PostgresConfig(dsn="postgresql://u:p@127.0.0.1:5432/gothi_syn", schema="gothi_srv")
    assert cfg.schema == "gothi_srv"

    # Explicit db_path always preserves backward-compatible SQLite mode.
    monkeypatch.setenv("GOTHI_DB_BACKEND", "postgresql")
    monkeypatch.setenv("GOTHI_DATABASE_URL", "postgresql://u:p@127.0.0.1:5432/gothi_syn")
    assert isinstance(create_store(tmp_path / "local.sqlite3"), SqliteRuns)

    # Without db_path, env selects PostgresRuns.
    store = create_store()
    assert isinstance(store, PostgresRuns)
    assert store.backend_name == "postgresql"

    # Default mode without env selects SqliteRuns.
    monkeypatch.delenv("GOTHI_DB_BACKEND", raising=False)
    monkeypatch.delenv("GOTHI_DATABASE_URL", raising=False)
    default_store = create_store()
    assert isinstance(default_store, SqliteRuns)
    assert default_store.backend_name == "sqlite"


def test_pg_ddl_converts_identity_and_types():
    assert _pg_ddl("PRAGMA user_version = 4") is None
    converted = _pg_ddl(
        "CREATE TABLE governance_audit (id INTEGER PRIMARY KEY, actor TEXT REFERENCES users(id), expires REAL)"
    )
    assert converted is not None
    assert "BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY" in converted
    assert "DOUBLE PRECISION" in converted


def test_lifespan_closes_store_when_startup_fails(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Regression test: startup failure after migrate() must still close the store/pool."""
    closed = []
    app = create_app(tmp_path / "fail_startup.sqlite3")
    original_close = app.state.run_store.close

    def _track_close():
        closed.append(True)
        original_close()

    monkeypatch.setattr(app.state.run_store, "close", _track_close)
    monkeypatch.setattr(
        api_mod.Identity,
        "initialize",
        lambda self: (_ for _ in ()).throw(RuntimeError("simulated startup failure")),
    )
    with pytest.raises(RuntimeError, match="simulated startup failure"):
        with TestClient(app):
            pass
    assert closed == [True]


def test_postgres_store_pool_creation_and_close_are_thread_safe(monkeypatch: pytest.MonkeyPatch):
    """Regression test: concurrent _ensure_pool() creates exactly one pool and close() is idempotent."""
    created: list[object] = []
    closed: list[object] = []

    class _FakePool:
        def __init__(self, **kwargs):
            time.sleep(0.02)
            self.kwargs = kwargs
            created.append(self)

        def get_stats(self):
            return {"pool_size": 2, "pool_available": 2}

        def close(self):
            closed.append(self)

    fake_mod = types.ModuleType("psycopg_pool")
    fake_mod.ConnectionPool = _FakePool  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "psycopg_pool", fake_mod)
    store = PostgresRuns(PostgresConfig(dsn="postgresql://u:p@127.0.0.1:5432/gothi_syn"))

    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        pools = list(pool.map(lambda _: store._ensure_pool(), range(8)))

    assert len(created) == 1
    assert all(p is created[0] for p in pools)
    assert store.pool_stats() == {"pool_size": 2, "pool_available": 2}

    store.close()
    store.close()
    assert len(closed) == 1
    assert store.pool_stats() == {}


def test_loopback_client_headers_are_case_insensitive(tmp_path: Path):
    """Regression test: _LoopbackClient resolves lowercase and mixed-case HTTP headers identically."""
    app = create_app(tmp_path / "hdr_case.sqlite3")
    with _serve_app(app) as base_url:
        with _LoopbackClient(base_url, timeout=15.0) as client:
            resp = client.get("/ready")
            assert resp.status_code == 200
            assert resp.headers.get("x-gothi-storage-backend") == "sqlite"
            assert resp.headers.get("X-Gothi-Storage-Backend") == "sqlite"
            assert resp.headers.get("X-GOTHI-STORAGE-BACKEND") == "sqlite"
            assert "x-request-id" in resp.headers
            assert "X-Request-ID" in resp.headers


# ---------------------------------------------------------------------------
# Live PostgreSQL integration tests (executed when GOTHI_TEST_POSTGRES_URL is set)
# ---------------------------------------------------------------------------


def _live_pg_dsn() -> str | None:
    dsn = os.environ.get("GOTHI_TEST_POSTGRES_URL", "").strip()
    return dsn or None


@pytest.mark.skipif(_live_pg_dsn() is None, reason="Set GOTHI_TEST_POSTGRES_URL to run live PostgreSQL integration tests.")
def test_postgres_serving_end_to_end_concurrency_rollback_and_migration(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    import psycopg

    dsn = _live_pg_dsn()
    assert dsn is not None
    schema = f"gothi_test_{uuid4().hex[:10]}"
    mig_schema = f"gothi_mig_{uuid4().hex[:10]}"

    try:
        # 1. Verify migrations (v1..v8) + rollback (v8->v7->v6->v5->v4->v2) + re-migrate.
        cfg = PostgresConfig(dsn=dsn, schema=schema, pool_min=2, pool_max=10)
        store = PostgresRuns(cfg)
        try:
            store.migrate()
            with store.transaction() as db:
                assert store.schema_version(db) == 8
                assert db.execute("SELECT COUNT(*) FROM facilities").fetchone()[0] >= 3
                assert db.execute("SELECT COUNT(*) FROM financial_coverage_categories").fetchone()[0] == 4
                assert db.execute("SELECT COUNT(*) FROM kpi_definitions_v2 WHERE domain_code = 'critical_care'").fetchone()[0] == 13
                assert db.execute("SELECT COUNT(*) FROM institutional_policy_versions").fetchone()[0] >= 6
                assert db.execute("SELECT COUNT(*) FROM medical_specialties WHERE code = 'NICU_INCUBATORS'").fetchone()[0] == 1
            assert store.rollback_migration(7) == 7
            assert store.rollback_migration(6) == 6
            assert store.rollback_migration(5) == 5
            assert store.rollback_migration(4) == 4
            assert store.rollback_migration(2) == 2
            store.migrate()
            with store.transaction() as db:
                assert store.schema_version(db) == 8
        finally:
            store.close()

        # 2. Run full FastAPI serving workflow against PostgreSQL under a SINGLE ASGI lifespan.
        admin_pw = token_urlsafe(24)
        reviewer_pw = token_urlsafe(24)
        monkeypatch.setenv("GOTHI_DB_BACKEND", "postgresql")
        monkeypatch.setenv("GOTHI_DATABASE_URL", dsn)
        monkeypatch.setenv("GOTHI_PG_SCHEMA", schema)
        monkeypatch.setenv("GOTHI_BOOTSTRAP_ADMIN", "pg-admin")
        monkeypatch.setenv("GOTHI_BOOTSTRAP_PASSWORD", admin_pw)

        app = create_app()
        with _serve_app(app) as base_url:
            with (
                _LoopbackClient(base_url, timeout=15.0) as admin,
                _LoopbackClient(base_url, timeout=15.0) as reviewer,
            ):
                ready_resp = admin.get("/ready")
                ready = check(ready_resp)
                assert ready == {"status": "ready", "mode": "synthetic_only", "schema": 8}
                assert ready_resp.headers.get("X-Gothi-Storage-Backend") == "postgresql"

                sign_in(admin, "pg-admin", admin_pw)
                run = check(admin.post("/v1/runs/import", headers=HEADERS, content=BODY), 201)
                draft = check(admin.post("/v1/reports", json={"run_id": run["id"]}), 201)
                report_path = f"/v1/reports/{draft['report_id']}/1"
                check(admin.post(report_path + "/submit"))

                rev_user = check(
                    admin.post(
                        "/v1/governance/users",
                        json={"username": "pg-reviewer", "role": "reviewer", "password": reviewer_pw},
                    ),
                    201,
                )
                check(admin.put(f"/v1/copilot/facilities/{rev_user['id']}", json={"facilities": ["DEMO-A", "DEMO-B"]}))
                sign_in(reviewer, "pg-reviewer", reviewer_pw)
                check(reviewer.post(report_path + "/review/approve", json={}))

                # 2c. Verify Phase C1 v6 Critical Care provisional KPI registry endpoint on live PostgreSQL.
                cc_kpis = check(admin.get("/v2/critical-care/kpis"))
                assert cc_kpis["approval_status"] == "provisional"
                assert len(cc_kpis["items"]) == 13

                # 2d. Verify Phase 1A/1B agent tools & policy endpoints on live PostgreSQL.
                agent_tools = check(admin.get("/v2/agent/tools"))
                assert len(agent_tools["tools"]) == 13
                agent_policies = check(admin.get("/v2/agent/policies"))
                assert len(agent_policies["conflicts"]) == 24

                # 2b. Verify Phase B v5 institutional /v2 registry, alias collision & cross-facility grant on live PostgreSQL.
                fac_pg = check(admin.post("/v2/facilities", json={
                    "facility_code": "SYN-PG-NORTH",
                    "name_ar": "مستشفى الشمال السحابي التجريبي",
                    "name_en": "Synthetic PG North",
                    "verification_status": "synthetic_fixture",
                }), 201)
                check(admin.post("/v2/facility-aliases", json={
                    "raw_alias": "الشمال السحابي التجريبي",
                    "source_family": "master_statistical_workbook",
                    "facility_id": fac_pg["id"],
                }), 201)
                check(admin.post("/v2/periods", json={"period_key": "2026-10"}), 201)
                # Reviewer has no v2 grant to SYN-PG-NORTH yet -> should see empty /v2/facilities list (fail-closed)
                assert check(reviewer.get("/v2/facilities"))["items"] == []
                check(admin.put(f"/v2/grants/{rev_user['id']}", json={"facility_ids": [fac_pg["id"]]}))
                assert [f["id"] for f in check(reviewer.get("/v2/facilities"))["items"]] == [fac_pg["id"]]

                # 2e. Verify live PostgreSQL v7 agent tasks, checkpoints, pause/resume, duplicate 409, and RBAC.
                import time as _time
                from uuid import uuid4 as _uuid4
                from backend.gothi.agent_contracts import AgentTaskRequest as _AgentTaskRequest
                from backend.gothi.identity import User as _User
                from tests.test_critical_care_phase_c1 import GOLDEN_PATH, _build_master_from_golden
                from tests.test_institutional_phase_b import XLSX_MIME

                golden = json.loads(GOLDEN_PATH.read_text(encoding="utf-8"))
                syn_fac_ids: dict[str, str] = {}
                for fac in golden["synthetic_facilities"]:
                    f_created = check(admin.post("/v2/facilities", json={
                        "facility_code": fac["facility_code"],
                        "name_ar": fac["name_ar"],
                        "name_en": fac["name_en"],
                        "verification_status": "synthetic_fixture",
                        "domains": ["critical_care"],
                    }), 201)
                    syn_fac_ids[fac["facility_code"]] = f_created["id"]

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
                pg_snap = check(admin.post("/v2/critical-care/snapshots", json={"period_key": "2026-10"}), 201)

                def _pg_poll_task(client_conn, tid: str) -> dict:
                    for _ in range(80):
                        cur = check(client_conn.get(f"/v2/agent/tasks/{tid}"))
                        if cur["state"] not in {"QUEUED", "PLANNING", "RUNNING"}:
                            return cur
                        _time.sleep(0.1)
                    raise RuntimeError(f"Agent task {tid} timed out on PostgreSQL")

                queued_admin = check(admin.post("/v2/agent/tasks", json={
                    "task": "حلل مؤشرات الرعاية المركزة لشهر 2026-10 واعرض أبرز الملاحظات.",
                    "language": "ar",
                    "mode": "synthetic",
                }), 202)
                done_admin = _pg_poll_task(admin, queued_admin["id"])
                assert done_admin["state"] == "SUCCEEDED"
                assert done_admin["result"]["verified_metrics"]["critical_care"]["intensive_summary"]["weighted_occupancy_pct"] == 76.34
                assert len(check(admin.get(f"/v2/agent/tasks/{done_admin['id']}/traces"))["items"]) >= 5
                assert len(check(admin.get(f"/v2/agent/tasks/{done_admin['id']}/checkpoints"))["items"]) >= 1

                # Phase 1B v8 endpoints: operational context, service applicability, structured findings & analyst corrections
                op_ev = check(admin.post("/v2/agent/operational-context", json={
                    "facility_id": syn_fac_ids["SYN-HOSP-NORTH"],
                    "period_key": "2026-10",
                    "service_code": "CRITICAL_CARE",
                    "event_type": "equipment_repair",
                    "input_category": "equipment",
                    "priority_code": "P11",
                    "summary_ar": "صيانة دورية موثقة بوحدة الرعاية التجريبية.",
                    "summary_en": "Documented maintenance event at synthetic ICU.",
                    "documented_source_ref": "SYN-PG-MAINT-01",
                }), 201)
                assert len(check(admin.get(f"/v2/agent/operational-context?facility_id={syn_fac_ids['SYN-HOSP-NORTH']}"))["items"]) >= 1
                pg_findings = check(admin.get(f"/v2/agent/tasks/{done_admin['id']}/findings"))["items"]
                assert len(pg_findings) >= 1
                pg_preview = check(admin.get(f"/v2/agent/tasks/{done_admin['id']}/preview"))
                assert pg_preview["output_contract"] is not None
                pg_corr = check(admin.post(f"/v2/agent/findings/{pg_findings[0]['id']}/corrections", json={
                    "correction_type": "facility_specific_knowledge",
                    "correction_reason": "Live PostgreSQL v8 non-destructive correction check.",
                    "corrected_priority": "P1",
                }), 201)
                assert pg_corr["finding_version_no"] == 2
                assert pg_corr["promotes_to_global_policy"] is False
                assert op_ev["id"]

                # Checkpoint pause, resume, and duplicate resume 409 against live PostgreSQL
                with app.state.run_store.transaction() as db:
                    ad_row = db.execute("SELECT id, username, role, active FROM users WHERE role = 'admin' LIMIT 1").fetchone()
                pg_admin_actor = _User(id=ad_row[0], username=ad_row[1], role=ad_row[2], active=bool(ad_row[3]))
                pg_req = _AgentTaskRequest(task="احسب مؤشرات الرعايات لشهر 2026-10", language="ar", mode="synthetic")
                pg_q = app.state.agent_runtime.enqueue_task(pg_admin_actor, str(_uuid4()), pg_req)
                pg_paused = app.state.agent_runtime.run_task(pg_q.id, pg_admin_actor.id, pg_req, pause_after_step=1)
                assert pg_paused.state == "PAUSED"
                pg_resumed = check(admin.post(f"/v2/agent/tasks/{pg_q.id}/resume"))
                assert pg_resumed["state"] == "SUCCEEDED"
                assert admin.post(f"/v2/agent/tasks/{pg_q.id}/resume").status_code == 409

                # Live PostgreSQL RBAC isolation: foreign task hidden (404) & ungranted facility refused
                assert reviewer.get(f"/v2/agent/tasks/{done_admin['id']}").status_code == 404
                rev_queued = check(reviewer.post("/v2/agent/tasks", json={
                    "task": "احسب مؤشرات مستشفى الشمال لشهر 2026-10",
                    "language": "ar",
                    "mode": "synthetic",
                    "scope_hints": {"facility_id": syn_fac_ids["SYN-HOSP-NORTH"]},
                }), 202)
                rev_done = _pg_poll_task(reviewer, rev_queued["id"])
                assert rev_done["state"] == "REFUSED"
                assert "103.23" not in json.dumps(rev_done)

                # 3. Verify concurrent /v1/command/view requests against the single live ASGI server.
                with app.state.run_store.transaction() as db:
                    before_audit = db.execute(
                        "SELECT COUNT(*) FROM governance_audit WHERE action='command.view'"
                    ).fetchone()[0]

                cookies = dict(admin.cookies)

                def _hit(_: int) -> int:
                    with _LoopbackClient(base_url, cookies=cookies, timeout=15.0) as worker:
                        resp = worker.get(f"/v1/command/view?report_id={draft['report_id']}&version=1")
                        return resp.status_code

                with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
                    statuses = list(pool.map(_hit, range(24)))
                assert all(code == 200 for code in statuses)

                stats = app.state.run_store.pool_stats()
                assert stats.get("pool_size", 0) >= 1

                with app.state.run_store.transaction() as db:
                    after_audit = db.execute(
                        "SELECT COUNT(*) FROM governance_audit WHERE action='command.view'"
                    ).fetchone()[0]
                assert after_audit - before_audit == 24

                # 4. Verify append-only audit trigger blocks UPDATE and DELETE.
                with pytest.raises(psycopg.errors.RaiseException):
                    with app.state.run_store.transaction(write=True) as db:
                        db.execute("UPDATE governance_audit SET outcome='tampered'")
                with pytest.raises(psycopg.errors.RaiseException):
                    with app.state.run_store.transaction(write=True) as db:
                        db.execute("DELETE FROM governance_audit")

        # After server shutdown, pool must be cleanly closed.
        assert app.state.run_store.pool_stats() == {}

        # 4b. Verify stateful live PostgreSQL v8 -> v7 -> v6 rollback -> re-migration to v8 with populated data.
        store_stateful = PostgresRuns(cfg)
        try:
            with store_stateful.transaction() as db:
                assert store_stateful.schema_version(db) == 8
                assert db.execute("SELECT COUNT(*) FROM runs").fetchone()[0] >= 1
                assert db.execute("SELECT COUNT(*) FROM calculation_snapshots WHERE id = ?", (pg_snap["id"],)).fetchone()[0] == 1
                assert db.execute("SELECT COUNT(*) FROM agent_tasks").fetchone()[0] >= 2
                assert db.execute("SELECT COUNT(*) FROM agent_task_checkpoints").fetchone()[0] >= 2
                assert db.execute("SELECT COUNT(*) FROM analytical_findings").fetchone()[0] >= 1
                assert db.execute("SELECT COUNT(*) FROM analyst_corrections").fetchone()[0] >= 1

            assert store_stateful.rollback_migration(7) == 7
            with store_stateful.transaction() as db:
                assert store_stateful.schema_version(db) == 7
                assert db.execute("SELECT to_regclass('analytical_findings')").fetchone()[0] is None
                assert db.execute("SELECT to_regclass('analyst_corrections')").fetchone()[0] is None
                assert db.execute("SELECT COUNT(*) FROM agent_tasks").fetchone()[0] >= 2
                assert db.execute("SELECT COUNT(*) FROM calculation_snapshots WHERE id = ?", (pg_snap["id"],)).fetchone()[0] == 1

            assert store_stateful.rollback_migration(6) == 6
            with store_stateful.transaction() as db:
                assert store_stateful.schema_version(db) == 6
                assert db.execute("SELECT to_regclass('agent_tasks')").fetchone()[0] is None
                assert db.execute("SELECT to_regclass('agent_task_checkpoints')").fetchone()[0] is None
                assert db.execute("SELECT to_regclass('institutional_policy_versions')").fetchone()[0] is None
                # Existing v1-v6 runs & Critical Care snapshots must remain completely intact!
                assert db.execute("SELECT COUNT(*) FROM runs").fetchone()[0] >= 1
                assert db.execute("SELECT COUNT(*) FROM calculation_snapshots WHERE id = ?", (pg_snap["id"],)).fetchone()[0] == 1

            store_stateful.migrate()
            with store_stateful.transaction() as db:
                assert store_stateful.schema_version(db) == 8
                assert db.execute("SELECT COUNT(*) FROM institutional_policy_versions").fetchone()[0] >= 6
                assert db.execute("SELECT COUNT(*) FROM medical_specialties WHERE code = 'NICU_INCUBATORS'").fetchone()[0] == 1
                assert db.execute("SELECT COUNT(*) FROM runs").fetchone()[0] >= 1
                assert db.execute("SELECT COUNT(*) FROM calculation_snapshots WHERE id = ?", (pg_snap["id"],)).fetchone()[0] == 1
        finally:
            store_stateful.close()

        # 5. Verify SQLite -> PostgreSQL serving migration and identity sequence sync.
        sqlite_path = tmp_path / "source.sqlite3"
        sqlite_pw = token_urlsafe(24)
        monkeypatch.setenv("GOTHI_BOOTSTRAP_ADMIN", "sq-admin")
        monkeypatch.setenv("GOTHI_BOOTSTRAP_PASSWORD", sqlite_pw)
        sq_app = create_app(sqlite_path)
        with TestClient(sq_app) as sq_client:
            sign_in(sq_client, "sq-admin", sqlite_pw)
            check(sq_client.post("/v1/runs/import", headers=HEADERS, content=BODY), 201)

        counts = migrate_sqlite_to_serving(sqlite_path, dsn, schema=mig_schema, preserve_active_users=True)
        assert counts["runs"] == 1
        assert counts["governance_audit"] >= 3

        # Ensure subsequent runtime audit writes on migrated schema succeed without PK collision.
        monkeypatch.setenv("GOTHI_PG_SCHEMA", mig_schema)
        mig_app = create_app()
        with _serve_app(mig_app) as mig_url:
            with _LoopbackClient(mig_url, timeout=15.0) as mig_client:
                sign_in(mig_client, "sq-admin", sqlite_pw)
                runs_page = check(mig_client.get("/v1/runs"))
                assert runs_page["total"] == 1
    finally:
        with psycopg.connect(dsn, autocommit=True) as conn:
            conn.execute(f"DROP SCHEMA IF EXISTS {schema} CASCADE")
            conn.execute(f"DROP SCHEMA IF EXISTS {mig_schema} CASCADE")
