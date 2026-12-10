"""Copy a trusted synthetic SQLite v4 snapshot to a fresh, loopback PostgreSQL schema.

Requires the optional psycopg 3 driver. The application keeps its SQLite serving store.
"""
import argparse
import json
import os
import sqlite3
from contextlib import closing
from pathlib import Path

from backend.gothi.approval_integrity import verify_approval
from backend.gothi.migrations import MIGRATION_2, MIGRATION_3, MIGRATION_4
from backend.gothi.storage import MIGRATION_1
from scripts.executive_demo import checked_database


# Explicit dependency order. Runtime sessions, password verifiers, throttle
# state and in-flight jobs must never migrate into the rehearsal target.
TABLES = {
    "runs":"id created_at status summary detail",
    "evidence":"run_id kind position payload",
    "audit_events":"run_id sequence status at",
    "users":"id username password_hash role active",
    "governance_audit":"id actor at action object_id outcome correlation_id metadata",
    "policies":"singleton settings",
    "reports":"id owner_id",
    "report_versions":"report_id version author_id run_id created_at status snapshot",
    "review_decisions":"id report_id version actor at status comment",
    "alerts":"id run_id code severity created_at evidence",
    "alert_acknowledgments":"alert_id actor at",
    "agent_facility_grants":"actor facility",
    "approval_seals":"report_id version digest origin",
}
# This is an offline staging schema. It deliberately cannot be selected by the
# serving API. Promotion to an institutional database is a separate decision.
SCHEMA = "gothi_rehearsal_v1"


def target_schema():
    yield "CREATE SCHEMA gothi_rehearsal_v1"
    yield "SET LOCAL search_path TO gothi_rehearsal_v1, pg_catalog"
    for ddl in (*MIGRATION_1, *MIGRATION_2, *MIGRATION_3, *MIGRATION_4):
        if ddl.startswith(("CREATE TABLE", "CREATE INDEX")):
            yield ddl.replace("expires REAL", "expires DOUBLE PRECISION")
    yield """CREATE FUNCTION reject_audit_change() RETURNS trigger LANGUAGE plpgsql AS $$
           BEGIN RAISE EXCEPTION 'audit records are append only'; END; $$"""
    yield """CREATE TRIGGER audit_append_only BEFORE UPDATE OR DELETE OR TRUNCATE ON governance_audit
             FOR EACH STATEMENT EXECUTE FUNCTION reject_audit_change()"""
    yield "CREATE TABLE migration_version(version integer PRIMARY KEY, source_schema integer NOT NULL)"
    yield "INSERT INTO migration_version VALUES(1,4)"


def transfer(path: Path, database: str, *, host: str = "127.0.0.1", port: int = 5432) -> dict[str, int]:
    import psycopg
    if host not in {"127.0.0.1", "::1"} and not (os.name == "posix" and host.startswith("/") and not host.startswith("//")):
        raise ValueError("Use a loopback address or local socket directory.")
    if any(char not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-" for char in database) or not database:
        raise ValueError("Invalid rehearsal database name.")
    counts = {}
    with closing(sqlite3.connect(path.resolve().as_uri()+"?mode=ro", uri=True)) as src:
        src.execute("BEGIN")
        if checked_database(src) not in (4, 5, 6, 7, 8):
            raise ValueError("Upgrade a trusted copy to SQLite schema 4, 5, 6, 7, or 8 before migration.")
        for raw, in src.execute("SELECT summary FROM runs"):
            if json.loads(raw).get("synthetic_only") is not True:
                raise ValueError("Only synthetic snapshots are accepted.")
        for rid, version, raw in src.execute(
            "SELECT report_id,version,snapshot FROM report_versions WHERE status IN ('APPROVED','SUPERSEDED')"
        ):
            verify_approval(src, rid, version, raw)
        with psycopg.connect(dbname=database, host=host, hostaddr=host if host in {"127.0.0.1","::1"} else "",
                             port=port, connect_timeout=5, application_name="gothi_synthetic_migration") as target:
            with target.cursor() as cur:
                cur.execute("SET LOCAL lock_timeout = '5s'")
                cur.execute("SET LOCAL statement_timeout = '120s'")
                for ddl in target_schema():
                    cur.execute(ddl)
                for table, names in TABLES.items():
                    cols = ",".join(names.split())
                    source_columns = "id,username,'disabled-migration',role,0" if table == "users" else cols
                    # Only identifiers declared in TABLES enter these statements.
                    source = src.execute(f"SELECT {source_columns} FROM {table}")
                    count = 0
                    with cur.copy(f"COPY {table} ({cols}) FROM STDIN") as dst:
                        for row in source:
                            dst.write_row(row)
                            count += 1
                    cur.execute(f"SELECT count(*) FROM {table}")
                    if cur.fetchone()[0] != count:
                        raise ValueError("Migration row count mismatch.")
                    counts[table] = count
                cur.execute("REVOKE ALL ON SCHEMA gothi_rehearsal_v1 FROM PUBLIC")
    return counts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--database", required=True)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=5432)
    parser.add_argument("--synthetic-only", action="store_true", required=True)
    args = parser.parse_args()
    print(json.dumps(transfer(args.source,args.database,host=args.host,port=args.port),sort_keys=True))


if __name__ == "__main__":
    main()
