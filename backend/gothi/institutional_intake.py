"""Hardened institutional Excel intake, template recognition, and anchor-based extraction.

Isolated from legacy backend/gothi/intake.py so /v1 synthetic upload bounds remain
unchanged while /v2 institutional workflows safely process multi-sheet, merged-header,
formula-bearing workbooks with strict security, memory, and execution-time guards.
"""

from __future__ import annotations

import json
import math
import re
from collections import Counter
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from hashlib import sha256
from io import BytesIO
from time import monotonic
from typing import Any, Literal
from uuid import uuid4
from xml.etree.ElementTree import ParseError
from zipfile import BadZipFile, ZIP_DEFLATED, ZIP_STORED, ZipFile
from zlib import error as ZlibError

from defusedxml import ElementTree as ET
from defusedxml.common import DefusedXmlException
from openpyxl import load_workbook
from openpyxl.utils import get_column_letter
from openpyxl.utils.exceptions import InvalidFileException

from .audit import record
from .identity import AccessError, User
from .institutional_registry import (
    ensure_reporting_period,
    granted_facility_ids,
    normalize_arabic,
    resolve_entity_alias,
    specialty_lookup_map,
)

ValueState = Literal[
    "observed",
    "reported_zero",
    "missing",
    "not_applicable",
    "inactive_capacity",
    "zero_denominator",
    "spreadsheet_error",
    "unresolved_mapping",
    "invalid",
]
RowGrain = Literal[
    "specialty_detail",
    "department_total",
    "facility_total",
    "reporting_group_total",
    "consolidated_network",
]

ERROR_TOKENS = frozenset({"#DIV/0!", "#REF!", "#VALUE!", "#N/A", "#NAME?", "#NUM!", "#NULL!"})
NA_TOKENS = frozenset({"na", "n/a", "غير متوفر", "لا يوجد", "غير متاح"})
INACTIVE_TOKENS = frozenset({"غير مفعل", "غير مفعله", "مغلق", "معطل"})
ZERO_DENOM_TOKENS = frozenset({"-", "--", "—"})
SUBTOTAL_LABELS = frozenset({"الاجمالي", "اجمالي الوحده", "المجموع", "اجمالي القسم", "اجمالي المجموعه"})

ARABIC_MONTH_TO_NUM = {
    "يناير": 1, "فبراير": 2, "مارس": 3, "ابريل": 4, "مايو": 5, "يونيو": 6,
    "يوليو": 7, "اغسطس": 8, "سبتمبر": 9, "اكتوبر": 10, "نوفمبر": 11, "ديسمبر": 12,
}

_DISALLOWED_PART_KEYWORDS = (
    "vbaproject",
    "activex",
    "oleobject",
    "embeddings/",
    "externallink",
    "ctrlprops/",
    "macrosheets/",
)


@dataclass(frozen=True)
class IntakeLimits:
    """Bounded, configurable resource limits for institutional Excel intake."""

    max_bytes: int = 25 * 1024 * 1024
    max_expanded_bytes: int = 150 * 1024 * 1024
    max_entries: int = 256
    max_sheets: int = 64
    max_rows_per_sheet: int = 5000
    max_cols_per_sheet: int = 128
    max_cells_scanned: int = 250_000
    parse_timeout_seconds: float = 15.0


class InstitutionalIntakeError(ValueError):
    def __init__(self, code: str, message: str, status: int = 422):
        super().__init__(message)
        self.code = code
        self.status = status


@dataclass(frozen=True)
class SafetyReport:
    entry_count: int
    expanded_bytes: int
    sheet_count: int
    visible_sheet_count: int
    hidden_sheet_count: int
    has_formulas: bool
    warnings: tuple[str, ...]


def _check_deadline(deadline: float) -> None:
    if monotonic() > deadline:
        raise InstitutionalIntakeError(
            "intake_timeout",
            "Workbook parsing exceeded the configured execution time limit.",
            408,
        )


def validate_ooxml_archive(content: bytes, limits: IntakeLimits, deadline: float) -> dict[str, Any]:
    """Strict OOXML ZIP security preflight: zero macros, external links, DTDs, or ZIP bombs."""
    if not content:
        raise InstitutionalIntakeError("empty_file", "Uploaded workbook is empty.", 422)
    if len(content) > limits.max_bytes:
        raise InstitutionalIntakeError(
            "file_too_large",
            f"Workbook exceeds the maximum size of {limits.max_bytes // (1024 * 1024)} MiB.",
            413,
        )

    try:
        with ZipFile(BytesIO(content), "r") as zf:
            infos = zf.infolist()
            if len(infos) == 0 or len(infos) > limits.max_entries:
                raise InstitutionalIntakeError(
                    "archive_entry_limit",
                    f"Archive entry count ({len(infos)}) exceeds the limit ({limits.max_entries}).",
                    422,
                )
            names = [i.filename for i in infos]
            if len(names) != len(set(names)):
                raise InstitutionalIntakeError("malformed_archive", "Duplicate entries detected in archive.", 422)

            expanded = 0
            sheet_parts = 0
            for info in infos:
                _check_deadline(deadline)
                low = info.filename.lower()
                if ".." in info.filename or info.filename.startswith(("/", "\\")):
                    raise InstitutionalIntakeError("malformed_archive", "Unsafe archive entry path detected.", 422)
                if info.flag_bits & 1:
                    raise InstitutionalIntakeError("encrypted_archive_prohibited", "Encrypted or password-protected workbooks are prohibited.", 422)
                if info.compress_type not in {ZIP_STORED, ZIP_DEFLATED}:
                    raise InstitutionalIntakeError("unsupported_compression", "Archive uses an unsupported ZIP compression codec.", 422)
                if any(bad in low for bad in _DISALLOWED_PART_KEYWORDS):
                    raise InstitutionalIntakeError(
                        "unsafe_workbook_content",
                        "Workbooks containing macros, external links, ActiveX, or embedded objects are prohibited.",
                        422,
                    )
                if re.fullmatch(r"xl/worksheets/sheet[1-9][0-9]*\.xml", low):
                    sheet_parts += 1

                with zf.open(info) as member:
                    blob = member.read(limits.max_expanded_bytes - expanded + 1)
                expanded += len(blob)
                if expanded > limits.max_expanded_bytes:
                    raise InstitutionalIntakeError(
                        "archive_expansion_limit",
                        "Decompressed workbook exceeds the safe expanded-size limit.",
                        422,
                    )
                if low.endswith((".xml", ".rels")):
                    root = ET.fromstring(blob, forbid_dtd=True)
                    for el in root.iter():
                        tag = el.tag.rpartition("}")[2].lower()
                        ct = el.get("ContentType", "").lower()
                        tm = el.get("TargetMode", "").lower()
                        if (
                            tag in {"externallink", "oleobject", "control"}
                            or tm == "external"
                            or "macroenabled" in ct
                            or "vbaproject" in ct
                        ):
                            raise InstitutionalIntakeError(
                                "unsafe_workbook_content",
                                "Workbook declares prohibited external links, macros, or embedded controls.",
                                422,
                            )
            if sheet_parts == 0 or sheet_parts > limits.max_sheets:
                raise InstitutionalIntakeError(
                    "sheet_limit_exceeded",
                    f"Workbook sheet count ({sheet_parts}) is outside allowed bounds (1..{limits.max_sheets}).",
                    422,
                )
            return {"entry_count": len(infos), "expanded_bytes": expanded, "sheet_parts": sheet_parts}
    except InstitutionalIntakeError:
        raise
    except (BadZipFile, DefusedXmlException, ParseError, ZlibError, OSError, ValueError):
        raise InstitutionalIntakeError(
            "malformed_archive",
            "Upload is not a valid, safe OOXML (.xlsx) workbook.",
            422,
        ) from None


def _classify_cell_value(
    raw_val: Any,
    cached_val: Any,
    *,
    is_error_cell: bool,
    is_ratio_metric: bool = False,
) -> tuple[float | None, ValueState, str | None, str | None, list[str]]:
    """Deterministically classify a cell preserving formula vs cached semantics.

    CRITICAL: A formula cell whose cached value is None is NEVER coerced to 0!
    """
    quality: list[str] = []
    formula_text: str | None = None
    effective = raw_val

    if isinstance(raw_val, str) and raw_val.strip().startswith("="):
        formula_text = raw_val.strip()
        effective = cached_val
        if cached_val is None:
            quality.append("missing_formula_cache")
            return None, "missing", None, formula_text, quality

    if is_error_cell:
        token = str(effective).strip() if effective is not None else "#ERROR!"
        quality.append("spreadsheet_error_cell")
        return None, "spreadsheet_error", token, formula_text, quality

    if effective is None:
        return None, "missing", None, formula_text, quality

    if isinstance(effective, bool):
        quality.append("invalid_boolean_in_numeric")
        return None, "invalid", str(effective), formula_text, quality

    if isinstance(effective, (int, float)):
        if math.isnan(effective) or math.isinf(effective):
            quality.append("non_finite_number")
            return None, "invalid", str(effective), formula_text, quality
        num = float(effective)
        if num < 0:
            quality.append("negative_value")
            return None, "invalid", str(effective), formula_text, quality
        if num == 0.0:
            return 0.0, "reported_zero", "0", formula_text, quality
        return num, "observed", str(effective), formula_text, quality

    text = str(effective).strip()
    if not text:
        return None, "missing", None, formula_text, quality
    if text in ERROR_TOKENS:
        quality.append("spreadsheet_error_cell")
        return None, "spreadsheet_error", text, formula_text, quality

    norm = normalize_arabic(text)
    if norm in NA_TOKENS:
        return None, "not_applicable", text, formula_text, quality
    if norm in INACTIVE_TOKENS:
        return None, "inactive_capacity", text, formula_text, quality
    if text in ZERO_DENOM_TOKENS:
        if is_ratio_metric:
            return None, "zero_denominator", text, formula_text, quality
        return None, "not_applicable", text, formula_text, quality

    # Numeric string parsing (e.g., "248" or "12.5")
    try:
        num = float(text.replace(",", ""))
        if math.isnan(num) or math.isinf(num):
            quality.append("non_finite_number")
            return None, "invalid", text, formula_text, quality
        if num < 0:
            quality.append("negative_value")
            return None, "invalid", text, formula_text, quality
        return (0.0, "reported_zero", text, formula_text, quality) if num == 0.0 else (num, "observed", text, formula_text, quality)
    except ValueError:
        quality.append("invalid_numeric_text")
        return None, "invalid", text, formula_text, quality


def _unmerge_value(ws, row: int, col: int) -> Any:
    """Read effective header value from a merged cell range without modifying worksheet."""
    val = ws.cell(row, col).value
    if val is not None:
        return val
    for rng in ws.merged_cells.ranges:
        if rng.min_row <= row <= rng.max_row and rng.min_col <= col <= rng.max_col:
            return ws.cell(rng.min_row, rng.min_col).value
    return None


def _recognize_template(wb_f) -> dict[str, Any]:
    """Deterministically recognize workbook template family from anchors and headers."""
    norm_titles = {normalize_arabic(ws.title) for ws in wb_f.worksheets}
    hidden_norms = {normalize_arabic(ws.title) for ws in wb_f.worksheets if ws.sheet_state != "visible"}
    defined_lower = {k.lower() for k in wb_f.defined_names.keys()}

    # Scan top headers & ICU anchor across worksheets
    has_icu_anchor = False
    has_indirect = False
    top_headers: set[str] = set()
    for ws in wb_f.worksheets:
        max_r = min(ws.max_row or 0, 520)
        max_c = min(ws.max_column or 0, 48)
        for r in range(1, min(max_r, 10) + 1):
            for c in range(1, min(max_c, 25) + 1):
                v = ws.cell(r, c).value
                if isinstance(v, str):
                    if v.strip().startswith("=") and "INDIRECT(" in v.upper():
                        has_indirect = True
                    elif len(v.strip()) <= 60:
                        top_headers.add(normalize_arabic(v))
        for r in range(1, max_r + 1):
            v1 = ws.cell(r, 1).value
            if isinstance(v1, str) and normalize_arabic(v1) in {"الرعايات", "بيان الرعايات"}:
                has_icu_anchor = True
                break

    # 1. Master Statistical Workbook
    master_anchors = []
    if {"helper", "standered", "total"} & hidden_norms:
        master_anchors.append("hidden_helper_or_template_sheets")
    if {"monthdays", "monthname"} & defined_lower:
        master_anchors.append("master_defined_names")
    if has_icu_anchor and len(wb_f.worksheets) >= 2:
        master_anchors.append("critical_care_section_anchors")
    if has_indirect:
        master_anchors.append("indirect_consolidation_formulas")
    if len(master_anchors) >= 2 or (has_icu_anchor and "قاعده البيانات" not in norm_titles):
        return {
            "family": "master_statistical_workbook",
            "confidence": min(1.0, 0.5 + 0.15 * len(master_anchors)),
            "matched_anchors": master_anchors,
        }

    # 2. Critical Care Analytical Workbook
    cc_anchors = []
    if "قاعده البيانات" in norm_titles:
        cc_anchors.append("database_flat_sheet")
    if "مراجعه البيانات" in norm_titles:
        cc_anchors.append("reconciliation_audit_sheet")
    if "ملخص شهري" in norm_titles:
        cc_anchors.append("monthly_summary_sheet")
    if {"نوع الرعايه", "اسره مفعله", "ايام العلاج"} <= top_headers:
        cc_anchors.append("critical_care_canonical_headers")
    if len(cc_anchors) >= 2:
        return {
            "family": "critical_care_analysis",
            "confidence": min(1.0, 0.4 + 0.15 * len(cc_anchors)),
            "matched_anchors": cc_anchors,
        }

    # 3. Waiting Lists
    if {"ما تم", "حالات الانتظار"} <= top_headers:
        return {"family": "waiting_list_statistics", "confidence": 0.9, "matched_anchors": ["completed_and_waiting_headers"]}

    # 4. Equipment Faults
    if any("اسم الجهاز" in h for h in top_headers) and any("تاريخ العطل" in h for h in top_headers):
        return {"family": "equipment_fault_register", "confidence": 0.9, "matched_anchors": ["equipment_fault_headers"]}

    return {"family": "unknown", "confidence": 0.0, "matched_anchors": []}


def _sheet_has_indirect(ws) -> bool:
    for r in range(1, min(ws.max_row or 0, 25) + 1):
        for c in range(1, min(ws.max_column or 0, 25) + 1):
            v = ws.cell(r, c).value
            if isinstance(v, str) and v.strip().startswith("=") and "INDIRECT(" in v.upper():
                return True
    return False


def _detect_master_cc_columns(ws, anchor_row: int, max_col: int) -> tuple[int, list[dict[str, Any]]]:
    """Dynamically map merged 4-row Critical Care header block beneath anchor_row.

    Never hardcodes column letters or row offsets.
    """
    # Find header tier row containing 'الرعايات المتوسطة' and/or 'الرعايات المركزة'
    care_row = None
    for r in range(anchor_row, min(anchor_row + 10, (ws.max_row or 0) + 1)):
        for c in range(1, max_col + 1):
            txt = normalize_arabic(_unmerge_value(ws, r, c))
            if any(
                tok in txt
                for tok in ("الرعايات المتوسطه", "الرعايات المركزه", "الرعايه المتوسطه", "العنايه المركزه")
            ):
                care_row = r
                break
        if care_row is not None:
            break
    if care_row is None:
        return anchor_row + 1, []

    # Determine data start row (first row below header labels where col 1 is a specialty or header ends)
    header_end_row = care_row
    for r in range(care_row + 1, min(care_row + 6, (ws.max_row or 0) + 1)):
        row_norms = [normalize_arabic(_unmerge_value(ws, r, c)) for c in range(2, max_col + 1)]
        if any(tok in row_norms for tok in ("مفعله", "غير مفعله", "مجاني", "نفقه", "تامين", "نقدي", "الاجمالي")):
            header_end_row = r
        else:
            # Stop if we hit a row with care specialty label in col 1
            c1 = normalize_arabic(ws.cell(r, 1).value)
            if c1 and ("رعايه" in c1 or c1 in SUBTOTAL_LABELS):
                break

    col_specs: list[dict[str, Any]] = []
    cov_map = {"مجاني": "FREE", "نفقه": "STATE_EXPENSE", "تامين": "INSURANCE", "نقدي": "CASH"}

    for c in range(2, max_col + 1):
        care_lbl = normalize_arabic(_unmerge_value(ws, care_row, c))
        if "متوسطه" in care_lbl:
            care_type = "intermediate"
        elif "مركزه" in care_lbl:
            care_type = "intensive"
        else:
            continue

        # Gather subheader stack from care_row+1..header_end_row
        stack = [normalize_arabic(_unmerge_value(ws, r, c)) for r in range(care_row + 1, header_end_row + 1)]
        joined = " | ".join(s for s in stack if s)
        leaf = stack[-1] if stack else ""

        if "غير مفعله" in joined or leaf == "غير مفعله":
            col_specs.append({"col": c, "care_type": care_type, "metric_key": "inactive_beds", "coverage_code": None})
        elif "مفعله" in joined or leaf == "مفعله":
            col_specs.append({"col": c, "care_type": care_type, "metric_key": "active_beds", "coverage_code": None})
        else:
            # Metric group: admissions, alive discharges, deaths, treatment days
            metric = None
            if "دخول" in joined:
                metric = "admissions"
            elif "احياء" in joined or "خروج احياء" in joined:
                metric = "discharges_alive"
            elif "وفيات" in joined:
                metric = "deaths"
            elif "ايام العلاج" in joined:
                metric = "treatment_days"
            if metric is None:
                continue
            if leaf in cov_map:
                col_specs.append({"col": c, "care_type": care_type, "metric_key": metric, "coverage_code": cov_map[leaf]})
            elif leaf == "الاجمالي":
                col_specs.append({"col": c, "care_type": care_type, "metric_key": f"{metric}_total", "coverage_code": None})

    return header_end_row + 1, col_specs


def preflight_workbook(
    db: Any,
    content: bytes,
    *,
    limits: IntakeLimits | None = None,
) -> dict[str, Any]:
    """Ephemeral, read-only container safety check, template recognition, and alias preview."""
    lim = limits or IntakeLimits()
    deadline = monotonic() + lim.parse_timeout_seconds
    zip_stats = validate_ooxml_archive(content, lim, deadline)

    try:
        wb_f = load_workbook(BytesIO(content), read_only=False, data_only=False, keep_links=False)
    except (InvalidFileException, BadZipFile, OSError, ValueError, KeyError) as exc:
        raise InstitutionalIntakeError("unreadable_workbook", f"Workbook could not be opened safely: {type(exc).__name__}", 422) from None

    try:
        _check_deadline(deadline)
        rec = _recognize_template(wb_f)
        family = rec["family"]
        sheets_preview = []
        warnings: list[str] = []
        unresolved_aliases: list[str] = []
        has_formulas = False

        for ws in wb_f.worksheets:
            _check_deadline(deadline)
            max_r = ws.max_row or 0
            max_c = ws.max_column or 0
            if max_r > lim.max_rows_per_sheet or max_c > lim.max_cols_per_sheet:
                warnings.append(f"sheet_bounds_warning:{ws.title.strip()}")

            is_hidden = ws.sheet_state != "visible"
            norm_title = normalize_arabic(ws.title)
            has_indirect = _sheet_has_indirect(ws)
            role = "detail_sheet"
            if is_hidden:
                role = "hidden_helper_or_template"
                warnings.append("hidden_worksheets_present")
            elif has_indirect or norm_title in {"اكتوبر", "الاجمالي", "ملخص شهري", "مقارنه الوحدات والترتيب", "مراجعه البيانات", "ملاحظات اكتوبر", "sheet13"}:
                role = "consolidated_or_summary"
            elif family == "critical_care_analysis" and norm_title == "قاعده البيانات":
                role = "flat_database_sheet"

            fac_id, grp_id, err = (None, None, None)
            if role == "detail_sheet" and family == "master_statistical_workbook":
                fac_id, grp_id, err = resolve_entity_alias(db, ws.title, source_family=family)
                if err:
                    unresolved_aliases.append(ws.title.strip())

            # Quick formula scan
            formula_hits = 0
            for r in range(1, min(max_r, 60) + 1):
                for c in range(1, min(max_c, 48) + 1):
                    v = ws.cell(r, c).value
                    if isinstance(v, str) and v.strip().startswith("="):
                        formula_hits += 1
            if formula_hits:
                has_formulas = True

            if ws.title != ws.title.strip():
                warnings.append("sheet_name_edge_whitespace")

            sheets_preview.append({
                "sheet_name": ws.title,
                "state": ws.sheet_state,
                "role": role,
                "max_row": max_r,
                "max_col": max_c,
                "merged_ranges": len(ws.merged_cells.ranges),
                "resolved_facility_id": fac_id,
                "resolved_reporting_group_id": grp_id,
                "alias_status": "resolved" if (fac_id or grp_id) else (err or "not_applicable"),
            })

        return {
            "sha256": sha256(content).hexdigest(),
            "size_bytes": len(content),
            "template_recognition": rec,
            "safety": {
                **zip_stats,
                "sheet_count": len(wb_f.worksheets),
                "visible_sheet_count": sum(1 for s in wb_f.worksheets if s.sheet_state == "visible"),
                "hidden_sheet_count": sum(1 for s in wb_f.worksheets if s.sheet_state != "visible"),
                "has_formulas": has_formulas,
            },
            "warnings": sorted(set(warnings)),
            "unresolved_aliases": sorted(set(unresolved_aliases)),
            "sheets": sheets_preview,
        }
    finally:
        wb_f.close()


def _extract_master_observations(
    db: Any,
    wb_f,
    wb_v,
    *,
    period_key: str,
    spec_map: dict[str, str],
    allowed_facilities: set[str],
    is_admin: bool,
    limits: IntakeLimits,
    deadline: float,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Anchor-based extraction of Section 18 (الرعايات) from Master Statistical Workbook."""
    extracted: list[dict[str, Any]] = []
    skipped_sheets: list[dict[str, str]] = []
    cells_scanned = 0
    seen_keys: set[tuple] = set()

    for ws_f, ws_v in zip(wb_f.worksheets, wb_v.worksheets, strict=True):
        _check_deadline(deadline)
        if ws_f.sheet_state != "visible":
            skipped_sheets.append({"sheet": ws_f.title, "reason": "hidden_worksheet_excluded"})
            continue
        if _sheet_has_indirect(ws_f) or normalize_arabic(ws_f.title) in {"اكتوبر", "الاجمالي", "sheet13"}:
            skipped_sheets.append({"sheet": ws_f.title, "reason": "consolidated_or_working_sheet_excluded"})
            continue

        max_r = min(ws_f.max_row or 0, limits.max_rows_per_sheet)
        max_c = min(ws_f.max_column or 0, limits.max_cols_per_sheet)

        # Locate Critical Care anchor row dynamically (no fixed row numbers!)
        anchor_row = None
        for r in range(1, max_r + 1):
            v1 = ws_f.cell(r, 1).value
            if isinstance(v1, str) and normalize_arabic(v1) in {"الرعايات", "بيان الرعايات"}:
                anchor_row = r
                break
        if anchor_row is None:
            skipped_sheets.append({"sheet": ws_f.title, "reason": "no_critical_care_anchor"})
            continue

        fac_id, grp_id, alias_err = resolve_entity_alias(db, ws_f.title, source_family="master_statistical_workbook")
        if fac_id and not is_admin and fac_id not in allowed_facilities:
            raise AccessError(403, "facility_scope_denied", f"Unauthorized facility in workbook: '{ws_f.title.strip()}'.")

        data_start_row, col_specs = _detect_master_cc_columns(ws_f, anchor_row, max_c)
        if not col_specs:
            skipped_sheets.append({"sheet": ws_f.title, "reason": "unrecognized_critical_care_header"})
            continue

        # Track detail sums for vertical subtotal checksum verification
        detail_sums: dict[tuple[str, str, str | None], float] = Counter()

        for r in range(data_start_row, max_r + 1):
            _check_deadline(deadline)
            raw_spec_label = ws_f.cell(r, 1).value
            if raw_spec_label is None or not str(raw_spec_label).strip():
                continue
            norm_spec = normalize_arabic(str(raw_spec_label))
            # Stop if we reach the next section banner (e.g., الحضانات)
            if norm_spec in {"الحضانات", "الاشعه", "المعامل"} or norm_spec.startswith("اجمالي الاسره غير"):
                break

            is_subtotal = norm_spec in SUBTOTAL_LABELS
            row_grain: RowGrain = "facility_total" if is_subtotal else "specialty_detail"
            spec_code = None if is_subtotal else spec_map.get(norm_spec)

            for spec in col_specs:
                c = spec["col"]
                cells_scanned += 1
                if cells_scanned > limits.max_cells_scanned:
                    raise InstitutionalIntakeError("cell_scan_limit", "Workbook exceeded maximum scanned cell limit.", 422)

                cell_f = ws_f.cell(r, c)
                cell_v = ws_v.cell(r, c)
                is_err = (cell_f.data_type == "e") or (cell_v.data_type == "e")
                num, vstate, raw_txt, formula_txt, qcodes = _classify_cell_value(
                    cell_f.value, cell_v.value, is_error_cell=is_err
                )

                if alias_err:
                    vstate = "unresolved_mapping"
                    qcodes.append(alias_err)
                elif not is_subtotal and spec_code is None:
                    vstate = "unresolved_mapping"
                    qcodes.append("unknown_specialty_label")

                # Duplicate key check within batch
                dedup_key = (
                    period_key, fac_id or ws_f.title, spec["care_type"],
                    spec_code or norm_spec, spec["coverage_code"], spec["metric_key"], row_grain,
                )
                if dedup_key in seen_keys:
                    qcodes.append("duplicate_observation")
                    vstate = "invalid"
                    num = None
                else:
                    seen_keys.add(dedup_key)

                # Subtotal vertical checksum verification
                sum_key = (spec["care_type"], spec["metric_key"], spec["coverage_code"])
                if not is_subtotal and num is not None and vstate in {"observed", "reported_zero"}:
                    detail_sums[sum_key] += num
                elif is_subtotal and num is not None and vstate in {"observed", "reported_zero"}:
                    expected_sum = detail_sums.get(sum_key, 0.0)
                    if abs(num - expected_sum) > 1e-6:
                        qcodes.append("subtotal_checksum_mismatch")

                if vstate in {"spreadsheet_error", "unresolved_mapping", "invalid"}:
                    val_status = "quarantined"
                elif qcodes or vstate == "missing":
                    val_status = "warning"
                else:
                    val_status = "valid"

                extracted.append({
                    "period_key": period_key,
                    "facility_id": fac_id,
                    "reporting_group_id": grp_id,
                    "sheet_name": ws_f.title,
                    "row_index": r,
                    "col_index": c,
                    "cell_ref": f"{get_column_letter(c)}{r}",
                    "domain_code": "critical_care",
                    "care_type": spec["care_type"],
                    "service_code": "CRITICAL_CARE",
                    "specialty_code": spec_code,
                    "coverage_code": spec["coverage_code"],
                    "metric_key": spec["metric_key"],
                    "row_grain": row_grain,
                    "raw_text": raw_txt,
                    "formula_text": formula_txt,
                    "cached_numeric": num,
                    "value_state": vstate,
                    "is_subtotal": is_subtotal,
                    "validation_status": val_status,
                    "quality_codes": sorted(set(qcodes)),
                })

            if is_subtotal:
                break

    return extracted, {"skipped_sheets": skipped_sheets, "cells_scanned": cells_scanned}


def _extract_critical_care_analysis_observations(
    db: Any,
    wb_f,
    wb_v,
    *,
    default_period_key: str,
    spec_map: dict[str, str],
    allowed_facilities: set[str],
    is_admin: bool,
    limits: IntakeLimits,
    deadline: float,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Extract normalized observations from قاعدة البيانات in Critical Care Analytical Workbook."""
    target_pair = None
    skipped_sheets: list[dict[str, str]] = []
    for ws_f, ws_v in zip(wb_f.worksheets, wb_v.worksheets, strict=True):
        if normalize_arabic(ws_f.title) == "قاعده البيانات":
            target_pair = (ws_f, ws_v)
        else:
            skipped_sheets.append({"sheet": ws_f.title, "reason": "derived_or_summary_sheet_excluded"})
    if target_pair is None:
        raise InstitutionalIntakeError("missing_database_sheet", "Expected 'قاعدة البيانات' sheet in Critical Care workbook.", 422)

    ws_f, ws_v = target_pair
    max_r = min(ws_f.max_row or 0, limits.max_rows_per_sheet)
    max_c = min(ws_f.max_column or 0, limits.max_cols_per_sheet)

    # Locate header row dynamically (rows 1..5)
    hdr_row = None
    col_map: dict[str, int] = {}
    for r in range(1, min(max_r, 5) + 1):
        row_hdrs = {normalize_arabic(ws_f.cell(r, c).value): c for c in range(1, max_c + 1) if ws_f.cell(r, c).value is not None}
        if "الوحده" in row_hdrs and "التخصص" in row_hdrs:
            hdr_row = r
            col_map = row_hdrs
            break
    if hdr_row is None:
        raise InstitutionalIntakeError("header_mismatch", "Could not locate canonical headers in 'قاعدة البيانات'.", 422)

    metric_headers = [
        ("اسره مفعله", "active_beds", None, False),
        ("اسره غير مفعله", "inactive_beds", None, False),
        ("دخول مجاني", "admissions", "FREE", False),
        ("دخول نفقه", "admissions", "STATE_EXPENSE", False),
        ("دخول تامين", "admissions", "INSURANCE", False),
        ("دخول نقدي", "admissions", "CASH", False),
        ("اجمالي الدخول", "admissions_total", None, False),
        ("خروج احياء", "discharges_alive_total", None, False),
        ("وفيات", "deaths_total", None, False),
        ("اجمالي الخروج", "discharges_total", None, False),
        ("ايام العلاج", "treatment_days_total", None, False),
    ]

    default_year = int(default_period_key.split("-")[0])
    extracted: list[dict[str, Any]] = []
    cells_scanned = 0
    seen_keys: set[tuple] = set()

    for r in range(hdr_row + 1, max_r + 1):
        _check_deadline(deadline)
        unit_val = ws_f.cell(r, col_map["الوحده"]).value
        spec_val = ws_f.cell(r, col_map["التخصص"]).value
        if unit_val is None and spec_val is None:
            continue

        # Multi-period support: resolve Arabic month column if present
        row_period = default_period_key
        if "الشهر" in col_map:
            m_raw = ws_f.cell(r, col_map["الشهر"]).value
            if m_raw is not None:
                m_norm = normalize_arabic(str(m_raw))
                if m_norm in ARABIC_MONTH_TO_NUM:
                    row_period = f"{default_year:04d}-{ARABIC_MONTH_TO_NUM[m_norm]:02d}"
                    ensure_reporting_period(db, row_period)
                elif re.fullmatch(r"20\d{2}-(0[1-9]|1[0-2])", str(m_raw).strip()):
                    row_period = str(m_raw).strip()
                    ensure_reporting_period(db, row_period)

        fac_id, grp_id, alias_err = resolve_entity_alias(db, str(unit_val or ""), source_family="critical_care_analysis")
        if fac_id and not is_admin and fac_id not in allowed_facilities:
            raise AccessError(403, "facility_scope_denied", f"Unauthorized facility in workbook: '{unit_val}'.")

        care_raw = normalize_arabic(ws_f.cell(r, col_map.get("نوع الرعايه", 0)).value) if "نوع الرعايه" in col_map else ""
        care_type: str | None = "intensive" if "مركزه" in care_raw else ("intermediate" if "متوسطه" in care_raw else None)

        norm_spec = normalize_arabic(str(spec_val or ""))
        is_subtotal = norm_spec in SUBTOTAL_LABELS
        row_grain: RowGrain = "facility_total" if is_subtotal else "specialty_detail"
        spec_code = None if is_subtotal else spec_map.get(norm_spec)

        # Check active_beds to detect inactive_capacity on 0-active-bed rows
        active_val = ws_v.cell(r, col_map["اسره مفعله"]).value if "اسره مفعله" in col_map else None
        inactive_val = ws_v.cell(r, col_map["اسره غير مفعله"]).value if "اسره غير مفعله" in col_map else None
        is_inactive_only = (active_val == 0) and isinstance(inactive_val, (int, float)) and inactive_val > 0

        for h_norm, metric_key, cov_code, is_ratio in metric_headers:
            if h_norm not in col_map:
                continue
            c = col_map[h_norm]
            cells_scanned += 1
            if cells_scanned > limits.max_cells_scanned:
                raise InstitutionalIntakeError("cell_scan_limit", "Workbook exceeded maximum scanned cell limit.", 422)

            cell_f = ws_f.cell(r, c)
            cell_v = ws_v.cell(r, c)
            is_err = (cell_f.data_type == "e") or (cell_v.data_type == "e")
            num, vstate, raw_txt, formula_txt, qcodes = _classify_cell_value(
                cell_f.value, cell_v.value, is_error_cell=is_err, is_ratio_metric=is_ratio
            )
            if metric_key == "active_beds" and is_inactive_only and vstate == "reported_zero":
                vstate = "inactive_capacity"

            if alias_err:
                vstate = "unresolved_mapping"
                qcodes.append(alias_err)
            elif not is_subtotal and spec_code is None:
                vstate = "unresolved_mapping"
                qcodes.append("unknown_specialty_label")
            if care_type is None:
                vstate = "invalid"
                qcodes.append("invalid_care_type")

            dedup_key = (
                row_period, fac_id or str(unit_val), care_type,
                spec_code or norm_spec, cov_code, metric_key, row_grain,
            )
            if dedup_key in seen_keys:
                qcodes.append("duplicate_observation")
                vstate = "invalid"
                num = None
            else:
                seen_keys.add(dedup_key)

            if vstate in {"spreadsheet_error", "unresolved_mapping", "invalid"}:
                val_status = "quarantined"
            elif qcodes or vstate == "missing":
                val_status = "warning"
            else:
                val_status = "valid"

            extracted.append({
                "period_key": row_period,
                "facility_id": fac_id,
                "reporting_group_id": grp_id,
                "sheet_name": ws_f.title,
                "row_index": r,
                "col_index": c,
                "cell_ref": f"{get_column_letter(c)}{r}",
                "domain_code": "critical_care",
                "care_type": care_type,
                "service_code": "CRITICAL_CARE",
                "specialty_code": spec_code,
                "coverage_code": cov_code,
                "metric_key": metric_key,
                "row_grain": row_grain,
                "raw_text": raw_txt,
                "formula_text": formula_txt,
                "cached_numeric": num,
                "value_state": vstate,
                "is_subtotal": is_subtotal,
                "validation_status": val_status,
                "quality_codes": sorted(set(qcodes)),
            })

    return extracted, {"skipped_sheets": skipped_sheets, "cells_scanned": cells_scanned}


def register_and_import_workbook(
    db: Any,
    *,
    content: bytes,
    period_key: str,
    template_family: str | None,
    data_classification: str,
    logical_key: str | None,
    user: User,
    correlation_id: str,
    limits: IntakeLimits | None = None,
) -> dict[str, Any]:
    """Transactionally register document version, extract raw+validated observations, and log audit."""
    lim = limits or IntakeLimits()
    deadline = monotonic() + lim.parse_timeout_seconds
    ensure_reporting_period(db, period_key)
    zip_stats = validate_ooxml_archive(content, lim, deadline)
    digest = sha256(content).hexdigest()
    now = datetime.now(UTC).isoformat(timespec="seconds")

    try:
        wb_f = load_workbook(BytesIO(content), read_only=False, data_only=False, keep_links=False)
        wb_v = load_workbook(BytesIO(content), read_only=False, data_only=True, keep_links=False)
    except (InvalidFileException, BadZipFile, OSError, ValueError, KeyError) as exc:
        raise InstitutionalIntakeError("unreadable_workbook", f"Workbook could not be opened safely: {type(exc).__name__}", 422) from None

    try:
        rec = _recognize_template(wb_f)
        family = template_family or rec["family"]
        if family not in {"master_statistical_workbook", "critical_care_analysis"}:
            raise InstitutionalIntakeError(
                "unsupported_template_family",
                f"Template family '{family}' is not yet enabled for structured extraction in Phase B (supported: master_statistical_workbook, critical_care_analysis).",
                422,
            )

        lkey = (logical_key or f"{period_key}:{family}").strip()
        existing_doc = db.execute("SELECT id FROM source_documents WHERE logical_key = ?", (lkey,)).fetchone()
        if existing_doc:
            doc_id = existing_doc[0]
            # Reject duplicate identical file submission on same logical document
            dup_ver = db.execute(
                "SELECT version_no FROM source_document_versions WHERE source_document_id = ? AND sha256 = ? AND status != 'rejected'",
                (doc_id, digest),
            ).fetchone()
            if dup_ver:
                raise AccessError(
                    409,
                    "duplicate_file_submission",
                    f"An identical file (SHA-256) was already registered as version {dup_ver[0]} for '{lkey}'.",
                )
            max_ver = db.execute(
                "SELECT COALESCE(MAX(version_no), 0) FROM source_document_versions WHERE source_document_id = ?",
                (doc_id,),
            ).fetchone()[0]
            version_no = int(max_ver) + 1
            # Mark prior extracted versions as superseded (preserving full history!)
            db.execute(
                "UPDATE source_document_versions SET status = 'superseded' WHERE source_document_id = ? AND status IN ('registered', 'extracted')",
                (doc_id,),
            )
        else:
            doc_id = str(uuid4())
            version_no = 1
            db.execute(
                """INSERT INTO source_documents
                   (id, period_key, template_family, data_classification, logical_key, created_by, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (doc_id, period_key, family, data_classification, lkey, user.id, now),
            )

        version_id = str(uuid4())
        db.execute(
            """INSERT INTO source_document_versions
               (id, source_document_id, version_no, sha256, file_size_bytes, extension,
                template_confidence, safety_report_json, uploaded_by, uploaded_at, status)
               VALUES (?, ?, ?, ?, ?, '.xlsx', ?, ?, ?, ?, 'registered')""",
            (version_id, doc_id, version_no, digest, len(content), float(rec["confidence"]),
             json.dumps(zip_stats), user.id, now),
        )

        spec_map = specialty_lookup_map(db)
        allowed = set(granted_facility_ids(db, user))
        is_admin = user.role == "admin"

        if family == "master_statistical_workbook":
            obs_list, meta = _extract_master_observations(
                db, wb_f, wb_v,
                period_key=period_key, spec_map=spec_map,
                allowed_facilities=allowed, is_admin=is_admin,
                limits=lim, deadline=deadline,
            )
        else:
            obs_list, meta = _extract_critical_care_analysis_observations(
                db, wb_f, wb_v,
                default_period_key=period_key, spec_map=spec_map,
                allowed_facilities=allowed, is_admin=is_admin,
                limits=lim, deadline=deadline,
            )

        valid_count = sum(1 for o in obs_list if o["validation_status"] == "valid")
        warning_count = sum(1 for o in obs_list if o["validation_status"] == "warning")
        quarantined_count = sum(1 for o in obs_list if o["validation_status"] == "quarantined")
        batch_status = "quarantined" if quarantined_count > 0 else "validated"

        state_counts = Counter(o["value_state"] for o in obs_list)
        grain_counts = Counter(o["row_grain"] for o in obs_list)
        summary = {
            "template_family": family,
            "value_state_counts": dict(state_counts),
            "row_grain_counts": dict(grain_counts),
            "skipped_sheets": meta["skipped_sheets"],
        }

        batch_id = str(uuid4())
        done_at = datetime.now(UTC).isoformat(timespec="seconds")
        db.execute(
            """INSERT INTO import_batches
               (id, source_version_id, mapping_profile_version, started_at, completed_at, status,
                total_cells_read, valid_count, quarantined_count, warning_count, summary_json, actor_id, correlation_id)
               VALUES (?, ?, '1.0', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (batch_id, version_id, now, done_at, batch_status, meta["cells_scanned"],
             valid_count, quarantined_count, warning_count, json.dumps(summary, ensure_ascii=False),
             user.id, correlation_id),
        )

        raw_rows_sql = []
        val_rows_sql = []
        for o in obs_list:
            raw_id = str(uuid4())
            val_id = str(uuid4())
            raw_rows_sql.append((
                raw_id, batch_id, version_id, o["period_key"], o["facility_id"], o["reporting_group_id"],
                o["sheet_name"], o["row_index"], o["col_index"], o["cell_ref"], o["domain_code"],
                o["care_type"], o["service_code"], o["specialty_code"], o["coverage_code"],
                o["metric_key"], o["row_grain"], o["raw_text"], o["formula_text"], o["cached_numeric"],
                o["value_state"], 1 if o["is_subtotal"] else 0, done_at,
            ))
            val_rows_sql.append((
                val_id, raw_id, batch_id, version_id, o["period_key"], o["facility_id"], o["reporting_group_id"],
                o["domain_code"], o["care_type"], o["service_code"], o["specialty_code"], o["coverage_code"],
                o["metric_key"], o["row_grain"], o["cached_numeric"], o["value_state"], o["validation_status"],
                json.dumps(o["quality_codes"]), 0, None, None,
            ))

        if raw_rows_sql:
            db.executemany(
                """INSERT INTO raw_observations (
                       id, batch_id, source_version_id, period_key, facility_id, reporting_group_id,
                       sheet_name, row_index, col_index, cell_ref, domain_code, care_type,
                       service_code, specialty_code, coverage_code, metric_key, row_grain,
                       raw_text, formula_text, cached_numeric, value_state, is_subtotal, extracted_at
                   ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                raw_rows_sql,
            )
            db.executemany(
                """INSERT INTO validated_observations (
                       id, raw_observation_id, batch_id, source_version_id, period_key, facility_id,
                       reporting_group_id, domain_code, care_type, service_code, specialty_code,
                       coverage_code, metric_key, row_grain, numeric_value, value_state,
                       validation_status, quality_codes_json, is_authoritative, approved_by, approved_at
                   ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                val_rows_sql,
            )

        db.execute("UPDATE source_document_versions SET status = 'extracted' WHERE id = ?", (version_id,))
        record(
            db, user.id, correlation_id, "institutional.document_imported", batch_id,
            source_version_id=version_id, family=family, version_no=version_no,
            valid=valid_count, quarantined=quarantined_count, warning=warning_count,
        )
        return {
            "source_document_id": doc_id,
            "source_version_id": version_id,
            "version_no": version_no,
            "logical_key": lkey,
            "sha256": digest,
            "batch_id": batch_id,
            "status": batch_status,
            "total_cells_read": meta["cells_scanned"],
            "observations_extracted": len(obs_list),
            "valid_count": valid_count,
            "warning_count": warning_count,
            "quarantined_count": quarantined_count,
            "summary": summary,
        }
    finally:
        wb_f.close()
        wb_v.close()
