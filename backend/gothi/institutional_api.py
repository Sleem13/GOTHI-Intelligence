"""Versioned /v2 Institutional Data Foundation API routes.

Preserves all /v1 synthetic endpoints untouched while exposing database-backed
Facility Registry, Alias Resolution, Institutional Excel Preflight/Intake,
Import Batch Evidence & Quarantine, and REC-CC-01 Reconciliation endpoints.
"""

from __future__ import annotations

import asyncio
import json
from typing import Annotated, Literal

from fastapi import APIRouter, Query, Request
from pydantic import Field
from starlette.concurrency import run_in_threadpool

from .audit import record
from .contracts import Contract
from .governance_api import Admin, Member, Staff, Writer
from .identity import AccessError
from .institutional_intake import (
    IntakeLimits,
    InstitutionalIntakeError,
    preflight_workbook,
    register_and_import_workbook,
)
from .institutional_reconciliation import (
    decide_reconciliation_issue,
    get_reconciliation_issue,
    list_reconciliation_issues,
    run_reconciliation,
)
from .institutional_registry import (
    create_facility,
    create_reporting_group,
    ensure_reporting_period,
    granted_facility_ids,
    list_aliases,
    list_facilities,
    list_reporting_groups,
    list_reporting_periods,
    register_alias,
    set_facility_grants_v2,
)
from .source_providers import (
    get_active_drive_provider,
    list_source_providers,
    resolve_document_sync_state,
)

router = APIRouter(prefix="/v2", tags=["institutional-v2"])

XLSX_MIME = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
Limit = Annotated[int, Query(ge=1, le=200)]
Offset = Annotated[int, Query(ge=0, le=1_000_000)]


class FacilityInput(Contract):
    facility_code: Annotated[str, Field(min_length=2, max_length=48)]
    name_ar: Annotated[str, Field(min_length=2, max_length=160)]
    name_en: Annotated[str, Field(min_length=2, max_length=160)]
    facility_type: Literal["teaching_hospital", "specialized_institute", "specialized_center", "branch", "synthetic_exercise_site"] = "teaching_hospital"
    parent_facility_id: str | None = None
    governorate: str | None = None
    region: str | None = None
    verification_status: Literal["synthetic_fixture", "provisional", "ratified"] = "provisional"
    domains: list[str] | None = None


class ReportingGroupInput(Contract):
    group_code: Annotated[str, Field(min_length=2, max_length=48)]
    name_ar: Annotated[str, Field(min_length=2, max_length=160)]
    name_en: Annotated[str, Field(min_length=2, max_length=160)]
    group_scope: Literal["all_domains", "critical_care", "medical_activity", "waiting_lists", "equipment_faults"] = "all_domains"
    member_facility_ids: list[str] = Field(min_length=1, max_length=64)


class AliasInput(Contract):
    raw_alias: Annotated[str, Field(min_length=1, max_length=160)]
    source_family: str = "any"
    facility_id: str | None = None
    reporting_group_id: str | None = None


class PeriodInput(Contract):
    period_key: Annotated[str, Field(pattern=r"^20\d{2}-(0[1-9]|1[0-2])$")]


class GrantsV2Input(Contract):
    facility_ids: list[str] = Field(max_length=128)


class DocumentRegisterMeta(Contract):
    period_key: Annotated[str, Field(pattern=r"^20\d{2}-(0[1-9]|1[0-2])$")]
    template_family: Literal["master_statistical_workbook", "critical_care_analysis"] | None = None
    data_classification: Literal[
        "synthetic_demonstration",
        "institutional_aggregate_internal",
        "institutional_operational_sensitive",
    ] = "synthetic_demonstration"
    logical_key: Annotated[str, Field(min_length=2, max_length=120)] | None = None


class ReconciliationRunInput(Contract):
    period_key: Annotated[str, Field(pattern=r"^20\d{2}-(0[1-9]|1[0-2])$")]
    domain_code: str = "critical_care"
    source_a_version_id: str
    source_b_version_id: str
    source_priority_policy: Literal["master_authoritative_critical_care", "manual_only"] | None = None


class ReconciliationDecisionInput(Contract):
    action: Literal["select_a", "select_b", "manual_override", "clarify", "escalate", "approve"]
    reason: Annotated[str, Field(min_length=3, max_length=1000)]
    manual_value: float | None = None


async def _read_bounded_xlsx(request: Request, limits: IntakeLimits) -> bytes:
    ctype = request.headers.get("content-type", "").split(";", 1)[0].strip().lower()
    if ctype != XLSX_MIME or request.headers.get("content-encoding", "identity").lower() != "identity":
        raise InstitutionalIntakeError(
            "unsupported_file_type",
            "Upload an unencoded .xlsx workbook (application/vnd.openxmlformats-officedocument.spreadsheetml.sheet).",
            415,
        )
    cl = request.headers.get("content-length")
    if cl is not None:
        if not cl.isascii() or not cl.isdecimal() or len(cl) > 12:
            raise InstitutionalIntakeError("invalid_request", "Invalid Content-Length.", 400)
        if int(cl) > limits.max_bytes:
            raise InstitutionalIntakeError("file_too_large", "Workbook exceeds the configured upload size limit.", 413)

    body = bytearray()
    try:
        async with asyncio.timeout(30):
            async for chunk in request.stream():
                if len(body) + len(chunk) > limits.max_bytes:
                    raise InstitutionalIntakeError("file_too_large", "Workbook exceeds the configured upload size limit.", 413)
                body.extend(chunk)
    except TimeoutError:
        raise InstitutionalIntakeError("upload_timeout", "Workbook upload timed out.", 408) from None
    if cl is not None and int(cl) != len(body):
        raise InstitutionalIntakeError("invalid_request", "Body size does not match Content-Length.", 400)
    return bytes(body)


def _store(request: Request):
    return request.app.state.run_store


# ---------------------------------------------------------------------------
# Reference Registry & Grants
# ---------------------------------------------------------------------------


@router.get("/facilities")
def get_facilities(request: Request, user: Member):
    with _store(request).transaction() as db:
        return {"items": list_facilities(db, user)}


@router.post("/facilities", status_code=201)
def post_facility(request: Request, payload: FacilityInput, user: Admin):
    with _store(request).transaction(write=True) as db:
        return create_facility(
            db,
            facility_code=payload.facility_code,
            name_ar=payload.name_ar,
            name_en=payload.name_en,
            facility_type=payload.facility_type,
            parent_facility_id=payload.parent_facility_id,
            governorate=payload.governorate,
            region=payload.region,
            verification_status=payload.verification_status,
            domains=payload.domains,
            actor_id=user.id,
            correlation_id=request.state.correlation,
        )


@router.get("/reporting-groups")
def get_reporting_groups(request: Request, user: Member):
    with _store(request).transaction() as db:
        return {"items": list_reporting_groups(db, user)}


@router.post("/reporting-groups", status_code=201)
def post_reporting_group(request: Request, payload: ReportingGroupInput, user: Admin):
    with _store(request).transaction(write=True) as db:
        return create_reporting_group(
            db,
            group_code=payload.group_code,
            name_ar=payload.name_ar,
            name_en=payload.name_en,
            group_scope=payload.group_scope,
            member_facility_ids=payload.member_facility_ids,
            actor_id=user.id,
            correlation_id=request.state.correlation,
        )


@router.get("/facility-aliases")
def get_aliases(request: Request, user: Staff):
    with _store(request).transaction() as db:
        return {"items": list_aliases(db, user)}


@router.post("/facility-aliases", status_code=201)
def post_alias(request: Request, payload: AliasInput, user: Writer):
    with _store(request).transaction(write=True) as db:
        return register_alias(
            db,
            raw_alias=payload.raw_alias,
            source_family=payload.source_family,
            facility_id=payload.facility_id,
            reporting_group_id=payload.reporting_group_id,
            actor_id=user.id,
            correlation_id=request.state.correlation,
        )


@router.get("/periods")
def get_periods(request: Request, user: Member):
    with _store(request).transaction() as db:
        return {"items": list_reporting_periods(db)}


@router.post("/periods", status_code=201)
def post_period(request: Request, payload: PeriodInput, user: Writer):
    with _store(request).transaction(write=True) as db:
        res = ensure_reporting_period(db, payload.period_key)
        record(db, user.id, request.state.correlation, "reporting_period.ensured", payload.period_key)
        return res


@router.get("/grants/{actor_id}")
def get_grants_v2(request: Request, actor_id: str, user: Admin):
    with _store(request).transaction() as db:
        rows = db.execute(
            "SELECT facility_id FROM facility_grants_v2 WHERE actor_id = ? ORDER BY facility_id",
            (actor_id,),
        ).fetchall()
        return {"actor_id": actor_id, "facility_ids": [r[0] for r in rows]}


@router.put("/grants/{actor_id}")
def put_grants_v2(request: Request, actor_id: str, payload: GrantsV2Input, user: Admin):
    with _store(request).transaction(write=True) as db:
        ids = set_facility_grants_v2(
            db,
            actor_id=actor_id,
            facility_ids=payload.facility_ids,
            granted_by=user.id,
            correlation_id=request.state.correlation,
        )
        return {"actor_id": actor_id, "facility_ids": ids}


# ---------------------------------------------------------------------------
# Institutional Data Hub — Preflight, Registration, Batches & Provenance
# ---------------------------------------------------------------------------


@router.post("/documents/preflight")
async def post_preflight(request: Request, user: Writer):
    limits = getattr(request.app.state, "institutional_limits", IntakeLimits())
    content = await _read_bounded_xlsx(request, limits)

    def _run():
        with _store(request).transaction() as db:
            return preflight_workbook(db, content, limits=limits)

    return await run_in_threadpool(_run)


@router.post("/documents/register", status_code=201)
async def post_register_document(request: Request, user: Writer):
    limits = getattr(request.app.state, "institutional_limits", IntakeLimits())
    raw_meta = request.headers.get("x-gothi-institutional-import", "")
    try:
        if not raw_meta or len(raw_meta) > 4096:
            raise ValueError
        meta = DocumentRegisterMeta.model_validate_json(raw_meta)
    except Exception:
        raise InstitutionalIntakeError(
            "invalid_metadata",
            "Provide valid JSON in X-Gothi-Institutional-Import (period_key required).",
            422,
        ) from None

    content = await _read_bounded_xlsx(request, limits)

    def _run():
        with _store(request).transaction(write=True) as db:
            return register_and_import_workbook(
                db,
                content=content,
                period_key=meta.period_key,
                template_family=meta.template_family,
                data_classification=meta.data_classification,
                logical_key=meta.logical_key,
                user=user,
                correlation_id=request.state.correlation,
                limits=limits,
            )

    return await run_in_threadpool(_run)


@router.get("/documents")
def get_documents(
    request: Request,
    user: Staff,
    period_key: str | None = None,
    limit: Limit = 50,
    offset: Offset = 0,
):
    with _store(request).transaction() as db:
        clauses = []
        params: list = []
        if period_key:
            clauses.append("d.period_key = ?")
            params.append(period_key)
        where = (" WHERE " + " AND ".join(clauses)) if clauses else ""
        total = db.execute("SELECT COUNT(*) FROM source_documents AS d" + where, params).fetchone()[0]
        rows = db.execute(
            f"""SELECT d.id, d.period_key, d.template_family, d.data_classification, d.logical_key, d.created_at,
                       v.id, v.version_no, v.sha256, v.file_size_bytes, v.template_confidence, v.status, v.uploaded_at,
                       b.id, b.status, b.total_cells_read, b.valid_count, b.warning_count, b.quarantined_count
                FROM source_documents AS d
                JOIN source_document_versions AS v ON v.source_document_id = d.id
                LEFT JOIN import_batches AS b ON b.source_version_id = v.id
                {where}
                ORDER BY v.uploaded_at DESC, v.version_no DESC
                LIMIT ? OFFSET ?""",
            (*params, limit, offset),
        ).fetchall()
        items = [
            {
                "source_document_id": r[0], "period_key": r[1], "template_family": r[2],
                "data_classification": r[3], "logical_key": r[4], "created_at": r[5],
                "source_version_id": r[6], "version_no": r[7], "sha256": r[8],
                "file_size_bytes": r[9], "template_confidence": r[10], "version_status": r[11],
                "uploaded_at": r[12], "batch_id": r[13], "batch_status": r[14],
                "total_cells_read": r[15], "valid_count": r[16], "warning_count": r[17],
                "quarantined_count": r[18],
            }
            for r in rows
        ]
        return {"items": items, "total": total, "limit": limit, "offset": offset}


@router.get("/imports/{batch_id}")
def get_import_batch(request: Request, batch_id: str, user: Staff):
    with _store(request).transaction() as db:
        row = db.execute(
            """SELECT b.id, b.source_version_id, b.mapping_profile_version, b.started_at, b.completed_at,
                      b.status, b.total_cells_read, b.valid_count, b.quarantined_count, b.warning_count,
                      b.summary_json, v.version_no, v.sha256, d.period_key, d.template_family, d.logical_key
               FROM import_batches AS b
               JOIN source_document_versions AS v ON v.id = b.source_version_id
               JOIN source_documents AS d ON d.id = v.source_document_id
               WHERE b.id = ?""",
            (batch_id,),
        ).fetchone()
        if not row:
            raise AccessError(404, "batch_not_found", "Import batch not found.")
        return {
            "batch_id": row[0], "source_version_id": row[1], "mapping_profile_version": row[2],
            "started_at": row[3], "completed_at": row[4], "status": row[5],
            "total_cells_read": row[6], "valid_count": row[7], "quarantined_count": row[8],
            "warning_count": row[9], "summary": json.loads(row[10]), "version_no": row[11],
            "sha256": row[12], "period_key": row[13], "template_family": row[14], "logical_key": row[15],
        }


@router.get("/imports/{batch_id}/observations")
def get_import_observations(
    request: Request,
    batch_id: str,
    user: Staff,
    validation_status: Literal["valid", "warning", "quarantined"] | None = None,
    row_grain: str | None = None,
    limit: Limit = 50,
    offset: Offset = 0,
):
    with _store(request).transaction() as db:
        if not db.execute("SELECT 1 FROM import_batches WHERE id = ?", (batch_id,)).fetchone():
            raise AccessError(404, "batch_not_found", "Import batch not found.")
        allowed = set(granted_facility_ids(db, user))
        clauses = ["v.batch_id = ?"]
        params: list = [batch_id]
        if user.role != "admin":
            if not allowed:
                return {"items": [], "total": 0, "limit": limit, "offset": offset}
            placeholders = ",".join("?" for _ in allowed)
            clauses.append(f"(v.facility_id IN ({placeholders}) OR v.facility_id IS NULL)")
            params.extend(sorted(allowed))
        if validation_status:
            clauses.append("v.validation_status = ?")
            params.append(validation_status)
        if row_grain:
            clauses.append("v.row_grain = ?")
            params.append(row_grain)
        where = " WHERE " + " AND ".join(clauses)
        total = db.execute("SELECT COUNT(*) FROM validated_observations AS v" + where, params).fetchone()[0]
        rows = db.execute(
            f"""SELECT v.id, v.raw_observation_id, v.period_key, v.facility_id, v.care_type,
                       v.specialty_code, v.coverage_code, v.metric_key, v.row_grain,
                       v.numeric_value, v.value_state, v.validation_status, v.quality_codes_json,
                       v.is_authoritative, r.sheet_name, r.row_index, r.col_index, r.cell_ref,
                       r.raw_text, r.formula_text, r.is_subtotal, r.source_version_id
                FROM validated_observations AS v
                JOIN raw_observations AS r ON r.id = v.raw_observation_id
                {where}
                ORDER BY r.row_index ASC, r.col_index ASC
                LIMIT ? OFFSET ?""",
            (*params, limit, offset),
        ).fetchall()
        items = [
            {
                "id": r[0], "raw_observation_id": r[1], "period_key": r[2], "facility_id": r[3],
                "care_type": r[4], "specialty_code": r[5], "coverage_code": r[6], "metric_key": r[7],
                "row_grain": r[8], "numeric_value": r[9], "value_state": r[10],
                "validation_status": r[11], "quality_codes": json.loads(r[12]),
                "is_authoritative": bool(r[13]),
                "provenance": {
                    "source_version_id": r[21], "sheet_name": r[14], "row_index": r[15],
                    "col_index": r[16], "cell_ref": r[17], "raw_text": r[18],
                    "formula_text": r[19], "is_subtotal": bool(r[20]),
                },
            }
            for r in rows
        ]
        return {"items": items, "total": total, "limit": limit, "offset": offset}


@router.get("/imports/{batch_id}/issues")
def get_import_issues(
    request: Request,
    batch_id: str,
    user: Staff,
    limit: Limit = 50,
    offset: Offset = 0,
):
    return get_import_observations(
        request, batch_id, user, validation_status="quarantined", limit=limit, offset=offset
    )


# ---------------------------------------------------------------------------
# Governed Reconciliation (REC-CC-01)
# ---------------------------------------------------------------------------


@router.post("/reconciliation/run", status_code=201)
def post_run_reconciliation(request: Request, payload: ReconciliationRunInput, user: Writer):
    with _store(request).transaction(write=True) as db:
        return run_reconciliation(
            db,
            period_key=payload.period_key,
            domain_code=payload.domain_code,
            source_a_version_id=payload.source_a_version_id,
            source_b_version_id=payload.source_b_version_id,
            source_priority_policy=payload.source_priority_policy,
            user=user,
            correlation_id=request.state.correlation,
        )

@router.get("/reconciliation/issues")
def get_reconciliation_issues(
    request: Request,
    user: Staff,
    period_key: str | None = None,
    status: str | None = None,
    facility_id: str | None = None,
    limit: Limit = 50,
    offset: Offset = 0,
):
    with _store(request).transaction() as db:
        return list_reconciliation_issues(
            db, user=user, period_key=period_key, status=status,
            facility_id=facility_id, limit=limit, offset=offset,
        )


@router.get("/reconciliation/issues/{issue_id}")
def get_reconciliation_issue_detail(request: Request, issue_id: str, user: Staff):
    with _store(request).transaction() as db:
        return get_reconciliation_issue(db, issue_id, user)


@router.post("/reconciliation/issues/{issue_id}/decide")
def post_reconciliation_decision(
    request: Request,
    issue_id: str,
    payload: ReconciliationDecisionInput,
    user: Staff,
):
    with _store(request).transaction(write=True) as db:
        return decide_reconciliation_issue(
            db,
            issue_id=issue_id,
            action=payload.action,
            reason=payload.reason,
            manual_value=payload.manual_value,
            user=user,
            correlation_id=request.state.correlation,
        )


class DriveImportRequest(Contract):
    file_id: Annotated[str, Field(min_length=2, max_length=128)]
    period_key: Annotated[str | None, Field(default=None, pattern=r"^20\d{2}-(0[1-9]|1[0-2])$")] = None
    data_classification: Literal["synthetic_demonstration", "sanitized_structural"] = "synthetic_demonstration"


@router.get("/sources/providers")
def get_source_providers(user: Staff):
    return {"items": list_source_providers()}


@router.get("/sources/drive/folders")
def get_drive_folders(user: Staff):
    provider = get_active_drive_provider()
    folders = provider.list_folders()
    return {
        "provider": provider.status(),
        "items": [
            {
                "folder_id": f.folder_id,
                "name_ar": f.name_ar,
                "name_en": f.name_en,
                "domain_code": f.domain_code,
                "allowlisted": f.allowlisted,
                "read_only": f.read_only,
            }
            for f in folders
        ],
    }


@router.get("/sources/drive/files")
def get_drive_files(
    request: Request,
    user: Staff,
    folder_id: str | None = None,
    period_key: str | None = None,
):
    provider = get_active_drive_provider()
    files = provider.list_files(folder_id=folder_id, period_key=period_key)
    with _store(request).transaction() as db:
        items = []
        for f in files:
            sync = resolve_document_sync_state(db, f)
            items.append({
                "file_id": f.file_id,
                "folder_id": f.folder_id,
                "name": f.name,
                "mime_type": f.mime_type,
                "source_kind": f.source_kind,
                "template_hint": f.template_hint,
                "period_key": f.period_key,
                "logical_key": f.logical_key,
                "modified_time": f.modified_time,
                "version_token": f.version_token,
                "size_bytes": f.size_bytes,
                "checksum_sha256": f.checksum_sha256,
                "conversion_note_ar": f.conversion_note_ar,
                "conversion_note_en": f.conversion_note_en,
                **sync,
            })
        return {"provider": provider.status(), "items": items}


@router.post("/sources/drive/preview")
def post_drive_preview(request: Request, payload: DriveImportRequest, user: Staff):
    provider = get_active_drive_provider()
    desc, content = provider.fetch_file_bytes(payload.file_id)
    with _store(request).transaction(write=True) as db:
        preview = preflight_workbook(db, content, limits=IntakeLimits())
        sync = resolve_document_sync_state(db, desc)
        record(
            db,
            user.id,
            request.state.correlation,
            "source_provider.drive_preview",
            object_id=desc.file_id,
            provider_id=provider.provider_id,
            source_kind=desc.source_kind,
            version_token=desc.version_token,
        )
        return {
            "provider_id": provider.provider_id,
            "file": {
                "file_id": desc.file_id,
                "name": desc.name,
                "mime_type": desc.mime_type,
                "source_kind": desc.source_kind,
                "period_key": payload.period_key or desc.period_key,
                "logical_key": desc.logical_key,
                "modified_time": desc.modified_time,
                "version_token": desc.version_token,
                "checksum_sha256": desc.checksum_sha256,
                "conversion_note_ar": desc.conversion_note_ar,
                "conversion_note_en": desc.conversion_note_en,
                **sync,
            },
            "preview": preview,
        }


@router.post("/sources/drive/import", status_code=201)
def post_drive_import(request: Request, payload: DriveImportRequest, user: Writer):
    provider = get_active_drive_provider()
    desc, content = provider.fetch_file_bytes(payload.file_id)
    period_key = payload.period_key or desc.period_key
    with _store(request).transaction(write=True) as db:
        ensure_reporting_period(db, period_key)
        result = register_and_import_workbook(
            db,
            content=content,
            period_key=period_key,
            logical_key=desc.logical_key,
            template_family=None,
            data_classification=payload.data_classification,
            user=user,
            correlation_id=request.state.correlation,
            limits=IntakeLimits(),
        )
        record(
            db,
            user.id,
            request.state.correlation,
            "source_provider.drive_import",
            object_id=result["source_version_id"],
            provider_id=provider.provider_id,
            external_file_id=desc.file_id,
            source_kind=desc.source_kind,
            version_token=desc.version_token,
            modified_time=desc.modified_time,
            period_key=period_key,
        )
        return {
            **result,
            "source_provider": {
                "provider_id": provider.provider_id,
                "external_file_id": desc.file_id,
                "name": desc.name,
                "source_kind": desc.source_kind,
                "version_token": desc.version_token,
                "modified_time": desc.modified_time,
            },
        }
