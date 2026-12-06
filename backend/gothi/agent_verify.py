"""Verify structural, numerical, and provenance claims independently of composition."""

from datetime import date, timedelta

from .agent_contracts import Fact, Reference, Selection
from .agent_scope import visible_report
from .agent_tools import SUMMARY_LIMIT, ToolContext, alerts_tool, rows_for, visible_reports, visible_runs
from .alerts import load_policy
from .contracts import QualityIssue, RowEvidence, UnitDayGap
from .identity import ALL, AccessError
from .kpis import registry
from .reporting import Group


def invalid() -> AccessError:
    return AccessError(409, "evidence_invalid", "Evidence verification rejected the response.")


def expected_groups(fact: Fact, ref: Reference) -> tuple[tuple, ...]:
    if fact.tool == "compare":
        return tuple((unit, ref.start, ref.end, unit) for unit in ref.facilities)
    if fact.tool == "trend":
        dates = (ref.start + timedelta(days=offset) for offset in range((ref.end - ref.start).days + 1))
        return tuple((day.isoformat(), day, day, None) for day in dates)
    return (("period", ref.start, ref.end, None),)


def check_measures(group: Group, ref: Reference, rows: tuple[RowEvidence, ...]) -> None:
    scoped = [row for row in rows if group.start <= row.day <= group.end
              and (group.unit is None or group.unit == row.unit)]
    expected = (group.end - group.start).days + 1
    expected *= 1 if group.unit else len(ref.facilities)
    capacity = occupied = last_capacity = last_occupied = last_count = 0
    for row in scoped:
        capacity += row.beds
        occupied += row.occupied
        if row.day == group.end:
            last_capacity += row.beds
            last_occupied += row.occupied
            last_count += 1
    metrics = group.metrics
    expected_period = (capacity if scoped else None, occupied if scoped else None,
                       round(100 * occupied / capacity, 2) if capacity else None)
    expected_last = (last_capacity if last_count else None, last_occupied if last_count else None,
                     round(100 * last_occupied / last_capacity, 2) if last_capacity else None, last_count)
    if ((metrics.period.bed_days, metrics.period.occupied_bed_days, metrics.period.occupancy_pct) != expected_period
            or (metrics.latest_day.beds, metrics.latest_day.occupied, metrics.latest_day.occupancy_pct,
                metrics.latest_day.reporting_units) != expected_last
            or (metrics.expected_unit_days, metrics.valid_unit_days, metrics.completeness_pct)
            != (expected, len(scoped), round(100 * len(scoped) / expected, 2))
            or group.source_lines != tuple(row.line for row in scoped)):
        raise invalid()


def check_definitions(ctx: ToolContext, fact: Fact, expected_count: int) -> None:
    current = registry_policy_definitions(ctx)
    if fact.definitions != current[:expected_count]:
        raise invalid()


def verify(ctx: ToolContext, selection: Selection, fact: Fact) -> None:
    """Require references and allow only the structured fields for each registered capability."""
    actor, granted = ctx.access(*ALL)
    allowed = {
        "runs": {"references"}, "kpis": {"definitions"}, "capacity": {"references", "definitions", "groups"},
        "compare": {"references", "definitions", "groups"}, "trend": {"references", "definitions", "groups"},
        "evidence": {"references", "rows", "truncated"},
        "quality": {"references", "issues", "gaps", "blocking_rules", "truncated"},
        "alerts": {"references", "alerts", "truncated"}, "reports": {"references", "definitions", "groups"},
        "report_status": {"references"},
    }.get(fact.tool)
    if allowed is None or any(value for key, value in fact.model_dump(exclude={"tool", *allowed}).items()):
        raise invalid()
    if fact.tool == "kpis":
        check_definitions(ctx, fact, 5)
        return
    if fact.tool == "reports":
        refs = visible_reports(ctx.reports, actor, granted, selection)
        if refs != fact.references or (not fact.groups and (len(refs) == 1 or fact.definitions)):
            raise invalid()
        if fact.groups:
            if len(refs) != 1:
                raise invalid()
            ref, snapshot = visible_report(ctx.reports, actor, refs[0].report_id, refs[0].report_version, granted)
            if fact.groups != (snapshot.period,) or fact.definitions != snapshot.definitions:
                raise invalid()
            check_measures(snapshot.period, ref, rows_for(ctx.store, ref))
        return
    if fact.tool == "report_status":
        if fact.references != visible_reports(ctx.reports, actor, granted, selection, approved_only=False):
            raise invalid()
        return
    if fact.tool == "runs" and selection.run_id is None:
        if fact.references != visible_runs(ctx.store, granted, selection):
            raise invalid()
        return
    ref = ctx.scope(selection, full=fact.tool in {"quality", "alerts"}).ref
    if fact.references != (ref,):
        raise invalid()
    if fact.tool in {"capacity", "compare", "trend"}:
        check_definitions(ctx, fact, 4)
        if tuple((item.key, item.start, item.end, item.unit) for item in fact.groups) != expected_groups(fact, ref):
            raise invalid()
        rows = rows_for(ctx.store, ref)
        for item in fact.groups:
            check_measures(item, ref, rows)
    if fact.tool == "evidence":
        rows = rows_for(ctx.store, ref)
        if fact.rows != rows[:SUMMARY_LIMIT] or fact.truncated != (len(rows) > SUMMARY_LIMIT):
            raise invalid()
    if fact.tool == "quality":
        with ctx.store.transaction() as db:
            blocking = load_policy(db).blocking_codes
        issues = ctx.store.evidence(ref.run_id, "issue", QualityIssue, SUMMARY_LIMIT, 0)
        gaps = ctx.store.evidence(ref.run_id, "gap", UnitDayGap, SUMMARY_LIMIT, 0)
        if (fact.issues != issues.items or fact.gaps != gaps.items or fact.blocking_rules != blocking
                or fact.truncated != (max(issues.total, gaps.total) > SUMMARY_LIMIT)):
            raise invalid()
    if fact.tool == "alerts":
        current = alerts_tool(ctx, selection)
        if fact.alerts != current.alerts or fact.truncated != current.truncated:
            raise invalid()
        verify_alerts(ctx, fact, ref)


def registry_policy_definitions(ctx: ToolContext):
    with ctx.store.transaction() as db:
        return registry(load_policy(db))


def verify_alerts(ctx: ToolContext, fact: Fact, ref: Reference) -> None:
    definitions = {(item.id, item.version) for item in registry_policy_definitions(ctx)}
    rows = rows_for(ctx.store, ref)

    def rate(period: tuple[RowEvidence, ...]) -> float | None:
        capacity = sum(item.beds for item in period)
        return round(100 * sum(item.occupied for item in period) / capacity, 2) if capacity else None

    for alert in fact.alerts:
        details = alert.evidence
        if alert.code == "missing_submission":
            gaps = ctx.store.evidence(ref.run_id, "gap", UnitDayGap, 270, 0).items
            expected = tuple(item.day.isoformat() for item in gaps
                             if item.unit == details.unit and item.status == "missing")
            if not expected or set(details.dates) != set(expected):
                raise invalid()
        elif alert.code == "invalid_records":
            issues = ctx.store.evidence(ref.run_id, "issue", QualityIssue, 3000, 0).items
            if details.lines != tuple(sorted({item.line for item in issues})):
                raise invalid()
        else:
            if (details.metric, details.definition_version) not in definitions:
                raise invalid()
            if alert.code == "occupancy_threshold":
                if details.dates != (ref.start.isoformat(), ref.end.isoformat()):
                    raise invalid()
                expected_value = rate(rows)
            else:
                first, second = map(date.fromisoformat, details.dates)
                groups = tuple(tuple(row for row in rows if row.day == day) for day in (first, second))
                if second != first + timedelta(days=1) or any(len(group) != len(ref.facilities) for group in groups):
                    raise invalid()
                prior, latest = (rate(group) for group in groups)
                expected_value = round(abs(latest - prior), 2) if prior is not None and latest is not None else None
            if expected_value is None or details.observed != expected_value or details.threshold is None or expected_value < details.threshold:
                raise invalid()
