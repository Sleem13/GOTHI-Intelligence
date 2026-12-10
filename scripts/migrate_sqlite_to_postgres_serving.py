"""Migrate a trusted synthetic SQLite v4 database into a PostgreSQL serving schema.

Verifies SQLite schema v4, synthetic_only attestation, approval seals, row counts,
and resets PostgreSQL identity sequences for governance_audit and review_decisions
so runtime writes continue cleanly without key collisions.
"""

from __future__ import annotations

import argparse
import json
import sqlite3
from contextlib import closing
from pathlib import Path

from backend.gothi.approval_integrity import verify_approval
from backend.gothi.postgres_store import PostgresConfig, PostgresRuns
from scripts.executive_demo import checked_database
from scripts.migrate_postgres import TABLES


def migrate_sqlite_to_serving(
    source_sqlite: Path,
    dsn: str,
    *,
    schema: str = "public",
    preserve_active_users: bool = False,
) -> dict[str, int]:
    """Copy a synthetic SQLite v4 snapshot into a clean PostgreSQL serving schema."""
    import psycopg

    config = PostgresConfig(dsn=dsn, schema=schema, pool_min=1, pool_max=2)
    store = PostgresRuns(config)
    try:
        store.migrate()
    finally:
        store.close()

    counts: dict[str, int] = {}
    with closing(sqlite3.connect(source_sqlite.resolve().as_uri() + "?mode=ro", uri=True)) as src:
        src.execute("BEGIN")
        if checked_database(src) not in (4, 5, 6, 7, 8):
            raise ValueError("Source SQLite database must be at schema version 4, 5, 6, 7, or 8.")
        for (raw,) in src.execute("SELECT summary FROM runs"):
            if json.loads(raw).get("synthetic_only") is not True:
                raise ValueError("Only synthetic snapshots are accepted.")
        for rid, version, raw in src.execute(
            "SELECT report_id,version,snapshot FROM report_versions WHERE status IN ('APPROVED','SUPERSEDED')"
        ):
            verify_approval(src, rid, version, raw)

        with psycopg.connect(dsn, connect_timeout=5, application_name="gothi_serving_migration") as target:
            with target.cursor() as cur:
                cur.execute(f"SET LOCAL search_path TO {config.schema}, pg_catalog")
                cur.execute("SET LOCAL lock_timeout = '5s'")
                cur.execute("SET LOCAL statement_timeout = '120s'")

                # Refuse to overwrite a populated serving target.
                cur.execute("SELECT count(*) FROM runs")
                if cur.fetchone()[0] > 0:
                    raise ValueError("Target PostgreSQL serving schema already contains runs.")

                for table, names in TABLES.items():
                    cols = ",".join(names.split())
                    if table == "users" and not preserve_active_users:
                        source_columns = "id,username,'disabled-migration',role,0"
                    else:
                        source_columns = cols
                    source_rows = src.execute(f"SELECT {source_columns} FROM {table}")
                    count = 0
                    with cur.copy(f"COPY {table} ({cols}) FROM STDIN") as dst:
                        for row in source_rows:
                            dst.write_row(row)
                            count += 1
                    cur.execute(f"SELECT count(*) FROM {table}")
                    if cur.fetchone()[0] != count:
                        raise ValueError(f"Row count mismatch while migrating {table}.")
                    counts[table] = count

                # Synchronize identity sequences so subsequent serving inserts never collide.
                for seq_table in ("governance_audit", "review_decisions"):
                    cur.execute(
                        f"SELECT setval(pg_get_serial_sequence('{config.schema}.{seq_table}', 'id'), "
                        f"COALESCE((SELECT MAX(id) FROM {seq_table}), 1), "
                        f"(SELECT COUNT(*) > 0 FROM {seq_table}))"
                    )
    return counts


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="Path to synthetic SQLite v4 database")
    parser.add_argument("--dsn", required=True, help="PostgreSQL connection DSN")
    parser.add_argument("--schema", default="public", help="Target PostgreSQL schema")
    parser.add_argument("--synthetic-only", action="store_true", required=True)
    args = parser.parse_args()
    result = migrate_sqlite_to_serving(args.source, args.dsn, schema=args.schema)
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
