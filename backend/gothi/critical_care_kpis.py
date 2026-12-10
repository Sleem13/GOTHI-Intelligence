"""Deterministic Critical & Intermediate Care KPI engine, snapshot sealer, and observations service.

Strict governance guarantees:
- 100% deterministic typed Python arithmetic (zero LLM calls in calculation path).
- Reads strictly non-subtotal leaf specialty rows (`row_grain = 'specialty_detail'`, `is_subtotal = 0`).
- Respects REC-CC-01 reconciliation decisions and Master Statistical Workbook authority without
  double counting competing sources or mutating raw_observations.
- Preserves exact >100% occupancy anomalies with warning flag (`occupancy_exceeds_100_pct`).
- Distinguishes 0 from zero-denominator NULL and inactive-only capacity (`inactive_beds` never enters
  the occupancy denominator).
- Carries provisional KPI approval status and mandatory clinical-context mortality disclaimer.
- Enforces fail-closed facility authorization (`facility_grants_v2`) and two-person snapshot approval.
"""

from __future__ import annotations

import json
from collections import defaultdict
from datetime import UTC, datetime
from hashlib import sha256
from typing import Any
from uuid import uuid4

from .audit import record
from .identity import AccessError, User
from .institutional_registry import granted_facility_ids, require_facility_access
from .terminology import (
    INSTITUTIONAL_IDENTITY,
    OBSERVATION_CATEGORIES,
    category_label,
    find_deprecated_user_facing_terms,
    resolve_observation_category,
)

KPI_REGISTRY_VERSION = "v1.0-provisional"
COVERAGE_BUCKETS = ("FREE", "STATE_EXPENSE", "INSURANCE", "CASH")

CLINICAL_DISCLAIMER_AR = (
    "ضابط سياق إكلينيكي: أعداد ومعدلات الوفيات بالرعايات مؤشرات وصفية تشغيلية تتطلب تقييم شدة "
    "الحالات والمزيج المرضي ومراجعة طبية متخصصة، ولا يجوز تفسيرها بمفردها كحكم على جودة الرعاية."
)
CLINICAL_DISCLAIMER_EN = (
    "Clinical context guardrail: Critical care mortality counts and rates are descriptive operational "
    "indicators requiring case-mix, severity assessment, and clinical review; they must never be "
    "interpreted in isolation as quality-of-care conclusions."
)


def _now_iso() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def _r2(val: float | None) -> float | None:
    return None if val is None else round(float(val), 2)


def _safe_ratio_pct(num: float, den: float) -> float | None:
    if den <= 0:
        return None
    return round((num / den) * 100.0, 2)


def _safe_div(num: float, den: float) -> float | None:
    if den <= 0:
        return None
    return round(num / den, 2)


def list_kpi_definitions(db: Any, domain_code: str = "critical_care") -> list[dict[str, Any]]:
    rows = db.execute(
        """SELECT kpi_code, version, domain_code, name_ar, name_en,
                  business_definition_ar, business_definition_en,
                  numerator_expr, denominator_expr, unit, aggregation_method,
                  reporting_period_grain, rounding_rule, missing_data_behavior,
                  zero_denominator_behavior, source_priority_policy, validation_rules,
                  approval_status, approved_by, approved_at
           FROM kpi_definitions_v2
           WHERE domain_code = ?
           ORDER BY kpi_code""",
        (domain_code,),
    ).fetchall()
    return [
        {
            "kpi_code": r[0],
            "version": r[1],
            "domain_code": r[2],
            "name_ar": r[3],
            "name_en": r[4],
            "business_definition_ar": r[5],
            "business_definition_en": r[6],
            "numerator_expr": r[7],
            "denominator_expr": r[8],
            "unit": r[9],
            "aggregation_method": r[10],
            "reporting_period_grain": r[11],
            "rounding_rule": r[12],
            "missing_data_behavior": r[13],
            "zero_denominator_behavior": r[14],
            "source_priority_policy": r[15],
            "validation_rules": r[16],
            "approval_status": r[17],
            "approved_by": r[18],
            "approved_at": r[19],
        }
        for r in rows
    ]


def compute_leaf_metrics(
    *,
    active_beds: int,
    inactive_beds: int,
    admissions_by_coverage: dict[str, int],
    admissions_total: int | None,
    discharges_alive: int,
    deaths: int,
    treatment_days: int,
    days_in_month: int,
) -> dict[str, Any]:
    """Pure deterministic KPI calculator for one facility × care_type × specialty row or rollup."""
    cov = {bucket: int(admissions_by_coverage.get(bucket, 0)) for bucket in COVERAGE_BUCKETS}
    cov_sum = sum(cov.values())
    adm_total = int(admissions_total) if admissions_total is not None else cov_sum
    disch_alive = int(discharges_alive)
    death_cnt = int(deaths)
    disch_total = disch_alive + death_cnt
    act_beds = int(active_beds)
    inact_beds = int(inactive_beds)
    treat_days = int(treatment_days)
    avail_bed_days = act_beds * int(days_in_month)

    occupancy_pct = _safe_ratio_pct(treat_days, avail_bed_days)
    mortality_rate_pct = _safe_ratio_pct(death_cnt, disch_total)
    alos_days = _safe_div(treat_days, disch_total)
    bed_turnover_rate = _safe_div(disch_total, act_beds)
    coverage_share_pct = {
        bucket: _safe_ratio_pct(cov[bucket], adm_total) for bucket in COVERAGE_BUCKETS
    }

    if act_beds == 0 and inact_beds > 0:
        value_state = "inactive_capacity"
    elif act_beds == 0:
        value_state = "zero_denominator"
    elif treat_days == 0 and adm_total == 0 and disch_total == 0:
        value_state = "reported_zero"
    else:
        value_state = "observed"

    anomaly_flag = "occupancy_exceeds_100_pct" if (occupancy_pct is not None and occupancy_pct > 100.0) else None

    return {
        "active_beds": act_beds,
        "inactive_beds": inact_beds,
        "available_bed_days": avail_bed_days,
        "admissions_by_coverage": cov,
        "total_admissions": adm_total,
        "coverage_share_pct": coverage_share_pct,
        "discharges_alive": disch_alive,
        "deaths": death_cnt,
        "total_discharges": disch_total,
        "treatment_days": treat_days,
        "weighted_occupancy_pct": occupancy_pct,
        "mortality_rate_pct": mortality_rate_pct,
        "alos_days": alos_days,
        "bed_turnover_rate": bed_turnover_rate,
        "value_state": value_state,
        "anomaly_flag": anomaly_flag,
        "flag_over_100": anomaly_flag == "occupancy_exceeds_100_pct",
    }


def _aggregate_records(records: list[dict[str, Any]], days_in_month: int) -> dict[str, Any]:
    """Weighted ratio-of-sums aggregation across leaf records (never arithmetic mean of ratios)."""
    if not records:
        return compute_leaf_metrics(
            active_beds=0,
            inactive_beds=0,
            admissions_by_coverage={},
            admissions_total=0,
            discharges_alive=0,
            deaths=0,
            treatment_days=0,
            days_in_month=days_in_month,
        )
    cov_totals = {b: sum(int(r["admissions_by_coverage"].get(b, 0)) for r in records) for b in COVERAGE_BUCKETS}
    return compute_leaf_metrics(
        active_beds=sum(int(r["active_beds"]) for r in records),
        inactive_beds=sum(int(r["inactive_beds"]) for r in records),
        admissions_by_coverage=cov_totals,
        admissions_total=sum(int(r["total_admissions"]) for r in records),
        discharges_alive=sum(int(r["discharges_alive"]) for r in records),
        deaths=sum(int(r["deaths"]) for r in records),
        treatment_days=sum(int(r["treatment_days"]) for r in records),
        days_in_month=days_in_month,
    )


def _load_authorized_leaf_records(
    db: Any,
    *,
    period_key: str,
    allowed_facilities: set[str] | None,
    reporting_group_id: str | None = None,
) -> tuple[int, list[dict[str, Any]], list[str], dict[str, Any]]:
    """Resolve reconciled non-subtotal Critical Care specialty leaf records for one period."""
    period_row = db.execute(
        "SELECT days_in_month FROM reporting_periods WHERE period_key = ?",
        (period_key,),
    ).fetchone()
    if not period_row:
        raise AccessError(404, "period_not_found", f"Reporting period '{period_key}' was not found.")
    days_in_month = int(period_row[0])

    # Optional reporting group membership filter
    group_facility_ids: set[str] | None = None
    if reporting_group_id:
        g_rows = db.execute(
            "SELECT facility_id FROM reporting_group_members WHERE reporting_group_id = ?",
            (reporting_group_id,),
        ).fetchall()
        group_facility_ids = {r[0] for r in g_rows}

    # Load facility & specialty metadata
    fac_meta = {
        r[0]: {"facility_id": r[0], "facility_code": r[1], "name_ar": r[2], "name_en": r[3]}
        for r in db.execute("SELECT id, facility_code, name_ar, name_en FROM facilities").fetchall()
    }
    spec_meta = {
        r[0]: {"specialty_code": r[0], "name_ar": r[1], "name_en": r[2]}
        for r in db.execute("SELECT code, name_ar, name_en FROM medical_specialties").fetchall()
    }

    # Load reconciliation state for this period (scoped to critical_care)
    rec_rows = db.execute(
        """SELECT id, facility_id, care_type, specialty_code, coverage_code, metric_key,
                  status, selected_source, approved_value, value_a, value_b,
                  source_a_ref_json, source_b_ref_json, revision_no
           FROM reconciliation_issues
           WHERE period_key = ? AND domain_code = 'critical_care'""",
        (period_key,),
    ).fetchall()
    resolved_overrides: dict[tuple, dict[str, Any]] = {}
    open_rec_count = 0
    rec_state_parts: list[str] = []
    for rr in rec_rows:
        fac_id = rr[1]
        if allowed_facilities is not None and fac_id not in allowed_facilities:
            continue
        if group_facility_ids is not None and fac_id not in group_facility_ids:
            continue
        rec_state_parts.append(f"{rr[0]}:{rr[6]}:{rr[8]}:{rr[13]}")
        if rr[6] in ("OPEN", "PROPOSED_BY_POLICY", "PENDING_CLARIFICATION", "ESCALATED"):
            open_rec_count += 1
        elif rr[6] == "RESOLVED" and rr[8] is not None:
            rkey = (rr[1], rr[2], rr[3], rr[4], rr[5])
            resolved_overrides[rkey] = {
                "issue_id": rr[0],
                "status": rr[6],
                "selected_source": rr[7],
                "approved_value": float(rr[8]),
                "value_a": rr[9],
                "value_b": rr[10],
                "source_a_ref": json.loads(rr[11]),
                "source_b_ref": json.loads(rr[12]),
                "revision_no": int(rr[13]),
            }
    reconciliation_state_hash = sha256("|".join(sorted(rec_state_parts)).encode("utf-8")).hexdigest()

    # Load active non-subtotal specialty_detail validated observations
    obs_rows = db.execute(
        """SELECT v.facility_id, v.care_type, v.specialty_code, v.coverage_code, v.metric_key,
                  v.numeric_value, v.value_state, v.validation_status, v.source_version_id,
                  d.template_family, sdv.version_no,
                  r.sheet_name, r.row_index, r.col_index, r.cell_ref, r.raw_text, r.formula_text
           FROM validated_observations AS v
           JOIN raw_observations AS r ON r.id = v.raw_observation_id
           JOIN source_document_versions AS sdv ON sdv.id = v.source_version_id
           JOIN source_documents AS d ON d.id = sdv.source_document_id
           WHERE v.period_key = ?
             AND v.domain_code = 'critical_care'
             AND v.row_grain = 'specialty_detail'
             AND r.is_subtotal = 0
             AND v.validation_status IN ('valid', 'warning')
             AND sdv.status = 'extracted'
             AND v.facility_id IS NOT NULL
             AND v.care_type IN ('intensive', 'intermediate')
             AND v.specialty_code IS NOT NULL""",
        (period_key,),
    ).fetchall()

    # Deduplicate competing sources per metric key deterministically (REC-CC-01 authority: Master > Analysis)
    # Priority tuple: (is_master, version_no, source_version_id) — higher wins!
    selected_cells: dict[tuple, tuple[tuple[int, int, str], dict[str, Any]]] = {}
    used_source_versions: set[str] = set()

    for row in obs_rows:
        fac_id, care_type, spec_code, cov_code, metric_key = row[0], row[1], row[2], row[3], row[4]
        if allowed_facilities is not None and fac_id not in allowed_facilities:
            continue
        if group_facility_ids is not None and fac_id not in group_facility_ids:
            continue

        num_val, val_state, val_status, src_ver_id = row[5], row[6], row[7], row[8]
        tpl_family, ver_no = row[9], int(row[10])
        is_master = 1 if tpl_family == "master_statistical_workbook" else 0
        rank = (is_master, ver_no, str(src_ver_id))
        cell_key = (fac_id, care_type, spec_code, cov_code, metric_key)

        payload = {
            "numeric_value": float(num_val) if num_val is not None else None,
            "value_state": val_state,
            "validation_status": val_status,
            "source_version_id": src_ver_id,
            "template_family": tpl_family,
            "version_no": ver_no,
            "sheet_name": row[11],
            "row_index": int(row[12]),
            "col_index": int(row[13]),
            "cell_ref": row[14],
            "raw_text": row[15],
            "formula_text": row[16],
            "reconciliation": None,
        }
        prev = selected_cells.get(cell_key)
        if prev is None or rank > prev[0]:
            selected_cells[cell_key] = (rank, payload)

    # Apply explicit resolved REC-CC-01 overrides cleanly (never modifying raw_observations)
    for rkey, override in resolved_overrides.items():
        if rkey in selected_cells:
            rank, payload = selected_cells[rkey]
            updated = dict(payload)
            updated["numeric_value"] = override["approved_value"]
            updated["value_state"] = "reported_zero" if override["approved_value"] == 0 else "observed"
            updated["reconciliation"] = override
            selected_cells[rkey] = (rank, updated)

    # Group selected metric cells by (facility_id, care_type, specialty_code)
    buckets: dict[tuple[str, str, str], dict[str, Any]] = defaultdict(
        lambda: {
            "active_beds": 0,
            "inactive_beds": 0,
            "admissions_by_coverage": {b: 0 for b in COVERAGE_BUCKETS},
            "admissions_total": None,
            "discharges_alive": None,
            "discharges_alive_cov_sum": 0,
            "deaths": None,
            "deaths_cov_sum": 0,
            "treatment_days": None,
            "treatment_days_cov_sum": 0,
            "provenance": {},
        }
    )

    for (fac_id, care_type, spec_code, cov_code, metric_key), (_, cell) in selected_cells.items():
        used_source_versions.add(str(cell["source_version_id"]))
        leaf = buckets[(fac_id, care_type, spec_code)]
        val = int(round(cell["numeric_value"])) if cell["numeric_value"] is not None else 0
        prov_key = f"{metric_key}:{cov_code}" if cov_code else metric_key
        leaf["provenance"][prov_key] = {
            "source_version_id": cell["source_version_id"],
            "template_family": cell["template_family"],
            "sheet_name": cell["sheet_name"],
            "cell_ref": cell["cell_ref"],
            "row_index": cell["row_index"],
            "col_index": cell["col_index"],
            "raw_text": cell["raw_text"],
            "formula_text": cell["formula_text"],
            "value_state": cell["value_state"],
            "numeric_value": cell["numeric_value"],
            "reconciliation": cell["reconciliation"],
        }

        if metric_key == "active_beds":
            leaf["active_beds"] = val
        elif metric_key == "inactive_beds":
            leaf["inactive_beds"] = val
        elif metric_key == "admissions" and cov_code in COVERAGE_BUCKETS:
            leaf["admissions_by_coverage"][cov_code] = val
        elif metric_key == "admissions_total":
            leaf["admissions_total"] = val
        elif metric_key == "discharges_alive_total":
            leaf["discharges_alive"] = val
        elif metric_key == "discharges_alive":
            leaf["discharges_alive_cov_sum"] += val
        elif metric_key == "deaths_total":
            leaf["deaths"] = val
        elif metric_key == "deaths":
            leaf["deaths_cov_sum"] += val
        elif metric_key == "treatment_days_total":
            leaf["treatment_days"] = val
        elif metric_key == "treatment_days":
            leaf["treatment_days_cov_sum"] += val

    leaf_records: list[dict[str, Any]] = []
    for (fac_id, care_type, spec_code), raw in sorted(buckets.items()):
        disch_alive = raw["discharges_alive"] if raw["discharges_alive"] is not None else raw["discharges_alive_cov_sum"]
        deaths_val = raw["deaths"] if raw["deaths"] is not None else raw["deaths_cov_sum"]
        treat_days = raw["treatment_days"] if raw["treatment_days"] is not None else raw["treatment_days_cov_sum"]
        metrics = compute_leaf_metrics(
            active_beds=raw["active_beds"],
            inactive_beds=raw["inactive_beds"],
            admissions_by_coverage=raw["admissions_by_coverage"],
            admissions_total=raw["admissions_total"],
            discharges_alive=disch_alive,
            deaths=deaths_val,
            treatment_days=treat_days,
            days_in_month=days_in_month,
        )
        fm = fac_meta.get(fac_id, {"facility_id": fac_id, "facility_code": fac_id, "name_ar": fac_id, "name_en": fac_id})
        sm = spec_meta.get(spec_code, {"specialty_code": spec_code, "name_ar": spec_code, "name_en": spec_code})
        leaf_records.append({
            **fm,
            "care_type": care_type,
            "specialty_code": spec_code,
            "specialty_name_ar": sm["name_ar"],
            "specialty_name_en": sm["name_en"],
            **metrics,
            "provenance": raw["provenance"],
        })

    recon_summary = {
        "open_count": open_rec_count,
        "resolved_count": len(resolved_overrides),
        "state_hash": reconciliation_state_hash,
        "policy": "master_authoritative_critical_care",
    }
    return days_in_month, leaf_records, sorted(used_source_versions), recon_summary


def _compute_deltas(current: dict[str, Any], reference: dict[str, Any] | None) -> dict[str, Any] | None:
    if reference is None:
        return None
    cur_occ, ref_occ = current["weighted_occupancy_pct"], reference["weighted_occupancy_pct"]
    cur_mort, ref_mort = current["mortality_rate_pct"], reference["mortality_rate_pct"]
    cur_alos, ref_alos = current["alos_days"], reference["alos_days"]
    cur_adm, ref_adm = current["total_admissions"], reference["total_admissions"]
    return {
        "occupancy_delta_pp": _r2(cur_occ - ref_occ) if (cur_occ is not None and ref_occ is not None) else None,
        "mortality_delta_pp": _r2(cur_mort - ref_mort) if (cur_mort is not None and ref_mort is not None) else None,
        "alos_delta_days": _r2(cur_alos - ref_alos) if (cur_alos is not None and ref_alos is not None) else None,
        "active_beds_delta": int(current["active_beds"]) - int(reference["active_beds"]),
        "admissions_delta": int(cur_adm) - int(ref_adm),
        "admissions_change_pct": _r2(((cur_adm - ref_adm) / ref_adm) * 100.0) if ref_adm > 0 else None,
        "reference_summary": {
            "weighted_occupancy_pct": ref_occ,
            "active_beds": reference["active_beds"],
            "total_admissions": ref_adm,
            "mortality_rate_pct": ref_mort,
            "alos_days": ref_alos,
        },
    }


def build_critical_care_analytics(
    db: Any,
    *,
    user: User,
    period_key: str | None = None,
    reference_period_key: str | None = None,
    facility_id: str | None = None,
    reporting_group_id: str | None = None,
    care_type: str = "all",
    specialty_code: str | None = None,
    snapshot_id: str | None = None,
) -> dict[str, Any]:
    """Build deterministic Critical & Intermediate Care analytics with full provenance and role isolation."""
    if care_type not in ("all", "intensive", "intermediate"):
        raise AccessError(422, "invalid_care_type", "care_type must be 'all', 'intensive', or 'intermediate'.")

    allowed = None if user.role == "admin" else set(granted_facility_ids(db, user))
    if facility_id and allowed is not None and facility_id not in allowed:
        raise AccessError(403, "facility_scope_denied", "You do not have access to the requested facility.")

    # Executive users read strictly from APPROVED calculation snapshots (CC-G8)
    if user.role == "executive" or snapshot_id:
        return _read_snapshot_analytics(
            db,
            user=user,
            allowed_facilities=allowed,
            snapshot_id=snapshot_id,
            period_key=period_key,
            facility_id=facility_id,
            care_type=care_type,
            specialty_code=specialty_code,
        )

    # Determine available periods with Critical Care observations
    period_rows = db.execute(
        """SELECT DISTINCT rp.period_key, rp.days_in_month, rp.period_start, rp.period_end
           FROM reporting_periods AS rp
           JOIN validated_observations AS v ON v.period_key = rp.period_key
           WHERE v.domain_code = 'critical_care'
           ORDER BY rp.period_key ASC"""
    ).fetchall()
    available_periods = [
        {"period_key": r[0], "days_in_month": int(r[1]), "period_start": r[2], "period_end": r[3]}
        for r in period_rows
    ]

    if not available_periods:
        return _empty_analytics_payload(
            available_periods=[],
            kpi_definitions=list_kpi_definitions(db),
            message_ar="لا توجد بيانات رعايات مسجلة في مركز البيانات المؤسسي بعد.",
            message_en="No Critical Care observations have been registered in the Institutional Data Hub yet.",
        )

    active_period = period_key or available_periods[-1]["period_key"]
    days_in_month, all_leaves, source_version_ids, recon_summary = _load_authorized_leaf_records(
        db,
        period_key=active_period,
        allowed_facilities=allowed,
        reporting_group_id=reporting_group_id,
    )

    # Auto-pick prior period as historical reference if not explicitly specified
    ref_period = reference_period_key
    if ref_period is None:
        prior_candidates = [p["period_key"] for p in available_periods if p["period_key"] < active_period]
        if prior_candidates:
            ref_period = prior_candidates[-1]

    ref_leaves: list[dict[str, Any]] = []
    ref_days = days_in_month
    if ref_period and ref_period != active_period:
        try:
            ref_days, ref_leaves, _, _ = _load_authorized_leaf_records(
                db,
                period_key=ref_period,
                allowed_facilities=allowed,
                reporting_group_id=reporting_group_id,
            )
        except AccessError:
            ref_period = None
            ref_leaves = []

    def _filter_leaves(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
        out = rows
        if facility_id:
            out = [r for r in out if r["facility_id"] == facility_id]
        if care_type != "all":
            out = [r for r in out if r["care_type"] == care_type]
        if specialty_code:
            out = [r for r in out if r["specialty_code"] == specialty_code]
        return out

    filtered = _filter_leaves(all_leaves)
    ref_filtered = _filter_leaves(ref_leaves) if ref_leaves else []

    summary = _aggregate_records(filtered, days_in_month)
    intensive_summary = _aggregate_records([r for r in filtered if r["care_type"] == "intensive"], days_in_month)
    intermediate_summary = _aggregate_records([r for r in filtered if r["care_type"] == "intermediate"], days_in_month)

    ref_summary = _aggregate_records(ref_filtered, ref_days) if ref_filtered else None
    comparison = _compute_deltas(summary, ref_summary)

    # Facility comparison (with reference period comparison per facility)
    by_facility: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in filtered:
        by_facility[r["facility_id"]].append(r)
    ref_by_facility: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in ref_filtered:
        ref_by_facility[r["facility_id"]].append(r)

    facility_comparison = []
    for fid, frows in sorted(by_facility.items(), key=lambda kv: kv[1][0]["facility_code"]):
        f_agg = _aggregate_records(frows, days_in_month)
        f_ref = _aggregate_records(ref_by_facility[fid], ref_days) if ref_by_facility.get(fid) else None
        facility_comparison.append({
            "facility_id": fid,
            "facility_code": frows[0]["facility_code"],
            "name_ar": frows[0]["name_ar"],
            "name_en": frows[0]["name_en"],
            **f_agg,
            "reference_occupancy_pct": f_ref["weighted_occupancy_pct"] if f_ref else None,
            "reference_admissions": f_ref["total_admissions"] if f_ref else None,
        })

    # Specialty comparison
    by_specialty: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in filtered:
        by_specialty[r["specialty_code"]].append(r)
    specialty_comparison = []
    for scode, srows in sorted(by_specialty.items()):
        s_agg = _aggregate_records(srows, days_in_month)
        specialty_comparison.append({
            "specialty_code": scode,
            "name_ar": srows[0]["specialty_name_ar"],
            "name_en": srows[0]["specialty_name_en"],
            **s_agg,
        })

    # Facility × Specialty Occupancy Heatmap Matrix (with exact cell-level provenance)
    matrix = _build_occupancy_matrix(filtered)

    # Multi-period historical trend
    historical_trend = []
    for pinfo in available_periods:
        p_days, p_leaves, _, _ = _load_authorized_leaf_records(
            db,
            period_key=pinfo["period_key"],
            allowed_facilities=allowed,
            reporting_group_id=reporting_group_id,
        )
        pf = _filter_leaves(p_leaves)
        p_all = _aggregate_records(pf, p_days)
        p_icu = _aggregate_records([r for r in pf if r["care_type"] == "intensive"], p_days)
        p_imcu = _aggregate_records([r for r in pf if r["care_type"] == "intermediate"], p_days)
        historical_trend.append({
            "period_key": pinfo["period_key"],
            "days_in_month": p_days,
            "weighted_occupancy_pct": p_all["weighted_occupancy_pct"],
            "intensive_occupancy_pct": p_icu["weighted_occupancy_pct"],
            "intermediate_occupancy_pct": p_imcu["weighted_occupancy_pct"],
            "total_admissions": p_all["total_admissions"],
            "active_beds": p_all["active_beds"],
            "mortality_rate_pct": p_all["mortality_rate_pct"],
        })

    # Observations for this period
    observations = list_observations(
        db,
        user=user,
        period_key=active_period,
        domain_code="critical_care",
        facility_id=facility_id,
    )

    # Anomaly list (>100% occupancy or inactive-only units)
    anomalies = [
        {
            "facility_id": r["facility_id"],
            "facility_code": r["facility_code"],
            "name_ar": r["name_ar"],
            "name_en": r["name_en"],
            "care_type": r["care_type"],
            "specialty_code": r["specialty_code"],
            "specialty_name_ar": r["specialty_name_ar"],
            "specialty_name_en": r["specialty_name_en"],
            "anomaly_flag": r["anomaly_flag"] or r["value_state"],
            "occupancy_pct": r["weighted_occupancy_pct"],
            "active_beds": r["active_beds"],
            "inactive_beds": r["inactive_beds"],
            "treatment_days": r["treatment_days"],
            "available_bed_days": r["available_bed_days"],
        }
        for r in filtered
        if r["anomaly_flag"] or r["value_state"] == "inactive_capacity"
    ]

    # Available snapshots for this period
    snapshots = list_snapshots(db, user=user, period_key=active_period, domain_code="critical_care")

    # T16: Identify facilities where Critical Care service is explicitly not applicable
    fac_meta_rows = db.execute(
        "SELECT id, facility_code, name_ar, name_en FROM facilities WHERE status = 'active' ORDER BY facility_code"
    ).fetchall()
    non_applicable_facilities: list[dict[str, Any]] = []
    for fid, fcode, nar, nen in fac_meta_rows:
        if allowed is not None and fid not in allowed:
            continue
        if facility_id and fid != facility_id:
            continue
        app_row = db.execute(
            """SELECT applicable_flag, rationale
               FROM facility_service_applicability
               WHERE facility_id = ? AND service_code = 'CRITICAL_CARE' AND specialty_code = ''
                 AND effective_from <= ? AND (effective_to IS NULL OR effective_to >= ?)
               ORDER BY effective_from DESC LIMIT 1""",
            (fid, f"{active_period}-01", f"{active_period}-01"),
        ).fetchone()
        if app_row is not None:
            if int(app_row[0]) == 0:
                non_applicable_facilities.append({
                    "facility_id": fid,
                    "facility_code": fcode,
                    "name_ar": nar,
                    "name_en": nen,
                    "rationale": app_row[1],
                })
            continue
        part_row = db.execute(
            """SELECT expected_flag
               FROM facility_domain_participation
               WHERE facility_id = ? AND domain_code = 'critical_care'
                 AND effective_from <= ? AND (effective_to IS NULL OR effective_to >= ?)
               ORDER BY effective_from DESC LIMIT 1""",
            (fid, f"{active_period}-01", f"{active_period}-01"),
        ).fetchone()
        if part_row is not None and int(part_row[0]) == 0:
            non_applicable_facilities.append({
                "facility_id": fid,
                "facility_code": fcode,
                "name_ar": nar,
                "name_en": nen,
                "rationale": "facility_domain_participation",
            })

    return {
        "schema_version": "2.0",
        "data_classification": "synthetic_demonstration",
        "domain_code": "critical_care",
        "source_mode": "live_validated",
        "snapshot": None,
        "period_key": active_period,
        "days_in_month": days_in_month,
        "reference_period_key": ref_period,
        "available_periods": available_periods,
        "kpi_registry_version": KPI_REGISTRY_VERSION,
        "kpi_approval_status": "provisional",
        "source_version_ids": source_version_ids,
        "reconciliation": recon_summary,
        "clinical_context_disclaimer_ar": CLINICAL_DISCLAIMER_AR,
        "clinical_context_disclaimer_en": CLINICAL_DISCLAIMER_EN,
        "identity": INSTITUTIONAL_IDENTITY,
        "summary": summary,
        "by_care_type": {
            "intensive": intensive_summary,
            "intermediate": intermediate_summary,
        },
        "comparison": comparison,
        "facility_comparison": facility_comparison,
        "specialty_comparison": specialty_comparison,
        "occupancy_matrix": matrix,
        "historical_trend": historical_trend,
        "anomalies": anomalies,
        "observations": observations,
        "snapshots": snapshots,
        "non_applicable_facilities": non_applicable_facilities,
        "leaf_records": filtered,
        "kpi_definitions": list_kpi_definitions(db),
    }


def _build_occupancy_matrix(leaves: list[dict[str, Any]]) -> dict[str, Any]:
    """Build Facility × Specialty matrix preserving care_type separation and cell-level provenance."""
    col_map: dict[str, dict[str, str]] = {}
    row_map: dict[tuple[str, str], dict[str, Any]] = {}

    for r in leaves:
        col_key = f"{r['care_type']}:{r['specialty_code']}"
        if col_key not in col_map:
            col_map[col_key] = {
                "column_key": col_key,
                "care_type": r["care_type"],
                "specialty_code": r["specialty_code"],
                "name_ar": r["specialty_name_ar"],
                "name_en": r["specialty_name_en"],
            }
        rkey = (r["facility_code"], r["facility_id"])
        if rkey not in row_map:
            row_map[rkey] = {
                "facility_id": r["facility_id"],
                "facility_code": r["facility_code"],
                "name_ar": r["name_ar"],
                "name_en": r["name_en"],
                "cells": {},
            }
        row_map[rkey]["cells"][col_key] = {
            "care_type": r["care_type"],
            "specialty_code": r["specialty_code"],
            "specialty_name_ar": r["specialty_name_ar"],
            "specialty_name_en": r["specialty_name_en"],
            "occupancy_pct": r["weighted_occupancy_pct"],
            "active_beds": r["active_beds"],
            "inactive_beds": r["inactive_beds"],
            "available_bed_days": r["available_bed_days"],
            "treatment_days": r["treatment_days"],
            "total_admissions": r["total_admissions"],
            "total_discharges": r["total_discharges"],
            "deaths": r["deaths"],
            "mortality_rate_pct": r["mortality_rate_pct"],
            "alos_days": r["alos_days"],
            "bed_turnover_rate": r["bed_turnover_rate"],
            "value_state": r["value_state"],
            "anomaly_flag": r["anomaly_flag"],
            "provenance": r["provenance"],
        }

    columns = sorted(col_map.values(), key=lambda c: (c["care_type"], c["specialty_code"]))
    rows = [row_map[k] for k in sorted(row_map.keys())]
    return {"columns": columns, "rows": rows}


def _empty_analytics_payload(
    *,
    available_periods: list[dict[str, Any]],
    kpi_definitions: list[dict[str, Any]],
    message_ar: str,
    message_en: str,
) -> dict[str, Any]:
    return {
        "schema_version": "2.0",
        "data_classification": "synthetic_demonstration",
        "domain_code": "critical_care",
        "source_mode": "empty",
        "empty_message_ar": message_ar,
        "empty_message_en": message_en,
        "snapshot": None,
        "period_key": None,
        "days_in_month": None,
        "reference_period_key": None,
        "available_periods": available_periods,
        "kpi_registry_version": KPI_REGISTRY_VERSION,
        "kpi_approval_status": "provisional",
        "source_version_ids": [],
        "reconciliation": {"open_count": 0, "resolved_count": 0, "state_hash": "", "policy": "master_authoritative_critical_care"},
        "clinical_context_disclaimer_ar": CLINICAL_DISCLAIMER_AR,
        "clinical_context_disclaimer_en": CLINICAL_DISCLAIMER_EN,
        "identity": INSTITUTIONAL_IDENTITY,
        "summary": None,
        "by_care_type": None,
        "comparison": None,
        "facility_comparison": [],
        "specialty_comparison": [],
        "occupancy_matrix": {"columns": [], "rows": []},
        "historical_trend": [],
        "anomalies": [],
        "observations": [],
        "snapshots": [],
        "leaf_records": [],
        "kpi_definitions": kpi_definitions,
    }


def _read_snapshot_analytics(
    db: Any,
    *,
    user: User,
    allowed_facilities: set[str] | None,
    snapshot_id: str | None,
    period_key: str | None,
    facility_id: str | None,
    care_type: str,
    specialty_code: str | None,
) -> dict[str, Any]:
    """Serve immutable sealed snapshot data (enforcing APPROVED-only for executive role)."""
    clauses = ["domain_code = 'critical_care'"]
    params: list[Any] = []
    if snapshot_id:
        clauses.append("id = ?")
        params.append(snapshot_id)
    if period_key:
        clauses.append("period_key = ?")
        params.append(period_key)
    if user.role == "executive":
        clauses.append("status = 'APPROVED'")

    row = db.execute(
        f"""SELECT id, period_key, status, snapshot_sha256, author_id, reviewer_id,
                   approval_comment, created_at, approved_at, payload_json
            FROM calculation_snapshots
            WHERE {' AND '.join(clauses)}
            ORDER BY created_at DESC LIMIT 1""",
        tuple(params),
    ).fetchone()

    if not row:
        return _empty_analytics_payload(
            available_periods=[],
            kpi_definitions=list_kpi_definitions(db),
            message_ar="لا توجد لقطة رعايات معتمدة متاحة للعرض التنفيذي بعد.",
            message_en="No approved Critical Care calculation snapshot is available for executive viewing yet.",
        )

    payload = json.loads(row[9])
    leaves = payload.get("leaf_records", [])
    if allowed_facilities is not None:
        leaves = [r for r in leaves if r["facility_id"] in allowed_facilities]
    if facility_id:
        leaves = [r for r in leaves if r["facility_id"] == facility_id]
    if care_type != "all":
        leaves = [r for r in leaves if r["care_type"] == care_type]
    if specialty_code:
        leaves = [r for r in leaves if r["specialty_code"] == specialty_code]

    days_in_month = int(payload["days_in_month"])
    summary = _aggregate_records(leaves, days_in_month)
    intensive_summary = _aggregate_records([r for r in leaves if r["care_type"] == "intensive"], days_in_month)
    intermediate_summary = _aggregate_records([r for r in leaves if r["care_type"] == "intermediate"], days_in_month)

    by_fac: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in leaves:
        by_fac[r["facility_id"]].append(r)
    ref_fac_map = {
        fc["facility_id"]: fc for fc in payload.get("facility_comparison", [])
    }
    fac_comp = [
        {
            "facility_id": fid,
            "facility_code": frows[0]["facility_code"],
            "name_ar": frows[0]["name_ar"],
            "name_en": frows[0]["name_en"],
            **_aggregate_records(frows, days_in_month),
            "reference_occupancy_pct": (
                ref_fac_map[fid].get("reference_occupancy_pct")
                if fid in ref_fac_map and care_type == "all" and not specialty_code
                else None
            ),
            "reference_admissions": (
                ref_fac_map[fid].get("reference_admissions")
                if fid in ref_fac_map and care_type == "all" and not specialty_code
                else None
            ),
        }
        for fid, frows in sorted(by_fac.items(), key=lambda kv: kv[1][0]["facility_code"])
    ]
    by_spec: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in leaves:
        by_spec[r["specialty_code"]].append(r)
    spec_comp = [
        {
            "specialty_code": sc,
            "name_ar": srows[0]["specialty_name_ar"],
            "name_en": srows[0]["specialty_name_en"],
            **_aggregate_records(srows, days_in_month),
        }
        for sc, srows in sorted(by_spec.items())
    ]

    snapshots = list_snapshots(db, user=user, period_key=None, domain_code="critical_care")
    observations = list_observations(db, user=user, period_key=row[1], domain_code="critical_care", facility_id=facility_id)
    if user.role == "executive":
        observations = [o for o in observations if o["review_status"] == "APPROVED"]

    return {
        **payload,
        "source_mode": "approved_snapshot" if row[2] == "APPROVED" else "draft_snapshot",
        "snapshot": {
            "id": row[0],
            "period_key": row[1],
            "status": row[2],
            "snapshot_sha256": row[3],
            "author_id": row[4],
            "reviewer_id": row[5],
            "approval_comment": row[6],
            "created_at": row[7],
            "approved_at": row[8],
        },
        "summary": summary,
        "by_care_type": {"intensive": intensive_summary, "intermediate": intermediate_summary},
        "facility_comparison": fac_comp,
        "specialty_comparison": spec_comp,
        "occupancy_matrix": _build_occupancy_matrix(leaves),
        "leaf_records": leaves,
        "observations": observations,
        "snapshots": snapshots,
    }


def create_calculation_snapshot(
    db: Any,
    *,
    period_key: str,
    reference_period_key: str | None = None,
    user: User,
    correlation_id: str,
) -> dict[str, Any]:
    """Freeze & SHA-256-seal a deterministic Critical Care calculation snapshot."""
    analytics = build_critical_care_analytics(
        db,
        user=user,
        period_key=period_key,
        reference_period_key=reference_period_key,
    )
    if not analytics["leaf_records"]:
        raise AccessError(422, "no_observations_for_snapshot", "No validated Critical Care observations found for this period.")

    snap_id = str(uuid4())
    created_at = _now_iso()
    # Freeze canonical JSON excluding transient list of sibling snapshots
    frozen_payload = {k: v for k, v in analytics.items() if k != "snapshots"}
    canonical = json.dumps(frozen_payload, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    digest = sha256(canonical.encode("utf-8")).hexdigest()

    db.execute(
        """INSERT INTO calculation_snapshots (
               id, period_key, domain_code, kpi_registry_version,
               source_version_ids_json, reconciliation_state_hash,
               open_reconciliation_count, snapshot_sha256, payload_json,
               status, author_id, created_at
           ) VALUES (?, ?, 'critical_care', ?, ?, ?, ?, ?, ?, 'DRAFT', ?, ?)""",
        (
            snap_id,
            period_key,
            KPI_REGISTRY_VERSION,
            json.dumps(analytics["source_version_ids"]),
            analytics["reconciliation"]["state_hash"],
            int(analytics["reconciliation"]["open_count"]),
            digest,
            canonical,
            user.id,
            created_at,
        ),
    )

    # Materialize leaf KPI results into calculated_kpi_results for relational auditing
    for leaf in analytics["leaf_records"]:
        kpi_tuples = (
            ("CC_ACTIVE_BEDS", leaf["active_beds"], leaf["active_beds"], None),
            ("CC_INACTIVE_BEDS", leaf["inactive_beds"], leaf["inactive_beds"], None),
            ("CC_AVAILABLE_BED_DAYS", leaf["available_bed_days"], leaf["available_bed_days"], None),
            ("CC_TREATMENT_DAYS", leaf["treatment_days"], leaf["treatment_days"], None),
            ("CC_OCCUPANCY_PCT", leaf["weighted_occupancy_pct"], leaf["treatment_days"], leaf["available_bed_days"]),
            ("CC_ADMISSIONS_TOTAL", leaf["total_admissions"], leaf["total_admissions"], None),
            ("CC_DISCHARGES_ALIVE", leaf["discharges_alive"], leaf["discharges_alive"], None),
            ("CC_DEATHS", leaf["deaths"], leaf["deaths"], None),
            ("CC_DISCHARGES_TOTAL", leaf["total_discharges"], leaf["total_discharges"], None),
            ("CC_MORTALITY_RATE_PCT", leaf["mortality_rate_pct"], leaf["deaths"], leaf["total_discharges"]),
            ("CC_ALOS_DAYS", leaf["alos_days"], leaf["treatment_days"], leaf["total_discharges"]),
            ("CC_BED_TURNOVER", leaf["bed_turnover_rate"], leaf["total_discharges"], leaf["active_beds"]),
        )
        prov_json = json.dumps(leaf["provenance"], ensure_ascii=False)
        for kpi_code, val, num_v, den_v in kpi_tuples:
            v_state = (
                "zero_denominator"
                if (val is None and den_v == 0)
                else ("inactive_capacity" if leaf["value_state"] == "inactive_capacity" and kpi_code == "CC_OCCUPANCY_PCT" else ("reported_zero" if val == 0 else "observed"))
            )
            db.execute(
                """INSERT INTO calculated_kpi_results (
                       id, snapshot_id, period_key, facility_id, care_type, specialty_code,
                       kpi_code, numeric_value, numerator, denominator, value_state, anomaly_flag, provenance_json
                   ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    str(uuid4()),
                    snap_id,
                    period_key,
                    leaf["facility_id"],
                    leaf["care_type"],
                    leaf["specialty_code"],
                    kpi_code,
                    val,
                    num_v,
                    den_v,
                    v_state,
                    leaf["anomaly_flag"] if kpi_code == "CC_OCCUPANCY_PCT" else None,
                    prov_json,
                ),
            )

    record(
        db,
        user.id,
        correlation_id,
        "critical_care.snapshot_created",
        object_id=snap_id,
        period_key=period_key,
        open_reconciliation_count=int(analytics["reconciliation"]["open_count"]),
    )
    return {
        "id": snap_id,
        "period_key": period_key,
        "domain_code": "critical_care",
        "status": "DRAFT",
        "snapshot_sha256": digest,
        "open_reconciliation_count": int(analytics["reconciliation"]["open_count"]),
        "author_id": user.id,
        "created_at": created_at,
    }


def list_snapshots(
    db: Any,
    *,
    user: User,
    period_key: str | None = None,
    domain_code: str = "critical_care",
) -> list[dict[str, Any]]:
    clauses = ["domain_code = ?"]
    params: list[Any] = [domain_code]
    if period_key:
        clauses.append("period_key = ?")
        params.append(period_key)
    if user.role == "executive":
        clauses.append("status = 'APPROVED'")
    rows = db.execute(
        f"""SELECT id, period_key, domain_code, kpi_registry_version, status,
                   open_reconciliation_count, snapshot_sha256, author_id,
                   reviewer_id, approval_comment, created_at, approved_at
            FROM calculation_snapshots
            WHERE {' AND '.join(clauses)}
            ORDER BY created_at DESC LIMIT 50""",
        tuple(params),
    ).fetchall()
    return [
        {
            "id": r[0],
            "period_key": r[1],
            "domain_code": r[2],
            "kpi_registry_version": r[3],
            "status": r[4],
            "open_reconciliation_count": int(r[5]),
            "snapshot_sha256": r[6],
            "author_id": r[7],
            "reviewer_id": r[8],
            "approval_comment": r[9],
            "created_at": r[10],
            "approved_at": r[11],
        }
        for r in rows
    ]


def approve_calculation_snapshot(
    db: Any,
    *,
    snapshot_id: str,
    comment: str,
    user: User,
    correlation_id: str,
) -> dict[str, Any]:
    """Two-person approval of a sealed Critical Care snapshot (blocks on open REC-CC-01 conflicts)."""
    if user.role not in ("admin", "reviewer"):
        raise AccessError(403, "reviewer_required", "Only an independent reviewer or administrator can approve snapshots.")
    clean_comment = comment.strip()
    if len(clean_comment) < 4:
        raise AccessError(422, "approval_comment_required", "Provide a clear review comment to approve a snapshot.")

    row = db.execute(
        """SELECT id, period_key, status, open_reconciliation_count, author_id, snapshot_sha256
           FROM calculation_snapshots WHERE id = ?""",
        (snapshot_id,),
    ).fetchone()
    if not row:
        raise AccessError(404, "snapshot_not_found", "Calculation snapshot not found.")
    if row[2] == "APPROVED":
        raise AccessError(409, "snapshot_already_approved", "Snapshot is already approved.")
    if row[4] == user.id:
        raise AccessError(403, "separation_of_duties", "The snapshot author cannot approve their own calculation snapshot.")

    # Block approval while any unresolved REC-CC-01 issue remains for this period (CC-G6)
    live_open = db.execute(
        """SELECT COUNT(*) FROM reconciliation_issues
           WHERE period_key = ? AND domain_code = 'critical_care'
             AND status IN ('OPEN', 'PROPOSED_BY_POLICY', 'PENDING_CLARIFICATION', 'ESCALATED')""",
        (row[1],),
    ).fetchone()[0]
    if int(row[3]) > 0 or int(live_open) > 0:
        raise AccessError(
            409,
            "open_reconciliation_issues",
            "Resolve all OPEN or ESCALATED REC-CC-01 reconciliation issues before approving this snapshot.",
        )

    approved_at = _now_iso()
    # Mark previously approved snapshots for same period/domain superseded
    db.execute(
        """UPDATE calculation_snapshots
           SET status = 'SUPERSEDED'
           WHERE period_key = ? AND domain_code = 'critical_care' AND status = 'APPROVED' AND id != ?""",
        (row[1], snapshot_id),
    )
    db.execute(
        """UPDATE calculation_snapshots
           SET status = 'APPROVED', reviewer_id = ?, approval_comment = ?, approved_at = ?
           WHERE id = ?""",
        (user.id, clean_comment, approved_at, snapshot_id),
    )
    record(
        db,
        user.id,
        correlation_id,
        "critical_care.snapshot_approved",
        object_id=snapshot_id,
        period_key=row[1],
    )
    return {
        "id": snapshot_id,
        "period_key": row[1],
        "status": "APPROVED",
        "snapshot_sha256": row[5],
        "reviewer_id": user.id,
        "approval_comment": clean_comment,
        "approved_at": approved_at,
    }


def create_institutional_observation(
    db: Any,
    *,
    period_key: str,
    category_code: str,
    title_ar: str,
    title_en: str,
    analyst_interpretation: str,
    facility_id: str | None = None,
    care_type: str | None = None,
    specialty_code: str | None = None,
    kpi_code: str | None = None,
    observed_value: float | None = None,
    reference_value: float | None = None,
    provenance: dict[str, Any] | None = None,
    follow_up_action: str | None = None,
    responsible_party: str | None = None,
    prior_occurrences: int = 0,
    origin: str = "analyst",
    user: User,
    correlation_id: str,
) -> dict[str, Any]:
    """Create an evidence-linked observation tagged with one of the 4 official institutional categories."""
    if user.role not in ("admin", "analyst", "reviewer"):
        raise AccessError(403, "staff_required", "Only authorized staff can author institutional observations.")

    try:
        term = resolve_observation_category(category_code)
    except KeyError:
        raise AccessError(422, "invalid_observation_category", "Unsupported observation category.") from None

    for text in (title_ar, title_en, analyst_interpretation):
        bad = find_deprecated_user_facing_terms(text)
        if bad:
            raise AccessError(
                422,
                "deprecated_terminology",
                f"Use official institutional terminology ('الملاحظات' / 'Observations'); deprecated terms found: {', '.join(bad)}.",
            )

    if facility_id:
        require_facility_access(db, user, {facility_id})

    obs_id = str(uuid4())
    now = _now_iso()
    prov = provenance or {"period_key": period_key, "kpi_code": kpi_code}

    db.execute(
        """INSERT INTO institutional_observations (
               id, period_key, domain_code, facility_id, care_type, specialty_code, kpi_code,
               category_code, observed_value, reference_value, title_ar, title_en,
               analyst_interpretation, follow_up_action, responsible_party, prior_occurrences,
               provenance_json, origin, review_status, author_id, created_at, updated_at
           ) VALUES (?, ?, 'critical_care', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'DRAFT', ?, ?, ?)""",
        (
            obs_id,
            period_key,
            facility_id,
            care_type,
            specialty_code,
            kpi_code,
            term.code,
            observed_value,
            reference_value,
            title_ar.strip(),
            title_en.strip(),
            analyst_interpretation.strip(),
            follow_up_action.strip() if follow_up_action else None,
            responsible_party.strip() if responsible_party else None,
            max(0, int(prior_occurrences)),
            json.dumps(prov, ensure_ascii=False),
            origin if origin in ("analyst", "rule_draft", "ai_draft") else "analyst",
            user.id,
            now,
            now,
        ),
    )
    record(
        db,
        user.id,
        correlation_id,
        "critical_care.observation_created",
        object_id=obs_id,
        category_code=term.code,
        period_key=period_key,
    )
    return {
        "id": obs_id,
        "period_key": period_key,
        "domain_code": "critical_care",
        "facility_id": facility_id,
        "care_type": care_type,
        "specialty_code": specialty_code,
        "kpi_code": kpi_code,
        "category_code": term.code,
        "category_label_ar": term.label_ar,
        "category_label_en": term.label_en,
        "status_token": term.status_token,
        "observed_value": observed_value,
        "reference_value": reference_value,
        "title_ar": title_ar.strip(),
        "title_en": title_en.strip(),
        "analyst_interpretation": analyst_interpretation.strip(),
        "follow_up_action": follow_up_action.strip() if follow_up_action else None,
        "responsible_party": responsible_party.strip() if responsible_party else None,
        "prior_occurrences": max(0, int(prior_occurrences)),
        "provenance": prov,
        "origin": origin,
        "review_status": "DRAFT",
        "author_id": user.id,
        "created_at": now,
    }


def list_observations(
    db: Any,
    *,
    user: User,
    period_key: str | None = None,
    domain_code: str = "critical_care",
    facility_id: str | None = None,
    category_code: str | None = None,
) -> list[dict[str, Any]]:
    allowed = None if user.role == "admin" else set(granted_facility_ids(db, user))
    clauses = ["o.domain_code = ?"]
    params: list[Any] = [domain_code]
    if period_key:
        clauses.append("o.period_key = ?")
        params.append(period_key)
    if facility_id:
        clauses.append("o.facility_id = ?")
        params.append(facility_id)
    if category_code:
        clauses.append("o.category_code = ?")
        params.append(resolve_observation_category(category_code).code)
    if user.role == "executive":
        clauses.append("o.review_status = 'APPROVED'")

    rows = db.execute(
        f"""SELECT o.id, o.period_key, o.domain_code, o.facility_id, f.facility_code, f.name_ar, f.name_en,
                   o.care_type, o.specialty_code, o.kpi_code, o.category_code,
                   o.observed_value, o.reference_value, o.title_ar, o.title_en,
                   o.analyst_interpretation, o.facility_clarification, o.follow_up_action,
                   o.responsible_party, o.prior_occurrences, o.provenance_json,
                   o.origin, o.review_status, o.author_id, o.created_at
            FROM institutional_observations AS o
            LEFT JOIN facilities AS f ON f.id = o.facility_id
            WHERE {' AND '.join(clauses)}
            ORDER BY o.created_at DESC LIMIT 100""",
        tuple(params),
    ).fetchall()

    results = []
    for r in rows:
        fid = r[3]
        if fid is not None and allowed is not None and fid not in allowed:
            continue
        term = resolve_observation_category(r[10])
        results.append({
            "id": r[0],
            "period_key": r[1],
            "domain_code": r[2],
            "facility_id": fid,
            "facility_code": r[4],
            "facility_name_ar": r[5],
            "facility_name_en": r[6],
            "care_type": r[7],
            "specialty_code": r[8],
            "kpi_code": r[9],
            "category_code": term.code,
            "category_label_ar": term.label_ar,
            "category_label_en": term.label_en,
            "status_token": term.status_token,
            "observed_value": r[11],
            "reference_value": r[12],
            "title_ar": r[13],
            "title_en": r[14],
            "analyst_interpretation": r[15],
            "facility_clarification": r[16],
            "follow_up_action": r[17],
            "responsible_party": r[18],
            "prior_occurrences": int(r[19]),
            "provenance": json.loads(r[20]),
            "origin": r[21],
            "review_status": r[22],
            "author_id": r[23],
            "created_at": r[24],
        })
    return results


def approve_institutional_observation(
    db: Any,
    *,
    observation_id: str,
    comment: str,
    user: User,
    correlation_id: str,
) -> dict[str, Any]:
    """Approve a draft institutional observation with independent reviewer separation of duties."""
    if user.role not in ("reviewer", "admin"):
        raise AccessError(403, "forbidden", "Only reviewer or admin roles may approve institutional observations.")

    row = db.execute(
        """SELECT id, author_id, review_status, period_key, category_code
           FROM institutional_observations
           WHERE id = ?""",
        (observation_id,),
    ).fetchone()
    if not row:
        raise AccessError(404, "observation_not_found", "Institutional observation not found.")
    if row[1] == user.id:
        raise AccessError(403, "self_approval_forbidden", "Observation author cannot self-approve.")
    if row[2] == "APPROVED":
        return {"id": row[0], "review_status": "APPROVED", "reviewer_id": user.id}

    now = _now_iso()
    db.execute(
        """UPDATE institutional_observations
           SET review_status = 'APPROVED', reviewer_id = ?, updated_at = ?
           WHERE id = ?""",
        (user.id, now, observation_id),
    )
    record(
        db,
        user.id,
        correlation_id,
        "critical_care.observation_approved",
        object_id=observation_id,
        period_key=row[3],
        category_code=row[4],
        comment=comment.strip(),
    )
    return {"id": row[0], "review_status": "APPROVED", "reviewer_id": user.id, "approved_at": now}
