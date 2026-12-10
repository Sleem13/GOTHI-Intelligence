"""Versioned /v2/critical-care/* FastAPI router for Phase C1 Critical Care Vertical Slice."""

from __future__ import annotations

from typing import Any, Literal

from fastapi import APIRouter, Query, Request, Response
from pydantic import Field

from .audit import record
from .contracts import Contract
from .critical_care_export import export_critical_care_snapshot
from .critical_care_kpis import (
    approve_calculation_snapshot,
    approve_institutional_observation,
    build_critical_care_analytics,
    create_calculation_snapshot,
    create_institutional_observation,
    list_kpi_definitions,
    list_observations,
    list_snapshots,
)
from .identity import AccessError, User

router = APIRouter(prefix="/v2/critical-care", tags=["critical-care-v2"])


def _store(request: Request):
    return request.app.state.run_store


def _user(request: Request) -> User:
    return request.state.user


def _corr(request: Request) -> str:
    return request.state.correlation


class SnapshotCreateIn(Contract):
    period_key: str = Field(min_length=7, max_length=7)
    reference_period_key: str | None = Field(default=None, max_length=7)


class SnapshotApproveIn(Contract):
    comment: str = Field(min_length=4, max_length=1000)


class ObservationCreateIn(Contract):
    period_key: str = Field(min_length=7, max_length=7)
    category_code: str = Field(min_length=4, max_length=64)
    title_ar: str = Field(min_length=3, max_length=240)
    title_en: str = Field(min_length=3, max_length=240)
    analyst_interpretation: str = Field(min_length=5, max_length=2000)
    facility_id: str | None = None
    care_type: Literal["intensive", "intermediate", "all"] | None = None
    specialty_code: str | None = Field(default=None, max_length=64)
    kpi_code: str | None = Field(default=None, max_length=64)
    observed_value: float | None = None
    reference_value: float | None = None
    provenance: dict[str, Any] | None = None
    follow_up_action: str | None = Field(default=None, max_length=1000)
    responsible_party: str | None = Field(default=None, max_length=200)
    prior_occurrences: int = Field(default=0, ge=0, le=120)
    origin: Literal["analyst", "rule_draft", "ai_draft"] = "analyst"


@router.get("/kpis")
def get_critical_care_kpis(request: Request):
    with _store(request).transaction() as db:
        return {"items": list_kpi_definitions(db, "critical_care"), "approval_status": "provisional"}


@router.get("/analytics")
def get_critical_care_analytics(
    request: Request,
    period_key: str | None = Query(default=None, max_length=7),
    reference_period_key: str | None = Query(default=None, max_length=7),
    facility_id: str | None = Query(default=None, max_length=64),
    reporting_group_id: str | None = Query(default=None, max_length=64),
    care_type: Literal["all", "intensive", "intermediate"] = Query(default="all"),
    specialty_code: str | None = Query(default=None, max_length=64),
    snapshot_id: str | None = Query(default=None, max_length=64),
):
    user = _user(request)
    with _store(request).transaction() as db:
        return build_critical_care_analytics(
            db,
            user=user,
            period_key=period_key,
            reference_period_key=reference_period_key,
            facility_id=facility_id,
            reporting_group_id=reporting_group_id,
            care_type=care_type,
            specialty_code=specialty_code,
            snapshot_id=snapshot_id,
        )


@router.get("/snapshots")
def get_critical_care_snapshots(request: Request, period_key: str | None = Query(default=None, max_length=7)):
    with _store(request).transaction() as db:
        return {"items": list_snapshots(db, user=_user(request), period_key=period_key)}


@router.post("/snapshots", status_code=201)
def post_critical_care_snapshot(request: Request, body: SnapshotCreateIn):
    user = _user(request)
    if user.role not in ("admin", "analyst", "reviewer"):
        raise AccessError(403, "staff_required", "Only authorized staff can seal calculation snapshots.")
    with _store(request).transaction(write=True) as db:
        return create_calculation_snapshot(
            db,
            period_key=body.period_key,
            reference_period_key=body.reference_period_key,
            user=user,
            correlation_id=_corr(request),
        )


@router.post("/snapshots/{snapshot_id}/approve")
def post_approve_snapshot(request: Request, snapshot_id: str, body: SnapshotApproveIn):
    with _store(request).transaction(write=True) as db:
        return approve_calculation_snapshot(
            db,
            snapshot_id=snapshot_id,
            comment=body.comment,
            user=_user(request),
            correlation_id=_corr(request),
        )


@router.get("/snapshots/{snapshot_id}/export/{fmt}")
def get_export_snapshot(
    request: Request,
    snapshot_id: str,
    fmt: Literal["xlsx", "pdf", "pptx"],
    language: Literal["ar", "en"] = Query(default="ar"),
):
    user = _user(request)
    with _store(request).transaction(write=True) as db:
        content, media_type, filename = export_critical_care_snapshot(
            db,
            snapshot_id=snapshot_id,
            fmt=fmt,
            language=language,
            role=user.role,
        )
        record(
            db,
            user.id,
            _corr(request),
            "critical_care.snapshot_exported",
            object_id=snapshot_id,
            format=fmt,
            language=language,
        )
    return Response(
        content=content,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/observations")
def get_observations(
    request: Request,
    period_key: str | None = Query(default=None, max_length=7),
    facility_id: str | None = Query(default=None, max_length=64),
    category_code: str | None = Query(default=None, max_length=64),
):
    with _store(request).transaction() as db:
        return {
            "items": list_observations(
                db,
                user=_user(request),
                period_key=period_key,
                facility_id=facility_id,
                category_code=category_code,
            )
        }


@router.post("/observations", status_code=201)
def post_observation(request: Request, body: ObservationCreateIn):
    with _store(request).transaction(write=True) as db:
        return create_institutional_observation(
            db,
            period_key=body.period_key,
            category_code=body.category_code,
            title_ar=body.title_ar,
            title_en=body.title_en,
            analyst_interpretation=body.analyst_interpretation,
            facility_id=body.facility_id,
            care_type=body.care_type,
            specialty_code=body.specialty_code,
            kpi_code=body.kpi_code,
            observed_value=body.observed_value,
            reference_value=body.reference_value,
            provenance=body.provenance,
            follow_up_action=body.follow_up_action,
            responsible_party=body.responsible_party,
            prior_occurrences=body.prior_occurrences,
            origin=body.origin,
            user=_user(request),
            correlation_id=_corr(request),
        )


@router.post("/observations/{observation_id}/approve")
def post_approve_observation(request: Request, observation_id: str, body: SnapshotApproveIn):
    with _store(request).transaction(write=True) as db:
        return approve_institutional_observation(
            db,
            observation_id=observation_id,
            comment=body.comment,
            user=_user(request),
            correlation_id=_corr(request),
        )
