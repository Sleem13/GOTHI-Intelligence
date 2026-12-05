"""Role-scoped Copilot API and administrative controls."""

import asyncio
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends, Query, Request
from pydantic import ValidationError

from .agent_contracts import Catalog, Confirmation, Execution, Grant, Question
from .agent_routing import AGENTS
from .agent_runtime import AgentRuntime
from .agent_scope import active_actor, facilities, set_facilities
from .agent_tools import TOOLS
from .governance_api import Admin, Member
from .identity import AccessError


def bounded_json[T](schema: type[T]):
    async def contract(request: Request) -> T:
        if request.headers.get("content-type", "").split(";", 1)[0].strip().lower() != "application/json":
            raise AccessError(415, "unsupported_media", "Send a JSON request.")
        body = bytearray()
        try:
            async with asyncio.timeout(3):
                async for chunk in request.stream():
                    if len(body) + len(chunk) > 4096:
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
