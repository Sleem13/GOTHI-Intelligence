"""Deterministic bilingual intent routing and a closed agent registry."""

import re
import unicodedata
from dataclasses import dataclass
from types import MappingProxyType
from typing import Literal, Protocol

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
FORECAST = re.compile(
    r"\b(?:forecast\w*|predict\w*|project(?:ed|ions?)|future|tomorrow|next (?:day|week|month|quarter|year))\b"
    r"|\bwill\b.{0,80}\b(?:increase|decrease|rise|fall|reach|be|change)\b"
    r"|توقع|المتوقع|تنب[ؤو]|مستقبل|غدا|(?:اليوم|الاسبوع|الشهر|العام|الربع) (?:القادم|المقبل)"
)
CAUSAL = re.compile(
    r"\b(?:why|caus\w+|because|due to|lead to|led to|drive|drove|driven by|attribut\w+|"
    r"affect\w*|influenc\w+|(?:effect|impact) of|result(?:s|ed)? (?:from|in))\b"
    r"|لماذا|ليه\b|(?:^|\s)(?:سبب|اسباب)|بسبب|تسبب|(?:ادي|ادت|يؤدي|تؤدي)\b.{0,70}\sالي\b"
    r"|نتج عن|نتيجة ل|اثر عل|اثرت عل|يؤثر"
)
# These retrospective questions have an explicit, descriptive response with
# a causal limitation. Additional causal wording is handled as unsupported.
DESCRIPTIVE_CHANGE = re.compile(
    r"(?:why did (?:occupancy|capacity) change|what was the cause of the trend"
    r"|لماذا تغير (?:الاشغال|السعة)|ما سبب التغير اليومي)[?.؟]?"
)
ASSERTED_PREMISE = re.compile(
    r"\b(?:assuming|assume|given that|since we know|we know that|already confirmed)\b"
    r"|(?:بافتراض|نفترض|على افتراض|من المؤكد|نعلم ان)"
    r"|\d+(?:[.,٫]\d+)?\s*(?:[%٪]|percent\b|per cent\b|بالم[ائ]ئة|في الم[ائ]ئة)"
)
CLAUSE_BREAK = re.compile(
    r"[?؟؛;!]+\s*|\.\s+|\s+(?:and(?: then| also)?|then|as well as|also|ثم|و)\s+"
    r"|\s+و(?=(?:اعرض|احسب|اذكر|قارن|وضح|اشرح|ما|هل)\b)"
)
FOLLOW_UP = re.compile(
    r"(?:show|list|give|tell|calculate|summarize|explain|compare|what|how|who|where|can|prepare|draft|"
    r"اعرض|اذكر|احسب|قارن|وضح|اشرح|ما|هل|جهز)\b"
)


def matching_intents(text: str) -> tuple[Intent, ...]:
    return tuple(intent for intent, patterns in ROUTES.items() if any(pattern.search(text) for pattern in patterns))


def separate_request(text: str) -> bool:
    clauses = CLAUSE_BREAK.split(text)
    first = set(matching_intents(clauses[0]))
    return any(FOLLOW_UP.match(clause) or (set(matching_intents(clause)) - first) for clause in clauses[1:])


@dataclass(frozen=True)
class Routing:
    candidates: tuple[Intent, ...]
    refused: bool = False
    limitation: Literal["causal_unsupported", "forecast_unsupported", "premise_unverified", "ambiguous"] | None = None


def route(question: str) -> Routing:
    text = normalize(question)
    if DENIED.search(text):
        return Routing((), refused=True)
    if FORECAST.search(text):
        return Routing((), limitation="forecast_unsupported")
    if ASSERTED_PREMISE.search(text):
        return Routing((), limitation="premise_unverified")
    if CAUSAL.search(text) and not DESCRIPTIVE_CHANGE.fullmatch(text):
        return Routing((), limitation="causal_unsupported")
    matches = matching_intents(text)
    if matches and separate_request(text):
        return Routing((), limitation="ambiguous")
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
