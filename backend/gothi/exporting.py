"""Arabic PDF and formula-safe XLSX projections of a report snapshot."""

from datetime import datetime
from io import BytesIO
from pathlib import Path

from fpdf import FPDF
from fpdf.fonts import FontFace
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter


FONT = Path(__file__).with_name("assets") / "NotoSansArabic.ttf"
STATES = {"DRAFT": "مسودة", "SUBMITTED": "قيد المراجعة", "CHANGES_REQUESTED": "تحتاج تعديلات",
          "APPROVED": "معتمد تجريبياً", "SUPERSEDED": "نسخة مستبدلة"}
LABELS = {"missing_submission": "غياب تسليم الوحدة", "invalid_records": "سجلات غير صالحة",
          "occupancy_threshold": "تجاوز حد الإشغال التجريبي", "operational_change": "تغيّر يومي في الإشغال"}
QUALITY = {"duplicate_unit_day": "وحدة ويوم مكرران", "occupied_exceeds_capacity": "الإشغال يتجاوز السعة",
           "missing_value": "قيمة مفقودة", "unknown_unit": "وحدة خارج النطاق",
           "invalid_date": "تاريخ غير صالح", "date_out_of_scope": "تاريخ خارج النطاق",
           "invalid_integer": "عدد غير صالح", "negative_value": "قيمة سالبة",
           "value_too_large": "قيمة تتجاوز الحد"}


def display(value: object) -> str:
    return "غير متاح" if value is None else str(value)


def ltr(value: object) -> str:
    return f"\u2066{value}\u2069"


def meta(report: dict) -> list[tuple[str, str | int]]:
    return [
        ("معرّف التقرير", report["report_id"]), ("الإصدار", report["version"]),
        ("الحالة", STATES[report["status"]]), ("رمز الحالة", report["status"]),
        ("وقت إنشاء النسخة", report["created_at"]), ("معرّف تشغيل البيانات", report["run_id"]),
        ("بصمة الأدلة SHA-256", report["evidence_sha256"]),
        ("بيانات اصطناعية فقط", "إثبات قيمة محلي، يتطلب اعتماداً مؤسسياً مستقلاً"),
    ]


def measures(group: dict) -> tuple:
    metrics = group["metrics"]
    period = metrics["period"]
    return (period["bed_days"], period["occupied_bed_days"], period["occupancy_pct"],
            metrics["valid_unit_days"], metrics["expected_unit_days"], metrics["completeness_pct"])


def pdf_report(report: dict) -> bytes:
    snapshot = report["snapshot"]

    class ArabicReport(FPDF):
        def header(self):
            self.set_font("NotoArabic", size=9)
            self.set_text_color(140, 107, 38)
            self.cell(w=0, h=8, text=f"بيانات اصطناعية فقط | {STATES[report['status']]}",
                      new_x="LMARGIN", new_y="NEXT", align="R")
            self.set_text_color(37, 40, 45)

        def footer(self):
            self.set_y(-14)
            self.set_font("NotoArabic", size=8)
            self.cell(w=0, h=8, text=f"صفحة {self.page_no()} | GOTHI Intelligence", align="R")

    pdf = ArabicReport()
    pdf.set_margins(16, 12, 16)
    pdf.set_auto_page_break(auto=True, margin=17)
    pdf.set_creation_date(datetime.fromisoformat(report["created_at"]))
    pdf.add_font("NotoArabic", fname=FONT)
    pdf.set_text_shaping(True, direction="rtl")
    pdf.set_title("GOTHI Intelligence - Synthetic capacity report")
    pdf.add_page()

    def line(text: str, *, heading: bool = False) -> None:
        pdf.set_font("NotoArabic", size=14 if heading else 10)
        pdf.multi_cell(w=0, h=8 if heading else 6, text=text, align="R", new_x="LMARGIN", new_y="NEXT")

    line("تقرير السعة والإشغال التنفيذي", heading=True)
    for label, value in meta(report):
        line(f"{label} | {ltr(value) if str(value).isascii() else value}")
    scope = snapshot["run"]["scope"]
    line(f"فترة التقرير | من {ltr(scope['start'])} إلى {ltr(scope['end'])}")
    line("الوحدات المشاركة | " + ltr(" / ".join(scope["expected_units"])))
    line("مؤشرات الفترة", heading=True)
    labels = ("أيام الأسرة المتاحة", "أيام الأسرة المشغولة", "الإشغال المرجّح ٪",
              "أيام وحدات صالحة", "أيام وحدات متوقعة", "اكتمال البيانات ٪")
    for label, value in zip(labels, measures(snapshot["period"]), strict=True):
        line(f"{label} | {display(value)}")
    line("الأدلة | تشغيل البيانات أعلاه، المجموعة period، إصدارات التعريف في الملحق.")
    line("مقارنة الوحدات والاتجاه اليومي", heading=True)
    pdf.set_font("NotoArabic", size=9)
    heading_style = FontFace(color=(255, 255, 255), fill_color=(140, 107, 38))
    with pdf.table(text_align="CENTER", line_height=6, headings_style=heading_style,
                   col_widths=(2, 2, 2, 2, 2, 2, 3)) as table:
        headers = ("الوحدة أو اليوم", "المتاحة", "المشغولة", "الإشغال ٪", "صالح", "متوقع", "اكتمال ٪")
        table.row(tuple(reversed(headers)))
        for group in [*snapshot["facilities"], *snapshot["trend"]]:
            values = (group["key"], *map(display, measures(group)))
            table.row(tuple(reversed(values)))
    line("جودة البيانات والتنبيهات", heading=True)
    for issue in snapshot["issues"]:
        line(f"سطر {issue['line']} | {QUALITY[issue['code']]}")
    for gap in snapshot["gaps"]:
        state = "مفقود" if gap["status"] == "missing" else "غير صالح"
        line(f"{gap['unit']} | {gap['day']} | {state}")
    for item in snapshot["alerts"]:
        evidence = item["evidence"]
        value = evidence["observed"]
        line(f"{LABELS[item['code']]} | {item['id'][:8]}" +
             (f" | القيمة {value} والحد {evidence['threshold']} | {evidence['metric']} {evidence['definition_version']}"
              if value is not None else ""))
        if evidence["dates"]:
            line("فترة دليل التنبيه | " + " / ".join(evidence["dates"]))
    if not snapshot["issues"] and not snapshot["gaps"] and not snapshot["alerts"]:
        line("لا توجد مشاكل جودة أو تنبيهات في لقطة الأدلة.")
    line("حدود الاستخدام والمتابعة", heading=True)
    for item in [*snapshot["limitations"], *snapshot["follow_up"]]:
        line(item)
    line("ملحق تعريفات الأدلة", heading=True)
    for definition in snapshot["definitions"]:
        line(f"{definition['label_ar']} | {definition['id']} | {definition['version']}")
    line("تتطابق مفاتيح الوحدات والأيام مع مجموعات الأدلة في ملف Excel.")
    return bytes(pdf.output())


def xlsx_report(report: dict) -> bytes:
    snapshot = report["snapshot"]
    workbook = Workbook()
    workbook.remove(workbook.active)
    workbook.properties.creator = "GOTHI Intelligence"
    workbook.properties.created = workbook.properties.modified = datetime.fromisoformat(report["created_at"])

    def sheet(title: str, headers: tuple, rows: list[tuple]) -> None:
        ws = workbook.create_sheet(title)
        ws.sheet_view.rightToLeft = True
        ws.oddHeader.right.text = f"بيانات اصطناعية فقط | {STATES[report['status']]} | {report['status']}"
        ws.freeze_panes = "B2"
        for index, entry in enumerate([headers, *rows], 1):
            for column, value in enumerate(entry, 1):
                cell = ws.cell(index, column, value)
                if isinstance(value, str):
                    # Excel string cells remain strings even when text starts with a formula prefix.
                    cell.data_type = "s"
                cell.alignment = Alignment(horizontal="right", wrap_text=True, vertical="center")
                if index == 1:
                    cell.fill = PatternFill("solid", fgColor="8C6B26")
                    cell.font = Font(bold=True, color="FFFFFF")
                ws.column_dimensions[get_column_letter(column)].width = 29 if column > 1 else 30
                if isinstance(value, str) and len(value) > 29:
                    ws.row_dimensions[index].height = max(ws.row_dimensions[index].height or 20,
                                                          min(130, 16 * (len(value) // 29 + 1)))
        ws.auto_filter.ref = ws.dimensions

    sheet("التقرير", ("البيان", "القيمة"), [*meta(report),
          ("ملاحظات النطاق", " / ".join(snapshot["run"]["scope"]["expected_units"])),
          *[("حدود الاستخدام", text) for text in snapshot["limitations"]],
          *[("متابعة مقترحة", text) for text in snapshot["follow_up"]]])
    sheet("المؤشرات والأدلة", ("مجموعة", "بداية", "نهاية", "معرّف التشغيل", "أيام الأسرة", "أيام مشغولة",
          "الإشغال ٪", "صالح", "متوقع", "اكتمال ٪", "سطور المصدر"),
          [(group["key"], group["start"], group["end"], report["run_id"], *measures(group),
            ", ".join(map(str, group["source_lines"]))) for group in
           [snapshot["period"], *snapshot["facilities"], *snapshot["trend"]]])
    sheet("التعريفات", ("المعرّف", "الاسم", "الإصدار", "البسط", "المقام", "الوحدة"),
          [(item["id"], item["label_ar"], item["version"], item["numerator"], item["denominator"], item["units"])
           for item in snapshot["definitions"]])
    sheet("الجودة", ("السطر", "القاعدة", "الحقل"),
          [(item["line"], QUALITY[item["code"]], item["field"]) for item in snapshot["issues"]])
    sheet("فجوات البيانات", ("الوحدة", "التاريخ", "الحالة"),
          [(item["unit"], item["day"], "مفقود" if item["status"] == "missing" else "غير صالح")
           for item in snapshot["gaps"]])
    sheet("التنبيهات", ("المعرّف", "النوع", "التاريخ", "سطور المصدر", "القيمة", "الحد", "الإصدار"),
          [(item["id"], LABELS[item["code"]], item["created_at"], ", ".join(map(str, item["evidence"]["lines"])),
            item["evidence"]["observed"], item["evidence"]["threshold"], item["evidence"]["definition_version"])
           for item in snapshot["alerts"]])
    buffer = BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()
