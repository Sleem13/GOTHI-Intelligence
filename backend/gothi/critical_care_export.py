"""White & Gold single-snapshot Critical Care exporters (.xlsx, .pdf, .pptx).

Every exported workbook, PDF, and editable PowerPoint deck is rendered strictly from ONE
immutable calculation_snapshots payload so UI JSON == XLSX == PDF == PPTX with exact numeric
parity (CC-G9). Always embeds provisional KPI status, SHA-256 seal, official Observations
terminology, and the mandatory clinical-context mortality disclaimer (CC-G7).
"""

from __future__ import annotations

import json
from io import BytesIO
from pathlib import Path
from typing import Any, Literal

from fpdf import FPDF
from fpdf.fonts import FontFace
from openpyxl import Workbook
from openpyxl.chart import BarChart, Reference
from openpyxl.drawing.image import Image as SheetImage
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN
from pptx.util import Inches, Pt

from .exporting import FONT
from .terminology import INSTITUTIONAL_IDENTITY

EMBLEM = Path(__file__).resolve().parents[2] / "frontend/public/gothi-emblem.png"

CHARCOAL = "25282D"
BRAND_GOLD = "B89A50"
BRAND_GOLD_DEEP = "8C6B26"
BRAND_GOLD_LIGHT = "E8D9B5"
SURFACE_BG = "FAF9F6"
SURFACE_ALT = "F5F3EE"
BORDER_COLOR = "E9E5DC"
SLATE = "667085"

Language = Literal["ar", "en"]
ExportFormat = Literal["xlsx", "pdf", "pptx"]


def _fmt(val: Any, en: bool, suffix: str = "") -> str:
    if val is None:
        return "—"
    return f"{val}{suffix}"


def _status_banner(status: str, en: bool) -> str:
    if status == "APPROVED":
        return (
            "APPROVED SNAPSHOT — Synthetic Demonstration Data"
            if en
            else "لقطة حسابية معتمدة — بيانات اصطناعية تجريبية"
        )
    return (
        "UNAPPROVED DRAFT — INTERNAL REVIEW ONLY (Synthetic Data)"
        if en
        else "مسودة غير معتمدة — للمراجعة الداخلية فقط (بيانات اصطناعية)"
    )


def render_critical_care_xlsx(snapshot_row: dict[str, Any], language: Language = "ar") -> bytes:
    """Render formula-safe White & Gold Critical Care Excel workbook from one sealed snapshot."""
    en = language == "en"
    payload = snapshot_row["payload"]
    summary = payload["summary"]
    icu = payload["by_care_type"]["intensive"]
    imcu = payload["by_care_type"]["intermediate"]
    period_key = payload["period_key"]
    status = snapshot_row["status"]

    wb = Workbook()
    wb.properties.creator = "GOTHI Intelligence"
    wb.properties.title = (
        f"Critical Care Intelligence — {period_key}" if en else f"تحليل أداء الرعايات المركزة والمتوسطة — {period_key}"
    )

    cover = wb.active
    cover.title = "Executive Summary" if en else "الملخص التنفيذي"
    if EMBLEM.exists():
        img = SheetImage(str(EMBLEM))
        img.width = img.height = 54
        cover.add_image(img, "E1")

    office = INSTITUTIONAL_IDENTITY["office_en"] if en else INSTITUTIONAL_IDENTITY["office_ar"]
    cover.append(["GOTHI Intelligence", office, period_key, status])
    cover.append([_status_banner(status, en), "", "SHA-256", snapshot_row["snapshot_sha256"][:24]])
    cover.append([
        payload["clinical_context_disclaimer_en"] if en else payload["clinical_context_disclaimer_ar"],
        "",
        "KPI Status" if en else "حالة المؤشرات",
        "provisional",
    ])
    cover.append([])
    cover.append(
        ["Care Type", "Active Beds", "Inactive Beds", "Available Bed-Days", "Admissions", "Discharges", "Deaths", "Treatment Days", "Occupancy %", "Mortality %", "ALOS (days)", "Bed Turnover"]
        if en
        else ["فئة الرعاية", "الأسرة المفعلة", "غير المفعلة", "أيام الأسرة المتاحة", "الدخول", "إجمالي الخروج", "الوفيات", "أيام العلاج", "الإشغال %", "الوفيات %", "متوسط الإقامة", "معدل الدوران"]
    )
    for label_ar, label_en, blk in (
        ("إجمالي الرعايات", "All Critical Care", summary),
        ("العناية المركزة", "Intensive Care", icu),
        ("الرعاية المتوسطة", "Intermediate Care", imcu),
    ):
        cover.append([
            label_en if en else label_ar,
            blk["active_beds"],
            blk["inactive_beds"],
            blk["available_bed_days"],
            blk["total_admissions"],
            blk["total_discharges"],
            blk["deaths"],
            blk["treatment_days"],
            blk["weighted_occupancy_pct"],
            blk["mortality_rate_pct"],
            blk["alos_days"],
            blk["bed_turnover_rate"],
        ])

    # Facility Comparison sheet
    fac_ws = wb.create_sheet("Facility Comparison" if en else "مقارنة المنشآت")
    fac_ws.append(
        ["Facility Code", "Facility Name", "Active Beds", "Inactive Beds", "Admissions", "Discharges", "Deaths", "Treatment Days", "Occupancy %", "Mortality %", "ALOS", "Bed Turnover"]
        if en
        else ["رمز المنشأة", "اسم المنشأة", "الأسرة المفعلة", "غير المفعلة", "الدخول", "إجمالي الخروج", "الوفيات", "أيام العلاج", "الإشغال %", "الوفيات %", "متوسط الإقامة", "معدل الدوران"]
    )
    for f in payload.get("facility_comparison", []):
        fac_ws.append([
            f["facility_code"],
            f["name_en"] if en else f["name_ar"],
            f["active_beds"],
            f["inactive_beds"],
            f["total_admissions"],
            f["total_discharges"],
            f["deaths"],
            f["treatment_days"],
            f["weighted_occupancy_pct"],
            f["mortality_rate_pct"],
            f["alos_days"],
            f["bed_turnover_rate"],
        ])

    if fac_ws.max_row > 1:
        chart = BarChart()
        chart.title = "Facility Weighted Occupancy (%)" if en else "نسبة إشغال الرعايات حسب المنشأة (%)"
        chart.y_axis.title = "%"
        chart.legend = None
        chart.width = 16
        chart.height = 8
        chart.add_data(Reference(fac_ws, min_col=9, max_col=9, min_row=1, max_row=fac_ws.max_row), titles_from_data=True)
        chart.set_categories(Reference(fac_ws, min_col=1, min_row=2, max_row=fac_ws.max_row))
        cover.add_chart(chart, "A11")

    # Facility × Specialty Matrix / Leaf Facts sheet (non-subtotal guarantee)
    leaf_ws = wb.create_sheet("Specialty Matrix Facts" if en else "قاعدة البيانات المعتمدة")
    leaf_ws.append(
        ["Facility", "Care Type", "Specialty", "Active Beds", "Inactive Beds", "Available Bed-Days", "Admissions", "Alive", "Deaths", "Total Discharges", "Treatment Days", "Occupancy %", "Mortality %", "ALOS", "Turnover", "Anomaly Flag"]
        if en
        else ["المنشأة", "فئة الرعاية", "التخصص", "أسرة مفعلة", "غير مفعلة", "أيام متاحة", "الدخول", "خروج أحياء", "الوفيات", "إجمالي الخروج", "أيام العلاج", "الإشغال %", "الوفيات %", "متوسط الإقامة", "معدل الدوران", "تنبيه التحقق"]
    )
    for r in payload.get("leaf_records", []):
        leaf_ws.append([
            r["facility_code"],
            r["care_type"],
            r["specialty_name_en"] if en else r["specialty_name_ar"],
            r["active_beds"],
            r["inactive_beds"],
            r["available_bed_days"],
            r["total_admissions"],
            r["discharges_alive"],
            r["deaths"],
            r["total_discharges"],
            r["treatment_days"],
            r["weighted_occupancy_pct"],
            r["mortality_rate_pct"],
            r["alos_days"],
            r["bed_turnover_rate"],
            r["anomaly_flag"] or "",
        ])

    # Observations & Provenance sheet
    obs_ws = wb.create_sheet("Executive Observations" if en else "الملاحظات والمصدر")
    obs_ws.append(
        ["Category", "Facility", "Title", "Interpretation", "Status"]
        if en
        else ["التصنيف", "المنشأة", "العنوان", "التحليل", "الحالة"]
    )
    for o in payload.get("observations", []):
        obs_ws.append([
            o["category_label_en"] if en else o["category_label_ar"],
            o.get("facility_code") or "ALL",
            o["title_en"] if en else o["title_ar"],
            o["analyst_interpretation"],
            o["review_status"],
        ])

    thin = Side(style="thin", color=BORDER_COLOR)
    border = Border(bottom=thin)
    align_h = "left" if en else "right"
    for ws in wb.worksheets:
        ws.sheet_view.rightToLeft = not en
        ws.freeze_panes = "B2" if ws is not cover else "A6"
        for col in ws.columns:
            col_letter = get_column_letter(col[0].column)
            ws.column_dimensions[col_letter].width = min(48, max(16, max(len(str(c.value or "")) for c in col) + 4))
            for cell in col:
                if isinstance(cell.value, str):
                    cell.data_type = "s"  # Prevent formula injection
                cell.alignment = Alignment(horizontal=align_h, vertical="center", wrap_text=True)
                cell.border = border
                if cell.row == 1 or (ws is cover and cell.row == 5):
                    cell.fill = PatternFill("solid", fgColor=BRAND_GOLD_DEEP)
                    cell.font = Font(name="Arial", bold=True, color="FFFFFF", size=10)
                else:
                    cell.font = Font(name="Arial", color=CHARCOAL, size=10)

    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()


def render_critical_care_pdf(snapshot_row: dict[str, Any], language: Language = "ar") -> bytes:
    """Render White & Gold Critical Care executive PDF bound to one sealed snapshot."""
    en = language == "en"
    payload = snapshot_row["payload"]
    summary = payload["summary"]
    icu = payload["by_care_type"]["intensive"]
    imcu = payload["by_care_type"]["intermediate"]
    period_key = payload["period_key"]
    status = snapshot_row["status"]
    align = "L" if en else "R"

    class Report(FPDF):
        def header(self):
            if self.page_no() == 1:
                return
            self.set_font("Arabic", size=8)
            self.set_text_color(140, 107, 38)
            hdr = f"GOTHI Intelligence  |  Critical Care {period_key}" if en else f"GOTHI Intelligence  |  الرعايات {period_key}"
            self.cell(0, 6, hdr, align=align, new_x="LMARGIN", new_y="NEXT")
            self.set_draw_color(232, 217, 181)
            self.line(self.l_margin, self.get_y(), self.w - self.r_margin, self.get_y())
            self.ln(2)
            self.set_text_color(37, 40, 45)

        def footer(self):
            self.set_y(-14)
            self.set_font("Arabic", size=8)
            self.set_text_color(102, 112, 133)
            pg = f"Page {self.page_no()}" if en else f"صفحة {self.page_no()}"
            self.cell(0, 6, f"GOTHI Intelligence  |  SHA-256: {snapshot_row['snapshot_sha256'][:16]}  |  {pg}", align="C")

    doc = Report(orientation="L", format="A4")
    doc.set_margins(14, 14, 14)
    doc.set_auto_page_break(True, 18)
    doc.add_font("Arabic", fname=FONT)
    doc.set_text_shaping(True, direction="ltr" if en else "rtl")
    doc.add_page()

    # White & Gold Header Band
    doc.set_fill_color(250, 249, 246)
    doc.rect(0, 0, doc.w, 36, style="F")
    doc.set_fill_color(184, 154, 80)
    doc.rect(0, 36, doc.w, 1.6, style="F")
    if EMBLEM.exists():
        img_x = doc.w - doc.r_margin - 18 if en else doc.l_margin
        doc.image(str(EMBLEM), x=img_x, y=8, w=18)

    def line(txt: str, size: int = 10, color: tuple[int, int, int] = (37, 40, 45)):
        doc.set_text_color(*color)
        doc.set_font("Arabic", size=size)
        doc.multi_cell(0, size * 0.62, txt, new_x="LMARGIN", new_y="NEXT", align=align)

    doc.set_y(8)
    line("GOTHI Intelligence", 18, (37, 40, 45))
    title = (
        f"Critical & Intermediate Care Report — {period_key}"
        if en
        else f"تقرير أداء الرعايات المركزة والمتوسطة — {period_key}"
    )
    line(title, 13, (140, 107, 38))
    doc.set_y(41)
    line(_status_banner(status, en), 9, (140, 107, 38))
    line(payload["clinical_context_disclaimer_en"] if en else payload["clinical_context_disclaimer_ar"], 8.5, (102, 112, 133))
    doc.ln(3)

    heading_style = FontFace(color=(255, 255, 255), fill_color=(140, 107, 38))
    doc.set_font("Arabic", size=9)
    with doc.table(
        text_align="LEFT" if en else "RIGHT",
        headings_style=heading_style,
        line_height=6,
        cell_fill_color=(250, 249, 246),
        cell_fill_mode="ROWS",
    ) as tbl:
        tbl.row(
            ["Care Type", "Active Beds", "Inactive", "Admissions", "Discharges", "Deaths", "Treatment Days", "Occupancy %", "Mortality %", "ALOS", "Turnover"]
            if en
            else ["الفئة", "مفعلة", "غير مفعلة", "الدخول", "الخروج", "الوفيات", "أيام العلاج", "الإشغال %", "الوفيات %", "الإقامة", "الدوران"]
        )
        for lbl_ar, lbl_en, blk in (
            ("الإجمالي", "All Care", summary),
            ("عناية مركزة", "Intensive", icu),
            ("رعاية متوسطة", "Intermediate", imcu),
        ):
            tbl.row([
                lbl_en if en else lbl_ar,
                _fmt(blk["active_beds"], en),
                _fmt(blk["inactive_beds"], en),
                _fmt(blk["total_admissions"], en),
                _fmt(blk["total_discharges"], en),
                _fmt(blk["deaths"], en),
                _fmt(blk["treatment_days"], en),
                _fmt(blk["weighted_occupancy_pct"], en, "%"),
                _fmt(blk["mortality_rate_pct"], en, "%"),
                _fmt(blk["alos_days"], en),
                _fmt(blk["bed_turnover_rate"], en),
            ])

    doc.ln(4)
    line("Facility Performance Breakdown" if en else "مقارنة أداء المنشآت", 12, (37, 40, 45))
    doc.set_font("Arabic", size=8.5)
    with doc.table(
        text_align="LEFT" if en else "RIGHT",
        headings_style=heading_style,
        line_height=5.8,
        cell_fill_color=(250, 249, 246),
        cell_fill_mode="ROWS",
    ) as tbl:
        tbl.row(
            ["Facility", "Active Beds", "Admissions", "Treatment Days", "Occupancy %", "Mortality %", "ALOS", "Turnover"]
            if en
            else ["المنشأة", "أسرة مفعلة", "الدخول", "أيام العلاج", "الإشغال %", "الوفيات %", "متوسط الإقامة", "الدوران"]
        )
        for f in payload.get("facility_comparison", []):
            tbl.row([
                f["facility_code"],
                _fmt(f["active_beds"], en),
                _fmt(f["total_admissions"], en),
                _fmt(f["treatment_days"], en),
                _fmt(f["weighted_occupancy_pct"], en, "%"),
                _fmt(f["mortality_rate_pct"], en, "%"),
                _fmt(f["alos_days"], en),
                _fmt(f["bed_turnover_rate"], en),
            ])

    return bytes(doc.output())


def render_critical_care_pptx(snapshot_row: dict[str, Any], language: Language = "ar") -> bytes:
    """Render White & Gold editable widescreen PowerPoint deck from one sealed Critical Care snapshot."""
    en = language == "en"
    payload = snapshot_row["payload"]
    summary = payload["summary"]
    icu = payload["by_care_type"]["intensive"]
    imcu = payload["by_care_type"]["intermediate"]
    period_key = payload["period_key"]
    status = snapshot_row["status"]
    align = PP_ALIGN.LEFT if en else PP_ALIGN.RIGHT

    deck = Presentation()
    deck.slide_width = Inches(13.333)
    deck.slide_height = Inches(7.5)
    w = 13.333

    def rect(slide, x, y, width, height, fill, border=None):
        s = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(x), Inches(y), Inches(width), Inches(height))
        s.fill.solid()
        s.fill.fore_color.rgb = RGBColor.from_string(fill)
        if border:
            s.line.color.rgb = RGBColor.from_string(border)
            s.line.width = Pt(1)
        else:
            s.line.fill.background()
        return s

    def box(slide, x, y, width, height, text, size, color=CHARCOAL, bold=False):
        tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(width), Inches(height))
        tf = tb.text_frame
        tf.word_wrap = True
        p = tf.paragraphs[0]
        p.alignment = align
        if not en:
            p._p.get_or_add_pPr().set("rtl", "1")
        p.text = text
        p.font.name = "Arial"
        p.font.size = Pt(size)
        p.font.bold = bold
        p.font.color.rgb = RGBColor.from_string(color)
        return tb

    def add_slide(title_txt: str, notes: str = ""):
        slide = deck.slides.add_slide(deck.slide_layouts[6])
        rect(slide, 0, 0, w, 7.5, SURFACE_BG)
        rect(slide, 0, 0, w, 1.05, "FFFFFF")
        rect(slide, 0, 1.05, w, 0.05, BRAND_GOLD)
        box(slide, 0.55, 0.16, w - 1.1, 0.52, title_txt, 22, CHARCOAL, bold=True)
        box(slide, 0.55, 0.68, w - 1.1, 0.30, f"{period_key}  ·  {_status_banner(status, en)}", 11, BRAND_GOLD_DEEP)
        rect(slide, 0, 6.95, w, 0.55, "FFFFFF", BORDER_COLOR)
        disclaimer = payload["clinical_context_disclaimer_en"] if en else payload["clinical_context_disclaimer_ar"]
        box(slide, 0.55, 7.03, w - 1.1, 0.38, disclaimer, 8.5, SLATE)
        slide.notes_slide.notes_text_frame.text = f"Snapshot: {snapshot_row['id']} | SHA-256: {snapshot_row['snapshot_sha256']}\n{notes}"
        return slide

    # Slide 1: White & Gold Executive Cover
    cover = deck.slides.add_slide(deck.slide_layouts[6])
    rect(cover, 0, 0, w, 4.3, "FFFFFF")
    rect(cover, 0, 4.3, w, 0.08, BRAND_GOLD)
    rect(cover, 0, 4.38, w, 3.12, SURFACE_BG)
    if EMBLEM.exists():
        cover.shapes.add_picture(str(EMBLEM), Inches(w - 1.85 if en else 0.65), Inches(0.6), width=Inches(1.15))
    office = INSTITUTIONAL_IDENTITY["office_en"] if en else INSTITUTIONAL_IDENTITY["office_ar"]
    box(cover, 0.65, 0.85, w - 2.6, 0.8, "GOTHI Intelligence", 36, CHARCOAL, bold=True)
    box(cover, 0.65, 1.65, w - 2.6, 0.45, office, 14, SLATE)
    box(
        cover,
        0.65,
        2.25,
        w - 1.3,
        0.85,
        f"Critical & Intermediate Care Performance — {period_key}" if en else f"تحليل أداء الرعايات المركزة والمتوسطة — {period_key}",
        25,
        BRAND_GOLD_DEEP,
        bold=True,
    )
    box(cover, 0.65, 4.85, w - 1.3, 0.55, _status_banner(status, en), 16, CHARCOAL, bold=True)
    box(cover, 0.65, 5.55, w - 1.3, 0.45, f"Snapshot SHA-256: {snapshot_row['snapshot_sha256']}", 11, SLATE)

    # Slide 2: Network Executive KPI Summary
    s2 = add_slide("Critical Care KPI Summary" if en else "ملخص مؤشرات الرعايات")
    cards = [
        ("Weighted Occupancy" if en else "نسبة الإشغال المرجّح", _fmt(summary["weighted_occupancy_pct"], en, "%")),
        ("Active / Inactive Beds" if en else "الأسرة المفعلة / غير المفعلة", f"{summary['active_beds']} / {summary['inactive_beds']}"),
        ("Intensive Care Occupancy" if en else "إشغال العناية المركزة", _fmt(icu["weighted_occupancy_pct"], en, "%")),
        ("Intermediate Care Occupancy" if en else "إشغال الرعاية المتوسطة", _fmt(imcu["weighted_occupancy_pct"], en, "%")),
        ("Total Admissions" if en else "إجمالي حالات الدخول", str(summary["total_admissions"])),
        ("Mortality Rate (Clinical Context)" if en else "نسبة الوفيات (بسياق إكلينيكي)", _fmt(summary["mortality_rate_pct"], en, "%")),
    ]
    cw, ch = 3.85, 2.25
    for idx, (lbl, val) in enumerate(cards):
        cx = 0.55 + (idx % 3) * (cw + 0.34)
        cy = 1.45 + (idx // 3) * (ch + 0.35)
        rect(s2, cx, cy, cw, ch, "FFFFFF", BORDER_COLOR)
        rect(s2, cx + 0.2, cy + ch - 0.18, cw - 0.4, 0.06, BRAND_GOLD if idx % 2 == 0 else BRAND_GOLD_LIGHT)
        box(s2, cx + 0.2, cy + 0.28, cw - 0.4, 0.55, lbl, 13, SLATE, bold=True)
        box(s2, cx + 0.2, cy + 0.95, cw - 0.4, 0.85, val, 30, CHARCOAL, bold=True)

    # Slide 3: Facility Occupancy Native Editable Chart
    fac_list = payload.get("facility_comparison", [])
    if fac_list:
        s3 = add_slide("Facility Weighted Occupancy Comparison" if en else "مقارنة نسب إشغال المنشآت")
        chart_data = CategoryChartData()
        chart_data.categories = [f["facility_code"] for f in fac_list]
        chart_data.add_series(
            "Weighted Occupancy %" if en else "نسبة الإشغال %",
            [f["weighted_occupancy_pct"] or 0.0 for f in fac_list],
        )
        cs = s3.shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED, Inches(0.65), Inches(1.4), Inches(w - 1.3), Inches(5.1), chart_data)
        cs.chart.has_legend = False
        cs.chart.has_title = False

    # Slide 4: Executive Observations (Official 4-Category Taxonomy)
    s4 = add_slide("Executive Observations" if en else "الملاحظات التنفيذية")
    obs = payload.get("observations", [])
    if obs:
        for i, item in enumerate(obs[:4]):
            fy = 1.4 + i * 1.25
            rect(s4, 0.55, fy, w - 1.1, 1.05, "FFFFFF", BORDER_COLOR)
            box(s4, 0.8, fy + 0.1, w - 1.6, 0.38, f"[{item['category_label_en' if en else 'category_label_ar']}] {item['title_en' if en else 'title_ar']}", 14, CHARCOAL, bold=True)
            box(s4, 0.8, fy + 0.5, w - 1.6, 0.45, item["analyst_interpretation"], 11, SLATE)
    else:
        box(
            s4,
            0.8,
            2.2,
            w - 1.6,
            1.0,
            "No approved executive observations recorded for this snapshot yet."
            if en
            else "لم تُسجّل ملاحظات تنفيذية معتمدة لهذه اللقطة بعد.",
            16,
            SLATE,
        )

    buf = BytesIO()
    deck.save(buf)
    return buf.getvalue()


def export_critical_care_snapshot(
    db: Any,
    *,
    snapshot_id: str,
    fmt: ExportFormat,
    language: Language,
    role: str,
) -> tuple[bytes, str, str]:
    """Load one sealed snapshot, verify authorization, and render the requested White & Gold format."""
    row = db.execute(
        """SELECT id, period_key, status, snapshot_sha256, author_id, reviewer_id,
                  approval_comment, created_at, approved_at, payload_json
           FROM calculation_snapshots WHERE id = ?""",
        (snapshot_id,),
    ).fetchone()
    if not row:
        from .identity import AccessError
        raise AccessError(404, "snapshot_not_found", "Calculation snapshot not found.")
    if role == "executive" and row[2] != "APPROVED":
        from .identity import AccessError
        raise AccessError(403, "approved_snapshot_required", "Executives can export approved calculation snapshots only.")

    snap = {
        "id": row[0],
        "period_key": row[1],
        "status": row[2],
        "snapshot_sha256": row[3],
        "author_id": row[4],
        "reviewer_id": row[5],
        "approval_comment": row[6],
        "created_at": row[7],
        "approved_at": row[8],
        "payload": json.loads(row[9]),
    }

    suffix = f"GOTHI_CriticalCare_{snap['period_key']}_{language.upper()}"
    if fmt == "xlsx":
        return (
            render_critical_care_xlsx(snap, language),
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            f"{suffix}.xlsx",
        )
    if fmt == "pdf":
        return (
            render_critical_care_pdf(snap, language),
            "application/pdf",
            f"{suffix}.pdf",
        )
    return (
        render_critical_care_pptx(snap, language),
        "application/vnd.openxmlformats-officedocument.presentationml.presentation",
        f"{suffix}.pptx",
    )
