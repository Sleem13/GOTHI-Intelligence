"""Verify structural, numerical, and provenance claims independently of composition."""

import re
from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from typing import Any

from .agent_contracts import (
    AgentFinding,
    Fact,
    Reference,
    Selection,
    StructuredAnalyticalFinding,
    VerificationReport,
    VerifiedClaim,
)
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
    r"ADR-\d{3}|DOC-\d{2}|POL-[A-Z0-9-]+|SNAP-[A-Z0-9-]+|SRC-[A-Z0-9-]+|v\d+(?:\.\d+)*)\b",
    re.IGNORECASE,
)
_NUMBER_RE = re.compile(r"(?<![A-Za-z0-9_])-?\d+(?:\.\d+)?(?=\s*%|\b)")
_UUID_RE = re.compile(r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b", re.IGNORECASE)
_EVIDENCE_CODE_RE = re.compile(r"\b(?:SNAP|SRC|DOC|POL|REC)-[A-Z0-9-]+\b", re.IGNORECASE)
_PERIOD_IN_TEXT_RE = re.compile(r"\b(20\d{2})-(0[1-9]|1[0-2])\b")
_CLAUSE_SPLIT_RE = re.compile(r"[.؛;!\n،,]+|(?:\s+and\s+|\s+while\s+|\s+و(?=سج|بلغ|نسب|معدل|متوسط))", re.IGNORECASE)

_METRIC_EXPECTED_UNITS: dict[str, set[str]] = {
    "CC_OCCUPANCY_PCT": {"percent"},
    "CC_MORTALITY_RATE_PCT": {"percent"},
    "CC_ADMISSIONS_COVERAGE_SHARE": {"percent"},
    "CC_PCT_CHANGE": {"percent"},
    "CC_ALOS_DAYS": {"days"},
    "CC_BED_TURNOVER": {"patients_per_bed"},
    "CC_ACTIVE_BEDS": {"beds", "count"},
    "CC_INACTIVE_BEDS": {"beds", "count"},
    "CC_ADMISSIONS_TOTAL": {"cases", "count"},
    "CC_DISCHARGES_ALIVE": {"cases", "count"},
    "CC_DEATHS": {"cases", "count"},
    "CC_DISCHARGES_TOTAL": {"cases", "count"},
    "CC_AVAILABLE_BED_DAYS": {"bed_days", "count"},
    "CC_TREATMENT_DAYS": {"bed_days", "count"},
}

_CAUSAL_CLAIM_RE = re.compile(
    r"\b(?:due to|caused by|because of|driven by|attributed to|resulted from|as a result of)\b"
    r"|بسبب\s+(?:نقص|زيادة|ارتفاع|انخفاض|عجز|سوء|ضعف|تراجع)"
    r"|نتيجة\s+(?:لـ?|نقص|عجز|ضعف)|يعود\s+(?:إلى|الى)\s+(?:نقص|عجز)"
    r"|ناجم\s+عن",
    re.IGNORECASE,
)
_SYSTEM_EXPLANATION_ALLOW_RE = re.compile(
    r"open\s+REC-CC-01|unavailable\s+period|تعارضات\s+REC-CC-01|عدم\s+توفر\s+الفترة",
    re.IGNORECASE,
)


@dataclass
class AuthoritativeEvidenceLedger:
    """Authoritative ground-truth index built strictly from verified tool working_memory."""

    bindings: dict[tuple[str, str, str, str], dict[str, Any]] = field(default_factory=dict)
    occupancy_values: set[str] = field(default_factory=set)
    mortality_values: set[str] = field(default_factory=set)
    alos_values: set[str] = field(default_factory=set)
    turnover_values: set[str] = field(default_factory=set)
    by_facility: dict[str, set[str]] = field(default_factory=dict)
    facility_aliases: dict[str, str] = field(default_factory=dict)
    by_period: dict[str, set[str]] = field(default_factory=dict)
    active_period: str | None = None
    reference_period: str | None = None
    expected_direction: str | None = None
    allowed_ids: set[str] = field(default_factory=set)
    policy_versions: set[str] = field(default_factory=lambda: {"v1.0-provisional"})


def _norm_val_forms(val: Any) -> set[str]:
    if val is None or isinstance(val, bool):
        return set()
    try:
        return _canonical_number_forms(Decimal(str(val)))
    except InvalidOperation:
        return set()


def build_authoritative_evidence_ledger(working_memory: dict[str, Any]) -> AuthoritativeEvidenceLedger:
    ledger = AuthoritativeEvidenceLedger()

    for fac in working_memory.get("facilities") or ():
        fcode = fac.get("facility_code")
        fid = fac.get("id")
        if fcode:
            ledger.by_facility.setdefault(fcode, set())
            ledger.facility_aliases[fcode.casefold()] = fcode
            if fid:
                ledger.facility_aliases[fid.casefold()] = fcode
                ledger.allowed_ids.add(str(fid))
            for key in ("name_ar", "name_en"):
                if fac.get(key):
                    ledger.facility_aliases[str(fac[key]).casefold()] = fcode

    sources = working_memory.get("sources") or {}
    for doc in sources.get("documents") or ():
        for k in ("source_document_id", "source_version_id", "facility_id"):
            if doc.get(k):
                ledger.allowed_ids.add(str(doc[k]))
        if doc.get("template_family") == "master_statistical_workbook":
            ledger.allowed_ids.add("DOC-01")
        if doc.get("template_family") == "critical_care_analysis":
            ledger.allowed_ids.add("DOC-05")

    recon = working_memory.get("reconciliation") or {}
    if recon:
        ledger.allowed_ids.add("REC-CC-01")
        for iss in recon.get("issues") or ():
            if iss.get("id"):
                ledger.allowed_ids.add(str(iss["id"]))
            if iss.get("rule_id"):
                ledger.allowed_ids.add(str(iss["rule_id"]).upper())

    snaps = working_memory.get("snapshots") or {}
    for s in snaps.get("snapshots") or ():
        if s.get("id"):
            ledger.allowed_ids.add(str(s["id"]))
    for o in snaps.get("observations") or ():
        if o.get("id"):
            ledger.allowed_ids.add(str(o["id"]))

    ik = working_memory.get("institutional_knowledge") or {}
    for ev in ik.get("operational_context_events") or ():
        if ev.get("id"):
            ledger.allowed_ids.add(str(ev["id"]))
        if ev.get("facility_id"):
            ledger.allowed_ids.add(str(ev["facility_id"]))
    for corr in ik.get("historical_corrections") or ():
        if corr.get("id"):
            ledger.allowed_ids.add(str(corr["id"]))

    cell_ev = working_memory.get("cell_evidence") or {}
    for ce in cell_ev.get("items") or ():
        for k in ("validated_observation_id", "source_document_id", "source_version_id"):
            if ce.get(k):
                ledger.allowed_ids.add(str(ce[k]))

    policy_cmp = working_memory.get("policy_comparison") or {}
    for p in policy_cmp.get("active_policies") or ():
        if p.get("policy_id"):
            ledger.allowed_ids.add(str(p["policy_id"]).upper())
        if p.get("version"):
            ledger.policy_versions.add(str(p["version"]))
    sig = policy_cmp.get("significant_change") or {}
    if sig.get("policy_id"):
        ledger.allowed_ids.add(str(sig["policy_id"]).upper())
    if sig.get("policy_version"):
        ledger.policy_versions.add(str(sig["policy_version"]))
    pct_res = policy_cmp.get("percentage_change") or {}
    if pct_res.get("delta_unrounded") is not None:
        try:
            d_val = Decimal(str(pct_res["delta_unrounded"]))
            ledger.expected_direction = "increase" if d_val > 0 else ("decrease" if d_val < 0 else "unchanged")
        except InvalidOperation:
            pass

    kpi = working_memory.get("critical_care_kpis") or {}
    active_p = kpi.get("active_period")
    ref_p = kpi.get("reference_period_key")
    ledger.active_period = active_p
    ledger.reference_period = ref_p
    for svid in kpi.get("source_version_ids") or ():
        ledger.allowed_ids.add(str(svid))
    if kpi.get("kpi_registry_version"):
        ledger.policy_versions.add(str(kpi["kpi_registry_version"]))

    if active_p:
        p_set = ledger.by_period.setdefault(active_p, set())

        def _register_summary(summary_dict: dict[str, Any] | None, *, facility_code: str, care_type: str, period: str) -> None:
            if not summary_dict:
                return
            mapping = (
                ("CC_OCCUPANCY_PCT", "weighted_occupancy_pct", "percent", ledger.occupancy_values),
                ("CC_MORTALITY_RATE_PCT", "mortality_rate_pct", "percent", ledger.mortality_values),
                ("CC_ALOS_DAYS", "alos_days", "days", ledger.alos_values),
                ("CC_BED_TURNOVER", "bed_turnover_rate", "patients_per_bed", ledger.turnover_values),
                ("CC_ACTIVE_BEDS", "active_beds", "beds", None),
                ("CC_INACTIVE_BEDS", "inactive_beds", "beds", None),
                ("CC_ADMISSIONS_TOTAL", "total_admissions", "cases", None),
                ("CC_DEATHS", "deaths", "cases", None),
                ("CC_DISCHARGES_TOTAL", "total_discharges", "cases", None),
                ("CC_AVAILABLE_BED_DAYS", "available_bed_days", "bed_days", None),
                ("CC_TREATMENT_DAYS", "treatment_days", "bed_days", None),
            )
            for metric_id, key, unit, bucket in mapping:
                val = summary_dict.get(key)
                if val is None:
                    continue
                forms = _norm_val_forms(val)
                if bucket is not None:
                    bucket.update(forms)
                ledger.by_period.setdefault(period, set()).update(forms)
                if facility_code != "NETWORK":
                    ledger.by_facility.setdefault(facility_code, set()).update(forms)
                ledger.bindings[(metric_id, facility_code, care_type, period)] = {
                    "value": str(val),
                    "forms": forms,
                    "unit": unit,
                }

        _register_summary(kpi.get("summary"), facility_code="NETWORK", care_type="all", period=active_p)
        _register_summary(kpi.get("intensive_summary"), facility_code="NETWORK", care_type="intensive", period=active_p)
        _register_summary(kpi.get("intermediate_summary"), facility_code="NETWORK", care_type="intermediate", period=active_p)

        for fc in kpi.get("facility_comparison") or ():
            fcode = fc.get("facility_code")
            if not fcode:
                continue
            _register_summary(fc, facility_code=fcode, care_type="all", period=active_p)
            if ref_p and fc.get("reference_occupancy_pct") is not None:
                rf = _norm_val_forms(fc["reference_occupancy_pct"])
                ledger.occupancy_values.update(rf)
                ledger.by_facility.setdefault(fcode, set()).update(rf)
                ledger.by_period.setdefault(ref_p, set()).update(rf)
                ledger.bindings[("CC_OCCUPANCY_PCT", fcode, "all", ref_p)] = {
                    "value": str(fc["reference_occupancy_pct"]),
                    "forms": rf,
                    "unit": "percent",
                }
            if ref_p and fc.get("reference_admissions") is not None:
                ra = _norm_val_forms(fc["reference_admissions"])
                ledger.by_facility.setdefault(fcode, set()).update(ra)
                ledger.by_period.setdefault(ref_p, set()).update(ra)

        for item in kpi.get("over_100_anomalies") or ():
            fcode = item.get("facility_code")
            val = item.get("occupancy_pct") if item.get("occupancy_pct") is not None else item.get("weighted_occupancy_pct")
            if fcode and val is not None:
                forms = _norm_val_forms(val)
                ledger.occupancy_values.update(forms)
                ledger.by_facility.setdefault(fcode, set()).update(forms)
                p_set.update(forms)
                ledger.bindings[("CC_OCCUPANCY_PCT", fcode, str(item.get("care_type") or "intensive"), active_p)] = {
                    "value": str(val),
                    "forms": forms,
                    "unit": "percent",
                }

        comp = kpi.get("comparison") or {}
        if ref_p and comp.get("reference_summary"):
            _register_summary(comp["reference_summary"], facility_code="NETWORK", care_type="all", period=ref_p)
        if ledger.expected_direction is None and comp.get("occupancy_delta_pp") is not None:
            try:
                d_occ = Decimal(str(comp["occupancy_delta_pp"]))
                ledger.expected_direction = "increase" if d_occ > 0 else ("decrease" if d_occ < 0 else "unchanged")
            except InvalidOperation:
                pass

    return ledger


def _verify_structured_claims(
    claims: tuple[VerifiedClaim, ...],
    ledger: AuthoritativeEvidenceLedger,
    semantic_mismatches: list[str],
    fabricated_ids: list[str],
) -> int:
    for claim in claims:
        # 1. Unit consistency
        expected_units = _METRIC_EXPECTED_UNITS.get(claim.metric_id)
        if expected_units is not None and claim.unit not in expected_units:
            semantic_mismatches.append(f"unit_mismatch:{claim.claim_id}:{claim.metric_id}:{claim.unit}")

        # 2. Evidence / snapshot / policy IDs must not be fabricated
        for sid in claim.source_evidence_ids:
            if sid not in ledger.allowed_ids:
                fabricated_ids.append(sid)
        if claim.snapshot_id and claim.snapshot_id not in ledger.allowed_ids:
            fabricated_ids.append(claim.snapshot_id)
        if claim.policy_version and claim.policy_version not in ledger.policy_versions:
            fabricated_ids.append(claim.policy_version)

        # 3. Baseline & direction checks
        if claim.baseline_period_key and ledger.reference_period and claim.baseline_period_key != ledger.reference_period:
            semantic_mismatches.append(
                f"baseline_mismatch:{claim.claim_id}:{claim.baseline_period_key}!={ledger.reference_period}"
            )
        if claim.baseline_value is not None and claim.baseline_period_key:
            base_binding = ledger.bindings.get((claim.metric_id, claim.facility_code, claim.care_type, claim.baseline_period_key))
            if base_binding is None:
                base_candidates = [
                    v for (m, f, _c, p), v in ledger.bindings.items()
                    if m == claim.metric_id and f == claim.facility_code and p == claim.baseline_period_key
                ]
                base_forms = set().union(*(c["forms"] for c in base_candidates)) if base_candidates else set()
            else:
                base_forms = base_binding["forms"]
            if base_forms and not (_norm_val_forms(claim.baseline_value) & base_forms):
                semantic_mismatches.append(
                    f"baseline_value_mismatch:{claim.claim_id}:{claim.metric_id}@{claim.baseline_period_key}={claim.baseline_value}"
                )
        if claim.direction != "none" and claim.baseline_value is not None:
            try:
                cur_d = Decimal(claim.value)
                base_d = Decimal(claim.baseline_value)
                actual_dir = "increase" if cur_d > base_d else ("decrease" if cur_d < base_d else "unchanged")
                if claim.direction != actual_dir:
                    semantic_mismatches.append(
                        f"direction_mismatch:{claim.claim_id}:{claim.direction}!={actual_dir}"
                    )
            except InvalidOperation:
                semantic_mismatches.append(f"invalid_claim_value:{claim.claim_id}")

        # 4. Metric + Facility + Period + Value exact binding
        if claim.metric_id == "CC_PCT_CHANGE":
            continue
        binding = ledger.bindings.get((claim.metric_id, claim.facility_code, claim.care_type, claim.period_key))
        if binding is None:
            # Allow any care_type if claim is facility-level rollup under 'all'
            candidates = [
                v for (m, f, _c, p), v in ledger.bindings.items()
                if m == claim.metric_id and f == claim.facility_code and p == claim.period_key
            ]
            if not candidates:
                semantic_mismatches.append(
                    f"unbound_claim:{claim.claim_id}:{claim.metric_id}@{claim.facility_code}:{claim.period_key}"
                )
                continue
            valid_forms = set().union(*(c["forms"] for c in candidates))
        else:
            valid_forms = binding["forms"]

        if not (_norm_val_forms(claim.value) & valid_forms):
            semantic_mismatches.append(
                f"value_binding_mismatch:{claim.claim_id}:{claim.metric_id}@{claim.facility_code}:{claim.period_key}={claim.value}"
            )

    return len(claims)


def _check_narrative_semantics(
    *,
    texts: list[str],
    findings: tuple[AgentFinding, ...],
    ledger: AuthoritativeEvidenceLedger,
    semantic_mismatches: list[str],
    causal_violations: list[str],
    fabricated_ids: list[str],
) -> None:
    # Check fabricated evidence IDs in findings provenance and narrative text
    for f in findings:
        prov = f.provenance or {}
        for svid in prov.get("source_version_ids") or ():
            if str(svid) not in ledger.allowed_ids:
                fabricated_ids.append(str(svid))
        if prov.get("snapshot_id") and str(prov["snapshot_id"]) not in ledger.allowed_ids:
            fabricated_ids.append(str(prov["snapshot_id"]))
        if prov.get("reconciliation_issue_id") and str(prov["reconciliation_issue_id"]) not in ledger.allowed_ids:
            fabricated_ids.append(str(prov["reconciliation_issue_id"]))

    for block in texts:
        norm_block = _normalize_digits(block)
        # Skip clinical context disclaimer sentences from causal scan
        cleaned_for_causal = re.sub(
            r"ضابط سياق إكلينيكي:[^.]+(?:\.|$)|Clinical context guardrail:[^.]+(?:\.|$)",
            " ",
            norm_block,
            flags=re.IGNORECASE,
        )
        if _CAUSAL_CLAIM_RE.search(cleaned_for_causal) and not _SYSTEM_EXPLANATION_ALLOW_RE.search(cleaned_for_causal):
            causal_violations.append("unsupported_causal_explanation")

        for u in _UUID_RE.findall(norm_block):
            if u.lower() not in {aid.lower() for aid in ledger.allowed_ids}:
                fabricated_ids.append(u)
        for code in _EVIDENCE_CODE_RE.findall(norm_block):
            up = code.upper()
            if up not in {aid.upper() for aid in ledger.allowed_ids}:
                fabricated_ids.append(up)

        # Clause-level semantic checks
        for clause in _CLAUSE_SPLIT_RE.split(norm_block):
            c = clause.strip()
            if not c:
                continue
            c_lower = c.casefold()

            # A. Swapped occupancy vs mortality / ALOS / turnover percentages
            has_occ = any(k in c_lower for k in ("occupancy", "الإشغال", "اشغال"))
            has_mort = any(k in c_lower for k in ("mortality", "الوفيات", "وفيات"))
            has_alos = any(k in c_lower for k in ("alos", "مدة الإقامة", "مدة الاقامة"))
            has_turn = any(k in c_lower for k in ("turnover", "دوران السرير"))

            pct_nums = re.findall(r"(-?\d+(?:\.\d+)?)\s*%", c)
            if has_occ and not has_mort and ledger.occupancy_values and pct_nums:
                # Allow 100% when referencing >100% anomaly rule, or policy threshold values
                for pn in pct_nums:
                    if pn in {"100", "100.0", "100.00"}:
                        continue
                    forms = _norm_val_forms(pn)
                    if (forms & ledger.mortality_values) and not (forms & ledger.occupancy_values):
                        semantic_mismatches.append(f"swapped_metric_value:occupancy={pn}%")
            if has_mort and not has_occ and ledger.mortality_values and pct_nums:
                for pn in pct_nums:
                    forms = _norm_val_forms(pn)
                    if (forms & ledger.occupancy_values) and not (forms & ledger.mortality_values):
                        semantic_mismatches.append(f"swapped_metric_value:mortality={pn}%")
            if has_alos and not has_turn and ledger.alos_values:
                for num in re.findall(r"(?<![A-Za-z0-9_-])\d+\.\d+(?!\s*%)", c):
                    forms = _norm_val_forms(num)
                    if (forms & ledger.turnover_values) and not (forms & ledger.alos_values):
                        semantic_mismatches.append(f"swapped_metric_value:alos={num}")

            # B. Unit confusion: count-only metrics tagged with '%' or rate metrics tagged with 'beds'/'cases'
            if re.search(r"\b(?:active beds|inactive beds|admissions|deaths)\s+\d+(?:\.\d+)?\s*%|(?:الأسرة المفعلة|الاسره المفعله|حالات الدخول)\s+\d+(?:\.\d+)?\s*%", c_lower):
                semantic_mismatches.append("unit_confusion:count_labeled_as_percent")
            if re.search(r"\b(?:occupancy|mortality rate)\s+\d+(?:\.\d+)?\s*(?:beds|cases|patients)\b|(?:نسبة الإشغال|نسبه الاشغال|نسبة الوفيات)\s+\d+(?:\.\d+)?\s*(?:سرير|أسرة|حالة|حالات)", c_lower):
                semantic_mismatches.append("unit_confusion:rate_labeled_as_count")

            # C. Facility attribution check (when clause names exactly one facility)
            mentioned_facs = {
                fcode for alias, fcode in ledger.facility_aliases.items()
                if alias in c_lower
            }
            if len(mentioned_facs) == 1:
                target_fac = next(iter(mentioned_facs))
                fac_nums = ledger.by_facility.get(target_fac) or set()
                if fac_nums:
                    other_fac_nums = set().union(*(v for k, v in ledger.by_facility.items() if k != target_fac))
                    for pn in pct_nums:
                        if pn in {"100", "100.0", "100.00"}:
                            continue
                        forms = _norm_val_forms(pn)
                        if (forms & other_fac_nums) and not (forms & fac_nums):
                            semantic_mismatches.append(f"wrong_facility_attribution:{target_fac}:{pn}%")

            # D. Reporting month attribution check (when clause names a single period and a percentage)
            periods_in_clause = [f"{y}-{m}" for y, m in _PERIOD_IN_TEXT_RE.findall(c)]
            if len(periods_in_clause) == 1 and pct_nums and "تغير" not in c_lower and "change" not in c_lower:
                p_key = periods_in_clause[0]
                if p_key in ledger.by_period:
                    p_nums = ledger.by_period[p_key]
                    other_p_nums = set().union(*(v for k, v in ledger.by_period.items() if k != p_key))
                    for pn in pct_nums:
                        if pn in {"100", "100.0", "100.00"}:
                            continue
                        forms = _norm_val_forms(pn)
                        if (forms & other_p_nums) and not (forms & p_nums):
                            semantic_mismatches.append(f"wrong_period_attribution:{p_key}:{pn}%")

            # E. Baseline attribution check
            if ledger.reference_period:
                if re.search(r"\b(?:compared to|vs\.?|baseline|مقارنة بـ?|عن شهر)\s+(20\d{2}-\d{2})\b", c_lower):
                    for m in re.finditer(r"\b(?:compared to|vs\.?|baseline|مقارنة بـ?|عن شهر)\s+(20\d{2}-\d{2})\b", c_lower):
                        if m.group(1) != ledger.reference_period:
                            semantic_mismatches.append(f"incorrect_baseline_attribution:{m.group(1)}!={ledger.reference_period}")
                if re.search(r"\bh1\s*2026\b|النصف الأول 2026|النصف الاول 2026", c_lower) and "candidate" not in c_lower and "غير مفع" not in c_lower:
                    semantic_mismatches.append("incorrect_baseline_attribution:unratified_H1_2026")

            # F. Direction of change check
            if ledger.expected_direction in {"increase", "decrease"} and any(k in c_lower for k in ("تغير", "change", "مقارنة", "compared")):
                says_inc = any(k in c_lower for k in ("increased", "rose", "higher", "ارتفع", "ارتفاع", "زيادة", "زياده"))
                says_dec = any(k in c_lower for k in ("decreased", "declined", "dropped", "lower", "انخفض", "انخفاض", "تراجع"))
                if says_inc and not says_dec and ledger.expected_direction == "decrease":
                    semantic_mismatches.append("incorrect_direction_of_change:claimed_increase_actual_decrease")
                if says_dec and not says_inc and ledger.expected_direction == "increase":
                    semantic_mismatches.append("incorrect_direction_of_change:claimed_decrease_actual_increase")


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


def _verify_structured_findings(
    structured_findings: tuple[StructuredAnalyticalFinding, ...],
    ledger: AuthoritativeEvidenceLedger,
    working_memory: dict[str, Any],
    semantic_mismatches: list[str],
    causal_violations: list[str],
    fabricated_ids: list[str],
) -> None:
    """Validate structured Phase 1B findings against AuthoritativeEvidenceLedger & causal documentation."""
    ik = working_memory.get("institutional_knowledge") or {}
    documented_events = {
        str(ev["id"])
        for ev in (ik.get("operational_context_events") or ())
        if ev.get("id")
    }
    neg_pct_re = re.compile(r"(?:^|\s)-\d+(?:\.\d+)?\s*%")
    for sf in structured_findings:
        if sf.documented_cause_ar or sf.documented_cause_en:
            if not sf.documented_event_ids:
                causal_violations.append(f"undocumented_finding_cause:{sf.finding_id}")
            else:
                for eid in sf.documented_event_ids:
                    if eid not in documented_events:
                        fabricated_ids.append(eid)
        for sid in sf.source_evidence_ids:
            if sid not in ledger.allowed_ids:
                fabricated_ids.append(sid)
        if sf.verified_value is not None and sf.metric_id in _METRIC_EXPECTED_UNITS:
            if sf.unit not in _METRIC_EXPECTED_UNITS[sf.metric_id]:
                semantic_mismatches.append(f"finding_unit_mismatch:{sf.finding_id}:{sf.metric_id}:{sf.unit}")
            if sf.specialty_code is None:
                binding = ledger.bindings.get((sf.metric_id, sf.facility_code, sf.care_type, sf.reporting_period))
                if binding and not (_norm_val_forms(sf.verified_value) & binding["forms"]):
                    semantic_mismatches.append(f"finding_value_mismatch:{sf.finding_id}:{sf.metric_id}={sf.verified_value}")
            elif sf.facility_code != "NETWORK" and sf.facility_code in ledger.by_facility:
                if not (_norm_val_forms(sf.verified_value) & ledger.by_facility[sf.facility_code]):
                    semantic_mismatches.append(f"finding_value_mismatch:{sf.finding_id}:{sf.metric_id}={sf.verified_value}")
        if neg_pct_re.search(sf.narrative_ar):
            semantic_mismatches.append(f"negative_percent_sign_prohibited_ar:{sf.finding_id}")


def verify_agent_task_result(
    *,
    working_memory: dict[str, Any],
    narrative_ar: str,
    narrative_en: str,
    findings: tuple[AgentFinding, ...],
    claims: tuple[VerifiedClaim, ...] = (),
    structured_findings: tuple[StructuredAnalyticalFinding, ...] = (),
    policy_notices_ar: tuple[str, ...] = (),
    policy_notices_en: tuple[str, ...] = (),
    legacy_profile_approved: bool = False,
) -> VerificationReport:
    """Independently verify numeric grounding, semantic claim binding, terminology, disclaimers, and provenance."""
    authorized_nums: set[str] = {"100", "100.0", "100.00"}  # Standard percentage scale / >100% rule marker
    _collect_authoritative_numbers(working_memory, authorized_nums)
    _collect_authoritative_numbers(list(policy_notices_ar), authorized_nums)
    _collect_authoritative_numbers(list(policy_notices_en), authorized_nums)

    ledger = build_authoritative_evidence_ledger(working_memory)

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

    semantic_mismatches: list[str] = []
    causal_violations: list[str] = []
    fabricated_ids: list[str] = []
    claims_checked = _verify_structured_claims(claims, ledger, semantic_mismatches, fabricated_ids)
    if structured_findings:
        _verify_structured_findings(
            structured_findings,
            ledger,
            working_memory,
            semantic_mismatches,
            causal_violations,
            fabricated_ids,
        )
    _check_narrative_semantics(
        texts=texts_to_check,
        findings=findings,
        ledger=ledger,
        semantic_mismatches=semantic_mismatches,
        causal_violations=causal_violations,
        fabricated_ids=fabricated_ids,
    )
    if re.search(r"-\d+(?:\.\d+)?\s*%", _normalize_digits(narrative_ar)):
        semantic_mismatches.append("negative_percent_sign_prohibited_ar:narrative_ar")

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
    if semantic_mismatches:
        notes.append("Detected semantic claim mismatch (metric/facility/period/unit/baseline/direction).")
    if causal_violations:
        notes.append("Detected unsupported causal explanation prohibited without independent evidence.")
    if fabricated_ids:
        notes.append("Detected fabricated or unregistered evidence/snapshot/source identifiers.")
    if deprecated:
        notes.append("Detected deprecated user-facing terminology prohibited by ADR-028.")
    if missing_disclaimers:
        notes.append("Missing mandatory clinical-context mortality disclaimer.")
    if missing_provenance:
        notes.append("One or more findings lack structured source provenance.")

    rejected = bool(
        ungrounded
        or semantic_mismatches
        or causal_violations
        or fabricated_ids
        or deprecated
        or missing_disclaimers
        or missing_provenance
    )
    return VerificationReport(
        status="rejected" if rejected else "verified",
        verifier_version="2.2.0",
        numeric_checked_count=checked_count,
        claims_checked_count=claims_checked,
        ungrounded_numbers=tuple(dict.fromkeys(ungrounded)),
        semantic_mismatches=tuple(dict.fromkeys(semantic_mismatches)),
        causal_violations=tuple(dict.fromkeys(causal_violations)),
        fabricated_evidence_ids=tuple(dict.fromkeys(fabricated_ids)),
        deprecated_terms=tuple(dict.fromkeys(deprecated)),
        missing_disclaimers=tuple(missing_disclaimers),
        missing_provenance_findings=tuple(missing_provenance),
        notes=tuple(notes),
    )
