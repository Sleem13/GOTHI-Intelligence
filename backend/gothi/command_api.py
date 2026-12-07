"""Facility-authorized context for the synthetic executive workspaces."""

import json
from collections import defaultdict
from datetime import date, timedelta
from hashlib import sha256
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query, Request

from .agent_scope import active_actor, facilities
from .alerts import load_policy
from .approval_integrity import verify_approval
from .audit import record
from .contracts import QualityIssue, RowEvidence, RunSummary, UnitDayGap
from .core import compute_metrics
from .db_adapter import json_array_each_sql, json_extract_text, json_param_each_sql
from .facility_registry import REGISTRY
from .governance_api import Member
from .identity import AccessError
from .performance import build_performance
from .reporting import Snapshot
from .storage import SqliteRuns


def unavailable():
    return AccessError(404, "command_unavailable", "This resource is unavailable in your scope.")


def source_choices(db, grants, executive):
    # Filter by facility before LIMIT so hidden resources never displace visible choices.
    args = (json.dumps(grants),)
    run_start = json_extract_text(db, "summary", ("scope", "start"))
    run_end = json_extract_text(db, "summary", ("scope", "end"))
    run_units = json_array_each_sql(db, "summary", ("scope", "expected_units"))
    grant_each = json_param_each_sql(db)
    runs = [] if executive else [
        {"id": row[0], "start": row[1], "end": row[2]} for row in db.execute(
            f"""SELECT id,{run_start},{run_end} FROM runs
                WHERE status='analyzed' AND EXISTS (
                  SELECT 1 FROM ({run_units}) AS _ru
                  WHERE _ru.value IN ({grant_each}))
                ORDER BY created_at DESC,id DESC LIMIT 100""", args)]
    rep_start = json_extract_text(db, "snapshot", ("run", "scope", "start"))
    rep_end = json_extract_text(db, "snapshot", ("run", "scope", "end"))
    rep_units = json_array_each_sql(db, "snapshot", ("run", "scope", "expected_units"))
    reports = [
        {"report_id": row[0], "version": row[1], "start": row[2], "end": row[3]} for row in db.execute(
            f"""SELECT report_id,version,{rep_start},{rep_end}
                FROM report_versions WHERE status='APPROVED' AND NOT EXISTS (
                  SELECT 1 FROM ({rep_units}) AS _rv
                  WHERE _rv.value NOT IN ({grant_each}))
                ORDER BY created_at DESC,report_id,version DESC LIMIT 100""", args)]
    return runs, reports


def project(db, user, grants, run_id, report_id, version, requested, start, end):
    if (run_id is None) == (report_id is None) or (version is None) != (report_id is None):
        raise AccessError(422, "invalid_selection", "Choose one run or approved report version.")
    snapshot = None
    if report_id:
        saved = db.execute("SELECT snapshot FROM report_versions WHERE report_id=? AND version=? AND status='APPROVED'",
                           (str(report_id), version)).fetchone()
        if saved is None:
            raise unavailable()
        snapshot = Snapshot.model_validate_json(saved[0])
        run = snapshot.run
        if not set(run.scope.expected_units) <= set(grants):
            raise unavailable()
        verify_approval(db, str(report_id), version, saved[0])
        digest = sha256(saved[0].encode()).hexdigest()
    else:
        if user.role == "executive":
            raise unavailable()
        saved = db.execute("SELECT summary FROM runs WHERE id=? AND status='analyzed'", (str(run_id),)).fetchone()
        if saved is None:
            raise unavailable()
        run = RunSummary.model_validate_json(saved[0])
        digest = run.source.sha256

    permitted = set(run.scope.expected_units).intersection(grants)
    units = set(requested or permitted)
    if not units or not units <= permitted:
        raise unavailable()
    start = start or run.scope.start
    end = end or run.scope.end
    if not run.scope.start <= start <= end <= run.scope.end:
        raise AccessError(422, "invalid_period", "Select dates inside the source period.")
    all_dates = start == run.scope.start and end == run.scope.end
    full = all_dates and units == set(run.scope.expected_units)
    if snapshot:
        rows, issues, gaps, alerts = snapshot.observations, snapshot.issues, snapshot.gaps, snapshot.alerts
    else:
        evidence = defaultdict(list)
        schemas = {"row": RowEvidence, "gap": UnitDayGap, "issue": QualityIssue}
        for kind, payload in db.execute("SELECT kind,payload FROM evidence WHERE run_id=? ORDER BY position",
                                        (str(run_id),)):
            if kind != "issue" or full:
                evidence[kind].append(schemas[kind].model_validate_json(payload))
        rows, issues, gaps = evidence["row"], evidence["issue"], evidence["gap"]
        alert_unit = json_extract_text(db, "evidence", ("unit",))
        unit_param = json_param_each_sql(db)
        alerts = ({"code": code, "evidence": json.loads(payload)} for code, payload in db.execute(
            f"""SELECT code,evidence FROM alerts WHERE run_id=? AND
                ({alert_unit} IN ({unit_param})
                 OR (CAST(? AS INTEGER) = 1 AND {alert_unit} IS NULL))
                ORDER BY created_at DESC,id DESC""", (str(run_id), json.dumps(sorted(units)), 1 if full else 0)))
    days = [start + timedelta(days=i) for i in range((end-start).days + 1)]
    profile, trend = [], []
    visible = None
    if rows is not None:
        visible = [r for r in rows if r.unit in units and start <= r.day <= end]
        def group(records, expected, last):
            return {"metrics": compute_metrics(records, expected=expected, end=last),
                    "source_lines": sorted(r.line for r in records)}
        totals = group(visible, len(units)*len(days), end)
        for unit in sorted(units):
            profile.append({"id": unit, **group([r for r in visible if r.unit == unit], len(days), end)})
        for day in days:
            trend.append({"day": day, **group([r for r in visible if r.day == day], len(units), day)})
    else:
        # Older immutable report versions have only marginal facility and day totals.
        empty = {"metrics": None, "source_lines": []}
        def frozen(group):
            return {"metrics": group.metrics, "source_lines": group.source_lines}
        profile = [{"id": g.unit, **(frozen(g) if all_dates else empty)} for g in snapshot.facilities if g.unit in units]
        totals = frozen(snapshot.period) if full else empty
        if len(profile) == 1 and all_dates:
            totals = {k: profile[0][k] for k in empty}
        if units == set(run.scope.expected_units):
            trend = [{"day": g.start, **frozen(g)} for g in snapshot.trend if start <= g.start <= end]
    rates = {item["id"]: item["metrics"].period.occupancy_pct for item in profile
             if item["metrics"] and item["metrics"].completeness_pct == 100 and item["metrics"].period.occupancy_pct is not None}
    visible_alerts = []
    for alert in alerts:
        ev = alert["evidence"]
        if ev["unit"] in units:
            dates = [d for d in ev["dates"] if start.isoformat() <= d <= end.isoformat()]
            if not dates:
                continue
        elif full and ev["unit"] is None:
            dates = ev["dates"]
        else:
            continue
        visible_alerts.append({"code": alert["code"], "unit": ev["unit"], "dates": dates})
    previous = None
    if rows is not None and (start-run.scope.start).days >= len(days):
        first = start - timedelta(days=len(days))
        earlier = [row for row in rows if row.unit in units and first <= row.day < start]
        prior = compute_metrics(earlier, expected=len(units)*len(days), end=start-timedelta(days=1))
        now = totals["metrics"]
        if (prior.completeness_pct == now.completeness_pct == 100
                and prior.period.occupancy_pct is not None and now.period.occupancy_pct is not None):
            previous = {"points": round(now.period.occupancy_pct-prior.period.occupancy_pct, 2),
                        "start": first, "end": start-timedelta(days=1),
                        "source_lines": sorted(row.line for row in earlier)}
    scoped_gaps = [g for g in gaps if g.unit in units and start <= g.day <= end]
    scoped_issues = issues if full else []
    performance = build_performance(
        units=sorted(units),
        days=days,
        visible=visible,
        profile=profile,
        gaps=scoped_gaps,
        issues=scoped_issues,
        issues_available=full,
        previous=previous,
        policy=load_policy(db),
    )
    return {"data_classification": "synthetic_demonstration",
            "source": {"kind": "report" if snapshot else "run", "id": report_id or run_id, "version": version,
                       "start": start, "end": end, "run_created_at": run.created_at, "sha256": digest if full or snapshot else None},
            **totals, "facilities": profile, "trend": trend, "issues": scoped_issues,
            "issues_available": full, "gaps": scoped_gaps,
            "alerts": visible_alerts,
            "performance": performance,
            "briefing": {"previous": previous, "highest": [u for u,v in rates.items() if v == max(rates.values())],
                         "lowest": [u for u,v in rates.items() if v == min(rates.values())],
                         "follow_up": "راجع التغطية والأدلة قبل اتخاذ إجراء إداري.",
                         "limitation": "موجز معلوماتي من بيانات توضيحية ضمن الفترة المختارة."}}


def router(store: SqliteRuns):
    routes = APIRouter(prefix="/v1/command")

    @routes.get("/catalog")
    def catalog(user: Member):
        with store.transaction() as db:
            actor = active_actor(db, user.id)
            grants = facilities(db, actor)
            runs, reports = source_choices(db, grants, actor.role == "executive")
            return {"facilities": [f for f in REGISTRY if f.id in grants], "runs": runs, "reports": reports}

    @routes.get("/view")
    def view(request: Request, user: Member, run_id: UUID | None = None, report_id: UUID | None = None,
             version: Annotated[int | None, Query(ge=1, le=1000000)] = None,
             facility: Annotated[list[str] | None, Query(max_length=3)] = None,
             start: date | None = None, end: date | None = None):
        try:
            with store.transaction(write=True) as db:
                actor = active_actor(db, user.id)
                data = project(db, actor, facilities(db, actor), run_id, report_id, version, facility, start, end)
                record(db, actor.id, request.state.correlation, "command.view", str(run_id or report_id))
                return data
        except AccessError:
            with store.transaction(write=True) as db:
                record(db, user.id, request.state.correlation, "command.view", outcome="denied")
            raise

    return routes
