"""Immutable, authorized projection shared by Studio exporters."""
from datetime import date
from hashlib import sha256
from typing import Literal
from uuid import UUID

from pydantic import Field

from .agent_scope import active_actor, facilities
from .command_api import project, unavailable
from .contracts import Contract, Unit
from .facility_registry import REGISTRY
from .reporting import Snapshot

Language = Literal["ar", "en"]
Metric = Literal["available", "occupied", "occupancy", "completeness"]
Section = Literal[
    "performance", "geography", "facilities", "trend", "quality",
    "approvals", "evidence", "dictionary", "comparison", "source",
]
Format = Literal["xlsx", "pdf", "pptx", "svg", "png"]

TITLES_AR = {
    "daily": "الموجز التنفيذي اليومي", "weekly": "تقرير الأداء الأسبوعي",
    "monthly": "تقرير الأداء الشهري", "quarterly": "مراجعة الأداء ربع السنوية",
    "annual": "التقرير المؤسسي السنوي", "capacity": "السعة والإشغال",
    "comparison": "مقارنة أداء المنشآت", "quality": "جودة البيانات",
    "approvals": "نشاط المراجعة والاعتماد", "custom": "تقرير تنفيذي مخصص",
}
TITLES_EN = {
    "daily": "Daily Executive Brief", "weekly": "Weekly Performance Report",
    "monthly": "Monthly Performance Report", "quarterly": "Quarterly Performance Review",
    "annual": "Annual Institutional Report", "capacity": "Capacity & Occupancy Report",
    "comparison": "Facility Performance Comparison", "quality": "Data Quality Report",
    "approvals": "Review & Approval Activity", "custom": "Custom Executive Report",
}
TITLES = TITLES_AR

LABELS_AR = {
    "available": "أيام الأسرة المتاحة", "occupied": "أيام الأسرة المشغولة",
    "occupancy": "الإشغال المرجّح %", "completeness": "اكتمال البيانات %",
}
LABELS_EN = {
    "available": "Available Bed-Days", "occupied": "Occupied Bed-Days",
    "occupancy": "Weighted Occupancy %", "completeness": "Data Completeness %",
}
LABELS = LABELS_AR

SOURCE_NOTES = {
    "ar": "بيانات اصطناعية · مستخرج إداري من إصدار معتمد للعرض المحلي",
    "en": "Synthetic demonstration data · Executive derivative from an approved local report version",
}


def metric_labels(language: Language) -> dict[str, str]:
    return LABELS_EN if language == "en" else LABELS_AR


class StudioSpec(Contract):
    report_id: UUID
    version: int = Field(ge=1, le=1000000)
    template: Literal[
        "daily", "weekly", "monthly", "quarterly", "annual",
        "capacity", "comparison", "quality", "approvals", "custom",
    ] = "daily"
    start: date | None = None
    end: date | None = None
    facility: Unit | None = None
    metrics: tuple[Metric, ...] = Field(default=tuple(LABELS), min_length=1, max_length=4)
    sections: tuple[Section, ...] = Field(
        default=("facilities", "trend", "quality", "approvals", "evidence", "dictionary", "comparison", "source"),
        max_length=10,
    )
    chart: Literal["bar", "line", "none"] = "bar"
    format: Format = "xlsx"
    language: Language = "ar"
    landscape: bool = False
    wide: bool = True


class StudioTable(Contract):
    key: str
    title: str
    headers: list[str]
    rows: list[list[str | int | float | None]]


class StudioFinding(Contract):
    severity: Literal["info", "warning"]
    title: str
    detail: str


class StudioSnapshot(Contract):
    schema_version: Literal["1.0"] = "1.0"
    data_classification: Literal["synthetic_demonstration"] = "synthetic_demonstration"
    spec: StudioSpec
    title: str
    start: date
    end: date
    units: list[str]
    kpis: dict[str, int | float | None]
    tables: list[StudioTable]
    findings: list[StudioFinding] = Field(default_factory=list)
    evidence_sha256: str
    author: str
    reviewer: str
    approved_at: str
    generated_at: str
    source_note: str = SOURCE_NOTES["ar"]


def values(metrics):
    if metrics is None:
        return dict.fromkeys(LABELS)
    m = metrics.period
    return dict(
        available=m.bed_days, occupied=m.occupied_bed_days,
        occupancy=m.occupancy_pct, completeness=metrics.completeness_pct,
    )


def capture(db, actor_id, spec: StudioSpec, generated_at: str) -> StudioSnapshot:
    user = active_actor(db, actor_id)
    selection = [spec.facility] if spec.facility else None
    view = project(db, user, facilities(db, user), None, spec.report_id, spec.version, selection, spec.start, spec.end)
    record = db.execute(
        "SELECT snapshot,author_id FROM report_versions WHERE report_id=? AND version=?",
        (str(spec.report_id), spec.version),
    ).fetchone()
    frozen = Snapshot.model_validate_json(record[0])
    decisions = db.execute(
        "SELECT status,actor,at FROM review_decisions WHERE report_id=? AND version=? ORDER BY id",
        (str(spec.report_id), spec.version),
    ).fetchall()
    approval = next((d for d in reversed(decisions) if d[0] == "APPROVED"), None)
    if not approval:
        raise unavailable()

    lang = spec.language
    en = lang == "en"
    labels = metric_labels(lang)
    titles = TITLES_EN if en else TITLES_AR
    registry_map = {f.id: f for f in REGISTRY}

    start, end = view["source"]["start"], view["source"]["end"]
    units = [f["id"] for f in view["facilities"]]
    tables: list[StudioTable] = []

    def add(key, title, headers, rows):
        if key in spec.sections:
            tables.append(StudioTable(key=key, title=title, headers=headers, rows=list(rows)))

    metrics = list(dict.fromkeys(spec.metrics))
    perf = view.get("performance") or {}

    add(
        "performance",
        "Facility Performance Scorecard" if en else "بطاقة أداء المنشآت",
        ["Facility", "Rank", "Occupancy %", "Completeness %", "Free Bed-Days", "Peak %", "Trough %", "Volatility (pp)"]
        if en else ["المنشأة", "الترتيب", "الإشغال %", "الاكتمال %", "أيام متبقية", "الذروة %", "الأدنى %", "التذبذب (نقطة)"],
        (
            [
                c["id"], c["rank"], c["occupancy_pct"], c["completeness_pct"],
                c["free_bed_days"], c["peak_occupancy_pct"], c["trough_occupancy_pct"], c["volatility_pp"],
            ]
            for c in perf.get("scorecards", ())
        ),
    )

    add(
        "geography",
        "Geographic Overview" if en else "التوزيع الجغرافي",
        ["Facility", "Name", "Region", "Weighted Occupancy %"]
        if en else ["المنشأة", "الاسم", "المنطقة", "الإشغال المرجّح %"],
        (
            [
                g["id"],
                (registry_map[g["id"]].name_en if en else registry_map[g["id"]].name_ar) if g["id"] in registry_map else g["id"],
                registry_map[g["id"]].region if g["id"] in registry_map else None,
                values(g["metrics"])["occupancy"],
            ]
            for g in view["facilities"]
        ),
    )

    for key, title, dimension, groups, identifier in (
        ("facilities", "Facility Comparison" if en else "مقارنة المنشآت", "Facility" if en else "المنشأة", view["facilities"], "id"),
        ("trend", "Daily Analysis" if en else "التحليل اليومي", "Day" if en else "اليوم", view["trend"], "day"),
    ):
        add(
            key, title, [dimension] + [labels[k] for k in metrics],
            ([str(g[identifier])] + [values(g["metrics"])[k] for k in metrics] for g in groups),
        )

    add(
        "quality",
        "Data Quality" if en else "جودة البيانات",
        ["Date or Line", "Facility", "Status"] if en else ["التاريخ أو السطر", "المنشأة", "الحالة"],
        [[g.day.isoformat(), g.unit, g.status] for g in view["gaps"]]
        + [[i.line, None, i.code] for i in view["issues"]]
        + ([] if view["issues_available"] else [[
            None, None,
            "File-level validation notes are unavailable for sub-scopes" if en else "ملاحظات الملف غير متاحة للنطاق الجزئي",
        ]]),
    )
    add(
        "approvals",
        "Approval History" if en else "سجل الاعتماد",
        ["Status", "Account", "Timestamp"] if en else ["الحالة", "الحساب", "التوقيت"],
        decisions,
    )
    add(
        "evidence",
        "Evidence" if en else "الأدلة",
        ["Source Line"] if en else ["سطر المصدر"],
        ([v] for v in view["source_lines"]),
    )
    add(
        "dictionary",
        "KPI Dictionary" if en else "قاموس المؤشرات",
        ["Indicator", "Definition", "Version"] if en else ["المؤشر", "التعريف", "الإصدار"],
        ([d.label_en if en else d.label_ar, d.description, d.version] for d in frozen.definitions),
    )
    prior = view["briefing"].get("previous")
    add(
        "comparison",
        "Period Comparison" if en else "الفترة المقارنة",
        ["Prior Start", "Prior End", "Occupancy Change (pp)"] if en else ["بداية المقارنة", "نهاية المقارنة", "تغير الإشغال بالنقاط المئوية"],
        [[str(prior["start"]), str(prior["end"]), prior["points"]]] if prior else [],
    )
    add(
        "source",
        "Authorized Source Data" if en else "ملاحظات المصدر",
        ["Line", "Facility", "Day", "Beds", "Occupied"] if en else ["السطر", "المنشأة", "اليوم", "الأسرة", "المشغول"],
        (
            [r.line, r.unit, r.day.isoformat(), r.beds, r.occupied]
            for r in frozen.observations or ()
            if r.unit in units and start <= r.day <= end
        ),
    )

    studio_findings = [
        StudioFinding(
            severity=item["severity"],
            title=item["title_en"] if en else item["title_ar"],
            detail=item["detail_en"] if en else item["detail_ar"],
        )
        for item in perf.get("findings", ())
    ]

    return StudioSnapshot(
        spec=spec,
        title=titles[spec.template],
        start=start,
        end=end,
        units=units,
        kpis={k: values(view["metrics"])[k] for k in metrics},
        tables=tables,
        findings=studio_findings,
        evidence_sha256=sha256(record[0].encode()).hexdigest(),
        author=record[1],
        reviewer=approval[1],
        approved_at=approval[2],
        generated_at=generated_at,
        source_note=SOURCE_NOTES[lang],
    )
