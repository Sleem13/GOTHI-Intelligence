"""CI acceptance on a disposable local PostgreSQL server (two fresh databases)."""
import os
import sqlite3
import subprocess
from pathlib import Path
from secrets import token_urlsafe
from tempfile import TemporaryDirectory
from unittest.mock import patch

import psycopg
from fastapi.testclient import TestClient

from backend.gothi.api import create_app
from scripts.evaluate_sprint02 import BODY, HEADERS, check, sign_in
from scripts.migrate_postgres import SCHEMA, transfer


def verify():
    host, port = os.environ["PGHOST"], int(os.environ["PGPORT"])
    dbname, restored = "gothi_rehearsal", "gothi_restored"
    with TemporaryDirectory() as folder:
        root = Path(folder)
        source = root/"synthetic.sqlite3"
        password = token_urlsafe(24)
        with patch.dict(os.environ, {"GOTHI_BOOTSTRAP_ADMIN":"exercise-admin", "GOTHI_BOOTSTRAP_PASSWORD":password}):
            app = create_app(source)
            with TestClient(app) as author, TestClient(app) as reviewer:
                sign_in(author, "exercise-admin", password)
                run = check(author.post("/v1/runs/import", headers=HEADERS, content=BODY),201)
                draft = check(author.post("/v1/reports", json={"run_id":run["id"]}),201)
                report = f"/v1/reports/{draft['report_id']}/1"
                check(author.post(report+"/submit"))
                reviewer_password = token_urlsafe(24)
                user = check(author.post("/v1/governance/users", json={
                    "username":"exercise-reviewer","role":"reviewer","password":reviewer_password}),201)
                check(author.put(f"/v1/copilot/facilities/{user['id']}",json={"facilities":["DEMO-A","DEMO-B"]}))
                sign_in(reviewer,"exercise-reviewer",reviewer_password)
                check(reviewer.post(report+"/review/approve",json={}))
                expected = check(author.get(report))["evidence_sha256"]
        counts = transfer(source,dbname,host=host,port=port)
        assert counts["approval_seals"] == 1 and counts["users"] == 2
        try:
            transfer(source,dbname,host=host,port=port)
        except psycopg.errors.DuplicateSchema:
            pass
        else:
            raise AssertionError("Migration overwrote a populated target.")
        dump = root/"synthetic.dump"
        subprocess.run(["pg_dump","--format=custom","--no-owner","--schema",SCHEMA,"--file",str(dump),dbname],check=True)
        subprocess.run(["pg_restore","--exit-on-error","--single-transaction","--no-owner","--dbname",restored,str(dump)],check=True)
        for database in (dbname,restored):
            with psycopg.connect(dbname=database) as conn, conn.cursor() as cur:
                cur.execute("SET LOCAL search_path TO gothi_rehearsal_v1, pg_catalog")
                cur.execute("SELECT digest FROM approval_seals")
                assert cur.fetchone() == (expected,)
                cur.execute("SELECT snapshot::jsonb->'period'->'metrics'->'period'->>'occupancy_pct' FROM report_versions")
                assert float(cur.fetchone()[0]) == 75.68
                cur.execute("SELECT count(*) FROM sessions")
                assert cur.fetchone() == (0,)
                cur.execute("SELECT count(*) FROM users WHERE active<>0 OR password_hash<>'disabled-migration'")
                assert cur.fetchone() == (0,)
                for table,count in counts.items():
                    cur.execute(f"SELECT count(*) FROM {table}")
                    assert cur.fetchone()[0] == count
                try:
                    with conn.transaction():
                        cur.execute("UPDATE governance_audit SET outcome='changed'")
                except psycopg.errors.RaiseException:
                    pass
                else:
                    raise AssertionError("Target audit accepted mutation.")
        # Force a target constraint violation late in import. The new schema
        # must be entirely rolled back, even after successful COPY operations.
        with sqlite3.connect(source) as db:
            db.execute("PRAGMA ignore_check_constraints=ON")
            db.execute("INSERT INTO agent_facility_grants VALUES(?,?)",(user["id"],"INVALID"))
        try:
            transfer(source,"gothi_rollback",host=host,port=port)
        except psycopg.errors.CheckViolation:
            pass
        else:
            raise AssertionError("Invalid scope reached target.")
        with psycopg.connect(dbname="gothi_rollback") as conn:
            assert conn.execute("SELECT to_regnamespace('gothi_rehearsal_v1')").fetchone() == (None,)
    print("PASS: transactional migration, exact counts, independently expected occupancy 75.68%, approval digest,"
          " disabled identities, append-only audit, duplicate refusal, rollback, pg_dump and pg_restore.")


if __name__ == "__main__":
    verify()
