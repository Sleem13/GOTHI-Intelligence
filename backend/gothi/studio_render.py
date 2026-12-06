"""Offline renderers for one materialized StudioSnapshot."""
from io import BytesIO
from pathlib import Path
from xml.sax.saxutils import escape

from fpdf import FPDF
from openpyxl import Workbook
from openpyxl.drawing.image import Image as SheetImage
from openpyxl.chart import BarChart, LineChart, Reference
from openpyxl.formatting.rule import ColorScaleRule
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.worksheet.table import Table, TableStyleInfo
from openpyxl.utils import get_column_letter
from PIL import Image, ImageDraw, ImageFont
from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE
from pptx.enum.text import PP_ALIGN
from pptx.util import Inches, Pt

from .exporting import FONT
from .studio_contract import LABELS, StudioSnapshot

EMBLEM = Path(__file__).resolve().parents[2] / "frontend/public/gothi-emblem.png"

NAVY="10233D"
TEAL="087F83"
SHEETS=dict(facilities="Facility Comparison",trend="Daily Analysis",quality="Data Quality",
            approvals="Approval History",source="Authorized Source Data",dictionary="Data Dictionary",
            evidence="Evidence",comparison="Period Comparison")


def display(v):
    return "غير متاح" if v is None else str(v)


def period(s):
    return f"{s.start}  —  {s.end}   |   "+", ".join(s.units)


def metadata(s):
    return [("Report",str(s.spec.report_id)),("Version",s.spec.version),("Approval","APPROVED"),
            ("Author",s.author),("Reviewer",s.reviewer),("Approved at",s.approved_at),
            ("Generated at",s.generated_at),("Scope",period(s)),("SHA-256",s.evidence_sha256),
            ("Source",s.source_note)]


def workbook(s):
    book=Workbook()
    book.properties.creator="GOTHI Intelligence"
    book.properties.lastModifiedBy="GOTHI Intelligence"
    cover=book.active
    cover.title="Executive Dashboard"
    emblem = SheetImage(str(EMBLEM))
    emblem.width = emblem.height = 58
    cover.add_image(emblem, "C1")
    cover.append(["GOTHI Intelligence",s.title])
    cover.append(["Scope",period(s)])
    cover.append(["Source",s.source_note])
    def sheet(name,headers,rows):
        ws=book.create_sheet(name)
        ws.append(headers)
        for row in rows:
            ws.append(row)
        if ws.max_row>1:
            table=Table(displayName="StudioTable"+str(len(book.worksheets)),ref=ws.dimensions)
            table.tableStyleInfo=TableStyleInfo(name="TableStyleMedium2",showRowStripes=True)
            ws.add_table(table)
        return ws
    sheet("KPI Summary",["المؤشر","القيمة"],[(LABELS[k],v) for k,v in s.kpis.items()])
    for t in s.tables:
        ws=sheet(SHEETS[t.key],t.headers,t.rows)
        if t.key in ("facilities","trend") and t.rows and s.spec.chart!="none":
            chart=LineChart() if s.spec.chart=="line" else BarChart()
            chart.title=t.title+" · "+t.headers[1]
            chart.y_axis.title=t.headers[1]
            chart.add_data(Reference(ws,min_col=2,max_col=2,min_row=1,max_row=ws.max_row),titles_from_data=True)
            chart.set_categories(Reference(ws,min_col=1,min_row=2,max_row=ws.max_row))
            cover.add_chart(chart,"A6" if t.key=="facilities" else "A22")
            ws.conditional_formatting.add(f"B2:B{ws.max_row}",ColorScaleRule(start_type="min",
                start_color="EFF6F6",end_type="max",end_color="81C0BE"))
    sheet("Report Metadata",["الحقل","القيمة"],metadata(s))
    for ws in book:
        ws.sheet_view.rightToLeft=True
        ws.freeze_panes="B2"
        ws.print_title_rows="1:1"
        ws.sheet_properties.pageSetUpPr.fitToPage=True
        ws.page_setup.fitToWidth=1
        ws.page_setup.fitToHeight=0
        ws.page_setup.orientation="landscape"
        for col in ws.columns:
            ws.column_dimensions[get_column_letter(col[0].column)].width=min(70,max(18,max(len(display(c.value)) for c in col)+3))
            for cell in col:
                if isinstance(cell.value,str):
                    cell.data_type="s"
                cell.alignment=Alignment(horizontal="right",vertical="center",wrap_text=True)
                if cell.row==1:
                    cell.fill=PatternFill("solid",fgColor=NAVY)
                    cell.font=Font(name="Arial",bold=True,color="FFFFFF")
    buf=BytesIO();book.save(buf)
    return buf.getvalue()


def figure(s,fmt):
    labels=[(LABELS[k],display(v)) for k,v in s.kpis.items()]
    if fmt=="svg":
        texts=[(65,"GOTHI Intelligence"),(125,s.title),(175,period(s))]
        texts.extend((255+i*72,f"{k}   {v}") for i,(k,v) in enumerate(labels))
        texts.extend([(630,s.source_note),(675,s.evidence_sha256)])
        body="".join(f'<text x="1150" y="{y}" text-anchor="end" fill="#10233d" font-family="sans-serif" font-size="28">{escape(v)}</text>' for y,v in texts)
        return ('<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="720" viewBox="0 0 1200 720"><title>'+
                escape(s.title)+'</title><rect width="1200" height="720" fill="#f1f5f9"/>'+body+'</svg>').encode()
    # Use English labels in the raster format so output is legible on hosts
    # without a complex-text rasterizer. Arabic PDF uses HarfBuzz shaping.
    img=Image.new("RGB",(1800,1080),"#F1F5F9")
    draw=ImageDraw.Draw(img)
    def line(x,y,text,size,color):
        draw.text((x,y),text,font=ImageFont.truetype(str(FONT),size),fill=color)
    labels_en={"available":"Available bed-days","occupied":"Occupied bed-days",
               "occupancy":"Weighted occupancy (%)","completeness":"Completeness (%)"}
    draw.rectangle((0,0,1800,19),fill="#087F83")
    with Image.open(EMBLEM) as emblem:
        img.paste(emblem.convert("RGB").resize((140,140),Image.Resampling.LANCZOS),(1570,65))
    line(80,55,"GOTHI Intelligence",58,"#10233D")
    line(80,150,f"Executive capacity report   |   {s.start} to {s.end}",36,"#087F83")
    line(80,225,"Facilities: "+", ".join(s.units),30,"#385466")
    for i,(key,v) in enumerate(s.kpis.items()):
        x=85+(i%2)*820;y=350+(i//2)*145
        line(x,y,labels_en[key],31,"#385466")
        line(x,y+45,"Unavailable" if v is None else str(v),47,"#10233D")
    if s.spec.chart!="none" and "occupancy" in s.spec.metrics:
        facilities=next((t for t in s.tables if t.key=="facilities"),None)
        if facilities:
            idx=1+list(dict.fromkeys(s.spec.metrics)).index("occupancy")
            for i,row in enumerate(facilities.rows):
                y=680+i*63
                line(85,y,row[0],25,"#10233D")
                v=row[idx]
                if v is not None:
                    draw.rectangle((300,y+16,300+int(970*float(v)/100),y+38),fill="#087F83")
                line(1350,y,"Unavailable" if v is None else f"{v}%",25,"#10233D")
    line(80,902,"Synthetic exercise | Approved source version "+str(s.spec.version),29,"#385466")
    line(80,971,"SHA-256  "+s.evidence_sha256,22,"#385466")
    buf=BytesIO();img.save(buf,format="PNG");return buf.getvalue()


def pdf(s):
    class Report(FPDF):
        def footer(self):
            self.set_y(-14);self.set_font("Arabic",size=8)
            self.cell(0,6,f"GOTHI Intelligence   |   {self.page_no()}",align="C")
    doc=Report(orientation="L" if s.spec.landscape else "P",format="A4")
    doc.set_auto_page_break(True,18)
    doc.add_font("Arabic",fname=FONT)
    doc.set_text_shaping(True,direction="rtl")
    doc.set_title(s.title);doc.set_author("GOTHI Intelligence")
    def line(t,size=10):
        doc.set_font("Arabic",size=size)
        doc.multi_cell(0,size*.67,t,new_x="LMARGIN",new_y="NEXT",align="R")
    doc.add_page();doc.set_text_color(16,35,61)
    doc.image(str(EMBLEM), x=doc.l_margin, y=doc.t_margin, w=18)
    line("GOTHI Intelligence",24);line(s.title,20);line(period(s));line(s.source_note)
    doc.ln(5)
    for k,v in s.kpis.items():
        line(LABELS[k]+"   "+display(v),15)
    for t in s.tables:
        doc.add_page();line(t.title,18);line(period(s));line(s.source_note,8)
        if not t.rows: line("لا تتوفر بيانات لهذا النطاق");continue
        if t.key=="facilities" and s.spec.chart!="none" and "occupancy" in s.spec.metrics:
            index=1+list(dict.fromkeys(s.spec.metrics)).index("occupancy")
            for row in t.rows:
                line(str(row[0])+"  "+display(row[index]),9)
                if row[index] is not None:
                    doc.set_fill_color(8,127,131)
                    doc.rect(doc.l_margin,doc.get_y(),doc.epw*float(row[index])/100,2,style="F")
                doc.ln(4)
        doc.set_fill_color(255,255,255)
        doc.set_font("Arabic",size=9)
        with doc.table(text_align="RIGHT",first_row_as_headings=False,line_height=6) as table:
            table.row(t.headers)
            for row in t.rows: table.row([display(v) for v in row])
    doc.add_page();line("مرجع الإصدار",18)
    for k,v in metadata(s):line(k+"   "+display(v),9)
    return bytes(doc.output())


def slides(s):
    deck=Presentation()
    deck.core_properties.author="GOTHI Intelligence"
    deck.core_properties.last_modified_by="GOTHI Intelligence"
    deck.core_properties.title=s.title
    deck.core_properties.comments=""
    deck.slide_width=Inches(13.333 if s.spec.wide else 10);deck.slide_height=Inches(7.5)
    width=deck.slide_width/Inches(1)
    def box(slide,x,y,w,h,content,size,color=NAVY):
        shape=slide.shapes.add_textbox(Inches(x),Inches(y), Inches(w), Inches(h))
        para=shape.text_frame.paragraphs[0];para.alignment=PP_ALIGN.RIGHT
        para._p.get_or_add_pPr().set("rtl","1")
        para.text=content
        para.font.name="Arial";para.font.size=Pt(size);para.font.color.rgb=RGBColor.from_string(color)
    def slide(title):
        page=deck.slides.add_slide(deck.slide_layouts[6])
        box(page,.45,.28,width-.9,.75,title,26)
        box(page,.45,1.05,width-.9,.52,period(s),13,TEAL)
        box(page,.45,6.72,width-.9,.5,s.source_note,11,TEAL)
        page.notes_slide.notes_text_frame.text=f"{s.title}\n{period(s)}\n{s.source_note}\nSHA-256 {s.evidence_sha256}"
        return page
    cover=slide(s.title)
    cover.shapes.add_picture(str(EMBLEM), Inches(.6), Inches(1.8), width=Inches(1.12))
    box(cover,.6,2.05,width-1.2,1,"GOTHI Intelligence",38)
    box(cover,.6,3.55,width-1.2,1.1,f"إصدار التقرير {s.spec.version} · معتمد للعرض المحلي",21,TEAL)
    page=slide("ملخص المؤشرات")
    for i,(k,v) in enumerate(s.kpis.items()):
        box(page,.6,1.8+i*1.04,width-1.2,.85,LABELS[k]+"      "+display(v),24)
    for t in s.tables:
        if not t.rows:continue
        page=slide(t.title)
        if t.key in ("trend","facilities") and s.spec.chart!="none":
            series=CategoryChartData()
            series.categories=[str(r[0]) for r in t.rows]
            series.add_series(t.headers[1],[r[1] for r in t.rows])
            kind=XL_CHART_TYPE.LINE if s.spec.chart=="line" else XL_CHART_TYPE.BAR_CLUSTERED
            chart=page.shapes.add_chart(kind, Inches(.6), Inches(1.9), Inches(width-1.2), Inches(4.4),series).chart
            chart.has_title=True;chart.chart_title.text_frame.text=t.headers[1]
        else:
            rows=t.rows[:5]
            table=page.shapes.add_table(len(rows)+1,len(t.headers), Inches(.5), Inches(1.9), Inches(width-1), Inches(3.8)).table
            for i,row in enumerate([t.headers,*rows]):
                for j,v in enumerate(row):
                    c=table.cell(i,j);c.text=display(v)
                    for p in c.text_frame.paragraphs:
                        p.font.name="Arial";p.font.size=Pt(12);p.alignment=PP_ALIGN.RIGHT
            if len(t.rows)>len(rows):box(page,.6,5.98,width-1.2,.4,f"أول {len(rows)} من {len(t.rows)} · التفاصيل في ملف البيانات",11)
    page=slide("المنهجية ومرجع الأدلة")
    box(page,.6,2,width-1.2,1.3,"الإشغال المرجّح = أيام الأسرة المشغولة ÷ أيام الأسرة المتاحة × 100",19)
    box(page,.6,4,width-1.2,1.3,s.evidence_sha256,13)
    buf=BytesIO();deck.save(buf);return buf.getvalue()


def render(snapshot: StudioSnapshot):
    fmt=snapshot.spec.format
    if fmt=="xlsx":return workbook(snapshot)
    if fmt=="pdf":return pdf(snapshot)
    if fmt=="pptx":return slides(snapshot)
    return figure(snapshot,fmt)
