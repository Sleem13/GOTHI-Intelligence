"""Local FastAPI entry point for the synthetic capacity workflow."""

import asyncio
import sqlite3
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated
from uuid import UUID, uuid4

from fastapi import Depends, FastAPI, Query, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import ValidationError
from starlette.concurrency import run_in_threadpool
from starlette.exceptions import HTTPException
from starlette.requests import ClientDisconnect

from .contracts import (
    ErrorBody, ErrorDetails, FileKind, ImportMetadata, Page, Preview,
    QualityIssue, RowEvidence, RunDetail, RunSummary, UnitDayGap,
)
from .core import analyze, synthetic_rows
from . import studio_api
from .command_api import router as command_router
from .agent_api import agent_v2_router, router as copilot_router
from .agent_provider import LLMProvider, Provider, configured_agent_provider, configured_provider
from .agent_runtime import AgentRuntime
from .audit import record
from .build_info import get_build_identity
from .governance_api import Staff, Writer, router
from .identity import AccessError, Identity
from .intake import MAX_BYTES, IntakeError, file_too_large
from .contracts import DEMO_UNITS
from .db_adapter import CURRENT_SCHEMA_VERSION, storage_error_types
from .facility_access import require_units
from .institutional_api import router as institutional_router
from .critical_care_api import router as critical_care_router
from .institutional_intake import InstitutionalIntakeError
from .storage import RunNotFound, SqliteRuns, create_store, local_database_path
from .workflow import Workflow, demo_workflow, import_workflow


ORIGINS = frozenset({None, *(f"http://{host}:{port}" for host in ("localhost", "127.0.0.1") for port in (8000, 8011, 5173, 4173))})
HOSTS = {"127.0.0.1", "localhost", "testserver"}
MIME_TYPES: dict[str, FileKind] = {
    "text/csv": "csv",
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet": "xlsx",
}
Limit = Annotated[int, Query(ge=1, le=100)]
Offset = Annotated[int, Query(ge=0, le=1_000_000)]
UPLOAD_ERRORS = {status: {"model": ErrorBody} for status in (400, 408, 413, 415, 422)}
RUN_ERRORS = {status: {"model": ErrorBody} for status in (404, 422, 503)}
STORAGE_ERROR = {503: {"model": ErrorBody}}
UPLOAD_DESCRIPTION = {
    "parameters": [{"in": "header", "name": "X-Gothi-Import", "required": True, "schema": {"type": "string"},
                    "description": "JSON import metadata with synthetic_only, scope and explicit mapping."}],
    "requestBody": {"required": True, "content": {mime: {"schema": {"type": "string", "format": "binary"}}
                                                  for mime in MIME_TYPES}},
}


def error_response(status: int, code: str, message: str, headers: dict[str, str] | None = None) -> JSONResponse:
    body = ErrorBody(error=ErrorDetails(code=code, message=message))
    return JSONResponse(status_code=status, content=body.model_dump(), headers=headers)


async def read_import(request: Request, user: Writer) -> Workflow:
    kind = MIME_TYPES.get(request.headers.get("content-type", "").split(";", 1)[0].strip().lower())
    if kind is None or request.headers.get("content-encoding", "identity").lower() != "identity":
        raise IntakeError("unsupported_file_type", "Send an unencoded CSV or XLSX file.", 415)
    raw_metadata = request.headers.get("x-gothi-import", "")
    try:
        if len(raw_metadata) > 2048:
            raise ValueError
        metadata = ImportMetadata.model_validate_json(raw_metadata)
    except (ValidationError, ValueError):
        raise IntakeError("invalid_metadata", "Provide an explicit mapping, synthetic attestation, and valid demo scope.") from None

    await run_in_threadpool(request.app.state.run_store.require_scope, user.id, metadata.scope.expected_units)
    length = request.headers.get("content-length")
    if length is not None:
        if not length.isascii() or not length.isdecimal() or len(length) > 10:
            raise IntakeError("invalid_request", "Invalid Content-Length.", 400)
        if int(length) > MAX_BYTES:
            raise file_too_large()

    body = bytearray()
    try:
        async with asyncio.timeout(10):
            async for chunk in request.stream():
                if len(body) + len(chunk) > MAX_BYTES:
                    raise file_too_large()
                body.extend(chunk)
    except TimeoutError:
        raise IntakeError("upload_timeout", "The local upload did not complete within 10 seconds.", 408) from None
    if length is not None and int(length) != len(body):
        raise IntakeError("invalid_request", "Request body length does not match Content-Length.", 400)
    return await run_in_threadpool(import_workflow, bytes(body), kind, metadata)


Import = Annotated[Workflow, Depends(read_import)]


def create_app(
    db_path: Path | None = None,
    *,
    provider: Provider | None = None,
    agent_provider: LLMProvider | None = None,
) -> FastAPI:
    runs = create_store(db_path)
    identity = Identity(runs)
    db_errors = storage_error_types()

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        try:
            await run_in_threadpool(runs.migrate)
            await run_in_threadpool(studio_api.initialize, runs)
            await run_in_threadpool(identity.initialize)
            yield
        finally:
            await run_in_threadpool(runs.close)

    application = FastAPI(title="GOTHI Intelligence | Synthetic PoV", version="2.0.0", lifespan=lifespan,
                          docs_url=None, redoc_url=None)

    application.state.run_store = runs

    @application.middleware("http")
    async def local_requests(request: Request, call_next) -> Response:
        request.state.correlation = str(uuid4())
        if request.headers.get("host", "").split(":", 1)[0] not in HOSTS:
            response = error_response(400, "invalid_host", "Use the local application address.")
        elif request.method not in {"GET", "HEAD", "OPTIONS"} and request.headers.get("origin") not in ORIGINS:
            response = error_response(403, "invalid_origin", "Use the local application to create runs.")
        elif request.url.path.startswith(("/v1/", "/v2/")) and request.url.path not in {"/v1/session/login", "/v1/version"}:
            try:
                request.state.token, request.state.user = await run_in_threadpool(identity.authorize, request)
            except AccessError as exc:
                response = error_response(exc.status, exc.code, str(exc))
            except db_errors:
                response = error_response(503, "storage_unavailable", "The local run database is unavailable.")
            else:
                response = await call_next(request)
        else:
            response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Request-ID"] = request.state.correlation
        return response

    @application.exception_handler(AccessError)
    async def access_error(_: Request, exc: AccessError):
        return error_response(exc.status, exc.code, str(exc))

    @application.exception_handler(IntakeError)
    async def intake_error(request: Request, exc: IntakeError):
        def audit_rejection():
            with runs.transaction(write=True) as db:
                record(db, request.state.user.id, request.state.correlation, "data.validation_rejected",
                       outcome="rejected", code=exc.code)

        try:
            await run_in_threadpool(audit_rejection)
        except db_errors:
            return error_response(503, "storage_unavailable", "The local run database is unavailable.")
        return error_response(exc.status, exc.code, str(exc))

    @application.exception_handler(InstitutionalIntakeError)
    async def institutional_intake_error(request: Request, exc: InstitutionalIntakeError):
        def audit_rejection():
            actor = getattr(getattr(request.state, "user", None), "id", None)
            with runs.transaction(write=True) as db:
                record(db, actor, request.state.correlation, "institutional.validation_rejected",
                       outcome="rejected", code=exc.code)

        try:
            await run_in_threadpool(audit_rejection)
        except db_errors:
            return error_response(503, "storage_unavailable", "The local run database is unavailable.")
        return error_response(exc.status, exc.code, str(exc))

    @application.exception_handler(RequestValidationError)
    async def validation_error(_: Request, __: RequestValidationError):
        return error_response(422, "invalid_request", "Check the run ID, pagination parameters or request contract.")

    @application.exception_handler(HTTPException)
    async def http_error(_: Request, exc: HTTPException):
        if exc.status_code == 404:
            return error_response(404, "route_not_found", "The requested route was not found.", exc.headers)
        if exc.status_code == 405:
            return error_response(405, "method_not_allowed", "This route does not support the request method.", exc.headers)
        return error_response(exc.status_code, "request_failed", "The request could not be completed.", exc.headers)

    @application.exception_handler(RunNotFound)
    async def not_found(_: Request, __: RunNotFound):
        return error_response(404, "run_not_found", "The synthetic run was not found.")

    for _err_cls in db_errors:
        @application.exception_handler(_err_cls)
        async def storage_error(_: Request, __: BaseException):
            return error_response(503, "storage_unavailable", "The local run database is unavailable. Check it and retry.")

    @application.exception_handler(ClientDisconnect)
    async def interrupted(_: Request, __: ClientDisconnect):
        return error_response(400, "invalid_request", "The upload was interrupted.")

    @application.get("/docs", include_in_schema=False, response_class=HTMLResponse)
    def local_docs():
        return """<!doctype html><html lang="en"><meta charset="utf-8"><title>GOTHI Intelligence API</title>
            <h1>GOTHI Intelligence API</h1><p>Local synthetic proof of value.</p>
            <p><a href="/openapi.json">OpenAPI contract</a></p>
            <p>Run the interactive workflow from the local Arabic dashboard. See README.md for API examples.</p></html>"""

    @application.get("/ready")
    def ready(response: Response):
        try:
            with runs.transaction() as db:
                if runs.schema_version(db) == CURRENT_SCHEMA_VERSION:
                    db.execute("SELECT digest FROM approval_seals LIMIT 1").fetchone()
                    db.execute("SELECT id FROM facilities LIMIT 1").fetchone()
                    db.execute("SELECT kpi_code FROM kpi_definitions_v2 LIMIT 1").fetchone()
                    db.execute("SELECT id FROM agent_tasks LIMIT 1").fetchone()
                    response.headers["X-Gothi-Storage-Backend"] = runs.backend_name
                    return {"status": "ready", "mode": "synthetic_only", "schema": CURRENT_SCHEMA_VERSION}
        except db_errors:
            pass
        return error_response(503, "storage_unavailable", "Storage readiness check failed.")

    @application.get("/health")
    def health():
        return {"status": "ok", "mode": "synthetic_only"}

    @application.get("/v1/version")
    def version_info():
        return get_build_identity(storage_backend=runs.backend_name)

    @application.post("/v1/demo/run")
    def demo_run(user: Staff):
        runs.require_scope(user.id, DEMO_UNITS)
        rows, units, start, end = synthetic_rows()
        return analyze(rows, expected_units=units, start=start, end=end)

    @application.post("/v1/runs/demo", status_code=201, responses=STORAGE_ERROR)
    def create_demo(request: Request, user: Writer) -> RunDetail:
        runs.require_scope(user.id, DEMO_UNITS)
        return runs.create(demo_workflow(), user.id, request.state.correlation)

    @application.post("/v1/imports/preview", openapi_extra=UPLOAD_DESCRIPTION, responses=UPLOAD_ERRORS)
    def preview(request: Request, user: Writer, workflow: Import) -> Preview:
        with runs.transaction(write=True) as db:
            require_units(db, user.id, workflow.scope.expected_units)
            result = workflow.preview()
            record(db, user.id, request.state.correlation, "data.previewed",
                   source=result.source.kind, valid=result.quality.valid_rows, quarantined=result.quality.quarantined_rows)
        return result

    @application.post("/v1/runs/import", status_code=201, openapi_extra=UPLOAD_DESCRIPTION,
                      responses=UPLOAD_ERRORS | STORAGE_ERROR)
    def create_import(request: Request, user: Writer, workflow: Import) -> RunDetail:
        return runs.create(workflow, user.id, request.state.correlation)

    @application.get("/v1/runs", responses={422: {"model": ErrorBody}} | STORAGE_ERROR)
    def list_runs(user: Staff, limit: Limit = 20, offset: Offset = 0) -> Page[RunSummary]:
        return runs.list(limit, offset, actor=user.id)

    @application.get("/v1/runs/{run_id}", responses=RUN_ERRORS)
    def get_run(run_id: UUID, user: Staff) -> RunDetail:
        return runs.get(run_id, actor=user.id)

    @application.get("/v1/runs/{run_id}/rows", responses=RUN_ERRORS)
    def list_rows(run_id: UUID, user: Staff, limit: Limit = 20, offset: Offset = 0) -> Page[RowEvidence]:
        return runs.evidence(run_id, "row", RowEvidence, limit, offset, actor=user.id)

    @application.get("/v1/runs/{run_id}/issues", responses=RUN_ERRORS)
    def list_issues(run_id: UUID, user: Staff, limit: Limit = 20, offset: Offset = 0) -> Page[QualityIssue]:
        return runs.evidence(run_id, "issue", QualityIssue, limit, offset, actor=user.id)

    @application.get("/v1/runs/{run_id}/gaps", responses=RUN_ERRORS)
    def list_gaps(run_id: UUID, user: Staff, limit: Limit = 20, offset: Offset = 0) -> Page[UnitDayGap]:
        return runs.evidence(run_id, "gap", UnitDayGap, limit, offset, actor=user.id)

    application.include_router(studio_api.router(runs))
    application.include_router(command_router(runs))
    application.include_router(router(runs, identity))
    agent_runtime = AgentRuntime(
        runs,
        provider if provider is not None else configured_provider(),
        agent_provider=agent_provider if agent_provider is not None else configured_agent_provider(),
    )
    application.state.agent_runtime = agent_runtime
    application.include_router(copilot_router(agent_runtime))
    application.include_router(agent_v2_router(agent_runtime))
    application.include_router(institutional_router)
    application.include_router(critical_care_router)
    return application


app = create_app()
