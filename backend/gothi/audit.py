"""Append-only application audit events."""

import json
import sqlite3
from datetime import UTC, datetime


def now() -> str:
    return datetime.now(UTC).isoformat(timespec="microseconds")


def record(
    db: sqlite3.Connection, actor: str | None, correlation: str, action: str,
    object_id: str | None = None, outcome: str = "success", **metadata: str | int,
) -> None:
    db.execute(
        """INSERT INTO governance_audit(actor,at,action,object_id,outcome,correlation_id,metadata)
           VALUES(?,?,?,?,?,?,?)""",
        (actor, now(), action, object_id, outcome, correlation, json.dumps(metadata, sort_keys=True)),
    )
