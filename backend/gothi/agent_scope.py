"""Deny-by-default facility and resource authorization for Copilot operations."""

import sqlite3
from dataclasses import dataclass
from hashlib import sha256
from uuid import UUID

from .agent_contracts import Grant, Reference, Selection
from .audit import record
from .contracts import DEMO_UNITS, RunSummary, Unit
from .identity import AccessError, User
from .reporting import Reports, Snapshot
from .storage import RunNotFound, SqliteRuns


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


def set_facilities(store: SqliteRuns, admin: User, actor: str, grant: Grant, correlation: str) -> Grant:
    with store.transaction(write=True) as db:
        if active_actor(db, admin.id).role != "admin":
            raise AccessError(403, "forbidden", "An administrator is required.")
        target = active_actor(db, actor)
        if target.role == "admin":
            raise AccessError(409, "admin_scope_fixed", "Local administrators have the demo scope.")
        db.execute("DELETE FROM agent_facility_grants WHERE actor=?", (actor,))
        db.executemany("INSERT INTO agent_facility_grants VALUES(?,?)",
                       [(actor, facility) for facility in sorted(grant.facilities)])
        record(db, admin.id, correlation, "copilot.facilities_changed", actor,
               facilities=",".join(sorted(grant.facilities)))
    return Grant(facilities=tuple(sorted(grant.facilities)))


def reference(run: RunSummary, visible: tuple[Unit, ...]) -> Reference:
    return Reference(run_id=run.id, source=run.source, start=run.scope.start, end=run.scope.end, facilities=visible)


@dataclass(frozen=True)
class ScopedRun:
    ref: Reference
    full: bool


def resolve_run(store: SqliteRuns, user: User, selected: Selection, granted: tuple[Unit, ...],
                *, full: bool = False) -> ScopedRun:
    if user.role == "executive":
        raise AccessError(403, "forbidden", "This role can read released reports.")
    if selected.run_id is None or selected.report_id is not None:
        raise AccessError(422, "selection_required", "Select a saved run.")
    try:
        run = store.get(selected.run_id)
    except RunNotFound:
        raise AccessError(404, "run_unavailable", "Run unavailable in your scope.") from None

    scope = run.scope
    visible = set(scope.expected_units).intersection(granted)
    requested = set(selected.facilities) if selected.facilities else visible
    if not requested or not requested <= visible:
        raise AccessError(404, "run_unavailable", "Run unavailable in your scope.")
    start, end = selected.start or scope.start, selected.end or scope.end
    if start < scope.start or end > scope.end:
        raise AccessError(422, "date_out_of_scope", "Choose a period inside the selected run.")
    complete = requested == set(scope.expected_units) and start == scope.start and end == scope.end
    if full and not complete:
        raise AccessError(403, "complete_scope_required", "This operation requires the authorized full run scope.")
    ref = reference(run, tuple(sorted(requested))).model_copy(update={"start": start, "end": end})
    return ScopedRun(ref=ref, full=complete)


def visible_report(reports: Reports, user: User, report_id: UUID, version: int,
                   granted: tuple[Unit, ...], *, approved_only: bool = True) -> tuple[Reference, Snapshot]:
    with reports.store.transaction() as db:
        info, raw, _ = reports.load(db, str(report_id), version, user)
    if approved_only and info.status != "APPROVED":
        raise AccessError(404, "report_not_found", "Approved report unavailable in your scope.")
    snapshot = Snapshot.model_validate_json(raw)
    if not set(snapshot.run.scope.expected_units) <= set(granted):
        raise AccessError(404, "report_not_found", "Report unavailable in your scope.")
    ref = reference(snapshot.run, snapshot.run.scope.expected_units).model_copy(update={
        "report_id": report_id, "report_version": version, "report_status": info.status,
        "snapshot_sha256": sha256(raw.encode()).hexdigest(),
    })
    return ref, snapshot
