"""Versioned institutional policy engine, Decimal arithmetic, and C01-C24 conflict registry.

Design guarantees:
- Uses Python Decimal and ROUND_HALF_UP for policy-governed financial/KPI rounding (C19).
- Preserves unrounded authoritative values alongside rounded outputs.
- Explicitly represents whether the baseline is rounded before percentage-change
  computation rather than silently resolving methodological conflicts (C19).
- Keeps unresolved institutional policy entries (C01-C23) explicitly non-active for
  official claims while enabling synthetic architecture verification.
- Preserves ADR-028 official terminology (C24) as the active standard.
- Contains zero restricted Knowledge Pack text or confidential institutional rules.
"""

from __future__ import annotations

import json
from collections.abc import Iterable
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from typing import Any, Literal

from pydantic import Field

from .contracts import Contract
from .terminology import OBSERVATION_CATEGORIES

ComparisonOperator = Literal[">=", ">", "<=", "<"]
ExecutionMode = Literal["synthetic", "official"]
PolicyStatus = Literal["candidate", "provisional_synthetic", "approved", "deprecated"]
ComparisonPurpose = Literal["routine_significant_change", "achievement_classification"]


class PolicyConflictEntry(Contract):
    code: str
    domain: str
    status: Literal["unresolved", "provisional_synthetic", "candidate", "approved"]
    blocks_official_claims: bool
    summary_en: str
    summary_ar: str


# Sanitized C01-C24 structural conflict registry (architecture contracts only; no restricted policy text).
CONFLICT_REGISTRY: tuple[PolicyConflictEntry, ...] = (
    PolicyConflictEntry(
        code="C01", domain="significant_change", status="provisional_synthetic", blocks_official_claims=True,
        summary_en="Significant change threshold and operator require domain-owner ratification (>=25% synthetic only).",
        summary_ar="عتبة التغير الجوهري ومعامل المقارنة بانتظار الاعتماد المؤسسي (٢٥٪ للاختبار الاصطناعي فقط).",
    ),
    PolicyConflictEntry(
        code="C02", domain="baseline_comparison", status="candidate", blocks_official_claims=True,
        summary_en="Comparison baseline policy is effective-date versioned; H1 2026 baseline remains a non-active candidate.",
        summary_ar="سياسة خط الأساس مؤرخة بنطاق السريان؛ ومقارنة النصف الأول ٢٠٢٦ مقترح مرشح غير مفعّل رسمياً.",
    ),
    PolicyConflictEntry(
        code="C03", domain="kpi_definition", status="unresolved", blocks_official_claims=True,
        summary_en="Formal sign-off of provisional Critical Care KPI formulas remains pending domain-owner approval.",
        summary_ar="الاعتماد النهائي لتعريفات مؤشرات الرعايات التجريبية بانتظار موافقة المالك.",
    ),
    PolicyConflictEntry(
        code="C04", domain="occupancy_anomaly", status="unresolved", blocks_official_claims=True,
        summary_en="Institutional disposition for >100% occupancy observations requires formal audit rule confirmation.",
        summary_ar="معالجة قراءات الإشغال التي تتجاوز ١٠٠٪ تتطلب تأكيداً مؤسسياً لقاعدة التدقيق.",
    ),
    PolicyConflictEntry(
        code="C05", domain="capacity_denominator", status="unresolved", blocks_official_claims=True,
        summary_en="Inactive vs temporarily suspended bed classification rules require domain-owner confirmation.",
        summary_ar="قواعد تصنيف الأسرة غير المفعلة مقابل المتوقفة مؤقتاً تتطلب تأكيداً مؤسسياً.",
    ),
    PolicyConflictEntry(
        code="C06", domain="mortality_governance", status="unresolved", blocks_official_claims=True,
        summary_en="Clinical case-mix and risk-adjustment boundaries for mortality reporting require clinical governance approval.",
        summary_ar="ضوابط السياق الإكلينيكي وتعديل المخاطر لمعدلات الوفيات تتطلب اعتماد الحوكمة الطبية.",
    ),
    PolicyConflictEntry(
        code="C07", domain="source_authority", status="unresolved", blocks_official_claims=True,
        summary_en="Cross-source authority outside Critical Care (REC-CC-01) remains manual_only pending confirmation.",
        summary_ar="أولوية المصادر خارج نطاق الرعايات تبقى للمراجعة اليدوية لحين الاعتماد.",
    ),
    PolicyConflictEntry(
        code="C08", domain="facility_hierarchy", status="unresolved", blocks_official_claims=True,
        summary_en="Combined reporting-group rollups vs individual branch reporting rules require institutional ratification.",
        summary_ar="قواعد دمج المجموعات التقريرية مقابل الفروع المنفصلة بانتظار الاعتماد.",
    ),
    PolicyConflictEntry(
        code="C09", domain="specialty_taxonomy", status="unresolved", blocks_official_claims=True,
        summary_en="Cross-workbook specialty normalization mappings require formal medical coding sign-off.",
        summary_ar="توحيد تصنيفات التخصصات عبر الدفاتر يتطلب اعتماد الترميز الطبي.",
    ),
    PolicyConflictEntry(
        code="C10", domain="missing_data_threshold", status="unresolved", blocks_official_claims=True,
        summary_en="Minimum completeness gate for official publication requires owner threshold approval.",
        summary_ar="الحد الأدنى لاكتمال البيانات للنشر الرسمي يتطلب اعتماد المالك.",
    ),
    PolicyConflictEntry(
        code="C11", domain="duplicate_resolution", status="unresolved", blocks_official_claims=True,
        summary_en="Institutional escalation rule for duplicate facility/period submissions requires formal confirmation.",
        summary_ar="قواعد تصعيد السجلات المكررة عبر الدفاتر تتطلب تأكيداً رسمياً.",
    ),
    PolicyConflictEntry(
        code="C12", domain="clarification_sla", status="unresolved", blocks_official_claims=True,
        summary_en="Facility clarification turnaround SLA and escalation timers require operational sign-off.",
        summary_ar="مدد الرد على الاستفسارات والتصعيد التشغيلي بانتظار الاعتماد.",
    ),
    PolicyConflictEntry(
        code="C13", domain="report_presentation", status="provisional_synthetic", blocks_official_claims=True,
        summary_en="Official Word/PDF templates require black-only profile confirmation while analyst views retain White & Gold.",
        summary_ar="قوالب التقارير الرسمية بالأبيض والأسود تتطلب تأكيداً بينما تحتفظ واجهة المحلل بهوية الأبيض والذهبي.",
    ),
    PolicyConflictEntry(
        code="C14", domain="chronic_recurrence", status="unresolved", blocks_official_claims=True,
        summary_en="Exact recurrence window defining chronic observations requires institutional rule ratification.",
        summary_ar="نافذة التكرار المحددة لتصنيف الملاحظات المزمنة تتطلب اعتماداً مؤسسياً.",
    ),
    PolicyConflictEntry(
        code="C15", domain="urgency_escalation", status="unresolved", blocks_official_claims=True,
        summary_en="Criteria separating important-urgent from important-non-urgent observations require owner approval.",
        summary_ar="معايير الفصل بين الملاحظات الهامة والعاجلة وغير العاجلة بانتظار الاعتماد.",
    ),
    PolicyConflictEntry(
        code="C16", domain="positive_benchmark", status="unresolved", blocks_official_claims=True,
        summary_en="Qualification criteria for verified positive findings require domain-owner sign-off.",
        summary_ar="معايير توثيق الإيجابيات التشغيلية تتطلب اعتماد المالك.",
    ),
    PolicyConflictEntry(
        code="C17", domain="medical_activity_domain", status="unresolved", blocks_official_claims=True,
        summary_en="Medical activity workbook KPI definitions and denominators remain outside verified Phase 1 scope.",
        summary_ar="مؤشرات الأنشطة الطبية ومقاماتها لم تُعتمد بعد ضمن النطاق المؤسسي.",
    ),
    PolicyConflictEntry(
        code="C18", domain="waiting_lists_domain", status="unresolved", blocks_official_claims=True,
        summary_en="Waiting list aging buckets and prioritization rules require domain-owner ratification.",
        summary_ar="فئات تقادم قوائم الانتظار وأولوياتها بانتظار الاعتماد.",
    ),
    PolicyConflictEntry(
        code="C19", domain="rounding", status="provisional_synthetic", blocks_official_claims=True,
        summary_en="Decimal ROUND_HALF_UP supported; rounding baseline prior to percentage change remains unresolved.",
        summary_ar="يدعم التقريب العشري ROUND_HALF_UP مع بقاء تقريب خط الأساس قبل حساب نسبة التغير غير محسوم.",
    ),
    PolicyConflictEntry(
        code="C20", domain="equipment_faults_domain", status="unresolved", blocks_official_claims=True,
        summary_en="Equipment downtime and maintenance KPI rules remain provisional pending technical review.",
        summary_ar="قواعد مؤشرات أعطال وصيانة الأجهزة الطبية بانتظار المراجعة الفنية.",
    ),
    PolicyConflictEntry(
        code="C21", domain="financial_coverage", status="unresolved", blocks_official_claims=True,
        summary_en="Financial coverage bucket reconciliation rules require billing/statistical owner validation.",
        summary_ar="قواعد مطابقة أوعية التغطية المالية تتطلب اعتماد الجهة المختصة.",
    ),
    PolicyConflictEntry(
        code="C22", domain="approval_delegation", status="unresolved", blocks_official_claims=True,
        summary_en="Delegated executive sign-off and exception overrides require formal governance matrix approval.",
        summary_ar="تفويض الاعتماد والاستثناءات يتطلب اعتماد مصفوفة الحوكمة.",
    ),
    PolicyConflictEntry(
        code="C23", domain="retention_archive", status="unresolved", blocks_official_claims=True,
        summary_en="Official institutional retention, archival, and audit-export durations remain unratified.",
        summary_ar="مدد الحفظ والأرشفة الرسمية وتصدير التدقيق بانتظار الاعتماد.",
    ),
    PolicyConflictEntry(
        code="C24", domain="terminology", status="approved", blocks_official_claims=False,
        summary_en="ADR-028 official four-category observation terminology is owner-approved; legacy profiles require explicit opt-in.",
        summary_ar="تصنيف الملاحظات الرسمي المعتمد وفق ADR-028 سارٍ، وتتوفر القوالب التاريخية عند التفعيل الصريح فقط.",
    ),
)

_CONFLICT_MAP: dict[str, PolicyConflictEntry] = {entry.code: entry for entry in CONFLICT_REGISTRY}


def to_decimal(value: Decimal | int | float | str) -> Decimal:
    """Convert numeric inputs cleanly to Decimal without binary float drift."""
    if isinstance(value, Decimal):
        return value
    try:
        return Decimal(str(value).strip())
    except (InvalidOperation, ValueError) as exc:
        raise ValueError(f"Invalid decimal value: {value!r}") from exc


def round_half_up(value: Decimal | int | float | str, decimals: int = 2) -> Decimal:
    """Round using Decimal ROUND_HALF_UP while preserving caller control over precision."""
    dec = to_decimal(value)
    quant = Decimal("1") if decimals <= 0 else Decimal("1." + ("0" * decimals))
    return dec.quantize(quant, rounding=ROUND_HALF_UP)


class PercentageChangeResult(Contract):
    current_unrounded: str
    baseline_unrounded: str
    delta_unrounded: str
    baseline_rounded: str
    pct_change: str | None
    pct_change_from_unrounded_baseline: str | None
    pct_change_from_rounded_baseline: str | None
    round_baseline_before_pct_change: bool | None
    zero_denominator: bool
    rounding_conflict_unresolved: bool
    values_diverge: bool
    conflict_code: str = "C19"
    conflict_notice_ar: str | None = None
    conflict_notice_en: str | None = None


def compute_pct_change(
    current: Decimal | int | float | str,
    baseline: Decimal | int | float | str,
    *,
    decimals: int = 2,
    round_baseline_before_pct_change: bool | None = None,
) -> PercentageChangeResult:
    """Compute percentage change with explicit C19 unrounded vs rounded baseline handling."""
    cur = to_decimal(current)
    base = to_decimal(baseline)
    base_rounded = round_half_up(base, decimals)
    delta = cur - base

    if base == 0 or (round_baseline_before_pct_change is True and base_rounded == 0):
        return PercentageChangeResult(
            current_unrounded=str(cur),
            baseline_unrounded=str(base),
            delta_unrounded=str(delta),
            baseline_rounded=str(base_rounded),
            pct_change=None,
            pct_change_from_unrounded_baseline=None,
            pct_change_from_rounded_baseline=None,
            round_baseline_before_pct_change=round_baseline_before_pct_change,
            zero_denominator=True,
            rounding_conflict_unresolved=round_baseline_before_pct_change is None,
            values_diverge=False,
            conflict_notice_ar="المقام المرجعي يساوي صفراً؛ نسبة التغير غير معرّفة.",
            conflict_notice_en="Baseline denominator is zero; percentage change is undefined.",
        )

    pct_unrounded_base = round_half_up(((cur - base) / base) * Decimal("100"), decimals)
    pct_rounded_base = (
        round_half_up(((cur - base_rounded) / base_rounded) * Decimal("100"), decimals)
        if base_rounded != 0
        else None
    )
    diverges = pct_rounded_base is not None and pct_unrounded_base != pct_rounded_base

    if round_baseline_before_pct_change is True:
        selected = pct_rounded_base
        unresolved = False
        notice_ar = "حُسبت نسبة التغير باستخدام خط الأساس المقرّب وفق الإعداد المحدد (C19)."
        notice_en = "Percentage change computed using pre-rounded baseline per explicit configuration (C19)."
    elif round_baseline_before_pct_change is False:
        selected = pct_unrounded_base
        unresolved = False
        notice_ar = "حُسبت نسبة التغير باستخدام خط الأساس غير المقرّب مع حفظ القيم الأصلية (C19)."
        notice_en = "Percentage change computed from unrounded baseline while preserving exact inputs (C19)."
    else:
        selected = pct_unrounded_base
        unresolved = True
        notice_ar = (
            "تعارض C19 غير محسوم: لم يُحسم ما إذا كان يجب تقريب خط الأساس قبل حساب نسبة التغير؛ "
            "لذا تُعرض القيمتان غير المقرّبة والمقرّبة صراحةً."
        )
        notice_en = (
            "Unresolved C19 policy conflict: whether to round the baseline before computing percentage change "
            "is unratified; both unrounded-baseline and rounded-baseline results are surfaced explicitly."
        )

    return PercentageChangeResult(
        current_unrounded=str(cur),
        baseline_unrounded=str(base),
        delta_unrounded=str(delta),
        baseline_rounded=str(base_rounded),
        pct_change=str(selected) if selected is not None else None,
        pct_change_from_unrounded_baseline=str(pct_unrounded_base),
        pct_change_from_rounded_baseline=str(pct_rounded_base) if pct_rounded_base is not None else None,
        round_baseline_before_pct_change=round_baseline_before_pct_change,
        zero_denominator=False,
        rounding_conflict_unresolved=unresolved,
        values_diverge=diverges,
        conflict_notice_ar=notice_ar,
        conflict_notice_en=notice_en,
    )


class SignificantChangeEvaluation(Contract):
    policy_id: str
    policy_version: str
    policy_status: PolicyStatus
    official_active: bool
    threshold_pct: str
    operator: ComparisonOperator
    abs_pct_change: str | None
    meets_threshold: bool | None
    small_count_pending_policy: bool = False
    large_change_review_required: bool = False
    conflict_code: str = "C01"
    note_ar: str
    note_en: str


def evaluate_significant_change(
    pct_change: Decimal | int | float | str | None,
    *,
    threshold_pct: Decimal | int | float | str = Decimal("25"),
    operator: ComparisonOperator = ">=",
    baseline_value: Decimal | int | float | str | None = None,
    policy_id: str = "POL-C01-SIG-CHANGE",
    policy_version: str = "v1.0-synthetic",
    policy_status: PolicyStatus = "provisional_synthetic",
    official_active: bool = False,
) -> SignificantChangeEvaluation:
    """Evaluate C01 configurable significant-change threshold without activating provisional rules officially."""
    thresh = to_decimal(threshold_pct)
    small_count = baseline_value is not None and abs(to_decimal(baseline_value)) < Decimal("10")
    if pct_change is None:
        return SignificantChangeEvaluation(
            policy_id=policy_id,
            policy_version=policy_version,
            policy_status=policy_status,
            official_active=official_active,
            threshold_pct=str(thresh),
            operator=operator,
            abs_pct_change=None,
            meets_threshold=None,
            small_count_pending_policy=small_count,
            large_change_review_required=False,
            note_ar="نسبة التغير غير متاحة لتقييم عتبة التغير الجوهري (C01).",
            note_en="Percentage change unavailable for C01 significant-change evaluation.",
        )
    magnitude = abs(to_decimal(pct_change))
    large_change = magnitude >= Decimal("100")
    ops = {
        ">=": magnitude >= thresh,
        ">": magnitude > thresh,
        "<=": magnitude <= thresh,
        "<": magnitude < thresh,
    }
    matched = ops[operator]
    return SignificantChangeEvaluation(
        policy_id=policy_id,
        policy_version=policy_version,
        policy_status=policy_status,
        official_active=official_active,
        threshold_pct=str(thresh),
        operator=operator,
        abs_pct_change=str(magnitude),
        meets_threshold=matched,
        small_count_pending_policy=small_count,
        large_change_review_required=large_change,
        note_ar=(
            f"التغير المطلق ({magnitude}%) {'يحقق' if matched else 'لا يحقق'} عتبة الاختبار الاصطناعي "
            f"({operator} {thresh}%) وفق {policy_id} (غير مفعّل رسمياً)."
        ),
        note_en=(
            f"Absolute change ({magnitude}%) {'meets' if matched else 'does not meet'} provisional synthetic "
            f"threshold ({operator} {thresh}%) under {policy_id} (official_active={official_active})."
        ),
    )


class PolicyVersionRecord(Contract):
    policy_id: str
    version: str
    conflict_code: str
    policy_type: str
    effective_from: str
    effective_to: str | None = None
    status: PolicyStatus
    config: dict[str, Any] = Field(default_factory=dict)
    approved_by: str | None = None
    approved_at: str | None = None


def list_policy_versions(db: Any, *, conflict_code: str | None = None) -> tuple[PolicyVersionRecord, ...]:
    if conflict_code:
        rows = db.execute(
            """SELECT policy_id, version, conflict_code, policy_type, effective_from, effective_to,
                      status, config_json, approved_by, approved_at
               FROM institutional_policy_versions
               WHERE conflict_code = ?
               ORDER BY conflict_code, effective_from DESC, policy_id""",
            (conflict_code,),
        ).fetchall()
    else:
        rows = db.execute(
            """SELECT policy_id, version, conflict_code, policy_type, effective_from, effective_to,
                      status, config_json, approved_by, approved_at
               FROM institutional_policy_versions
               ORDER BY conflict_code, effective_from DESC, policy_id"""
        ).fetchall()
    return tuple(
        PolicyVersionRecord(
            policy_id=r[0],
            version=r[1],
            conflict_code=r[2],
            policy_type=r[3],
            effective_from=r[4],
            effective_to=r[5],
            status=r[6],
            config=json.loads(r[7]),
            approved_by=r[8],
            approved_at=r[9],
        )
        for r in rows
    )


def resolve_comparison_policies(
    db: Any,
    *,
    effective_date: str,
    purpose: ComparisonPurpose | None = None,
) -> tuple[PolicyVersionRecord, ...]:
    """Resolve effective-date-aware C02 baseline policies without hardcoding H1 2026."""
    policies = list_policy_versions(db, conflict_code="C02")
    matched: list[PolicyVersionRecord] = []
    for item in policies:
        if item.effective_from > effective_date:
            continue
        if item.effective_to is not None and item.effective_to < effective_date:
            continue
        if purpose is not None and item.config.get("purpose") != purpose:
            continue
        matched.append(item)
    return tuple(matched)


class PresentationProfile(Contract):
    profile_id: Literal["analyst_white_gold", "official_black_only"]
    palette: dict[str, str]
    terminology_standard: Literal["adr_028", "legacy_opt_in"]
    official_active: bool
    categories: tuple[dict[str, str], ...]


def resolve_presentation_profile(
    *,
    profile_id: Literal["analyst_white_gold", "official_black_only"] = "analyst_white_gold",
    terminology_profile: Literal["adr_028", "legacy_opt_in"] = "adr_028",
    legacy_profile_approved: bool = False,
) -> PresentationProfile:
    """Resolve C13 presentation and C24 terminology profiles explicitly."""
    if terminology_profile == "legacy_opt_in" and not legacy_profile_approved:
        raise ValueError("Legacy terminology profiles require explicit approved template opt-in (C24).")
    if profile_id == "official_black_only":
        palette = {"background": "#FFFFFF", "ink": "#000000", "border": "#000000", "accent": "#000000"}
    else:
        palette = {"background": "#FAF9F6", "ink": "#25282D", "border": "#E9E5DC", "accent": "#B89A50"}
    categories = tuple(
        {
            "code": cat.code,
            "label_ar": cat.legacy_codes[2] if (terminology_profile == "legacy_opt_in" and len(cat.legacy_codes) > 2) else cat.label_ar,
            "label_en": cat.label_en,
        }
        for cat in OBSERVATION_CATEGORIES
    )
    return PresentationProfile(
        profile_id=profile_id,
        palette=palette,
        terminology_standard=terminology_profile,
        official_active=(terminology_profile == "adr_028" and profile_id == "analyst_white_gold"),
        categories=categories,
    )


class PolicyGateResult(Contract):
    mode: ExecutionMode
    allowed: bool
    abstain_reason: str | None = None
    blocking_conflicts: tuple[str, ...] = ()
    unresolved_conflicts: tuple[str, ...] = ()
    provisional_notices_ar: tuple[str, ...] = ()
    provisional_notices_en: tuple[str, ...] = ()


def evaluate_policy_gate(
    conflict_codes: Iterable[str],
    *,
    mode: ExecutionMode = "synthetic",
    db: Any = None,
) -> PolicyGateResult:
    """Enforce C01-C24 policy abstention for official claims while allowing synthetic evaluation."""
    codes = tuple(dict.fromkeys(code.strip().upper() for code in conflict_codes if code and code.strip()))
    approved_codes: set[str] = {"C24"}  # ADR-028 owner-approved
    if db is not None:
        for rec in list_policy_versions(db):
            if rec.status == "approved":
                approved_codes.add(rec.conflict_code)

    unresolved: list[str] = []
    blocking: list[str] = []
    notices_ar: list[str] = []
    notices_en: list[str] = []

    for code in codes:
        entry = _CONFLICT_MAP.get(code)
        if entry is None:
            unresolved.append(code)
            if mode == "official":
                blocking.append(code)
            continue
        if code not in approved_codes:
            unresolved.append(code)
            notices_ar.append(f"[{code}] {entry.summary_ar}")
            notices_en.append(f"[{code}] {entry.summary_en}")
            if mode == "official" and entry.blocks_official_claims:
                blocking.append(code)

    if mode == "official" and blocking:
        return PolicyGateResult(
            mode=mode,
            allowed=False,
            abstain_reason="unresolved_institutional_policy",
            blocking_conflicts=tuple(blocking),
            unresolved_conflicts=tuple(unresolved),
            provisional_notices_ar=tuple(notices_ar),
            provisional_notices_en=tuple(notices_en),
        )

    return PolicyGateResult(
        mode=mode,
        allowed=True,
        abstain_reason=None,
        blocking_conflicts=(),
        unresolved_conflicts=tuple(unresolved),
        provisional_notices_ar=tuple(notices_ar),
        provisional_notices_en=tuple(notices_en),
    )
