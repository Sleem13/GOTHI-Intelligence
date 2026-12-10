"""SQLite persistence for complete synthetic runs and their evidence."""

import json
import os
import sqlite3
from collections.abc import Iterator
from contextlib import closing, contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal
from uuid import UUID, uuid4

from .alerts import detect, load_policy, persist
from .audit import record
from .contracts import AuditEvent, Contract, Page, RunDetail, RunSummary
from .db_adapter import CURRENT_SCHEMA_VERSION, RunStore, load_sql_migration, run_visible_sql
from .facility_access import grant_json, require_run, require_units
from .migrations import MIGRATION_2, MIGRATION_3, MIGRATION_4
from .workflow import Workflow


MIGRATION_1 = (
    """CREATE TABLE runs (
        id TEXT PRIMARY KEY, created_at TEXT NOT NULL,
        status TEXT NOT NULL CHECK (status IN ('validated', 'analyzed')),
        summary TEXT NOT NULL, detail TEXT,
        CHECK ((status = 'analyzed') = (detail IS NOT NULL))
    )""",
    "CREATE INDEX run_order ON runs(created_at DESC, id DESC)",
    """CREATE TABLE evidence (
        run_id TEXT NOT NULL REFERENCES runs(id),
        kind TEXT NOT NULL CHECK (kind IN ('row', 'issue', 'gap')),
        position INTEGER NOT NULL, payload TEXT NOT NULL,
        PRIMARY KEY (run_id, kind, position)
    )""",
    """CREATE TABLE audit_events (
        run_id TEXT NOT NULL REFERENCES runs(id), sequence INTEGER NOT NULL,
        status TEXT NOT NULL CHECK (status IN ('validated', 'analyzed')), at TEXT NOT NULL,
        PRIMARY KEY (run_id, sequence)
    )""",
    "PRAGMA user_version = 1",
)
EvidenceKind = Literal["row", "issue", "gap"]


class RunNotFound(LookupError):
    pass


def local_database_path() -> Path:
    override = os.environ.get("GOTHI_DB_PATH", "").strip()
    if override:
        return Path(override)
    if os.name == "nt":
        root = Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local")
    else:
        root = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share")
    return root / "GOTHI-Intelligence" / "synthetic-runs.sqlite3"


class BaseRunStore:
    """Shared dialect-agnostic run/evidence repository operations over transaction()."""

    backend_name: str = "base"

    def close(self) -> None:
        return None

    def transaction(self, *, write: bool = False):  # pragma: no cover - implemented by concrete stores
        raise NotImplementedError

    def migrate(self) -> None:  # pragma: no cover - implemented by concrete stores
        raise NotImplementedError

    def schema_version(self, db) -> int:  # pragma: no cover - implemented by concrete stores
        raise NotImplementedError

    def create(self, workflow: Workflow, actor: str | None = None, correlation: str | None = None) -> RunDetail:
        if actor is not None:
            self.require_scope(actor, workflow.scope.expected_units)
        created_at = datetime.now(UTC)
        summary = RunSummary(id=uuid4(), created_at=created_at, source=workflow.source,
                             scope=workflow.scope, quality=workflow.validation.quality)
        metrics = workflow.analyze()
        audit = (AuditEvent(status="validated", at=created_at), AuditEvent(status="analyzed", at=datetime.now(UTC)))
        detail = RunDetail(**summary.model_dump(), metrics=metrics, audit=audit)
        run_id = str(summary.id)

        with self.transaction(write=True) as connection:
            if actor is not None:
                require_units(connection, actor, workflow.scope.expected_units)
            connection.execute(
                "INSERT INTO runs (id, created_at, status, summary) VALUES (?, ?, 'validated', ?)",
                (run_id, created_at.isoformat(timespec="microseconds"), summary.model_dump_json()),
            )
            for kind, records in (
                ("row", workflow.validation.rows), ("issue", workflow.validation.issues), ("gap", workflow.validation.gaps),
            ):
                connection.executemany(
                    "INSERT INTO evidence (run_id, kind, position, payload) VALUES (?, ?, ?, ?)",
                    ((run_id, kind, position, record.model_dump_json()) for position, record in enumerate(records)),
                )
            connection.executemany(
                "INSERT INTO audit_events (run_id, sequence, status, at) VALUES (?, ?, ?, ?)",
                ((run_id, index, event.status, event.at.isoformat()) for index, event in enumerate(audit)),
            )
            connection.execute("UPDATE runs SET status = 'analyzed', detail = ? WHERE id = ? AND status = 'validated'",
                               (detail.model_dump_json(exclude={"audit"}), run_id))
            validated = workflow.validation
            persist(connection, run_id, detect(workflow.scope, validated.rows, validated.issues,
                                               validated.gaps, load_policy(connection)))
            if correlation is not None:
                if workflow.source.kind != "demo":
                    record(connection, actor, correlation, "data.imported", run_id, source=workflow.source.kind)
                record(connection, actor, correlation, "data.validated", run_id,
                       valid=validated.quality.valid_rows, quarantined=validated.quality.quarantined_rows)
                record(connection, actor, correlation, "analytics.completed", run_id)
        return detail

    def require_scope(self, actor, units):
        with self.transaction() as connection:
            require_units(connection, actor, units)

    def list(self, limit: int, offset: int, *, actor: str | None = None) -> Page[RunSummary]:
        with self.transaction() as connection:
            where = " FROM runs WHERE status = 'analyzed'" + (" AND " + run_visible_sql(connection) if actor is not None else "")
            args = (grant_json(connection, actor),) if actor is not None else ()
            total = connection.execute("SELECT COUNT(*)" + where, args).fetchone()[0]
            records = connection.execute(
                "SELECT summary" + where + " ORDER BY created_at DESC, id DESC LIMIT ? OFFSET ?",
                (*args, limit, offset),
            ).fetchall()
        return Page[RunSummary](items=tuple(RunSummary.model_validate_json(record[0]) for record in records),
                                total=total, limit=limit, offset=offset)

    def get(self, run_id: UUID, *, actor: str | None = None) -> RunDetail:
        with self.transaction() as connection:
            if actor is not None:
                require_run(connection, actor, run_id)
            payload = connection.execute("SELECT detail FROM runs WHERE id = ? AND status = 'analyzed'",
                                         (str(run_id),)).fetchone()
            if payload is None:
                raise RunNotFound
            audit = connection.execute("SELECT status, at FROM audit_events WHERE run_id = ? ORDER BY sequence",
                                       (str(run_id),)).fetchall()
        record = {**json.loads(payload[0]), "audit": [{"status": status, "at": at} for status, at in audit]}
        return RunDetail.model_validate_json(json.dumps(record))

    def evidence[T: Contract](self, run_id: UUID, kind: EvidenceKind, model: type[T], limit: int, offset: int, *, actor: str | None = None) -> Page[T]:
        with self.transaction() as connection:
            if actor is not None:
                require_run(connection, actor, run_id)
            exists = connection.execute("SELECT 1 FROM runs WHERE id = ? AND status = 'analyzed'", (str(run_id),))
            if not exists.fetchone():
                raise RunNotFound
            total = connection.execute("SELECT COUNT(*) FROM evidence WHERE run_id = ? AND kind = ?",
                                       (str(run_id), kind)).fetchone()[0]
            records = connection.execute(
                "SELECT payload FROM evidence WHERE run_id = ? AND kind = ? ORDER BY position LIMIT ? OFFSET ?",
                (str(run_id), kind, limit, offset),
            ).fetchall()
        return Page[model](items=tuple(model.model_validate_json(record[0]) for record in records),
                           total=total, limit=limit, offset=offset)


class SqliteRuns(BaseRunStore):
    backend_name = "sqlite"

    def __init__(self, path: Path):
        self.path = path

    def schema_version(self, db: sqlite3.Connection) -> int:
        row = db.execute("PRAGMA user_version").fetchone()
        return int(row[0]) if row else 0

    @contextmanager
    def transaction(self, *, write: bool = False) -> Iterator[sqlite3.Connection]:
        with closing(sqlite3.connect(self.path, timeout=5, isolation_level=None)) as connection:
            connection.execute("PRAGMA foreign_keys = ON")
            with connection:
                connection.execute("BEGIN IMMEDIATE" if write else "BEGIN")
                yield connection

    def migrate(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.transaction(write=True) as connection:
            version = connection.execute("PRAGMA user_version").fetchone()[0]
            if version == 0:
                for statement in MIGRATION_1:
                    connection.execute(statement)
                version = 1
            if version == 1:
                for statement in MIGRATION_2:
                    connection.execute(statement)
                version = 2
            if version == 2:
                for statement in MIGRATION_3:
                    connection.execute(statement)
                version = 3
            if version == 3:
                from .approval_integrity import seal
                for statement in MIGRATION_4:
                    connection.execute(statement)
                for report_id, number, raw in connection.execute(
                    "SELECT report_id,version,snapshot FROM report_versions WHERE status IN ('APPROVED','SUPERSEDED')"
                ):
                    seal(connection, report_id, number, raw, "migration_baseline")
                version = 4
            if version == 4:
                for statement in load_sql_migration("sqlite", "v5_foundation.sql"):
                    connection.execute(statement)
                version = 5
            if version == 5:
                for statement in load_sql_migration("sqlite", "v6_critical_care.sql"):
                    connection.execute(statement)
                version = 6
            if version == 6:
                for statement in load_sql_migration("sqlite", "v7_agent_core.sql"):
                    connection.execute(statement)
                version = 7
            if version == 7:
                for statement in load_sql_migration("sqlite", "v8_medical_intelligence.sql"):
                    connection.execute(statement)
                version = 8
            if version != CURRENT_SCHEMA_VERSION:
                raise RuntimeError("Unsupported local database schema version.")

    def rollback_migration(self, target_version: int) -> int:
        """Roll back SQLite schema migrations down to target_version (supports 8 -> 7 -> 6)."""
        with self.transaction(write=True) as connection:
            current = self.schema_version(connection)
            if target_version > current:
                raise ValueError(f"Cannot roll back from v{current} to higher version v{target_version}.")
            if target_version == current:
                return current
            if current == 8 and target_version in {7, 6}:
                for statement in load_sql_migration("sqlite", "v8_medical_intelligence_rollback.sql"):
                    connection.execute(statement)
                current = self.schema_version(connection)
            if current == 7 and target_version == 6:
                for statement in load_sql_migration("sqlite", "v7_agent_core_rollback.sql"):
                    connection.execute(statement)
                current = self.schema_version(connection)
            if current == target_version:
                return current
            raise ValueError(f"Unsupported SQLite rollback path: v{current} -> v{target_version}.")


def create_store(db_path: Path | None = None) -> BaseRunStore:
    """Create the configured persistence store (SQLite by default, PostgreSQL when env-configured)."""
    if db_path is not None:
        return SqliteRuns(db_path)
    backend = os.environ.get("GOTHI_DB_BACKEND", "").strip().lower()
    dsn = os.environ.get("GOTHI_DATABASE_URL", "").strip()
    if backend == "postgresql" or (not backend and dsn):
        from .postgres_store import PostgresRuns

        return PostgresRuns.from_env()
    if backend and backend != "sqlite":
        raise ValueError(f"Unsupported GOTHI_DB_BACKEND: {backend!r}. Use 'sqlite' or 'postgresql'.")
    return SqliteRuns(local_database_path())
