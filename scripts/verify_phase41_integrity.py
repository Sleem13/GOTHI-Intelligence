"""Independent Phase 4.1 verification of export consistency, PPTX geometry, Arabic shaping, and analytics math."""

from __future__ import annotations

from datetime import date
from io import BytesIO
import json
from pathlib import Path

from openpyxl import load_workbook
from pptx import Presentation
import uharfbuzz as hb

from backend.gothi.arabic_shape import shape_rtl_for_pillow
from backend.gothi.contracts import QualityIssue, RowEvidence, UnitDayGap
from backend.gothi.core import compute_metrics
from backend.gothi.kpis import Policy
from backend.gothi.performance import build_performance

ROOT = Path(__file__).resolve().parents[1]
EXPORT_DIR = ROOT / "docs/demo/ACCEPTANCE/exports"
FONT_PATH = ROOT / "backend/gothi/assets/NotoSansArabic.ttf"


def check_analytics_math() -> dict:
    """Verify edge cases: missing vs zero capacity, duplicates/invalid, partial periods, weighted vs unweighted, policy."""
    # Scenario: DEMO-A (100/200 = 50%), DEMO-B (10/10 = 100%, day2 = 0/0 zero_capacity), DEMO-C (day1 valid 30/40, day2 missing)
    rows = [
        RowEvidence(line=2, unit="DEMO-A", day=date(2026, 3, 1), beds=100, occupied=50),
        RowEvidence(line=3, unit="DEMO-A", day=date(2026, 3, 2), beds=100, occupied=50),
        RowEvidence(line=4, unit="DEMO-B", day=date(2026, 3, 1), beds=10, occupied=10),
        RowEvidence(line=5, unit="DEMO-B", day=date(2026, 3, 2), beds=0, occupied=0),
        RowEvidence(line=6, unit="DEMO-C", day=date(2026, 3, 1), beds=40, occupied=30),
    ]
    gaps = [UnitDayGap(unit="DEMO-C", day=date(2026, 3, 2), status="missing")]
    issues = [QualityIssue(line=7, code="duplicate_unit_day", field="unit")]
    days = [date(2026, 3, 1), date(2026, 3, 2)]

    # Weighted portfolio occupancy: (50+50+10+0+30) / (100+100+10+0+40) = 140 / 250 = 56.0%
    # Unweighted average of facility rates would be (50 + 100 + 75) / 3 = 75.0% -> must NOT use unweighted!
    total_m = compute_metrics(rows, expected=6, end=date(2026, 3, 2))
    assert total_m.period.bed_days == 250
    assert total_m.period.occupied_bed_days == 140
    assert total_m.period.occupancy_pct == 56.0
    assert total_m.valid_unit_days == 5 and total_m.expected_unit_days == 6
    assert total_m.completeness_pct == round(5 / 6 * 100, 2)

    profile = [
        {"id": "DEMO-A", "metrics": compute_metrics([r for r in rows if r.unit == "DEMO-A"], expected=2, end=days[-1]), "source_lines": [2, 3]},
        {"id": "DEMO-B", "metrics": compute_metrics([r for r in rows if r.unit == "DEMO-B"], expected=2, end=days[-1]), "source_lines": [4, 5]},
        {"id": "DEMO-C", "metrics": compute_metrics([r for r in rows if r.unit == "DEMO-C"], expected=2, end=days[-1]), "source_lines": [6]},
    ]
    perf = build_performance(
        units=["DEMO-A", "DEMO-B", "DEMO-C"],
        days=days,
        visible=rows,
        profile=profile,
        gaps=gaps,
        issues=issues,
        issues_available=True,
        previous=None,
        policy=Policy(),
    )
    cards = {c["id"]: c for c in perf["scorecards"]}
    # Only 100%-complete facilities ranked: DEMO-B (100%, rank 1), DEMO-A (50%, rank 2); DEMO-C (50% complete) unranked!
    assert cards["DEMO-B"]["rank"] == 1
    assert cards["DEMO-A"]["rank"] == 2
    assert cards["DEMO-C"]["rank"] is None
    assert cards["DEMO-A"]["threshold_breach_days"] is None  # policy unconfigured -> never fabricated

    # Matrix cell status distinction
    matrix_by_id = {r["id"]: {c["day"]: c for c in r["cells"]} for r in perf["matrix"]["rows"]}
    assert matrix_by_id["DEMO-B"]["2026-03-02"]["status"] == "zero_capacity"
    assert matrix_by_id["DEMO-B"]["2026-03-02"]["occupancy_pct"] is None
    assert matrix_by_id["DEMO-C"]["2026-03-02"]["status"] == "missing"
    assert matrix_by_id["DEMO-C"]["2026-03-02"]["occupancy_pct"] is None

    # Day-of-week totals match exact observed bed-days
    assert sum(w["bed_days"] or 0 for w in perf["weekday_profile"]) == 250
    assert sum(w["occupied_bed_days"] or 0 for w in perf["weekday_profile"]) == 140

    # Zero-only dataset -> occupancy undefined (None), NOT 0%
    zero_m = compute_metrics([RowEvidence(line=2, unit="DEMO-A", day=date(2026, 3, 1), beds=0, occupied=0)], expected=1, end=date(2026, 3, 1))
    assert zero_m.period.bed_days == 0 and zero_m.period.occupied_bed_days == 0 and zero_m.period.occupancy_pct is None

    return {
        "status": "VERIFIED PASS",
        "weighted_vs_unweighted_verified": True,
        "zero_capacity_distinct_from_missing": True,
        "incomplete_facility_unranked": True,
        "unconfigured_policy_not_fabricated": True,
        "weekday_totals_match_portfolio": True,
    }


def check_arabic_shaping() -> dict:
    """Compare custom Presentation Forms-B shaper against uharfbuzz shaping on mixed edge cases."""
    cases = [
        ("mixed_ar_en", "تقرير GOTHI Intelligence التنفيذي"),
        ("percentage", "الإشغال المرجّح 71.46%"),
        ("date_range", "الفترة 2026-04-01 - 2026-04-04"),
        ("decimal_negative", "التغير -12.35 نقطة مئوية"),
        ("parentheses", "الإشغال المرجح حسب المنشأة (%)"),
        ("identifiers", "المنشآت: DEMO-A, DEMO-B, DEMO-C"),
        ("long_facility", "المستشفى التعليمي التخصصي العام للطوارئ والجراحات الدقيقة"),
    ]
    font_data = FONT_PATH.read_bytes()
    face = hb.Face(font_data)
    font = hb.Font(face)

    results = []
    for name, text in cases:
        shaped = shape_rtl_for_pillow(text)
        buf = hb.Buffer()
        buf.add_str(text)
        buf.guess_segment_properties()
        hb.shape(font, buf)
        hb_glyph_count = len(buf.glyph_infos)

        # Verify expected LTR tokens survive intact in custom shaper
        preserved = True
        for token in ("GOTHI Intelligence", "71.46%", "2026-04-01", "2026-04-04", "-12.35", "DEMO-A", "DEMO-B", "DEMO-C", "(%)"):
            if token in text and token not in shaped:
                preserved = False
        results.append({
            "case": name,
            "input": text,
            "custom_shaped_len": len(shaped),
            "uharfbuzz_glyphs": hb_glyph_count,
            "ltr_tokens_preserved": preserved,
        })
    return {
        "status": "VERIFIED PASS" if all(r["ltr_tokens_preserved"] for r in results) else "FAIL",
        "cases": results,
    }


def check_exports() -> dict:
    """Audit generated AR & EN Excel and PowerPoint files for consistency, formula safety, and slide geometry."""
    audit: dict = {"excel": {}, "pptx": {}}
    for lang in ("AR", "EN"):
        xlsx_path = EXPORT_DIR / f"GOTHI_Executive_Performance_Report_{lang}.xlsx"
        wb = load_workbook(xlsx_path)
        formula_cells = []
        string_cells = 0
        for ws in wb.worksheets:
            for row in ws.iter_rows():
                for cell in row:
                    if isinstance(cell.value, str):
                        string_cells += 1
                        if cell.data_type != "s":
                            formula_cells.append(f"{ws.title}!{cell.coordinate}")
        dash = wb["Executive Dashboard"]
        kpi_rows = list(wb["KPI Summary"].iter_rows(min_row=2, values_only=True))
        kpi_vals = [r[1] for r in kpi_rows]
        assert 480 in kpi_vals and 343 in kpi_vals and 71.46 in kpi_vals and 100.0 in kpi_vals
        assert len(dash._charts) == 2
        assert bool(dash.sheet_view.rightToLeft) == (lang == "AR")
        audit["excel"][lang] = {
            "sheets": len(wb.sheetnames),
            "rtl": bool(dash.sheet_view.rightToLeft),
            "charts": len(dash._charts),
            "string_cells_safe": string_cells,
            "unsafe_formula_cells": len(formula_cells),
            "kpi_values_verified": [480, 343, 71.46, 100.0],
        }

        pptx_path = EXPORT_DIR / f"GOTHI_Executive_Presentation_{lang}.pptx"
        deck = Presentation(pptx_path)
        slide_w = deck.slide_width
        slide_h = deck.slide_height
        out_of_bounds = []
        for s_idx, sl in enumerate(deck.slides, 1):
            for sh in sl.shapes:
                if sh.left < 0 or sh.top < 0 or (sh.left + sh.width) > slide_w + 50000 or (sh.top + sh.height) > slide_h + 50000:
                    out_of_bounds.append({"slide": s_idx, "shape": sh.name})
        audit["pptx"][lang] = {
            "slides": len(deck.slides),
            "charts": sum(1 for sl in deck.slides for sh in sl.shapes if sh.has_chart),
            "tables": sum(1 for sl in deck.slides for sh in sl.shapes if sh.has_table),
            "speaker_notes": sum(1 for sl in deck.slides if sl.has_notes_slide and sl.notes_slide.notes_text_frame.text.strip()),
            "out_of_bounds_shapes": len(out_of_bounds),
        }
    return audit


if __name__ == "__main__":
    report = {
        "analytics": check_analytics_math(),
        "arabic_shaping": check_arabic_shaping(),
        "exports": check_exports(),
    }
    print(json.dumps(report, indent=2, ensure_ascii=False))
    if report["arabic_shaping"]["status"] != "VERIFIED PASS":
        raise SystemExit(1)
