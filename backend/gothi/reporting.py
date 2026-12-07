"""Versioned Arabic reports derived only from persisted, validated run evidence."""

import json
import sqlite3
from collections import Counter, defaultdict
from datetime import date, timedelta
from hashlib import sha256
from typing import Annotated, Literal
from uuid import UUID, uuid4

from pydantic import Field

from .alerts import alert_list, load_policy
from .approval_integrity import seal, verify_approval
from .audit import now, record
from .contracts import Contract, Metrics, QualityIssue, RowEvidence, RunSummary, UnitDayGap
from .core import compute_metrics
from .db_adapter import report_visible_sql
from .facility_access import grant_json, require_run
from .identity import AccessError, User
from .kpis import BlockingCode, Definition, Policy, registry
from .storage import RunNotFound, SqliteRuns


State = Literal["DRAFT", "SUBMITTED", "CHANGES_REQUESTED", "APPROVED", "SUPERSEDED"]
RELEASED = ("APPROVED", "SUPERSEDED")


class VersionInput(Contract):
    run_id: UUID


class ReviewInput(Contract):
    comment: Annotated[str, Field(max_length=1000)] = ""


class Group(Contract):
    key: str
    start: date
    end: date
    unit: str | None = None
    metrics: Metrics
    source_lines: tuple[int, ...]


class Snapshot(Contract):
    observations: tuple[RowEvidence, ...] | None = None
    run: RunSummary
    definitions: tuple[Definition, ...]
    period: Group
    facilities: tuple[Group, ...]
    trend: tuple[Group, ...]
    issues: tuple[QualityIssue, ...]
    gaps: tuple[UnitDayGap, ...]
    alerts: tuple[dict, ...]
    policy: Policy
    limitations: tuple[str, ...]
    follow_up: tuple[str, ...]


class Version(Contract):
    report_id: str
    version: int
    author_id: str
    run_id: str
    created_at: str
    status: State


def snapshot_run(db: sqlite3.Connection, run_id: UUID) -> Snapshot:
    run_key = str(run_id)
    saved = db.execute("SELECT summary,detail FROM runs WHERE id=? AND status='analyzed'", (run_key,)).fetchone()
    if saved is None:
        raise RunNotFound
    run = RunSummary.model_validate_json(saved[0])
    stored_metrics = Metrics.model_validate(json.loads(saved[1])["metrics"])
    evidence = defaultdict(list)
    for kind, payload in db.execute("SELECT kind,payload FROM evidence WHERE run_id=? ORDER BY kind,position", (run_key,)):
        evidence[kind].append(payload)
    rows = tuple(RowEvidence.model_validate_json(payload) for payload in evidence["row"])
    issues = tuple(QualityIssue.model_validate_json(payload) for payload in evidence["issue"])
    gaps = tuple(UnitDayGap.model_validate_json(payload) for payload in evidence["gap"])
    scope = run.scope
    days = (scope.end - scope.start).days + 1
    by_unit: dict[str, list[RowEvidence]] = defaultdict(list)
    by_day: dict[date, list[RowEvidence]] = defaultdict(list)
    for row in rows:
        by_unit[row.unit].append(row)
        by_day[row.day].append(row)

    def group(key: str, start: date, end: date, data: list[RowEvidence], expected: int, unit: str | None = None) -> Group:
        return Group(key=key, start=start, end=end, unit=unit, metrics=compute_metrics(data, expected=expected, end=end),
                     source_lines=tuple(row.line for row in data))

    timestamp_days = tuple(scope.start + timedelta(days=index) for index in range(days))
    policy = load_policy(db)
    follow_up = ("راجع السجلات المعزولة وأيام الوحدات الناقصة وفق الأدلة.",) if issues or gaps else (
        "راجع نطاق التحليل ومصدر البيانات قبل استخدام المسودة.",)
    return Snapshot(
        run=run, observations=rows, definitions=registry(policy),
        period=Group(key="period", start=scope.start, end=scope.end, metrics=stored_metrics,
                     source_lines=tuple(row.line for row in rows)),
        facilities=tuple(group(unit, scope.start, scope.end, by_unit[unit], days, unit)
                         for unit in scope.expected_units),
        trend=tuple(group(day.isoformat(), day, day, by_day[day], len(scope.expected_units))
                    for day in timestamp_days),
        issues=issues, gaps=gaps, alerts=tuple(alert_list(db, limit=100, run_id=run_key)), policy=policy,
        limitations=("هذا التقرير يعتمد على بيانات اصطناعية فقط.",
                     "تُستبعد السجلات المفقودة وغير الصالحة من حساب الإشغال.",
                     "الحدود التشغيلية إعدادات تجريبية محلية."),
        follow_up=follow_up,
    )


def blocking_issues(snapshot: Snapshot, policy: Policy) -> dict[BlockingCode, int]:
    findings = Counter(issue.code for issue in snapshot.issues)
    findings["missing_unit_day"] = sum(gap.status == "missing" for gap in snapshot.gaps)
    return {code: findings[code] for code in policy.blocking_codes if findings[code]}


def version_info(row: tuple) -> Version:
    return Version(report_id=row[0], version=row[1], author_id=row[2], run_id=row[3], created_at=row[4], status=row[5])




class Reports:
    def __init__(self, store: SqliteRuns):
        self.store = store

    def listing(self, user: User, limit: int, offset: int, status: State | None = None) -> list[Version]:
        with self.store.transaction() as db:
            rows = db.execute(
                """SELECT v.report_id,v.version,v.author_id,v.run_id,v.created_at,v.status
                   FROM report_versions AS v JOIN reports AS r ON r.id=v.report_id
                   WHERE (? IN ('admin','reviewer') OR r.owner_id=? OR v.status IN ('APPROVED','SUPERSEDED'))
                     AND (CAST(? AS TEXT) IS NULL OR v.status=?) AND """ + report_visible_sql(db) + """
                   ORDER BY v.created_at DESC,v.report_id,v.version DESC LIMIT ? OFFSET ?""",
                (user.role, user.id, status, status, grant_json(db, user.id), limit, offset),
            ).fetchall()
        return [version_info(row) for row in rows]

    def load(self, db: sqlite3.Connection, report_id: str, version: int, user: User) -> tuple[Version, str, str]:
        row = db.execute(
            """SELECT v.report_id,v.version,v.author_id,v.run_id,v.created_at,v.status,v.snapshot,r.owner_id
               FROM report_versions AS v JOIN reports AS r ON r.id=v.report_id WHERE report_id=? AND version=? AND """ + report_visible_sql(db),
            (report_id, version, grant_json(db, user.id)),
        ).fetchone()
        if row is None or (user.role not in {"admin", "reviewer"} and row[7] != user.id and row[5] not in RELEASED):
            raise AccessError(404, "report_not_found", "Report version not found.")
        if row[5] in RELEASED:
            verify_approval(db, report_id, version, row[6])
        return version_info(row), row[6], row[7]

    def get(self, report_id: str, version: int, user: User) -> dict:
        with self.store.transaction() as db:
            info, raw, _ = self.load(db, report_id, version, user)
            snapshot = Snapshot.model_validate_json(raw)
            decisions = db.execute(
                """SELECT actor,at,status,comment FROM review_decisions
                   WHERE report_id=? AND version=? ORDER BY id""", (report_id, version),
            ).fetchall()
            policy = load_policy(db)
        return {**info.model_dump(), "snapshot": snapshot.model_dump(mode="json", exclude={"observations"}),
                "evidence_sha256": sha256(raw.encode()).hexdigest(),
                "blocking": blocking_issues(snapshot, policy) if info.status not in RELEASED else {},
                "decisions": [{"actor": item[0], "at": item[1], "status": item[2], "comment": item[3]} for item in decisions]}

    def export_event(self, report_id: str, version: int, state: State, user: User, fmt: str, correlation: str) -> None:
        with self.store.transaction(write=True) as db:
            info, _, _ = self.load(db, report_id, version, user)
            if info.status != state:
                raise AccessError(409, "report_changed", "Reload the report after its status changed.")
            record(db, user.id, correlation, "report.exported", report_id, version=version, format=fmt, status=state)

    def create(
        self, user: User, run_id: UUID, correlation: str, *, parent: tuple[str, int] | None = None,
    ) -> Version:
        with self.store.transaction(write=True) as db:
            return self.create_in(db, user, run_id, correlation, parent=parent)

    def create_in(
        self, db: sqlite3.Connection, user: User, run_id: UUID, correlation: str,
        *, parent: tuple[str, int] | None = None,
    ) -> Version:
        require_run(db, user.id, run_id)
        report_id, version = (parent[0], parent[1] + 1) if parent else (str(uuid4()), 1)
        created = now()
        if parent:
            old, _, owner = self.load(db, *parent, user)
            if owner != user.id:
                raise AccessError(403, "author_required", "Only the report owner can revise it.")
            latest = db.execute("SELECT MAX(version) FROM report_versions WHERE report_id=?", (report_id,)).fetchone()[0]
            if old.version != latest or old.status not in {"CHANGES_REQUESTED", "APPROVED"}:
                raise AccessError(409, "transition_invalid", "Revise only the latest returned or approved report.")
        else:
            db.execute("INSERT INTO reports VALUES(?,?)", (report_id, user.id))
        snapshot = snapshot_run(db, run_id)
        db.execute("INSERT INTO report_versions VALUES(?,?,?,?,?,'DRAFT',?)",
                   (report_id, version, user.id, str(run_id), created, snapshot.model_dump_json()))
        record(db, user.id, correlation, "report.revised" if parent else "report.created", report_id,
               version=version, run_id=str(run_id))
        return Version(report_id=report_id, version=version, author_id=user.id, run_id=str(run_id),
                       created_at=created, status="DRAFT")

    def transition(
        self, report_id: str, version: int, user: User, target: State, comment: str, correlation: str,
    ) -> Version:
        with self.store.transaction(write=True) as db:
            info, raw, _ = self.load(db, report_id, version, user)
            expected = "DRAFT" if target == "SUBMITTED" else "SUBMITTED"
            if info.status != expected:
                raise AccessError(409, "transition_invalid", "This report is not in the required state.")
            if target == "SUBMITTED" and user.id != info.author_id:
                raise AccessError(403, "author_required", "Only the author can submit this draft.")
            if target != "SUBMITTED" and user.id == info.author_id:
                raise AccessError(403, "self_review", "The author cannot make a review decision on this version.")
            if target == "CHANGES_REQUESTED" and not comment.strip():
                raise AccessError(422, "review_comment_required", "Explain the changes required.")
            decision_metadata = {"version": version}
            if target == "APPROVED":
                policy = load_policy(db)
                if blocking_issues(Snapshot.model_validate_json(raw), policy):
                    raise AccessError(409, "quality_blocked", "Resolve the configured quality blocks before approval.")
                seal(db, report_id, version, raw, "approval")
                decision_metadata["evidence_sha256"] = sha256(raw.encode()).hexdigest()
                decision_metadata["blocking_codes"] = ",".join(sorted(policy.blocking_codes))
                prior = db.execute("SELECT version FROM report_versions WHERE report_id=? AND status='APPROVED'",
                                   (report_id,)).fetchone()
                if prior:
                    self.load(db, report_id, prior[0], user)
                    db.execute("UPDATE report_versions SET status='SUPERSEDED' WHERE report_id=? AND version=?",
                               (report_id, prior[0]))
                    db.execute(
                        """INSERT INTO review_decisions(report_id,version,actor,at,status,comment)
                           VALUES(?,?,?,?,'SUPERSEDED',NULL)""", (report_id, prior[0], user.id, now()),
                    )
                    record(db, user.id, correlation, "report.superseded", report_id, version=prior[0])
            db.execute("UPDATE report_versions SET status=? WHERE report_id=? AND version=?",
                       (target, report_id, version))
            db.execute("INSERT INTO review_decisions(report_id,version,actor,at,status,comment) VALUES(?,?,?,?,?,?)",
                       (report_id, version, user.id, now(), target, comment.strip() or None))
            action = {"SUBMITTED": "report.submitted", "CHANGES_REQUESTED": "report.changes_requested",
                      "APPROVED": "report.approved"}[target]
            record(db, user.id, correlation, action, report_id, **decision_metadata)
        return info.model_copy(update={"status": target})
