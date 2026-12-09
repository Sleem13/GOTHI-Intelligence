"""Deterministic generator for synthetic institutional Excel structural fixtures.

Generates in-memory or temporary-directory .xlsx workbooks mirroring the real
GOTHI workbook structures (Master Statistical Workbook, Critical Care Analysis,
Waiting Lists, Equipment Fault Register) using 100% fictional facilities and counts.
Never writes real institutional data or tracked binary .xlsx files to Git.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from openpyxl import Workbook
from openpyxl.workbook.defined_name import DefinedName

FIXTURE_JSON = Path(__file__).resolve().parents[1] / "tests" / "fixtures" / "institutional_critical_care_synthetic.json"


def load_synthetic_fixture() -> dict[str, Any]:
    return json.loads(FIXTURE_JSON.read_text(encoding="utf-8"))


def build_synthetic_master_workbook(dest: Path, fixture: dict[str, Any] | None = None) -> Path:
    """Create a synthetic Master Statistical Workbook (الإحصاء الأم) with realistic structural traps."""
    fx = fixture or load_synthetic_fixture()
    wb = Workbook()
    # Remove default sheet after creating first facility sheet
    default_ws = wb.active

    # Create 3 facility sheets with intentional +2 row offset drift vs hidden Standered sheet
    fac_sheets = [
        ("الشمال التجريبي", 460),
        ("الوسط أ", 460),
        ("الوسط ب", 460),
    ]
    for title, icu_banner_row in fac_sheets:
        ws = wb.create_sheet(title=title)
        ws["A1"] = f"إحصائية {title} — أكتوبر 2026"
        ws["A5"] = "الخارجى"
        ws["B5"] = "NA"
        ws["C5"] = "غير مفعل"

        # Critical Care block (4-row merged header + specialty rows + total)
        ws.cell(icu_banner_row, 1, "الرعايات")
        ws.cell(icu_banner_row + 2, 1, "الفئة/التخصص")
        ws.cell(icu_banner_row + 2, 2, "الرعايات المتوسطة")
        ws.cell(icu_banner_row + 2, 24, "الرعايات المركزة")
        ws.merge_cells(start_row=icu_banner_row + 2, start_column=2, end_row=icu_banner_row + 2, end_column=23)
        ws.merge_cells(start_row=icu_banner_row + 2, start_column=24, end_row=icu_banner_row + 2, end_column=45)

        ws.cell(icu_banner_row + 4, 2, "مفعلة")
        ws.cell(icu_banner_row + 4, 3, "غير مفعلة")
        ws.cell(icu_banner_row + 4, 24, "مفعلة")
        ws.cell(icu_banner_row + 4, 25, "غير مفعلة")
        for base in (4, 9, 14, 19, 26, 31, 36, 41):
            ws.cell(icu_banner_row + 5, base, "مجانى")
            ws.cell(icu_banner_row + 5, base + 1, "نفقة")
            ws.cell(icu_banner_row + 5, base + 2, "تأمين")
            ws.cell(icu_banner_row + 5, base + 3, "نقدى")
            ws.cell(icu_banner_row + 5, base + 4, "الاجمالى")

        r0 = icu_banner_row + 6
        ws.cell(r0, 1, "رعاية عامة")
        ws.cell(r0, 2, 8 if title == "الشمال التجريبي" else 0)
        ws.cell(r0, 24, 10 if title == "الشمال التجريبي" else 0)
        ws.cell(r0, 30, f"=SUM(Z{r0}:AC{r0})")
        ws.cell(r0 + 23, 1, "الاجمــــالى")
        ws.cell(r0 + 23, 24, f"=SUM(X{r0}:X{r0+22})")

    # Consolidated sheet using INDIRECT
    ws_oct = wb.create_sheet(title="اكتوبر")
    ws_oct["A1"] = fx["reporting_period"]["days_in_month"]
    ws_oct["B1"] = "عدد ايام الشهر"
    ws_oct["B2"] = "النشاط"
    ws_oct["C2"] = "الشمال التجريبي"
    ws_oct["D2"] = "الوسط أ"
    ws_oct["E2"] = "الوسط ب"
    ws_oct["B3"] = "أسرة الرعاية المركزة المفعلة"
    ws_oct["C3"] = "=INDIRECT(\"'\" & C$2 & \"'!X489\")"
    ws_oct["D3"] = "=INDIRECT(\"'\" & D$2 & \"'!X489\")"
    ws_oct["E3"] = "=INDIRECT(\"'\" & E$2 & \"'!X489\")"

    # Hidden helper, Standered (with 2-row offset difference at 458!), and Total sheets
    ws_helper = wb.create_sheet(title="helper")
    ws_helper.sheet_state = "hidden"
    ws_helper["A1"] = "الخارجى"
    ws_helper["B1"] = "A5"
    ws_helper["F1"] = "عدد ايام الشهر"
    ws_helper["G1"] = 31
    ws_helper["A18"] = "الرعايات"
    ws_helper["B18"] = "A460"

    ws_std = wb.create_sheet(title="Standered")
    ws_std.sheet_state = "hidden"
    ws_std.cell(458, 1, "الرعايات")
    ws_std.cell(464, 1, "رعاية عامة")

    ws_tot = wb.create_sheet(title="Total")
    ws_tot.sheet_state = "hidden"
    ws_tot["A1"] = 31
    ws_tot["C3"] = "=INDIRECT(\"'\" & C$2 & \"'!X488\")"

    wb.defined_names.add(DefinedName("monthDays", attr_text="helper!$G$1"))
    wb.defined_names.add(DefinedName("monthName", attr_text="\"أكتوبر\""))

    wb.remove(default_ws)
    wb.save(dest)
    wb.close()
    return dest


def build_synthetic_critical_care_workbook(dest: Path, fixture: dict[str, Any] | None = None) -> Path:
    """Create a synthetic Critical Care analytical workbook mirroring قاعدة البيانات + مراجعة البيانات."""
    fx = fixture or load_synthetic_fixture()
    wb = Workbook()
    ws_db = wb.active
    ws_db.title = "قاعدة البيانات"
    headers = [
        "الشهر", "أيام الشهر", "الوحدة", "نوع الرعاية", "التخصص",
        "أسرة مفعلة", "أسرة غير مفعلة", "دخول مجانى", "دخول نفقة",
        "دخول تأمين", "دخول نقدى", "إجمالي الدخول", "خروج أحياء",
        "وفيات", "إجمالي الخروج", "أيام العلاج", "نسبة الإشغال",
        "نسبة الوفيات", "متوسط مدة الإقامة", "معدل الدوران", "صف الإحصاء الأم",
    ]
    ws_db.append(headers)

    days = fx["reporting_period"]["days_in_month"]
    # Add specialty rows AND a facility-total row (إجمالي الوحدة) to test double-count guardrails
    for obs in fx["critical_care_observations"]:
        adm = obs["admissions"]
        tot_adm = adm["free"] + adm["state_expense"] + adm["insurance"] + adm["cash"]
        tot_dis = obs["discharges_alive"] + obs["deaths"]
        occ = round(obs["treatment_days"] / (obs["active_beds"] * days), 4) if obs["active_beds"] > 0 else "-"
        mort = round(obs["deaths"] / tot_dis, 4) if tot_dis > 0 else "-"
        alos = round(obs["treatment_days"] / tot_dis, 4) if tot_dis > 0 else "-"
        turn = round(tot_dis / obs["active_beds"], 4) if obs["active_beds"] > 0 else "-"
        ws_db.append([
            "اكتوبر", days, obs["facility_code"], obs["care_type_ar"], obs["specialty_ar"],
            obs["active_beds"], obs["inactive_beds"], adm["free"], adm["state_expense"],
            adm["insurance"], adm["cash"], tot_adm, obs["discharges_alive"], obs["deaths"],
            tot_dis, obs["treatment_days"], occ, mort, alos, turn, obs["master_source_row"],
        ])
    # Intentional subtotal row mixed into flat table (mirrors real double-counting hazard)
    ws_db.append([
        "اكتوبر", days, "SYN-HOSP-NORTH", "مركزة", "إجمالي الوحدة",
        20, 2, 27, 45, 18, 2, 92, 78, 7, 85, 568, 0.9161, 0.0824, 6.6824, 4.25, 489,
    ])

    ws_sum = wb.create_sheet(title="ملخص شهري")
    ws_sum["A1"] = "الملخص الشهري — إجمالي الهيئة (بيانات اصطناعية)"
    ws_sum.append(["الشهر", "أيام الشهر", "أسرة مفعلة", "دخول", "خروج أحياء", "وفيات", "إجمالي الخروج", "أيام العلاج", "نسبة الإشغال"])

    ws_rank = wb.create_sheet(title="مقارنة الوحدات والترتيب")
    ws_rank["A1"] = "مقارنة الوحدات — أكتوبر 2026 (بيانات اصطناعية)"

    ws_rev = wb.create_sheet(title="مراجعة البيانات")
    ws_rev["A1"] = "مراجعة البيانات — مطابقة ملف النشاط مع ملف الإحصاء الأم (اصطناعي)"
    ws_rev["A2"] = "المعتمد في كل الحسابات: الإحصاء الأم."
    ws_rev.append([])
    ws_rev.append(["الشهر", "الوحدة", "البند", "الرقم1 (ملف النشاط)", "قيمة الرقم1", "الرقم2 (الإحصاء الأم)", "قيمة الرقم2", "الفرق (1 − 2)"])
    for disc in fx["controlled_reconciliation_discrepancies"]:
        ws_rev.append([
            "اكتوبر",
            disc["facility_code"],
            f"{disc['specialty_code']} — {disc['care_type']} — {disc['metric_key']}",
            "synthetic_activity / SYN-HOSP-NORTH / AS46",
            disc["activity_file_value"],
            "synthetic_master / SYN-HOSP-NORTH / AS466",
            disc["master_file_value"],
            disc["expected_abs_diff"],
        ])

    wb.save(dest)
    wb.close()
    return dest


def build_synthetic_waiting_list_workbook(dest: Path) -> Path:
    """Create a synthetic Waiting List workbook mirroring merged specialty pairs & NA tokens."""
    wb = Workbook()
    ws = wb.active
    ws.title = "احصائية أكتوبر 2026"
    ws["A1"] = "احصائية قوائم الانتظار – أكتوبر 2026 (بيانات اصطناعية)"
    ws["A2"] = "الوحدة"
    ws.merge_cells("A2:A3")
    specialties = ["جراحة اورام", "جراحة عظام", "قسطرة قلبية"]
    col = 2
    for sp in specialties:
        ws.cell(2, col, sp)
        ws.merge_cells(start_row=2, start_column=col, end_row=2, end_column=col + 1)
        ws.cell(3, col, "ما تم")
        ws.cell(3, col + 1, "حالات الانتظار")
        col += 2
    ws.cell(2, col, "الاجمالى")
    ws.merge_cells(start_row=2, start_column=col, end_row=3, end_column=col)

    ws.append(["مستشفى الشمال التجريبي", 12, 18, "NA", None, 40, 25, "=SUM(B4,D4,F4)"])
    ws.append(["مستشفى الوسط التجريبي", 8, 5, 14, 20, "NA", None, "=SUM(B5,D5,F5)"])
    ws.append(["الاجمالي", "=SUM(B4:B5)", "=SUM(C4:C5)", "=SUM(D4:D5)", "=SUM(E4:E5)", "=SUM(F4:F5)", "=SUM(G4:G5)", "=SUM(H4:H5)"])

    wb.save(dest)
    wb.close()
    return dest


def build_synthetic_equipment_faults_workbook(dest: Path) -> Path:
    """Create a synthetic Equipment Fault workbook mirroring schema drift, edge whitespace, and inverted headers."""
    wb = Workbook()
    ws1 = wb.active
    ws1.title = "الشمال التجريبي"
    ws1["A1"] = "بيان أعطال الأجهزة الطبية — أكتوبر 2026 (اصطناعي)"
    ws1.append(["م", "القسم", "اسم الجهاز", "ماركة", "موديل", "رقم الجهاز", "تاريخ العطل", "يوجد بديل", "العمل متوقف"])
    ws1.append([1, "الأشعة", "جهاز أشعة تجريبي", "SYN-BRAND", "SYN-M1", "SYN-EQ-0001", "2026-10-05", "نعم", "لا"])

    # Sheet 2: trailing whitespace + extra columns + inverted boolean header 'غير متوقف'
    ws2 = wb.create_sheet(title="الوسط أ  ")
    ws2["A1"] = "حصر الأجهزة الطبية المعطلة — أكتوبر 2026 (اصطناعي)"
    ws2.append(["اسم الجهاز", "العدد", "الماركة", "الموديل", "رقم المتسلسل", "القسم", "تاريخ العطل", "يوجد بديل", "غير متوقف", "موقف الضمان", "سعر الشراء", "ملاحظات"])
    ws2.append(["جهاز تنفس تجريبي", 1, "SYN-BRAND", "SYN-V2", "SYN-EQ-0002", "الرعاية", "2026-10-12", "لا", "غير متوقف", "خارج الضمان", 0, "اختبار"])

    # Sheet 3: shifted column block (mirrors multi-sheet schema drift)
    ws3 = wb.create_sheet(title="الوسط ب")
    ws3["A1"] = "بيان أعطال — أكتوبر 2026 (اصطناعي)"
    ws3.cell(2, 5, "القسم")
    ws3.cell(2, 6, "اسم الجهاز")
    ws3.cell(2, 7, "رقم مسلسل")
    ws3.cell(2, 8, "تاريخ العطل")
    ws3.cell(2, 9, "يوجد بديل")
    ws3.cell(2, 10, "العمل متوقف")

    wb.save(dest)
    wb.close()
    return dest


def generate_all(output_dir: Path) -> dict[str, Path]:
    output_dir.mkdir(parents=True, exist_ok=True)
    fx = load_synthetic_fixture()
    return {
        "master_statistical_workbook": build_synthetic_master_workbook(output_dir / "synthetic_master_2026_10.xlsx", fx),
        "critical_care_analysis": build_synthetic_critical_care_workbook(output_dir / "synthetic_critical_care_2026_10.xlsx", fx),
        "waiting_list_statistics": build_synthetic_waiting_list_workbook(output_dir / "synthetic_waiting_list_2026_10.xlsx"),
        "equipment_fault_register": build_synthetic_equipment_faults_workbook(output_dir / "synthetic_equipment_faults_2026_10.xlsx"),
    }


if __name__ == "__main__":
    import tempfile

    with tempfile.TemporaryDirectory(prefix="gothi-syn-fixtures-") as td:
        paths = generate_all(Path(td))
        print(json.dumps({k: str(v) for k, v in paths.items()}, indent=2))
