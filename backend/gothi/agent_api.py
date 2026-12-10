"""Role-scoped Copilot API and administrative controls."""

import asyncio
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends, Query, Request
from pydantic import ValidationError

from .agent_contracts import (
    AgentCheckpoint,
    AgentFinding,
    AgentTaskExecution,
    AgentTaskRequest,
    AgentTaskResult,
    AnalystCorrectionRecord,
    AnalystCorrectionRequest,
    Catalog,
    Confirmation,
    Execution,
    Grant,
    OperationalContextEventCreate,
    Question,
    ServiceApplicabilityUpsert,
    ToolTraceEntry,
)
from .agent_routing import AGENTS
from .agent_runtime import AgentRuntime
from .agent_scope import active_actor, facilities, set_facilities
from .agent_tools import TOOLS
from .analyst_feedback import list_finding_corrections, list_task_findings, record_analyst_correction
from .governance_api import Admin, Member
from .identity import WRITE, AccessError, permit
from .institutional_knowledge import (
    list_operational_context_events,
    list_service_applicability,
    record_operational_context_event,
    upsert_service_applicability,
)
from .institutional_registry import require_facility_access


def bounded_json[T](schema: type[T], *, max_bytes: int = 4096):
    async def contract(request: Request) -> T:
        if request.headers.get("content-type", "").split(";", 1)[0].strip().lower() != "application/json":
            raise AccessError(415, "unsupported_media", "Send a JSON request.")
        body = bytearray()
        try:
            async with asyncio.timeout(3):
                async for chunk in request.stream():
                    if len(body) + len(chunk) > max_bytes:
                        raise AccessError(413, "copilot_payload_limit", "The request exceeds the Copilot input limit.")
                    body.extend(chunk)
            return schema.model_validate_json(body)
        except TimeoutError:
            raise AccessError(408, "request_timeout", "The request timed out.") from None
        except ValidationError:
            raise AccessError(422, "invalid_copilot_request", "Check the Copilot question and scope.") from None
    return contract


def router(runtime: AgentRuntime) -> APIRouter:
    routes = APIRouter(prefix="/v1/copilot")
    question_contract = bounded_json(Question)
    confirmation_contract = bounded_json(Confirmation)
    grant_contract = bounded_json(Grant)

    @routes.get("/catalog")
    def catalog(user: Member) -> Catalog:
        return runtime.catalog(user)

    @routes.get("/agents")
    def agents(_: Member) -> dict:
        return {
            "agents": tuple({"name": item.name, "version": item.version, "capabilities": tuple(item.routes)}
                            for item in AGENTS),
            "tools": tuple({"name": tool.name, "version": tool.version, "access": tool.access,
                            "timeout_seconds": tool.timeout_seconds} for tool in TOOLS.values()),
        }

    @routes.post("/runs", status_code=202)
    def start(request: Request, user: Member, tasks: BackgroundTasks,
              question: Question = Depends(question_contract)) -> Execution:
        work = runtime.enqueue(user, request.state.correlation, question)
        tasks.add_task(runtime.run, work, question)
        return work

    @routes.get("/runs")
    def history(user: Member, limit: Annotated[int, Query(ge=1, le=40)] = 20,
                offset: Annotated[int, Query(ge=0, le=100_000)] = 0, all_actors: bool = False) -> tuple[Execution, ...]:
        return runtime.history(user, limit, offset, all_actors)

    @routes.get("/runs/{identifier}")
    def get(identifier: UUID, user: Member) -> Execution:
        return runtime.get(user, identifier)

    @routes.post("/runs/{identifier}/cancel")
    def cancel(request: Request, identifier: UUID, user: Member) -> Execution:
        return runtime.cancel(user, identifier, request.state.correlation)

    @routes.post("/runs/{identifier}/confirm")
    def confirm(request: Request, identifier: UUID, user: Member,
                _: Confirmation = Depends(confirmation_contract)) -> Execution:
        return runtime.confirm(user, identifier, request.state.correlation)

    @routes.get("/facilities/{actor_id}")
    def get_grant(actor_id: UUID, _: Admin) -> Grant:
        with runtime.store.transaction() as db:
            return Grant(facilities=facilities(db, active_actor(db, str(actor_id))))

    @routes.put("/facilities/{actor_id}")
    def grant(request: Request, actor_id: UUID, user: Admin, form: Grant = Depends(grant_contract)) -> Grant:
        return set_facilities(runtime.store, user, str(actor_id), form, request.state.correlation)

    return routes


def agent_v2_router(runtime: AgentRuntime) -> APIRouter:
    """Phase 1A Agent-First Runtime API routes (/v2/agent/*)."""
    routes = APIRouter(prefix="/v2/agent", tags=["agent-v2"])
    task_contract = bounded_json(AgentTaskRequest, max_bytes=16384)
    confirmation_contract = bounded_json(Confirmation, max_bytes=4096)

    @routes.get("/tools")
    def tools(_: Member) -> dict:
        return {"tools": runtime.list_agent_tools()}

    @routes.get("/policies")
    def policies(_: Member) -> dict:
        return runtime.list_institutional_policies()

    @routes.get("/provider")
    def provider(_: Member) -> dict:
        return runtime.provider_status()

    @routes.post("/tasks", status_code=202)
    def create_task(
        request: Request,
        user: Member,
        tasks: BackgroundTasks,
        body: AgentTaskRequest = Depends(task_contract),
    ) -> AgentTaskExecution:
        queued = runtime.enqueue_task(user, request.state.correlation, body)
        tasks.add_task(runtime.run_task, queued.id, user.id, body)
        return queued

    @routes.get("/tasks")
    def list_tasks(
        user: Member,
        limit: Annotated[int, Query(ge=1, le=40)] = 20,
        offset: Annotated[int, Query(ge=0, le=100_000)] = 0,
        all_actors: bool = False,
    ) -> tuple[AgentTaskExecution, ...]:
        return runtime.list_tasks(user, limit, offset, all_actors)

    @routes.get("/tasks/{task_id}")
    def get_task(task_id: UUID, user: Member) -> AgentTaskExecution:
        return runtime.get_task(user, task_id)

    @routes.get("/tasks/{task_id}/traces")
    def get_traces(task_id: UUID, user: Member) -> dict:
        return {"items": runtime.get_task_traces(user, task_id)}

    @routes.get("/tasks/{task_id}/checkpoints")
    def get_checkpoints(task_id: UUID, user: Member) -> dict:
        return {"items": runtime.get_task_checkpoints(user, task_id)}

    @routes.post("/tasks/{task_id}/resume")
    def resume_task(request: Request, task_id: UUID, user: Member) -> AgentTaskExecution:
        return runtime.resume_task(user, task_id, request.state.correlation)

    @routes.post("/tasks/{task_id}/cancel")
    def cancel_task(request: Request, task_id: UUID, user: Member) -> AgentTaskExecution:
        return runtime.cancel_task(user, task_id, request.state.correlation)

    @routes.post("/tasks/{task_id}/confirm")
    def confirm_task(
        request: Request,
        task_id: UUID,
        user: Member,
        _: Confirmation = Depends(confirmation_contract),
    ) -> AgentTaskExecution:
        return runtime.confirm_task(user, task_id, request.state.correlation)

    op_ctx_contract = bounded_json(OperationalContextEventCreate, max_bytes=8192)
    app_contract = bounded_json(ServiceApplicabilityUpsert, max_bytes=4096)
    correction_contract = bounded_json(AnalystCorrectionRequest, max_bytes=16384)

    @routes.post("/operational-context", status_code=201)
    def add_operational_context(
        user: Member,
        body: OperationalContextEventCreate = Depends(op_ctx_contract),
    ) -> dict:
        permit(user, *WRITE)
        with runtime.store.transaction(write=True) as db:
            return record_operational_context_event(
                db,
                facility_id=body.facility_id,
                period_key=body.period_key,
                service_code=body.service_code,
                specialty_code=body.specialty_code,
                event_type=body.event_type,
                input_category=body.input_category,
                priority_code=body.priority_code,
                summary_ar=body.summary_ar,
                summary_en=body.summary_en,
                documented_source_ref=body.documented_source_ref,
                effective_from=body.effective_from,
                effective_to=body.effective_to,
                verification_status=body.verification_status,
                user=user,
            )

    @routes.get("/operational-context")
    def get_operational_context(
        user: Member,
        facility_id: str | None = None,
        period_key: str | None = None,
        service_code: str = "CRITICAL_CARE",
    ) -> dict:
        with runtime.store.transaction() as db:
            return {
                "items": list_operational_context_events(
                    db,
                    user=user,
                    facility_id=facility_id,
                    period_key=period_key,
                    service_code=service_code,
                )
            }

    @routes.post("/service-applicability", status_code=201)
    def set_service_applicability(
        user: Admin,
        body: ServiceApplicabilityUpsert = Depends(app_contract),
    ) -> dict:
        with runtime.store.transaction(write=True) as db:
            return upsert_service_applicability(
                db,
                facility_id=body.facility_id,
                service_code=body.service_code,
                specialty_code=body.specialty_code,
                applicable_flag=body.applicable_flag,
                effective_from=body.effective_from,
                effective_to=body.effective_to,
                rationale=body.rationale,
                user=user,
            )

    @routes.get("/service-applicability")
    def get_service_applicability(
        user: Member,
        facility_id: str | None = None,
    ) -> dict:
        with runtime.store.transaction() as db:
            return {"items": list_service_applicability(db, user=user, facility_id=facility_id)}

    @routes.get("/tasks/{task_id}/findings")
    def get_task_findings(task_id: UUID, user: Member) -> dict:
        with runtime.store.transaction() as db:
            return {"items": list_task_findings(db, user=user, task_id=str(task_id))}

    @routes.get("/tasks/{task_id}/preview")
    def get_task_preview(task_id: UUID, user: Member) -> dict:
        task = runtime.get_task(user, task_id)
        if not task.result:
            return {"task_id": str(task_id), "arabic_report_preview": "", "output_contract": None}
        return {
            "task_id": str(task_id),
            "arabic_report_preview": task.result.arabic_report_preview,
            "output_contract": task.result.output_contract,
        }

    @routes.post("/findings/{finding_id}/corrections", status_code=201)
    def create_finding_correction(
        request: Request,
        finding_id: str,
        user: Member,
        body: AnalystCorrectionRequest = Depends(correction_contract),
    ) -> AnalystCorrectionRecord:
        with runtime.store.transaction(write=True) as db:
            return record_analyst_correction(
                db,
                finding_id=finding_id,
                body=body,
                user=user,
                correlation_id=request.state.correlation,
            )

    @routes.get("/findings/{finding_id}/corrections")
    def get_finding_corrections(finding_id: str, user: Member) -> dict:
        with runtime.store.transaction() as db:
            return {"items": list_finding_corrections(db, user=user, finding_id=finding_id)}

    return routes
