"""Phase 1B Non-Destructive Analyst Findings & Correction Persistence (v8)."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from typing import Any
from uuid import uuid4

from .agent_contracts import (
    AnalystCorrectionRecord,
    AnalystCorrectionRequest,
    StructuredAnalyticalFinding,
)
from .audit import record
from .identity import STAFF, WRITE, AccessError, User, permit
from .institutional_registry import granted_facility_ids, require_facility_access


def _now_iso() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def persist_task_findings(
    db: Any,
    *,
    task_id: str,
    snapshot_id: str | None,
    structured_findings: tuple[StructuredAnalyticalFinding, ...],
) -> None:
    """Persist structured Phase 1B analytical findings for an executed agent task."""
    if not structured_findings:
        return
    now = _now_iso()
    db.execute("DELETE FROM analytical_findings WHERE task_id = ?", (task_id,))
    for f in structured_findings:
        db.execute(
            """INSERT INTO analytical_findings (
                   id, task_id, snapshot_id, facility_id, facility_code, period_key,
                   medical_service_code, care_type, specialty_code, metric_id,
                   verified_value, unit, baseline_period_key, baseline_value,
                   change_direction, change_magnitude_pct, finding_category,
                   analytical_classification, significance_level,
                   clinical_context_ar, clinical_context_en,
                   operational_context_ar, operational_context_en,
                   documented_cause_ar, documented_cause_en,
                   priority_code, operational_input_category,
                   source_evidence_ids_json, cell_evidence_json, policy_version,
                   review_status, suggested_action_ar, suggested_action_en,
                   uncertainty_or_abstention_reason, narrative_ar, narrative_en,
                   version_no, created_at, updated_at
               ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                f"{task_id}:{f.finding_id}",
                task_id,
                snapshot_id,
                f.facility_id,
                f.facility_code,
                f.reporting_period,
                f.medical_service,
                f.care_type,
                f.specialty_code,
                f.metric_id,
                f.verified_value,
                f.unit,
                f.comparison_baseline_period,
                f.comparison_baseline_value,
                f.change_direction,
                f.change_magnitude_pct,
                f.finding_category,
                f.analytical_classification,
                f.analytical_significance,
                f.clinical_context,
                f.clinical_context_en,
                f.operational_context,
                f.operational_context_en,
                f.documented_cause_ar,
                f.documented_cause_en,
                f.institutional_priority,
                f.relevant_operational_input,
                json.dumps(list(f.source_evidence_ids), ensure_ascii=False),
                json.dumps(list(f.cell_evidence), ensure_ascii=False),
                f.policy_version,
                f.analyst_review_status,
                f.suggested_action_ar,
                f.suggested_action_en,
                f.uncertainty_or_abstention_reason,
                f.narrative_ar,
                f.narrative_en,
                f.version_no,
                now,
                now,
            ),
        )


def _row_to_finding_dict(row: Any) -> dict[str, Any]:
    return {
        "id": row[0],
        "finding_id": row[0].split(":", 1)[1] if ":" in row[0] else row[0],
        "task_id": row[1],
        "snapshot_id": row[2],
        "facility_id": row[3],
        "facility_code": row[4],
        "reporting_period": row[5],
        "medical_service": row[6],
        "care_type": row[7],
        "specialty_code": row[8],
        "metric_id": row[9],
        "verified_value": row[10],
        "unit": row[11],
        "comparison_baseline_period": row[12],
        "comparison_baseline_value": row[13],
        "change_direction": row[14],
        "change_magnitude_pct": row[15],
        "finding_category": row[16],
        "analytical_classification": row[17],
        "analytical_significance": row[18],
        "clinical_context": row[19],
        "clinical_context_en": row[20],
        "operational_context": row[21],
        "operational_context_en": row[22],
        "documented_cause_ar": row[23],
        "documented_cause_en": row[24],
        "institutional_priority": row[25],
        "relevant_operational_input": row[26],
        "source_evidence_ids": json.loads(row[27] or "[]"),
        "cell_evidence": json.loads(row[28] or "[]"),
        "policy_version": row[29],
        "analyst_review_status": row[30],
        "suggested_action_ar": row[31],
        "suggested_action_en": row[32],
        "uncertainty_or_abstention_reason": row[33],
        "narrative_ar": row[34],
        "narrative_en": row[35],
        "version_no": int(row[36]),
        "created_at": row[37],
        "updated_at": row[38],
    }


_FINDING_SELECT = """SELECT id, task_id, snapshot_id, facility_id, facility_code, period_key,
                           medical_service_code, care_type, specialty_code, metric_id,
                           verified_value, unit, baseline_period_key, baseline_value,
                           change_direction, change_magnitude_pct, finding_category,
                           analytical_classification, significance_level,
                           clinical_context_ar, clinical_context_en,
                           operational_context_ar, operational_context_en,
                           documented_cause_ar, documented_cause_en,
                           priority_code, operational_input_category,
                           source_evidence_ids_json, cell_evidence_json, policy_version,
                           review_status, suggested_action_ar, suggested_action_en,
                           uncertainty_or_abstention_reason, narrative_ar, narrative_en,
                           version_no, created_at, updated_at
                    FROM analytical_findings"""


def list_task_findings(db: Any, *, user: User, task_id: str) -> list[dict[str, Any]]:
    trow = db.execute("SELECT actor_id FROM agent_tasks WHERE id = ?", (task_id,)).fetchone()
    if not trow:
        raise AccessError(404, "agent_task_not_found", "Agent task not found.")
    if user.role != "admin" and trow[0] != user.id:
        raise AccessError(404, "agent_task_not_found", "Agent task not found.")
    rows = db.execute(
        _FINDING_SELECT + " WHERE task_id = ? ORDER BY created_at ASC, id ASC",
        (task_id,),
    ).fetchall()
    allowed = None if user.role == "admin" else set(granted_facility_ids(db, user))
    out: list[dict[str, Any]] = []
    for r in rows:
        fid = r[3]
        if allowed is not None and fid and fid not in allowed:
            continue
        out.append(_row_to_finding_dict(r))
    return out


def record_analyst_correction(
    db: Any,
    *,
    finding_id: str,
    body: AnalystCorrectionRequest,
    user: User,
    correlation_id: str,
) -> AnalystCorrectionRecord:
    """Record a versioned, non-destructive analyst correction without promoting to global policy."""
    permit(user, *STAFF)
    if user.role not in {"admin", "analyst", "reviewer"}:
        raise AccessError(403, "insufficient_role", "Only analysts or reviewers may record corrections.")

    row = db.execute(_FINDING_SELECT + " WHERE id = ?", (finding_id,)).fetchone()
    if not row:
        raise AccessError(404, "finding_not_found", "Analytical finding not found.")
    original = _row_to_finding_dict(row)
    fac_id = original.get("facility_id")
    if fac_id:
        require_facility_access(db, user, {fac_id})

    updated = dict(original)
    if body.corrected_category is not None:
        updated["finding_category"] = body.corrected_category
    if body.corrected_classification is not None:
        updated["analytical_classification"] = body.corrected_classification
    if body.corrected_narrative_ar is not None:
        updated["narrative_ar"] = body.corrected_narrative_ar
    if body.corrected_narrative_en is not None:
        updated["narrative_en"] = body.corrected_narrative_en
    if body.corrected_priority is not None:
        updated["institutional_priority"] = body.corrected_priority
    if body.corrected_input_category is not None:
        updated["relevant_operational_input"] = body.corrected_input_category
    if body.corrected_suggested_action_ar is not None:
        updated["suggested_action_ar"] = body.corrected_suggested_action_ar

    next_ver = int(original["version_no"]) + 1
    now = _now_iso()
    updated["version_no"] = next_ver
    updated["analyst_review_status"] = "CORRECTED"
    updated["updated_at"] = now

    db.execute(
        """UPDATE analytical_findings
           SET finding_category = ?, analytical_classification = ?, narrative_ar = ?,
               narrative_en = ?, priority_code = ?, operational_input_category = ?,
               suggested_action_ar = ?, review_status = 'CORRECTED', version_no = ?, updated_at = ?
           WHERE id = ?""",
        (
            updated["finding_category"],
            updated["analytical_classification"],
            updated["narrative_ar"],
            updated["narrative_en"],
            updated["institutional_priority"],
            updated["relevant_operational_input"],
            updated["suggested_action_ar"],
            next_ver,
            now,
            finding_id,
        ),
    )

    corr_id = f"CORR-{uuid4().hex[:10].upper()}"
    db.execute(
        """INSERT INTO analyst_corrections (
               id, finding_id, task_id, facility_id, service_code, correction_type,
               original_finding_json, corrected_finding_json, correction_reason,
               supporting_evidence_json, policy_reference, reviewer_id,
               finding_version_no, promotes_to_global_policy, created_at
           ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?)""",
        (
            corr_id,
            finding_id,
            original["task_id"],
            fac_id,
            original["medical_service"],
            body.correction_type,
            json.dumps(original, ensure_ascii=False),
            json.dumps(updated, ensure_ascii=False),
            body.correction_reason.strip(),
            json.dumps(list(body.supporting_evidence), ensure_ascii=False),
            body.policy_reference,
            user.id,
            next_ver,
            now,
        ),
    )
    record(
        db,
        user.id,
        correlation_id,
        "agent.finding_corrected",
        finding_id,
        correction_id=corr_id,
        correction_type=body.correction_type,
        version=next_ver,
        promotes_to_global_policy=False,
    )
    return AnalystCorrectionRecord(
        id=corr_id,
        finding_id=finding_id,
        task_id=original["task_id"],
        facility_id=fac_id,
        service_code=original["medical_service"],
        correction_type=body.correction_type,
        original_finding=original,
        corrected_finding=updated,
        correction_reason=body.correction_reason.strip(),
        supporting_evidence=body.supporting_evidence,
        policy_reference=body.policy_reference,
        reviewer_id=user.id,
        reviewer_username=user.username,
        finding_version_no=next_ver,
        promotes_to_global_policy=False,
        created_at=now,
    )


def list_finding_corrections(
    db: Any, *, user: User, finding_id: str
) -> list[AnalystCorrectionRecord]:
    permit(user, *STAFF)
    row = db.execute("SELECT facility_id FROM analytical_findings WHERE id = ?", (finding_id,)).fetchone()
    if not row:
        raise AccessError(404, "finding_not_found", "Analytical finding not found.")
    if row[0]:
        require_facility_access(db, user, {row[0]})
    rows = db.execute(
        """SELECT c.id, c.finding_id, c.task_id, c.facility_id, c.service_code, c.correction_type,
                  c.original_finding_json, c.corrected_finding_json, c.correction_reason,
                  c.supporting_evidence_json, c.policy_reference, c.reviewer_id, u.username,
                  c.finding_version_no, c.created_at
           FROM analyst_corrections AS c
           JOIN users AS u ON u.id = c.reviewer_id
           WHERE c.finding_id = ?
           ORDER BY c.finding_version_no ASC, c.created_at ASC""",
        (finding_id,),
    ).fetchall()
    return [
        AnalystCorrectionRecord(
            id=r[0],
            finding_id=r[1],
            task_id=r[2],
            facility_id=r[3],
            service_code=r[4],
            correction_type=r[5],
            original_finding=json.loads(r[6]),
            corrected_finding=json.loads(r[7]),
            correction_reason=r[8],
            supporting_evidence=tuple(json.loads(r[9] or "[]")),
            policy_reference=r[10],
            reviewer_id=r[11],
            reviewer_username=r[12],
            finding_version_no=int(r[13]),
            promotes_to_global_policy=False,
            created_at=r[14],
        )
        for r in rows
    ]
