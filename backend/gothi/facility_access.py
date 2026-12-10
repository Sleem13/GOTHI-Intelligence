"""Shared facility grants for full-resource and projected reads."""
from collections.abc import Iterable
from uuid import UUID
import json
import sqlite3

from .contracts import DEMO_UNITS, Unit
from .db_adapter import run_visible_sql
from .identity import AccessError, User


def active_actor(db: sqlite3.Connection, actor: str) -> User:
    row = db.execute("SELECT username,role FROM users WHERE id=? AND active=1", (actor,)).fetchone()
    if row is None:
        raise AccessError(403, "actor_inactive", "This account is inactive.")
    return User(id=actor, username=row[0], role=row[1], active=True)


def facilities(db: sqlite3.Connection, user: User) -> tuple[Unit, ...]:
    if user.role == "admin":
        return DEMO_UNITS
    return tuple(row[0] for row in db.execute(
        "SELECT facility FROM agent_facility_grants WHERE actor=? ORDER BY facility", (user.id,),
    ) if row[0] in DEMO_UNITS)


def grant_json(db: sqlite3.Connection, actor: str) -> str:
    return json.dumps(facilities(db, active_actor(db, actor)))


def require_units(db: sqlite3.Connection, actor: str, units: Iterable[Unit]) -> None:
    requested = set(units)
    if not requested or not requested <= set(facilities(db, active_actor(db, actor))):
        raise AccessError(403, "facility_scope_denied", "The selected facility scope is unavailable.")


# These expressions are fixed application SQL. The bound value is the current grant set.
RUN_VISIBLE = """json_array_length(summary, '$.scope.expected_units') > 0 AND NOT EXISTS (SELECT 1 FROM json_each(summary, '$.scope.expected_units')
                  WHERE value NOT IN (SELECT value FROM json_each(?)))"""
REPORT_VISIBLE = """json_array_length(v.snapshot, '$.run.scope.expected_units') > 0 AND NOT EXISTS (SELECT 1 FROM json_each(v.snapshot, '$.run.scope.expected_units')
                     WHERE value NOT IN (SELECT value FROM json_each(?)))"""


def require_run(db: sqlite3.Connection, actor: str, run_id: UUID) -> None:
    if not db.execute("SELECT 1 FROM runs WHERE id=? AND status='analyzed' AND " + run_visible_sql(db),
                      (str(run_id), grant_json(db, actor))).fetchone():
        raise AccessError(404, "run_not_found", "The synthetic run was not found.")
