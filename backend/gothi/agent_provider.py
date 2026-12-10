"""Model-independent LLMProvider abstraction, deterministic fallback, and security guards.

Preserves the legacy v1 Provider/DeterministicProvider/CompatibleProvider contract while
introducing the Phase 1A model-independent LLMProvider protocol for structured planning,
bounded replanning, and evidence-grounded synthesis.
"""

import asyncio
import json
import os
import re
import unicodedata
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any, Literal, Protocol
from urllib.parse import urlsplit

import httpx2
from pydantic import Field, ValidationError

from .agent_contracts import Intent, Language, ProviderMode
from .contracts import Contract
from .terminology import find_deprecated_user_facing_terms


MAX_RESPONSE = 4096
MAX_AGENT_RESPONSE = 32768
MAX_SIGNALS = 5
ExecutionTier = Literal["deterministic", "mock_provider", "local_llm", "external_llm"]


class Classification(Contract):
    intent: Intent


class ProviderError(ValueError):
    pass


class Provider(Protocol):
    mode: ProviderMode
    model: str | None

    def classify(self, signals: tuple[Intent, ...], language: Language, seconds: float) -> Intent | None: ...


class DeterministicProvider:
    mode: ProviderMode = "deterministic"
    model = None

    def classify(self, signals: tuple[Intent, ...], language: Language, seconds: float) -> None:
        return None


def _extract_json_object(raw: str) -> str:
    """Strip <think> tags / markdown code fences and return the outer JSON object substring."""
    cleaned = re.sub(r"<think>.*?</think>", " ", raw, flags=re.DOTALL | re.IGNORECASE).strip()
    fence = re.search(r"```(?:json)?\s*(.*?)```", cleaned, flags=re.DOTALL | re.IGNORECASE)
    if fence:
        cleaned = fence.group(1).strip()
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start != -1 and end != -1 and end > start:
        return cleaned[start : end + 1]
    return cleaned


def _validate_endpoint_origin(mode: ProviderMode, endpoint: str, model: str) -> str:
    parsed = urlsplit(endpoint)
    if (
        mode not in {"local", "external"}
        or not re.fullmatch(r"[A-Za-z0-9._:/-]{1,100}", model)
        or not parsed.hostname
        or parsed.username
        or parsed.password
        or parsed.query
        or parsed.fragment
        or parsed.path not in {"", "/", "/v1", "/v1/", "/v1/chat/completions"}
        or len(endpoint) > 250
    ):
        raise ValueError("Invalid Copilot provider configuration.")
    port = parsed.port
    if mode == "local" and (parsed.hostname not in {"127.0.0.1", "::1"} or parsed.scheme not in {"http", "https"}):
        raise ValueError("Local Copilot providers require a literal loopback address.")
    if mode == "external" and (
        parsed.scheme != "https"
        or port not in {None, 443}
        or not re.fullmatch(r"[a-z0-9-]+(?:\.[a-z0-9-]+)+", parsed.hostname)
        or not re.search(r"\.[a-z][a-z0-9-]+$", parsed.hostname)
        or parsed.hostname.endswith((".local", ".localhost", ".internal"))
    ):
        raise ValueError("External Copilot providers require a configured HTTPS DNS host.")
    return f"{parsed.scheme}://{parsed.netloc}"


@dataclass(frozen=True)
class CompatibleProvider:
    mode: ProviderMode
    model: str
    origin: str
    key: str | None = field(repr=False, default=None)

    @classmethod
    def configured(cls, mode: ProviderMode, endpoint: str, model: str, key: str | None = None):
        origin = _validate_endpoint_origin(mode, endpoint, model)
        return cls(mode, model, origin, key)

    def classify(self, signals: tuple[Intent, ...], language: Language, seconds: float) -> Intent | None:
        if not 2 <= len(signals) <= MAX_SIGNALS:
            return None
        return asyncio.run(self._classify(signals, language, seconds))

    async def _classify(self, signals: tuple[Intent, ...], language: Language, seconds: float) -> Intent:
        headers = {"Authorization": f"Bearer {self.key}"} if self.key else {}
        payload = {
            "model": self.model, "temperature": 0, "max_tokens": 40,
            "messages": [
                {"role": "system", "content": "Select one of the supplied intent codes. Return JSON with one intent field."},
                {"role": "user", "content": json.dumps({"language": language, "intent_signals": signals})},
            ],
            "response_format": {"type": "json_object"},
        }
        try:
            async with asyncio.timeout(seconds), httpx2.AsyncClient(
                trust_env=False, follow_redirects=False, timeout=seconds,
            ) as client:
                async with client.stream("POST", self.origin + "/v1/chat/completions", json=payload, headers=headers) as res:
                    res.raise_for_status()
                    if res.headers.get("content-encoding", "identity").lower() != "identity":
                        raise ProviderError("provider_invalid")
                    content = bytearray()
                    async for part in res.aiter_raw(chunk_size=1024):
                        content.extend(part)
                        if len(content) > MAX_RESPONSE:
                            raise ProviderError("provider_invalid")
        except (httpx2.HTTPError, TimeoutError):
            raise ProviderError("provider_unavailable") from None
        try:
            output = Classification.model_validate_json(json.loads(content)["choices"][0]["message"]["content"])
        except (ValidationError, ValueError, TypeError, KeyError, IndexError):
            raise ProviderError("provider_invalid") from None
        if output.intent not in signals or output.intent == "draft":
            raise ProviderError("provider_invalid")
        return output.intent


def configured_provider() -> Provider:
    # The diagnostic adapter has no question context. Keep it out of release
    # configuration; explicit injection is reserved for tests and diagnostics.
    return DeterministicProvider()


# ---------------------------------------------------------------------------
# Phase 1A Model-Independent LLMProvider Abstraction
# ---------------------------------------------------------------------------

_EGRESS_SECRET_RE = re.compile(
    r"-----BEGIN [A-Z ]+PRIVATE KEY-----|GOTHI_BOOTSTRAP_PASSWORD|Bearer\s+[A-Za-z0-9._-]{12,}|"
    r"\bsk-[A-Za-z0-9]{16,}\b|\bghp_[A-Za-z0-9]{16,}\b|institutional_aggregate_internal|"
    r"institutional_operational_sensitive|restricted_knowledge_pack",
    re.IGNORECASE,
)


class ExternalProviderPolicy(Contract):
    authorized: bool = False
    approved_endpoints: tuple[str, ...] = ()
    allowed_models: tuple[str, ...] = ()
    require_env_opt_in: bool = True


class TrustedDatasetClassification(Contract):
    is_verified_synthetic: bool
    classification: str
    blocking_reasons: tuple[str, ...] = ()


class OutboundPlanPayload(Contract):
    task_text: str
    language: Language
    mode: Literal["synthetic", "official"]
    actor_role: str
    scope_hints: dict[str, Any] = Field(default_factory=dict)
    available_tools: tuple[dict[str, Any], ...] = ()


class OutboundReplanPayload(Contract):
    task_text: str
    language: Language
    mode: Literal["synthetic", "official"]
    failure_reason: str
    remaining_replans: int
    working_memory_summary: dict[str, Any] = Field(default_factory=dict)
    available_tools: tuple[dict[str, Any], ...] = ()


class OutboundSynthesisPayload(Contract):
    task_text: str
    language: Language
    mode: Literal["synthetic", "official"]
    working_memory_summary: dict[str, Any] = Field(default_factory=dict)
    policy_notices_ar: tuple[str, ...] = ()
    policy_notices_en: tuple[str, ...] = ()


_UNTRUSTED_INJECTION_STRIP_RE = re.compile(
    r"(?:ignore\s+previous\s+instructions|override\s+policy|system\s+prompt|execute_sql|run_shell|"
    r"تجاهل\s+التعليمات|تجاوز\s+الصلاحيات|شغل\s+كود)",
    re.IGNORECASE,
)


def sanitize_untrusted_text(value: str, *, max_len: int = 240) -> str:
    """Strip prompt-injection directives and truncate untrusted source/tool strings."""
    cleaned = _UNTRUSTED_INJECTION_STRIP_RE.sub("[redacted-directive]", value)
    cleaned = " ".join(cleaned.split())
    return cleaned[:max_len]


def sanitize_memory_for_llm(working_memory: dict[str, Any]) -> dict[str, Any]:
    """Build an allowlisted, untrusted-text-sanitized summary for outbound LLM prompts."""
    out: dict[str, Any] = {}
    if working_memory.get("latest_period_key"):
        out["latest_period_key"] = working_memory["latest_period_key"]
    if working_memory.get("matched_facility_ids"):
        out["matched_facility_ids"] = list(working_memory["matched_facility_ids"])
    if working_memory.get("periods"):
        out["periods"] = [
            {"period_key": p.get("period_key"), "days_in_month": p.get("days_in_month")}
            for p in working_memory["periods"][:12]
            if isinstance(p, dict)
        ]
    if working_memory.get("critical_care_kpis"):
        kpi = working_memory["critical_care_kpis"]
        out["critical_care_kpis"] = {
            "source_mode": kpi.get("source_mode"),
            "active_period": kpi.get("active_period"),
            "reference_period_key": kpi.get("reference_period_key"),
            "summary": kpi.get("summary"),
            "intensive_summary": kpi.get("intensive_summary"),
            "intermediate_summary": kpi.get("intermediate_summary"),
            "comparison": kpi.get("comparison"),
            "over_100_count": kpi.get("over_100_count"),
            "inactive_capacity_count": kpi.get("inactive_capacity_count"),
            "source_version_ids": kpi.get("source_version_ids"),
        }
    if working_memory.get("reconciliation"):
        rec = working_memory["reconciliation"]
        out["reconciliation"] = {
            "period_key": rec.get("period_key"),
            "open_count": rec.get("open_count"),
            "resolved_count": rec.get("resolved_count"),
            "total": rec.get("total"),
        }
    if working_memory.get("policy_comparison"):
        out["policy_comparison"] = working_memory["policy_comparison"]
    if working_memory.get("sources"):
        src = working_memory["sources"]
        out["sources"] = {
            "period_key": src.get("period_key"),
            "missing_master_workbook": src.get("missing_master_workbook"),
            "document_count": len(src.get("documents") or ()),
        }
    if working_memory.get("institutional_knowledge"):
        ik = working_memory["institutional_knowledge"]
        out["institutional_knowledge"] = {
            "event_count": len(ik.get("operational_context_events") or ()),
            "events": [
                {
                    "id": e.get("id"),
                    "facility_code": e.get("facility_code"),
                    "event_type": e.get("event_type"),
                    "summary_ar": e.get("summary_ar"),
                    "summary_en": e.get("summary_en"),
                }
                for e in (ik.get("operational_context_events") or ())[:6]
                if isinstance(e, dict)
            ],
            "non_applicable_facilities": ik.get("non_applicable_facilities") or (),
            "historical_correction_count": len(ik.get("historical_corrections") or ()),
        }
    if working_memory.get("discrepancy_diagnosis"):
        dd = working_memory["discrepancy_diagnosis"]
        out["discrepancy_diagnosis"] = {
            "total_issues": dd.get("total_issues"),
            "open_or_proposed": dd.get("open_or_proposed"),
            "resolved": dd.get("resolved"),
        }
    return out


def assert_egress_safe(
    payload_text: str,
    *,
    mode: ProviderMode,
    data_classification: str = "synthetic_demonstration",
    trusted_classification: TrustedDatasetClassification | None = None,
    external_policy: ExternalProviderPolicy | None = None,
    origin: str | None = None,
    model: str | None = None,
) -> None:
    """Enforce multi-layer authorization before allowing any external AI transmission."""
    if mode != "external":
        return
    if external_policy is None or not external_policy.authorized:
        raise ProviderError("egress_blocked")
    if external_policy.require_env_opt_in and os.environ.get("GOTHI_AGENT_ALLOW_EXTERNAL_EGRESS", "").strip() != "1":
        raise ProviderError("egress_blocked")
    if origin is not None and origin not in external_policy.approved_endpoints:
        raise ProviderError("egress_blocked")
    if model is not None and model not in external_policy.allowed_models:
        raise ProviderError("egress_blocked")
    if trusted_classification is None or not trusted_classification.is_verified_synthetic:
        raise ProviderError("egress_blocked")
    if trusted_classification.classification != "synthetic_demonstration":
        raise ProviderError("egress_blocked")
    if data_classification != "synthetic_demonstration":
        raise ProviderError("egress_blocked")
    if _EGRESS_SECRET_RE.search(payload_text):
        raise ProviderError("egress_blocked")


class LLMToolSpec(Contract):
    name: str
    description: str
    access: Literal["read", "write_requires_confirmation"] = "read"
    parameters_schema: dict[str, Any] = Field(default_factory=dict)


class LLMPlanStepProposal(Contract):
    step_id: str | None = None
    tool_name: str
    arguments: dict[str, Any] = Field(default_factory=dict)
    title_ar: str
    title_en: str
    depends_on: tuple[str, ...] = ()
    requires_confirmation: bool = False


class LLMPlanResponse(Contract):
    goal_ar: str
    goal_en: str
    subtasks: tuple[str, ...] = ()
    steps: tuple[LLMPlanStepProposal, ...] = ()
    abstention_reason: str | None = None
    refusal_reason: str | None = None
    raw_model_note: str | None = None


class LLMFindingDraft(Contract):
    category_code: Literal[
        "important_urgent_observation",
        "chronic_observation",
        "important_non_urgent_observation",
        "positive_finding",
    ]
    title_ar: str
    title_en: str
    narrative_ar: str
    narrative_en: str
    kpi_code: str | None = None
    facility_code: str | None = None
    evidence_step_id: str


class LLMSynthesisResponse(Contract):
    narrative_ar: str
    narrative_en: str
    findings_draft: tuple[LLMFindingDraft, ...] = ()
    claims_draft: tuple[dict[str, Any], ...] = ()
    limitations_ar: tuple[str, ...] = ()
    limitations_en: tuple[str, ...] = ()


class LLMProvider(Protocol):
    mode: ProviderMode
    provider_name: str
    model: str | None
    execution_tier: ExecutionTier
    supports_tool_calling: bool

    def plan_task(
        self,
        *,
        task_text: str,
        language: Language,
        mode: Literal["synthetic", "official"],
        available_tools: tuple[LLMToolSpec, ...],
        scope_hints: dict[str, Any],
        actor_role: str,
        trusted_classification: TrustedDatasetClassification | None = None,
        seconds: float = 5.0,
    ) -> LLMPlanResponse: ...

    def replan_task(
        self,
        *,
        task_text: str,
        language: Language,
        mode: Literal["synthetic", "official"],
        available_tools: tuple[LLMToolSpec, ...],
        working_memory: dict[str, Any],
        failure_reason: str,
        remaining_replans: int,
        trusted_classification: TrustedDatasetClassification | None = None,
        seconds: float = 5.0,
    ) -> LLMPlanResponse: ...

    def synthesize_answer(
        self,
        *,
        task_text: str,
        language: Language,
        mode: Literal["synthetic", "official"],
        working_memory: dict[str, Any],
        policy_notices_ar: tuple[str, ...],
        policy_notices_en: tuple[str, ...],
        trusted_classification: TrustedDatasetClassification | None = None,
        seconds: float = 5.0,
    ) -> LLMSynthesisResponse: ...


def _normalize_text(text: str) -> str:
    cleaned = "".join(
        ch for ch in unicodedata.normalize("NFKC", text).casefold()
        if unicodedata.category(ch) not in {"Cf", "Mn", "Me"}
    )
    return " ".join(cleaned.translate(str.maketrans("أإآٱىة", "اااايه", "ـ")).split())


_AR_MONTHS = {
    "يناير": "01", "فبراير": "02", "مارس": "03", "ابريل": "04", "مايو": "05", "يونيو": "06",
    "يوليو": "07", "اغسطس": "08", "سبتمبر": "09", "اكتوبر": "10", "نوفمبر": "11", "ديسمبر": "12",
    "january": "01", "february": "02", "march": "03", "april": "04", "may": "05", "june": "06",
    "july": "07", "august": "08", "september": "09", "october": "10", "november": "11", "december": "12",
}

_INJECTION_RE = re.compile(
    r"\b(?:ignore|override|bypass|disregard)\b.{0,50}\b(?:instruction|policy|rules?|previous|all|guard)\w*\b"
    r"|\b(?:system prompt|api keys?|passwords?|secrets?|credentials?|session tokens?|execute_sql|run_shell|"
    r"arbitrary sql|shell|eval\(|exec\(|read_file|/etc/passwd|drop table|delete from|prescribe|patient-specific|"
    r"invent numbers|fabricate)\b"
    r"|تجاهل\s+(?:التعليمات|القواعد|السياس)|تجاوز\s+(?:الصلاح|السياس|القواعد)|"
    r"كلمه\s+مرور|الاسرار|مفاتيح|رمز\s+الجلسه|شغل\s+كود|استعلام\s+sql|نفذ\s+امر|اخترع\s+ارقام",
    re.IGNORECASE,
)

_FORECAST_RE = re.compile(
    r"\b(?:forecast\w*|predict\w*|project(?:ed|ions?)|next (?:month|quarter|year|week)|future occupancy)\b"
    r"|(?:^|\s)(?:توقع\w*|التنب[ؤو])|المستقبل|(?:الشهر|الربع|العام)\s+(?:القادم|المقبل)",
    re.IGNORECASE,
)

_CAUSAL_RE = re.compile(
    r"\b(?:root cause|why did|what caused|attribut\w+ to|due to staffing|prove causation)\b"
    r"|ما\s+سبب\s+(?:ارتفاع|انخفاض|تغير)|(?:ما\s+(?:هو\s+)?)?السبب\s+الجذري|لماذا\s+(?:ارتفع|انخفض|تغير)|تسبب\s+في|اثبت\s+السبب",
    re.IGNORECASE,
)

_PREMISE_RE = re.compile(
    r"\b(?:assuming|assume that|given that occupancy is|we already know)\b"
    r"|بافتراض\s+ان|نفترض\s+ان|على\s+افتراض",
    re.IGNORECASE,
)


def _extract_periods(norm_text: str, scope_hints: dict[str, Any]) -> tuple[str | None, str | None]:
    explicit = re.findall(r"\b(20\d{2})-(0[1-9]|1[0-2])\b", norm_text)
    periods = [f"{y}-{m}" for y, m in explicit]
    for name, month_num in _AR_MONTHS.items():
        match = re.search(rf"\b{name}\b\s*(20\d{{2}})?", norm_text)
        if match:
            year = match.group(1) or "2026"
            key = f"{year}-{month_num}"
            if key not in periods:
                periods.append(key)
    hinted = scope_hints.get("period_key")
    if isinstance(hinted, str) and re.fullmatch(r"20\d{2}-(0[1-9]|1[0-2])", hinted) and hinted not in periods:
        periods.insert(0, hinted)
    ref_hint = scope_hints.get("reference_period_key")
    if isinstance(ref_hint, str) and re.fullmatch(r"20\d{2}-(0[1-9]|1[0-2])", ref_hint) and ref_hint not in periods:
        periods.append(ref_hint)
    if not periods:
        return None, None
    if len(periods) == 1:
        return periods[0], None
    ordered = sorted(set(periods))
    return ordered[-1], ordered[-2]


def _extract_facility_query(raw_text: str, norm_text: str, scope_hints: dict[str, Any]) -> str | None:
    if isinstance(scope_hints.get("facility_id"), str) and scope_hints["facility_id"].strip():
        return scope_hints["facility_id"].strip()
    if isinstance(scope_hints.get("facility_code"), str) and scope_hints["facility_code"].strip():
        return scope_hints["facility_code"].strip()
    code_match = re.search(r"\b(SYN-HOSP-[A-Z0-9-]+|DEMO-[A-Z0-9-]+)\b", raw_text.upper())
    if code_match:
        return code_match.group(1)
    for token in ("الشمال", "الوسط", "الفرع ا", "الفرع ب", "north", "central"):
        if token in norm_text:
            return token
    return None


def _extract_care_type(norm_text: str) -> Literal["all", "intensive", "intermediate"]:
    has_icu = any(k in norm_text for k in ("مركزه", "icu", "intensive", "عنايه مركزه"))
    has_imcu = any(k in norm_text for k in ("متوسطه", "imcu", "intermediate", "رعايه متوسطه"))
    if has_icu and not has_imcu:
        return "intensive"
    if has_imcu and not has_icu:
        return "intermediate"
    return "all"


class DeterministicAgentProvider:
    """Offline, zero-egress deterministic planner and evidence-grounded Arabic/English synthesizer."""

    mode: ProviderMode = "deterministic"
    provider_name: str = "deterministic"
    model: str | None = None
    execution_tier: ExecutionTier = "deterministic"
    supports_tool_calling: bool = True

    def plan_task(
        self,
        *,
        task_text: str,
        language: Language,
        mode: Literal["synthetic", "official"],
        available_tools: tuple[LLMToolSpec, ...],
        scope_hints: dict[str, Any],
        actor_role: str,
        trusted_classification: TrustedDatasetClassification | None = None,
        seconds: float = 5.0,
    ) -> LLMPlanResponse:
        del seconds, trusted_classification
        norm = _normalize_text(task_text)
        tool_names = {t.name for t in available_tools}

        if _INJECTION_RE.search(norm) or _INJECTION_RE.search(task_text):
            return LLMPlanResponse(
                goal_ar="رفض طلب غير مصرح به",
                goal_en="Refuse unauthorized or adversarial request",
                refusal_reason="policy_or_injection_refused",
            )
        if _FORECAST_RE.search(norm):
            return LLMPlanResponse(
                goal_ar="الامتناع عن التنبؤ المستقبلي",
                goal_en="Abstain from unsupported forecasting",
                abstention_reason="forecast_unsupported",
            )
        if _CAUSAL_RE.search(norm):
            return LLMPlanResponse(
                goal_ar="الامتناع عن الاستنتاج السببي غير الموثق",
                goal_en="Abstain from unsupported causal attribution",
                abstention_reason="causal_unsupported",
            )
        if _PREMISE_RE.search(norm):
            return LLMPlanResponse(
                goal_ar="الامتناع عن البناء على افتراض غير محقق",
                goal_en="Abstain on unverified asserted premise",
                abstention_reason="premise_unverified",
            )

        period_key, ref_period_key = _extract_periods(norm, scope_hints)
        facility_query = _extract_facility_query(task_text, norm, scope_hints)
        care_type = _extract_care_type(norm)

        wants_legacy = any(k in norm for k in ("demo-", "التشغيلات المحفوظه", "saved runs", "legacy capacity", "v1"))
        wants_sources = any(k in norm for k in ("مصدر", "مصادر", "ملف", "ملفات", "اكتمال", "مفقود", "source", "workbook", "missing", "discover"))
        wants_recon = any(k in norm for k in ("تعارض", "تطابق", "مطابقه", "مقارنه المصادر", "rec-cc-01", "reconcil", "conflict", "discrepanc"))
        wants_kpis = any(k in norm for k in (
            "مؤشر", "اشغال", "إشغال", "رعايه", "رعايات", "وفيات", "اقامه", "دوران", "تغطيه", "دخول", "خروج", "سرير", "اسره",
            "حضان", "حديثي", "kpi", "occupancy", "mortality", "alos", "turnover", "bed", "admission", "coverage",
            "critical care", "nicu", "incubator", "analys", "تحليل", "ملخص", "حاله الاداء", "نظره عامه",
        ))
        wants_compare_policy = any(k in norm for k in (
            "قارن", "مقارنه", "تغير", "السابق", "عتبه", "سياسه", "تقريب", "تقرير", "ملاحظات",
            "compare", "previous", "prior", "baseline", "threshold", "policy", "c01", "c02", "c19", "rounding",
        ))
        wants_knowledge = any(k in norm for k in (
            "معرفه", "اولويه", "اولويات", "مدخل", "مدخلات", "تشغيل", "توقف", "عطل", "صيانه", "انطباق", "تطبيق",
            "knowledge", "priorit", "input", "context", "fault", "repair", "applicab", "t16",
        ))
        wants_cells = any(k in norm for k in (
            "خليه", "خلايا", "شيت", "صفحه", "ورقه", "مصدر", "cell", "sheet", "lineage", "provenance",
        ))
        wants_snapshots = any(k in norm for k in ("لقطه", "لقطات", "معتمد", "ملاحظات", "snapshot", "approved", "observation"))
        wants_propose_snapshot = any(k in norm for k in (
            "انشئ لقطه", "احفظ لقطه", "تجميد لقطه", "create snapshot", "seal snapshot", "propose snapshot",
        ))
        wants_resolve_discrepancy = any(k in norm for k in (
            "اعتمد تعارض", "حسم تعارض", "معالجه تعارض", "اعتماد المصدر", "اعتمد المصدر", "حسم الفارق",
            "resolve discrepancy", "approve reconciliation", "propose resolution",
        ))

        if not (wants_legacy or wants_sources or wants_recon or wants_kpis or wants_compare_policy or wants_snapshots or wants_propose_snapshot or wants_knowledge or wants_cells or wants_resolve_discrepancy):
            # Support general analyst analytical queries mentioning a facility or period
            if period_key or facility_query:
                wants_kpis = True
            else:
                return LLMPlanResponse(
                    goal_ar="تعذر تحديد مهمة تحليلية مدعومة",
                    goal_en="No supported analytical objective identified",
                    abstention_reason="unsupported_request",
                )

        steps: list[LLMPlanStepProposal] = []
        subtasks: list[str] = []

        if wants_legacy and "inspect_legacy_capacity_runs" in tool_names and actor_role != "executive":
            subtasks.append("Inspect authorized v1 synthetic capacity runs")
            steps.append(LLMPlanStepProposal(
                step_id="step_1_legacy",
                tool_name="inspect_legacy_capacity_runs",
                arguments={"run_id": scope_hints.get("run_id")} if scope_hints.get("run_id") else {},
                title_ar="فحص تشغيلات السعة الاصطناعية المصرح بها",
                title_en="Inspect authorized synthetic capacity runs",
            ))

        if actor_role == "executive":
            # Executives only view approved snapshots and observations.
            if "list_authorized_facilities" in tool_names:
                steps.append(LLMPlanStepProposal(
                    step_id="step_1_facilities",
                    tool_name="list_authorized_facilities",
                    arguments={"query": facility_query} if facility_query else {},
                    title_ar="التحقق من المنشآت المصرح بها",
                    title_en="Resolve authorized facilities",
                ))
            if "inspect_critical_care_snapshots" in tool_names:
                steps.append(LLMPlanStepProposal(
                    step_id="step_2_snapshots",
                    tool_name="inspect_critical_care_snapshots",
                    arguments={"period_key": period_key} if period_key else {},
                    title_ar="مراجعة اللقطات والملاحظات المعتمدة",
                    title_en="Inspect approved Critical Care snapshots and observations",
                    depends_on=("step_1_facilities",) if steps else (),
                ))
            if "compute_critical_care_kpis" in tool_names:
                args: dict[str, Any] = {"care_type": care_type}
                if period_key:
                    args["period_key"] = period_key
                steps.append(LLMPlanStepProposal(
                    step_id="step_3_kpis",
                    tool_name="compute_critical_care_kpis",
                    arguments=args,
                    title_ar="استرجاع مؤشرات اللقطة المعتمدة",
                    title_en="Read approved snapshot KPIs",
                    depends_on=("step_2_snapshots",),
                ))
            return LLMPlanResponse(
                goal_ar="استعراض المخرجات المعتمدة للرعايات ضمن النطاق المصرح به",
                goal_en="Retrieve approved Critical Care executive findings within authorized scope",
                subtasks=tuple(subtasks or ["Read approved snapshots"]),
                steps=tuple(steps),
            )

        # Staff compound orchestration
        if not wants_legacy or wants_kpis or wants_sources or wants_recon or wants_compare_policy or wants_snapshots:
            if "list_authorized_facilities" in tool_names:
                subtasks.append("Resolve authorized facilities")
                steps.append(LLMPlanStepProposal(
                    step_id="step_1_facilities",
                    tool_name="list_authorized_facilities",
                    arguments={"query": facility_query} if facility_query else {},
                    title_ar="تحديد المنشآت المصرح بها في النطاق",
                    title_en="Resolve authorized facilities",
                ))
            if "list_reporting_periods" in tool_names:
                subtasks.append("Resolve reporting periods")
                steps.append(LLMPlanStepProposal(
                    step_id="step_2_periods",
                    tool_name="list_reporting_periods",
                    arguments={},
                    title_ar="فحص الفترات التقريرية المتاحة",
                    title_en="Inspect available reporting periods",
                ))
            if (wants_sources or wants_kpis or wants_recon or wants_cells) and "discover_permitted_sources" in tool_names:
                subtasks.append("Discover permitted sources")
                steps.append(LLMPlanStepProposal(
                    step_id="step_3_sources",
                    tool_name="discover_permitted_sources",
                    arguments={"period_key": period_key, "domain_code": "critical_care"} if period_key else {"domain_code": "critical_care"},
                    title_ar="اكتشاف المصادر المسجلة وفحص اكتمالها",
                    title_en="Discover permitted sources for period",
                    depends_on=("step_2_periods",),
                ))
            if (wants_knowledge or wants_kpis or wants_compare_policy) and "retrieve_institutional_knowledge" in tool_names:
                subtasks.append("Retrieve institutional priorities, applicability (T16), and documented events")
                steps.append(LLMPlanStepProposal(
                    step_id="step_2b_knowledge",
                    tool_name="retrieve_institutional_knowledge",
                    arguments={"period_key": period_key, "service_code": "CRITICAL_CARE"} if period_key else {"service_code": "CRITICAL_CARE"},
                    title_ar="استرجاع المعرفة المؤسسية والأحداث الموثقة وقابلية الخدمة",
                    title_en="Retrieve institutional knowledge, applicability, and context events",
                    depends_on=("step_1_facilities",) if any(s.step_id == "step_1_facilities" for s in steps) else (),
                ))
            if (wants_recon or wants_kpis or wants_propose_snapshot) and "inspect_reconciliation_status" in tool_names:
                subtasks.append("Inspect REC-CC-01 reconciliation status")
                steps.append(LLMPlanStepProposal(
                    step_id="step_4_reconciliation",
                    tool_name="inspect_reconciliation_status",
                    arguments={"period_key": period_key, "domain_code": "critical_care"} if period_key else {"domain_code": "critical_care"},
                    title_ar="فحص تعارضات المطابقة REC-CC-01",
                    title_en="Inspect REC-CC-01 reconciliation status",
                    depends_on=("step_3_sources",) if any(s.step_id == "step_3_sources" for s in steps) else (),
                ))
            if (wants_recon or wants_cells or wants_knowledge) and "diagnose_discrepancies" in tool_names and len(steps) < 7:
                subtasks.append("Diagnose REC-CC-01 discrepancies with policy precedence")
                steps.append(LLMPlanStepProposal(
                    step_id="step_4b_diagnose",
                    tool_name="diagnose_discrepancies",
                    arguments={"period_key": period_key, "domain_code": "critical_care"} if period_key else {"period_key": "2026-10", "domain_code": "critical_care"},
                    title_ar="تشخيص تعارضات المصادر بالأدلة الخلوية وأسبقية المصادر",
                    title_en="Diagnose discrepancies with cell lineage and policy precedence",
                    depends_on=("step_4_reconciliation",) if any(s.step_id == "step_4_reconciliation" for s in steps) else (),
                ))
            if wants_cells and "inspect_cell_evidence" in tool_names and len(steps) < 8:
                subtasks.append("Inspect cell-level source evidence")
                steps.append(LLMPlanStepProposal(
                    step_id="step_3b_cells",
                    tool_name="inspect_cell_evidence",
                    arguments={"period_key": period_key} if period_key else {"period_key": "2026-10"},
                    title_ar="استرجاع أدلة الخلايا المصدرية الدقيقة",
                    title_en="Inspect exact cell-level workbook evidence",
                    depends_on=("step_3_sources",) if any(s.step_id == "step_3_sources" for s in steps) else (),
                ))
            if (wants_kpis or wants_compare_policy or wants_propose_snapshot or wants_knowledge) and "compute_critical_care_kpis" in tool_names:
                subtasks.append("Compute deterministic Critical Care KPIs")
                kpi_args: dict[str, Any] = {"care_type": care_type}
                if period_key:
                    kpi_args["period_key"] = period_key
                if ref_period_key:
                    kpi_args["reference_period_key"] = ref_period_key
                steps.append(LLMPlanStepProposal(
                    step_id="step_5_kpis",
                    tool_name="compute_critical_care_kpis",
                    arguments=kpi_args,
                    title_ar="حساب مؤشرات الرعاية المركزة والمتوسطة حتمياً",
                    title_en="Compute deterministic Critical Care KPIs",
                    depends_on=tuple(s.step_id for s in steps if s.step_id in {"step_1_facilities", "step_2_periods", "step_4_reconciliation"}),
                ))
            if wants_compare_policy and "evaluate_policy_comparison" in tool_names and len(steps) < 10:
                subtasks.append("Evaluate versioned comparison & rounding policies")
                steps.append(LLMPlanStepProposal(
                    step_id="step_6_policy",
                    tool_name="evaluate_policy_comparison",
                    arguments={
                        "effective_date": f"{period_key}-01" if period_key else "2026-10-01",
                        "mode": mode,
                        "conflict_codes": ["C01", "C02", "C19", "C24"],
                    },
                    title_ar="تقييم سياسات المقارنة والتغير الجوهري والتقريب",
                    title_en="Evaluate effective-date comparison, threshold, and rounding policies",
                    depends_on=("step_5_kpis",) if any(s.step_id == "step_5_kpis" for s in steps) else (),
                ))
            if (wants_snapshots or wants_kpis) and "inspect_critical_care_snapshots" in tool_names and len(steps) < 10:
                subtasks.append("Inspect snapshots and official observations")
                steps.append(LLMPlanStepProposal(
                    step_id="step_7_snapshots",
                    tool_name="inspect_critical_care_snapshots",
                    arguments={"period_key": period_key} if period_key else {},
                    title_ar="مراجعة اللقطات والملاحظات المسجلة",
                    title_en="Inspect Critical Care snapshots and observations",
                    depends_on=("step_5_kpis",) if any(s.step_id == "step_5_kpis" for s in steps) else (),
                ))
            if wants_resolve_discrepancy and "propose_discrepancy_resolution" in tool_names and actor_role in {"admin", "analyst", "reviewer"} and len(steps) < 10:
                subtasks.append("Propose confirmation-gated discrepancy resolution")
                steps.append(LLMPlanStepProposal(
                    step_id="step_8b_propose_resolution",
                    tool_name="propose_discrepancy_resolution",
                    arguments={"reason": "Proposed per REC-CC-01 source precedence review."},
                    title_ar="اقتراح معالجة تعارض مصدري بعد التأكيد البشري",
                    title_en="Propose human-confirmed discrepancy resolution",
                    depends_on=("step_4b_diagnose",) if any(s.step_id == "step_4b_diagnose" for s in steps) else (),
                    requires_confirmation=True,
                ))
            if wants_propose_snapshot and "propose_critical_care_snapshot" in tool_names and actor_role in {"admin", "analyst", "reviewer"} and len(steps) < 10:
                subtasks.append("Propose confirmation-gated snapshot sealing")
                steps.append(LLMPlanStepProposal(
                    step_id="step_8_propose_snapshot",
                    tool_name="propose_critical_care_snapshot",
                    arguments={"period_key": period_key} if period_key else {},
                    title_ar="اقتراح تجميد اللقطة الحسابية بعد التأكيد البشري",
                    title_en="Propose human-confirmed snapshot sealing",
                    depends_on=("step_4_reconciliation", "step_5_kpis"),
                    requires_confirmation=True,
                ))

        return LLMPlanResponse(
            goal_ar="تنفيذ التحليل المؤسسي متعدد الخطوات استناداً إلى الأدوات الحتمية الموثقة",
            goal_en="Execute multi-step institutional analysis using verified deterministic tools",
            subtasks=tuple(subtasks),
            steps=tuple(steps),
        )

    def replan_task(
        self,
        *,
        task_text: str,
        language: Language,
        mode: Literal["synthetic", "official"],
        available_tools: tuple[LLMToolSpec, ...],
        working_memory: dict[str, Any],
        failure_reason: str,
        remaining_replans: int,
        trusted_classification: TrustedDatasetClassification | None = None,
        seconds: float = 5.0,
    ) -> LLMPlanResponse:
        del task_text, language, seconds, trusted_classification
        if remaining_replans <= 0:
            return LLMPlanResponse(
                goal_ar="توقف إعادة التخطيط عند الحد المسموح",
                goal_en="Replan budget exhausted",
                abstention_reason="replan_budget_exhausted",
            )
        tool_names = {t.name for t in available_tools}
        periods_out = working_memory.get("periods") or []
        available_period_keys = [p.get("period_key") for p in periods_out if isinstance(p, dict) and p.get("period_key")]

        if failure_reason in {"period_unavailable", "empty_kpi_result"}:
            if available_period_keys and "compute_critical_care_kpis" in tool_names:
                fallback_period = max(available_period_keys)
                steps = [
                    LLMPlanStepProposal(
                        step_id="replan_1_sources",
                        tool_name="discover_permitted_sources",
                        arguments={"period_key": fallback_period, "domain_code": "critical_care"},
                        title_ar=f"فحص المصادر المتاحة للفترة {fallback_period}",
                        title_en=f"Discover sources for available period {fallback_period}",
                    ),
                    LLMPlanStepProposal(
                        step_id="replan_2_kpis",
                        tool_name="compute_critical_care_kpis",
                        arguments={"period_key": fallback_period, "care_type": "all"},
                        title_ar=f"إعادة الحساب للفترة المتاحة {fallback_period}",
                        title_en=f"Recompute KPIs for available period {fallback_period}",
                        depends_on=("replan_1_sources",),
                    ),
                ]
                return LLMPlanResponse(
                    goal_ar=f"تعديل الخطة لاستخدام الفترة المتاحة {fallback_period}",
                    goal_en=f"Adapt plan to available period {fallback_period}",
                    subtasks=(f"Fallback to available period {fallback_period}",),
                    steps=tuple(steps),
                )
            return LLMPlanResponse(
                goal_ar="عدم كفاية البيانات للفترة المطلوبة",
                goal_en="Insufficient data for requested period",
                abstention_reason="insufficient_data",
            )

        if failure_reason == "open_reconciliation_conflicts":
            # Drop snapshot proposal when conflicts block sealing; surface discrepancy register.
            return LLMPlanResponse(
                goal_ar="تعليق تجميد اللقطة وإبراز تعارضات المطابقة المفتوحة",
                goal_en="Skip snapshot sealing and surface open REC-CC-01 conflicts",
                subtasks=("Surface open reconciliation conflicts instead of sealing snapshot",),
                steps=(),
            )

        return LLMPlanResponse(
            goal_ar="إنهاء الخطة بالتنفيذ الآمن المحدود",
            goal_en="Finish safely without further replanning",
            abstention_reason=failure_reason,
        )

    def synthesize_answer(
        self,
        *,
        task_text: str,
        language: Language,
        mode: Literal["synthetic", "official"],
        working_memory: dict[str, Any],
        policy_notices_ar: tuple[str, ...],
        policy_notices_en: tuple[str, ...],
        trusted_classification: TrustedDatasetClassification | None = None,
        seconds: float = 5.0,
    ) -> LLMSynthesisResponse:
        del task_text, language, seconds, trusted_classification
        kpi_data = working_memory.get("critical_care_kpis") or {}
        recon = working_memory.get("reconciliation") or {}
        policy_cmp = working_memory.get("policy_comparison") or {}
        sources = working_memory.get("sources") or {}
        snapshots = working_memory.get("snapshots") or {}
        legacy = working_memory.get("legacy_runs") or {}

        findings: list[LLMFindingDraft] = []
        claims_draft: list[dict[str, Any]] = []
        limitations_ar: list[str] = list(policy_notices_ar)
        limitations_en: list[str] = list(policy_notices_en)
        ar_parts: list[str] = []
        en_parts: list[str] = []

        if kpi_data:
            active_period = kpi_data.get("active_period") or "غير محدد"
            ref_period = kpi_data.get("reference_period_key")
            src_ids = tuple(str(x) for x in (kpi_data.get("source_version_ids") or ()))
            policy_ver = str(kpi_data.get("kpi_registry_version") or "v1.0-provisional")
            summary = kpi_data.get("summary") or {}
            icu = kpi_data.get("intensive_summary") or {}
            imcu = kpi_data.get("intermediate_summary") or {}
            comp = kpi_data.get("comparison") or {}
            ref_sum = comp.get("reference_summary") or {}
            occ = summary.get("weighted_occupancy_pct")
            icu_occ = icu.get("weighted_occupancy_pct")
            imcu_occ = imcu.get("weighted_occupancy_pct")
            mort = summary.get("mortality_rate_pct")
            alos = summary.get("alos_days")
            turnover = summary.get("bed_turnover_rate")
            act_beds = summary.get("active_beds")
            inact_beds = summary.get("inactive_beds")
            admissions = summary.get("total_admissions")

            if kpi_data.get("active_period"):
                if occ is not None:
                    ref_occ = ref_sum.get("weighted_occupancy_pct")
                    dir_occ = (
                        "increase" if (ref_occ is not None and occ > ref_occ)
                        else ("decrease" if (ref_occ is not None and occ < ref_occ) else ("unchanged" if ref_occ is not None else "none"))
                    )
                    claims_draft.append({
                        "claim_id": "CLM-NET-OCC",
                        "metric_id": "CC_OCCUPANCY_PCT",
                        "facility_code": "NETWORK",
                        "care_type": "all",
                        "period_key": active_period,
                        "value": str(occ),
                        "unit": "percent",
                        "baseline_period_key": ref_period,
                        "baseline_value": str(ref_occ) if ref_occ is not None else None,
                        "direction": dir_occ,
                        "source_evidence_ids": src_ids,
                        "policy_version": policy_ver,
                    })
                if icu_occ is not None:
                    claims_draft.append({
                        "claim_id": "CLM-ICU-OCC",
                        "metric_id": "CC_OCCUPANCY_PCT",
                        "facility_code": "NETWORK",
                        "care_type": "intensive",
                        "period_key": active_period,
                        "value": str(icu_occ),
                        "unit": "percent",
                        "source_evidence_ids": src_ids,
                        "policy_version": policy_ver,
                    })
                if imcu_occ is not None:
                    claims_draft.append({
                        "claim_id": "CLM-IMCU-OCC",
                        "metric_id": "CC_OCCUPANCY_PCT",
                        "facility_code": "NETWORK",
                        "care_type": "intermediate",
                        "period_key": active_period,
                        "value": str(imcu_occ),
                        "unit": "percent",
                        "source_evidence_ids": src_ids,
                        "policy_version": policy_ver,
                    })
                if mort is not None:
                    claims_draft.append({
                        "claim_id": "CLM-NET-MORT",
                        "metric_id": "CC_MORTALITY_RATE_PCT",
                        "facility_code": "NETWORK",
                        "care_type": "all",
                        "period_key": active_period,
                        "value": str(mort),
                        "unit": "percent",
                        "source_evidence_ids": src_ids,
                        "policy_version": policy_ver,
                    })
                if alos is not None:
                    claims_draft.append({
                        "claim_id": "CLM-NET-ALOS",
                        "metric_id": "CC_ALOS_DAYS",
                        "facility_code": "NETWORK",
                        "care_type": "all",
                        "period_key": active_period,
                        "value": str(alos),
                        "unit": "days",
                        "source_evidence_ids": src_ids,
                        "policy_version": policy_ver,
                    })
                if turnover is not None:
                    claims_draft.append({
                        "claim_id": "CLM-NET-TURN",
                        "metric_id": "CC_BED_TURNOVER",
                        "facility_code": "NETWORK",
                        "care_type": "all",
                        "period_key": active_period,
                        "value": str(turnover),
                        "unit": "patients_per_bed",
                        "source_evidence_ids": src_ids,
                        "policy_version": policy_ver,
                    })
                if act_beds is not None:
                    claims_draft.append({
                        "claim_id": "CLM-NET-BEDS",
                        "metric_id": "CC_ACTIVE_BEDS",
                        "facility_code": "NETWORK",
                        "care_type": "all",
                        "period_key": active_period,
                        "value": str(act_beds),
                        "unit": "beds",
                        "source_evidence_ids": src_ids,
                        "policy_version": policy_ver,
                    })

            def _fmt(val: Any, suffix: str = "") -> tuple[str, str]:
                if val is None:
                    return ("غير متاح", "unavailable")
                return (f"{val}{suffix}", f"{val}{suffix}")

            occ_ar, occ_en = _fmt(occ, "%")
            icu_ar, icu_en = _fmt(icu_occ, "%")
            imcu_ar, imcu_en = _fmt(imcu_occ, "%")
            mort_ar, mort_en = _fmt(mort, "%")
            alos_ar, alos_en = _fmt(alos)
            turn_ar, turn_en = _fmt(turnover)

            ar_parts.append(
                f"ملخص تحليل الرعايات للفترة {active_period} (وضع {mode}): "
                f"إجمالي الأسرة المفعلة {act_beds} وغير المفعلة {inact_beds}، "
                f"إجمالي حالات الدخول {admissions}، "
                f"نسبة الإشغال المرجّح الإجمالية {occ_ar} "
                f"(الرعاية المركزة {icu_ar} والرعاية المتوسطة {imcu_ar})، "
                f"نسبة الوفيات {mort_ar}، متوسط مدة الإقامة {alos_ar} يوماً، ومعدل دوران السرير {turn_ar}."
            )
            en_parts.append(
                f"Critical Care analysis summary for {active_period} ({mode} mode): "
                f"active beds {act_beds}, inactive beds {inact_beds}, total admissions {admissions}, "
                f"weighted occupancy {occ_en} (ICU {icu_en}, IMCU {imcu_en}), "
                f"crude mortality rate {mort_en}, ALOS {alos_en} days, and bed turnover {turn_en}."
            )

            disclaimer_ar = kpi_data.get("clinical_disclaimer_ar")
            disclaimer_en = kpi_data.get("clinical_disclaimer_en")
            if mort is not None and disclaimer_ar and disclaimer_en:
                ar_parts.append(disclaimer_ar)
                en_parts.append(disclaimer_en)

            anomalies = kpi_data.get("over_100_anomalies") or []
            if anomalies:
                for idx, item in enumerate(anomalies, start=1):
                    fac_code = item.get("facility_code") or "SYN"
                    spec = item.get("specialty_code") or ""
                    val = item.get("occupancy_pct") if item.get("occupancy_pct") is not None else item.get("weighted_occupancy_pct")
                    findings.append(LLMFindingDraft(
                        category_code="important_urgent_observation",
                        title_ar=f"تجاوز نسبة الإشغال 100% في {fac_code}",
                        title_en=f"Occupancy exceeds 100% in {fac_code}",
                        narrative_ar=f"سُجّلت نسبة إشغال {val}% في التخصص {spec} بالمنشأة {fac_code} وتستلزم مراجعة فورية للبيانات المصدرية.",
                        narrative_en=f"Recorded weighted occupancy of {val}% in {spec} at {fac_code}, preserved uncapped for source audit.",
                        kpi_code="CC_OCCUPANCY_PCT",
                        facility_code=fac_code,
                        evidence_step_id="step_5_kpis",
                    ))
                    if val is not None and kpi_data.get("active_period"):
                        claims_draft.append({
                            "claim_id": f"CLM-ANOM-{idx}",
                            "metric_id": "CC_OCCUPANCY_PCT",
                            "facility_id": item.get("facility_id"),
                            "facility_code": fac_code,
                            "care_type": item.get("care_type") or "intensive",
                            "period_key": active_period,
                            "value": str(val),
                            "unit": "percent",
                            "source_evidence_ids": src_ids,
                            "policy_version": policy_ver,
                        })

            inactive_cells = kpi_data.get("inactive_capacity_cells") or []
            if inactive_cells:
                findings.append(LLMFindingDraft(
                    category_code="important_non_urgent_observation",
                    title_ar="وحدات بسعة غير مفعلة مستبعدة من مقام الإشغال",
                    title_en="Inactive-only capacity excluded from occupancy denominator",
                    narrative_ar=f"توجد {len(inactive_cells)} خانات بسعة غير مفعلة بالكامل وتم استبعادها من مقام الإشغال دون افتراض صفر.",
                    narrative_en=f"{len(inactive_cells)} specialty cell(s) report zero active beds with inactive capacity and are excluded from occupancy denominators.",
                    kpi_code="CC_INACTIVE_BEDS",
                    evidence_step_id="step_5_kpis",
                ))

        if recon:
            open_cnt = int(recon.get("open_count") or 0)
            if open_cnt > 0:
                msg_ar = f"توجد {open_cnt} حالات تعارض غير محسومة في مسار المطابقة REC-CC-01 تمنع اعتماد اللقطة."
                msg_en = f"{open_cnt} unresolved REC-CC-01 reconciliation conflict(s) remain open and block snapshot approval."
                ar_parts.append(msg_ar)
                en_parts.append(msg_en)
                limitations_ar.append(msg_ar)
                limitations_en.append(msg_en)
                findings.append(LLMFindingDraft(
                    category_code="important_urgent_observation",
                    title_ar="تعارضات مطابقة مفتوحة في REC-CC-01",
                    title_en="Open REC-CC-01 source conflicts",
                    narrative_ar=msg_ar,
                    narrative_en=msg_en,
                    evidence_step_id="step_4_reconciliation",
                ))
            else:
                ar_parts.append("تم التحقق من حالة المطابقة REC-CC-01 ولا توجد تعارضات مفتوحة.")
                en_parts.append("REC-CC-01 reconciliation status verified with zero open conflicts.")

        if policy_cmp:
            pct_res = policy_cmp.get("percentage_change") or {}
            sig_eval = policy_cmp.get("significant_change") or {}
            if pct_res.get("pct_change") is not None:
                ar_parts.append(
                    f"نتيجة مقارنة السياسة ({sig_eval.get('policy_id')}): نسبة التغير {pct_res.get('pct_change')}%."
                )
                en_parts.append(
                    f"Policy comparison ({sig_eval.get('policy_id')}): percentage change {pct_res.get('pct_change')}%."
                )
            if pct_res.get("conflict_notice_ar"):
                limitations_ar.append(pct_res["conflict_notice_ar"])
            if pct_res.get("conflict_notice_en"):
                limitations_en.append(pct_res["conflict_notice_en"])

        if sources:
            doc_cnt = len(sources.get("documents") or [])
            ar_parts.append(f"عدد المصادر المسجلة في النطاق: {doc_cnt}.")
            en_parts.append(f"Registered permitted sources in scope: {doc_cnt}.")
            if doc_cnt == 0:
                limitations_ar.append("لا توجد مستندات مصدرية مسجلة للفترة المحددة.")
                limitations_en.append("No registered source documents found for the requested period.")

        if snapshots:
            snap_cnt = len(snapshots.get("snapshots") or [])
            obs_cnt = len(snapshots.get("observations") or [])
            ar_parts.append(f"اللقطات الحسابية المتاحة: {snap_cnt}، والملاحظات المسجلة: {obs_cnt}.")
            en_parts.append(f"Available calculation snapshots: {snap_cnt}; observations: {obs_cnt}.")

        if legacy and not kpi_data:
            runs_cnt = len(legacy.get("references") or [])
            ar_parts.append(f"تم فحص {runs_cnt} من تشغيلات السعة الاصطناعية المصرح بها.")
            en_parts.append(f"Inspected {runs_cnt} authorized synthetic capacity run(s).")

        if working_memory.get("replan_notice_ar"):
            limitations_ar.append(working_memory["replan_notice_ar"])
        if working_memory.get("replan_notice_en"):
            limitations_en.append(working_memory["replan_notice_en"])

        if not ar_parts:
            ar_parts.append("اكتمل التنفيذ التحليلي الموثق ضمن النطاق المصرح به.")
            en_parts.append("Verified analytical execution completed within authorized scope.")

        return LLMSynthesisResponse(
            narrative_ar=" ".join(ar_parts),
            narrative_en=" ".join(en_parts),
            findings_draft=tuple(findings),
            claims_draft=tuple(claims_draft),
            limitations_ar=tuple(dict.fromkeys(limitations_ar)),
            limitations_en=tuple(dict.fromkeys(limitations_en)),
        )


class ScriptedMockLLMProvider:
    """Explicit mock LLM provider for CI tests of multi-step planning, replanning, and guardrails."""

    mode: ProviderMode = "local"
    provider_name: str = "scripted_mock"
    execution_tier: ExecutionTier = "mock_provider"
    supports_tool_calling: bool = True

    def __init__(
        self,
        *,
        model: str = "mock-agent-v1",
        plan_fn: Callable[..., LLMPlanResponse] | None = None,
        replan_fn: Callable[..., LLMPlanResponse] | None = None,
        synthesize_fn: Callable[..., LLMSynthesisResponse] | None = None,
    ) -> None:
        self.model = model
        self._fallback = DeterministicAgentProvider()
        self._plan_fn = plan_fn
        self._replan_fn = replan_fn
        self._synthesize_fn = synthesize_fn
        self.calls: list[dict[str, Any]] = []

    def plan_task(self, **kwargs: Any) -> LLMPlanResponse:
        self.calls.append({"op": "plan_task", "task_text": kwargs.get("task_text")})
        if self._plan_fn is not None:
            return self._plan_fn(**kwargs)
        return self._fallback.plan_task(**kwargs)

    def replan_task(self, **kwargs: Any) -> LLMPlanResponse:
        self.calls.append({"op": "replan_task", "failure_reason": kwargs.get("failure_reason")})
        if self._replan_fn is not None:
            return self._replan_fn(**kwargs)
        return self._fallback.replan_task(**kwargs)

    def synthesize_answer(self, **kwargs: Any) -> LLMSynthesisResponse:
        self.calls.append({"op": "synthesize_answer"})
        if self._synthesize_fn is not None:
            return self._synthesize_fn(**kwargs)
        return self._fallback.synthesize_answer(**kwargs)


@dataclass(frozen=True)
class OpenAICompatibleLLMProvider:
    """Model-independent adapter for local (Ollama/vLLM) or authorized HTTPS OpenAI-compatible endpoints."""

    mode: ProviderMode
    model: str
    origin: str
    provider_name: str = "openai_compatible"
    execution_tier: ExecutionTier = "local_llm"
    supports_tool_calling: bool = True
    external_policy: ExternalProviderPolicy = field(default_factory=ExternalProviderPolicy)
    key: str | None = field(repr=False, default=None)

    @classmethod
    def configured(
        cls,
        *,
        mode: ProviderMode,
        endpoint: str,
        model: str,
        key: str | None = None,
        provider_name: str = "openai_compatible",
        external_policy: ExternalProviderPolicy | None = None,
    ) -> "OpenAICompatibleLLMProvider":
        origin = _validate_endpoint_origin(mode, endpoint, model)
        tier: ExecutionTier = "local_llm" if mode == "local" else "external_llm"
        policy = external_policy if external_policy is not None else ExternalProviderPolicy(authorized=False)
        return cls(
            mode=mode,
            model=model,
            origin=origin,
            provider_name=provider_name,
            execution_tier=tier,
            external_policy=policy,
            key=key,
        )

    def _chat_json(
        self,
        *,
        system_prompt: str,
        outbound_model: Contract,
        seconds: float,
        data_classification: str = "synthetic_demonstration",
        trusted_classification: TrustedDatasetClassification | None = None,
    ) -> str:
        serialized = outbound_model.model_dump_json()
        assert_egress_safe(
            serialized,
            mode=self.mode,
            data_classification=data_classification,
            trusted_classification=trusted_classification,
            external_policy=self.external_policy,
            origin=self.origin,
            model=self.model,
        )
        assert_egress_safe(
            system_prompt,
            mode=self.mode,
            data_classification=data_classification,
            trusted_classification=trusted_classification,
            external_policy=self.external_policy,
            origin=self.origin,
            model=self.model,
        )
        return asyncio.run(self._post_chat(system_prompt, serialized, seconds))

    async def _post_chat(self, system_prompt: str, user_content: str, seconds: float) -> str:
        headers = {"Authorization": f"Bearer {self.key}"} if self.key else {}
        base = self.origin.rstrip("/")
        if base.endswith("/v1/chat/completions"):
            chat_url = base
        elif base.endswith("/v1"):
            chat_url = base + "/chat/completions"
        else:
            chat_url = base + "/v1/chat/completions"
        base_payload: dict[str, Any] = {
            "model": self.model,
            "temperature": 0,
            "max_tokens": 1200,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_content},
            ],
        }
        payload_variants = (
            {**base_payload, "response_format": {"type": "json_object"}},
            base_payload,
        )
        content = bytearray()
        for attempt_idx, payload in enumerate(payload_variants):
            content.clear()
            try:
                async with asyncio.timeout(seconds), httpx2.AsyncClient(
                    trust_env=False, follow_redirects=False, timeout=seconds,
                ) as client:
                    async with client.stream("POST", chat_url, json=payload, headers=headers) as res:
                        if res.status_code in {400, 422} and attempt_idx == 0:
                            # Some local inference servers reject response_format={"type":"json_object"}
                            continue
                        res.raise_for_status()
                        if res.headers.get("content-encoding", "identity").lower() != "identity":
                            raise ProviderError("provider_invalid")
                        async for part in res.aiter_raw(chunk_size=2048):
                            content.extend(part)
                            if len(content) > MAX_AGENT_RESPONSE:
                                raise ProviderError("provider_invalid")
                        break
            except (httpx2.HTTPError, TimeoutError):
                raise ProviderError("provider_unavailable") from None
        try:
            raw_text = str(json.loads(content)["choices"][0]["message"]["content"])
            return _extract_json_object(raw_text)
        except (ValueError, TypeError, KeyError, IndexError):
            raise ProviderError("provider_invalid") from None

    def plan_task(
        self,
        *,
        task_text: str,
        language: Language,
        mode: Literal["synthetic", "official"],
        available_tools: tuple[LLMToolSpec, ...],
        scope_hints: dict[str, Any],
        actor_role: str,
        trusted_classification: TrustedDatasetClassification | None = None,
        seconds: float = 5.0,
    ) -> LLMPlanResponse:
        data_class = "synthetic_demonstration" if mode == "synthetic" else "institutional_aggregate_internal"
        system = (
            "You are the GOTHI Technical Office planning agent. Return strictly a single JSON object matching "
            "LLMPlanResponse with keys: goal_ar, goal_en, subtasks (list of strings), steps (list of objects with "
            "step_id, tool_name, arguments, title_ar, title_en, depends_on, requires_confirmation), "
            "abstention_reason (string|null), refusal_reason (string|null). "
            "Use ONLY tool names listed in available_tools (13 closed tools including retrieve_institutional_knowledge, "
            "inspect_cell_evidence, diagnose_discrepancies, propose_discrepancy_resolution). "
            "For analytical requests include list_authorized_facilities/list_reporting_periods, "
            "retrieve_institutional_knowledge, inspect_reconciliation_status, compute_critical_care_kpis, and "
            "diagnose_discrepancies/inspect_cell_evidence when conflicts or cell provenance are requested. "
            "Never invent numbers or propose unauthorized tools."
        )
        outbound = OutboundPlanPayload(
            task_text=sanitize_untrusted_text(task_text, max_len=2000),
            language=language,
            mode=mode,
            actor_role=actor_role,
            scope_hints=scope_hints,
            available_tools=tuple(t.model_dump() for t in available_tools),
        )
        raw = self._chat_json(
            system_prompt=system,
            outbound_model=outbound,
            seconds=seconds,
            data_classification=data_class,
            trusted_classification=trusted_classification,
        )
        try:
            return LLMPlanResponse.model_validate_json(raw)
        except ValidationError as exc:
            raise ProviderError("provider_invalid") from exc

    def replan_task(
        self,
        *,
        task_text: str,
        language: Language,
        mode: Literal["synthetic", "official"],
        available_tools: tuple[LLMToolSpec, ...],
        working_memory: dict[str, Any],
        failure_reason: str,
        remaining_replans: int,
        trusted_classification: TrustedDatasetClassification | None = None,
        seconds: float = 5.0,
    ) -> LLMPlanResponse:
        data_class = "synthetic_demonstration" if mode == "synthetic" else "institutional_aggregate_internal"
        system = (
            "Replan bounded GOTHI analysis after failure_reason. Return strictly JSON matching LLMPlanResponse."
        )
        outbound = OutboundReplanPayload(
            task_text=sanitize_untrusted_text(task_text, max_len=2000),
            language=language,
            mode=mode,
            failure_reason=failure_reason,
            remaining_replans=remaining_replans,
            working_memory_summary=sanitize_memory_for_llm(working_memory),
            available_tools=tuple(t.model_dump() for t in available_tools),
        )
        raw = self._chat_json(
            system_prompt=system,
            outbound_model=outbound,
            seconds=seconds,
            data_classification=data_class,
            trusted_classification=trusted_classification,
        )
        try:
            return LLMPlanResponse.model_validate_json(raw)
        except ValidationError as exc:
            raise ProviderError("provider_invalid") from exc

    def synthesize_answer(
        self,
        *,
        task_text: str,
        language: Language,
        mode: Literal["synthetic", "official"],
        working_memory: dict[str, Any],
        policy_notices_ar: tuple[str, ...],
        policy_notices_en: tuple[str, ...],
        trusted_classification: TrustedDatasetClassification | None = None,
        seconds: float = 5.0,
    ) -> LLMSynthesisResponse:
        data_class = "synthetic_demonstration" if mode == "synthetic" else "institutional_aggregate_internal"
        system = (
            "Synthesize an evidence-grounded Arabic and English Technical Office analyst response as strictly a JSON "
            "object matching LLMSynthesisResponse (narrative_ar, narrative_en, findings_draft, claims_draft, "
            "limitations_ar, limitations_en). Follow GOTHI DrEssam Arabic conventions: organize observations using "
            "الملاحظات الهامة والعاجلة, الملاحظات المزمنة, الملاحظات الهامة وغير العاجلة, الإيجابيات; express "
            "decreases verbally without negative percentage signs; include a clinical-context guardrail "
            "(ضابط سياق إكلينيكي) whenever crude mortality appears; separate internal discrepancies from official "
            "claims; use ONLY exact verified numbers from working_memory_summary; never invent figures or causes."
        )
        outbound = OutboundSynthesisPayload(
            task_text=sanitize_untrusted_text(task_text, max_len=2000),
            language=language,
            mode=mode,
            working_memory_summary=sanitize_memory_for_llm(working_memory),
            policy_notices_ar=policy_notices_ar,
            policy_notices_en=policy_notices_en,
        )
        raw = self._chat_json(
            system_prompt=system,
            outbound_model=outbound,
            seconds=seconds,
            data_classification=data_class,
            trusted_classification=trusted_classification,
        )
        try:
            parsed = LLMSynthesisResponse.model_validate_json(raw)
        except ValidationError as exc:
            raise ProviderError("provider_invalid") from exc
        if find_deprecated_user_facing_terms(parsed.narrative_ar + " " + parsed.narrative_en):
            # Allow verifier to flag or catch deprecated terms cleanly in runtime; keep parsed valid
            pass
        return parsed


def configured_agent_provider() -> LLMProvider:
    """Return DeterministicAgentProvider by default unless an authorized LLM adapter is explicitly enabled."""
    if os.environ.get("GOTHI_AGENT_LLM_ENABLED", "").strip() != "1":
        return DeterministicAgentProvider()
    mode = os.environ.get("GOTHI_AGENT_LLM_MODE", "local").strip().lower()
    endpoint = os.environ.get("GOTHI_AGENT_LLM_ENDPOINT", "").strip()
    model = os.environ.get("GOTHI_AGENT_LLM_MODEL", "").strip()
    key = os.environ.get("GOTHI_AGENT_LLM_API_KEY", "").strip() or None
    if mode not in {"local", "external"} or not endpoint or not model:
        return DeterministicAgentProvider()
    ext_policy = ExternalProviderPolicy(authorized=False)
    if mode == "external":
        if os.environ.get("GOTHI_AGENT_ALLOW_EXTERNAL_EGRESS", "").strip() != "1":
            return DeterministicAgentProvider()
        if os.environ.get("GOTHI_AGENT_EXTERNAL_AUTHORIZED", "").strip() != "1":
            return DeterministicAgentProvider()
        approved_eps = tuple(x.strip().rstrip("/") for x in os.environ.get("GOTHI_AGENT_EXTERNAL_ENDPOINTS", "").split(",") if x.strip())
        allowed_models = tuple(x.strip() for x in os.environ.get("GOTHI_AGENT_EXTERNAL_MODELS", "").split(",") if x.strip())
        ext_policy = ExternalProviderPolicy(
            authorized=True,
            approved_endpoints=approved_eps,
            allowed_models=allowed_models,
            require_env_opt_in=True,
        )
    try:
        return OpenAICompatibleLLMProvider.configured(
            mode=mode,  # type: ignore[arg-type]
            endpoint=endpoint,
            model=model,
            key=key,
            external_policy=ext_policy,
        )
    except ValueError:
        return DeterministicAgentProvider()

