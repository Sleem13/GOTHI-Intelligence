"""Verify structural, numerical, and provenance claims independently of composition."""

import re
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from typing import Any

from .agent_contracts import AgentFinding, Fact, Reference, Selection, VerificationReport
from .agent_scope import visible_report
from .agent_tools import SUMMARY_LIMIT, ToolContext, alerts_tool, rows_for, visible_reports, visible_runs
from .alerts import load_policy
from .contracts import QualityIssue, RowEvidence, UnitDayGap
from .identity import ALL, AccessError
from .kpis import registry
from .reporting import Group
from .terminology import find_deprecated_user_facing_terms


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


# ---------------------------------------------------------------------------
# Phase 1A Independent Verification & Numeric Hallucination Guard
# ---------------------------------------------------------------------------

_AR_DIGIT_TRANS = str.maketrans("٠١٢٣٤٥٦٧٨٩٫٬٪", "0123456789.,%")
_IDENT_TOKEN_RE = re.compile(
    r"\b(?:20\d{2}-(?:0[1-9]|1[0-2])(?:-\d{2})?|C(?:0[1-9]|1\d|2[0-4])|REC-[A-Z0-9-]+|"
    r"ADR-\d{3}|DOC-\d{2}|POL-[A-Z0-9-]+|v\d+(?:\.\d+)*)\b",
    re.IGNORECASE,
)
_NUMBER_RE = re.compile(r"(?<![A-Za-z0-9_])-?\d+(?:\.\d+)?(?=\s*%|\b)")


def _normalize_digits(text: str) -> str:
    return text.translate(_AR_DIGIT_TRANS)


def _canonical_number_forms(val: Decimal) -> set[str]:
    forms: set[str] = set()
    for target in (val, abs(val)):
        norm = target.normalize()
        forms.add(format(target, "f"))
        forms.add(format(norm, "f"))
        q2 = target.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        forms.add(format(q2, "f"))
        if q2 == q2.to_integral_value():
            forms.add(str(int(q2)))
        q1 = target.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)
        forms.add(format(q1, "f"))
    # Strip trailing zeros after decimal point for matching e.g. 75.0 vs 75.00 vs 75
    expanded: set[str] = set(forms)
    for item in forms:
        if "." in item:
            stripped = item.rstrip("0").rstrip(".")
            expanded.add(stripped or "0")
    return expanded


def _collect_authoritative_numbers(obj: Any, sink: set[str]) -> None:
    if isinstance(obj, bool) or obj is None:
        return
    if isinstance(obj, (int, float, Decimal)):
        try:
            sink.update(_canonical_number_forms(Decimal(str(obj))))
        except InvalidOperation:
            pass
        return
    if isinstance(obj, str):
        # Extract numeric values embedded inside deterministic strings (like period keys / policy values)
        cleaned = _IDENT_TOKEN_RE.sub(" ", _normalize_digits(obj))
        for m in _NUMBER_RE.finditer(cleaned):
            try:
                sink.update(_canonical_number_forms(Decimal(m.group(0))))
            except InvalidOperation:
                pass
        return
    if isinstance(obj, dict):
        for v in obj.values():
            _collect_authoritative_numbers(v, sink)
        return
    if isinstance(obj, (list, tuple)):
        for item in obj:
            _collect_authoritative_numbers(item, sink)


def verify_agent_task_result(
    *,
    working_memory: dict[str, Any],
    narrative_ar: str,
    narrative_en: str,
    findings: tuple[AgentFinding, ...],
    policy_notices_ar: tuple[str, ...] = (),
    policy_notices_en: tuple[str, ...] = (),
    legacy_profile_approved: bool = False,
) -> VerificationReport:
    """Independently verify numeric grounding, terminology, disclaimers, and provenance."""
    authorized_nums: set[str] = {"100", "100.0", "100.00"}  # Standard percentage scale / >100% rule marker
    _collect_authoritative_numbers(working_memory, authorized_nums)
    _collect_authoritative_numbers(list(policy_notices_ar), authorized_nums)
    _collect_authoritative_numbers(list(policy_notices_en), authorized_nums)

    texts_to_check: list[str] = [narrative_ar, narrative_en]
    missing_provenance: list[str] = []
    for idx, f in enumerate(findings):
        texts_to_check.extend([f.title_ar, f.title_en, f.narrative_ar, f.narrative_en])
        if not f.provenance:
            missing_provenance.append(f"finding[{idx}]:{f.title_en}")

    ungrounded: list[str] = []
    checked_count = 0
    for block in texts_to_check:
        norm_block = _IDENT_TOKEN_RE.sub(" ", _normalize_digits(block))
        for match in _NUMBER_RE.finditer(norm_block):
            raw_num = match.group(0)
            checked_count += 1
            try:
                forms = _canonical_number_forms(Decimal(raw_num))
            except InvalidOperation:
                ungrounded.append(raw_num)
                continue
            if not (forms & authorized_nums):
                ungrounded.append(raw_num)

    deprecated: list[str] = []
    if not legacy_profile_approved:
        for block in texts_to_check:
            deprecated.extend(find_deprecated_user_facing_terms(block))

    missing_disclaimers: list[str] = []
    kpi_data = working_memory.get("critical_care_kpis") or {}
    summary = kpi_data.get("summary") or {}
    if summary.get("mortality_rate_pct") is not None or (summary.get("deaths") or 0) > 0:
        has_ar = "ضابط سياق إكلينيكي" in narrative_ar
        has_en = "Clinical context guardrail" in narrative_en or "clinical review" in narrative_en.lower()
        if not (has_ar and has_en):
            missing_disclaimers.append("clinical_context_mortality_disclaimer")

    notes: list[str] = []
    if ungrounded:
        notes.append("Detected ungrounded numeric claims not present in verified tool outputs.")
    if deprecated:
        notes.append("Detected deprecated user-facing terminology prohibited by ADR-028.")
    if missing_disclaimers:
        notes.append("Missing mandatory clinical-context mortality disclaimer.")
    if missing_provenance:
        notes.append("One or more findings lack structured source provenance.")

    status = "rejected" if (ungrounded or deprecated or missing_disclaimers or missing_provenance) else "verified"
    return VerificationReport(
        status=status,
        numeric_checked_count=checked_count,
        ungrounded_numbers=tuple(dict.fromkeys(ungrounded)),
        deprecated_terms=tuple(dict.fromkeys(deprecated)),
        missing_disclaimers=tuple(missing_disclaimers),
        missing_provenance_findings=tuple(missing_provenance),
        notes=tuple(notes),
    )
