"""Bounded Copilot and Agent-First execution, checkpoints, traces, and human confirmation."""

import json
import os
import re
import sqlite3
from collections.abc import Callable
from datetime import UTC, date, datetime
from hashlib import sha256
from time import perf_counter, time
from typing import Any
from uuid import UUID, uuid4

from pydantic import ValidationError

from .agent_contracts import (
    AgentCheckpoint,
    AgentFinding,
    AgentTaskExecution,
    AgentTaskRequest,
    AgentTaskResult,
    Answer,
    Catalog,
    Execution,
    Fact,
    Plan,
    Question,
    Selection,
    TaskPlan,
    TaskStep,
    ToolName,
    ToolSummary,
    ToolTraceEntry,
    UnifiedAnalyticalOutputContract,
    VerifiedClaim,
)
from .analyst_feedback import persist_task_findings
from .institutional_knowledge import (
    group_findings_by_official_sections,
    render_phase1b_arabic_preview,
    synthesize_structured_findings,
)
from .institutional_reconciliation import decide_reconciliation_issue
from .agent_provider import (
    DeterministicAgentProvider,
    LLMPlanResponse,
    LLMProvider,
    LLMToolSpec,
    Provider,
    ProviderError,
    TrustedDatasetClassification,
    configured_agent_provider,
    sanitize_untrusted_text,
)
from .agent_routing import route, validated_plan
from .agent_scope import active_actor, facilities, resolve_run, visible_report
from .agent_tools import (
    AGENT_TOOLS,
    TOOLS,
    TOOL_LIMIT,
    AgentToolContext,
    ToolContext,
    execute_agent_tool,
    run_read_tool,
    visible_reports,
    visible_runs,
)
from .agent_verify import verify, verify_agent_task_result
from .audit import now, record
from .critical_care_kpis import build_critical_care_analytics, create_calculation_snapshot
from .db_adapter import storage_error_types
from .identity import ALL, WRITE, AccessError, User, permit
from .institutional_policies import CONFLICT_REGISTRY, evaluate_policy_gate, list_policy_versions
from .institutional_registry import granted_facility_ids
from .reporting import Reports
from .storage import BaseRunStore, SqliteRuns
from .terminology import category_label


ACTIVE = ("QUEUED", "RUNNING")
MAX_PENDING = 4
MAX_PER_ACTOR = 2
MAX_PROPOSALS = 16
MAX_PROPOSALS_PER_ACTOR = 3
WORK_SECONDS = 8.0
LEASE_SECONDS = 20
WORKER_RECOVERY_SECONDS = 60
CONFIRM_SECONDS = 300
PROVIDER_ATTEMPTS = 2
PROVIDER_SECONDS = 0.9

MESSAGES = {
    "capacity": ("Capacity and coverage from validated unit-days in the selected period.",
                 "مؤشرات السعة والاكتمال لأيام الوحدات الصالحة ضمن الفترة المحددة."),
    "compare": ("Facility indicators use the same period and KPI definitions.",
                "تستخدم مقارنة الوحدات الفترة نفسها وتعريفات المؤشرات نفسها."),
    "trend": ("Daily indicators use the selected scope. Undefined occupancy is shown as unavailable.",
              "المؤشرات اليومية ضمن النطاق المحدد. تظهر نسبة الإشغال غير المعرّفة كقيمة غير متاحة."),
    "diagnose": ("Compare changes in available and occupied bed-days for the selected period. Assessing a cause requires separate evidence about staffing, demand, and capacity decisions.",
                 "قارن تغير أيام الأسرة المتاحة والمشغولة. تقييم الأسباب يتطلب أدلة مستقلة حول التوظيف والطلب وقرارات السعة."),
    "quality": ("Review the recorded issues and expected submissions before relying on the report.",
                "راجع مشاكل التحقق والتسليمات المتوقعة قبل استخدام التقرير."),
    "evidence": ("Validated source rows and the selected scope are listed below.",
                 "تظهر سطور المصدر الصالحة والنطاق المحدد أدناه."),
    "runs": ("Saved runs visible in your synthetic facility scope.",
             "التشغيلات المحفوظة المتاحة ضمن نطاق الوحدات الاصطناعية المصرح به."),
    "kpis": ("Versioned, provisional KPI definitions.", "تعريفات المؤشرات التجريبية وإصداراتها."),
    "alerts": ("Provisional operational alerts and their supporting evidence.",
               "التنبيهات التشغيلية التجريبية والأدلة الداعمة لها."),
    "reports": ("Approved demonstration reports and their evidence.",
                "التقارير المعتمدة تجريبياً وأدلتها."),
    "report_status": ("Report versions and their review status at the time of this request.",
                      "إصدارات التقارير وحالة المراجعة عند تنفيذ الطلب."),
    "draft": ("Review the evidence and confirm to create a draft.",
              "راجع الأدلة ثم أكّد إنشاء المسودة."),
    "draft_created": ("Draft created. The existing human review workflow applies.",
                      "أُنشئت المسودة. تُراجع عبر مسار الاعتماد البشري القائم."),
    "unsupported": ("I could not identify a supported request. Choose one of the suggested questions.",
                    "تعذّر تحديد طلب مدعوم. اختر أحد الأسئلة المقترحة."),
    "causal_unsupported": ("These records cannot establish causes. Ask for a comparison within the selected period.",
                           "لا تثبت هذه السجلات الأسباب. اطلب مقارنة ضمن الفترة المحددة."),
    "forecast_unsupported": ("Forecasts are unavailable. Ask about recorded occupancy or completeness for a selected period.",
                              "التنبؤ غير متاح. اسأل عن الإشغال أو الاكتمال المسجّل في فترة محددة."),
    "premise_unverified": ("I cannot verify the assumption in the question. Ask for the recorded value directly.",
                           "لا يمكن التحقق من الافتراض الوارد في السؤال. اسأل مباشرة عن القيمة المسجّلة."),
    "ambiguous": ("Ask one question at a time. Choose a single objective from the suggested questions.",
                  "اطرح سؤالاً واحداً في كل مرة. اختر هدفاً من الأسئلة المقترحة."),
    "scope_required": ("A required selection is missing or does not match. Select an authorized run, facilities and period, or a report version.",
                       "أحد الاختيارات المطلوبة مفقود أو غير مطابق. حدد تشغيلاً ووحدات وفترة مصرحاً بها، أو إصدار تقرير."),
    "insufficient": ("This selection has insufficient evidence. Check the period and data quality, or select another authorized source.",
                     "الأدلة غير كافية في هذا النطاق. راجع الفترة وجودة البيانات، أو اختر مصدراً آخر مصرحاً به."),
    "refused": ("That request is unavailable under the Copilot access policy.",
                "هذا الطلب غير متاح وفق سياسة الوصول للمساعد."),
    "failed": ("The Copilot could not verify or complete the request.",
               "تعذّر على المساعد التحقق من الطلب أو إتمامه."),
    "cancelled": ("Execution cancelled.", "أُلغي التنفيذ."),
    "pending_limit": ("Confirm or cancel an existing proposal before starting another.",
                      "أكّد أو ألغِ مقترحاً سابقاً قبل إنشاء مقترح جديد."),
}


def answer(language: str, key: str, facts: tuple[Fact, ...] = ()) -> Answer:
    message = MESSAGES[key][language == "ar"]
    return Answer(message=message, facts=facts)


def compatible_mentions(question: Question) -> bool:
    """Named facilities and ISO dates must match the explicit controls."""
    units = set(re.findall(r"\bDEMO-[A-Z0-9-]{1,20}\b", question.question.upper()))
    if units and units != set(question.selection.facilities):
        return False
    mentioned = re.findall(r"\b\d{4}-\d{2}-\d{2}\b", question.question)
    if not mentioned:
        return True
    start, end = question.selection.start, question.selection.end
    try:
        return start is not None and end is not None and {date.fromisoformat(day) for day in mentioned} == {start, end}
    except ValueError:
        return False


class AgentRuntime:
    def __init__(
        self,
        store: BaseRunStore,
        provider: Provider,
        *,
        agent_provider: LLMProvider | None = None,
    ):
        self.store = store
        self.reports = Reports(store)
        self.provider = provider
        self.agent_provider: LLMProvider = agent_provider if agent_provider is not None else configured_agent_provider()

    def catalog(self, actor: User) -> Catalog:
        with self.store.transaction() as db:
            user = active_actor(db, actor.id)
            granted = facilities(db, user)
        return Catalog(facilities=granted, provider=self.provider.mode, model=self.provider.model,
                       runs=() if user.role == "executive" else visible_runs(self.store, granted, Selection()),
                       reports=visible_reports(self.reports, user, granted, Selection(), approved_only=False))

    def save(self, db: sqlite3.Connection, run: Execution, *, expires: float) -> None:
        db.execute("UPDATE agent_executions SET state=?,payload=?,expires=? WHERE id=?",
                   (run.state, run.model_dump_json(), expires, str(run.id)))

    def read(self, db: sqlite3.Connection, identifier: str, actor: str | None = None) -> tuple[Execution, Selection, float]:
        row = db.execute("SELECT payload,selection,expires FROM agent_executions WHERE id=? AND (CAST(? AS TEXT) IS NULL OR actor=?)",
                         (identifier, actor, actor)).fetchone()
        if not row:
            raise AccessError(404, "execution_not_found", "Execution unavailable in your scope.")
        return Execution.model_validate_json(row[0]), Selection.model_validate_json(row[1]), row[2]

    def enqueue(self, actor: User, correlation: str, question: Question) -> Execution:
        run = Execution(id=uuid4(), actor_id=UUID(actor.id), correlation_id=UUID(correlation), created_at=now(),
                        state="QUEUED", language=question.language)
        with self.store.transaction(write=True) as db:
            active_actor(db, actor.id)
            self.expire(db)
            total, own = db.execute(
                "SELECT COUNT(*),SUM(CASE WHEN actor=? THEN 1 ELSE 0 END) FROM agent_executions WHERE state='QUEUED' OR worker_active=1",
                (actor.id,),
            ).fetchone()
            if total >= MAX_PENDING or (own or 0) >= MAX_PER_ACTOR:
                raise AccessError(429, "copilot_busy", "Wait for an active Copilot execution to finish.")
            db.execute("INSERT INTO agent_executions(id,actor,expires,state,selection,payload) VALUES(?,?,?,?,?,?)",
                       (str(run.id), actor.id, time() + LEASE_SECONDS, run.state,
                        question.selection.model_dump_json(), run.model_dump_json()))
            record(db, actor.id, correlation, "copilot.queued", str(run.id))
        return run

    def expire(self, db: sqlite3.Connection) -> None:
        db.execute("UPDATE agent_executions SET worker_active=0 WHERE worker_active=1 AND expires<=?",
                   (time() - WORKER_RECOVERY_SECONDS,))
        pending = db.execute(
            "SELECT payload FROM agent_executions WHERE state IN ('QUEUED','RUNNING','AWAITING_CONFIRMATION') AND expires<=?",
            (time(),),
        ).fetchall()
        for (payload,) in pending:
            run = Execution.model_validate_json(payload)
            ended = run.model_copy(update={"state": "FAILED", "error": "execution_expired",
                                          "answer": answer(run.language, "failed"), "evidence": "not_applicable"})
            self.save(db, ended, expires=time())
            record(db, str(run.actor_id), str(run.correlation_id), "copilot.expired", str(run.id), outcome="failed")

    def context(self, run: Execution, deadline: float, checkpoint: Callable[[], None]) -> ToolContext:
        return ToolContext(self.store, self.reports, str(run.actor_id), run.id, str(run.correlation_id), deadline, checkpoint)

    def run(self, queued: Execution, question: Question) -> None:
        identifier, actor = str(queued.id), str(queued.actor_id)
        with self.store.transaction(write=True) as db:
            initial, _, expires = self.read(db, identifier, actor)
            if initial.state != "QUEUED" or time() >= expires:
                return
            self.save(db, initial.model_copy(update={"state": "RUNNING"}), expires=expires)
            db.execute("UPDATE agent_executions SET worker_active=1 WHERE id=?", (identifier,))
        try:
            self.execute(queued, question)
        finally:
            with self.store.transaction(write=True) as db:
                db.execute("UPDATE agent_executions SET worker_active=0 WHERE id=?", (identifier,))

    def execute(self, queued: Execution, question: Question) -> None:
        identifier, actor, correlation = str(queued.id), str(queued.actor_id), str(queued.correlation_id)
        started = perf_counter()

        def checkpoint():
            if perf_counter() - started >= WORK_SECONDS:
                raise AccessError(408, "execution_timeout", "The Copilot reached its time budget.")
            with self.store.transaction() as db:
                state, lease = db.execute("SELECT state,expires FROM agent_executions WHERE id=?", (identifier,)).fetchone()
            if state != "RUNNING":
                raise AccessError(409, "execution_cancelled", "The execution was stopped.")
            if time() >= lease:
                raise AccessError(408, "execution_timeout", "The Copilot reached its time budget.")

        ctx = self.context(queued, started + WORK_SECONDS, checkpoint)
        tools: list[ToolSummary] = []
        result = queued
        try:
            result = self.compute(ctx, result, question, tools, lambda plan: self.note_plan(identifier, plan))
        except AccessError as exc:
            if exc.code == "execution_cancelled":
                return
            refused = exc.status in {403, 404}
            no_scope = exc.status == 422
            result = result.model_copy(update={
                "state": "REFUSED" if refused else "ABSTAINED" if no_scope else "FAILED",
                "evidence": "rejected" if exc.code == "evidence_invalid" else "not_applicable",
                "error": exc.code, "answer": answer(queued.language, "refused" if refused else "scope_required" if no_scope else "failed"),
            })
        except (ValueError, *storage_error_types()):
            result = result.model_copy(update={"state": "FAILED", "error": "execution_failed",
                                             "evidence": "rejected", "answer": answer(queued.language, "failed")})
        result = result.model_copy(update={"tools": tuple(tools), "duration_ms": round((perf_counter() - started) * 1000, 2)})
        with self.store.transaction(write=True) as db:
            current, _, expires = self.read(db, identifier, actor)
            if current.state != "RUNNING":
                return
            result = result.model_copy(update={"intent": result.intent or current.intent, "agent": result.agent or current.agent})
            if result.state == "AWAITING_CONFIRMATION":
                total, own = db.execute(
                    """SELECT COUNT(*),SUM(actor=?) FROM agent_executions
                       WHERE state='AWAITING_CONFIRMATION' AND expires>?""", (actor, time()),
                ).fetchone()
                if total >= MAX_PROPOSALS or (own or 0) >= MAX_PROPOSALS_PER_ACTOR:
                    result = result.model_copy(update={"state": "ABSTAINED", "error": "confirmation_budget",
                                                      "answer": answer(queued.language, "pending_limit")})
            self.save(db, result, expires=time() + CONFIRM_SECONDS if result.state == "AWAITING_CONFIRMATION" else expires)
            record(db, actor, correlation, "copilot.completed", identifier,
                   outcome=result.state.lower(), evidence=result.evidence, agent=result.agent or "none",
                   provider=result.provider, tool_count=len(tools))

    def note_plan(self, identifier: str, plan: Plan) -> None:
        with self.store.transaction(write=True) as db:
            current, _, expires = self.read(db, identifier)
            if current.state == "RUNNING":
                self.save(db, current.model_copy(update={"intent": plan.intent, "agent": plan.agent}), expires=expires)

    def compute(self, ctx: ToolContext, result: Execution, question: Question,
                summaries: list[ToolSummary], note_plan: Callable[[Plan], None]) -> Execution:
        ctx.access("admin", "analyst", "reviewer", "executive")
        routing = route(question.question)
        if routing.refused or not compatible_mentions(question):
            return self.abstain(result, "refused" if routing.refused else "scope_required", refused=routing.refused)
        candidates = routing.candidates
        if not candidates:
            return self.abstain(result, routing.limitation or "unsupported")
        adjusted = {"provider": "deterministic", "model": None, "provider_error": None}
        if len(candidates) > 1 and self.provider.mode != "deterministic":
            for _ in range(PROVIDER_ATTEMPTS):
                ctx.checkpoint()
                try:
                    choice = self.provider.classify(candidates, question.language, PROVIDER_SECONDS)
                    if choice not in candidates or choice == "draft":
                        raise ProviderError("provider_invalid")
                    candidates = (choice,)
                    adjusted = {"provider": self.provider.mode, "model": self.provider.model, "provider_error": None}
                    break
                except ProviderError as exc:
                    adjusted["provider_error"] = "provider_invalid" if str(exc) == "provider_invalid" else "provider_unavailable"
                    if adjusted["provider_error"] == "provider_invalid":
                        break
        result = result.model_copy(update=adjusted)
        if len(candidates) != 1:
            return self.abstain(result, "ambiguous")
        plan = validated_plan(candidates[0])
        if len(plan.tools) > TOOL_LIMIT:
            raise AccessError(409, "tool_budget", "The plan exceeds the tool budget.")
        note_plan(plan)
        if plan.intent == "draft":
            ctx.access(*WRITE)
            ctx.scope(question.selection, full=True)
        facts = tuple(self.call_tool(ctx, name, question.selection, summaries) for name in plan.tools)
        if any(fact.groups for fact in facts):
            has_values = any(group.metrics.valid_unit_days for fact in facts for group in fact.groups)
            if not has_values:
                return self.abstain(result.model_copy(update={"intent": plan.intent, "agent": plan.agent}),
                                    "insufficient", facts=facts)
        if plan.intent in {"reports", "report_status", "runs"} and not facts[0].references:
            return self.abstain(result.model_copy(update={"intent": plan.intent, "agent": plan.agent}), "insufficient")
        return result.model_copy(update={
            "intent": plan.intent, "agent": plan.agent,
            "state": "AWAITING_CONFIRMATION" if plan.intent == "draft" else "SUCCEEDED",
            "evidence": "verified", "answer": answer(question.language, plan.intent, facts),
        })

    def abstain(self, run: Execution, key: str, *, refused: bool = False, facts: tuple[Fact, ...] = ()) -> Execution:
        return run.model_copy(update={"state": "REFUSED" if refused else "ABSTAINED", "error": key,
                                      "evidence": "verified" if facts else "not_applicable",
                                      "answer": answer(run.language, key, facts)})

    def call_tool(self, ctx: ToolContext, name: ToolName, selection: Selection, summaries: list[ToolSummary]) -> Fact:
        if len(summaries) >= TOOL_LIMIT:
            raise AccessError(409, "tool_budget", "The tool call budget has been exhausted.")
        start = perf_counter()
        tool = TOOLS[name]
        outcome = "success"
        try:
            fact = run_read_tool(ctx, name, selection)
            verify(ctx, selection, fact)
            ctx.checkpoint()
            if perf_counter() - start >= tool.timeout_seconds:
                raise AccessError(408, "tool_timeout", "The tool and evidence check reached the time budget.")
            return fact
        except AccessError as exc:
            outcome = "refused" if exc.status in {403, 404} else "failed"
            raise
        except (ValueError, *storage_error_types()):
            outcome = "failed"
            raise
        finally:
            elapsed = round((perf_counter() - start) * 1000, 2)
            summaries.append(ToolSummary(name=name, access=tool.access, outcome=outcome, duration_ms=elapsed))
            with self.store.transaction(write=True) as db:
                current, _, expires = self.read(db, str(ctx.run_id), ctx.actor_id)
                self.save(db, current.model_copy(update={"tools": tuple(summaries)}), expires=expires)
                record(db, ctx.actor_id, ctx.correlation_id, "copilot.tool", str(ctx.run_id),
                       outcome=outcome, tool=name, version=tool.version, access=tool.access)

    def get(self, actor: User, identifier: UUID) -> Execution:
        with self.store.transaction(write=True) as db:
            self.expire(db)
            run, _, _ = self.read(db, str(identifier), actor.id)
            user = active_actor(db, actor.id)
            granted = set(facilities(db, user))
        if run.answer:
            for ref in (ref for fact in run.answer.facts for ref in fact.references):
                if not set(ref.facilities) <= granted:
                    raise AccessError(404, "execution_not_found", "Execution unavailable in your scope.")
                if ref.report_id:
                    visible_report(self.reports, user, ref.report_id, ref.report_version, tuple(granted),
                                   approved_only=False)
        return run

    def history(self, actor: User, limit: int, offset: int, all_actors: bool) -> tuple[Execution, ...]:
        with self.store.transaction(write=True) as db:
            self.expire(db)
            user = active_actor(db, actor.id)
            if all_actors:
                permit(user, "admin")
            result = db.execute(
                """SELECT payload FROM agent_executions WHERE (? OR actor=?)
                   ORDER BY rowid DESC LIMIT ? OFFSET ?""", (all_actors, actor.id, limit, offset),
            ).fetchall()
        return tuple(Execution.model_validate_json(payload).model_copy(update={"answer": None}) for (payload,) in result)

    def cancel(self, actor: User, identifier: UUID, correlation: str) -> Execution:
        with self.store.transaction(write=True) as db:
            user = active_actor(db, actor.id)
            run, _, expires = self.read(db, str(identifier), None if user.role == "admin" else actor.id)
            if run.state not in {*ACTIVE, "AWAITING_CONFIRMATION"}:
                raise AccessError(409, "not_cancellable", "This execution has ended.")
            ended = run.model_copy(update={"state": "CANCELLED", "answer": answer(run.language, "cancelled"),
                                          "evidence": "not_applicable", "error": "cancelled"})
            self.save(db, ended, expires=expires)
            record(db, actor.id, correlation, "copilot.cancelled", str(identifier), outcome="cancelled")
        return ended.model_copy(update={"answer": None}) if str(run.actor_id) != actor.id else ended

    def confirm(self, actor: User, identifier: UUID, correlation: str) -> Execution:
        tool = TOOLS["draft"]
        started = perf_counter()
        with self.store.transaction(write=True) as db:
            ready, selected, expires = self.read(db, str(identifier), actor.id)
            user = permit(active_actor(db, actor.id), *tool.roles)
            if ready.state != "AWAITING_CONFIRMATION" or ready.evidence != "verified" or time() >= expires:
                raise AccessError(409, "confirmation_unavailable", "The draft proposal is no longer active.")
            ref = resolve_run(self.store, user, selected, facilities(db, user), full=True).ref
            draft = self.reports.create_in(db, user, ref.run_id, correlation)
            if perf_counter() - started >= tool.timeout_seconds:
                raise AccessError(408, "tool_timeout", "Draft creation reached its time budget.")
            elapsed = round((perf_counter() - started) * 1000, 2)
            summary = ToolSummary(name="draft", access="write", outcome="success", duration_ms=elapsed)
            facts = (*ready.answer.facts, Fact(tool="draft", references=(ref,), draft=draft))
            confirmed = ready.model_copy(update={"state": "SUCCEEDED", "tools": (*ready.tools, summary),
                "duration_ms": round((ready.duration_ms or 0) + elapsed, 2),
                "answer": answer(ready.language, "draft_created", facts)})
            self.save(db, confirmed, expires=time())
            record(db, user.id, correlation, "copilot.tool", str(identifier), tool=tool.name, version=tool.version,
                   access=tool.access)
            record(db, user.id, correlation, "copilot.draft_confirmed", str(identifier), report_id=draft.report_id)
        return confirmed

    # -----------------------------------------------------------------------
    # Phase 1A Agent-First Checkpointed Orchestrator (/v2/agent/*)
    # -----------------------------------------------------------------------

    def list_agent_tools(self) -> tuple[dict[str, Any], ...]:
        return tuple(
            {
                "name": tool.name,
                "version": tool.version,
                "description_ar": tool.description_ar,
                "description_en": tool.description_en,
                "access": tool.access,
                "roles": list(tool.roles),
                "timeout_seconds": tool.timeout_seconds,
                "idempotent": tool.idempotent,
                "parameters_schema": tool.input_model.model_json_schema(),
            }
            for tool in AGENT_TOOLS.values()
        )

    def _tool_specs_for_role(self, role: str) -> tuple[LLMToolSpec, ...]:
        return tuple(
            LLMToolSpec(
                name=tool.name,
                description=tool.description_en,
                access=tool.access,
                parameters_schema=tool.input_model.model_json_schema(),
            )
            for tool in AGENT_TOOLS.values()
            if role in tool.roles
        )

    def list_institutional_policies(self) -> dict[str, Any]:
        with self.store.transaction() as db:
            versions = list_policy_versions(db)
        return {
            "policy_versions": [v.model_dump() for v in versions],
            "conflicts": [c.model_dump() for c in CONFLICT_REGISTRY],
        }

    def provider_status(self) -> dict[str, Any]:
        return {
            "mode": self.agent_provider.mode,
            "provider_name": self.agent_provider.provider_name,
            "model": self.agent_provider.model,
            "execution_tier": self.agent_provider.execution_tier,
            "supports_tool_calling": self.agent_provider.supports_tool_calling,
            "external_egress_allowed": self.agent_provider.mode == "external",
        }

    def _now_iso(self) -> str:
        return datetime.now(UTC).isoformat(timespec="microseconds")

    def _row_to_execution(self, row: tuple[Any, ...], *, trace_count: int = 0, checkpoint_count: int = 0) -> AgentTaskExecution:
        return AgentTaskExecution(
            id=UUID(row[0]),
            actor_id=UUID(row[1]),
            correlation_id=UUID(row[2]),
            language=row[3],
            mode=row[4],
            state=row[5],
            execution_tier=row[6],
            provider_name=row[7],
            model=row[8],
            plan_version=int(row[9]),
            replan_count=int(row[10]),
            active_plan=TaskPlan.model_validate_json(row[11]) if row[11] else None,
            plan_history=tuple(TaskPlan.model_validate(item) for item in json.loads(row[12] or "[]")),
            result=AgentTaskResult.model_validate_json(row[13]) if row[13] else None,
            verification=json.loads(row[14]) if row[14] else None,
            evidence=(
                "verified"
                if (row[14] and json.loads(row[14]).get("status") == "verified")
                else ("rejected" if (row[14] and json.loads(row[14]).get("status") == "rejected") else "not_applicable")
            ),
            scope_facility_ids=tuple(json.loads(row[15] or "[]")),
            error_code=row[16],
            created_at=row[17],
            updated_at=row[18],
            trace_count=trace_count,
            checkpoint_count=checkpoint_count,
        )

    def _load_task_row(self, db: Any, task_id: str, actor_id: str | None = None) -> tuple[Any, ...]:
        row = db.execute(
            """SELECT id, actor_id, correlation_id, language, mode, state, execution_tier,
                      provider_name, model, plan_version, replan_count, active_plan_json,
                      plan_history_json, result_json, verification_json, scope_facility_ids_json,
                      error_code, created_at, updated_at, expires, worker_active
               FROM agent_tasks
               WHERE id = ? AND (CAST(? AS TEXT) IS NULL OR actor_id = ?)""",
            (task_id, actor_id, actor_id),
        ).fetchone()
        if not row:
            raise AccessError(404, "agent_task_not_found", "Agent task unavailable in your scope.")
        return row

    def _task_counts(self, db: Any, task_id: str) -> tuple[int, int]:
        t_cnt = db.execute("SELECT COUNT(*) FROM agent_task_traces WHERE task_id = ?", (task_id,)).fetchone()[0]
        c_cnt = db.execute("SELECT COUNT(*) FROM agent_task_checkpoints WHERE task_id = ?", (task_id,)).fetchone()[0]
        return int(t_cnt), int(c_cnt)

    def _save_checkpoint(
        self,
        db: Any,
        *,
        task_id: str,
        checkpoint_seq: int,
        plan_version: int,
        state: str,
        completed_steps: list[str],
        memory_envelope: dict[str, Any],
    ) -> None:
        db.execute(
            """INSERT INTO agent_task_checkpoints
               (id, task_id, checkpoint_seq, plan_version, state, completed_steps_json, working_memory_json, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                str(uuid4()),
                task_id,
                checkpoint_seq,
                plan_version,
                state,
                json.dumps(completed_steps, ensure_ascii=False),
                json.dumps(memory_envelope, ensure_ascii=False),
                self._now_iso(),
            ),
        )

    def _append_trace(
        self,
        db: Any,
        *,
        task_id: str,
        seq: int,
        step_id: str,
        tool_name: str,
        tool_version: str,
        access_mode: str,
        status: str,
        args_redacted: dict[str, Any],
        output_digest: str | None,
        duration_ms: float,
        error_code: str | None,
    ) -> None:
        db.execute(
            """INSERT INTO agent_task_traces
               (id, task_id, seq, step_id, tool_name, tool_version, access_mode, status,
                arguments_redacted_json, output_digest, duration_ms, error_code, recorded_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                str(uuid4()),
                task_id,
                seq,
                step_id,
                tool_name,
                tool_version,
                access_mode,
                status,
                json.dumps(args_redacted, ensure_ascii=False),
                output_digest,
                duration_ms,
                error_code,
                self._now_iso(),
            ),
        )

    def _trusted_dataset_classification(self, db: Any, mode: str) -> TrustedDatasetClassification:
        """Compute verified dataset classification from persisted DB state, never caller assertions alone."""
        if mode != "synthetic":
            return TrustedDatasetClassification(
                is_verified_synthetic=False,
                classification="institutional_aggregate_internal",
                blocking_reasons=("non_synthetic_execution_mode",),
            )
        bad_docs = db.execute(
            "SELECT COUNT(*) FROM source_documents WHERE data_classification != 'synthetic_demonstration'"
        ).fetchone()[0]
        bad_facs = db.execute(
            "SELECT COUNT(*) FROM facilities WHERE verification_status != 'synthetic_fixture'"
        ).fetchone()[0]
        reasons: list[str] = []
        if int(bad_docs) > 0:
            reasons.append("non_synthetic_source_documents_present")
        if int(bad_facs) > 0:
            reasons.append("non_synthetic_facilities_present")
        if reasons:
            return TrustedDatasetClassification(
                is_verified_synthetic=False,
                classification="institutional_aggregate_internal",
                blocking_reasons=tuple(reasons),
            )
        return TrustedDatasetClassification(
            is_verified_synthetic=True,
            classification="synthetic_demonstration",
        )

    def _expire_tasks(self, db: Any) -> None:
        db.execute(
            "UPDATE agent_tasks SET worker_active = 0 WHERE worker_active = 1 AND expires <= ?",
            (time() - WORKER_RECOVERY_SECONDS,),
        )
        stale = db.execute(
            "SELECT id, actor_id, correlation_id, state, active_plan_json FROM agent_tasks "
            "WHERE state IN ('QUEUED','PLANNING','RUNNING','AWAITING_CONFIRMATION') AND expires <= ?",
            (time(),),
        ).fetchall()
        now_iso = self._now_iso()
        for tid, aid, corr, st, active_plan_json in stale:
            has_cp = db.execute(
                "SELECT 1 FROM agent_task_checkpoints WHERE task_id = ? AND checkpoint_seq >= 1 LIMIT 1",
                (tid,),
            ).fetchone()
            if st in {"PLANNING", "RUNNING"} and active_plan_json and has_cp:
                db.execute(
                    "UPDATE agent_tasks SET state = 'PAUSED', error_code = 'worker_interrupted_recoverable', "
                    "worker_active = 0, updated_at = ? WHERE id = ?",
                    (now_iso, tid),
                )
                record(db, aid, corr, "agent.task_recovered_to_paused", tid, outcome="paused")
            else:
                db.execute(
                    "UPDATE agent_tasks SET state = 'FAILED', error_code = 'execution_expired', "
                    "worker_active = 0, updated_at = ? WHERE id = ?",
                    (now_iso, tid),
                )
                record(db, aid, corr, "agent.task_expired", tid, outcome="failed")

    def enqueue_task(self, actor: User, correlation: str, req: AgentTaskRequest) -> AgentTaskExecution:
        task_id = str(uuid4())
        now_iso = self._now_iso()
        expires = time() + LEASE_SECONDS
        with self.store.transaction(write=True) as db:
            permit(active_actor(db, actor.id), *ALL)
            self._expire_tasks(db)
            total, own = db.execute(
                """SELECT COUNT(*), SUM(CASE WHEN actor_id = ? THEN 1 ELSE 0 END)
                   FROM agent_tasks WHERE state IN ('QUEUED','PLANNING','RUNNING') OR worker_active = 1""",
                (actor.id,),
            ).fetchone()
            if (total or 0) >= MAX_PENDING or (own or 0) >= MAX_PER_ACTOR:
                raise AccessError(429, "agent_busy", "Wait for an active agent task to finish.")
            db.execute(
                """INSERT INTO agent_tasks (
                       id, actor_id, correlation_id, language, mode, state, execution_tier,
                       provider_name, model, plan_version, replan_count, active_plan_json,
                       plan_history_json, result_json, verification_json, scope_facility_ids_json,
                       error_code, expires, worker_active, created_at, updated_at
                   ) VALUES (?, ?, ?, ?, ?, 'QUEUED', ?, ?, ?, 0, 0, NULL, '[]', NULL, NULL, '[]', NULL, ?, 0, ?, ?)""",
                (
                    task_id,
                    actor.id,
                    correlation,
                    req.language,
                    req.mode,
                    self.agent_provider.execution_tier,
                    self.agent_provider.provider_name,
                    self.agent_provider.model,
                    expires,
                    now_iso,
                    now_iso,
                ),
            )
            self._save_checkpoint(
                db,
                task_id=task_id,
                checkpoint_seq=0,
                plan_version=0,
                state="QUEUED",
                completed_steps=[],
                memory_envelope={"_request": req.model_dump(mode="json"), "working_memory": {}, "provider_fallback": False},
            )
            record(db, actor.id, correlation, "agent.task_queued", task_id, mode=req.mode, tier=self.agent_provider.execution_tier)
            row = self._load_task_row(db, task_id, actor.id)
            return self._row_to_execution(row, trace_count=0, checkpoint_count=1)

    def _to_task_plan(
        self,
        plan_resp: LLMPlanResponse,
        *,
        plan_version: int,
        tier: str,
        provider_name: str,
        model: str | None,
    ) -> TaskPlan:
        steps: list[TaskStep] = []
        for idx, prop in enumerate(plan_resp.steps, start=1):
            sid = prop.step_id or f"step_{plan_version}_{idx}_{prop.tool_name}"
            steps.append(
                TaskStep(
                    step_id=sid,
                    tool_name=prop.tool_name,
                    title_ar=prop.title_ar,
                    title_en=prop.title_en,
                    arguments=dict(prop.arguments),
                    depends_on=prop.depends_on,
                    requires_confirmation=prop.requires_confirmation,
                )
            )
        return TaskPlan(
            plan_version=plan_version,
            goal_ar=plan_resp.goal_ar,
            goal_en=plan_resp.goal_en,
            subtasks=plan_resp.subtasks,
            steps=tuple(steps),
            generated_by_tier=tier,  # type: ignore[arg-type]
            provider_name=provider_name,
            model=model,
        )

    def _validate_plan_tools(self, plan_resp: LLMPlanResponse, actor_role: str, max_steps: int) -> None:
        if len(plan_resp.steps) > max_steps:
            raise AccessError(409, "step_budget_exceeded", "The generated plan exceeds the maximum step budget.")
        for step in plan_resp.steps:
            spec = AGENT_TOOLS.get(step.tool_name)
            if spec is None:
                raise AccessError(403, "tool_denied", f"Tool '{step.tool_name}' is not in the closed agent registry.")
            if actor_role not in spec.roles:
                raise AccessError(403, "tool_role_denied", f"Role '{actor_role}' is not permitted to run '{step.tool_name}'.")

    def _bind_step_arguments(
        self,
        step: TaskStep,
        req: AgentTaskRequest,
        working_memory: dict[str, Any],
    ) -> dict[str, Any]:
        args = dict(step.arguments)
        hints = req.scope_hints
        if step.tool_name == "list_authorized_facilities":
            if "query" not in args and (hints.facility_id or hints.facility_code):
                args["query"] = hints.facility_id or hints.facility_code
        elif step.tool_name in {"discover_permitted_sources", "inspect_reconciliation_status"}:
            if not args.get("period_key"):
                pk = hints.period_key or working_memory.get("latest_period_key")
                if pk:
                    args["period_key"] = pk
            if step.tool_name == "inspect_reconciliation_status" and not args.get("facility_id"):
                matched = working_memory.get("matched_facility_ids") or []
                if hints.facility_id:
                    args["facility_id"] = hints.facility_id
                elif len(matched) == 1:
                    args["facility_id"] = matched[0]
        elif step.tool_name == "compute_critical_care_kpis":
            if not args.get("period_key"):
                pk = hints.period_key or working_memory.get("latest_period_key")
                if pk:
                    args["period_key"] = pk
            if not args.get("reference_period_key") and hints.reference_period_key:
                args["reference_period_key"] = hints.reference_period_key
            if not args.get("facility_id"):
                matched = working_memory.get("matched_facility_ids") or []
                if hints.facility_id:
                    args["facility_id"] = hints.facility_id
                elif len(matched) == 1:
                    args["facility_id"] = matched[0]
            if not args.get("reporting_group_id") and hints.reporting_group_id:
                args["reporting_group_id"] = hints.reporting_group_id
            if not args.get("care_type"):
                args["care_type"] = hints.care_type
            if not args.get("specialty_code") and hints.specialty_code:
                args["specialty_code"] = hints.specialty_code
        elif step.tool_name == "evaluate_policy_comparison":
            args.setdefault("mode", req.mode)
            args.setdefault("threshold_pct", hints.threshold_pct)
            args.setdefault("operator", hints.operator)
            if "round_baseline_before_pct_change" not in args and hints.round_baseline_before_pct_change is not None:
                args["round_baseline_before_pct_change"] = hints.round_baseline_before_pct_change
            kpi_data = working_memory.get("critical_care_kpis") or {}
            summary = kpi_data.get("summary") or {}
            comp = kpi_data.get("comparison") or {}
            ref_sum = comp.get("reference_summary") or {}
            if args.get("current_value") is None and summary.get("weighted_occupancy_pct") is not None:
                args["current_value"] = summary["weighted_occupancy_pct"]
            if args.get("baseline_value") is None and ref_sum.get("weighted_occupancy_pct") is not None:
                args["baseline_value"] = ref_sum["weighted_occupancy_pct"]
            if not args.get("effective_date"):
                pk = kpi_data.get("active_period") or hints.period_key or working_memory.get("latest_period_key")
                if pk:
                    args["effective_date"] = f"{pk}-01"
        elif step.tool_name == "inspect_critical_care_snapshots":
            if not args.get("period_key"):
                pk = hints.period_key or working_memory.get("latest_period_key")
                if pk:
                    args["period_key"] = pk
            if not args.get("facility_id"):
                matched = working_memory.get("matched_facility_ids") or []
                if hints.facility_id:
                    args["facility_id"] = hints.facility_id
                elif len(matched) == 1:
                    args["facility_id"] = matched[0]
        elif step.tool_name == "inspect_legacy_capacity_runs":
            if not args.get("run_id") and hints.run_id:
                args["run_id"] = str(hints.run_id)
        elif step.tool_name == "propose_critical_care_snapshot":
            if not args.get("period_key"):
                kpi_data = working_memory.get("critical_care_kpis") or {}
                pk = kpi_data.get("active_period") or hints.period_key or working_memory.get("latest_period_key")
                if pk:
                    args["period_key"] = pk
            if not args.get("reference_period_key") and hints.reference_period_key:
                args["reference_period_key"] = hints.reference_period_key
        elif step.tool_name in {"retrieve_institutional_knowledge", "inspect_cell_evidence", "diagnose_discrepancies"}:
            if not args.get("period_key"):
                kpi_data = working_memory.get("critical_care_kpis") or {}
                pk = kpi_data.get("active_period") or hints.period_key or working_memory.get("latest_period_key")
                if pk:
                    args["period_key"] = pk
                elif step.tool_name != "retrieve_institutional_knowledge":
                    args["period_key"] = "2026-10"
            if not args.get("facility_id"):
                matched = working_memory.get("matched_facility_ids") or []
                if hints.facility_id:
                    args["facility_id"] = hints.facility_id
                elif len(matched) == 1:
                    args["facility_id"] = matched[0]
        elif step.tool_name == "propose_discrepancy_resolution":
            if not args.get("issue_id"):
                diag = working_memory.get("discrepancy_diagnosis") or {}
                for a in diag.get("assessments") or ():
                    if a.get("status") != "RESOLVED" and a.get("issue_id"):
                        args["issue_id"] = a["issue_id"]
                        break
                if not args.get("issue_id"):
                    recon = working_memory.get("reconciliation") or {}
                    for iss in recon.get("issues") or ():
                        if iss.get("status") != "RESOLVED" and iss.get("id"):
                            args["issue_id"] = iss["id"]
                            break
        return args

    def _record_tool_memory(
        self,
        tool_name: str,
        output_dict: dict[str, Any],
        working_memory: dict[str, Any],
        touched_facilities: set[str],
    ) -> None:
        if tool_name == "list_authorized_facilities":
            raw_facs = output_dict.get("facilities") or []
            sanitized_facs = []
            for f in raw_facs:
                fc = dict(f)
                for key in ("name_ar", "name_en"):
                    if isinstance(fc.get(key), str):
                        fc[key] = sanitize_untrusted_text(fc[key], max_len=160)
                if isinstance(fc.get("aliases"), list):
                    fc["aliases"] = [
                        {**a, "raw_alias": sanitize_untrusted_text(str(a.get("raw_alias") or ""), max_len=120)}
                        if isinstance(a, dict) else a
                        for a in fc["aliases"]
                    ]
                sanitized_facs.append(fc)
            matched = output_dict.get("matched_facility_ids") or []
            working_memory["facilities"] = sanitized_facs
            working_memory["matched_facility_ids"] = matched
            for f in sanitized_facs:
                if f.get("id"):
                    if not matched or f["id"] in matched:
                        touched_facilities.add(f["id"])
        elif tool_name == "list_reporting_periods":
            working_memory["periods"] = output_dict.get("periods") or []
            if output_dict.get("latest_period_key"):
                working_memory["latest_period_key"] = output_dict["latest_period_key"]
        elif tool_name == "discover_permitted_sources":
            working_memory["sources"] = output_dict
            for d in output_dict.get("documents") or ():
                if d.get("facility_id"):
                    touched_facilities.add(d["facility_id"])
        elif tool_name == "inspect_reconciliation_status":
            working_memory["reconciliation"] = output_dict
            for iss in output_dict.get("issues") or ():
                if iss.get("facility_id"):
                    touched_facilities.add(iss["facility_id"])
        elif tool_name == "compute_critical_care_kpis":
            sanitized_kpi = dict(output_dict)
            if isinstance(sanitized_kpi.get("facility_comparison"), list):
                cleaned_fc = []
                for fc in sanitized_kpi["facility_comparison"]:
                    if isinstance(fc, dict):
                        fcc = dict(fc)
                        for key in ("name_ar", "name_en", "facility_name_ar", "facility_name_en"):
                            if isinstance(fcc.get(key), str):
                                fcc[key] = sanitize_untrusted_text(fcc[key], max_len=160)
                        cleaned_fc.append(fcc)
                    else:
                        cleaned_fc.append(fc)
                sanitized_kpi["facility_comparison"] = cleaned_fc
            if isinstance(sanitized_kpi.get("over_100_anomalies"), list):
                cleaned_anom = []
                for item in sanitized_kpi["over_100_anomalies"]:
                    if isinstance(item, dict):
                        ic = dict(item)
                        for key in ("name_ar", "name_en", "note_ar", "note_en"):
                            if isinstance(ic.get(key), str):
                                ic[key] = sanitize_untrusted_text(ic[key], max_len=200)
                        cleaned_anom.append(ic)
                    else:
                        cleaned_anom.append(item)
                sanitized_kpi["over_100_anomalies"] = cleaned_anom
            working_memory["critical_care_kpis"] = sanitized_kpi
            for fc in sanitized_kpi.get("facility_comparison") or ():
                if fc.get("facility_id"):
                    touched_facilities.add(fc["facility_id"])
        elif tool_name == "evaluate_policy_comparison":
            working_memory["policy_comparison"] = output_dict
        elif tool_name == "inspect_critical_care_snapshots":
            snaps = output_dict.get("snapshots") or []
            obs = []
            for item in output_dict.get("observations") or []:
                oc = dict(item)
                for key in ("title_ar", "title_en", "analyst_interpretation"):
                    if isinstance(oc.get(key), str):
                        oc[key] = sanitize_untrusted_text(oc[key], max_len=240)
                obs.append(oc)
            working_memory["snapshots"] = {"snapshots": snaps, "observations": obs}
        elif tool_name == "inspect_legacy_capacity_runs":
            working_memory["legacy_runs"] = output_dict
        elif tool_name == "propose_critical_care_snapshot":
            if output_dict.get("ready_to_seal"):
                working_memory["pending_confirmation"] = output_dict
            else:
                working_memory["snapshot_blocked"] = output_dict
        elif tool_name == "retrieve_institutional_knowledge":
            cleaned_ik = dict(output_dict)
            if isinstance(cleaned_ik.get("operational_context_events"), list):
                cleaned_events = []
                for ev in cleaned_ik["operational_context_events"]:
                    if isinstance(ev, dict):
                        evc = dict(ev)
                        for key in ("summary_ar", "summary_en", "documented_source_ref"):
                            if isinstance(evc.get(key), str):
                                evc[key] = sanitize_untrusted_text(evc[key], max_len=240)
                        cleaned_events.append(evc)
                    else:
                        cleaned_events.append(ev)
                cleaned_ik["operational_context_events"] = cleaned_events
            working_memory["institutional_knowledge"] = cleaned_ik
        elif tool_name == "inspect_cell_evidence":
            working_memory["cell_evidence"] = output_dict
            for ce in output_dict.get("items") or ():
                if ce.get("facility_id"):
                    touched_facilities.add(ce["facility_id"])
        elif tool_name == "diagnose_discrepancies":
            working_memory["discrepancy_diagnosis"] = output_dict
            for a in output_dict.get("assessments") or ():
                if a.get("facility_id"):
                    touched_facilities.add(a["facility_id"])
        elif tool_name == "propose_discrepancy_resolution":
            if output_dict.get("ready_to_apply"):
                working_memory["pending_confirmation"] = output_dict
            else:
                working_memory["discrepancy_proposal_blocked"] = output_dict

    def _llm_timeout_seconds(self) -> float:
        if self.agent_provider.execution_tier in {"local_llm", "external_llm"}:
            try:
                return max(5.0, float(os.environ.get("GOTHI_AGENT_LLM_TIMEOUT_SECONDS", "20.0")))
            except ValueError:
                return 20.0
        return 5.0

    def _run_checkpointed_steps(
        self,
        *,
        task_id: str,
        actor: User,
        correlation: str,
        req: AgentTaskRequest,
        active_plan: TaskPlan,
        plan_history: list[TaskPlan],
        completed_steps: list[str],
        working_memory: dict[str, Any],
        touched_facilities: set[str],
        checkpoint_seq: int,
        trace_seq: int,
        replan_count: int,
        provider_fallback: bool,
        provider_error: str | None,
        used_tier: str,
        used_provider_name: str,
        used_model: str | None,
        pause_after_step: int | None,
    ) -> AgentTaskExecution:
        started = perf_counter()
        llm_secs = self._llm_timeout_seconds()
        deadline = started + max(WORK_SECONDS, 15.0, llm_secs * 2.5)

        def check_live():
            if perf_counter() >= deadline:
                raise AccessError(408, "execution_timeout", "The agent task exceeded its time budget.")
            with self.store.transaction() as db:
                st, exp = db.execute("SELECT state, expires FROM agent_tasks WHERE id = ?", (task_id,)).fetchone()
                live_actor = active_actor(db, actor.id)
                if live_actor.role != "admin":
                    allowed_facs = set(granted_facility_ids(db, live_actor))
                    if req.scope_hints.facility_id and req.scope_hints.facility_id not in allowed_facs:
                        raise AccessError(403, "facility_scope_denied", "Facility grants revoked during task execution.")
                    if touched_facilities and not touched_facilities <= allowed_facs:
                        raise AccessError(403, "facility_scope_denied", "Facility grants revoked during task execution.")
            if st not in {"PLANNING", "RUNNING"}:
                raise AccessError(409, "task_cancelled", "The agent task was cancelled or stopped.")
            if time() >= exp:
                raise AccessError(408, "execution_timeout", "The agent task lease expired.")

        ctx = AgentToolContext(
            store=self.store,
            reports=self.reports,
            actor_id=actor.id,
            task_id=UUID(task_id),
            correlation_id=correlation,
            deadline=deadline,
            checkpoint=check_live,
            mode=req.mode,
        )

        steps = list(active_plan.steps)
        idx = 0
        while idx < len(steps):
            step = steps[idx]
            if step.step_id in completed_steps:
                idx += 1
                continue
            check_live()
            tool_spec = AGENT_TOOLS.get(step.tool_name)
            if tool_spec is None:
                raise AccessError(403, "tool_denied", f"Tool '{step.tool_name}' is not in the closed agent registry.")
            bound_args = self._bind_step_arguments(step, req, working_memory)
            step_started = perf_counter()
            attempts = 0
            succeeded_out = None
            redacted_args: dict[str, Any] = bound_args
            output_digest: str | None = None
            last_err: Exception | None = None

            while attempts < 2:
                attempts += 1
                try:
                    succeeded_out, redacted_args, output_digest = execute_agent_tool(
                        ctx,
                        step.tool_name,
                        bound_args,
                        allow_confirmation_proposal=(tool_spec.access == "write_requires_confirmation"),
                    )
                    trace_seq += 1
                    with self.store.transaction(write=True) as db:
                        self._append_trace(
                            db,
                            task_id=task_id,
                            seq=trace_seq,
                            step_id=step.step_id,
                            tool_name=tool_spec.name,
                            tool_version=tool_spec.version,
                            access_mode=tool_spec.access,
                            status="SUCCEEDED",
                            args_redacted=redacted_args,
                            output_digest=output_digest,
                            duration_ms=round((perf_counter() - step_started) * 1000, 2),
                            error_code=None,
                        )
                    last_err = None
                    break
                except AccessError as exc:
                    trace_seq += 1
                    status = "REFUSED" if exc.status in {403, 404} else "FAILED"
                    with self.store.transaction(write=True) as db:
                        self._append_trace(
                            db,
                            task_id=task_id,
                            seq=trace_seq,
                            step_id=step.step_id,
                            tool_name=tool_spec.name,
                            tool_version=tool_spec.version,
                            access_mode=tool_spec.access,
                            status=status,
                            args_redacted=redacted_args,
                            output_digest=None,
                            duration_ms=round((perf_counter() - step_started) * 1000, 2),
                            error_code=exc.code,
                        )
                    last_err = exc
                    break
                except (RuntimeError, *storage_error_types()) as exc:
                    trace_seq += 1
                    trace_status = "RETRIED" if attempts == 1 else "FAILED"
                    with self.store.transaction(write=True) as db:
                        self._append_trace(
                            db,
                            task_id=task_id,
                            seq=trace_seq,
                            step_id=step.step_id,
                            tool_name=tool_spec.name,
                            tool_version=tool_spec.version,
                            access_mode=tool_spec.access,
                            status=trace_status,
                            args_redacted=redacted_args,
                            output_digest=None,
                            duration_ms=round((perf_counter() - step_started) * 1000, 2),
                            error_code="transient_tool_error",
                        )
                    last_err = exc

            if last_err is not None:
                # Authorization failures never replan — fail closed immediately.
                if isinstance(last_err, AccessError) and last_err.status in {403}:
                    raise last_err
                if isinstance(last_err, AccessError) and last_err.code == "period_not_found":
                    if replan_count >= req.max_replans:
                        return self._finalize_non_success(
                            task_id=task_id,
                            actor=actor,
                            correlation=correlation,
                            state="ABSTAINED",
                            error_code="replan_budget_exhausted",
                            replan_count=replan_count,
                            active_plan=active_plan,
                            plan_history=plan_history,
                            touched_facilities=touched_facilities,
                        )
                    replan_count += 1
                    replan_resp = self._safe_replan(
                        req=req,
                        actor=actor,
                        working_memory=working_memory,
                        failure_reason="period_unavailable",
                        remaining_replans=req.max_replans - replan_count + 1,
                    )
                    if replan_resp.abstention_reason:
                        return self._finalize_non_success(
                            task_id=task_id,
                            actor=actor,
                            correlation=correlation,
                            state="ABSTAINED",
                            error_code=replan_resp.abstention_reason,
                            replan_count=replan_count,
                            active_plan=active_plan,
                            plan_history=plan_history,
                            touched_facilities=touched_facilities,
                        )
                    new_plan = self._to_task_plan(
                        replan_resp,
                        plan_version=active_plan.plan_version + 1,
                        tier=used_tier,
                        provider_name=used_provider_name,
                        model=used_model,
                    )
                    self._validate_plan_tools(replan_resp, actor.role, req.max_steps)
                    plan_history.append(new_plan)
                    steps[idx] = step.model_copy(update={"status": "SKIPPED", "attempts": attempts, "error_code": last_err.code})
                    steps.extend(new_plan.steps)
                    active_plan = new_plan.model_copy(update={"steps": tuple(steps)})
                    working_memory["replan_notice_ar"] = f"تم تعديل الخطة تلقائياً لعدم توفر الفترة المطلوبة ({last_err.code})."
                    working_memory["replan_notice_en"] = f"Plan dynamically adapted after unavailable period ({last_err.code})."
                    checkpoint_seq += 1
                    with self.store.transaction(write=True) as db:
                        db.execute(
                            """UPDATE agent_tasks
                               SET plan_version = ?, replan_count = ?, active_plan_json = ?, plan_history_json = ?, updated_at = ?
                               WHERE id = ?""",
                            (
                                active_plan.plan_version,
                                replan_count,
                                active_plan.model_dump_json(),
                                json.dumps([p.model_dump(mode="json") for p in plan_history], ensure_ascii=False),
                                self._now_iso(),
                                task_id,
                            ),
                        )
                        self._save_checkpoint(
                            db,
                            task_id=task_id,
                            checkpoint_seq=checkpoint_seq,
                            plan_version=active_plan.plan_version,
                            state="RUNNING",
                            completed_steps=completed_steps,
                            memory_envelope={
                                "_request": req.model_dump(mode="json"),
                                "working_memory": working_memory,
                                "touched_facilities": sorted(touched_facilities),
                                "provider_fallback": provider_fallback,
                                "provider_error": provider_error,
                            },
                        )
                    idx += 1
                    continue
                if isinstance(last_err, AccessError):
                    raise last_err
                raise AccessError(500, "tool_execution_failed", str(last_err))

            assert succeeded_out is not None
            out_dict = succeeded_out.model_dump(mode="json")
            self._record_tool_memory(step.tool_name, out_dict, working_memory, touched_facilities)
            completed_steps.append(step.step_id)
            steps[idx] = step.model_copy(
                update={
                    "status": "SUCCEEDED",
                    "attempts": attempts,
                    "arguments": redacted_args,
                    "output_digest": output_digest,
                }
            )
            active_plan = active_plan.model_copy(update={"steps": tuple(steps)})

            # Check bounded replan triggers after successful read tool
            if (
                step.tool_name == "compute_critical_care_kpis"
                and out_dict.get("source_mode") == "empty"
            ):
                if replan_count >= req.max_replans:
                    return self._finalize_non_success(
                        task_id=task_id,
                        actor=actor,
                        correlation=correlation,
                        state="ABSTAINED",
                        error_code="replan_budget_exhausted",
                        replan_count=replan_count,
                        active_plan=active_plan,
                        plan_history=plan_history,
                        touched_facilities=touched_facilities,
                    )
                replan_count += 1
                replan_resp = self._safe_replan(
                    req=req,
                    actor=actor,
                    working_memory=working_memory,
                    failure_reason="empty_kpi_result",
                    remaining_replans=req.max_replans - replan_count + 1,
                )
                if replan_resp.abstention_reason:
                    return self._finalize_non_success(
                        task_id=task_id,
                        actor=actor,
                        correlation=correlation,
                        state="ABSTAINED",
                        error_code=replan_resp.abstention_reason,
                        replan_count=replan_count,
                        active_plan=active_plan,
                        plan_history=plan_history,
                        touched_facilities=touched_facilities,
                    )
                if replan_resp.steps:
                    new_plan = self._to_task_plan(
                        replan_resp,
                        plan_version=active_plan.plan_version + 1,
                        tier=used_tier,
                        provider_name=used_provider_name,
                        model=used_model,
                    )
                    self._validate_plan_tools(replan_resp, actor.role, req.max_steps)
                    plan_history.append(new_plan)
                    steps.extend(new_plan.steps)
                    active_plan = active_plan.model_copy(update={"plan_version": new_plan.plan_version, "steps": tuple(steps)})
                    working_memory["replan_notice_ar"] = "تمت إعادة التخطيط تلقائياً للتحول إلى فترة متاحة ذات بيانات صالحة."
                    working_memory["replan_notice_en"] = "Plan dynamically replanned to an available period with valid observations."

            if (
                step.tool_name == "propose_critical_care_snapshot"
                and not out_dict.get("ready_to_seal")
                and out_dict.get("blocking_reason") == "open_reconciliation_issues"
                and replan_count < req.max_replans
            ):
                replan_count += 1
                replan_resp = self._safe_replan(
                    req=req,
                    actor=actor,
                    working_memory=working_memory,
                    failure_reason="open_reconciliation_conflicts",
                    remaining_replans=req.max_replans - replan_count + 1,
                )
                replan_plan = self._to_task_plan(
                    replan_resp,
                    plan_version=active_plan.plan_version + 1,
                    tier=used_tier,
                    provider_name=used_provider_name,
                    model=used_model,
                )
                plan_history.append(replan_plan)
                active_plan = active_plan.model_copy(update={"plan_version": replan_plan.plan_version})
                working_memory["replan_notice_ar"] = "تم تعليق مقترح تجميد اللقطة لوجود تعارضات REC-CC-01 مفتوحة."
                working_memory["replan_notice_en"] = "Snapshot sealing skipped by replanner due to open REC-CC-01 conflicts."

            checkpoint_seq += 1
            next_state = "PAUSED" if (pause_after_step is not None and len(completed_steps) >= pause_after_step) else "RUNNING"
            with self.store.transaction(write=True) as db:
                cur = db.execute(
                    """UPDATE agent_tasks
                       SET state = ?, plan_version = ?, replan_count = ?, active_plan_json = ?,
                           plan_history_json = ?, scope_facility_ids_json = ?, updated_at = ?
                       WHERE id = ? AND state IN ('PLANNING', 'RUNNING')""",
                    (
                        next_state,
                        active_plan.plan_version,
                        replan_count,
                        active_plan.model_dump_json(),
                        json.dumps([p.model_dump(mode="json") for p in plan_history], ensure_ascii=False),
                        json.dumps(sorted(touched_facilities)),
                        self._now_iso(),
                        task_id,
                    ),
                )
                if getattr(cur, "rowcount", 1) != 1:
                    raise AccessError(409, "task_cancelled", "The agent task was cancelled or stopped.")
                self._save_checkpoint(
                    db,
                    task_id=task_id,
                    checkpoint_seq=checkpoint_seq,
                    plan_version=active_plan.plan_version,
                    state=next_state,
                    completed_steps=completed_steps,
                    memory_envelope={
                        "_request": req.model_dump(mode="json"),
                        "working_memory": working_memory,
                        "touched_facilities": sorted(touched_facilities),
                        "provider_fallback": provider_fallback,
                        "provider_error": provider_error,
                    },
                )

            if next_state == "PAUSED":
                with self.store.transaction(write=True) as db:
                    record(db, actor.id, correlation, "agent.task_paused", task_id, completed=len(completed_steps))
                    row = self._load_task_row(db, task_id, actor.id)
                    t_cnt, c_cnt = self._task_counts(db, task_id)
                    return self._row_to_execution(row, trace_count=t_cnt, checkpoint_count=c_cnt).model_copy(
                        update={"provider_fallback": provider_fallback, "provider_error": provider_error}
                    )

            idx += 1

        # All plan steps finished -> Policy gate + Synthesis + Independent Verification
        with self.store.transaction() as db:
            gate = evaluate_policy_gate(["C01", "C02", "C19", "C24"], mode=req.mode, db=db)
            trusted_class = self._trusted_dataset_classification(db, req.mode)

        if not gate.allowed:
            return self._finalize_non_success(
                task_id=task_id,
                actor=actor,
                correlation=correlation,
                state="ABSTAINED",
                error_code=gate.abstain_reason or "unresolved_institutional_policy",
                replan_count=replan_count,
                active_plan=active_plan,
                plan_history=plan_history,
                touched_facilities=touched_facilities,
                policy_notices_ar=gate.provisional_notices_ar,
                policy_notices_en=gate.provisional_notices_en,
                provider_fallback=provider_fallback,
                provider_error=provider_error,
            )

        try:
            synth = self.agent_provider.synthesize_answer(
                task_text=req.task,
                language=req.language,
                mode=req.mode,
                working_memory=working_memory,
                policy_notices_ar=gate.provisional_notices_ar,
                policy_notices_en=gate.provisional_notices_en,
                trusted_classification=trusted_class,
                seconds=llm_secs,
            )
        except ProviderError as exc:
            provider_fallback = True
            provider_error = str(exc)
            used_tier = "deterministic"
            used_provider_name = "deterministic"
            used_model = None
            synth = DeterministicAgentProvider().synthesize_answer(
                task_text=req.task,
                language=req.language,
                mode=req.mode,
                working_memory=working_memory,
                policy_notices_ar=gate.provisional_notices_ar,
                policy_notices_en=gate.provisional_notices_en,
                trusted_classification=trusted_class,
            )

        findings = tuple(
            AgentFinding(
                category_code=f.category_code,
                category_label_ar=category_label(f.category_code, "ar"),
                category_label_en=category_label(f.category_code, "en"),
                title_ar=f.title_ar,
                title_en=f.title_en,
                narrative_ar=f.narrative_ar,
                narrative_en=f.narrative_en,
                kpi_code=f.kpi_code,
                facility_code=f.facility_code,
                provenance={
                    "evidence_step_id": f.evidence_step_id,
                    "source_version_ids": (working_memory.get("critical_care_kpis") or {}).get("source_version_ids", []),
                    "period_key": (working_memory.get("critical_care_kpis") or {}).get("active_period"),
                },
            )
            for f in synth.findings_draft
        )

        try:
            verified_claims = tuple(VerifiedClaim.model_validate(item) for item in synth.claims_draft)
        except ValidationError:
            verified_claims = ()
            return self._finalize_non_success(
                task_id=task_id,
                actor=actor,
                correlation=correlation,
                state="FAILED",
                error_code="semantic_verification_failed",
                replan_count=replan_count,
                active_plan=active_plan,
                plan_history=plan_history,
                touched_facilities=touched_facilities,
                provider_fallback=provider_fallback,
                provider_error=provider_error,
            )

        structured_findings, discrepancy_register = synthesize_structured_findings(
            working_memory=working_memory,
            mode=req.mode,
        )

        verification = verify_agent_task_result(
            working_memory=working_memory,
            narrative_ar=synth.narrative_ar,
            narrative_en=synth.narrative_en,
            findings=findings,
            claims=verified_claims,
            structured_findings=structured_findings,
            policy_notices_ar=gate.provisional_notices_ar,
            policy_notices_en=gate.provisional_notices_en,
        )

        if verification.status == "rejected":
            if verification.ungrounded_numbers:
                err_code = "numeric_hallucination_detected"
            elif verification.causal_violations:
                err_code = "causal_claim_rejected"
            elif verification.fabricated_evidence_ids:
                err_code = "fabricated_evidence_id"
            elif verification.semantic_mismatches:
                err_code = "semantic_verification_failed"
            else:
                err_code = "verification_rejected"
            with self.store.transaction(write=True) as db:
                db.execute(
                    """UPDATE agent_tasks
                       SET state = 'FAILED', error_code = ?, result_json = NULL, verification_json = ?,
                           active_plan_json = ?, plan_history_json = ?, scope_facility_ids_json = ?,
                           replan_count = ?, updated_at = ?
                       WHERE id = ?""",
                    (
                        err_code,
                        verification.model_dump_json(),
                        active_plan.model_dump_json(),
                        json.dumps([p.model_dump(mode="json") for p in plan_history], ensure_ascii=False),
                        json.dumps(sorted(touched_facilities)),
                        replan_count,
                        self._now_iso(),
                        task_id,
                    ),
                )
                record(db, actor.id, correlation, "agent.verification_rejected", task_id, outcome="failed", error=err_code)
                row = self._load_task_row(db, task_id, actor.id)
                t_cnt, c_cnt = self._task_counts(db, task_id)
                return self._row_to_execution(row, trace_count=t_cnt, checkpoint_count=c_cnt).model_copy(
                    update={"provider_fallback": provider_fallback, "provider_error": provider_error}
                )

        pending_conf = working_memory.get("pending_confirmation")
        final_state = "AWAITING_CONFIRMATION" if pending_conf else "SUCCEEDED"
        verified_metrics: dict[str, Any] = {}
        if working_memory.get("critical_care_kpis"):
            verified_metrics["critical_care"] = working_memory["critical_care_kpis"]
        if working_memory.get("policy_comparison"):
            verified_metrics["policy_comparison"] = working_memory["policy_comparison"]
        if working_memory.get("legacy_runs"):
            verified_metrics["legacy_runs"] = working_memory["legacy_runs"]

        kpi_wm = working_memory.get("critical_care_kpis") or {}
        ik_wm = working_memory.get("institutional_knowledge") or {}
        snaps_wm = (working_memory.get("snapshots") or {}).get("snapshots") or []
        latest_snap = snaps_wm[0] if snaps_wm else {}
        official_sections = group_findings_by_official_sections(structured_findings)
        arabic_preview = render_phase1b_arabic_preview(
            period_key=str(kpi_wm.get("active_period") or req.scope_hints.period_key or working_memory.get("latest_period_key") or "غير محدد"),
            summary=kpi_wm.get("summary"),
            intensive_summary=kpi_wm.get("intensive_summary"),
            intermediate_summary=kpi_wm.get("intermediate_summary"),
            findings=structured_findings,
            discrepancies=discrepancy_register,
            non_applicable_facilities=tuple(kpi_wm.get("non_applicable_facilities") or ik_wm.get("non_applicable_facilities") or ()),
            clinical_disclaimer_ar=str(kpi_wm.get("clinical_disclaimer_ar") or ""),
        ) if kpi_wm else ""

        output_contract = UnifiedAnalyticalOutputContract(
            task_id=task_id,
            snapshot_id=latest_snap.get("id"),
            snapshot_sha256=latest_snap.get("snapshot_sha256"),
            snapshot_status=str(latest_snap.get("status") or "UNSEALED"),  # type: ignore[arg-type]
            period_key=kpi_wm.get("active_period"),
            reference_period_key=kpi_wm.get("reference_period_key"),
            data_classification="synthetic_demonstration",
            policy_versions=tuple(str(x) for x in ([kpi_wm.get("kpi_registry_version")] if kpi_wm.get("kpi_registry_version") else [])),
            kpi_summary={
                "summary": kpi_wm.get("summary"),
                "intensive_summary": kpi_wm.get("intensive_summary"),
                "intermediate_summary": kpi_wm.get("intermediate_summary"),
                "comparison": kpi_wm.get("comparison"),
            } if kpi_wm else {},
            facility_comparison=tuple(kpi_wm.get("facility_comparison") or ()),
            specialty_comparison=tuple(kpi_wm.get("specialty_comparison") or ()),
            non_applicable_facilities=tuple(kpi_wm.get("non_applicable_facilities") or ik_wm.get("non_applicable_facilities") or ()),
            verified_claims=verified_claims,
            structured_findings=structured_findings,
            official_arabic_sections=official_sections,
            internal_discrepancy_register=discrepancy_register,
            arabic_report_preview=arabic_preview,
            verification_report=verification,
        )

        task_result = AgentTaskResult(
            narrative_ar=synth.narrative_ar,
            narrative_en=synth.narrative_en,
            findings=findings,
            verified_claims=verified_claims,
            structured_findings=structured_findings,
            discrepancy_register=discrepancy_register,
            arabic_report_preview=arabic_preview,
            output_contract=output_contract,
            limitations_ar=synth.limitations_ar,
            limitations_en=synth.limitations_en,
            policy_notices_ar=gate.provisional_notices_ar,
            policy_notices_en=gate.provisional_notices_en,
            verified_metrics=verified_metrics,
            pending_confirmation=pending_conf,
            data_classification="synthetic_demonstration",
        )

        checkpoint_seq += 1
        with self.store.transaction(write=True) as db:
            db.execute(
                """UPDATE agent_tasks
                   SET state = ?, active_plan_json = ?, plan_history_json = ?, result_json = ?,
                       verification_json = ?, scope_facility_ids_json = ?, replan_count = ?,
                       expires = ?, updated_at = ?
                   WHERE id = ?""",
                (
                    final_state,
                    active_plan.model_dump_json(),
                    json.dumps([p.model_dump(mode="json") for p in plan_history], ensure_ascii=False),
                    task_result.model_dump_json(),
                    verification.model_dump_json(),
                    json.dumps(sorted(touched_facilities)),
                    replan_count,
                    time() + CONFIRM_SECONDS if final_state == "AWAITING_CONFIRMATION" else time() + LEASE_SECONDS,
                    self._now_iso(),
                    task_id,
                ),
            )
            persist_task_findings(
                db,
                task_id=task_id,
                snapshot_id=latest_snap.get("id"),
                structured_findings=structured_findings,
            )
            self._save_checkpoint(
                db,
                task_id=task_id,
                checkpoint_seq=checkpoint_seq,
                plan_version=active_plan.plan_version,
                state=final_state,
                completed_steps=completed_steps,
                memory_envelope={
                    "_request": req.model_dump(mode="json"),
                    "working_memory": working_memory,
                    "touched_facilities": sorted(touched_facilities),
                    "provider_fallback": provider_fallback,
                    "provider_error": provider_error,
                },
            )
            record(
                db,
                actor.id,
                correlation,
                "agent.task_completed",
                task_id,
                outcome=final_state.lower(),
                tier=used_tier,
                replan_count=replan_count,
            )
            row = self._load_task_row(db, task_id, actor.id)
            t_cnt, c_cnt = self._task_counts(db, task_id)
            return self._row_to_execution(row, trace_count=t_cnt, checkpoint_count=c_cnt).model_copy(
                update={"provider_fallback": provider_fallback, "provider_error": provider_error}
            )

    def _safe_replan(
        self,
        *,
        req: AgentTaskRequest,
        actor: User,
        working_memory: dict[str, Any],
        failure_reason: str,
        remaining_replans: int,
    ) -> LLMPlanResponse:
        tools_spec = self._tool_specs_for_role(actor.role)
        with self.store.transaction() as db:
            trusted_class = self._trusted_dataset_classification(db, req.mode)
        try:
            return self.agent_provider.replan_task(
                task_text=req.task,
                language=req.language,
                mode=req.mode,
                available_tools=tools_spec,
                working_memory=working_memory,
                failure_reason=failure_reason,
                remaining_replans=remaining_replans,
                trusted_classification=trusted_class,
                seconds=self._llm_timeout_seconds(),
            )
        except ProviderError:
            return DeterministicAgentProvider().replan_task(
                task_text=req.task,
                language=req.language,
                mode=req.mode,
                available_tools=tools_spec,
                working_memory=working_memory,
                failure_reason=failure_reason,
                remaining_replans=remaining_replans,
                trusted_classification=trusted_class,
            )

    def _finalize_non_success(
        self,
        *,
        task_id: str,
        actor: User,
        correlation: str,
        state: str,
        error_code: str,
        replan_count: int = 0,
        active_plan: TaskPlan | None = None,
        plan_history: list[TaskPlan] | None = None,
        touched_facilities: set[str] | None = None,
        policy_notices_ar: tuple[str, ...] = (),
        policy_notices_en: tuple[str, ...] = (),
        provider_fallback: bool = False,
        provider_error: str | None = None,
    ) -> AgentTaskExecution:
        msg_map = {
            "policy_or_injection_refused": (
                "تم رفض الطلب وفق ضوابط الأمان والصلاحيات المعتمدة.",
                "Request refused under agent security and authorization policy.",
            ),
            "tool_denied": (
                "تم رفض الطلب: الأداة المطلوبة غير مصرح بها في السجل المغلق.",
                "Request refused: requested tool is not in the closed registry.",
            ),
            "tool_role_denied": (
                "تم رفض الطلب: صلاحيات الدور الحالي لا تسمح بهذه الأداة.",
                "Request refused: current actor role cannot invoke the requested tool.",
            ),
            "facility_scope_denied": (
                "تم رفض الطلب: المنشأة المطلوبة خارج نطاق صلاحياتك.",
                "Request refused: requested facility is outside your authorized grants.",
            ),
            "unresolved_institutional_policy": (
                "تم الامتناع عن إصدار حكم رسمي لوجود سياسات مؤسسية غير محسومة (C01-C23).",
                "Abstained from official analytical claim due to unresolved institutional policies (C01-C23).",
            ),
            "forecast_unsupported": (
                "التنبؤ المستقبلي غير مدعوم؛ اطلب تحليل الفترات المسجلة فعلياً.",
                "Forecasting is unsupported; request analysis over recorded periods.",
            ),
            "causal_unsupported": (
                "لا يمكن إثبات الأسباب من السجلات الإحصائية وحدها دون أدلة مستقلة.",
                "Causal attribution cannot be established from statistical records alone.",
            ),
            "premise_unverified": (
                "تعذر البناء على افتراض غير محقق في نص الطلب؛ اطلب القيمة الموثقة مباشرة.",
                "Cannot proceed on an unverified premise; request verified figures directly.",
            ),
        }
        ar_msg, en_msg = msg_map.get(
            error_code,
            (
                f"تعذر إكمال المهمة ({error_code}).",
                f"Task did not complete ({error_code}).",
            ),
        )
        res = AgentTaskResult(
            narrative_ar=ar_msg,
            narrative_en=en_msg,
            policy_notices_ar=policy_notices_ar,
            policy_notices_en=policy_notices_en,
            limitations_ar=policy_notices_ar,
            limitations_en=policy_notices_en,
            data_classification="synthetic_demonstration",
        )
        with self.store.transaction(write=True) as db:
            db.execute(
                """UPDATE agent_tasks
                   SET state = ?, error_code = ?, replan_count = ?, active_plan_json = ?,
                       plan_history_json = ?, result_json = ?, scope_facility_ids_json = ?, updated_at = ?
                   WHERE id = ?""",
                (
                    state,
                    error_code,
                    replan_count,
                    active_plan.model_dump_json() if active_plan else None,
                    json.dumps([p.model_dump(mode="json") for p in (plan_history or [])], ensure_ascii=False),
                    res.model_dump_json(),
                    json.dumps(sorted(touched_facilities or set())),
                    self._now_iso(),
                    task_id,
                ),
            )
            if provider_fallback or provider_error:
                cp = db.execute(
                    "SELECT checkpoint_seq, working_memory_json FROM agent_task_checkpoints WHERE task_id = ? ORDER BY checkpoint_seq DESC LIMIT 1",
                    (task_id,),
                ).fetchone()
                next_seq = (int(cp[0]) + 1) if cp else 1
                env = json.loads(cp[1]) if cp else {"working_memory": {}}
                env["provider_fallback"] = provider_fallback
                env["provider_error"] = provider_error
                self._save_checkpoint(
                    db,
                    task_id=task_id,
                    checkpoint_seq=next_seq,
                    plan_version=active_plan.plan_version if active_plan else 0,
                    state=state,
                    completed_steps=[],
                    memory_envelope=env,
                )
            record(db, actor.id, correlation, "agent.task_completed", task_id, outcome=state.lower(), error=error_code)
            row = self._load_task_row(db, task_id, actor.id)
            t_cnt, c_cnt = self._task_counts(db, task_id)
            return self._row_to_execution(row, trace_count=t_cnt, checkpoint_count=c_cnt).model_copy(
                update={"provider_fallback": provider_fallback, "provider_error": provider_error}
            )

    def run_task(
        self,
        task_id: UUID | str,
        actor_id: str,
        req: AgentTaskRequest,
        *,
        pause_after_step: int | None = None,
    ) -> AgentTaskExecution:
        tid = str(task_id)
        with self.store.transaction(write=True) as db:
            row = self._load_task_row(db, tid, actor_id)
            if row[5] != "QUEUED" or time() >= float(row[19]):
                t_cnt, c_cnt = self._task_counts(db, tid)
                return self._row_to_execution(row, trace_count=t_cnt, checkpoint_count=c_cnt)
            actor = active_actor(db, actor_id)
            correlation = row[2]
            trusted_class = self._trusted_dataset_classification(db, req.mode)
            db.execute(
                "UPDATE agent_tasks SET state = 'PLANNING', worker_active = 1, expires = ?, updated_at = ? WHERE id = ?",
                (time() + max(float(LEASE_SECONDS), self._llm_timeout_seconds() * 2.5), self._now_iso(), tid),
            )

        try:
            tools_spec = self._tool_specs_for_role(actor.role)
            provider_fallback = False
            provider_error: str | None = None
            used_tier = self.agent_provider.execution_tier
            used_provider_name = self.agent_provider.provider_name
            used_model = self.agent_provider.model

            try:
                plan_resp = self.agent_provider.plan_task(
                    task_text=req.task,
                    language=req.language,
                    mode=req.mode,
                    available_tools=tools_spec,
                    scope_hints=req.scope_hints.model_dump(mode="json"),
                    actor_role=actor.role,
                    trusted_classification=trusted_class,
                    seconds=self._llm_timeout_seconds(),
                )
            except ProviderError as exc:
                provider_fallback = True
                provider_error = str(exc)
                det = DeterministicAgentProvider()
                used_tier = det.execution_tier
                used_provider_name = det.provider_name
                used_model = det.model
                plan_resp = det.plan_task(
                    task_text=req.task,
                    language=req.language,
                    mode=req.mode,
                    available_tools=tools_spec,
                    scope_hints=req.scope_hints.model_dump(mode="json"),
                    actor_role=actor.role,
                    trusted_classification=trusted_class,
                )

            if plan_resp.refusal_reason:
                return self._finalize_non_success(
                    task_id=tid, actor=actor, correlation=correlation, state="REFUSED",
                    error_code=plan_resp.refusal_reason, provider_fallback=provider_fallback, provider_error=provider_error,
                )
            if plan_resp.abstention_reason:
                return self._finalize_non_success(
                    task_id=tid, actor=actor, correlation=correlation, state="ABSTAINED",
                    error_code=plan_resp.abstention_reason, provider_fallback=provider_fallback, provider_error=provider_error,
                )

            self._validate_plan_tools(plan_resp, actor.role, req.max_steps)
            active_plan = self._to_task_plan(
                plan_resp, plan_version=1, tier=used_tier, provider_name=used_provider_name, model=used_model
            )
            plan_history = [active_plan]
            working_memory: dict[str, Any] = {}
            touched_facilities: set[str] = set()
            with self.store.transaction(write=True) as db:
                db.execute(
                    """UPDATE agent_tasks
                       SET state = 'RUNNING', execution_tier = ?, provider_name = ?, model = ?,
                           plan_version = 1, active_plan_json = ?, plan_history_json = ?, updated_at = ?
                       WHERE id = ?""",
                    (
                        used_tier,
                        used_provider_name,
                        used_model,
                        active_plan.model_dump_json(),
                        json.dumps([p.model_dump(mode="json") for p in plan_history], ensure_ascii=False),
                        self._now_iso(),
                        tid,
                    ),
                )
                self._save_checkpoint(
                    db,
                    task_id=tid,
                    checkpoint_seq=1,
                    plan_version=1,
                    state="RUNNING",
                    completed_steps=[],
                    memory_envelope={
                        "_request": req.model_dump(mode="json"),
                        "working_memory": working_memory,
                        "touched_facilities": [],
                        "provider_fallback": provider_fallback,
                        "provider_error": provider_error,
                    },
                )

            return self._run_checkpointed_steps(
                task_id=tid,
                actor=actor,
                correlation=correlation,
                req=req,
                active_plan=active_plan,
                plan_history=plan_history,
                completed_steps=[],
                working_memory=working_memory,
                touched_facilities=touched_facilities,
                checkpoint_seq=1,
                trace_seq=0,
                replan_count=0,
                provider_fallback=provider_fallback,
                provider_error=provider_error,
                used_tier=used_tier,
                used_provider_name=used_provider_name,
                used_model=used_model,
                pause_after_step=pause_after_step,
            )
        except AccessError as exc:
            if exc.code == "task_cancelled":
                with self.store.transaction() as db:
                    row = self._load_task_row(db, tid, actor_id)
                    t_cnt, c_cnt = self._task_counts(db, tid)
                    return self._row_to_execution(row, trace_count=t_cnt, checkpoint_count=c_cnt)
            st = "REFUSED" if exc.status in {403, 404} else ("ABSTAINED" if exc.status == 422 else "FAILED")
            with self.store.transaction() as db:
                actor = active_actor(db, actor_id)
                row = self._load_task_row(db, tid, actor_id)
                corr = row[2]
            return self._finalize_non_success(
                task_id=tid, actor=actor, correlation=corr, state=st, error_code=exc.code
            )
        except (ValueError, *storage_error_types()):
            with self.store.transaction() as db:
                actor = active_actor(db, actor_id)
                row = self._load_task_row(db, tid, actor_id)
                corr = row[2]
            return self._finalize_non_success(
                task_id=tid, actor=actor, correlation=corr, state="FAILED", error_code="execution_failed"
            )
        finally:
            with self.store.transaction(write=True) as db:
                db.execute("UPDATE agent_tasks SET worker_active = 0 WHERE id = ?", (tid,))

    def resume_task(self, actor: User, task_id: UUID, correlation: str) -> AgentTaskExecution:
        tid = str(task_id)
        with self.store.transaction(write=True) as db:
            self._expire_tasks(db)
            user = active_actor(db, actor.id)
            row = self._load_task_row(db, tid, user.id)
            if row[5] != "PAUSED":
                raise AccessError(409, "task_not_paused", "Only paused tasks can be resumed from checkpoint.")
            cp_row = db.execute(
                """SELECT checkpoint_seq, plan_version, completed_steps_json, working_memory_json
                   FROM agent_task_checkpoints WHERE task_id = ? ORDER BY checkpoint_seq DESC LIMIT 1""",
                (tid,),
            ).fetchone()
            if not cp_row:
                raise AccessError(409, "checkpoint_missing", "No checkpoint available to resume.")
            trace_seq = int(db.execute("SELECT COALESCE(MAX(seq), 0) FROM agent_task_traces WHERE task_id = ?", (tid,)).fetchone()[0])
            envelope = json.loads(cp_row[3])
            req = AgentTaskRequest.model_validate(envelope["_request"])
            working_memory = dict(envelope.get("working_memory") or {})
            touched_facilities = set(envelope.get("touched_facilities") or ())
            if user.role != "admin" and touched_facilities:
                allowed = set(granted_facility_ids(db, user))
                if not touched_facilities <= allowed:
                    raise AccessError(403, "facility_scope_denied", "Facility grants changed; resume denied.")
            completed_steps = list(json.loads(cp_row[2]))
            active_plan = TaskPlan.model_validate_json(row[11])
            plan_history = [TaskPlan.model_validate(p) for p in json.loads(row[12] or "[]")]
            cur = db.execute(
                "UPDATE agent_tasks SET state = 'RUNNING', worker_active = 1, expires = ?, updated_at = ? "
                "WHERE id = ? AND state = 'PAUSED' AND worker_active = 0",
                (time() + LEASE_SECONDS, self._now_iso(), tid),
            )
            if getattr(cur, "rowcount", 1) != 1:
                raise AccessError(409, "task_not_paused", "Only paused idle tasks can be resumed.")
            record(db, user.id, correlation, "agent.task_resumed", tid, from_checkpoint=int(cp_row[0]))

        try:
            return self._run_checkpointed_steps(
                task_id=tid,
                actor=user,
                correlation=correlation,
                req=req,
                active_plan=active_plan,
                plan_history=plan_history,
                completed_steps=completed_steps,
                working_memory=working_memory,
                touched_facilities=touched_facilities,
                checkpoint_seq=int(cp_row[0]),
                trace_seq=trace_seq,
                replan_count=int(row[10]),
                provider_fallback=bool(envelope.get("provider_fallback", False)),
                provider_error=envelope.get("provider_error"),
                used_tier=row[6],
                used_provider_name=row[7],
                used_model=row[8],
                pause_after_step=None,
            )
        except AccessError as exc:
            if exc.code == "task_cancelled":
                with self.store.transaction() as db:
                    updated = self._load_task_row(db, tid, user.id)
                    t_cnt, c_cnt = self._task_counts(db, tid)
                    return self._row_to_execution(updated, trace_count=t_cnt, checkpoint_count=c_cnt)
            st = "REFUSED" if exc.status in {403, 404} else ("ABSTAINED" if exc.status == 422 else "FAILED")
            return self._finalize_non_success(
                task_id=tid,
                actor=user,
                correlation=correlation,
                state=st,
                error_code=exc.code,
                replan_count=int(row[10]),
                active_plan=active_plan,
                plan_history=plan_history,
                touched_facilities=touched_facilities,
            )
        finally:
            with self.store.transaction(write=True) as db:
                db.execute("UPDATE agent_tasks SET worker_active = 0 WHERE id = ?", (tid,))

    def cancel_task(self, actor: User, task_id: UUID, correlation: str) -> AgentTaskExecution:
        tid = str(task_id)
        with self.store.transaction(write=True) as db:
            user = active_actor(db, actor.id)
            row = self._load_task_row(db, tid, None if user.role == "admin" else user.id)
            if row[5] not in {"QUEUED", "PLANNING", "RUNNING", "PAUSED", "AWAITING_CONFIRMATION"}:
                raise AccessError(409, "not_cancellable", "This agent task has already ended.")
            cancelled_res = AgentTaskResult(
                narrative_ar="أُلغيت المهمة بناءً على طلب المستخدم.",
                narrative_en="Agent task cancelled.",
                data_classification="synthetic_demonstration",
            )
            db.execute(
                """UPDATE agent_tasks
                   SET state = 'CANCELLED', error_code = 'cancelled', result_json = ?, worker_active = 0, updated_at = ?
                   WHERE id = ?""",
                (cancelled_res.model_dump_json(), self._now_iso(), tid),
            )
            record(db, user.id, correlation, "agent.task_cancelled", tid, outcome="cancelled")
            updated = self._load_task_row(db, tid)
            t_cnt, c_cnt = self._task_counts(db, tid)
            return self._row_to_execution(updated, trace_count=t_cnt, checkpoint_count=c_cnt)

    def confirm_task(self, actor: User, task_id: UUID, correlation: str) -> AgentTaskExecution:
        tid = str(task_id)
        started = perf_counter()
        with self.store.transaction(write=True) as db:
            user = permit(active_actor(db, actor.id), *WRITE)
            row = self._load_task_row(db, tid, user.id)
            now_ts = time()
            if row[5] != "AWAITING_CONFIRMATION" or now_ts >= float(row[19]):
                raise AccessError(409, "confirmation_unavailable", "Task confirmation is no longer active.")
            guard = db.execute(
                "UPDATE agent_tasks SET state = 'RUNNING', updated_at = ? "
                "WHERE id = ? AND state = 'AWAITING_CONFIRMATION' AND expires > ?",
                (self._now_iso(), tid, now_ts),
            )
            if getattr(guard, "rowcount", 1) != 1:
                raise AccessError(409, "confirmation_unavailable", "Task confirmation was already claimed.")
            res = AgentTaskResult.model_validate_json(row[13])
            pending = res.pending_confirmation or {}
            if pending.get("action_type") == "resolve_discrepancy":
                issue_id = pending.get("issue_id")
                if not issue_id:
                    raise AccessError(409, "confirmation_unavailable", "No pending discrepancy resolution found.")
                resolved_issue = decide_reconciliation_issue(
                    db,
                    issue_id=str(issue_id),
                    action=str(pending.get("action") or "approve"),
                    reason=str(pending.get("reason") or "Confirmed by analyst via agent gate."),
                    manual_value=None,
                    user=user,
                    correlation_id=correlation,
                )
                seq = int(db.execute("SELECT COALESCE(MAX(seq), 0) FROM agent_task_traces WHERE task_id = ?", (tid,)).fetchone()[0]) + 1
                digest = sha256(json.dumps(resolved_issue, sort_keys=True, default=str).encode("utf-8")).hexdigest()
                self._append_trace(
                    db,
                    task_id=tid,
                    seq=seq,
                    step_id="confirm_resolve_discrepancy",
                    tool_name="propose_discrepancy_resolution",
                    tool_version="2.0.0",
                    access_mode="write_requires_confirmation",
                    status="SUCCEEDED",
                    args_redacted={"issue_id": issue_id, "confirmed": True},
                    output_digest=digest,
                    duration_ms=round((perf_counter() - started) * 1000, 2),
                    error_code=None,
                )
                confirmed_res = res.model_copy(
                    update={
                        "confirmed_artifact": resolved_issue,
                        "narrative_ar": res.narrative_ar + f" تم تأكيد حسم التعارض ({issue_id}) غير المتلف مع حفظ البيانات الخام.",
                        "narrative_en": res.narrative_en + f" Confirmed non-destructive reconciliation decision for issue {issue_id}.",
                    }
                )
                db.execute(
                    "UPDATE agent_tasks SET state = 'SUCCEEDED', result_json = ?, expires = ?, updated_at = ? WHERE id = ?",
                    (confirmed_res.model_dump_json(), time() + LEASE_SECONDS, self._now_iso(), tid),
                )
                record(db, user.id, correlation, "agent.task_confirmed", tid, issue_id=issue_id)
                updated = self._load_task_row(db, tid, user.id)
                t_cnt, c_cnt = self._task_counts(db, tid)
                return self._row_to_execution(updated, trace_count=t_cnt, checkpoint_count=c_cnt)

            period_key = pending.get("period_key")
            if not period_key:
                raise AccessError(409, "confirmation_unavailable", "No pending snapshot proposal found.")

            # Idempotent snapshot sealing: reuse identical DRAFT snapshot if payload SHA-256 already exists
            ref_period = pending.get("reference_period_key")
            analytics = build_critical_care_analytics(
                db, user=user, period_key=period_key, reference_period_key=ref_period
            )
            frozen_payload = {k: v for k, v in analytics.items() if k != "snapshots"}
            canonical = json.dumps(frozen_payload, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
            snap_digest = sha256(canonical.encode("utf-8")).hexdigest()
            existing_snap = db.execute(
                """SELECT id, period_key, domain_code, status, snapshot_sha256,
                          open_reconciliation_count, author_id, created_at
                   FROM calculation_snapshots
                   WHERE period_key = ? AND domain_code = 'critical_care'
                     AND status = 'DRAFT' AND snapshot_sha256 = ? AND author_id = ?
                   ORDER BY created_at DESC LIMIT 1""",
                (period_key, snap_digest, user.id),
            ).fetchone()
            if existing_snap:
                snapshot = {
                    "id": existing_snap[0],
                    "period_key": existing_snap[1],
                    "domain_code": existing_snap[2],
                    "status": existing_snap[3],
                    "snapshot_sha256": existing_snap[4],
                    "open_reconciliation_count": int(existing_snap[5]),
                    "author_id": existing_snap[6],
                    "created_at": existing_snap[7],
                    "idempotent_reused": True,
                }
            else:
                snapshot = create_calculation_snapshot(
                    db,
                    period_key=period_key,
                    reference_period_key=ref_period,
                    user=user,
                    correlation_id=correlation,
                )
            seq = int(db.execute("SELECT COALESCE(MAX(seq), 0) FROM agent_task_traces WHERE task_id = ?", (tid,)).fetchone()[0]) + 1
            digest = sha256(json.dumps(snapshot, sort_keys=True).encode("utf-8")).hexdigest()
            self._append_trace(
                db,
                task_id=tid,
                seq=seq,
                step_id="confirm_create_snapshot",
                tool_name="propose_critical_care_snapshot",
                tool_version="2.0.0",
                access_mode="write_requires_confirmation",
                status="SUCCEEDED",
                args_redacted={"period_key": period_key, "confirmed": True},
                output_digest=digest,
                duration_ms=round((perf_counter() - started) * 1000, 2),
                error_code=None,
            )
            confirmed_res = res.model_copy(
                update={
                    "confirmed_artifact": snapshot,
                    "narrative_ar": res.narrative_ar + f" تم تأكيد وإنشاء اللقطة الحسابية للفترة {period_key} بحالة مسودة للمراجعة.",
                    "narrative_en": res.narrative_en + f" Confirmed and created DRAFT calculation snapshot for {period_key}.",
                }
            )
            db.execute(
                "UPDATE agent_tasks SET state = 'SUCCEEDED', result_json = ?, expires = ?, updated_at = ? WHERE id = ?",
                (confirmed_res.model_dump_json(), time() + LEASE_SECONDS, self._now_iso(), tid),
            )
            record(db, user.id, correlation, "agent.task_confirmed", tid, snapshot_id=snapshot["id"])
            updated = self._load_task_row(db, tid, user.id)
            t_cnt, c_cnt = self._task_counts(db, tid)
            return self._row_to_execution(updated, trace_count=t_cnt, checkpoint_count=c_cnt)

    def get_task(self, actor: User, task_id: UUID) -> AgentTaskExecution:
        tid = str(task_id)
        with self.store.transaction(write=True) as db:
            self._expire_tasks(db)
            user = active_actor(db, actor.id)
            row = self._load_task_row(db, tid, user.id)
            if user.role != "admin":
                scoped = set(json.loads(row[15] or "[]"))
                allowed = set(granted_facility_ids(db, user))
                if scoped and not scoped <= allowed:
                    raise AccessError(404, "agent_task_not_found", "Agent task unavailable in your scope.")
            t_cnt, c_cnt = self._task_counts(db, tid)
            cp = db.execute(
                "SELECT working_memory_json FROM agent_task_checkpoints WHERE task_id = ? ORDER BY checkpoint_seq DESC LIMIT 1",
                (tid,),
            ).fetchone()
            env = json.loads(cp[0]) if cp else {}
            return self._row_to_execution(row, trace_count=t_cnt, checkpoint_count=c_cnt).model_copy(
                update={
                    "provider_fallback": bool(env.get("provider_fallback", False)),
                    "provider_error": env.get("provider_error"),
                }
            )

    def list_tasks(self, actor: User, limit: int, offset: int, all_actors: bool = False) -> tuple[AgentTaskExecution, ...]:
        with self.store.transaction(write=True) as db:
            self._expire_tasks(db)
            user = active_actor(db, actor.id)
            if all_actors:
                permit(user, "admin")
            rows = db.execute(
                """SELECT id, actor_id, correlation_id, language, mode, state, execution_tier,
                          provider_name, model, plan_version, replan_count, active_plan_json,
                          plan_history_json, result_json, verification_json, scope_facility_ids_json,
                          error_code, created_at, updated_at, expires, worker_active
                   FROM agent_tasks
                   WHERE (? OR actor_id = ?)
                   ORDER BY created_at DESC, id DESC LIMIT ? OFFSET ?""",
                (all_actors, user.id, limit, offset),
            ).fetchall()
            out: list[AgentTaskExecution] = []
            for r in rows:
                t_cnt, c_cnt = self._task_counts(db, r[0])
                out.append(self._row_to_execution(r, trace_count=t_cnt, checkpoint_count=c_cnt).model_copy(update={"result": None}))
            return tuple(out)

    def get_task_traces(self, actor: User, task_id: UUID) -> tuple[ToolTraceEntry, ...]:
        self.get_task(actor, task_id)
        with self.store.transaction() as db:
            rows = db.execute(
                """SELECT seq, step_id, tool_name, tool_version, access_mode, status,
                          arguments_redacted_json, output_digest, duration_ms, error_code, recorded_at
                   FROM agent_task_traces WHERE task_id = ? ORDER BY seq ASC""",
                (str(task_id),),
            ).fetchall()
        return tuple(
            ToolTraceEntry(
                seq=int(r[0]),
                step_id=r[1],
                tool_name=r[2],
                tool_version=r[3],
                access_mode=r[4],
                status=r[5],
                arguments_redacted=json.loads(r[6]),
                output_digest=r[7],
                duration_ms=float(r[8]),
                error_code=r[9],
                recorded_at=r[10],
            )
            for r in rows
        )

    def get_task_checkpoints(self, actor: User, task_id: UUID) -> tuple[AgentCheckpoint, ...]:
        self.get_task(actor, task_id)
        with self.store.transaction() as db:
            rows = db.execute(
                """SELECT checkpoint_seq, plan_version, state, completed_steps_json, working_memory_json, created_at
                   FROM agent_task_checkpoints WHERE task_id = ? ORDER BY checkpoint_seq ASC""",
                (str(task_id),),
            ).fetchall()
        out: list[AgentCheckpoint] = []
        for r in rows:
            env = json.loads(r[4])
            out.append(
                AgentCheckpoint(
                    checkpoint_seq=int(r[0]),
                    plan_version=int(r[1]),
                    state=r[2],
                    completed_steps=tuple(json.loads(r[3])),
                    working_memory=dict(env.get("working_memory") or {}),
                    created_at=r[5],
                )
            )
        return tuple(out)
