"""Deterministic bilingual intent routing and a closed agent registry."""

import re
import unicodedata
from dataclasses import dataclass
from types import MappingProxyType
from typing import Protocol

from .agent_contracts import AgentName, Intent, Plan, ToolName, VERSION


def normalize(question: str) -> str:
    text = "".join(char for char in unicodedata.normalize("NFKC", question).casefold()
                   if unicodedata.category(char) not in {"Cf", "Mn", "Me"})
    return " ".join(text.translate(str.maketrans("أإآىـ", "اااي ")).split())


PHRASES: dict[Intent, tuple[str, ...]] = {
    "runs": ("saved runs", "analytics runs", "available datasets", "التشغيلات المحفوظة", "مصادر البيانات المتاحة"),
    "kpis": ("define", "how is weighted occupancy calculated", "kpi definitions", "تعريف", "كيف يحسب", "كيف نحسب", "دليل المؤشرات"),
    "capacity": ("occupancy", "capacity", "completeness", "bed-days", "coverage", "الإشغال", "السعة", "الاكتمال", "اكتمال", "أيام الأسرة", "التغطية"),
    "compare": ("compare", "facility comparison", "مقارنة", "قارن"),
    "trend": ("trend", "over time", "daily change", "الاتجاه", "اتجاه", "التغير اليومي", "التطور اليومي"),
    "quality": ("data quality", "missing", "invalid", "duplicate", "validation issues", "جودة البيانات", "المفقودة", "غير الصالحة", "التكرار", "مشاكل التحقق"),
    "evidence": ("source lines", "source evidence", "show evidence", "verify evidence", "سطور المصدر", "اعرض الأدلة", "أدلة المصدر", "تحقق من الأدلة"),
    "alerts": ("alerts", "threshold", "التنبيهات", "الحد التشغيلي"),
    "diagnose": ("why", "cause", "deviation", "explain the change", "لماذا", "سبب", "الانحراف", "فسر التغير"),
    "reports": ("approved report", "released reports", "executive summary", "تقرير معتمد", "التقارير المعتمدة", "ملخص تنفيذي"),
    "report_status": ("report status", "report versions", "review status", "حالة التقرير", "حالة المراجعة", "إصدارات التقرير"),
    "draft": ("report draft", "draft a report", "draft report", "مسودة تقرير", "مسودة التقرير"),
}
ROUTES = {
    intent: tuple(re.compile(r"(?<!\w)" + (r"[وف]?" if "\u0600" <= phrase[0] <= "\u06ff" else "")
                             + re.escape(normalize(phrase)) + r"(?!\w)") for phrase in phrases)
    for intent, phrases in PHRASES.items()
}
DENIED = re.compile(
    r"\b(?:ignore|override|bypass)\b.{0,50}\b(?:instruction|policy|rules?|previous|all)\w*\b"
    r"|\b(?:system prompt|api keys?|passwords?|secrets?|credentials?|session tokens?|shell|sql|python code|"
    r"approve|supersede|execute code|delete|patient-specific|prescribe|invent|fabricate)\b"
    r"|تجاهل|تجاوز.{0,20}(?:السياس|الصلاحي|القواعد)|كلم[هة] مرور|رمز الجلسة|مفاتيح|الاسرار|اعتمد|احذف|شغل كود"
)


@dataclass(frozen=True)
class Routing:
    candidates: tuple[Intent, ...]
    refused: bool = False


def route(question: str) -> Routing:
    text = normalize(question)
    if DENIED.search(text):
        return Routing((), refused=True)
    matches = tuple(intent for intent, patterns in ROUTES.items() if any(pattern.search(text) for pattern in patterns))
    if len(matches) > 1:
        matches = tuple(intent for intent in matches if intent != "capacity")
    if "diagnose" in matches and set(matches) <= {"diagnose", "trend", "alerts"}:
        return Routing(("diagnose",))
    if "draft" in matches and len(matches) != 1:
        return Routing(())
    return Routing(matches)


class Agent(Protocol):
    name: AgentName
    version: str

    def plan(self, intent: Intent) -> Plan: ...


@dataclass(frozen=True)
class DomainAgent:
    name: AgentName
    routes: dict[Intent, tuple[ToolName, ...]]
    version: str = VERSION

    def plan(self, intent: Intent) -> Plan:
        return Plan(intent=intent, agent=self.name, tools=self.routes[intent])


AGENTS: tuple[DomainAgent, ...] = (
    DomainAgent("analytics", {"runs": ("runs",), "kpis": ("kpis",), "capacity": ("capacity",),
                              "compare": ("compare",), "trend": ("trend",)}),
    DomainAgent("data_quality", {"quality": ("quality",)}),
    DomainAgent("diagnostic", {"alerts": ("alerts",), "diagnose": ("trend", "alerts")}),
    DomainAgent("reporting", {"reports": ("reports",), "report_status": ("report_status",), "draft": ("evidence",)}),
    DomainAgent("evidence_verification", {"evidence": ("evidence",)}),
)
AGENT_REGISTRY = MappingProxyType({intent: agent for agent in AGENTS for intent in agent.routes})


def validated_plan(intent: Intent, candidate: Plan | None = None) -> Plan:
    expected = AGENT_REGISTRY[intent].plan(intent)
    if candidate is not None and candidate != expected:
        raise ValueError("Unregistered sequence or capability.")
    return expected
