"""Non-destructive, read-only structural discovery & template recognition tool.

Inspects local institutional or synthetic Office/PDF files without modifying inputs,
executing macros, or resolving external links. Emits sanitized structural metadata
only (no operational numeric data, serial numbers, or free-text clinical notes).
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from dataclasses import asdict, dataclass
from hashlib import sha256
from pathlib import Path
from typing import Any
from zipfile import BadZipFile, ZipFile

from defusedxml import ElementTree as ET
from openpyxl import load_workbook
from pptx import Presentation

ERROR_TOKENS = frozenset({"#DIV/0!", "#REF!", "#VALUE!", "#N/A", "#NAME?", "#NUM!", "#NULL!"})
SPECIAL_TOKENS = frozenset({"NA", "N/A", "-", "--", "غير مفعل", "لا يوجد", "غير متاح", "مغلق", "معطل"})
INVERTED_STOP_HEADERS = frozenset({"غير متوقف", "العمل غير متوقف"})

_ARABIC_MAP = str.maketrans({
    "أ": "ا",
    "إ": "ا",
    "آ": "ا",
    "ٱ": "ا",
    "ة": "ه",
    "ى": "ي",
    "ـ": "",
})
_WS_RE = re.compile(r"\s+")
_DIACRITICS_RE = re.compile(r"[\u064B-\u065F\u0670]")
_SENSITIVE_HEADER_KEYWORDS = (
    "مسلسل",
    "تسلسل",
    "رقم الجهاز",
    "سعر",
    "القيمه",
    "تليفون",
    "هاتف",
    "موبايل",
    "الرقم القومي",
)


def normalize_arabic_label(text: str | None) -> str:
    """Normalize Arabic/English labels for deterministic alias and header matching."""
    if not text:
        return ""
    cleaned = _DIACRITICS_RE.sub("", str(text).strip())
    cleaned = cleaned.translate(_ARABIC_MAP)
    cleaned = _WS_RE.sub(" ", cleaned)
    return cleaned.strip().lower()


def is_sensitive_header(header: str) -> bool:
    """Flag column headers likely containing restricted asset IDs, procurement values, or PII."""
    norm = normalize_arabic_label(header)
    return any(key in norm for key in _SENSITIVE_HEADER_KEYWORDS)


@dataclass(frozen=True)
class ArchiveSafety:
    entry_count: int
    expanded_bytes: int
    has_encrypted_entries: bool
    has_vba_macros: bool
    has_external_links: bool
    has_pivot_tables: bool
    chart_count: int
    comment_count: int


def inspect_archive_safety(path: Path) -> ArchiveSafety:
    """Inspect OOXML ZIP container safely without extracting or executing content."""
    with ZipFile(path, "r") as zf:
        infos = zf.infolist()
        names = [info.filename for info in infos]
        has_external = any("externallink" in n.lower() for n in names)
        if not has_external:
            for info in infos:
                if info.filename.endswith(".rels"):
                    try:
                        root = ET.fromstring(zf.read(info), forbid_dtd=True)
                        for el in root.iter():
                            if el.get("TargetMode", "").lower() == "external":
                                has_external = True
                                break
                    except Exception:
                        pass
                    if has_external:
                        break
        return ArchiveSafety(
            entry_count=len(infos),
            expanded_bytes=sum(info.file_size for info in infos),
            has_encrypted_entries=any(bool(info.flag_bits & 1) for info in infos),
            has_vba_macros=any("vbaproject" in n.lower() for n in names),
            has_external_links=has_external,
            has_pivot_tables=any("pivottables/pivottable" in n.lower() for n in names),
            chart_count=sum(1 for n in names if "charts/chart" in n.lower() and n.endswith(".xml")),
            comment_count=sum(1 for n in names if "comments" in n.lower() and n.endswith(".xml")),
        )


def _xlsx_sheet_summary(ws_formula, ws_values, *, max_scan_rows: int = 350, max_scan_cols: int = 60) -> dict[str, Any]:
    """Compute sanitized structural metrics for one worksheet (never exports cell data values)."""
    formula_count = 0
    indirect_count = 0
    error_counts: Counter[str] = Counter()
    special_counts: Counter[str] = Counter()
    header_tokens: list[str] = []
    sensitive_headers: list[str] = []
    inverted_stop_header = False

    max_row = ws_formula.max_row or 0
    max_col = ws_formula.max_column or 0
    merged_count = len(ws_formula.merged_cells.ranges)

    for r_idx in range(1, min(max_row, max_scan_rows) + 1):
        row_texts: list[str] = []
        for c_idx in range(1, min(max_col, max_scan_cols) + 1):
            val = ws_formula.cell(r_idx, c_idx).value
            if val is None:
                continue
            if isinstance(val, str):
                s = val.strip()
                if s.startswith("="):
                    formula_count += 1
                    if "INDIRECT(" in s.upper():
                        indirect_count += 1
                elif s in ERROR_TOKENS:
                    error_counts[s] += 1
                elif s in SPECIAL_TOKENS:
                    special_counts[s] += 1
                elif r_idx <= 8:
                    row_texts.append(s)
        if r_idx <= 8 and row_texts:
            for t in row_texts:
                norm = normalize_arabic_label(t)
                if norm in INVERTED_STOP_HEADERS:
                    inverted_stop_header = True
                if is_sensitive_header(t) and t not in sensitive_headers:
                    sensitive_headers.append(t)
                if len(header_tokens) < 40 and len(t) <= 60:
                    header_tokens.append(t)

    cached_error_counts: Counter[str] = Counter()
    for row in ws_values.iter_rows(max_row=min(max_row, max_scan_rows), max_col=min(max_col, max_scan_cols), values_only=True):
        for val in row:
            if isinstance(val, str) and val.strip() in ERROR_TOKENS:
                cached_error_counts[val.strip()] += 1

    # Detect Critical Care section anchor row if present (read-only label match only)
    icu_anchor_row: int | None = None
    for r_idx in range(1, min(max_row, 520) + 1):
        first_cell = ws_formula.cell(r_idx, 1).value
        if isinstance(first_cell, str) and normalize_arabic_label(first_cell) in {"الرعايات", "بيان الرعايات"}:
            icu_anchor_row = r_idx
            break

    return {
        "sheet_index_name_normalized": normalize_arabic_label(ws_formula.title),
        "has_edge_whitespace": ws_formula.title != ws_formula.title.strip(),
        "state": ws_formula.sheet_state,
        "max_row": max_row,
        "max_col": max_col,
        "merged_cell_ranges": merged_count,
        "formula_count_scanned": formula_count,
        "indirect_formula_count_scanned": indirect_count,
        "formula_error_tokens": dict(error_counts),
        "cached_error_tokens": dict(cached_error_counts),
        "special_tokens": dict(special_counts),
        "icu_section_anchor_row": icu_anchor_row,
        "inverted_stop_header_detected": inverted_stop_header,
        "sensitive_header_count": len(sensitive_headers),
        "header_signature_sample": header_tokens[:20],
    }


def recognize_xlsx_template(sheets: list[dict[str, Any]], defined_names: list[str]) -> dict[str, Any]:
    """Deterministically classify an Excel workbook into an institutional template family."""
    norm_names = {s["sheet_index_name_normalized"] for s in sheets}
    hidden_norms = {s["sheet_index_name_normalized"] for s in sheets if s["state"] != "visible"}
    all_headers_norm = {
        normalize_arabic_label(h)
        for s in sheets
        for h in s.get("header_signature_sample", ())
    }
    defined_lower = {d.lower() for d in defined_names}

    # 1. Master Statistical Workbook (الإحصاء الأم)
    master_anchors = []
    if {"helper", "standered", "total"} & hidden_norms:
        master_anchors.append("hidden_template_or_helper_sheets")
    if {"monthdays", "monthname"} & defined_lower:
        master_anchors.append("master_defined_names")
    if any(s["icu_section_anchor_row"] is not None for s in sheets) and len(sheets) >= 3:
        master_anchors.append("multi_facility_icu_section_blocks")
    if any(s["indirect_formula_count_scanned"] > 0 for s in sheets):
        master_anchors.append("indirect_consolidation_sheet")
    if len(master_anchors) >= 2:
        return {"family": "master_statistical_workbook", "confidence": min(1.0, 0.4 + 0.2 * len(master_anchors)), "matched_anchors": master_anchors}

    # 2. Critical & Intermediate Care Analytical Workbook (تحليل الرعايات)
    cc_anchors = []
    if "قاعده البيانات" in norm_names:
        cc_anchors.append("database_flat_sheet")
    if "مراجعه البيانات" in norm_names:
        cc_anchors.append("reconciliation_audit_sheet")
    if "ملخص شهري" in norm_names:
        cc_anchors.append("monthly_summary_sheet")
    if "مقارنه الوحدات والترتيب" in norm_names:
        cc_anchors.append("facility_ranking_sheet")
    if {"نوع الرعايه", "اسره مفعله", "ايام العلاج"} <= all_headers_norm:
        cc_anchors.append("critical_care_canonical_columns")
    if len(cc_anchors) >= 2:
        return {"family": "critical_care_analysis", "confidence": min(1.0, 0.35 + 0.15 * len(cc_anchors)), "matched_anchors": cc_anchors}

    # 3. Hospital Medical Activity Analysis Workbook (تحليل أداء الأنشطة الطبية)
    act_anchors = []
    if "قوائم الانتظار" in norm_names:
        act_anchors.append("waiting_list_reconciliation_tab")
    if "مطابقه الاعطال" in norm_names:
        act_anchors.append("equipment_reconciliation_tab")
    if any("الاحصاء" in n for n in norm_names):
        act_anchors.append("master_extract_tab")
    if any("المتوسط الشهري" in h for h in all_headers_norm):
        act_anchors.append("historical_average_columns")
    if len(act_anchors) >= 2:
        return {"family": "medical_activity_analysis", "confidence": min(1.0, 0.35 + 0.2 * len(act_anchors)), "matched_anchors": act_anchors}

    # 4. Waiting-List Statistics (إحصائية قوائم الانتظار)
    wl_anchors = []
    if {"ما تم", "حالات الانتظار"} <= all_headers_norm:
        wl_anchors.append("completed_and_waiting_paired_columns")
    if any("قوائم الانتظار" in h for h in all_headers_norm) or any("احصائيه" in n for n in norm_names):
        wl_anchors.append("waiting_list_banner_or_sheet")
    if len(wl_anchors) >= 2:
        return {"family": "waiting_list_statistics", "confidence": 0.9, "matched_anchors": wl_anchors}

    # 5. Equipment Fault Register (الأعطال)
    eq_anchors = []
    if any("اسم الجهاز" in h for h in all_headers_norm):
        eq_anchors.append("equipment_name_column")
    if any("تاريخ العطل" in h for h in all_headers_norm):
        eq_anchors.append("fault_date_column")
    if any("يوجد بديل" in h or "يوجدبديل" in h for h in all_headers_norm):
        eq_anchors.append("backup_availability_column")
    if any("العمل متوقف" in h or "غير متوقف" in h or "العمل توقف" in h for h in all_headers_norm):
        eq_anchors.append("service_stoppage_column")
    if len(eq_anchors) >= 2:
        return {"family": "equipment_fault_register", "confidence": min(1.0, 0.35 + 0.2 * len(eq_anchors)), "matched_anchors": eq_anchors}

    return {"family": "unknown", "confidence": 0.0, "matched_anchors": []}


def _detect_xlsx_risks(sheets: list[dict[str, Any]], safety: ArchiveSafety, family: str) -> list[str]:
    risks: list[str] = []
    if safety.has_vba_macros:
        risks.append("vba_macros_present_block_execution")
    if safety.has_external_links:
        risks.append("external_links_present_block_resolution")
    if safety.has_encrypted_entries:
        risks.append("encrypted_archive_entries")
    if any(s["state"] != "visible" for s in sheets):
        risks.append("hidden_worksheets_present")
    if any(s["has_edge_whitespace"] for s in sheets):
        risks.append("sheet_name_edge_whitespace")
    if any(s["cached_error_tokens"] or s["formula_error_tokens"] for s in sheets):
        risks.append("spreadsheet_error_cells_present")
    if any(s["inverted_stop_header_detected"] for s in sheets):
        risks.append("inverted_boolean_stoppage_header_detected")
    if any(s["sensitive_header_count"] > 0 for s in sheets):
        risks.append("restricted_asset_or_pii_columns_detected")

    # Row-offset drift across facility sheets
    icu_rows = {s["icu_section_anchor_row"] for s in sheets if s["icu_section_anchor_row"] is not None}
    if len(icu_rows) > 1:
        risks.append("row_offset_drift_across_worksheets")

    # Column-count schema drift across visible multi-sheet workbooks
    visible_cols = {s["max_col"] for s in sheets if s["state"] == "visible" and s["max_row"] > 1}
    if len(visible_cols) > 2 and family in {"equipment_fault_register", "master_statistical_workbook"}:
        risks.append("multi_sheet_schema_drift")

    # Double-counting risk
    if family in {"master_statistical_workbook", "critical_care_analysis"}:
        risks.append("double_counting_risk_consolidated_and_detail_coexist")

    return sorted(set(risks))


def discover_file(path: Path) -> dict[str, Any]:
    """Profile one document non-destructively and return sanitized structural metadata only."""
    ext = path.suffix.lower()
    raw = path.read_bytes()
    digest = sha256(raw).hexdigest()
    base: dict[str, Any] = {
        "extension": ext,
        "size_bytes": len(raw),
        "sha256": digest,
        "sanitized_mode": True,
    }

    if ext == ".xlsx":
        safety = inspect_archive_safety(path)
        wb_f = load_workbook(path, read_only=False, data_only=False, keep_links=False)
        wb_v = load_workbook(path, read_only=True, data_only=True, keep_links=False)
        try:
            defined_names = sorted(wb_f.defined_names.keys())
            sheets = [
                _xlsx_sheet_summary(ws_f, ws_v)
                for ws_f, ws_v in zip(wb_f.worksheets, wb_v.worksheets, strict=True)
            ]
        finally:
            wb_f.close()
            wb_v.close()
        rec = recognize_xlsx_template(sheets, defined_names)
        risks = _detect_xlsx_risks(sheets, safety, rec["family"])
        return {
            **base,
            "template_recognition": rec,
            "safety": asdict(safety),
            "defined_names_count": len(defined_names),
            "sheet_count": len(sheets),
            "visible_sheet_count": sum(1 for s in sheets if s["state"] == "visible"),
            "hidden_sheet_count": sum(1 for s in sheets if s["state"] != "visible"),
            "risk_flags": risks,
            "sheets_structural_summary": [
                {
                    "state": s["state"],
                    "max_row": s["max_row"],
                    "max_col": s["max_col"],
                    "merged_cell_ranges": s["merged_cell_ranges"],
                    "formula_count_scanned": s["formula_count_scanned"],
                    "indirect_formula_count_scanned": s["indirect_formula_count_scanned"],
                    "cached_error_tokens": s["cached_error_tokens"],
                    "special_tokens": s["special_tokens"],
                    "icu_section_anchor_row": s["icu_section_anchor_row"],
                    "has_edge_whitespace": s["has_edge_whitespace"],
                    "inverted_stop_header_detected": s["inverted_stop_header_detected"],
                    "sensitive_header_count": s["sensitive_header_count"],
                }
                for s in sheets
            ],
        }

    if ext == ".docx":
        safety = inspect_archive_safety(path)
        ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
        with ZipFile(path, "r") as zf:
            root = ET.fromstring(zf.read("word/document.xml"), forbid_dtd=True)
            body = root.find("w:body", ns)
            tables = body.findall("w:tbl", ns) if body is not None else []
            paragraphs = body.findall("w:p", ns) if body is not None else []
            finding_categories = []
            for tr in root.findall(".//w:tr", ns):
                txt = normalize_arabic_label("".join(t.text for t in tr.findall(".//w:t", ns) if t.text))
                # Recognize both newly approved ("الملاحظات") and legacy historical ("السلبيات") headings
                for cat in (
                    "الملاحظات الهامة والعاجلة",
                    "الملاحظات المزمنة",
                    "الملاحظات الهامة وغير العاجلة",
                    "السلبيات هام وعاجل",
                    "السلبيات المزمنه",
                    "السلبيات هام وغير عاجل",
                    "الايجابيات",
                    "الإيجابيات",
                ):
                    if cat in txt and cat not in finding_categories:
                        finding_categories.append(cat)
        return {
            **base,
            "template_recognition": {
                "family": "institutional_word_report",
                "confidence": 0.95 if finding_categories else 0.7,
                "matched_anchors": ["word_body_tables", *([f"finding_categories:{len(finding_categories)}"] if finding_categories else [])],
            },
            "safety": asdict(safety),
            "paragraph_count": len(paragraphs),
            "table_count": len(tables),
            "finding_categories_detected": finding_categories,
            "risk_flags": ["vba_macros_present_block_execution"] if safety.has_vba_macros else [],
        }

    if ext == ".pptx":
        safety = inspect_archive_safety(path)
        prs = Presentation(str(path))
        chart_types: Counter[str] = Counter()
        table_count = 0
        for slide in prs.slides:
            for shape in slide.shapes:
                if shape.has_chart:
                    chart_types[str(shape.chart.chart_type)] += 1
                if shape.has_table:
                    table_count += 1
        return {
            **base,
            "template_recognition": {
                "family": "institutional_pptx_deck",
                "confidence": 0.95 if chart_types else 0.75,
                "matched_anchors": ["widescreen_deck", f"charts:{sum(chart_types.values())}", f"tables:{table_count}"],
            },
            "safety": asdict(safety),
            "slide_count": len(prs.slides),
            "slide_width_inches": round(prs.slide_width.inches, 2),
            "slide_height_inches": round(prs.slide_height.inches, 2),
            "table_count": table_count,
            "chart_types": dict(chart_types),
            "risk_flags": ["vba_macros_present_block_execution"] if safety.has_vba_macros else [],
        }

    if ext == ".pdf":
        pages = len(re.findall(rb"/Type\s*/Page\b(?!s)", raw))
        return {
            **base,
            "template_recognition": {
                "family": "institutional_pdf_report",
                "confidence": 0.85 if pages > 0 else 0.5,
                "matched_anchors": [f"pdf_pages:{pages}"],
            },
            "approx_page_count": pages,
            "risk_flags": [],
        }

    return {
        **base,
        "template_recognition": {"family": "unknown", "confidence": 0.0, "matched_anchors": []},
        "risk_flags": ["unsupported_file_extension"],
    }


def discover_directory(directory: Path) -> dict[str, Any]:
    """Scan all files in a directory and return a sanitized structural discovery catalog."""
    entries = []
    for idx, p in enumerate(sorted(directory.iterdir()), 1):
        if not p.is_file():
            continue
        try:
            profile = discover_file(p)
        except (BadZipFile, OSError, ValueError) as exc:
            profile = {
                "extension": p.suffix.lower(),
                "size_bytes": p.stat().st_size,
                "sanitized_mode": True,
                "error": type(exc).__name__,
                "template_recognition": {"family": "unknown", "confidence": 0.0, "matched_anchors": []},
                "risk_flags": ["unreadable_or_corrupt_file"],
            }
        # Never leak raw institutional filenames in sanitized catalog output; assign deterministic DOC index
        entries.append({"document_index": f"DOC-{idx:02d}", **profile})

    family_counts = Counter(e["template_recognition"]["family"] for e in entries)
    return {
        "schema_version": "1.0",
        "sanitized_mode": True,
        "file_count": len(entries),
        "template_family_counts": dict(family_counts),
        "documents": entries,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Non-destructive sanitized institutional source profiler.")
    parser.add_argument("target", type=Path, help="Path to a single file or directory to inspect (read-only).")
    parser.add_argument("--output", type=Path, default=None, help="Optional JSON output path.")
    args = parser.parse_args(argv)

    if not args.target.exists():
        print(f"Target not found: {args.target}", file=sys.stderr)
        return 2

    result = discover_directory(args.target) if args.target.is_dir() else discover_file(args.target)
    payload = json.dumps(result, ensure_ascii=False, indent=2)
    if args.output is not None:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(payload, encoding="utf-8")
    else:
        print(payload)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
