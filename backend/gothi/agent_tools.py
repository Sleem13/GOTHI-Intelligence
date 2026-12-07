"""Registered adapters to existing synthetic data and reporting services."""

import json
from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, timedelta
from time import perf_counter
from types import MappingProxyType
from typing import Literal
from uuid import UUID

from .agent_contracts import AgentAlert, Fact, Reference, Selection, ToolName, VERSION
from .agent_scope import ScopedRun, active_actor, facilities, reference, resolve_run, visible_report
from .alerts import alert_list, load_policy
from .contracts import QualityIssue, RowEvidence, RunSummary, Unit, UnitDayGap
from .core import compute_metrics
from .db_adapter import json_array_each_sql, json_extract_text, json_param_each_sql
from .identity import ALL, STAFF, WRITE, AccessError, Role, User, permit
from .intake import MAX_ROWS
from .kpis import registry
from .reporting import Group, Reports
from .storage import SqliteRuns


TOOL_LIMIT = 3
SUMMARY_LIMIT = 40
TOOL_SECONDS = 2.0


@dataclass(frozen=True)
class ToolContext:
    store: SqliteRuns
    reports: Reports
    actor_id: str
    run_id: UUID
    correlation_id: str
    deadline: float
    checkpoint: Callable[[], None]

    def access(self, *roles: Role) -> tuple[User, tuple[Unit, ...]]:
        self.checkpoint()
        if perf_counter() >= self.deadline:
            raise AccessError(408, "execution_timeout", "The execution reached its time budget.")
        with self.store.transaction() as db:
            actor = permit(active_actor(db, self.actor_id), *roles)
            return actor, facilities(db, actor)

    def scope(self, selection: Selection, *, full: bool = False) -> ScopedRun:
        actor, granted = self.access(*STAFF)
        return resolve_run(self.store, actor, selection, granted, full=full)


@dataclass(frozen=True)
class Tool:
    name: ToolName
    roles: tuple[Role, ...]
    handler: Callable[[ToolContext, Selection], Fact] | None
    access: Literal["read", "write"] = "read"
    version: str = VERSION
    timeout_seconds: float = TOOL_SECONDS


def rows_for(store: SqliteRuns, ref: Reference) -> tuple[RowEvidence, ...]:
    page = store.evidence(ref.run_id, "row", RowEvidence, MAX_ROWS, 0)
    if page.total > MAX_ROWS:
        raise AccessError(409, "evidence_limit", "The saved run exceeds the Copilot evidence limit.")
    return tuple(row for row in page.items if row.unit in ref.facilities and ref.start <= row.day <= ref.end)


def visible_runs(store: SqliteRuns, granted: tuple[Unit, ...], selection: Selection) -> tuple[Reference, ...]:
    if not granted or not set(selection.facilities) <= set(granted):
        return ()
    start = selection.start.isoformat() if selection.start else None
    end = selection.end.isoformat() if selection.end else None
    with store.transaction() as db:
        run_units = json_array_each_sql(db, "summary", ("scope", "expected_units"))
        param_each = json_param_each_sql(db)
        run_start = json_extract_text(db, "summary", ("scope", "start"))
        run_end = json_extract_text(db, "summary", ("scope", "end"))
        rows = db.execute(
            f"""SELECT summary FROM runs WHERE status='analyzed'
                AND EXISTS (SELECT 1 FROM ({run_units}) AS unit
                            JOIN ({param_each}) AS granted ON granted.value=unit.value)
                AND NOT EXISTS ({param_each} EXCEPT {run_units})
                AND (CAST(? AS TEXT) IS NULL OR ({run_start}<=? AND {run_end}>=?))
                ORDER BY created_at DESC,id DESC LIMIT ?""",
            (json.dumps(granted), json.dumps(selection.facilities), start, start, end, SUMMARY_LIMIT),
        ).fetchall()
    references = []
    for (payload,) in rows:
        run = RunSummary.model_validate_json(payload)
        visible = set(run.scope.expected_units).intersection(granted)
        references.append(reference(run, tuple(sorted(set(selection.facilities) or visible))))
    return tuple(references)


def visible_reports(reports: Reports, actor: User, granted: tuple[Unit, ...],
                    selection: Selection, *, approved_only: bool = True) -> tuple[Reference, ...]:
    if selection.report_id:
        entries = ((selection.report_id, selection.report_version),)
    else:
        status = "APPROVED" if approved_only else None
        start = selection.start.isoformat() if selection.start else None
        end = selection.end.isoformat() if selection.end else None
        with reports.store.transaction() as db:
            rep_units = json_array_each_sql(db, "v.snapshot", ("run", "scope", "expected_units"))
            param_each = json_param_each_sql(db)
            rep_start = json_extract_text(db, "v.snapshot", ("run", "scope", "start"))
            rep_end = json_extract_text(db, "v.snapshot", ("run", "scope", "end"))
            rows = db.execute(
                f"""SELECT v.report_id,v.version FROM report_versions AS v JOIN reports AS r ON r.id=v.report_id
                    WHERE (? IN ('admin','reviewer') OR r.owner_id=? OR v.status IN ('APPROVED','SUPERSEDED'))
                      AND (CAST(? AS TEXT) IS NULL OR v.status=?)
                      AND NOT EXISTS ({rep_units} EXCEPT {param_each})
                      AND (?=0 OR (SELECT COUNT(*) FROM ({rep_units}) AS _rc)=?)
                      AND NOT EXISTS ({param_each} EXCEPT {rep_units})
                      AND (CAST(? AS TEXT) IS NULL OR ({rep_start}=? AND {rep_end}=?))
                    ORDER BY v.created_at DESC,v.report_id,v.version DESC LIMIT ?""",
                (actor.role, actor.id, status, status, json.dumps(granted), len(selection.facilities),
                 len(selection.facilities), json.dumps(selection.facilities), start, start, end, SUMMARY_LIMIT),
            ).fetchall()
        entries = tuple((UUID(report_id), version) for report_id, version in rows)
    result = []
    for identifier, version in entries:
        try:
            ref, _ = visible_report(reports, actor, identifier, version, granted, approved_only=approved_only)
        except AccessError as exc:
            if selection.report_id or exc.status != 404:
                raise
            continue
        if selection.facilities and set(selection.facilities) != set(ref.facilities):
            continue
        if selection.start and (ref.start != selection.start or ref.end != selection.end):
            continue
        result.append(ref)
    return tuple(result)


def runs_tool(ctx: ToolContext, selection: Selection) -> Fact:
    _, granted = ctx.access(*STAFF)
    if selection.report_id:
        raise AccessError(422, "selection_required", "Select a saved run or clear your report selection.")
    if selection.run_id:
        return Fact(tool="runs", references=(ctx.scope(selection).ref,))
    return Fact(tool="runs", references=visible_runs(ctx.store, granted, selection))


def definitions_tool(ctx: ToolContext, _: Selection) -> Fact:
    ctx.access(*ALL)
    with ctx.store.transaction() as db:
        return Fact(tool="kpis", definitions=registry(load_policy(db)))


def group(key: str, start: date, end: date, rows: tuple[RowEvidence, ...],
          units: int, unit: Unit | None = None) -> Group:
    return Group(key=key, start=start, end=end, unit=unit,
                 source_lines=tuple(row.line for row in rows),
                 metrics=compute_metrics(rows, expected=units * ((end - start).days + 1), end=end))


def metric_tool(ctx: ToolContext, selection: Selection, kind: Literal["capacity", "compare", "trend"]) -> Fact:
    ref = ctx.scope(selection).ref
    rows = rows_for(ctx.store, ref)
    if kind == "capacity":
        groups = (group("period", ref.start, ref.end, rows, len(ref.facilities)),)
    elif kind == "compare":
        if len(ref.facilities) < 2:
            raise AccessError(422, "comparison_scope_required", "Select at least two authorized facilities.")
        by_unit: dict[Unit, list[RowEvidence]] = defaultdict(list)
        for row in rows:
            by_unit[row.unit].append(row)
        groups = tuple(group(unit, ref.start, ref.end, tuple(by_unit[unit]), 1, unit) for unit in ref.facilities)
    else:
        by_day: dict[date, list[RowEvidence]] = defaultdict(list)
        for row in rows:
            by_day[row.day].append(row)
        days = (ref.start + timedelta(days=offset) for offset in range((ref.end - ref.start).days + 1))
        groups = tuple(group(day.isoformat(), day, day, tuple(by_day[day]), len(ref.facilities)) for day in days)
    with ctx.store.transaction() as db:
        definitions = registry(load_policy(db))[:4]
    return Fact(tool=kind, references=(ref,), definitions=definitions, groups=groups)


def quality_tool(ctx: ToolContext, selection: Selection) -> Fact:
    ref = ctx.scope(selection, full=True).ref
    issues = ctx.store.evidence(ref.run_id, "issue", QualityIssue, SUMMARY_LIMIT, 0)
    gaps = ctx.store.evidence(ref.run_id, "gap", UnitDayGap, SUMMARY_LIMIT, 0)
    with ctx.store.transaction() as db:
        blocking = load_policy(db).blocking_codes
    return Fact(tool="quality", references=(ref,), issues=issues.items, gaps=gaps.items, blocking_rules=blocking,
                truncated=max(issues.total, gaps.total) > SUMMARY_LIMIT)


def evidence_tool(ctx: ToolContext, selection: Selection) -> Fact:
    ref = ctx.scope(selection).ref
    rows = rows_for(ctx.store, ref)
    return Fact(tool="evidence", references=(ref,), rows=rows[:SUMMARY_LIMIT], truncated=len(rows) > SUMMARY_LIMIT)


def alerts_tool(ctx: ToolContext, selection: Selection) -> Fact:
    ref = ctx.scope(selection, full=True).ref
    with ctx.store.transaction() as db:
        alerts = tuple(AgentAlert.model_validate({key: item[key] for key in
                       ("id", "code", "severity", "evidence", "created_at", "status")})
                       for item in alert_list(db, limit=SUMMARY_LIMIT + 1, run_id=str(ref.run_id)))
    return Fact(tool="alerts", references=(ref,), alerts=alerts[:SUMMARY_LIMIT], truncated=len(alerts) > SUMMARY_LIMIT)


def reports_tool(ctx: ToolContext, selection: Selection) -> Fact:
    actor, granted = ctx.access(*ALL)
    if selection.run_id:
        raise AccessError(422, "selection_required", "Select a released report or clear the dataset selection.")
    refs = visible_reports(ctx.reports, actor, granted, selection)
    if len(refs) != 1 and not selection.report_id:
        return Fact(tool="reports", references=refs)
    if not refs:
        raise AccessError(404, "report_not_found", "Approved report unavailable in your scope.")
    ref = refs[0]
    _, snap = visible_report(ctx.reports, actor, ref.report_id, ref.report_version, granted)
    return Fact(tool="reports", references=refs, definitions=snap.definitions, groups=(snap.period,))


def report_status_tool(ctx: ToolContext, selection: Selection) -> Fact:
    actor, granted = ctx.access(*ALL)
    if selection.run_id:
        raise AccessError(422, "selection_required", "Select a report or clear the dataset selection.")
    return Fact(tool="report_status", references=visible_reports(
        ctx.reports, actor, granted, selection, approved_only=False,
    ))


TOOLS = MappingProxyType({item.name: item for item in (
    Tool("runs", STAFF, runs_tool),
    Tool("kpis", ALL, definitions_tool),
    Tool("capacity", STAFF, lambda ctx, selection: metric_tool(ctx, selection, "capacity")),
    Tool("compare", STAFF, lambda ctx, selection: metric_tool(ctx, selection, "compare")),
    Tool("trend", STAFF, lambda ctx, selection: metric_tool(ctx, selection, "trend")),
    Tool("quality", STAFF, quality_tool),
    Tool("evidence", STAFF, evidence_tool),
    Tool("alerts", STAFF, alerts_tool),
    Tool("reports", ALL, reports_tool),
    Tool("report_status", ALL, report_status_tool),
    Tool("draft", WRITE, None, access="write"),
)})


def run_read_tool(ctx: ToolContext, tool_name: ToolName, selection: Selection) -> Fact:
    tool = TOOLS.get(tool_name)
    if tool is None or tool.access != "read" or tool.handler is None:
        raise AccessError(403, "tool_denied", "This tool cannot execute in a read plan.")
    ctx.access(*tool.roles)
    started = perf_counter()
    result = tool.handler(ctx, Selection.model_validate(selection.model_dump()))
    ctx.checkpoint()
    if perf_counter() - started >= tool.timeout_seconds:
        raise AccessError(408, "tool_timeout", "The request reached the tool time budget.")
    if result.tool != tool_name or result.draft is not None:
        raise AccessError(409, "evidence_invalid", "The tool response failed evidence validation.")
    return result
