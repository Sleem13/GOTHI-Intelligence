"""Governed cross-source reconciliation foundation supporting REC-CC-01.

Compares competing observations from two registered source versions, records original
values, cell references, signed & relative differences, configurable source priority,
manual reviewer decisions with mandatory rationale, and append-only revision history.
Never silently overwrites conflicting observations.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from typing import Any
from uuid import uuid4

from .audit import record
from .identity import AccessError, User
from .institutional_registry import granted_facility_ids, require_facility_access

VERIFIED_CC_POLICY = "master_authoritative_critical_care"


def _now_iso() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def _load_comparable_observations(
    db: Any,
    *,
    source_version_id: str,
    period_key: str,
    domain_code: str,
) -> dict[tuple, dict[str, Any]]:
    """Load non-subtotal specialty_detail observations keyed by reconciliation grain."""
    rows = db.execute(
        """SELECT v.id, v.raw_observation_id, v.facility_id, v.reporting_group_id,
                  v.care_type, v.specialty_code, v.coverage_code, v.metric_key,
                  v.numeric_value, v.value_state, v.validation_status,
                  r.sheet_name, r.row_index, r.col_index, r.cell_ref, r.raw_text, r.formula_text
           FROM validated_observations AS v
           JOIN raw_observations AS r ON r.id = v.raw_observation_id
           WHERE v.source_version_id = ?
             AND v.period_key = ?
             AND v.domain_code = ?
             AND v.row_grain = 'specialty_detail'
             AND r.is_subtotal = 0
             AND v.facility_id IS NOT NULL
             AND v.specialty_code IS NOT NULL""",
        (source_version_id, period_key, domain_code),
    ).fetchall()

    result: dict[tuple, dict[str, Any]] = {}
    for row in rows:
        key = (row[2], row[4], row[5], row[6], row[7])  # facility, care_type, specialty, coverage, metric
        result[key] = {
            "val_id": row[0],
            "raw_id": row[1],
            "facility_id": row[2],
            "reporting_group_id": row[3],
            "care_type": row[4],
            "specialty_code": row[5],
            "coverage_code": row[6],
            "metric_key": row[7],
            "numeric_value": row[8],
            "value_state": row[9],
            "validation_status": row[10],
            "ref": {
                "source_version_id": source_version_id,
                "sheet_name": row[11],
                "row_index": row[12],
                "col_index": row[13],
                "cell_ref": row[14],
                "raw_text": row[15],
                "formula_text": row[16],
                "value_state": row[9],
            },
        }
    return result


def run_reconciliation(
    db: Any,
    *,
    period_key: str,
    domain_code: str = "critical_care",
    source_a_version_id: str,
    source_b_version_id: str,
    source_priority_policy: str | None = None,
    user: User,
    correlation_id: str,
) -> dict[str, Any]:
    """Execute deterministic cross-source reconciliation (REC-CC-01) without silent overwrites."""
    if source_a_version_id == source_b_version_id:
        raise AccessError(422, "same_source_version", "Provide two distinct source document versions to reconcile.")

    # Verify both source versions exist
    ver_a = db.execute(
        "SELECT v.id, d.template_family FROM source_document_versions AS v "
        "JOIN source_documents AS d ON d.id = v.source_document_id WHERE v.id = ?",
        (source_a_version_id,),
    ).fetchone()
    ver_b = db.execute(
        "SELECT v.id, d.template_family FROM source_document_versions AS v "
        "JOIN source_documents AS d ON d.id = v.source_document_id WHERE v.id = ?",
        (source_b_version_id,),
    ).fetchone()
    if not ver_a or not ver_b:
        raise AccessError(404, "source_version_not_found", "One or both source document versions were not found.")

    obs_a = _load_comparable_observations(db, source_version_id=source_a_version_id, period_key=period_key, domain_code=domain_code)
    obs_b = _load_comparable_observations(db, source_version_id=source_b_version_id, period_key=period_key, domain_code=domain_code)

    touched_facilities = {k[0] for k in obs_a} | {k[0] for k in obs_b}
    require_facility_access(db, user, touched_facilities)

    # Scoped source-authority rule: Master workbook authority applies ONLY to verified Critical Care scope!
    if source_priority_policy is None:
        if domain_code == "critical_care" and ver_a[1] == "master_statistical_workbook":
            policy = VERIFIED_CC_POLICY
        else:
            policy = "manual_only"
    else:
        policy = source_priority_policy

    if policy == VERIFIED_CC_POLICY and (domain_code != "critical_care" or ver_a[1] != "master_statistical_workbook"):
        raise AccessError(
            422,
            "policy_out_of_scope",
            "Master workbook source authority is verified ONLY for Critical Care when source_a is master_statistical_workbook.",
        )

    rule_id = "REC-CC-01" if domain_code == "critical_care" else f"REC-{domain_code.upper()}-01"
    recommended = "source_a" if policy == VERIFIED_CC_POLICY else "manual_only"
    initial_status = "PROPOSED_BY_POLICY" if recommended == "source_a" else "OPEN"

    # Supersede older unresolved issues for the same period + rule
    db.execute(
        "UPDATE reconciliation_issues SET status = 'SUPERSEDED' "
        "WHERE period_key = ? AND rule_id = ? AND status IN ('OPEN', 'PROPOSED_BY_POLICY', 'PENDING_CLARIFICATION')",
        (period_key, rule_id),
    )

    now = _now_iso()
    matched = 0
    conflicts_created = 0
    issue_ids: list[str] = []

    all_keys = sorted(set(obs_a) | set(obs_b), key=lambda k: tuple("" if x is None else str(x) for x in k))
    for key in all_keys:
        a = obs_a.get(key)
        b = obs_b.get(key)
        fac_id, care_type, spec_code, cov_code, metric_key = key

        if a is not None and b is not None:
            va, vb = a["numeric_value"], b["numeric_value"]
            if va is not None and vb is not None:
                if abs(va - vb) <= 1e-6:
                    matched += 1
                    continue
                conflict_type = "value_conflict"
                abs_diff = round(vb - va, 4)
                rel_diff = round((vb - va) / va * 100.0, 2) if va != 0 else None
            elif a["value_state"] == b["value_state"]:
                matched += 1
                continue
            else:
                conflict_type = "state_conflict"
                abs_diff = None
                rel_diff = None
        else:
            # Skip metrics that only exist in one template's schema (e.g., coverage-level treatment days in Master vs total in CC Analysis)
            if a is not None and b is None and cov_code is not None and metric_key != "admissions":
                continue
            # Skip blank/NA template cells in Master when that specialty/care_type is absent from secondary analytical sheet
            if a is not None and b is None and a["value_state"] in {"missing", "not_applicable"}:
                continue
            if b is not None and a is None and b["value_state"] in {"missing", "not_applicable"}:
                continue
            conflict_type = "presence_conflict"
            va = a["numeric_value"] if a else None
            vb = b["numeric_value"] if b else None
            abs_diff = None
            rel_diff = None

        issue_id = str(uuid4())
        issue_ids.append(issue_id)
        conflicts_created += 1
        db.execute(
            """INSERT INTO reconciliation_issues (
                   id, period_key, rule_id, facility_id, reporting_group_id, domain_code, care_type,
                   specialty_code, coverage_code, metric_key, conflict_type,
                   source_a_obs_id, source_b_obs_id, source_a_ref_json, source_b_ref_json,
                   value_a, value_b, abs_diff, rel_diff_pct,
                   source_priority_policy, policy_recommended_source, status,
                   selected_source, approved_value, revision_no, created_at, resolved_at
               ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, NULL, NULL, 1, ?, NULL)""",
            (
                issue_id, period_key, rule_id, fac_id,
                (a["reporting_group_id"] if a else b["reporting_group_id"]),
                domain_code, care_type, spec_code, cov_code, metric_key, conflict_type,
                (a["raw_id"] if a else None), (b["raw_id"] if b else None),
                json.dumps(a["ref"] if a else {}, ensure_ascii=False),
                json.dumps(b["ref"] if b else {}, ensure_ascii=False),
                va, vb, abs_diff, rel_diff,
                policy, recommended, initial_status, now,
            ),
        )
        if recommended == "source_a" and a is not None:
            db.execute(
                """INSERT INTO reconciliation_decisions
                   (reconciliation_issue_id, revision_no, actor_id, action, selected_source, selected_value, reason, decided_at)
                   VALUES (?, 1, ?, 'propose', 'source_a', ?, ?, ?)""",
                (issue_id, user.id, va, "Proposed by REC-CC-01: Master Statistical Workbook authoritative for Critical Care.", now),
            )

    record(
        db, user.id, correlation_id, "reconciliation.executed", f"{period_key}:{rule_id}",
        matched=matched, conflicts=conflicts_created, policy=policy,
    )
    return {
        "period_key": period_key,
        "domain_code": domain_code,
        "rule_id": rule_id,
        "source_priority_policy": policy,
        "matched_count": matched,
        "conflicts_created": conflicts_created,
        "issue_ids": issue_ids,
    }


def list_reconciliation_issues(
    db: Any,
    *,
    user: User,
    period_key: str | None = None,
    status: str | None = None,
    facility_id: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> dict[str, Any]:
    allowed = set(granted_facility_ids(db, user))
    if not allowed:
        return {"items": [], "total": 0, "limit": limit, "offset": offset}
    if facility_id and user.role != "admin" and facility_id not in allowed:
        raise AccessError(403, "facility_scope_denied", "You do not have access to this facility.")

    clauses = []
    params: list[Any] = []
    if user.role != "admin":
        placeholders = ",".join("?" for _ in allowed)
        clauses.append(f"facility_id IN ({placeholders})")
        params.extend(sorted(allowed))
    if period_key:
        clauses.append("period_key = ?")
        params.append(period_key)
    if status:
        clauses.append("status = ?")
        params.append(status)
    if facility_id:
        clauses.append("facility_id = ?")
        params.append(facility_id)

    where = (" WHERE " + " AND ".join(clauses)) if clauses else ""
    total = db.execute("SELECT COUNT(*) FROM reconciliation_issues" + where, params).fetchone()[0]
    rows = db.execute(
        f"""SELECT id, period_key, rule_id, facility_id, domain_code, care_type, specialty_code,
                   coverage_code, metric_key, conflict_type, source_a_ref_json, source_b_ref_json,
                   value_a, value_b, abs_diff, rel_diff_pct, source_priority_policy,
                   policy_recommended_source, status, selected_source, approved_value,
                   revision_no, created_at, resolved_at
            FROM reconciliation_issues{where}
            ORDER BY created_at DESC, id DESC LIMIT ? OFFSET ?""",
        (*params, limit, offset),
    ).fetchall()
    items = [
        {
            "id": r[0], "period_key": r[1], "rule_id": r[2], "facility_id": r[3],
            "domain_code": r[4], "care_type": r[5], "specialty_code": r[6],
            "coverage_code": r[7], "metric_key": r[8], "conflict_type": r[9],
            "source_a_ref": json.loads(r[10]), "source_b_ref": json.loads(r[11]),
            "value_a": r[12], "value_b": r[13], "abs_diff": r[14], "rel_diff_pct": r[15],
            "source_priority_policy": r[16], "policy_recommended_source": r[17],
            "status": r[18], "selected_source": r[19], "approved_value": r[20],
            "revision_no": r[21], "created_at": r[22], "resolved_at": r[23],
        }
        for r in rows
    ]
    return {"items": items, "total": total, "limit": limit, "offset": offset}


def get_reconciliation_issue(db: Any, issue_id: str, user: User) -> dict[str, Any]:
    row = db.execute(
        """SELECT id, period_key, rule_id, facility_id, domain_code, care_type, specialty_code,
                  coverage_code, metric_key, conflict_type, source_a_ref_json, source_b_ref_json,
                  value_a, value_b, abs_diff, rel_diff_pct, source_priority_policy,
                  policy_recommended_source, status, selected_source, approved_value,
                  revision_no, created_at, resolved_at
           FROM reconciliation_issues WHERE id = ?""",
        (issue_id,),
    ).fetchone()
    if not row:
        raise AccessError(404, "reconciliation_issue_not_found", "Reconciliation issue not found.")
    if row[3]:
        require_facility_access(db, user, [row[3]])

    decisions = db.execute(
        """SELECT d.id, d.revision_no, d.actor_id, u.username, d.action,
                  d.selected_source, d.selected_value, d.reason, d.decided_at
           FROM reconciliation_decisions AS d
           JOIN users AS u ON u.id = d.actor_id
           WHERE d.reconciliation_issue_id = ? ORDER BY d.id ASC""",
        (issue_id,),
    ).fetchall()

    return {
        "id": row[0], "period_key": row[1], "rule_id": row[2], "facility_id": row[3],
        "domain_code": row[4], "care_type": row[5], "specialty_code": row[6],
        "coverage_code": row[7], "metric_key": row[8], "conflict_type": row[9],
        "source_a_ref": json.loads(row[10]), "source_b_ref": json.loads(row[11]),
        "value_a": row[12], "value_b": row[13], "abs_diff": row[14], "rel_diff_pct": row[15],
        "source_priority_policy": row[16], "policy_recommended_source": row[17],
        "status": row[18], "selected_source": row[19], "approved_value": row[20],
        "revision_no": row[21], "created_at": row[22], "resolved_at": row[23],
        "decisions": [
            {
                "id": d[0], "revision_no": d[1], "actor_id": d[2], "actor_username": d[3],
                "action": d[4], "selected_source": d[5], "selected_value": d[6],
                "reason": d[7], "decided_at": d[8],
            }
            for d in decisions
        ],
    }


def decide_reconciliation_issue(
    db: Any,
    *,
    issue_id: str,
    action: str,
    reason: str,
    manual_value: float | None,
    user: User,
    correlation_id: str,
) -> dict[str, Any]:
    """Record a governed reviewer decision with mandatory rationale and append-only audit."""
    if not reason or not reason.strip():
        raise AccessError(422, "reason_required", "A decision reason is mandatory for reconciliation actions.")

    row = db.execute(
        "SELECT facility_id, value_a, value_b, policy_recommended_source, status, revision_no, "
        "source_a_obs_id, source_b_obs_id FROM reconciliation_issues WHERE id = ?",
        (issue_id,),
    ).fetchone()
    if not row:
        raise AccessError(404, "reconciliation_issue_not_found", "Reconciliation issue not found.")
    fac_id, val_a, val_b, rec_src, current_status, rev_no, obs_a_id, obs_b_id = row
    if fac_id:
        require_facility_access(db, user, [fac_id])
    if current_status == "SUPERSEDED":
        raise AccessError(409, "issue_superseded", "Cannot decide a superseded reconciliation issue.")

    selected_source: str | None = None
    approved_value: float | None = None
    new_status = current_status
    resolved_at: str | None = None
    now = _now_iso()

    if action == "select_a" or (action == "approve" and rec_src == "source_a"):
        selected_source = "source_a"
        approved_value = val_a
        new_status = "RESOLVED"
        resolved_at = now
    elif action == "select_b" or (action == "approve" and rec_src == "source_b"):
        selected_source = "source_b"
        approved_value = val_b
        new_status = "RESOLVED"
        resolved_at = now
    elif action == "manual_override":
        if manual_value is None or manual_value < 0:
            raise AccessError(422, "invalid_manual_value", "Manual override requires a non-negative numeric value.")
        selected_source = "manual_override"
        approved_value = float(manual_value)
        new_status = "RESOLVED"
        resolved_at = now
    elif action == "clarify":
        new_status = "PENDING_CLARIFICATION"
    elif action == "escalate":
        new_status = "ESCALATED"
    else:
        raise AccessError(422, "invalid_reconciliation_action", f"Unsupported action '{action}' for current policy recommendation.")

    next_rev = int(rev_no) + 1
    db.execute(
        """UPDATE reconciliation_issues
           SET status = ?, selected_source = ?, approved_value = ?, revision_no = ?, resolved_at = ?
           WHERE id = ?""",
        (new_status, selected_source, approved_value, next_rev, resolved_at, issue_id),
    )
    db.execute(
        """INSERT INTO reconciliation_decisions
           (reconciliation_issue_id, revision_no, actor_id, action, selected_source, selected_value, reason, decided_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
        (issue_id, next_rev, user.id, action, selected_source, approved_value, reason.strip(), now),
    )

    # Mark winning validated_observation as authoritative WITHOUT modifying raw_observations!
    if new_status == "RESOLVED":
        if selected_source == "source_a" and obs_a_id:
            db.execute(
                "UPDATE validated_observations SET is_authoritative = 1, approved_by = ?, approved_at = ? WHERE raw_observation_id = ?",
                (user.id, now, obs_a_id),
            )
            if obs_b_id:
                db.execute("UPDATE validated_observations SET is_authoritative = 0 WHERE raw_observation_id = ?", (obs_b_id,))
        elif selected_source == "source_b" and obs_b_id:
            db.execute(
                "UPDATE validated_observations SET is_authoritative = 1, approved_by = ?, approved_at = ? WHERE raw_observation_id = ?",
                (user.id, now, obs_b_id),
            )
            if obs_a_id:
                db.execute("UPDATE validated_observations SET is_authoritative = 0 WHERE raw_observation_id = ?", (obs_a_id,))

    record(
        db, user.id, correlation_id, "reconciliation.decided", issue_id,
        decision_action=action, status=new_status, revision=next_rev, selected_source=selected_source,
    )
    return get_reconciliation_issue(db, issue_id, user)


def inspect_cell_evidence(
    db: Any,
    *,
    user: User,
    period_key: str,
    facility_id: str | None = None,
    care_type: str | None = None,
    specialty_code: str | None = None,
    metric_key: str | None = None,
    limit: int = 50,
) -> dict[str, Any]:
    """Retrieve cell-level source lineage (document, version, worksheet, row/col, cell_ref, raw text)."""
    allowed = None if user.role == "admin" else set(granted_facility_ids(db, user))
    if facility_id and allowed is not None and facility_id not in allowed:
        raise AccessError(403, "facility_scope_denied", "You do not have access to this facility.")
    if allowed is not None and not allowed:
        return {"period_key": period_key, "items": [], "total": 0}

    clauses = ["v.period_key = ?", "v.domain_code = 'critical_care'"]
    params: list[Any] = [period_key]
    if facility_id:
        clauses.append("v.facility_id = ?")
        params.append(facility_id)
    elif allowed is not None:
        ph = ",".join("?" for _ in allowed)
        clauses.append(f"v.facility_id IN ({ph})")
        params.extend(sorted(allowed))
    if care_type and care_type != "all":
        clauses.append("v.care_type = ?")
        params.append(care_type)
    if specialty_code:
        clauses.append("v.specialty_code = ?")
        params.append(specialty_code)
    if metric_key:
        clauses.append("v.metric_key = ?")
        params.append(metric_key)

    where = " WHERE " + " AND ".join(clauses)
    total = int(
        db.execute(
            f"SELECT COUNT(*) FROM validated_observations AS v{where}",
            tuple(params),
        ).fetchone()[0]
    )
    rows = db.execute(
        f"""SELECT v.id, v.facility_id, f.facility_code, f.name_ar, v.period_key,
                   v.care_type, v.specialty_code, v.coverage_code, v.metric_key,
                   v.numeric_value, v.value_state, v.is_authoritative, v.validation_status,
                   sd.id, sd.logical_key, sd.template_family, sdv.id, sdv.version_no,
                   r.sheet_name, r.row_index, r.col_index, r.cell_ref, r.raw_text, r.formula_text
            FROM validated_observations AS v
            JOIN raw_observations AS r ON r.id = v.raw_observation_id
            JOIN source_document_versions AS sdv ON sdv.id = v.source_version_id
            JOIN source_documents AS sd ON sd.id = sdv.source_document_id
            LEFT JOIN facilities AS f ON f.id = v.facility_id
            {where}
            ORDER BY f.facility_code ASC, v.care_type ASC, v.specialty_code ASC, v.metric_key ASC
            LIMIT ?""",
        (*params, limit),
    ).fetchall()

    items = [
        {
            "validated_observation_id": r[0],
            "facility_id": r[1],
            "facility_code": r[2],
            "facility_name_ar": r[3],
            "period_key": r[4],
            "care_type": r[5],
            "specialty_code": r[6],
            "coverage_code": r[7],
            "metric_key": r[8],
            "numeric_value": r[9],
            "value_state": r[10],
            "is_authoritative": bool(r[11]),
            "validation_status": r[12],
            "source_document_id": r[13],
            "logical_key": r[14],
            "template_family": r[15],
            "source_version_id": r[16],
            "version_no": int(r[17]),
            "sheet_name": r[18],
            "row_index": int(r[19]),
            "col_index": int(r[20]),
            "cell_ref": r[21],
            "raw_text": r[22],
            "formula_text": r[23],
        }
        for r in rows
    ]
    return {"period_key": period_key, "items": items, "total": total}


def diagnose_reconciliation_discrepancies(
    db: Any,
    *,
    user: User,
    period_key: str,
    facility_id: str | None = None,
    domain_code: str = "critical_care",
) -> dict[str, Any]:
    """Produce structured analyst-grade DiscrepancyAssessment records without mutating raw sources."""
    listed = list_reconciliation_issues(
        db,
        user=user,
        period_key=period_key,
        facility_id=facility_id,
        limit=50,
        offset=0,
    )
    issues = [it for it in listed["items"] if it.get("domain_code") == domain_code]

    fac_names: dict[str, tuple[str, str]] = {
        r[0]: (r[1], r[2])
        for r in db.execute("SELECT id, facility_code, name_ar FROM facilities").fetchall()
    }
    kpi_defs: dict[str, dict[str, Any]] = {
        r[0]: {"kpi_code": r[0], "name_ar": r[1], "name_en": r[2], "formula": r[3], "version": r[4]}
        for r in db.execute(
            "SELECT kpi_code, name_ar, name_en, numerator_expr, version FROM kpi_definitions_v2 WHERE domain_code = ?",
            (domain_code,),
        ).fetchall()
    }
    metric_to_kpi = {
        "active_beds": "CC_ACTIVE_BEDS",
        "inactive_beds": "CC_INACTIVE_BEDS",
        "treatment_days": "CC_TREATMENT_DAYS",
        "admissions": "CC_ADMISSIONS_TOTAL",
        "discharges_alive": "CC_DISCHARGES_ALIVE",
        "deaths": "CC_DEATHS",
    }

    assessments: list[dict[str, Any]] = []
    for iss in issues:
        issue_id = iss["id"]
        fid = iss.get("facility_id")
        fcode, fname_ar = fac_names.get(str(fid), (str(fid or "UNKNOWN"), str(fid or "")))
        ref_a = iss.get("source_a_ref") or {}
        ref_b = iss.get("source_b_ref") or {}

        # Resolve source document metadata for both references
        doc_ids: list[str] = []
        worksheets: list[str] = []
        cell_refs: list[dict[str, Any]] = []
        for label, ref in (("source_a", ref_a), ("source_b", ref_b)):
            if not ref:
                continue
            svid = ref.get("source_version_id")
            doc_id = None
            tmpl = None
            if svid:
                srow = db.execute(
                    "SELECT sd.id, sd.template_family FROM source_documents AS sd "
                    "JOIN source_document_versions AS sdv ON sdv.source_document_id = sd.id "
                    "WHERE sdv.id = ?",
                    (svid,),
                ).fetchone()
                if srow:
                    doc_id, tmpl = srow[0], srow[1]
                    doc_ids.append(doc_id)
            if ref.get("sheet_name"):
                worksheets.append(str(ref["sheet_name"]))
            cell_refs.append({
                "source_role": label,
                "source_document_id": doc_id,
                "source_version_id": svid,
                "template_family": tmpl,
                "sheet_name": ref.get("sheet_name"),
                "row_index": ref.get("row_index"),
                "col_index": ref.get("col_index"),
                "cell_ref": ref.get("cell_ref"),
                "raw_text": ref.get("raw_text"),
                "value_state": ref.get("value_state"),
            })

        decisions = [
            {
                "revision_no": int(d[0]),
                "action": d[1],
                "selected_source": d[2],
                "selected_value": d[3],
                "reason": d[4],
                "decided_at": d[5],
            }
            for d in db.execute(
                "SELECT revision_no, action, selected_source, selected_value, reason, decided_at "
                "FROM reconciliation_decisions WHERE reconciliation_issue_id = ? ORDER BY revision_no ASC",
                (issue_id,),
            ).fetchall()
        ]

        op_events = [
            {
                "id": e[0],
                "event_type": e[1],
                "summary_ar": e[2],
                "summary_en": e[3],
                "documented_source_ref": e[4],
            }
            for e in db.execute(
                "SELECT id, event_type, summary_ar, summary_en, documented_source_ref "
                "FROM operational_context_events WHERE facility_id = ? AND period_key = ?",
                (fid, period_key),
            ).fetchall()
        ] if fid else []

        hist_corrs = [
            {
                "id": c[0],
                "correction_type": c[1],
                "correction_reason": c[2],
                "policy_reference": c[3],
                "created_at": c[4],
            }
            for c in db.execute(
                "SELECT id, correction_type, correction_reason, policy_reference, created_at "
                "FROM analyst_corrections WHERE facility_id = ? ORDER BY created_at DESC LIMIT 5",
                (fid,),
            ).fetchall()
        ] if fid else []

        mapped_kpi = metric_to_kpi.get(iss["metric_key"], "")
        mdef = kpi_defs.get(mapped_kpi, {"metric_key": iss["metric_key"], "version": "v1.0-provisional"})
        policy = iss.get("source_priority_policy") or "manual_only"
        rec_src = iss.get("policy_recommended_source") or "manual_only"
        val_a = iss.get("value_a")
        val_b = iss.get("value_b")

        if iss["status"] == "RESOLVED":
            prop_res = f"resolved_{iss.get('selected_source') or rec_src}"
            prop_val = iss.get("approved_value")
            act_ar = "تم الحسم وتوثيق القيمة المعتمدة في سجل القرارات دون تعديل المصدر الخام."
            act_en = "Resolved and recorded in append-only decision history without mutating raw observations."
            out_status = "RESOLVED"
        elif policy == VERIFIED_CC_POLICY and rec_src == "source_a" and val_a is not None:
            prop_res = "select_source_a_master_authoritative"
            prop_val = val_a
            act_ar = (
                f"اعتماد القيمة من المصدر المرجعي الرئيسي (الإحصاء الشهري: {val_a}) مع الاحتفاظ بقيمة الملف الموازي ({val_b}) في سجل الفروق، "
                "أو طلب إفادة المنشأة إذا تكرر الفارق."
            )
            act_en = (
                f"Confirm primary Master Statistical Workbook value ({val_a}) under REC-CC-01 while retaining competing value ({val_b}) for audit."
            )
            out_status = "PROPOSED_BY_POLICY"
        else:
            prop_res = "manual_clarification_required"
            prop_val = None
            act_ar = "مراجعة الخلية المصدرية وطلب إيضاح رسمي من المنشأة لحسم الفارق؛ يظل البند موقوفاً لحين التأكيد البشري."
            act_en = "Inspect source cell lineage and request facility clarification; item remains abstained pending confirmation."
            out_status = "ABSTAINED_PENDING_CLARIFICATION"

        assessments.append({
            "issue_id": issue_id,
            "discrepancy_type": iss["conflict_type"],
            "facility_id": fid,
            "facility_code": fcode,
            "facility_name_ar": fname_ar,
            "period_key": period_key,
            "care_type": iss.get("care_type"),
            "specialty_code": iss.get("specialty_code"),
            "metric_key": iss["metric_key"],
            "competing_values": {"source_a": val_a, "source_b": val_b},
            "calculated_difference": iss.get("abs_diff"),
            "relative_diff_pct": iss.get("rel_diff_pct"),
            "source_document_ids": list(dict.fromkeys(doc_ids)),
            "worksheets": list(dict.fromkeys(worksheets)),
            "cell_references": cell_refs,
            "metric_definition": mdef,
            "applicable_policy": policy,
            "proposed_resolution": prop_res,
            "proposed_value": prop_val,
            "supporting_evidence": cell_refs,
            "historical_corrections": hist_corrs,
            "documented_explanations": op_events,
            "historical_decisions": decisions,
            "required_analyst_action_ar": act_ar,
            "required_analyst_action_en": act_en,
            "status": out_status,
        })

    return {
        "period_key": period_key,
        "domain_code": domain_code,
        "total_issues": len(assessments),
        "open_or_proposed": sum(1 for a in assessments if a["status"] != "RESOLVED"),
        "resolved": sum(1 for a in assessments if a["status"] == "RESOLVED"),
        "assessments": assessments,
    }
