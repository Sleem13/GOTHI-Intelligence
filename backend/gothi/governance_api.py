"""Authenticated governance API mounted by the local FastAPI application."""

import asyncio
import json
import sqlite3
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Path, Query, Request, Response
from pydantic import ValidationError

from .alerts import acknowledge, alert_list, load_policy
from .audit import record
from .exporting import pdf_report, xlsx_report
from .identity import (
    ALL, COOKIE, REVIEW, STAFF, WRITE, AccessError, Credentials, Identity, NewUser, Session, User,
    SESSION_SECONDS, csrf_for, permit,
)
from .kpis import Policy, registry
from .reporting import Reports, ReviewInput, State, Version, VersionInput
from .storage import SqliteRuns


def staff(request: Request) -> User:
    return permit(request.state.user, *STAFF)


def writer(request: Request) -> User:
    return permit(request.state.user, *WRITE)


def reviewer(request: Request) -> User:
    return permit(request.state.user, *REVIEW)


def member(request: Request) -> User:
    return permit(request.state.user, *ALL)


def admin(request: Request) -> User:
    return permit(request.state.user, "admin")


Staff = Annotated[User, Depends(staff)]
Writer = Annotated[User, Depends(writer)]
Reviewer = Annotated[User, Depends(reviewer)]
Member = Annotated[User, Depends(member)]
Admin = Annotated[User, Depends(admin)]
VersionNumber = Annotated[int, Path(ge=1)]
Limit = Annotated[int, Query(ge=1, le=100)]
Offset = Annotated[int, Query(ge=0, le=1_000_000)]


async def bounded_credentials(request: Request) -> Credentials:
    if request.headers.get("content-type", "").split(";", 1)[0].strip().lower() != "application/json":
        raise AccessError(415, "unsupported_media", "Send login credentials as JSON.")
    body = bytearray()
    try:
        async with asyncio.timeout(5):
            async for chunk in request.stream():
                if len(body) + len(chunk) > 2048:
                    raise AccessError(413, "login_too_large", "Login payload exceeds the permitted size.")
                body.extend(chunk)
    except TimeoutError:
        raise AccessError(408, "login_timeout", "The login request timed out.") from None
    try:
        return Credentials.model_validate_json(body)
    except ValidationError:
        raise AccessError(422, "invalid_request", "Check the login format.") from None


def router(store: SqliteRuns, identity: Identity) -> APIRouter:
    routes = APIRouter(prefix="/v1")
    reports = Reports(store)

    @routes.post("/session/login")
    def login(request: Request, response: Response, credentials: Annotated[Credentials, Depends(bounded_credentials)]) -> Session:
        token, session = identity.login(credentials, request.state.correlation, request.cookies.get(COOKIE, ""))
        response.set_cookie(COOKIE, token, max_age=SESSION_SECONDS, httponly=True, samesite="strict",
                            secure=request.url.scheme == "https", path="/v1")
        return session

    @routes.get("/session")
    def session(request: Request, user: Member) -> Session:
        return Session(user=user, csrf=csrf_for(request.state.token))

    @routes.post("/session/logout", status_code=204)
    def logout(request: Request, response: Response, user: Member) -> None:
        identity.logout(request.state.token, user, request.state.correlation)
        response.delete_cookie(COOKIE, path="/v1", secure=request.url.scheme == "https",
                               httponly=True, samesite="strict")

    @routes.get("/governance/users")
    def users(_: Admin) -> list[User]:
        return identity.list_users()

    @routes.post("/governance/users", status_code=201)
    def add_user(request: Request, user: Admin, form: NewUser) -> User:
        return identity.add_user(form, user, request.state.correlation)

    @routes.post("/governance/users/{user_id}/deactivate", status_code=204)
    def deactivate(request: Request, user_id: UUID, user: Admin) -> None:
        identity.deactivate(str(user_id), user, request.state.correlation)

    @routes.get("/governance/policy")
    def policy(_: Staff) -> Policy:
        with store.transaction() as db:
            return load_policy(db)

    @routes.put("/governance/policy")
    def update_policy(request: Request, user: Admin, settings: Policy) -> Policy:
        with store.transaction(write=True) as db:
            db.execute(
                "INSERT INTO policies(singleton,settings) VALUES(1,?) ON CONFLICT(singleton) DO UPDATE SET settings=EXCLUDED.settings",
                (settings.model_dump_json(),),
            )
            record(db, user.id, request.state.correlation, "admin.policy_updated", "local-governance",
                   occupancy_threshold=str(settings.occupancy_threshold), change_threshold=str(settings.change_threshold),
                   blocking_codes=",".join(settings.blocking_codes))
        return settings

    @routes.get("/kpis")
    def kpis(_: Member) -> dict:
        with store.transaction() as db:
            definitions = registry(load_policy(db))
        return {"provisional": True, "definitions": definitions}

    @routes.get("/reports")
    def list_reports(user: Member, limit: Limit = 30, offset: Offset = 0, status: State | None = None) -> list[Version]:
        return reports.listing(user, limit, offset, status)

    @routes.post("/reports", status_code=201)
    def create_report(request: Request, user: Writer, form: VersionInput) -> Version:
        return reports.create(user, form.run_id, request.state.correlation)

    @routes.get("/reports/{report_id}/{version}")
    def get_report(report_id: UUID, version: VersionNumber, user: Member) -> dict:
        return reports.get(str(report_id), version, user)

    @routes.post("/reports/{report_id}/{version}/revise", status_code=201)
    def revise(request: Request, report_id: UUID, version: VersionNumber, user: Writer, form: VersionInput) -> Version:
        return reports.create(user, form.run_id, request.state.correlation, parent=(str(report_id), version))

    @routes.post("/reports/{report_id}/{version}/submit")
    def submit(request: Request, report_id: UUID, version: VersionNumber, user: Writer) -> Version:
        return reports.transition(str(report_id), version, user, "SUBMITTED", "", request.state.correlation)

    @routes.post("/reports/{report_id}/{version}/review/{decision}")
    def review(request: Request, report_id: UUID, version: VersionNumber, decision: Literal["approve", "changes"],
               user: Reviewer, form: ReviewInput) -> Version:
        target = "APPROVED" if decision == "approve" else "CHANGES_REQUESTED"
        try:
            return reports.transition(str(report_id), version, user, target, form.comment, request.state.correlation)
        except AccessError as failure:
            with store.transaction(write=True) as db:
                record(db, user.id, request.state.correlation, "report.review_denied",
                       str(report_id), outcome="denied", version=version, reason=failure.code)
            raise

    @routes.get("/reports/{report_id}/{version}/export/{fmt}")
    def export(request: Request, report_id: UUID, version: VersionNumber, fmt: Literal["pdf", "xlsx"], user: Member) -> Response:
        identifier = str(report_id)
        payload = reports.get(identifier, version, user)
        if fmt == "pdf":
            data = pdf_report(payload)
            mime = "application/pdf"
        else:
            data = xlsx_report(payload)
            mime = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        reports.export_event(identifier, version, payload["status"], user, fmt, request.state.correlation)
        suffix = payload["status"].lower()
        return Response(data, media_type=mime, headers={
            "Content-Disposition": f'attachment; filename="gothi-{identifier}-v{version}-{suffix}.{fmt}"',
        })

    @routes.get("/alerts")
    def alerts(user: Staff, limit: Limit = 30, offset: Offset = 0) -> list[dict]:
        with store.transaction() as db:
            return alert_list(db, limit=limit, offset=offset, actor=user.id)

    @routes.post("/alerts/{alert_id}/acknowledge", status_code=204)
    def ack(request: Request, alert_id: UUID, user: Staff) -> None:
        with store.transaction(write=True) as db:
            if not acknowledge(db, str(alert_id), user.id, request.state.correlation):
                raise AccessError(404, "alert_not_found", "Alert not found.")

    @routes.get("/governance/audit")
    def audit(_: Admin, limit: Limit = 30, offset: Offset = 0) -> list[dict]:
        with store.transaction() as db:
            rows = db.execute(
                """SELECT id,actor,at,action,object_id,outcome,correlation_id,metadata
                   FROM governance_audit ORDER BY id DESC LIMIT ? OFFSET ?""",
                (limit, offset),
            ).fetchall()
        return [
            {
                "id": row[0], "actor": row[1], "at": row[2], "action": row[3],
                "object_id": row[4], "outcome": row[5], "correlation_id": row[6],
                "metadata": json.loads(row[7]),
            }
            for row in rows
        ]

    return routes
