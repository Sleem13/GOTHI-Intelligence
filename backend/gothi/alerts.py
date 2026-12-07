"""Deterministic provisional alert evaluation and policy storage."""

import json
import sqlite3
from collections import defaultdict
from collections.abc import Sequence
from datetime import date, timedelta
from typing import Literal
from uuid import uuid4

from .audit import now, record
from .db_adapter import run_visible_sql
from .facility_access import grant_json
from .contracts import Contract, QualityIssue, RowEvidence, Scope, UnitDayGap
from .core import compute_metrics
from .kpis import Policy


AlertCode = Literal["missing_submission", "invalid_records", "occupancy_threshold", "operational_change"]


class AlertEvidence(Contract):
    dates: tuple[str, ...] = ()
    unit: str | None = None
    lines: tuple[int, ...] = ()
    observed: float | None = None
    threshold: float | None = None
    metric: str | None = None
    definition_version: str | None = None


class Detection(Contract):
    code: AlertCode
    severity: Literal["info", "warning"]
    evidence: AlertEvidence


def load_policy(db: sqlite3.Connection) -> Policy:
    row = db.execute("SELECT settings FROM policies WHERE singleton=1").fetchone()
    return Policy.model_validate_json(row[0]) if row else Policy()


def detect(
    scope: Scope, rows: Sequence[RowEvidence], issues: Sequence[QualityIssue], gaps: Sequence[UnitDayGap],
    policy: Policy,
) -> list[Detection]:
    missing: dict[str, list[str]] = defaultdict(list)
    daily: dict[date, list[RowEvidence]] = defaultdict(list)
    for row in rows:
        daily[row.day].append(row)
    for gap in gaps:
        if gap.status == "missing":
            missing[gap.unit].append(gap.day.isoformat())
    result = [
        Detection(code="missing_submission", severity="warning", evidence=AlertEvidence(unit=unit, dates=tuple(days)))
        for unit, days in sorted(missing.items())
    ]
    if issues:
        result.append(Detection(code="invalid_records", severity="warning",
                                evidence=AlertEvidence(lines=tuple(sorted({issue.line for issue in issues})))))
    count = len(scope.expected_units)
    period = compute_metrics(rows, expected=count * ((scope.end - scope.start).days + 1), end=scope.end).period
    if policy.occupancy_threshold is not None and period.occupancy_pct is not None and period.occupancy_pct >= policy.occupancy_threshold:
        result.append(Detection(code="occupancy_threshold", severity="warning", evidence=AlertEvidence(
            dates=(scope.start.isoformat(), scope.end.isoformat()), observed=period.occupancy_pct,
            threshold=policy.occupancy_threshold, metric="weighted_occupancy", definition_version="1.0.0",
        )))
    if policy.change_threshold is not None:
        rates = {day: compute_metrics(group, expected=count, end=day).period.occupancy_pct
                 for day, group in daily.items() if len(group) == count}
        for day, current in sorted(rates.items()):
            previous_day = day - timedelta(days=1) if day > scope.start else None
            previous = rates.get(previous_day) if previous_day else None
            if current is None or previous is None or previous_day is None:
                continue
            delta = round(abs(current - previous), 2)
            if delta >= policy.change_threshold:
                result.append(Detection(code="operational_change", severity="warning", evidence=AlertEvidence(
                    dates=(previous_day.isoformat(), day.isoformat()), observed=delta,
                    threshold=policy.change_threshold, metric="daily_occupancy_change", definition_version="1.0.0",
                )))
    return result


def persist(db: sqlite3.Connection, run_id: str, detections: Sequence[Detection]) -> None:
    db.executemany("INSERT INTO alerts VALUES(?,?,?,?,?,?)", (
        (str(uuid4()), run_id, item.code, item.severity, now(), item.evidence.model_dump_json()) for item in detections
    ))


def alert_list(db: sqlite3.Connection, *, limit: int, run_id: str | None = None, offset: int = 0,
               actor: str | None = None) -> list[dict]:
    scope = " AND a.run_id IN (SELECT id FROM runs WHERE " + run_visible_sql(db) + ")" if actor is not None else ""
    args = (grant_json(db, actor),) if actor is not None else ()
    rows = db.execute(
        """SELECT a.id,a.run_id,a.code,a.severity,a.created_at,a.evidence,h.actor,h.at
           FROM alerts AS a LEFT JOIN alert_acknowledgments AS h ON a.id=h.alert_id
           WHERE (CAST(? AS TEXT) IS NULL OR a.run_id=?) """ + scope + """ ORDER BY a.created_at DESC,a.id DESC LIMIT ? OFFSET ?""",
        (run_id, run_id, *args, limit, offset),
    ).fetchall()
    return [
        {"id": row[0], "run_id": row[1], "code": row[2], "severity": row[3], "created_at": row[4],
         "evidence": json.loads(row[5]), "status": "ACKNOWLEDGED" if row[6] else "OPEN",
         "acknowledgment": {"actor": row[6], "at": row[7]} if row[6] else None}
        for row in rows
    ]


def acknowledge(db: sqlite3.Connection, alert_id: str, actor: str, correlation: str) -> bool:
    if not db.execute("SELECT 1 FROM alerts JOIN runs ON runs.id=alerts.run_id WHERE alerts.id=? AND " + run_visible_sql(db),
                      (alert_id, grant_json(db, actor))).fetchone():
        return False
    changed = db.execute(
        "INSERT INTO alert_acknowledgments(alert_id,actor,at) VALUES(?,?,?) ON CONFLICT(alert_id) DO NOTHING",
        (alert_id, actor, now()),
    )
    if changed.rowcount:
        record(db, actor, correlation, "alert.acknowledged", alert_id)
    return True
