"""Phase 1B Institutional Medical Analytical Knowledge Engine.

Translates GOTHI institutional governance metadata (P1-P11 priorities, operational input
categories, ADR-028 Arabic classification standards, service applicability, documented
operational events, and reviewer correction history) into executable analytical context
and formal DrEssam-benchmarked Arabic institutional observations.

Strict boundaries:
- Zero restricted Knowledge Pack raw excerpts or real institutional records.
- Uses synthetic/sanitized policy codes and keeps unresolved C01-C24 conflicts explicit.
- Never fabricates causes or promotes individual analyst corrections into global policy.
"""

from __future__ import annotations

import json
import re
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any, Literal
from uuid import uuid4

from .agent_contracts import (
    AnalyticalClassification,
    DiscrepancyAssessment,
    OperationalInputCategory,
    StructuredAnalyticalFinding,
)
from .identity import AccessError, User
from .institutional_policies import (
    compute_pct_change,
    evaluate_significant_change,
)
from .institutional_registry import granted_facility_ids, require_facility_access
from .terminology import OBSERVATION_CATEGORIES

INSTITUTIONAL_PRIORITIES: tuple[dict[str, str], ...] = (
    {"id": "P1", "name_ar": "رفع مستوى الرعاية الصحية للمواطن (الطوارئ والرعاية الحرجة ومعدلات الوفيات)", "name_en": "Healthcare quality, emergency, critical care & mortality outcomes"},
    {"id": "P2", "name_ar": "التدريب والتعليم الطبي المستمر", "name_en": "Continuous medical training & education"},
    {"id": "P3", "name_ar": "استدامة وتطوير البحث العلمي", "name_en": "Clinical and institutional research sustainability"},
    {"id": "P4", "name_ar": "دعم التعاون الطبي (علاجي، تدريبي، بحثي)", "name_en": "Clinical, training & research collaboration"},
    {"id": "P5", "name_ar": "زيادة فعالية وإنتاجية العاملين والقوى البشرية", "name_en": "Workforce productivity and staffing capacity"},
    {"id": "P6", "name_ar": "تحسين الوضع المالي والاستغلال الأمثل للتمويل", "name_en": "Financial sustainability and coverage balance"},
    {"id": "P7", "name_ar": "الميكنة والرقمنة الشاملة وجودة البيانات", "name_en": "Digital transformation and data governance"},
    {"id": "P8", "name_ar": "الحوكمة في الإدارة والمراجعة المؤسسية", "name_en": "Institutional governance and reconciliation control"},
    {"id": "P9", "name_ar": "الحفاظ على البيئة الداخلية والخارجية للمنشآت", "name_en": "Hospital environment and infection/waste safety"},
    {"id": "P10", "name_ar": "المساهمة في ضبط النمو السكاني", "name_en": "Population & family health alignment"},
    {"id": "P11", "name_ar": "تطوير ورفع كفاءة المنشآت والأجهزة الطبية والسلامة", "name_en": "Facility infrastructure, equipment readiness & safety"},
)

OPERATIONAL_INPUT_CATEGORIES: dict[str, dict[str, str]] = {
    "human_resources": {
        "name_ar": "القوى البشرية",
        "name_en": "Human Resources / Staffing",
        "oversight_ar": "الموارد البشرية والتمريض والزمالة",
    },
    "infrastructure": {
        "name_ar": "البنية التحتية والأسرة",
        "name_en": "Infrastructure & Bed Capacity",
        "oversight_ar": "الإدارة الهندسية والتخطيط",
    },
    "equipment": {
        "name_ar": "الأجهزة الطبية والأعطال",
        "name_en": "Medical Equipment & Maintenance",
        "oversight_ar": "إدارة الأجهزة الطبية والأعطال والمشتريات",
    },
    "medications": {
        "name_ar": "الأدوية والصيدلة",
        "name_en": "Medications & Clinical Pharmacy",
        "oversight_ar": "الصيدلة الإكلينيكية والإمداد الدوائي",
    },
    "medical_supplies": {
        "name_ar": "المستلزمات الطبية",
        "name_en": "Medical Supplies",
        "oversight_ar": "غرفة المستلزمات والمشتريات",
    },
    "financing": {
        "name_ar": "مصادر التمويل والأوعية المالية",
        "name_en": "Financing & Coverage Buckets",
        "oversight_ar": "الشئون المالية والتعاقدات",
    },
    "data_governance": {
        "name_ar": "نظم المعلومات وجودة التسجيل الإحصائي",
        "name_en": "Information Systems & Statistical Quality",
        "oversight_ar": "مركز المعلومات والمكتب الفني",
    },
    "unknown": {
        "name_ar": "غير محدد — يتطلب استفساراً موثقاً",
        "name_en": "Unspecified — Requires Documented Inquiry",
        "oversight_ar": "المنشأة والمعنيون بالمراجعة",
    },
}

OFFICIAL_CONVENTIONS: dict[str, Any] = {
    "approved_headings_order": (
        ("important_urgent_observation", "الملاحظات الهامة والعاجلة", "Important & Urgent Observations"),
        ("chronic_observation", "الملاحظات المزمنة", "Chronic Observations"),
        ("important_non_urgent_observation", "الملاحظات الهامة وغير العاجلة", "Important Non-Urgent Observations"),
        ("positive_finding", "الإيجابيات", "Positive Findings"),
    ),
    "no_negative_percent_sign": True,
    "no_fabricated_causes": True,
    "separate_internal_discrepancy_register": True,
    "growth_after_repair_not_auto_achievement": True,
}

_SENSITIVE_JARGON_RE = re.compile(r"(?:Sheet\s*\d+|REC-CC-01)", re.IGNORECASE)


def _now_iso() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def check_service_applicability(
    db: Any,
    *,
    facility_id: str,
    service_code: str = "CRITICAL_CARE",
    specialty_code: str | None = None,
    period_key: str | None = None,
) -> dict[str, Any]:
    """Check T16 facility/specialty applicability from v8 & v5 governance tables."""
    as_of = f"{period_key}-01" if period_key else "2026-10-01"
    spec_candidates = [specialty_code, ""] if specialty_code else [""]
    for spec in spec_candidates:
        row = db.execute(
            """SELECT applicable_flag, rationale, effective_from
               FROM facility_service_applicability
               WHERE facility_id = ? AND service_code = ? AND specialty_code = ?
                 AND effective_from <= ?
                 AND (effective_to IS NULL OR effective_to >= ?)
               ORDER BY effective_from DESC LIMIT 1""",
            (facility_id, service_code, spec, as_of, as_of),
        ).fetchone()
        if row is not None:
            return {
                "facility_id": facility_id,
                "service_code": service_code,
                "specialty_code": spec or None,
                "applicable": bool(row[0]),
                "rationale": row[1],
                "source": "facility_service_applicability",
            }

    domain_code = "critical_care" if service_code.startswith("CRITICAL_CARE") else service_code.lower()
    dom_row = db.execute(
        """SELECT expected_flag, effective_from
           FROM facility_domain_participation
           WHERE facility_id = ? AND domain_code = ?
             AND effective_from <= ?
             AND (effective_to IS NULL OR effective_to >= ?)
           ORDER BY effective_from DESC LIMIT 1""",
        (facility_id, domain_code, as_of, as_of),
    ).fetchone()
    if dom_row is not None:
        return {
            "facility_id": facility_id,
            "service_code": service_code,
            "specialty_code": None,
            "applicable": bool(dom_row[0]),
            "rationale": "facility_domain_participation",
            "source": "facility_domain_participation",
        }

    return {
        "facility_id": facility_id,
        "service_code": service_code,
        "specialty_code": None,
        "applicable": True,
        "rationale": None,
        "source": "default_expected",
    }


def upsert_service_applicability(
    db: Any,
    *,
    facility_id: str,
    service_code: str,
    specialty_code: str,
    applicable_flag: bool,
    effective_from: str,
    effective_to: str | None,
    rationale: str,
    user: User,
) -> dict[str, Any]:
    require_facility_access(db, user, {facility_id})
    now = _now_iso()
    db.execute(
        """DELETE FROM facility_service_applicability
           WHERE facility_id = ? AND service_code = ? AND specialty_code = ? AND effective_from = ?""",
        (facility_id, service_code, specialty_code, effective_from),
    )
    db.execute(
        """INSERT INTO facility_service_applicability (
               facility_id, service_code, specialty_code, applicable_flag,
               effective_from, effective_to, rationale, created_at
           ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
        (facility_id, service_code, specialty_code, 1 if applicable_flag else 0, effective_from, effective_to, rationale.strip(), now),
    )
    domain_code = "critical_care" if service_code.startswith("CRITICAL_CARE") else service_code.lower()
    if not specialty_code:
        db.execute(
            "DELETE FROM facility_domain_participation WHERE facility_id = ? AND domain_code = ? AND effective_from = ?",
            (facility_id, domain_code, effective_from),
        )
        db.execute(
            "INSERT INTO facility_domain_participation (facility_id, domain_code, effective_from, effective_to, expected_flag) VALUES (?, ?, ?, ?, ?)",
            (facility_id, domain_code, effective_from, effective_to, 1 if applicable_flag else 0),
        )
    return check_service_applicability(db, facility_id=facility_id, service_code=service_code, specialty_code=specialty_code or None)


def list_service_applicability(db: Any, *, user: User, facility_id: str | None = None) -> list[dict[str, Any]]:
    allowed = None if user.role == "admin" else set(granted_facility_ids(db, user))
    if facility_id and allowed is not None and facility_id not in allowed:
        raise AccessError(403, "facility_scope_denied", "You do not have access to this facility.")
    clauses: list[str] = []
    params: list[Any] = []
    if facility_id:
        clauses.append("fsa.facility_id = ?")
        params.append(facility_id)
    elif allowed is not None:
        if not allowed:
            return []
        ph = ",".join("?" for _ in allowed)
        clauses.append(f"fsa.facility_id IN ({ph})")
        params.extend(sorted(allowed))
    where = (" WHERE " + " AND ".join(clauses)) if clauses else ""
    rows = db.execute(
        f"""SELECT fsa.facility_id, f.facility_code, fsa.service_code, fsa.specialty_code,
                   fsa.applicable_flag, fsa.effective_from, fsa.effective_to, fsa.rationale, fsa.created_at
            FROM facility_service_applicability AS fsa
            JOIN facilities AS f ON f.id = fsa.facility_id
            {where}
            ORDER BY f.facility_code ASC, fsa.effective_from DESC""",
        tuple(params),
    ).fetchall()
    return [
        {
            "facility_id": r[0], "facility_code": r[1], "service_code": r[2],
            "specialty_code": r[3] or None, "applicable": bool(r[4]),
            "effective_from": r[5], "effective_to": r[6], "rationale": r[7], "created_at": r[8],
        }
        for r in rows
    ]


def record_operational_context_event(
    db: Any,
    *,
    facility_id: str,
    period_key: str,
    service_code: str,
    specialty_code: str | None,
    event_type: str,
    input_category: str,
    priority_code: str,
    summary_ar: str,
    summary_en: str,
    documented_source_ref: str,
    effective_from: str,
    effective_to: str | None,
    verification_status: str,
    user: User,
) -> dict[str, Any]:
    require_facility_access(db, user, {facility_id})
    eid = f"EVT-{uuid4().hex[:10].upper()}"
    now = _now_iso()
    db.execute(
        """INSERT INTO operational_context_events (
               id, facility_id, period_key, service_code, specialty_code, event_type,
               input_category, priority_code, summary_ar, summary_en, documented_source_ref,
               effective_from, effective_to, verification_status, created_by, created_at
           ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            eid, facility_id, period_key, service_code, specialty_code, event_type,
            input_category, priority_code, summary_ar.strip(), summary_en.strip(),
            documented_source_ref.strip(), effective_from, effective_to,
            verification_status, user.id, now,
        ),
    )
    return {
        "id": eid,
        "facility_id": facility_id,
        "period_key": period_key,
        "service_code": service_code,
        "specialty_code": specialty_code,
        "event_type": event_type,
        "input_category": input_category,
        "priority_code": priority_code,
        "summary_ar": summary_ar.strip(),
        "summary_en": summary_en.strip(),
        "documented_source_ref": documented_source_ref.strip(),
        "effective_from": effective_from,
        "effective_to": effective_to,
        "verification_status": verification_status,
        "created_at": now,
    }


def list_operational_context_events(
    db: Any,
    *,
    user: User,
    facility_id: str | None = None,
    period_key: str | None = None,
    service_code: str = "CRITICAL_CARE",
) -> list[dict[str, Any]]:
    allowed = None if user.role == "admin" else set(granted_facility_ids(db, user))
    if facility_id and allowed is not None and facility_id not in allowed:
        raise AccessError(403, "facility_scope_denied", "You do not have access to this facility.")
    clauses = ["e.service_code = ?"]
    params: list[Any] = [service_code]
    if facility_id:
        clauses.append("e.facility_id = ?")
        params.append(facility_id)
    elif allowed is not None:
        if not allowed:
            return []
        ph = ",".join("?" for _ in allowed)
        clauses.append(f"e.facility_id IN ({ph})")
        params.extend(sorted(allowed))
    if period_key:
        clauses.append("(e.period_key = ? OR e.period_key < ?)")
        params.extend([period_key, period_key])
    where = " WHERE " + " AND ".join(clauses)
    rows = db.execute(
        f"""SELECT e.id, e.facility_id, f.facility_code, e.period_key, e.service_code, e.specialty_code,
                   e.event_type, e.input_category, e.priority_code, e.summary_ar, e.summary_en,
                   e.documented_source_ref, e.effective_from, e.effective_to, e.verification_status, e.created_at
            FROM operational_context_events AS e
            JOIN facilities AS f ON f.id = e.facility_id
            {where}
            ORDER BY e.period_key DESC, e.created_at DESC""",
        tuple(params),
    ).fetchall()
    return [
        {
            "id": r[0], "facility_id": r[1], "facility_code": r[2], "period_key": r[3],
            "service_code": r[4], "specialty_code": r[5], "event_type": r[6],
            "input_category": r[7], "priority_code": r[8], "summary_ar": r[9], "summary_en": r[10],
            "documented_source_ref": r[11], "effective_from": r[12], "effective_to": r[13],
            "verification_status": r[14], "created_at": r[15],
        }
        for r in rows
    ]


def retrieve_institutional_context(
    db: Any,
    *,
    user: User,
    facility_id: str | None = None,
    period_key: str | None = None,
    service_code: str = "CRITICAL_CARE",
) -> dict[str, Any]:
    """Retrieve scoped P1-P11 priorities, operational events, applicability (T16), and past corrections."""
    events = list_operational_context_events(
        db, user=user, facility_id=facility_id, period_key=period_key, service_code=service_code
    )
    applicability_rows = list_service_applicability(db, user=user, facility_id=facility_id)

    # Also check v5 facility_domain_participation flags across visible facilities
    allowed = None if user.role == "admin" else set(granted_facility_ids(db, user))
    fac_rows = db.execute("SELECT id, facility_code, name_ar, name_en FROM facilities WHERE status = 'active' ORDER BY facility_code").fetchall()
    non_applicable: list[dict[str, Any]] = []
    for fid, fcode, nar, nen in fac_rows:
        if allowed is not None and fid not in allowed:
            continue
        if facility_id and fid != facility_id:
            continue
        app_res = check_service_applicability(db, facility_id=fid, service_code=service_code, period_key=period_key)
        if not app_res["applicable"]:
            non_applicable.append({
                "facility_id": fid,
                "facility_code": fcode,
                "name_ar": nar,
                "name_en": nen,
                "service_code": service_code,
                "rationale": app_res["rationale"],
            })

    # Retrieve relevant historical analyst corrections for institutional experience accumulation
    corr_clauses = ["c.service_code = ?"]
    corr_params: list[Any] = [service_code]
    if facility_id:
        corr_clauses.append("(c.facility_id = ? OR c.facility_id IS NULL)")
        corr_params.append(facility_id)
    elif allowed is not None:
        if allowed:
            ph = ",".join("?" for _ in allowed)
            corr_clauses.append(f"(c.facility_id IN ({ph}) OR c.facility_id IS NULL)")
            corr_params.extend(sorted(allowed))
        else:
            corr_clauses.append("c.facility_id IS NULL")
    corr_rows = db.execute(
        f"""SELECT c.id, c.finding_id, c.facility_id, c.correction_type, c.correction_reason,
                   c.policy_reference, c.finding_version_no, c.created_at
            FROM analyst_corrections AS c
            WHERE {' AND '.join(corr_clauses)}
            ORDER BY c.created_at DESC LIMIT 20""",
        tuple(corr_params),
    ).fetchall()
    historical_corrections = [
        {
            "id": r[0], "finding_id": r[1], "facility_id": r[2], "correction_type": r[3],
            "correction_reason": r[4], "policy_reference": r[5], "finding_version_no": int(r[6]),
            "created_at": r[7],
        }
        for r in corr_rows
    ]

    return {
        "service_code": service_code,
        "period_key": period_key,
        "priorities": list(INSTITUTIONAL_PRIORITIES),
        "operational_input_categories": OPERATIONAL_INPUT_CATEGORIES,
        "terminology_standard": [
            {
                "code": term.code,
                "label_ar": term.label_ar,
                "label_en": term.label_en,
                "description_ar": term.description_ar,
                "description_en": term.description_en,
                "status_token": term.status_token,
            }
            for term in OBSERVATION_CATEGORIES
        ],
        "official_conventions": OFFICIAL_CONVENTIONS,
        "operational_context_events": events,
        "service_applicability": applicability_rows,
        "non_applicable_facilities": non_applicable,
        "historical_corrections": historical_corrections,
    }


def _pct_delta_unsigned(current_val: float | int | None, ref_val: float | int | None) -> tuple[str | None, str]:
    """Return unsigned absolute percentage change string plus strict direction ('increase'|'decrease'|'unchanged'|'none')."""
    if current_val is None or ref_val is None or ref_val == 0:
        return None, "none"
    pct = compute_pct_change(current_val, ref_val, round_baseline_before_pct_change=False)
    if pct.pct_change_from_unrounded_baseline is None:
        return None, "none"
    val = Decimal(pct.pct_change_from_unrounded_baseline)
    if val > 0:
        direction = "increase"
    elif val < 0:
        direction = "decrease"
    else:
        direction = "unchanged"
    return str(abs(val).quantize(Decimal("0.01"))), direction


def synthesize_structured_findings(
    *,
    working_memory: dict[str, Any],
    mode: Literal["synthetic", "official"] = "synthetic",
) -> tuple[tuple[StructuredAnalyticalFinding, ...], tuple[DiscrepancyAssessment, ...]]:
    """Build canonical Section 7 analytical findings and separated REC-CC-01 discrepancies."""
    kpi_data = working_memory.get("critical_care_kpis") or {}
    recon = working_memory.get("reconciliation") or {}
    diagnosis = working_memory.get("discrepancy_diagnosis") or {}
    knowledge = working_memory.get("institutional_knowledge") or {}
    cell_ev = working_memory.get("cell_evidence") or {}
    snaps = working_memory.get("snapshots") or {}

    active_period = kpi_data.get("active_period")
    if not active_period:
        return (), ()

    ref_period = kpi_data.get("reference_period_key")
    src_ids = tuple(str(x) for x in (kpi_data.get("source_version_ids") or ()))
    policy_ver = str(kpi_data.get("kpi_registry_version") or "v1.0-provisional")
    summary = kpi_data.get("summary") or {}
    icu = kpi_data.get("intensive_summary") or {}
    imcu = kpi_data.get("intermediate_summary") or {}
    comp = kpi_data.get("comparison") or {}
    ref_sum = comp.get("reference_summary") or {}

    events: list[dict[str, Any]] = list(knowledge.get("operational_context_events") or ())
    events_by_fac: dict[str, list[dict[str, Any]]] = {}
    for ev in events:
        if ev.get("facility_id"):
            events_by_fac.setdefault(str(ev["facility_id"]), []).append(ev)

    cells_by_fac: dict[str, list[dict[str, Any]]] = {}
    for item in cell_ev.get("items") or ():
        if item.get("facility_id"):
            cells_by_fac.setdefault(str(item["facility_id"]), []).append(item)

    prior_obs_counts: dict[str, int] = {}
    for obs in snaps.get("observations") or ():
        fcode = str(obs.get("facility_code") or "NETWORK")
        prior_obs_counts[fcode] = prior_obs_counts.get(fcode, 0) + 1

    structured: list[StructuredAnalyticalFinding] = []
    idx = 0

    def _next_id(prefix: str) -> str:
        nonlocal idx
        idx += 1
        return f"FND-{active_period}-{prefix}-{idx:02d}"

    # 1. Over-100% Occupancy Anomalies (T02) -> Important & Urgent Data Quality Anomaly
    for anom in kpi_data.get("over_100_anomalies") or ():
        fid = anom.get("facility_id")
        fcode = str(anom.get("facility_code") or "UNKNOWN")
        fname_ar = str(anom.get("name_ar") or fcode)
        fname_en = str(anom.get("name_en") or fcode)
        val = anom.get("occupancy_pct")
        if val is None:
            continue
        fac_events = [e for e in events_by_fac.get(str(fid), ()) if e.get("period_key") == active_period]
        doc_ev_ids = tuple(str(e["id"]) for e in fac_events if e.get("verification_status") in {"documented_verified", "facility_reported"})
        doc_cause_ar = "; ".join(str(e["summary_ar"]) for e in fac_events) if doc_ev_ids else None
        doc_cause_en = "; ".join(str(e["summary_en"]) for e in fac_events) if doc_ev_ids else None
        ev_ids = src_ids + doc_ev_ids
        cells = tuple(cells_by_fac.get(str(fid), ())[:3])
        spec_ar = str(anom.get("specialty_name_ar") or "الرعاية")
        ar_text = (
            f"تسجيل نسبة إشغال تتجاوز الطاقة الاستيعابية المعلنة في {fname_ar} ({spec_ar}) بنسبة {val}% "
            f"({anom.get('treatment_days')} يوم علاج من {anom.get('available_bed_days')} يوم متاح)."
        )
        en_text = (
            f"Over-100% occupancy anomaly in {fname_en} ({anom.get('specialty_name_en') or anom.get('specialty_code')}): "
            f"{val}% ({anom.get('treatment_days')} treatment days vs {anom.get('available_bed_days')} available bed-days)."
        )
        structured.append(
            StructuredAnalyticalFinding(
                finding_id=_next_id("ANOM"),
                facility_id=str(fid) if fid else None,
                facility_code=fcode,
                facility_name_ar=fname_ar,
                facility_name_en=fname_en,
                reporting_period=active_period,
                medical_service="CRITICAL_CARE",
                care_type=str(anom.get("care_type") or "intensive"),
                specialty_code=anom.get("specialty_code"),
                metric_id="CC_OCCUPANCY_PCT",
                verified_value=str(val),
                unit="percent",
                change_direction="none",
                finding_category="important_urgent_observation",
                analytical_classification="data_quality_anomaly",
                analytical_significance="critical",
                clinical_context="قد يعكس زيادة فعلية تتجاوز الأسرة المفعلة أو نقصاً في تحديث عدد الأسرة المفعلة بالبيان الشهري.",
                clinical_context_en="May reflect severe overcrowding beyond staffed beds or an outdated active-bed count.",
                operational_context=doc_cause_ar or "يتطلب مطابقة عدد الأسرة المفعلة وأيام العلاج مع بيان المنشأة دون تعديل تلقائي.",
                operational_context_en=doc_cause_en or "Requires verification of staffed bed count and treatment days with facility.",
                documented_cause_ar=doc_cause_ar,
                documented_cause_en=doc_cause_en,
                documented_event_ids=doc_ev_ids,
                institutional_priority="P1",
                relevant_operational_input="infrastructure" if doc_ev_ids else "data_governance",
                source_evidence_ids=ev_ids,
                cell_evidence=cells,
                policy_version=policy_ver,
                analyst_review_status="DRAFT",
                suggested_action_ar="التحقق الميداني من الأسرة المفعلة وأيام العلاج المسجلة مع إدارة المستشفى.",
                suggested_action_en="Verify active staffed beds and treatment days with facility administration.",
                uncertainty_or_abstention_reason=None if doc_ev_ids else "no_documented_facility_explanation_yet",
                narrative_ar=ar_text,
                narrative_en=en_text,
            )
        )

    # 2. Inactive Capacity / Zero-Denominator Units (T03)
    for inact in kpi_data.get("inactive_capacity_cells") or ():
        fid = inact.get("facility_id")
        fcode = str(inact.get("facility_code") or "UNKNOWN")
        fname_ar = str(inact.get("name_ar") or fcode)
        fname_en = str(inact.get("name_en") or fcode)
        fac_events = [e for e in events_by_fac.get(str(fid), ()) if e.get("event_type") in {"equipment_fault", "service_shutdown", "bed_renovation"}]
        doc_ev_ids = tuple(str(e["id"]) for e in fac_events)
        doc_cause_ar = "; ".join(str(e["summary_ar"]) for e in fac_events) if doc_ev_ids else None
        doc_cause_en = "; ".join(str(e["summary_en"]) for e in fac_events) if doc_ev_ids else None
        ev_type_is_equip = any(e.get("event_type") == "equipment_fault" for e in fac_events)
        is_chronic = prior_obs_counts.get(fcode, 0) > 0 or any(str(e.get("period_key") or "") < active_period for e in fac_events)
        category: Literal["important_urgent_observation", "chronic_observation", "important_non_urgent_observation", "positive_finding"] = (
            "chronic_observation" if is_chronic else ("important_urgent_observation" if ev_type_is_equip else "important_non_urgent_observation")
        )
        cls_code: AnalyticalClassification = "equipment_interruption" if ev_type_is_equip else ("chronic_recurring" if is_chronic else "capacity_constraint")
        inact_beds = inact.get("inactive_beds") or 0
        spec_ar = str(inact.get("specialty_name_ar") or inact.get("specialty_code") or "الوحدة")
        ar_text = (
            f"وجود {inact_beds} أسرة غير مفعلة وعدم تسجيل أسرة مفعلة بوحدة {spec_ar} في {fname_ar}، ما يتعذر معه احتساب نسبة الإشغال."
        )
        if doc_cause_ar:
            ar_text += f" ({doc_cause_ar})."
        en_text = (
            f"{fname_en} records {inact_beds} inactive beds and 0 active beds in {inact.get('specialty_code')}; occupancy is undefined."
        )
        structured.append(
            StructuredAnalyticalFinding(
                finding_id=_next_id("CAP"),
                facility_id=str(fid) if fid else None,
                facility_code=fcode,
                facility_name_ar=fname_ar,
                facility_name_en=fname_en,
                reporting_period=active_period,
                medical_service="CRITICAL_CARE",
                care_type=str(inact.get("care_type") or "intensive"),
                specialty_code=inact.get("specialty_code"),
                metric_id="CC_INACTIVE_BEDS",
                verified_value=str(inact_beds),
                unit="beds",
                change_direction="none",
                finding_category=category,
                analytical_classification=cls_code,
                analytical_significance="high" if ev_type_is_equip else "moderate",
                clinical_context="الطاقة السريرية غير المفعلة مستبعدة من مقام نسبة الإشغال وفق القاعدة المعتمدة.",
                clinical_context_en="Inactive capacity is excluded from the occupancy denominator.",
                operational_context=doc_cause_ar or "يتطلب متابعة تاريخ التوقف وخطة إعادة التفعيل مع الوحدة والإدارة الهندسية.",
                operational_context_en=doc_cause_en or "Requires shutdown date and reactivation schedule follow-up.",
                documented_cause_ar=doc_cause_ar,
                documented_cause_en=doc_cause_en,
                documented_event_ids=doc_ev_ids,
                institutional_priority="P11" if ev_type_is_equip else "P8",
                relevant_operational_input="equipment" if ev_type_is_equip else "infrastructure",
                source_evidence_ids=src_ids + doc_ev_ids,
                cell_evidence=tuple(cells_by_fac.get(str(fid), ())[:2]),
                policy_version=policy_ver,
                analyst_review_status="DRAFT",
                suggested_action_ar="مراجعة موقف إعادة تشغيل الأسرة أو تدوير التجهيزات مع الجهة المعنية.",
                suggested_action_en="Review bed activation timeline or equipment reassignment plan.",
                uncertainty_or_abstention_reason=None if doc_ev_ids else "shutdown_or_inactivation_reason_unconfirmed",
                narrative_ar=ar_text,
                narrative_en=en_text,
            )
        )

    # 3. Documented Operational Context Events (e.g., equipment faults or repairs without over-100 anomaly)
    covered_fac_events = {eid for f in structured for eid in f.documented_event_ids}
    for ev in events:
        if ev.get("id") in covered_fac_events or ev.get("period_key") != active_period:
            continue
        if ev.get("event_type") in {"equipment_fault", "service_shutdown", "staffing_change"}:
            fid = str(ev["facility_id"])
            fcode = str(ev.get("facility_code") or fid)
            ev_id = str(ev["id"])
            is_chronic = bool(ev.get("effective_from") and str(ev["effective_from"]) < f"{active_period}-01")
            cat: Literal["important_urgent_observation", "chronic_observation", "important_non_urgent_observation", "positive_finding"] = (
                "chronic_observation" if is_chronic else "important_urgent_observation"
            )
            cls_e: AnalyticalClassification = (
                "chronic_recurring" if is_chronic else ("equipment_interruption" if ev.get("event_type") in {"equipment_fault", "service_shutdown"} else "capacity_constraint")
            )
            structured.append(
                StructuredAnalyticalFinding(
                    finding_id=_next_id("EVT"),
                    facility_id=fid,
                    facility_code=fcode,
                    facility_name_ar=fcode,
                    facility_name_en=fcode,
                    reporting_period=active_period,
                    medical_service="CRITICAL_CARE",
                    specialty_code=ev.get("specialty_code"),
                    metric_id="CC_ACTIVE_BEDS",
                    verified_value=str(summary.get("active_beds") or 0),
                    unit="beds",
                    change_direction="none",
                    finding_category=cat,
                    analytical_classification=cls_e,
                    analytical_significance="high",
                    clinical_context="تأثير تشغيلي موثق يؤثر على إتاحة الخدمة.",
                    clinical_context_en="Documented operational interruption affecting service availability.",
                    operational_context=str(ev["summary_ar"]),
                    operational_context_en=str(ev["summary_en"]),
                    documented_cause_ar=str(ev["summary_ar"]),
                    documented_cause_en=str(ev["summary_en"]),
                    documented_event_ids=(ev_id,),
                    institutional_priority=str(ev.get("priority_code") or "P11"),
                    relevant_operational_input=str(ev.get("input_category") or "equipment"),  # type: ignore[arg-type]
                    source_evidence_ids=src_ids + (ev_id,),
                    policy_version=policy_ver,
                    analyst_review_status="DRAFT",
                    suggested_action_ar="متابعة الإجراء الهندسي أو التشغيلي الموثق حتى استئناف الطاقة الكاملة.",
                    suggested_action_en="Track documented remediation until full unit capacity resumes.",
                    narrative_ar=f"رصد حدث تشغيلي موثق في {fcode}: {ev['summary_ar']} (المرجع: {ev['documented_source_ref']}).",
                    narrative_en=f"Documented operational event at {fcode}: {ev['summary_en']} (ref: {ev['documented_source_ref']}).",
                )
            )

    # 4. Network Clinical Context — Crude Mortality Guardrail (T15 / BR-011)
    mort = summary.get("mortality_rate_pct")
    if mort is not None:
        ref_mort = ref_sum.get("mortality_rate_pct")
        pct_str, m_dir = _pct_delta_unsigned(mort, ref_mort)
        mort_ar = f"نسبة الوفيات الخام بوحدات الرعاية في {active_period}: {mort}%"
        if ref_mort is not None and ref_period:
            mort_ar += f" (مقارنة بنسبة {ref_mort}% في {ref_period})."
        else:
            mort_ar += "."
        mort_ar += " يتطلب التفسير مراجعة شدة الحالات والمزيج المرضي الإكلينيكي ولا يعبر بمفرده عن جودة الرعاية."
        mort_en = (
            f"Crude Critical Care mortality rate in {active_period}: {mort}%"
            + (f" vs {ref_mort}% in {ref_period}." if ref_mort is not None and ref_period else ".")
            + " Descriptive indicator requiring clinical case-mix evaluation; does not isolate care quality."
        )
        structured.append(
            StructuredAnalyticalFinding(
                finding_id=_next_id("MORT"),
                facility_code="NETWORK",
                facility_name_ar="إجمالي الشبكة التجريبية",
                facility_name_en="Synthetic Network",
                reporting_period=active_period,
                medical_service="CRITICAL_CARE",
                care_type="all",
                metric_id="CC_MORTALITY_RATE_PCT",
                verified_value=str(mort),
                unit="percent",
                comparison_baseline_period=ref_period if ref_mort is not None else None,
                comparison_baseline_value=str(ref_mort) if ref_mort is not None else None,
                change_direction=m_dir,
                change_magnitude_pct=pct_str,
                finding_category="important_non_urgent_observation" if float(mort) < 12.0 else "important_urgent_observation",
                analytical_classification="clinical_performance",
                analytical_significance="moderate" if float(mort) < 12.0 else "high",
                clinical_context="ضابط سياق إكلينيكي: معدل الوفيات الخام مؤشر وصفي يرتبط بطبيعة الحالات الحرجة والمزيج المرضي.",
                clinical_context_en="Clinical context guardrail: crude mortality depends on illness severity and case mix.",
                operational_context="يتكامل التقييم الإكلينيكي مع مراجعة نسب الإشغال ومتوسط مدة الإقامة.",
                operational_context_en="Interpret alongside occupancy pressure and average length of stay.",
                institutional_priority="P1",
                relevant_operational_input="human_resources",
                source_evidence_ids=src_ids,
                policy_version=policy_ver,
                analyst_review_status="DRAFT",
                suggested_action_ar="عرض المؤشر ضمن المراجعة الإكلينيكية لأقسام الحالات الحرجة مع تقييم شدة الحالات.",
                suggested_action_en="Include in clinical case-mix review without inferring causal quality failure.",
                uncertainty_or_abstention_reason="no_severity_adjusted_reference_range_C06",
                narrative_ar=mort_ar,
                narrative_en=mort_en,
            )
        )

    # 5. Facility-Level Occupancy Change Classification (BR-009, T10, T12, C01/C02)
    for fc in kpi_data.get("facility_comparison") or ():
        fid = str(fc.get("facility_id") or "")
        fcode = str(fc.get("facility_code") or fid)
        fname_ar = str(fc.get("name_ar") or fcode)
        fname_en = str(fc.get("name_en") or fcode)
        occ_now = fc.get("weighted_occupancy_pct")
        occ_ref = fc.get("reference_occupancy_pct")
        if occ_now is None:
            continue
        if occ_now > 100:
            # Already surfaced as an important_urgent_observation data quality anomaly above
            continue
        pct_str, o_dir = _pct_delta_unsigned(occ_now, occ_ref)
        fac_events = [e for e in events_by_fac.get(fid, ()) if e.get("period_key") == active_period]
        has_repair_rebound = any(e.get("event_type") in {"equipment_repair", "bed_activation"} for e in fac_events)
        doc_ev_ids = tuple(str(e["id"]) for e in fac_events)
        doc_cause_ar = "; ".join(str(e["summary_ar"]) for e in fac_events) if doc_ev_ids else None
        doc_cause_en = "; ".join(str(e["summary_en"]) for e in fac_events) if doc_ev_ids else None

        if occ_ref is not None and pct_str is not None:
            signed_pct = Decimal(pct_str) if o_dir == "increase" else (-Decimal(pct_str) if o_dir == "decrease" else Decimal("0"))
            sig_eval = evaluate_significant_change(signed_pct, baseline_value=occ_ref, official_active=(mode == "official"))
            if not sig_eval.meets_threshold:
                if float(occ_now) < 35.0:
                    f_cat = "chronic_observation"
                    f_cls: AnalyticalClassification = "chronic_recurring"
                    sig_lvl = "moderate"
                    ar_obs = f"انخفاض مستمر في إشغال الرعاية بـ {fname_ar} بنسبة إشغال {occ_now}% خلال شهر {active_period} (المقارنة {ref_period}: {occ_ref}%)."
                    en_obs = f"Persistently low Critical Care occupancy at {fname_en}: {occ_now}% in {active_period} ({ref_period}: {occ_ref}%)."
                else:
                    # Routine fluctuation — retained in structured findings for completeness, marked informational
                    f_cat = "important_non_urgent_observation"
                    f_cls = "routine_fluctuation"
                    sig_lvl = "informational"
                    ar_obs = f"تغير اعتيادي غير جوهري في إشغال الرعاية بـ {fname_ar} بنسبة إشغال {occ_now}% مقارنة بـ {occ_ref}% في {ref_period} (فارق {pct_str}%)."
                    en_obs = f"Routine fluctuation in Critical Care occupancy at {fname_en}: {occ_now}% vs {occ_ref}% in {ref_period} ({pct_str}% variation)."
            elif o_dir == "increase":
                if has_repair_rebound:
                    # BR-009: Growth after equipment repair / bed activation is NOT classified as potential achievement
                    f_cat = "important_non_urgent_observation"
                    f_cls = "activity_change"
                    sig_lvl = "moderate"
                    ar_obs = (
                        f"ارتفاع نسبة إشغال الرعاية في {fname_ar} خلال شهر {active_period} إلى {occ_now}% بنسبة تغير {pct_str}% "
                        f"مقارنة بـ {ref_period} ({occ_ref}%) تزامناً مع استعادة التشغيل الموثقة، ولا يُصنف الارتفاع كإنجاز تلقائي."
                    )
                    en_obs = (
                        f"Critical Care occupancy rose at {fname_en} in {active_period} to {occ_now}% ({pct_str}% increase vs {ref_period}: {occ_ref}%) "
                        f"following documented operational restoration; excluded from automatic achievement classification per BR-009."
                    )
                else:
                    f_cat = "positive_finding"
                    f_cls = "potential_achievement" if mode == "synthetic" else "unsupported_blocked"
                    sig_lvl = "high" if mode == "synthetic" else "blocked"
                    ar_obs = (
                        f"ارتفاع نسبة إشغال الرعاية في {fname_ar} خلال شهر {active_period} بنسبة إشغال {occ_now}% "
                        f"(زيادة بنسبة {pct_str}% مقارنة بـ {ref_period}: {occ_ref}%)."
                    )
                    en_obs = (
                        f"Critical Care occupancy increased at {fname_en} in {active_period} to {occ_now}% "
                        f"({pct_str}% increase vs {ref_period}: {occ_ref}%)."
                    )
            else:
                f_cat = "important_non_urgent_observation"
                f_cls = "activity_change"
                sig_lvl = "high"
                ar_obs = (
                    f"انخفاض نسبة إشغال الرعاية في {fname_ar} خلال شهر {active_period} بنسبة إشغال {occ_now}% "
                    f"(انخفاض بنسبة {pct_str}% مقارنة بـ {ref_period}: {occ_ref}%)."
                )
                en_obs = (
                    f"Critical Care occupancy decreased at {fname_en} in {active_period} to {occ_now}% "
                    f"({pct_str}% decrease vs {ref_period}: {occ_ref}%)."
                )
            abst_reason = "official_policy_C01_C02_unratified" if mode == "official" else ("small_count_pending_policy_T12" if sig_eval.small_count_pending_policy else None)
            review_st: Literal["DRAFT", "ABSTAINED"] = "ABSTAINED" if (mode == "official" and sig_eval.meets_threshold) else "DRAFT"
        else:
            # No baseline period available (T18 / current-only)
            f_cat = "important_non_urgent_observation" if float(occ_now) < 50.0 else "positive_finding"
            f_cls = "activity_change"
            sig_lvl = "informational"
            ar_obs = f"نسبة إشغال الرعاية في {fname_ar} خلال شهر {active_period}: {occ_now}% دون توفر فترة مرجعية مكتملة للمقارنة."
            en_obs = f"Critical Care occupancy at {fname_en} in {active_period}: {occ_now}% (no complete baseline period for comparison)."
            abst_reason = "baseline_unavailable_T18"
            review_st = "DRAFT"

        structured.append(
            StructuredAnalyticalFinding(
                finding_id=_next_id("OCC"),
                facility_id=fid or None,
                facility_code=fcode,
                facility_name_ar=fname_ar,
                facility_name_en=fname_en,
                reporting_period=active_period,
                medical_service="CRITICAL_CARE",
                care_type="all",
                metric_id="CC_OCCUPANCY_PCT",
                verified_value=str(occ_now),
                unit="percent",
                comparison_baseline_period=ref_period if occ_ref is not None else None,
                comparison_baseline_value=str(occ_ref) if occ_ref is not None else None,
                change_direction=o_dir,
                change_magnitude_pct=pct_str,
                finding_category=f_cat,
                analytical_classification=f_cls,
                analytical_significance=sig_lvl,  # type: ignore[arg-type]
                clinical_context="يتطلب ربط مؤشر الإشغال بتصنيف الحالات ومعدلات الدخول والخروج.",
                clinical_context_en="Interpret occupancy alongside admission/discharge throughput.",
                operational_context=doc_cause_ar or ("تحسن بعد صيانة موثقة — يستبعد من الإنجاز التلقائي." if has_repair_rebound else ""),
                operational_context_en=doc_cause_en or ("Post-repair activity recovery." if has_repair_rebound else ""),
                documented_cause_ar=doc_cause_ar,
                documented_cause_en=doc_cause_en,
                documented_event_ids=doc_ev_ids,
                institutional_priority="P1" if o_dir == "decrease" else "P5",
                relevant_operational_input="equipment" if has_repair_rebound else ("unknown" if not doc_ev_ids else str(fac_events[0].get("input_category") or "unknown")),  # type: ignore[arg-type]
                source_evidence_ids=src_ids + doc_ev_ids,
                cell_evidence=tuple(cells_by_fac.get(fid, ())[:2]),
                policy_version=policy_ver,
                analyst_review_status=review_st,
                suggested_action_ar="الاستفسار الموثق من المنشأة عند غياب تفسير تشغيلي موثق للتغير الجوهري." if (pct_str and not doc_ev_ids and Decimal(pct_str) >= 25) else "متابعة المؤشر دورياً.",
                suggested_action_en="Request documented facility clarification if significant shift lacks documented cause." if (pct_str and not doc_ev_ids and Decimal(pct_str) >= 25) else "Continue monthly monitoring.",
                uncertainty_or_abstention_reason=abst_reason,
                narrative_ar=ar_obs,
                narrative_en=en_obs,
            )
        )

    # 6. T20 Neonatal / Incubators Specialty Highlight if present in data
    for sp in kpi_data.get("specialty_comparison") or ():
        if sp.get("specialty_code") == "NICU_INCUBATORS" and sp.get("weighted_occupancy_pct") is not None:
            occ_nicu = sp["weighted_occupancy_pct"]
            structured.append(
                StructuredAnalyticalFinding(
                    finding_id=_next_id("NICU"),
                    facility_code="NETWORK",
                    facility_name_ar="إجمالي الشبكة التجريبية",
                    facility_name_en="Synthetic Network",
                    reporting_period=active_period,
                    medical_service="CRITICAL_CARE",
                    care_type="intensive",
                    specialty_code="NICU_INCUBATORS",
                    metric_id="CC_OCCUPANCY_PCT",
                    verified_value=str(occ_nicu),
                    unit="percent",
                    change_direction="none",
                    finding_category="positive_finding" if 50 <= occ_nicu <= 90 else "important_non_urgent_observation",
                    analytical_classification="clinical_performance",
                    analytical_significance="moderate",
                    clinical_context="تقييم نسبة إشغال الحضانات ورعاية حديثي الولادة وفق أيام العلاج والأسرة المفعلة.",
                    clinical_context_en="NICU/incubator weighted occupancy computed over active incubators and calendar days.",
                    institutional_priority="P1",
                    relevant_operational_input="infrastructure",
                    source_evidence_ids=src_ids,
                    policy_version=policy_ver,
                    analyst_review_status="DRAFT",
                    narrative_ar=f"نسبة إشغال الحضانات ورعاية حديثي الولادة خلال شهر {active_period}: {occ_nicu}% ({sp.get('active_beds')} حضانة مفعلة، {sp.get('total_admissions')} دخول).",
                    narrative_en=f"Neonatal/incubator occupancy in {active_period}: {occ_nicu}% ({sp.get('active_beds')} active incubators, {sp.get('total_admissions')} admissions).",
                )
            )

    # Build internal DiscrepancyAssessment list cleanly separated from official findings
    discrepancy_assessments: list[DiscrepancyAssessment] = []
    diag_items = diagnosis.get("assessments") or []
    if diag_items:
        for item in diag_items:
            discrepancy_assessments.append(DiscrepancyAssessment.model_validate(item))
    else:
        for iss in recon.get("issues") or ():
            val_a = iss.get("value_a")
            val_b = iss.get("value_b")
            discrepancy_assessments.append(
                DiscrepancyAssessment(
                    issue_id=str(iss.get("id") or f"ISS-{len(discrepancy_assessments)+1}"),
                    discrepancy_type=str(iss.get("conflict_type") or "value_conflict"),
                    facility_id=iss.get("facility_id"),
                    facility_code=str(iss.get("facility_code") or iss.get("facility_id") or "UNKNOWN"),
                    period_key=str(iss.get("period_key") or active_period),
                    care_type=iss.get("care_type"),
                    specialty_code=iss.get("specialty_code"),
                    metric_key=str(iss.get("metric_key") or "unknown"),
                    competing_values={"source_a": val_a, "source_b": val_b},
                    calculated_difference=iss.get("abs_diff"),
                    relative_diff_pct=iss.get("rel_diff_pct"),
                    cell_references=tuple(
                        ref for ref in (iss.get("source_a_ref"), iss.get("source_b_ref")) if isinstance(ref, dict) and ref
                    ),
                    applicable_policy=str(iss.get("source_priority_policy") or "manual_only"),
                    proposed_resolution=str(iss.get("policy_recommended_source") or "manual_only"),
                    proposed_value=val_a if iss.get("policy_recommended_source") == "source_a" else None,
                    required_analyst_action_ar="مراجعة القيمتين المتعارضتين واعتماد المصدر الموثق دون تعديل البيانات الخام.",
                    required_analyst_action_en="Review competing source values and record governed resolution without altering raw data.",
                    status=str(iss.get("status") or "OPEN"),  # type: ignore[arg-type]
                )
            )

    return tuple(structured), tuple(discrepancy_assessments)


def group_findings_by_official_sections(
    findings: tuple[StructuredAnalyticalFinding, ...],
) -> dict[str, tuple[dict[str, Any], ...]]:
    """Group substantive findings into the 4 approved ADR-028 headings, filtering minor routine noise."""
    grouped: dict[str, list[dict[str, Any]]] = {
        "important_urgent_observation": [],
        "chronic_observation": [],
        "important_non_urgent_observation": [],
        "positive_finding": [],
    }
    for f in findings:
        if f.analytical_classification == "routine_fluctuation":
            continue
        clean_ar = _SENSITIVE_JARGON_RE.sub("", f.narrative_ar).strip()
        grouped[f.finding_category].append({
            "finding_id": f.finding_id,
            "facility_code": f.facility_code,
            "facility_name_ar": f.facility_name_ar,
            "service_ar": f.medical_service_ar,
            "specialty_code": f.specialty_code,
            "classification": f.analytical_classification,
            "priority": f.institutional_priority,
            "input_category": f.relevant_operational_input,
            "narrative_ar": clean_ar,
            "review_status": f.analyst_review_status,
            "source_evidence_ids": list(f.source_evidence_ids),
        })
    return {k: tuple(v) for k, v in grouped.items()}


def render_phase1b_arabic_preview(
    *,
    period_key: str,
    summary: dict[str, Any] | None,
    intensive_summary: dict[str, Any] | None,
    intermediate_summary: dict[str, Any] | None,
    findings: tuple[StructuredAnalyticalFinding, ...],
    discrepancies: tuple[DiscrepancyAssessment, ...],
    non_applicable_facilities: tuple[dict[str, Any], ...] = (),
    clinical_disclaimer_ar: str = "",
) -> str:
    """Render formal RTL-ready DrEssam-benchmarked Arabic analytical preview with separated discrepancy register."""
    lines: list[str] = [
        "الهيئة العامة للمستشفيات والمعاهد التعليمية — المكتب الفني لرئيس الهيئة",
        f"تحليل أداء وحدات الرعاية المركزة والمتوسطة — {period_key} — الملاحظات (بيانات اصطناعية تجريبية)",
        "",
    ]
    if summary:
        icu_occ = (intensive_summary or {}).get("weighted_occupancy_pct")
        imcu_occ = (intermediate_summary or {}).get("weighted_occupancy_pct")
        lines.append(
            f"الملخص التنفيذي للشبكة: الأسرة المفعلة {summary.get('active_beds')} سريراً (غير مفعلة: {summary.get('inactive_beds')})، "
            f"الدخول {summary.get('total_admissions')} حالة، نسبة الإشغال الإجمالية {summary.get('weighted_occupancy_pct')}% "
            f"(المركزة: {icu_occ if icu_occ is not None else 'غير متاح'}%، المتوسطة: {imcu_occ if imcu_occ is not None else 'غير متاح'}%)، "
            f"نسبة الوفيات الخام {summary.get('mortality_rate_pct')}%، متوسط مدة الإقامة {summary.get('alos_days')} يوماً، معدل الدوران {summary.get('bed_turnover_rate')}."
        )
        lines.append("")

    sections = group_findings_by_official_sections(findings)
    for cat_code, title_ar, _title_en in OFFICIAL_CONVENTIONS["approved_headings_order"]:
        lines.append(f"## {title_ar}")
        bucket = sections.get(cat_code, ())
        if not bucket:
            lines.append("- لا توجد ملاحظات مصنفة تحت هذا البند في الفترة الحالية.")
        else:
            for item in bucket:
                lines.append(f"- [{item['facility_code']} | {item['priority']}] {item['narrative_ar']}")
        lines.append("")

    if non_applicable_facilities:
        na_names = "، ".join(str(x.get("name_ar") or x.get("facility_code")) for x in non_applicable_facilities)
        lines.append(f"ملاحظة نطاق التطبيق (T16): تم استبعاد المنشآت غير المطبّق عليها خدمة الرعاية الحرجة ({na_names}) من تنبيهات نقص الخدمة.")
        lines.append("")

    if clinical_disclaimer_ar:
        lines.append(clinical_disclaimer_ar)
        lines.append("")

    lines.append("---")
    lines.append("### السجل الداخلي للتعارضات والاستفسارات (للمراجعة الداخلية مع الوحدة — لا يُدرج في التقرير الرسمي)")
    if not discrepancies:
        lines.append("- لا توجد تعارضات مفتوحة بين المصادر في الفترة الحالية.")
    else:
        for d in discrepancies:
            lines.append(
                f"- [{d.issue_id} | {d.facility_code} | {d.metric_key} | {d.status}] "
                f"القيم: {json.dumps(d.competing_values, ensure_ascii=False)} | الفارق: {d.calculated_difference} | "
                f"السياسة: {d.applicable_policy} | الإجراء: {d.required_analyst_action_ar}"
            )
    return "\n".join(lines)
