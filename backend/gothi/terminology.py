"""Centralized GOTHI Intelligence official institutional terminology registry.

Mandatory terminology standard:
- Replaces user-facing ``السلبيات`` with ``الملاحظات`` across all newly generated
  institutional UI, reporting, Copilot, and documentation outputs.
- Preserves backward-compatible internal keys and historical alias resolution so
  legacy persisted records and historical source documents remain readable.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

Language = Literal["ar", "en"]


@dataclass(frozen=True)
class ObservationCategoryTerm:
    code: str
    legacy_codes: tuple[str, ...]
    label_ar: str
    label_en: str
    description_ar: str
    description_en: str
    status_token: Literal["critical", "warning", "information", "positive"]


OBSERVATION_CATEGORIES: tuple[ObservationCategoryTerm, ...] = (
    ObservationCategoryTerm(
        code="important_urgent_observation",
        legacy_codes=("urgent_negative", "urgent", "السلبيات هامة وعاجلة", "السلبيات هام وعاجل"),
        label_ar="الملاحظات الهامة والعاجلة",
        label_en="Important & Urgent Observations",
        description_ar="تتطلب تدخلاً فورياً ورداً عاجلاً من المنشأة ومتابعة مباشرة من المكتب الفني.",
        description_en="Requires immediate intervention, facility clarification, and direct Technical Office follow-up.",
        status_token="critical",
    ),
    ObservationCategoryTerm(
        code="chronic_observation",
        legacy_codes=("chronic_negative", "chronic", "السلبيات المزمنة", "السلبيات المزمنه"),
        label_ar="الملاحظات المزمنة",
        label_en="Chronic Observations",
        description_ar="تتكرر عبر أكثر من شهر تقريري وتتطلب خطة معالجة هيكلية ومؤشر تكرار موثّق.",
        description_en="Recurring across multiple reporting months with tracked prior occurrences and remediation owner.",
        status_token="warning",
    ),
    ObservationCategoryTerm(
        code="important_non_urgent_observation",
        legacy_codes=(
            "important_non_urgent_negative",
            "important",
            "السلبيات هامة وغير عاجلة",
            "السلبيات هام وغير عاجل",
        ),
        label_ar="الملاحظات الهامة وغير العاجلة",
        label_en="Important & Non-Urgent Observations",
        description_ar="ملاحظات تشغيلية هامة تُجدول ضمن خطط التحسين الدورية دون افتراض أسباب غير موثقة.",
        description_en="Scheduled into periodic improvement plans without fabricating unsupported root causes.",
        status_token="information",
    ),
    ObservationCategoryTerm(
        code="positive_finding",
        legacy_codes=("positive", "الإيجابيات", "الايجابيات"),
        label_ar="الإيجابيات",
        label_en="Positive Findings",
        description_ar="إنجازات تشغيلية وتحسنات موثّقة بالأدلة مقارنة بالفترات المرجعية السابقة.",
        description_en="Evidence-backed operational improvements verified against historical reference baselines.",
        status_token="positive",
    ),
)

_BY_CODE: dict[str, ObservationCategoryTerm] = {}
for _term in OBSERVATION_CATEGORIES:
    _BY_CODE[_term.code] = _term
    for _alias in _term.legacy_codes:
        _BY_CODE[_alias] = _term

INSTITUTIONAL_IDENTITY = {
    "product_name": "GOTHI Intelligence",
    "organization_ar": "الهيئة العامة للمستشفيات والمعاهد التعليمية",
    "organization_en": "General Organization for Teaching Hospitals and Institutes",
    "office_ar": "المكتب الفني — فريق تحليل البيانات",
    "office_en": "Technical Office — Data Analysis Team",
    "executive_observations_ar": "الملاحظات التنفيذية",
    "executive_observations_en": "Executive Observations",
}

# Deprecated user-facing terms prohibited in newly generated institutional UI & report outputs
DEPRECATED_USER_FACING_TERMS: tuple[str, ...] = (
    "السلبيات",
    "سلبيات",
    "Negative Findings",
    "Urgent Negatives",
    "Chronic Negatives",
    "Non-Urgent Negatives",
)


def resolve_observation_category(code_or_legacy: str) -> ObservationCategoryTerm:
    """Resolve either a canonical code or a historical/legacy alias to the official display term."""
    key = code_or_legacy.strip()
    if key in _BY_CODE:
        return _BY_CODE[key]
    raise KeyError(f"Unknown observation category: {code_or_legacy!r}")


def category_label(code_or_legacy: str, language: Language = "ar") -> str:
    """Return the official approved Arabic or English category label."""
    term = resolve_observation_category(code_or_legacy)
    return term.label_en if language == "en" else term.label_ar


def find_deprecated_user_facing_terms(text: str) -> list[str]:
    """Return any deprecated institutional display terms detected in user-facing text."""
    lowered = text.lower()
    found: list[str] = []
    for term in DEPRECATED_USER_FACING_TERMS:
        if term.lower() in lowered:
            found.append(term)
    return found
