"""Bounded Copilot execution, persistent audit, and human confirmation."""

import re
import sqlite3
from collections.abc import Callable
from datetime import date
from time import perf_counter, time
from uuid import UUID, uuid4

from .agent_contracts import Answer, Catalog, Execution, Fact, Plan, Question, Selection, ToolName, ToolSummary
from .agent_provider import Provider, ProviderError
from .agent_routing import route, validated_plan
from .agent_scope import active_actor, facilities, resolve_run, visible_report
from .agent_tools import TOOLS, TOOL_LIMIT, ToolContext, run_read_tool, visible_reports, visible_runs
from .agent_verify import verify
from .audit import now, record
from .db_adapter import storage_error_types
from .identity import WRITE, AccessError, User, permit
from .reporting import Reports
from .storage import SqliteRuns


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
    def __init__(self, store: SqliteRuns, provider: Provider):
        self.store = store
        self.reports = Reports(store)
        self.provider = provider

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
