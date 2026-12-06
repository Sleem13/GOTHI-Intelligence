"""Immutable, authorized projection shared by Studio exporters."""
from datetime import date
from hashlib import sha256
from typing import Literal
from uuid import UUID

from pydantic import Field

from .agent_scope import active_actor, facilities
from .command_api import project, unavailable
from .contracts import Contract, Unit
from .reporting import Snapshot

TITLES = {
    "daily": "الموجز التنفيذي اليومي", "weekly": "تقرير الأداء الأسبوعي",
    "monthly": "تقرير الأداء الشهري", "quarterly": "مراجعة الأداء ربع السنوية",
    "annual": "التقرير المؤسسي السنوي", "capacity": "السعة والإشغال",
    "comparison": "مقارنة أداء المنشآت", "quality": "جودة البيانات",
    "approvals": "نشاط المراجعة والاعتماد", "custom": "تقرير تنفيذي مخصص",
}
LABELS = {"available":"أيام الأسرة المتاحة","occupied":"أيام الأسرة المشغولة",
          "occupancy":"الإشغال المرجّح %","completeness":"اكتمال البيانات %"}
Metric = Literal["available","occupied","occupancy","completeness"]
Section = Literal["facilities","trend","quality","approvals","evidence","dictionary","comparison","source"]
Format = Literal["xlsx","pdf","pptx","svg","png"]


class StudioSpec(Contract):
    report_id: UUID
    version: int = Field(ge=1, le=1000000)
    template: Literal["daily","weekly","monthly","quarterly","annual","capacity","comparison","quality","approvals","custom"]="daily"
    start: date | None=None
    end: date | None=None
    facility: Unit | None=None
    metrics: tuple[Metric,...]=Field(default=tuple(LABELS),min_length=1,max_length=4)
    sections: tuple[Section,...]=Field(default=("facilities","trend","quality","approvals","evidence","dictionary","comparison","source"),max_length=8)
    chart: Literal["bar","line","none"]="bar"
    format: Format="xlsx"
    landscape: bool=False
    wide: bool=True


class StudioTable(Contract):
    key: str
    title: str
    headers: list[str]
    rows: list[list[str|int|float|None]]


class StudioSnapshot(Contract):
    schema_version: Literal["1.0"]="1.0"
    spec: StudioSpec
    title: str
    start: date
    end: date
    units: list[str]
    kpis: dict[str,int|float|None]
    tables: list[StudioTable]
    evidence_sha256: str
    author: str
    reviewer: str
    approved_at: str
    generated_at: str
    source_note: str="بيانات اصطناعية · مستخرج إداري من إصدار معتمد للعرض المحلي"


def values(metrics):
    if metrics is None:
        return dict.fromkeys(LABELS)
    m=metrics.period
    return dict(available=m.bed_days,occupied=m.occupied_bed_days,occupancy=m.occupancy_pct,
                completeness=metrics.completeness_pct)


def capture(db, actor_id, spec, generated_at):
    user=active_actor(db,actor_id)
    selection=[spec.facility] if spec.facility else None
    view=project(db,user,facilities(db,user),None,spec.report_id,spec.version,selection,spec.start,spec.end)
    record=db.execute("SELECT snapshot,author_id FROM report_versions WHERE report_id=? AND version=?",
                      (str(spec.report_id),spec.version)).fetchone()
    frozen=Snapshot.model_validate_json(record[0])
    decisions=db.execute("SELECT status,actor,at FROM review_decisions WHERE report_id=? AND version=? ORDER BY id",
                         (str(spec.report_id),spec.version)).fetchall()
    approval=next((d for d in reversed(decisions) if d[0]=="APPROVED"),None)
    if not approval:
        raise unavailable()
    start,end=view["source"]["start"],view["source"]["end"]
    units=[f["id"] for f in view["facilities"]]
    tables=[]
    def add(key,title,headers,rows):
        if key in spec.sections:
            tables.append(StudioTable(key=key,title=title,headers=headers,rows=list(rows)))
    metrics=list(dict.fromkeys(spec.metrics))
    for key,title,dimension,groups,identifier in (
        ("facilities","مقارنة المنشآت","المنشأة",view["facilities"],"id"),
        ("trend","التحليل اليومي","اليوم",view["trend"],"day")):
        add(key,title,[dimension]+[LABELS[k] for k in metrics],
            ([str(g[identifier])]+[values(g["metrics"])[k] for k in metrics] for g in groups))
    add("quality","جودة البيانات",["التاريخ أو السطر","المنشأة","الحالة"],
        [[g.day.isoformat(),g.unit,g.status] for g in view["gaps"]]+
        [[i.line,None,i.code] for i in view["issues"]]+
        ([] if view["issues_available"] else [[None,None,"ملاحظات الملف غير متاحة للنطاق الجزئي"]]))
    add("approvals","سجل الاعتماد",["الحالة","الحساب","التوقيت"],decisions)
    add("evidence","الأدلة",["سطر المصدر"],([v] for v in view["source_lines"]))
    add("dictionary","قاموس المؤشرات",["المؤشر","التعريف","الإصدار"],
        ([d.label_ar,d.description,d.version] for d in frozen.definitions))
    prior=view["briefing"].get("previous")
    add("comparison","الفترة المقارنة",["بداية المقارنة","نهاية المقارنة","تغير الإشغال بالنقاط المئوية"],
        [[str(prior["start"]),str(prior["end"]),prior["points"]]] if prior else [])
    add("source","ملاحظات المصدر",["السطر","المنشأة","اليوم","الأسرة","المشغول"],
        ([r.line,r.unit,r.day.isoformat(),r.beds,r.occupied] for r in frozen.observations or ()
         if r.unit in units and start<=r.day<=end))
    return StudioSnapshot(spec=spec,title=TITLES[spec.template],start=start,end=end,units=units,
        kpis={k:values(view["metrics"])[k] for k in metrics},tables=tables,
        evidence_sha256=sha256(record[0].encode()).hexdigest(),author=record[1],
        reviewer=approval[1],approved_at=approval[2],generated_at=generated_at)
