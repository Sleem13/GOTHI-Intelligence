"""Offline executive renderers for one materialized StudioSnapshot (Arabic RTL & English LTR)."""
from io import BytesIO
from pathlib import Path
from xml.sax.saxutils import escape

from fpdf import FPDF
from fpdf.fonts import FontFace
from openpyxl import Workbook
from openpyxl.chart import BarChart, LineChart, Reference
from openpyxl.drawing.image import Image as SheetImage
from openpyxl.formatting.rule import ColorScaleRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.table import Table, TableStyleInfo
from PIL import Image, ImageDraw, ImageFont
from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN
from pptx.util import Inches, Pt

from .arabic_shape import shape_rtl_for_pillow
from .exporting import FONT
from .studio_contract import StudioSnapshot, metric_labels
from .terminology import INSTITUTIONAL_IDENTITY

EMBLEM = Path(__file__).resolve().parents[2] / "frontend/public/gothi-emblem.png"

# Premium White & Gold Institutional Palette (derived from official GOTHI emblem)
CHARCOAL = "25282D"
BRAND_GOLD = "B89A50"
BRAND_GOLD_DEEP = "8C6B26"
BRAND_GOLD_LIGHT = "E8D9B5"
SURFACE_BG = "FAF9F6"
SURFACE_ALT = "F5F3EE"
BORDER_COLOR = "E9E5DC"
SLATE = "667085"
STATUS_POSITIVE = "16846B"
STATUS_WARNING = "B7791F"
STATUS_INFO = "3973AC"

# Backward-compatible aliases kept for internal module references
NAVY = CHARCOAL
TEAL = BRAND_GOLD_DEEP
GOLD = BRAND_GOLD
LIGHT_BG = SURFACE_BG
AMBER = STATUS_WARNING

SHEETS = dict(
    performance="Performance Scorecard",
    geography="Geographic Overview",
    facilities="Facility Comparison",
    trend="Daily Analysis",
    quality="Data Quality",
    approvals="Approval History",
    source="Authorized Source Data",
    dictionary="Data Dictionary",
    evidence="Evidence",
    comparison="Period Comparison",
)


def _is_en(s: StudioSnapshot) -> bool:
    return s.spec.language == "en"


def display(v, en: bool = False) -> str:
    if v is None:
        return "Unavailable" if en else "غير متاح"
    return str(v)


def period(s: StudioSnapshot) -> str:
    return f"{s.start}  —  {s.end}   |   " + ", ".join(s.units)


def metadata(s: StudioSnapshot) -> list[tuple[str, str | int]]:
    en = _is_en(s)
    return [
        ("Report ID" if en else "معرّف التقرير", str(s.spec.report_id)),
        ("Version" if en else "الإصدار", s.spec.version),
        ("Approval Status" if en else "حالة الاعتماد", "APPROVED"),
        ("Classification" if en else "تصنيف البيانات", s.data_classification),
        ("Language" if en else "اللغة", s.spec.language.upper()),
        ("Author" if en else "المُعد", s.author),
        ("Reviewer" if en else "المراجع", s.reviewer),
        ("Approved At" if en else "وقت الاعتماد", s.approved_at),
        ("Generated At" if en else "وقت الإنشاء", s.generated_at),
        ("Scope" if en else "النطاق", period(s)),
        ("Evidence SHA-256" if en else "بصمة الأدلة SHA-256", s.evidence_sha256),
        ("Source Note" if en else "ملاحظة المصدر", s.source_note),
    ]


def _chart_metric_index(s: StudioSnapshot) -> tuple[int, str]:
    metrics = list(dict.fromkeys(s.spec.metrics))
    if "occupancy" in metrics:
        return 1 + metrics.index("occupancy"), "occupancy"
    return 1, metrics[0]


def workbook(s: StudioSnapshot) -> bytes:
    en = _is_en(s)
    labels = metric_labels(s.spec.language)
    book = Workbook()
    book.properties.creator = "GOTHI Intelligence"
    book.properties.lastModifiedBy = "GOTHI Intelligence"
    book.properties.title = s.title

    cover = book.active
    cover.title = "Executive Dashboard"
    if EMBLEM.exists():
        emblem = SheetImage(str(EMBLEM))
        emblem.width = emblem.height = 56
        cover.add_image(emblem, "E1")

    cover.append(["GOTHI Intelligence", s.title, "", ""])
    cover.append(["Scope" if en else "النطاق", period(s), "Status" if en else "الحالة", "APPROVED"])
    cover.append(["Classification" if en else "التصنيف", s.source_note, "Version" if en else "الإصدار", s.spec.version])
    cover.append([])
    cover.append([
        "Executive Indicator" if en else "المؤشر التنفيذي",
        "Value" if en else "القيمة",
        "Evidence SHA-256" if en else "بصمة الأدلة",
        s.evidence_sha256[:16] + "…",
    ])
    for k, v in s.kpis.items():
        cover.append([labels[k], v])

    def sheet(name: str, headers: list[str], rows: list[list | tuple]):
        ws = book.create_sheet(name)
        ws.append(headers)
        for row in rows:
            ws.append(list(row))
        if ws.max_row > 1:
            table = Table(displayName="StudioTable" + str(len(book.worksheets)), ref=ws.dimensions)
            table.tableStyleInfo = TableStyleInfo(name="TableStyleMedium2", showRowStripes=True)
            ws.add_table(table)
        return ws

    kpi_ws = sheet(
        "KPI Summary",
        ["Indicator", "Value"] if en else ["المؤشر", "القيمة"],
        [[labels[k], v] for k, v in s.kpis.items()],
    )
    for row_idx, key in enumerate(s.kpis.keys(), start=2):
        cell = kpi_ws.cell(row=row_idx, column=2)
        if isinstance(cell.value, (int, float)):
            cell.number_format = "0.00" if key in ("occupancy", "completeness") else "#,##0"

    if s.findings:
        sheet(
            "Executive Observations",
            ["Severity", "Observation", "Detail"] if en else ["الأهمية", "الملاحظة", "التفاصيل"],
            [[f.severity.upper(), f.title, f.detail] for f in s.findings],
        )

    chart_anchor_row = 6 + len(s.kpis) + 2
    col_idx, _ = _chart_metric_index(s)
    for t in s.tables:
        ws = sheet(SHEETS[t.key], t.headers, t.rows)
        for r_idx in range(2, ws.max_row + 1):
            for c_idx in range(1, ws.max_column + 1):
                c = ws.cell(row=r_idx, column=c_idx)
                if isinstance(c.value, float):
                    c.number_format = "0.00"
                elif isinstance(c.value, int) and t.key not in ("evidence",):
                    c.number_format = "#,##0"
        if t.key in ("facilities", "trend") and t.rows and s.spec.chart != "none":
            target_col = min(col_idx + 1, ws.max_column)
            use_line = (s.spec.chart == "line") or (t.key == "trend" and len(t.rows) > 3)
            chart = LineChart() if use_line else BarChart()
            chart.style = 10
            chart.title = f"{t.title} · {t.headers[target_col - 1]}"
            chart.y_axis.title = t.headers[target_col - 1]
            chart.legend = None
            chart.width = 16
            chart.height = 8.5
            chart.add_data(Reference(ws, min_col=target_col, max_col=target_col, min_row=1, max_row=ws.max_row), titles_from_data=True)
            chart.set_categories(Reference(ws, min_col=1, min_row=2, max_row=ws.max_row))
            anchor = f"A{chart_anchor_row}" if t.key == "facilities" else f"A{chart_anchor_row + 17}"
            cover.add_chart(chart, anchor)
            col_letter = get_column_letter(target_col)
            ws.conditional_formatting.add(
                f"{col_letter}2:{col_letter}{ws.max_row}",
                ColorScaleRule(start_type="min", start_color=SURFACE_BG, end_type="max", end_color=BRAND_GOLD),
            )

    sheet("Report Metadata", ["Field", "Value"] if en else ["الحقل", "القيمة"], metadata(s))

    thin = Side(style="thin", color=BORDER_COLOR)
    border = Border(bottom=thin)
    align_h = "left" if en else "right"
    for ws in book:
        ws.sheet_view.rightToLeft = not en
        ws.freeze_panes = "B2" if ws is not cover else "A5"
        ws.print_title_rows = "1:1"
        ws.sheet_properties.pageSetUpPr.fitToPage = True
        ws.page_setup.fitToWidth = 1
        ws.page_setup.fitToHeight = 0
        ws.page_setup.orientation = "landscape"
        for col in ws.columns:
            col_letter = get_column_letter(col[0].column)
            ws.column_dimensions[col_letter].width = min(
                64, max(18, max(len(display(c.value, en)) for c in col) + 4)
            )
            for cell in col:
                if isinstance(cell.value, str):
                    cell.data_type = "s"
                cell.alignment = Alignment(horizontal=align_h, vertical="center", wrap_text=True)
                cell.border = border
                if cell.row == 1:
                    cell.fill = PatternFill("solid", fgColor=BRAND_GOLD_DEEP)
                    cell.font = Font(name="Arial", bold=True, color="FFFFFF", size=11)
                elif ws is cover and cell.row == 5:
                    cell.fill = PatternFill("solid", fgColor=SURFACE_ALT)
                    cell.font = Font(name="Arial", bold=True, color=CHARCOAL, size=10)
                elif ws is cover and cell.row == 3:
                    cell.fill = PatternFill("solid", fgColor=SURFACE_BG)
                    cell.font = Font(name="Arial", bold=True, color=BRAND_GOLD_DEEP, size=10)
                else:
                    cell.font = Font(name="Arial", color=CHARCOAL, size=10)

    buf = BytesIO()
    book.save(buf)
    return buf.getvalue()


def figure(s: StudioSnapshot, fmt: str) -> bytes:
    en = _is_en(s)
    labels = metric_labels(s.spec.language)
    items = [(labels[k], display(v, en)) for k, v in s.kpis.items()]

    if fmt == "svg":
        anchor = "start" if en else "end"
        tx = 64 if en else 1136
        cards = []
        for idx, (label, val) in enumerate(items[:4]):
            cx = 60 + (idx % 2) * 555
            cy = 215 + (idx // 2) * 145
            card_tx = cx + 24 if en else cx + 506
            accent = BRAND_GOLD if idx % 2 == 0 else BRAND_GOLD_LIGHT
            cards.append(
                f'<rect x="{cx}" y="{cy}" width="525" height="122" rx="10" fill="#FFFFFF" stroke="#E9E5DC" stroke-width="1.5"/>'
                f'<rect x="{cx + 20}" y="{cy + 111}" width="485" height="4" rx="2" fill="#{accent}"/>'
                f'<text x="{card_tx}" y="{cy + 46}" text-anchor="{anchor}" fill="#667085" font-family="sans-serif" font-size="22">{escape(label)}</text>'
                f'<text x="{card_tx}" y="{cy + 94}" text-anchor="{anchor}" fill="#25282D" font-family="sans-serif" font-weight="bold" font-size="38">{escape(val)}</text>'
            )
        office = INSTITUTIONAL_IDENTITY["office_en"] if en else INSTITUTIONAL_IDENTITY["office_ar"]
        header = (
            '<rect width="1200" height="156" fill="#FFFFFF"/>'
            '<rect y="156" width="1200" height="4" fill="#B89A50"/>'
            f'<text x="{tx}" y="58" text-anchor="{anchor}" fill="#25282D" font-family="sans-serif" font-weight="bold" font-size="34">GOTHI Intelligence</text>'
            f'<text x="{tx}" y="96" text-anchor="{anchor}" fill="#8C6B26" font-family="sans-serif" font-weight="bold" font-size="22">{escape(s.title)}</text>'
            f'<text x="{tx}" y="132" text-anchor="{anchor}" fill="#667085" font-family="sans-serif" font-size="15">{escape(office)}  ·  {escape(period(s))}</text>'
        )
        footer = (
            f'<rect x="60" y="540" width="1080" height="130" rx="10" fill="#FFFFFF" stroke="#E9E5DC"/>'
            f'<text x="{tx}" y="588" text-anchor="{anchor}" fill="#8C6B26" font-family="sans-serif" font-weight="bold" font-size="20">{escape(s.source_note)}</text>'
            f'<text x="{tx}" y="635" text-anchor="{anchor}" fill="#667085" font-family="monospace" font-size="16">SHA-256: {escape(s.evidence_sha256)}</text>'
        )
        return (
            '<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="720" viewBox="0 0 1200 720">'
            f'<title>{escape(s.title)}</title>'
            '<rect width="1200" height="720" fill="#FAF9F6"/>'
            + header + "".join(cards) + footer + "</svg>"
        ).encode("utf-8")

    # PNG raster summary — White & Gold institutional aesthetic (English LTR & shaped Arabic RTL)
    img = Image.new("RGB", (1800, 1080), "#FAF9F6")
    draw = ImageDraw.Draw(img)

    def draw_text(x: int, y: int, text: str, size: int, color: str, *, right_align: bool = False):
        font = ImageFont.truetype(str(FONT), size)
        rendered = text if en else shape_rtl_for_pillow(text)
        if right_align:
            bbox = draw.textbbox((0, 0), rendered, font=font)
            tw = bbox[2] - bbox[0]
            draw.text((x - tw, y), rendered, font=font, fill=color)
        else:
            draw.text((x, y), rendered, font=font, fill=color)

    draw.rectangle((0, 0, 1800, 224), fill="#FFFFFF")
    draw.rectangle((0, 224, 1800, 232), fill="#B89A50")
    if EMBLEM.exists():
        with Image.open(EMBLEM) as emblem:
            pos = (1590, 44) if en else (76, 44)
            img.paste(emblem.convert("RGB").resize((136, 136), Image.Resampling.LANCZOS), pos)
    office = INSTITUTIONAL_IDENTITY["office_en"] if en else INSTITUTIONAL_IDENTITY["office_ar"]
    if en:
        draw_text(76, 38, "GOTHI Intelligence", 52, "#25282D")
        draw_text(76, 110, f"{s.title}   |   {s.start} to {s.end}", 30, "#8C6B26")
        draw_text(76, 162, f"{office}  |  Facilities: " + ", ".join(s.units), 23, "#667085")
    else:
        draw_text(1724, 38, "GOTHI Intelligence", 52, "#25282D", right_align=True)
        draw_text(1724, 108, f"{s.title}   |   {s.start} - {s.end}", 30, "#8C6B26", right_align=True)
        draw_text(1724, 162, f"{office}  |  المنشآت: " + ", ".join(s.units), 23, "#667085", right_align=True)

    for i, (key, v) in enumerate(s.kpis.items()):
        x = 76 + (i % 2) * 840
        y = 276 + (i // 2) * 164
        draw.rounded_rectangle((x, y, x + 804, y + 140), radius=14, fill="#FFFFFF", outline="#E9E5DC", width=2)
        draw.rectangle((x + 24, y + 126, x + 780, y + 132), fill="#B89A50" if i % 2 == 0 else "#E8D9B5")
        if en:
            draw_text(x + 28, y + 22, labels[key], 26, "#667085")
            draw_text(x + 28, y + 62, display(v, True), 44, "#25282D")
        else:
            draw_text(x + 776, y + 22, labels[key], 26, "#667085", right_align=True)
            draw_text(x + 776, y + 62, display(v, False), 44, "#25282D", right_align=True)

    if s.spec.chart != "none" and "occupancy" in s.spec.metrics:
        fac_table = next((t for t in s.tables if t.key == "facilities"), None)
        if fac_table:
            idx = 1 + list(dict.fromkeys(s.spec.metrics)).index("occupancy")
            draw.rounded_rectangle((76, 622, 1724, 910), radius=14, fill="#FFFFFF", outline="#E9E5DC", width=2)
            chart_title = "Facility Weighted Occupancy (%)" if en else "الإشغال المرجّح حسب المنشأة (%)"
            draw_text(104 if en else 1696, 638, chart_title, 28, "#25282D", right_align=not en)
            for i, row in enumerate(fac_table.rows[:4]):
                y = 696 + i * 50
                draw_text(104, y, str(row[0]), 23, "#25282D")
                draw.rectangle((310, y + 10, 1430, y + 32), fill="#F5F3EE")
                v = row[idx]
                if v is not None:
                    draw.rectangle((310, y + 10, 310 + int(1120 * float(v) / 100), y + 32), fill="#B89A50")
                draw_text(1465, y, display(v, en) if v is None else f"{v}%", 23, "#25282D")

    if en:
        draw_text(76, 946, f"{s.source_note} | Version {s.spec.version}", 23, "#8C6B26")
        draw_text(76, 996, "SHA-256  " + s.evidence_sha256, 20, "#667085")
    else:
        draw_text(1724, 944, f"{s.source_note} | الإصدار {s.spec.version}", 23, "#8C6B26", right_align=True)
        draw_text(1724, 996, "SHA-256  " + s.evidence_sha256, 20, "#667085", right_align=True)
    buf = BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def _pdf_trend_chart(doc: FPDF, table_rows: list, col_index: int, en: bool) -> None:
    points: list[tuple[str, float | None]] = []
    for row in table_rows[-21:]:
        raw = row[col_index]
        points.append((str(row[0]), float(raw) if isinstance(raw, (int, float)) else None))
    if len(points) < 2:
        return
    x0 = doc.l_margin + 12
    w = doc.epw - 18
    h = 42
    y0 = doc.get_y() + 4
    if y0 + h + 16 > doc.h - doc.b_margin:
        doc.add_page()
        y0 = doc.get_y() + 4

    doc.set_draw_color(233, 229, 220)
    doc.set_line_width(0.25)
    doc.set_font("Arabic", size=7)
    doc.set_text_color(102, 112, 133)
    for tick in (0, 50, 100):
        ty = y0 + h - (h * tick / 100)
        doc.line(x0, ty, x0 + w, ty)
        doc.set_xy(doc.l_margin, ty - 2)
        doc.cell(10, 4, f"{tick}%", align="R")

    coords = [
        (x0 + (w * i / (len(points) - 1)), None if val is None else y0 + h - (h * max(0.0, min(100.0, val)) / 100))
        for i, (_, val) in enumerate(points)
    ]
    doc.set_draw_color(184, 154, 80)
    doc.set_line_width(0.9)
    for i in range(len(coords) - 1):
        cx1, cy1 = coords[i]
        cx2, cy2 = coords[i + 1]
        if cy1 is not None and cy2 is not None:
            doc.line(cx1, cy1, cx2, cy2)
    doc.set_fill_color(140, 107, 38)
    for cx, cy in coords:
        if cy is not None:
            doc.circle(cx, cy, 1.0, style="F")

    doc.set_xy(x0, y0 + h + 2)
    doc.cell(w / 2, 4, points[0][0], align="L")
    doc.cell(w / 2, 4, points[-1][0], align="R")
    doc.set_y(y0 + h + 10)
    doc.set_text_color(37, 40, 45)


def pdf(s: StudioSnapshot) -> bytes:
    en = _is_en(s)
    labels = metric_labels(s.spec.language)
    align = "L" if en else "R"

    class Report(FPDF):
        def header(self):
            if self.page_no() == 1:
                return
            self.set_font("Arabic", size=8)
            self.set_text_color(140, 107, 38)
            self.cell(0, 6, f"GOTHI Intelligence   |   {s.title}", align=align, new_x="LMARGIN", new_y="NEXT")
            self.set_draw_color(232, 217, 181)
            self.set_line_width(0.4)
            self.line(self.l_margin, self.get_y(), self.w - self.r_margin, self.get_y())
            self.ln(2)
            self.set_text_color(37, 40, 45)

        def footer(self):
            self.set_y(-14)
            self.set_font("Arabic", size=8)
            self.set_text_color(102, 112, 133)
            page_txt = f"Page {self.page_no()}" if en else f"صفحة {self.page_no()}"
            self.cell(0, 6, f"GOTHI Intelligence   |   {s.data_classification}   |   {page_txt}", align="C")

    doc = Report(orientation="L" if s.spec.landscape else "P", format="A4")
    doc.set_margins(15, 14, 15)
    doc.set_auto_page_break(True, 18)
    doc.add_font("Arabic", fname=FONT)
    doc.set_text_shaping(True, direction="ltr" if en else "rtl")
    doc.set_title(s.title)
    doc.set_author("GOTHI Intelligence")

    def line(text: str, size: int = 10, color: tuple[int, int, int] = (37, 40, 45)):
        doc.set_text_color(*color)
        doc.set_font("Arabic", size=size)
        doc.multi_cell(0, size * 0.65, text, new_x="LMARGIN", new_y="NEXT", align=align)

    # White & Gold Executive Cover Page
    doc.add_page()
    doc.set_fill_color(250, 249, 246)
    doc.rect(0, 0, doc.w, 42, style="F")
    doc.set_fill_color(184, 154, 80)
    doc.rect(0, 42, doc.w, 1.8, style="F")
    if EMBLEM.exists():
        img_x = doc.w - doc.r_margin - 20 if en else doc.l_margin
        doc.image(str(EMBLEM), x=img_x, y=10, w=20)
    office = INSTITUTIONAL_IDENTITY["office_en"] if en else INSTITUTIONAL_IDENTITY["office_ar"]
    doc.set_y(10)
    line("GOTHI Intelligence", 20, (37, 40, 45))
    line(s.title, 14, (140, 107, 38))
    doc.set_y(47)
    line(f"{office}   |   {period(s)}", 9, (102, 112, 133))

    # Classification callout banner
    doc.ln(2)
    doc.set_fill_color(245, 243, 238)
    doc.set_draw_color(232, 217, 181)
    doc.set_line_width(0.4)
    banner_y = doc.get_y()
    doc.rect(doc.l_margin, banner_y, doc.epw, 10, style="DF")
    doc.set_xy(doc.l_margin + 3, banner_y + 2)
    doc.set_font("Arabic", size=9)
    doc.set_text_color(37, 40, 45)
    doc.cell(doc.epw - 6, 6, s.source_note, align=align)
    doc.set_y(banner_y + 15)

    # 2x2 Executive KPI Cards
    kpi_items = list(s.kpis.items())
    card_w = (doc.epw - 6) / 2
    card_h = 24
    start_y = doc.get_y()
    for idx, (k, v) in enumerate(kpi_items):
        col = idx % 2
        row = idx // 2
        cx = doc.l_margin + col * (card_w + 6)
        cy = start_y + row * (card_h + 5)
        doc.set_fill_color(255, 255, 255)
        doc.set_draw_color(233, 229, 220)
        doc.rect(cx, cy, card_w, card_h, style="DF")
        doc.set_fill_color(184, 154, 80) if idx % 2 == 0 else doc.set_fill_color(232, 217, 181)
        doc.rect(cx + 3, cy + card_h - 2.2, card_w - 6, 1.4, style="F")
        doc.set_xy(cx + 3, cy + 3.5)
        doc.set_font("Arabic", size=9)
        doc.set_text_color(102, 112, 133)
        doc.cell(card_w - 6, 6, labels[k], align=align)
        doc.set_xy(cx + 3, cy + 11)
        doc.set_font("Arabic", size=15)
        doc.set_text_color(37, 40, 45)
        doc.cell(card_w - 6, 9, display(v, en), align=align)
    doc.set_y(start_y + ((len(kpi_items) + 1) // 2) * (card_h + 5) + 4)

    # Executive Observations on Cover Page
    if s.findings:
        line("Executive Observations" if en else "الملاحظات التنفيذية", 13, (37, 40, 45))
        doc.ln(1)
        for f in s.findings[:4]:
            tag = ("ATTENTION" if en else "تنبيه") if f.severity == "warning" else ("OBSERVATION" if en else "ملاحظة")
            color = (183, 121, 31) if f.severity == "warning" else (57, 115, 172)
            line(f"[{tag}] {f.title}", 10, color)
            line(f.detail, 9, (102, 112, 133))
            doc.ln(1)

    heading_style = FontFace(color=(255, 255, 255), fill_color=(140, 107, 38))
    col_idx, metric_key = _chart_metric_index(s)

    for t in s.tables:
        doc.add_page()
        line(t.title, 16)
        line(period(s), 9, (102, 112, 133))
        doc.ln(2)
        if not t.rows:
            line("No records available for this scope." if en else "لا تتوفر بيانات لهذا النطاق.", 10, (102, 112, 133))
            continue

        if t.key == "facilities" and s.spec.chart != "none" and metric_key == "occupancy":
            for row in t.rows:
                val = row[col_idx]
                line(f"{row[0]}   —   {display(val, en)}%" if val is not None else f"{row[0]}   —   {display(val, en)}", 9)
                bar_y = doc.get_y()
                doc.set_fill_color(245, 243, 238)
                doc.rect(doc.l_margin, bar_y, doc.epw, 3, style="F")
                if isinstance(val, (int, float)):
                    doc.set_fill_color(184, 154, 80)
                    doc.rect(doc.l_margin, bar_y, doc.epw * max(0.0, min(100.0, float(val))) / 100, 3, style="F")
                doc.ln(5)
            doc.ln(2)
        elif t.key == "trend" and s.spec.chart != "none" and metric_key == "occupancy":
            _pdf_trend_chart(doc, t.rows, col_idx, en)

        doc.set_fill_color(255, 255, 255)
        doc.set_draw_color(233, 229, 220)
        doc.set_font("Arabic", size=8.5)
        table_align = "LEFT" if en else "RIGHT"
        with doc.table(
            text_align=table_align,
            headings_style=heading_style,
            line_height=5.8,
            cell_fill_color=(250, 249, 246),
            cell_fill_mode="ROWS",
        ) as table:
            table.row(t.headers)
            for row in t.rows:
                table.row([display(v, en) for v in row])

    # Provenance Page
    doc.add_page()
    line("Governance & Evidence Provenance" if en else "الحوكمة ومرجع الأدلة", 16)
    doc.ln(2)
    doc.set_font("Arabic", size=9)
    with doc.table(
        text_align="LEFT" if en else "RIGHT",
        headings_style=heading_style,
        line_height=6,
        cell_fill_color=(250, 249, 246),
        cell_fill_mode="ROWS",
    ) as table:
        table.row(["Field", "Value"] if en else ["الحقل", "القيمة"])
        for k, v in metadata(s):
            table.row([k, display(v, en)])

    return bytes(doc.output())


def slides(s: StudioSnapshot) -> bytes:
    en = _is_en(s)
    labels = metric_labels(s.spec.language)
    align = PP_ALIGN.LEFT if en else PP_ALIGN.RIGHT

    deck = Presentation()
    deck.core_properties.author = "GOTHI Intelligence"
    deck.core_properties.last_modified_by = "GOTHI Intelligence"
    deck.core_properties.title = s.title
    deck.core_properties.comments = s.data_classification
    deck.slide_width = Inches(13.333 if s.spec.wide else 10)
    deck.slide_height = Inches(7.5)
    width = deck.slide_width / Inches(1)

    def set_text(tf, content: str, size: int, color: str = NAVY, bold: bool = False):
        tf.word_wrap = True
        p = tf.paragraphs[0]
        p.alignment = align
        if not en:
            p._p.get_or_add_pPr().set("rtl", "1")
        p.text = content
        p.font.name = "Arial"
        p.font.size = Pt(size)
        p.font.bold = bold
        p.font.color.rgb = RGBColor.from_string(color)

    def box(page, x: float, y: float, w: float, h: float, content: str, size: int, color: str = NAVY, bold: bool = False):
        shape = page.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
        set_text(shape.text_frame, content, size, color, bold)
        return shape

    def rect(page, x: float, y: float, w: float, h: float, fill: str, border_color: str | None = None):
        shape = page.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
        shape.fill.solid()
        shape.fill.fore_color.rgb = RGBColor.from_string(fill)
        if border_color:
            shape.line.color.rgb = RGBColor.from_string(border_color)
            shape.line.width = Pt(1)
        else:
            shape.line.fill.background()
        return shape

    def add_slide(title: str, notes_extra: str = ""):
        page = deck.slides.add_slide(deck.slide_layouts[6])
        rect(page, 0, 0, width, 7.5, SURFACE_BG)
        rect(page, 0, 0, width, 1.12, "FFFFFF")
        rect(page, 0, 1.12, width, 0.05, BRAND_GOLD)
        box(page, 0.5, 0.16, width - 1.0, 0.56, title, 23, CHARCOAL, bold=True)
        box(page, 0.5, 0.74, width - 1.0, 0.30, period(s), 11, BRAND_GOLD_DEEP)
        rect(page, 0, 6.96, width, 0.54, "FFFFFF", BORDER_COLOR)
        box(page, 0.5, 7.05, width - 1.0, 0.34, s.source_note, 10, SLATE)
        page.notes_slide.notes_text_frame.text = (
            f"{s.title}\n{period(s)}\n{s.source_note}\nSHA-256: {s.evidence_sha256}"
            + (f"\n{notes_extra}" if notes_extra else "")
        )
        return page

    # White & Gold Executive Cover Slide
    cover = deck.slides.add_slide(deck.slide_layouts[6])
    rect(cover, 0, 0, width, 4.35, "FFFFFF")
    rect(cover, 0, 4.35, width, 0.08, BRAND_GOLD)
    rect(cover, 0, 4.43, width, 3.07, SURFACE_BG)
    if EMBLEM.exists():
        img_x = width - 1.85 if en else 0.65
        cover.shapes.add_picture(str(EMBLEM), Inches(img_x), Inches(0.65), width=Inches(1.15))
    office = INSTITUTIONAL_IDENTITY["office_en"] if en else INSTITUTIONAL_IDENTITY["office_ar"]
    box(cover, 0.65, 0.85, width - 2.6, 0.85, "GOTHI Intelligence", 38, CHARCOAL, bold=True)
    box(cover, 0.65, 1.72, width - 2.6, 0.45, office, 14, SLATE)
    box(cover, 0.65, 2.25, width - 1.3, 0.85, s.title, 26, BRAND_GOLD_DEEP, bold=True)
    box(cover, 0.65, 3.22, width - 1.3, 0.55, period(s), 14, SLATE)
    status_line = (
        f"Approved Local Report Version {s.spec.version}  ·  Reviewer: {s.reviewer}"
        if en else f"إصدار التقرير المعتمد {s.spec.version}  ·  المراجع: {s.reviewer}"
    )
    box(cover, 0.65, 4.9, width - 1.3, 0.65, status_line, 18, CHARCOAL, bold=True)
    box(cover, 0.65, 5.7, width - 1.3, 0.55, s.source_note, 13, BRAND_GOLD_DEEP)
    box(cover, 0.65, 6.4, width - 1.3, 0.45, f"Evidence SHA-256: {s.evidence_sha256}", 10, SLATE)
    cover.notes_slide.notes_text_frame.text = f"{s.title}\n{period(s)}\n{status_line}\nSHA-256: {s.evidence_sha256}"

    # KPI Dashboard Slide
    kpi_slide = add_slide(
        "Executive KPI Summary" if en else "ملخص المؤشرات التنفيذية",
        " | ".join(f"{labels[k]}: {display(v, en)}" for k, v in s.kpis.items()),
    )
    kpi_items = list(s.kpis.items())
    card_w = (width - 1.4) / 2
    card_h = 2.2
    for i, (k, v) in enumerate(kpi_items):
        cx = 0.5 + (i % 2) * (card_w + 0.4)
        cy = 1.65 + (i // 2) * (card_h + 0.45)
        rect(kpi_slide, cx, cy, card_w, card_h, "FFFFFF", BORDER_COLOR)
        rect(kpi_slide, cx + 0.25, cy + card_h - 0.22, card_w - 0.5, 0.08, BRAND_GOLD if i % 2 == 0 else BRAND_GOLD_LIGHT)
        box(kpi_slide, cx + 0.25, cy + 0.3, card_w - 0.5, 0.55, labels[k], 16, SLATE, bold=True)
        box(kpi_slide, cx + 0.25, cy + 0.95, card_w - 0.5, 0.9, display(v, en), 34, CHARCOAL, bold=True)

    # Observations Slide
    if s.findings:
        f_slide = add_slide("Executive Observations" if en else "الملاحظات التنفيذية")
        for i, item in enumerate(s.findings[:4]):
            fy = 1.5 + i * 1.25
            accent = STATUS_WARNING if item.severity == "warning" else STATUS_INFO
            rect(f_slide, 0.55, fy, width - 1.1, 1.08, "FFFFFF", BORDER_COLOR)
            rect(f_slide, 0.55 if en else width - 0.67, fy, 0.10, 1.08, accent)
            box(f_slide, 0.85, fy + 0.1, width - 1.7, 0.42, item.title, 15, CHARCOAL, bold=True)
            box(f_slide, 0.85, fy + 0.54, width - 1.7, 0.46, item.detail, 12, SLATE)

    col_idx, _ = _chart_metric_index(s)
    for t in s.tables:
        if not t.rows:
            continue
        page = add_slide(t.title)
        if t.key in ("trend", "facilities") and s.spec.chart != "none":
            target_idx = min(col_idx, len(t.headers) - 1)
            series = CategoryChartData()
            series.categories = [str(r[0]) for r in t.rows]
            series.add_series(t.headers[target_idx], [r[target_idx] for r in t.rows])
            use_line = (s.spec.chart == "line") or (t.key == "trend" and len(t.rows) > 3)
            kind = XL_CHART_TYPE.LINE if use_line else XL_CHART_TYPE.BAR_CLUSTERED
            chart_shape = page.shapes.add_chart(kind, Inches(0.6), Inches(1.55), Inches(width - 1.2), Inches(5.0), series)
            chart = chart_shape.chart
            chart.has_title = True
            chart.chart_title.text_frame.text = f"{t.title} — {t.headers[target_idx]}"
            chart.has_legend = False
        else:
            rows = t.rows[:7]
            table_shape = page.shapes.add_table(
                len(rows) + 1, len(t.headers), Inches(0.5), Inches(1.55), Inches(width - 1.0), Inches(4.8)
            )
            tbl = table_shape.table
            for r_i, row in enumerate([t.headers, *rows]):
                for c_i, v in enumerate(row):
                    cell = tbl.cell(r_i, c_i)
                    cell.fill.solid()
                    if r_i == 0:
                        cell.fill.fore_color.rgb = RGBColor.from_string(BRAND_GOLD_DEEP)
                    else:
                        cell.fill.fore_color.rgb = RGBColor.from_string(SURFACE_BG if r_i % 2 == 1 else "FFFFFF")
                    set_text(
                        cell.text_frame,
                        display(v, en),
                        12 if r_i == 0 else 11,
                        "FFFFFF" if r_i == 0 else CHARCOAL,
                        bold=(r_i == 0),
                    )
            if len(t.rows) > len(rows):
                more = (
                    f"Showing first {len(rows)} of {len(t.rows)} rows · Full detail in Excel export"
                    if en else f"أول {len(rows)} من {len(t.rows)} · التفاصيل الكاملة في ملف Excel"
                )
                box(page, 0.55, 6.45, width - 1.1, 0.4, more, 11, SLATE)

    # Methodology & Provenance Slide
    prov = add_slide("Methodology & Evidence Provenance" if en else "المنهجية ومرجع الأدلة")
    rect(prov, 0.6, 1.65, width - 1.2, 1.45, "FFFFFF", BORDER_COLOR)
    rect(prov, 0.6, 1.65, width - 1.2, 0.08, BRAND_GOLD)
    formula = (
        "Weighted Occupancy (%) = Sum(Occupied Bed-Days) ÷ Sum(Available Bed-Days) × 100   |   Missing & quarantined rows are never imputed as zero."
        if en else "الإشغال المرجّح = مجموع أيام الأسرة المشغولة ÷ مجموع أيام الأسرة المتاحة × 100   |   لا تُحوَّل القيم المفقودة أو المعزولة إلى صفر."
    )
    box(prov, 0.85, 1.95, width - 1.7, 1.0, formula, 16, CHARCOAL, bold=True)

    rect(prov, 0.6, 3.45, width - 1.2, 2.8, "FFFFFF", BORDER_COLOR)
    rect(prov, 0.6, 3.45, width - 1.2, 0.08, BRAND_GOLD_LIGHT)
    gov_text = (
        f"Report ID: {s.spec.report_id}   |   Version: {s.spec.version}   |   Author: {s.author}   |   Reviewer: {s.reviewer}\n"
        f"Approved At: {s.approved_at}   |   Generated At: {s.generated_at}\n"
        f"Evidence SHA-256: {s.evidence_sha256}"
        if en else
        f"معرّف التقرير: {s.spec.report_id}   |   الإصدار: {s.spec.version}   |   المُعد: {s.author}   |   المراجع: {s.reviewer}\n"
        f"وقت الاعتماد: {s.approved_at}   |   وقت الإنشاء: {s.generated_at}\n"
        f"بصمة الأدلة SHA-256: {s.evidence_sha256}"
    )
    box(prov, 0.85, 3.8, width - 1.7, 2.2, gov_text, 13, SLATE)

    buf = BytesIO()
    deck.save(buf)
    return buf.getvalue()


def render(snapshot: StudioSnapshot) -> bytes:
    fmt = snapshot.spec.format
    if fmt == "xlsx":
        return workbook(snapshot)
    if fmt == "pdf":
        return pdf(snapshot)
    if fmt == "pptx":
        return slides(snapshot)
    return figure(snapshot, fmt)
