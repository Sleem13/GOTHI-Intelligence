"""Registered adapters to existing synthetic data and reporting services."""

import json
from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
from hashlib import sha256
from time import perf_counter
from types import MappingProxyType
from typing import Any, Literal
from uuid import UUID

from pydantic import Field, ValidationError

from .agent_contracts import AgentAlert, Fact, Reference, Selection, ToolName, VERSION
from .agent_scope import ScopedRun, active_actor, facilities, reference, resolve_run, visible_report
from .alerts import alert_list, load_policy
from .contracts import Contract, QualityIssue, RowEvidence, RunSummary, Unit, UnitDayGap
from .core import compute_metrics
from .critical_care_kpis import (
    CLINICAL_DISCLAIMER_AR,
    CLINICAL_DISCLAIMER_EN,
    build_critical_care_analytics,
    list_kpi_definitions,
    list_observations,
    list_snapshots,
)
from .db_adapter import json_array_each_sql, json_extract_text, json_param_each_sql
from .identity import ALL, STAFF, WRITE, AccessError, Role, User, permit
from .institutional_policies import (
    ComparisonOperator,
    ComparisonPurpose,
    ExecutionMode,
    compute_pct_change,
    evaluate_policy_gate,
    evaluate_significant_change,
    resolve_comparison_policies,
)
from .institutional_knowledge import retrieve_institutional_context
from .institutional_reconciliation import (
    diagnose_reconciliation_discrepancies,
    inspect_cell_evidence,
    list_reconciliation_issues,
)
from .institutional_registry import (
    granted_facility_ids,
    list_facilities,
    list_reporting_groups,
    list_reporting_periods,
    normalize_arabic,
    require_facility_access,
)
from .intake import MAX_ROWS
from .kpis import registry
from .reporting import Group, Reports
from .source_providers import list_source_providers
from .storage import BaseRunStore, SqliteRuns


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


# ---------------------------------------------------------------------------
# Phase 1A Closed Typed Agent Tool Registry (v2)
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class AgentToolContext:
    store: BaseRunStore
    reports: Reports
    actor_id: str
    task_id: UUID
    correlation_id: str
    deadline: float
    checkpoint: Callable[[], None]
    mode: ExecutionMode = "synthetic"

    def access(self, *roles: Role) -> tuple[User, tuple[Unit, ...], tuple[str, ...]]:
        self.checkpoint()
        if perf_counter() >= self.deadline:
            raise AccessError(408, "execution_timeout", "The execution reached its time budget.")
        with self.store.transaction() as db:
            actor = permit(active_actor(db, self.actor_id), *roles)
            v1_units = facilities(db, actor)
            v2_facs = granted_facility_ids(db, actor)
            return actor, v1_units, v2_facs


class ListFacilitiesInput(Contract):
    query: str | None = Field(default=None, max_length=120)


class ListFacilitiesOutput(Contract):
    facilities: tuple[dict[str, Any], ...] = ()
    reporting_groups: tuple[dict[str, Any], ...] = ()
    matched_facility_ids: tuple[str, ...] = ()
    granted_count: int = 0


class ListPeriodsInput(Contract):
    domain_code: str = Field(default="critical_care", max_length=64)


class ListPeriodsOutput(Contract):
    periods: tuple[dict[str, Any], ...] = ()
    latest_period_key: str | None = None


class DiscoverSourcesInput(Contract):
    period_key: str | None = Field(default=None, pattern=r"^20\d{2}-(0[1-9]|1[0-2])$")
    domain_code: str = Field(default="critical_care", max_length=64)


class DiscoverSourcesOutput(Contract):
    period_key: str | None = None
    domain_code: str
    documents: tuple[dict[str, Any], ...] = ()
    providers: tuple[dict[str, Any], ...] = ()
    missing_master_workbook: bool = False


class InspectReconciliationInput(Contract):
    period_key: str | None = Field(default=None, pattern=r"^20\d{2}-(0[1-9]|1[0-2])$")
    domain_code: str = Field(default="critical_care", max_length=64)
    facility_id: str | None = Field(default=None, max_length=64)


class InspectReconciliationOutput(Contract):
    period_key: str | None = None
    open_count: int = 0
    resolved_count: int = 0
    total: int = 0
    issues: tuple[dict[str, Any], ...] = ()


class ComputeCriticalCareKpisInput(Contract):
    period_key: str | None = Field(default=None, pattern=r"^20\d{2}-(0[1-9]|1[0-2])$")
    reference_period_key: str | None = Field(default=None, pattern=r"^20\d{2}-(0[1-9]|1[0-2])$")
    facility_id: str | None = Field(default=None, max_length=64)
    reporting_group_id: str | None = Field(default=None, max_length=64)
    care_type: Literal["all", "intensive", "intermediate"] = "all"
    specialty_code: str | None = Field(default=None, max_length=64)
    snapshot_id: str | None = Field(default=None, max_length=64)


class ComputeCriticalCareKpisOutput(Contract):
    source_mode: str
    active_period: str | None = None
    reference_period_key: str | None = None
    days_in_month: int | None = None
    kpi_registry_version: str
    kpi_approval_status: str
    summary: dict[str, Any] | None = None
    intensive_summary: dict[str, Any] | None = None
    intermediate_summary: dict[str, Any] | None = None
    comparison: dict[str, Any] | None = None
    facility_comparison: tuple[dict[str, Any], ...] = ()
    specialty_comparison: tuple[dict[str, Any], ...] = ()
    over_100_anomalies: tuple[dict[str, Any], ...] = ()
    over_100_count: int = 0
    inactive_capacity_cells: tuple[dict[str, Any], ...] = ()
    inactive_capacity_count: int = 0
    non_applicable_facilities: tuple[dict[str, Any], ...] = ()
    available_periods: tuple[dict[str, Any], ...] = ()
    reconciliation: dict[str, Any] = Field(default_factory=dict)
    source_version_ids: tuple[str, ...] = ()
    clinical_disclaimer_ar: str
    clinical_disclaimer_en: str
    empty_message_ar: str | None = None
    empty_message_en: str | None = None
    kpi_definitions_count: int = 0


class EvaluatePolicyComparisonInput(Contract):
    current_value: float | str | None = None
    baseline_value: float | str | None = None
    effective_date: str = Field(default="2026-10-01", pattern=r"^20\d{2}-\d{2}-\d{2}$")
    purpose: ComparisonPurpose = "routine_significant_change"
    threshold_pct: str = Field(default="25", max_length=16)
    operator: ComparisonOperator = ">="
    round_baseline_before_pct_change: bool | None = None
    mode: ExecutionMode = "synthetic"
    conflict_codes: tuple[str, ...] = ("C01", "C02", "C19", "C24")


class EvaluatePolicyComparisonOutput(Contract):
    effective_date: str
    purpose: ComparisonPurpose
    active_policies: tuple[dict[str, Any], ...] = ()
    percentage_change: dict[str, Any] | None = None
    significant_change: dict[str, Any] | None = None
    policy_gate: dict[str, Any]


class InspectSnapshotsInput(Contract):
    period_key: str | None = Field(default=None, pattern=r"^20\d{2}-(0[1-9]|1[0-2])$")
    facility_id: str | None = Field(default=None, max_length=64)


class InspectSnapshotsOutput(Contract):
    snapshots: tuple[dict[str, Any], ...] = ()
    observations: tuple[dict[str, Any], ...] = ()


class InspectLegacyRunsInput(Contract):
    run_id: UUID | None = None
    facilities: tuple[Unit, ...] = ()


class InspectLegacyRunsOutput(Contract):
    references: tuple[dict[str, Any], ...] = ()
    period_metrics: dict[str, Any] | None = None


class ProposeSnapshotInput(Contract):
    period_key: str = Field(pattern=r"^20\d{2}-(0[1-9]|1[0-2])$")
    reference_period_key: str | None = Field(default=None, pattern=r"^20\d{2}-(0[1-9]|1[0-2])$")


class ProposeSnapshotOutput(Contract):
    period_key: str
    reference_period_key: str | None = None
    ready_to_seal: bool
    open_reconciliation_count: int = 0
    blocking_reason: str | None = None
    summary: dict[str, Any] | None = None


class RetrieveInstitutionalKnowledgeInput(Contract):
    facility_id: str | None = Field(default=None, max_length=64)
    period_key: str | None = Field(default=None, pattern=r"^20\d{2}-(0[1-9]|1[0-2])$")
    service_code: str = Field(default="CRITICAL_CARE", max_length=64)


class RetrieveInstitutionalKnowledgeOutput(Contract):
    service_code: str
    period_key: str | None = None
    priorities: tuple[dict[str, Any], ...] = ()
    operational_input_categories: dict[str, dict[str, str]] = Field(default_factory=dict)
    terminology_standard: tuple[dict[str, Any], ...] = ()
    official_conventions: dict[str, Any] = Field(default_factory=dict)
    operational_context_events: tuple[dict[str, Any], ...] = ()
    service_applicability: tuple[dict[str, Any], ...] = ()
    non_applicable_facilities: tuple[dict[str, Any], ...] = ()
    historical_corrections: tuple[dict[str, Any], ...] = ()


class InspectCellEvidenceInput(Contract):
    period_key: str = Field(pattern=r"^20\d{2}-(0[1-9]|1[0-2])$")
    facility_id: str | None = Field(default=None, max_length=64)
    care_type: Literal["all", "intensive", "intermediate"] = "all"
    specialty_code: str | None = Field(default=None, max_length=64)
    metric_key: str | None = Field(default=None, max_length=64)
    limit: int = Field(default=40, ge=1, le=100)


class InspectCellEvidenceOutput(Contract):
    period_key: str
    total: int = 0
    items: tuple[dict[str, Any], ...] = ()


class DiagnoseDiscrepanciesInput(Contract):
    period_key: str = Field(pattern=r"^20\d{2}-(0[1-9]|1[0-2])$")
    facility_id: str | None = Field(default=None, max_length=64)
    domain_code: str = Field(default="critical_care", max_length=64)


class DiagnoseDiscrepanciesOutput(Contract):
    period_key: str
    domain_code: str
    total_issues: int = 0
    open_or_proposed: int = 0
    resolved: int = 0
    assessments: tuple[dict[str, Any], ...] = ()


class ProposeDiscrepancyResolutionInput(Contract):
    issue_id: str = Field(min_length=4, max_length=64)
    action: Literal["approve", "select_a", "select_b", "clarify", "escalate"] = "approve"
    reason: str = Field(min_length=5, max_length=600)


class ProposeDiscrepancyResolutionOutput(Contract):
    action_type: Literal["resolve_discrepancy"] = "resolve_discrepancy"
    issue_id: str
    period_key: str
    facility_id: str | None = None
    metric_key: str
    action: str
    proposed_value: float | None = None
    reason: str
    ready_to_apply: bool = True
    blocking_reason: str | None = None


@dataclass(frozen=True)
class AgentToolSpec:
    name: str
    version: str
    description_ar: str
    description_en: str
    input_model: type[Contract]
    output_model: type[Contract]
    roles: tuple[Role, ...]
    access: Literal["read", "write_requires_confirmation"]
    timeout_seconds: float
    idempotent: bool
    handler: Callable[[AgentToolContext, Any], Contract]


def _tool_list_authorized_facilities(ctx: AgentToolContext, params: ListFacilitiesInput) -> ListFacilitiesOutput:
    user, _, _ = ctx.access(*ALL)
    with ctx.store.transaction() as db:
        facs = list_facilities(db, user)
        groups = list_reporting_groups(db, user)
    matched: list[str] = []
    if params.query:
        q_norm = normalize_arabic(params.query)
        q_upper = params.query.strip().upper()
        for f in facs:
            if (
                f["id"] == params.query
                or f["facility_code"] == q_upper
                or q_norm in normalize_arabic(f["name_ar"])
                or q_norm in normalize_arabic(f["name_en"])
                or any(q_norm in normalize_arabic(a.get("raw_alias")) for a in f.get("aliases", []))
            ):
                matched.append(f["id"])
    return ListFacilitiesOutput(
        facilities=tuple(facs),
        reporting_groups=tuple(groups),
        matched_facility_ids=tuple(matched),
        granted_count=len(facs),
    )


def _tool_list_reporting_periods(ctx: AgentToolContext, params: ListPeriodsInput) -> ListPeriodsOutput:
    del params
    ctx.access(*ALL)
    with ctx.store.transaction() as db:
        periods = list_reporting_periods(db)
    latest = periods[0]["period_key"] if periods else None
    return ListPeriodsOutput(periods=tuple(periods), latest_period_key=latest)


def _tool_discover_permitted_sources(ctx: AgentToolContext, params: DiscoverSourcesInput) -> DiscoverSourcesOutput:
    user, _, allowed_ids = ctx.access(*STAFF)
    with ctx.store.transaction() as db:
        clauses = ["1=1"]
        sql_params: list[Any] = []
        if params.period_key:
            clauses.append("sd.period_key = ?")
            sql_params.append(params.period_key)
        rows = db.execute(
            f"""SELECT sd.id, sd.period_key, sd.template_family, sd.data_classification,
                       sd.facility_id, sd.logical_key,
                       sdv.id, sdv.version_no, sdv.status, sdv.template_confidence,
                       COALESCE(ib.status, 'pending'), COALESCE(ib.valid_count, 0), COALESCE(ib.quarantined_count, 0)
                FROM source_documents AS sd
                JOIN source_document_versions AS sdv ON sdv.source_document_id = sd.id
                LEFT JOIN import_batches AS ib ON ib.source_version_id = sdv.id
                WHERE {' AND '.join(clauses)}
                ORDER BY sd.period_key DESC, sdv.version_no DESC LIMIT 50""",
            tuple(sql_params),
        ).fetchall()
    allowed_set = set(allowed_ids)
    docs: list[dict[str, Any]] = []
    has_master = False
    for r in rows:
        fac_id = r[4]
        if user.role != "admin" and fac_id is not None and fac_id not in allowed_set:
            continue
        if r[2] == "master_statistical_workbook":
            has_master = True
        docs.append({
            "source_document_id": r[0],
            "period_key": r[1],
            "template_family": r[2],
            "data_classification": r[3],
            "facility_id": fac_id,
            "logical_key": r[5],
            "source_version_id": r[6],
            "version_no": int(r[7]),
            "version_status": r[8],
            "template_confidence": float(r[9]),
            "batch_status": r[10],
            "valid_count": int(r[11]),
            "quarantined_count": int(r[12]),
        })
    return DiscoverSourcesOutput(
        period_key=params.period_key,
        domain_code=params.domain_code,
        documents=tuple(docs),
        providers=tuple(list_source_providers()),
        missing_master_workbook=not has_master,
    )


def _tool_inspect_reconciliation_status(
    ctx: AgentToolContext, params: InspectReconciliationInput
) -> InspectReconciliationOutput:
    user, _, _ = ctx.access(*STAFF)
    with ctx.store.transaction() as db:
        if params.facility_id:
            require_facility_access(db, user, {params.facility_id})
        res = list_reconciliation_issues(
            db,
            user=user,
            period_key=params.period_key,
            facility_id=params.facility_id,
            limit=50,
            offset=0,
        )
    items = [it for it in res["items"] if it.get("domain_code") == params.domain_code]
    open_statuses = {"OPEN", "PROPOSED_BY_POLICY", "PENDING_CLARIFICATION", "ESCALATED"}
    open_cnt = sum(1 for it in items if it.get("status") in open_statuses)
    resolved_cnt = sum(1 for it in items if it.get("status") == "RESOLVED")
    return InspectReconciliationOutput(
        period_key=params.period_key,
        open_count=open_cnt,
        resolved_count=resolved_cnt,
        total=len(items),
        issues=tuple(items[:20]),
    )


def _tool_compute_critical_care_kpis(
    ctx: AgentToolContext, params: ComputeCriticalCareKpisInput
) -> ComputeCriticalCareKpisOutput:
    user, _, _ = ctx.access(*ALL)
    with ctx.store.transaction() as db:
        analytics = build_critical_care_analytics(
            db,
            user=user,
            period_key=params.period_key,
            reference_period_key=params.reference_period_key,
            facility_id=params.facility_id,
            reporting_group_id=params.reporting_group_id,
            care_type=params.care_type,
            specialty_code=params.specialty_code,
            snapshot_id=params.snapshot_id,
        )
        defs = list_kpi_definitions(db, "critical_care")
    anomalies = analytics.get("anomalies") or []
    over_100 = tuple(a for a in anomalies if a.get("anomaly_flag") == "occupancy_exceeds_100_pct")
    inactive = tuple(a for a in anomalies if a.get("anomaly_flag") == "inactive_capacity")
    by_care = analytics.get("by_care_type") or {}
    return ComputeCriticalCareKpisOutput(
        source_mode=str(analytics.get("source_mode") or "empty"),
        active_period=analytics.get("period_key"),
        reference_period_key=analytics.get("reference_period_key"),
        days_in_month=analytics.get("days_in_month"),
        kpi_registry_version=str(analytics.get("kpi_registry_version") or "v1.0-provisional"),
        kpi_approval_status=str(analytics.get("kpi_approval_status") or "provisional"),
        summary=analytics.get("summary"),
        intensive_summary=by_care.get("intensive"),
        intermediate_summary=by_care.get("intermediate"),
        comparison=analytics.get("comparison"),
        facility_comparison=tuple(analytics.get("facility_comparison") or ()),
        specialty_comparison=tuple(analytics.get("specialty_comparison") or ()),
        over_100_anomalies=over_100,
        over_100_count=len(over_100),
        inactive_capacity_cells=inactive,
        inactive_capacity_count=len(inactive),
        non_applicable_facilities=tuple(analytics.get("non_applicable_facilities") or ()),
        available_periods=tuple(analytics.get("available_periods") or ()),
        reconciliation=dict(analytics.get("reconciliation") or {}),
        source_version_ids=tuple(analytics.get("source_version_ids") or ()),
        clinical_disclaimer_ar=str(analytics.get("clinical_context_disclaimer_ar") or CLINICAL_DISCLAIMER_AR),
        clinical_disclaimer_en=str(analytics.get("clinical_context_disclaimer_en") or CLINICAL_DISCLAIMER_EN),
        empty_message_ar=analytics.get("empty_message_ar"),
        empty_message_en=analytics.get("empty_message_en"),
        kpi_definitions_count=len(defs),
    )


def _tool_evaluate_policy_comparison(
    ctx: AgentToolContext, params: EvaluatePolicyComparisonInput
) -> EvaluatePolicyComparisonOutput:
    ctx.access(*ALL)
    with ctx.store.transaction() as db:
        policies = resolve_comparison_policies(db, effective_date=params.effective_date, purpose=params.purpose)
        gate = evaluate_policy_gate(params.conflict_codes, mode=params.mode, db=db)

    pct_dict: dict[str, Any] | None = None
    sig_dict: dict[str, Any] | None = None
    if params.current_value is not None and params.baseline_value is not None:
        pct = compute_pct_change(
            params.current_value,
            params.baseline_value,
            round_baseline_before_pct_change=params.round_baseline_before_pct_change,
        )
        pct_dict = pct.model_dump()
        sig = evaluate_significant_change(
            Decimal(pct.pct_change) if pct.pct_change is not None else None,
            threshold_pct=params.threshold_pct,
            operator=params.operator,
        )
        sig_dict = sig.model_dump()

    return EvaluatePolicyComparisonOutput(
        effective_date=params.effective_date,
        purpose=params.purpose,
        active_policies=tuple(p.model_dump() for p in policies),
        percentage_change=pct_dict,
        significant_change=sig_dict,
        policy_gate=gate.model_dump(),
    )


def _tool_inspect_critical_care_snapshots(
    ctx: AgentToolContext, params: InspectSnapshotsInput
) -> InspectSnapshotsOutput:
    user, _, _ = ctx.access(*ALL)
    with ctx.store.transaction() as db:
        if params.facility_id:
            require_facility_access(db, user, {params.facility_id})
        snaps = list_snapshots(db, user=user, period_key=params.period_key, domain_code="critical_care")
        obs = list_observations(
            db,
            user=user,
            period_key=params.period_key,
            domain_code="critical_care",
            facility_id=params.facility_id,
        )
    return InspectSnapshotsOutput(snapshots=tuple(snaps), observations=tuple(obs))


def _tool_inspect_legacy_capacity_runs(
    ctx: AgentToolContext, params: InspectLegacyRunsInput
) -> InspectLegacyRunsOutput:
    _, granted_v1, _ = ctx.access(*STAFF)
    sel = Selection(run_id=params.run_id, facilities=params.facilities)
    refs = visible_runs(ctx.store, granted_v1, sel)
    period_metrics: dict[str, Any] | None = None
    target_run_id = params.run_id or (refs[0].run_id if refs else None)
    if target_run_id is not None:
        scoped = resolve_run(ctx.store, active_actor_from_ctx(ctx), Selection(run_id=target_run_id, facilities=params.facilities), granted_v1)
        rows = rows_for(ctx.store, scoped.ref)
        grp = group("period", scoped.ref.start, scoped.ref.end, rows, len(scoped.ref.facilities))
        period_metrics = grp.model_dump(mode="json")
    return InspectLegacyRunsOutput(
        references=tuple(r.model_dump(mode="json") for r in refs),
        period_metrics=period_metrics,
    )


def active_actor_from_ctx(ctx: AgentToolContext) -> User:
    user, _, _ = ctx.access(*ALL)
    return user


def _tool_propose_critical_care_snapshot(
    ctx: AgentToolContext, params: ProposeSnapshotInput
) -> ProposeSnapshotOutput:
    user, _, _ = ctx.access(*WRITE)
    with ctx.store.transaction() as db:
        analytics = build_critical_care_analytics(
            db,
            user=user,
            period_key=params.period_key,
            reference_period_key=params.reference_period_key,
        )
    open_cnt = int((analytics.get("reconciliation") or {}).get("open_count") or 0)
    if analytics.get("source_mode") == "empty":
        return ProposeSnapshotOutput(
            period_key=params.period_key,
            reference_period_key=params.reference_period_key,
            ready_to_seal=False,
            open_reconciliation_count=open_cnt,
            blocking_reason="empty_analytics_period",
            summary=None,
        )
    if open_cnt > 0:
        return ProposeSnapshotOutput(
            period_key=params.period_key,
            reference_period_key=params.reference_period_key,
            ready_to_seal=False,
            open_reconciliation_count=open_cnt,
            blocking_reason="open_reconciliation_issues",
            summary=analytics.get("summary"),
        )
    return ProposeSnapshotOutput(
        period_key=params.period_key,
        reference_period_key=params.reference_period_key,
        ready_to_seal=True,
        open_reconciliation_count=0,
        blocking_reason=None,
        summary=analytics.get("summary"),
    )


def _tool_retrieve_institutional_knowledge(
    ctx: AgentToolContext, params: RetrieveInstitutionalKnowledgeInput
) -> RetrieveInstitutionalKnowledgeOutput:
    user, _, _ = ctx.access(*ALL)
    with ctx.store.transaction() as db:
        if params.facility_id:
            require_facility_access(db, user, {params.facility_id})
        payload = retrieve_institutional_context(
            db,
            user=user,
            facility_id=params.facility_id,
            period_key=params.period_key,
            service_code=params.service_code,
        )
    return RetrieveInstitutionalKnowledgeOutput(**payload)


def _tool_inspect_cell_evidence(
    ctx: AgentToolContext, params: InspectCellEvidenceInput
) -> InspectCellEvidenceOutput:
    user, _, _ = ctx.access(*STAFF)
    with ctx.store.transaction() as db:
        payload = inspect_cell_evidence(
            db,
            user=user,
            period_key=params.period_key,
            facility_id=params.facility_id,
            care_type=params.care_type,
            specialty_code=params.specialty_code,
            metric_key=params.metric_key,
            limit=params.limit,
        )
    return InspectCellEvidenceOutput(**payload)


def _tool_diagnose_discrepancies(
    ctx: AgentToolContext, params: DiagnoseDiscrepanciesInput
) -> DiagnoseDiscrepanciesOutput:
    user, _, _ = ctx.access(*STAFF)
    with ctx.store.transaction() as db:
        if params.facility_id:
            require_facility_access(db, user, {params.facility_id})
        payload = diagnose_reconciliation_discrepancies(
            db,
            user=user,
            period_key=params.period_key,
            facility_id=params.facility_id,
            domain_code=params.domain_code,
        )
    return DiagnoseDiscrepanciesOutput(**payload)


def _tool_propose_discrepancy_resolution(
    ctx: AgentToolContext, params: ProposeDiscrepancyResolutionInput
) -> ProposeDiscrepancyResolutionOutput:
    user, _, _ = ctx.access(*WRITE)
    with ctx.store.transaction() as db:
        row = db.execute(
            "SELECT period_key, facility_id, metric_key, value_a, value_b, policy_recommended_source, status "
            "FROM reconciliation_issues WHERE id = ?",
            (params.issue_id,),
        ).fetchone()
    if not row:
        raise AccessError(404, "reconciliation_issue_not_found", "Reconciliation issue not found.")
    period_key, fid, metric_key, val_a, val_b, rec_src, status = row
    if fid:
        with ctx.store.transaction() as db:
            require_facility_access(db, user, {fid})
    if status in {"RESOLVED", "SUPERSEDED"}:
        return ProposeDiscrepancyResolutionOutput(
            issue_id=params.issue_id,
            period_key=period_key,
            facility_id=fid,
            metric_key=metric_key,
            action=params.action,
            proposed_value=None,
            reason=params.reason,
            ready_to_apply=False,
            blocking_reason=f"issue_already_{status.lower()}",
        )
    prop_val = None
    if params.action == "select_a" or (params.action == "approve" and rec_src == "source_a"):
        prop_val = val_a
    elif params.action == "select_b" or (params.action == "approve" and rec_src == "source_b"):
        prop_val = val_b
    return ProposeDiscrepancyResolutionOutput(
        issue_id=params.issue_id,
        period_key=period_key,
        facility_id=fid,
        metric_key=metric_key,
        action=params.action,
        proposed_value=prop_val,
        reason=params.reason,
        ready_to_apply=True,
    )


AGENT_TOOLS: MappingProxyType[str, AgentToolSpec] = MappingProxyType({
    spec.name: spec
    for spec in (
        AgentToolSpec(
            name="list_authorized_facilities",
            version="2.0.0",
            description_ar="استرجاع المنشآت ومجموعات التقارير المصرح بها للمستخدم مع دعم البحث بالاسم العربي أو الإنجليزي.",
            description_en="List authorized facilities and reporting groups with Arabic/English query filtering.",
            input_model=ListFacilitiesInput,
            output_model=ListFacilitiesOutput,
            roles=ALL,
            access="read",
            timeout_seconds=2.0,
            idempotent=True,
            handler=_tool_list_authorized_facilities,
        ),
        AgentToolSpec(
            name="list_reporting_periods",
            version="2.0.0",
            description_ar="استعراض الفترات الشهرية المتاحة في السجل المؤسسي.",
            description_en="List registered monthly reporting periods.",
            input_model=ListPeriodsInput,
            output_model=ListPeriodsOutput,
            roles=ALL,
            access="read",
            timeout_seconds=2.0,
            idempotent=True,
            handler=_tool_list_reporting_periods,
        ),
        AgentToolSpec(
            name="discover_permitted_sources",
            version="2.0.0",
            description_ar="اكتشاف المستندات المصدرية المسجلة ودفعات الاستيراد ومزودي المصادر المصرح بهم.",
            description_en="Discover registered source documents, import batches, and source providers.",
            input_model=DiscoverSourcesInput,
            output_model=DiscoverSourcesOutput,
            roles=STAFF,
            access="read",
            timeout_seconds=3.0,
            idempotent=True,
            handler=_tool_discover_permitted_sources,
        ),
        AgentToolSpec(
            name="inspect_reconciliation_status",
            version="2.0.0",
            description_ar="فحص حالة المطابقة REC-CC-01 والتعارضات المفتوحة والمحلولة بين المصادر.",
            description_en="Inspect REC-CC-01 reconciliation status, open conflicts, and cell provenance.",
            input_model=InspectReconciliationInput,
            output_model=InspectReconciliationOutput,
            roles=STAFF,
            access="read",
            timeout_seconds=3.0,
            idempotent=True,
            handler=_tool_inspect_reconciliation_status,
        ),
        AgentToolSpec(
            name="compute_critical_care_kpis",
            version="2.0.0",
            description_ar="تشغيل محرك مؤشرات الرعاية المركزة والمتوسطة الحتمي (١٣ مؤشراً تجريبياً) مع مقارنة الفترة المرجعية.",
            description_en="Run deterministic Critical & Intermediate Care KPI engine with provenance and historical comparison.",
            input_model=ComputeCriticalCareKpisInput,
            output_model=ComputeCriticalCareKpisOutput,
            roles=ALL,
            access="read",
            timeout_seconds=4.0,
            idempotent=True,
            handler=_tool_compute_critical_care_kpis,
        ),
        AgentToolSpec(
            name="evaluate_policy_comparison",
            version="2.0.0",
            description_ar="تقييم سياسات المقارنة المؤرخة وقواعد التقريب ROUND_HALF_UP وعتبة التغير الجوهري وبوابة التعارضات C01-C24.",
            description_en="Evaluate effective-date comparison policy, ROUND_HALF_UP C19 delta, C01 threshold, and C01-C24 gate.",
            input_model=EvaluatePolicyComparisonInput,
            output_model=EvaluatePolicyComparisonOutput,
            roles=ALL,
            access="read",
            timeout_seconds=2.0,
            idempotent=True,
            handler=_tool_evaluate_policy_comparison,
        ),
        AgentToolSpec(
            name="inspect_critical_care_snapshots",
            version="2.0.0",
            description_ar="قراءة اللقطات الحسابية والملاحظات الرسمية المصنفة وفق ADR-028.",
            description_en="Inspect Critical Care calculation snapshots and official 4-category observations.",
            input_model=InspectSnapshotsInput,
            output_model=InspectSnapshotsOutput,
            roles=ALL,
            access="read",
            timeout_seconds=2.0,
            idempotent=True,
            handler=_tool_inspect_critical_care_snapshots,
        ),
        AgentToolSpec(
            name="inspect_legacy_capacity_runs",
            version="2.0.0",
            description_ar="فحص تشغيلات السعة الاصطناعية المحفوظة (/v1) ضمن صلاحيات المنشآت.",
            description_en="Inspect authorized v1 synthetic capacity runs.",
            input_model=InspectLegacyRunsInput,
            output_model=InspectLegacyRunsOutput,
            roles=STAFF,
            access="read",
            timeout_seconds=3.0,
            idempotent=True,
            handler=_tool_inspect_legacy_capacity_runs,
        ),
        AgentToolSpec(
            name="propose_critical_care_snapshot",
            version="2.0.0",
            description_ar="تجهيز مقترح تجميد اللقطة الحسابية مع اشتراط التأكيد البشري الصريح وعدم وجود تعارضات مفتوحة.",
            description_en="Prepare a confirmation-gated calculation snapshot proposal after checking conflict readiness.",
            input_model=ProposeSnapshotInput,
            output_model=ProposeSnapshotOutput,
            roles=WRITE,
            access="write_requires_confirmation",
            timeout_seconds=3.0,
            idempotent=False,
            handler=_tool_propose_critical_care_snapshot,
        ),
        AgentToolSpec(
            name="retrieve_institutional_knowledge",
            version="2.0.0",
            description_ar="استرجاع الأولويات المؤسسية P1-P11، تصنيفات المدخلات، قابلية تطبيق الخدمة (T16)، والأحداث التشغيلية والتصحيحات التاريخية.",
            description_en="Retrieve P1-P11 priorities, operational input categories, T16 service applicability, documented context events, and historical corrections.",
            input_model=RetrieveInstitutionalKnowledgeInput,
            output_model=RetrieveInstitutionalKnowledgeOutput,
            roles=ALL,
            access="read",
            timeout_seconds=3.0,
            idempotent=True,
            handler=_tool_retrieve_institutional_knowledge,
        ),
        AgentToolSpec(
            name="inspect_cell_evidence",
            version="2.0.0",
            description_ar="استرجاع أدلة الخلايا المصدرية الدقيقة (المستند، الورقة، الصف/العمود، المرجع الخلوي، النص الخام).",
            description_en="Inspect exact cell-level source lineage (document, worksheet, row/col, cell_ref, raw text).",
            input_model=InspectCellEvidenceInput,
            output_model=InspectCellEvidenceOutput,
            roles=STAFF,
            access="read",
            timeout_seconds=3.0,
            idempotent=True,
            handler=_tool_inspect_cell_evidence,
        ),
        AgentToolSpec(
            name="diagnose_discrepancies",
            version="2.0.0",
            description_ar="تشخيص تعارضات REC-CC-01 بالأدلة الخلوية وسياسات أسبقية المصادر والتصحيحات التاريخية والأحداث الموثقة.",
            description_en="Diagnose REC-CC-01 discrepancies with competing cell values, policy precedence, history, and required analyst actions.",
            input_model=DiagnoseDiscrepanciesInput,
            output_model=DiagnoseDiscrepanciesOutput,
            roles=STAFF,
            access="read",
            timeout_seconds=4.0,
            idempotent=True,
            handler=_tool_diagnose_discrepancies,
        ),
        AgentToolSpec(
            name="propose_discrepancy_resolution",
            version="2.0.0",
            description_ar="إعداد مقترح معالجة تعارض مصدري غير متلف للبيانات الخام مع اشتراط تأكيد المحلل.",
            description_en="Prepare a confirmation-gated non-destructive REC-CC-01 resolution proposal.",
            input_model=ProposeDiscrepancyResolutionInput,
            output_model=ProposeDiscrepancyResolutionOutput,
            roles=WRITE,
            access="write_requires_confirmation",
            timeout_seconds=3.0,
            idempotent=False,
            handler=_tool_propose_discrepancy_resolution,
        ),
    )
})


def execute_agent_tool(
    ctx: AgentToolContext,
    tool_name: str,
    raw_arguments: dict[str, Any],
    *,
    allow_confirmation_proposal: bool = False,
) -> tuple[Contract, dict[str, Any], str]:
    """Validate, authorize, execute, and digest-sign a closed-registry agent tool invocation."""
    tool = AGENT_TOOLS.get(tool_name)
    if tool is None:
        raise AccessError(403, "tool_denied", f"Tool '{tool_name}' is not in the closed agent registry.")
    if tool.access == "write_requires_confirmation" and not allow_confirmation_proposal:
        raise AccessError(403, "confirmation_required", "Write-capable tools require explicit human confirmation.")
    ctx.access(*tool.roles)
    try:
        validated_in = tool.input_model.model_validate(raw_arguments or {})
    except ValidationError as exc:
        raise AccessError(422, "invalid_tool_arguments", f"Invalid arguments for tool '{tool_name}'.") from exc
    started = perf_counter()
    raw_out = tool.handler(ctx, validated_in)
    ctx.checkpoint()
    if perf_counter() - started >= tool.timeout_seconds:
        raise AccessError(408, "tool_timeout", f"Tool '{tool_name}' exceeded its execution timeout.")
    try:
        validated_out = tool.output_model.model_validate(raw_out.model_dump())
    except ValidationError as exc:
        raise AccessError(409, "tool_output_invalid", f"Tool '{tool_name}' failed output schema verification.") from exc
    digest = sha256(validated_out.model_dump_json().encode("utf-8")).hexdigest()
    return validated_out, validated_in.model_dump(mode="json"), digest
