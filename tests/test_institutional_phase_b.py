"""Comprehensive Phase B acceptance tests for Institutional Data Foundation (v5, Registry, Intake, Reconciliation)."""

from __future__ import annotations

import json
import sqlite3
from io import BytesIO
from pathlib import Path
from secrets import token_urlsafe
from unittest.mock import patch
from zipfile import ZIP_DEFLATED, ZipFile

import pytest
from fastapi.testclient import TestClient
from openpyxl import Workbook
from openpyxl.workbook.defined_name import DefinedName

from backend.gothi.api import create_app
from backend.gothi.db_adapter import RunStore
from backend.gothi.institutional_intake import IntakeLimits
from backend.gothi.institutional_registry import normalize_arabic
from backend.gothi.storage import SqliteRuns
from scripts.evaluate_sprint02 import check, sign_in

XLSX_MIME = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def _xlsx_bytes(wb: Workbook) -> bytes:
    buf = BytesIO()
    wb.save(buf)
    wb.close()
    return buf.getvalue()


def _build_master_workbook(
    *,
    sheets_spec: list[dict],
    include_hidden_helpers: bool = True,
    include_consolidated: bool = True,
    inject_missing_cache_formula: bool = False,
    inject_error_cell: bool = False,
    inject_duplicate_specialty: bool = False,
    inject_subtotal_mismatch: bool = False,
    col_shift: int = 0,
) -> bytes:
    """Build a synthetic multi-sheet Master Statistical Workbook with configurable drift & anomalies."""
    wb = Workbook()
    default = wb.active

    for sp in sheets_spec:
        ws = wb.create_sheet(title=sp["title"])
        anchor = sp.get("anchor_row", 460)
        shift = sp.get("col_shift", col_shift)
        ws.cell(anchor, 1, "الرعايات")
        # 4-row merged header block (can be shifted horizontally by `shift` columns!)
        c_imcu = 2 + shift
        c_icu = 24 + shift
        ws.cell(anchor + 2, 1, "الفئة/التخصص")
        ws.cell(anchor + 2, c_imcu, "الرعايات المتوسطة")
        ws.cell(anchor + 2, c_icu, "الرعايات المركزة")
        ws.merge_cells(start_row=anchor + 2, start_column=c_imcu, end_row=anchor + 2, end_column=c_imcu + 21)
        ws.merge_cells(start_row=anchor + 2, start_column=c_icu, end_row=anchor + 2, end_column=c_icu + 21)

        ws.cell(anchor + 3, c_imcu, "عدد أسرة الرعاية المتوسطة")
        ws.cell(anchor + 3, c_imcu + 2, "اشغال الرعاية المتوسطة")
        ws.cell(anchor + 3, c_icu, "عدد أسرة الرعاية المركزة")
        ws.cell(anchor + 3, c_icu + 2, "اشغال الرعاية المركزة")

        ws.cell(anchor + 4, c_imcu, "مفعلة")
        ws.cell(anchor + 4, c_imcu + 1, "غير مفعلة")
        ws.cell(anchor + 4, c_imcu + 2, "عدد حالات دخول")
        ws.merge_cells(start_row=anchor + 4, start_column=c_imcu + 2, end_row=anchor + 4, end_column=c_imcu + 6)
        ws.cell(anchor + 4, c_imcu + 7, "عدد حالات خروج أحياء")
        ws.merge_cells(start_row=anchor + 4, start_column=c_imcu + 7, end_row=anchor + 4, end_column=c_imcu + 11)
        ws.cell(anchor + 4, c_imcu + 12, "عدد حالات خروج وفيات")
        ws.merge_cells(start_row=anchor + 4, start_column=c_imcu + 12, end_row=anchor + 4, end_column=c_imcu + 16)
        ws.cell(anchor + 4, c_imcu + 17, "عدد أيام العلاج")
        ws.merge_cells(start_row=anchor + 4, start_column=c_imcu + 17, end_row=anchor + 4, end_column=c_imcu + 21)

        ws.cell(anchor + 4, c_icu, "مفعلة")
        ws.cell(anchor + 4, c_icu + 1, "غير مفعلة")
        ws.cell(anchor + 4, c_icu + 2, "عدد حالات دخول")
        ws.merge_cells(start_row=anchor + 4, start_column=c_icu + 2, end_row=anchor + 4, end_column=c_icu + 6)
        ws.cell(anchor + 4, c_icu + 7, "عدد حالات خروج أحياء")
        ws.merge_cells(start_row=anchor + 4, start_column=c_icu + 7, end_row=anchor + 4, end_column=c_icu + 11)
        ws.cell(anchor + 4, c_icu + 12, "عدد حالات خروج وفيات")
        ws.merge_cells(start_row=anchor + 4, start_column=c_icu + 12, end_row=anchor + 4, end_column=c_icu + 16)
        ws.cell(anchor + 4, c_icu + 17, "عدد أيام العلاج")
        ws.merge_cells(start_row=anchor + 4, start_column=c_icu + 17, end_row=anchor + 4, end_column=c_icu + 21)

        for grp_base in (
            c_imcu + 2, c_imcu + 7, c_imcu + 12, c_imcu + 17,
            c_icu + 2, c_icu + 7, c_icu + 12, c_icu + 17,
        ):
            ws.cell(anchor + 5, grp_base, "مجانى")
            ws.cell(anchor + 5, grp_base + 1, "نفقة")
            ws.cell(anchor + 5, grp_base + 2, "تأمين")
            ws.cell(anchor + 5, grp_base + 3, "نقدى")
            ws.cell(anchor + 5, grp_base + 4, "الاجمالى")

        r = anchor + 6
        icu_active_sum = 0
        icu_treat_sum = 0
        for row_spec in sp.get("rows", ()):
            ws.cell(r, 1, row_spec["specialty_ar"])
            ws.cell(r, c_icu, row_spec.get("icu_active", 10))
            ws.cell(r, c_icu + 1, row_spec.get("icu_inactive", 0))
            ws.cell(r, c_icu + 2, row_spec.get("adm_free", 4))
            ws.cell(r, c_icu + 3, row_spec.get("adm_state", 6))
            ws.cell(r, c_icu + 4, row_spec.get("adm_ins", 2))
            ws.cell(r, c_icu + 5, row_spec.get("adm_cash", 0))
            if inject_missing_cache_formula:
                ws.cell(r, c_icu + 6, f"=SUM(Z{r}:AC{r})")  # openpyxl writes no cached value -> None!
            else:
                ws.cell(r, c_icu + 6, row_spec.get("adm_total", 12))
            ws.cell(r, c_icu + 11, row_spec.get("alive_total", 10))
            ws.cell(r, c_icu + 16, row_spec.get("deaths_total", 1))
            ws.cell(r, c_icu + 21, row_spec.get("treatment_days", 248))
            if inject_error_cell:
                ws.cell(r, c_imcu, "#REF!")
            else:
                ws.cell(r, c_imcu, row_spec.get("imcu_active", "NA"))
            if isinstance(row_spec.get("icu_active", 10), (int, float)):
                icu_active_sum += row_spec.get("icu_active", 10)
            if isinstance(row_spec.get("treatment_days", 248), (int, float)):
                icu_treat_sum += row_spec.get("treatment_days", 248)
            r += 1
            if inject_duplicate_specialty:
                ws.cell(r, 1, row_spec["specialty_ar"])
                ws.cell(r, c_icu, 99)
                r += 1

        ws.cell(r, 1, "الاجمــــالى")
        ws.cell(r, c_icu, icu_active_sum + (5 if inject_subtotal_mismatch else 0))
        ws.cell(r, c_icu + 21, icu_treat_sum)

    if include_consolidated:
        ws_oct = wb.create_sheet(title="اكتوبر")
        ws_oct["A1"] = 31
        ws_oct["B2"] = "النشاط"
        ws_oct["C2"] = sheets_spec[0]["title"]
        ws_oct["C3"] = "=INDIRECT(\"'\" & C$2 & \"'!X489\")"

    if include_hidden_helpers:
        ws_h = wb.create_sheet(title="helper")
        ws_h.sheet_state = "hidden"
        ws_h["A18"] = "الرعايات"
        ws_h["G1"] = 31
        ws_s = wb.create_sheet(title="Standered")
        ws_s.sheet_state = "hidden"
        ws_s.cell(458, 1, "الرعايات")
        wb.defined_names.add(DefinedName("monthDays", attr_text="helper!$G$1"))
        wb.defined_names.add(DefinedName("monthName", attr_text="\"أكتوبر\""))

    wb.remove(default)
    return _xlsx_bytes(wb)


def _build_cc_analysis_workbook(rows: list[list]) -> bytes:
    """Build a synthetic Critical Care analytical workbook (قاعدة البيانات + مراجعة البيانات)."""
    wb = Workbook()
    ws = wb.active
    ws.title = "قاعدة البيانات"
    ws.append([
        "الشهر", "أيام الشهر", "الوحدة", "نوع الرعاية", "التخصص",
        "أسرة مفعلة", "أسرة غير مفعلة", "دخول مجانى", "دخول نفقة",
        "دخول تأمين", "دخول نقدى", "إجمالي الدخول", "خروج أحياء",
        "وفيات", "إجمالي الخروج", "أيام العلاج",
    ])
    for r in rows:
        ws.append(r)
    wb.create_sheet(title="مراجعة البيانات")["A1"] = "مراجعة البيانات"
    wb.create_sheet(title="ملخص شهري")["A1"] = "ملخص شهري"
    return _xlsx_bytes(wb)


@pytest.fixture()
def phase_b_app(tmp_path: Path):
    db_path = tmp_path / "phase_b.sqlite3"
    admin_pw = token_urlsafe(24)
    with patch.dict(os.environ, {"GOTHI_BOOTSTRAP_ADMIN": "pb-admin", "GOTHI_BOOTSTRAP_PASSWORD": admin_pw}):
        app = create_app(db_path)
        with TestClient(app) as admin:
            sign_in(admin, "pb-admin", admin_pw)
            yield app, admin, db_path, admin_pw


import os  # noqa: E402


def test_v5_sqlite_migration_protocol_and_backward_compatibility(tmp_path: Path):
    db_path = tmp_path / "mig_v5.sqlite3"
    store = SqliteRuns(db_path)
    assert isinstance(store, RunStore)
    store.migrate()
    with store.transaction() as db:
        assert store.schema_version(db) == 6
        assert db.execute("SELECT COUNT(*) FROM facilities WHERE id IN ('DEMO-A','DEMO-B','DEMO-C')").fetchone()[0] == 3
        assert db.execute("SELECT COUNT(*) FROM financial_coverage_categories").fetchone()[0] == 4
        assert db.execute("SELECT COUNT(*) FROM medical_specialties WHERE care_domain = 'critical_care'").fetchone()[0] >= 22


def test_registry_arabic_normalization_alias_collisions_and_reporting_groups(phase_b_app):
    _, admin, _, _ = phase_b_app

    assert normalize_arabic("  مستشفى  أحمد   ماهر  ") == normalize_arabic("مستشفي احمد ماهر")

    f1 = check(admin.post("/v2/facilities", json={
        "facility_code": "SYN-HOSP-NORTH",
        "name_ar": "مستشفى الشمال التجريبي",
        "name_en": "Synthetic North Hospital",
        "facility_type": "teaching_hospital",
        "verification_status": "synthetic_fixture",
        "domains": ["critical_care"],
    }), 201)
    f2 = check(admin.post("/v2/facilities", json={
        "facility_code": "SYN-HOSP-SOUTH",
        "name_ar": "مستشفى الجنوب التجريبي",
        "name_en": "Synthetic South Hospital",
        "facility_type": "branch",
        "parent_facility_id": f1["id"],
        "verification_status": "synthetic_fixture",
        "domains": ["critical_care"],
    }), 201)

    # Register alias with Hamza + trailing whitespace
    alias = check(admin.post("/v2/facility-aliases", json={
        "raw_alias": "  الشمال   التجريبى  ",
        "source_family": "master_statistical_workbook",
        "facility_id": f1["id"],
    }), 201)
    assert alias["normalized_alias"] == "الشمال التجريبي"

    # Attempt collision on second facility with orthographically equivalent alias -> HTTP 409
    collision = admin.post("/v2/facility-aliases", json={
        "raw_alias": "الشمال التجريبي",
        "source_family": "master_statistical_workbook",
        "facility_id": f2["id"],
    })
    assert collision.status_code == 409
    assert collision.json()["error"]["code"] == "alias_collision"

    # Reporting group linking parent & branch
    grp = check(admin.post("/v2/reporting-groups", json={
        "group_code": "SYN-GRP-ALL",
        "name_ar": "مجموعة الشمال والجنوب التجريبية",
        "name_en": "Synthetic North-South Group",
        "group_scope": "critical_care",
        "member_facility_ids": [f1["id"], f2["id"]],
    }), 201)
    assert len(grp["member_facility_ids"]) == 2
    assert len(check(admin.get("/v2/reporting-groups"))["items"]) == 1


def test_cross_facility_authorization_denial_and_v1_preservation(phase_b_app):
    app, admin, _, _ = phase_b_app

    f1 = check(admin.post("/v2/facilities", json={
        "facility_code": "SYN-FAC-A", "name_ar": "منشأة ألف التجريبية", "name_en": "Synthetic Fac A",
        "verification_status": "synthetic_fixture",
    }), 201)
    f2 = check(admin.post("/v2/facilities", json={
        "facility_code": "SYN-FAC-B", "name_ar": "منشأة باء التجريبية", "name_en": "Synthetic Fac B",
        "verification_status": "synthetic_fixture",
    }), 201)

    analyst_pw = token_urlsafe(24)
    analyst_user = check(admin.post("/v1/governance/users", json={
        "username": "pb-analyst", "role": "analyst", "password": analyst_pw,
    }), 201)
    # Grant analyst ONLY SYN-FAC-A (not SYN-FAC-B)
    check(admin.put(f"/v2/grants/{analyst_user['id']}", json={"facility_ids": [f1["id"]]}))

    with TestClient(app) as analyst:
        sign_in(analyst, "pb-analyst", analyst_pw)
        visible = check(analyst.get("/v2/facilities"))["items"]
        assert [f["id"] for f in visible] == [f1["id"]]

        # Uploading workbook containing unauthorized SYN-FAC-B must fail with 403
        wb_unauth = _build_master_workbook(sheets_spec=[
            {"title": "منشأة باء التجريبية", "anchor_row": 462, "rows": [{"specialty_ar": "رعاية عامة"}]},
        ])
        meta = json.dumps({"period_key": "2026-10", "data_classification": "synthetic_demonstration"})
        res = analyst.post(
            "/v2/documents/register",
            content=wb_unauth,
            headers={"Content-Type": XLSX_MIME, "X-Gothi-Institutional-Import": meta},
        )
        assert res.status_code == 403
        assert res.json()["error"]["code"] == "facility_scope_denied"

        # Existing /v1 synthetic endpoint remains functional and protected by /v1 grants
        check(admin.put(f"/v1/copilot/facilities/{analyst_user['id']}", json={"facilities": ["DEMO-A", "DEMO-B", "DEMO-C"]}))
        v1_demo = analyst.post("/v1/runs/demo")
        assert v1_demo.status_code == 201


def test_hardened_intake_drift_semantics_subtotals_duplicates_and_versioning(phase_b_app):
    _, admin, _, _ = phase_b_app

    f1 = check(admin.post("/v2/facilities", json={
        "facility_code": "SYN-HOSP-1", "name_ar": "مستشفى النيل التجريبي", "name_en": "Synthetic Nile",
        "verification_status": "synthetic_fixture",
    }), 201)
    f2 = check(admin.post("/v2/facilities", json={
        "facility_code": "SYN-HOSP-2", "name_ar": "مستشفى الدلتا التجريبي", "name_en": "Synthetic Delta",
        "verification_status": "synthetic_fixture",
    }), 201)
    check(admin.post("/v2/facility-aliases", json={
        "raw_alias": "النيل التجريبى", "source_family": "master_statistical_workbook", "facility_id": f1["id"],
    }), 201)
    check(admin.post("/v2/facility-aliases", json={
        "raw_alias": "الدلتا التجريبي", "source_family": "master_statistical_workbook", "facility_id": f2["id"],
    }), 201)

    # Multi-sheet workbook with row drift (+14 rows on sheet 2), column shift (+2 cols),
    # hidden helper/Standered sheets, consolidated INDIRECT sheet, missing formula cache,
    # spreadsheet error cell, duplicate specialty row, and subtotal mismatch.
    wb_v1 = _build_master_workbook(
        sheets_spec=[
            {
                "title": "النيل التجريبي  ",  # trailing whitespace!
                "anchor_row": 460,
                "col_shift": 0,
                "rows": [
                    {"specialty_ar": "رعاية عامة", "icu_active": 10, "treatment_days": 248, "imcu_active": "NA"},
                    {"specialty_ar": "رعاية القلب", "icu_active": 0, "icu_inactive": 4, "treatment_days": 0, "imcu_active": "غير مفعل"},
                ],
            },
            {
                "title": "الدلتا التجريبي",
                "anchor_row": 474,  # +14 row offset drift!
                "col_shift": 2,     # +2 col shift!
                "rows": [{"specialty_ar": "رعاية عامة", "icu_active": 8, "treatment_days": 200}],
            },
            {
                "title": "منشأة غير مسجلة",  # unmapped facility -> quarantined unresolved_mapping!
                "anchor_row": 460,
                "rows": [{"specialty_ar": "رعاية عامة", "icu_active": 5, "treatment_days": 100}],
            },
        ],
        inject_missing_cache_formula=True,
        inject_error_cell=True,
        inject_duplicate_specialty=True,
        inject_subtotal_mismatch=True,
    )

    # 1. Preflight preview
    pre = check(admin.post("/v2/documents/preflight", content=wb_v1, headers={"Content-Type": XLSX_MIME}))
    assert pre["template_recognition"]["family"] == "master_statistical_workbook"
    assert pre["safety"]["hidden_sheet_count"] == 2
    assert "hidden_worksheets_present" in pre["warnings"]
    assert "sheet_name_edge_whitespace" in pre["warnings"]
    assert "منشأة غير مسجلة" in pre["unresolved_aliases"]

    # 2. Register & import v1
    meta = json.dumps({"period_key": "2026-10", "logical_key": "2026-10:master", "data_classification": "synthetic_demonstration"})
    imp1 = check(admin.post(
        "/v2/documents/register", content=wb_v1,
        headers={"Content-Type": XLSX_MIME, "X-Gothi-Institutional-Import": meta},
    ), 201)
    assert imp1["version_no"] == 1
    assert imp1["quarantined_count"] > 0  # errors + duplicates + unmapped facility
    states = imp1["summary"]["value_state_counts"]
    assert states.get("missing", 0) > 0  # missing formula cache NEVER coerced to 0!
    assert states.get("spreadsheet_error", 0) > 0
    assert states.get("unresolved_mapping", 0) > 0
    assert states.get("invalid", 0) > 0  # duplicate specialty row
    assert imp1["summary"]["row_grain_counts"].get("facility_total", 0) > 0
    assert imp1["summary"]["row_grain_counts"].get("specialty_detail", 0) > 0

    # Verify hidden & consolidated sheets were skipped (zero double counting)
    skipped_names = {s["sheet"] for s in imp1["summary"]["skipped_sheets"]}
    assert {"helper", "Standered", "اكتوبر"} <= skipped_names

    # Verify missing formula cache has numeric_value == None & quality code 'missing_formula_cache'
    obs_page = check(admin.get(f"/v2/imports/{imp1['batch_id']}/observations?limit=200"))
    missing_cache = [
        o for o in obs_page["items"]
        if "missing_formula_cache" in o["quality_codes"]
        and o["facility_id"] is not None
        and "duplicate_observation" not in o["quality_codes"]
    ]
    assert len(missing_cache) >= 1
    assert all(o["numeric_value"] is None and o["value_state"] == "missing" for o in missing_cache)
    subtotals_page = check(admin.get(f"/v2/imports/{imp1['batch_id']}/observations?row_grain=facility_total&limit=200"))
    assert any("subtotal_checksum_mismatch" in o["quality_codes"] for o in subtotals_page["items"])

    # 3. Duplicate identical file submission -> HTTP 409
    dup = admin.post(
        "/v2/documents/register", content=wb_v1,
        headers={"Content-Type": XLSX_MIME, "X-Gothi-Institutional-Import": meta},
    )
    assert dup.status_code == 409
    assert dup.json()["error"]["code"] == "duplicate_file_submission"

    # 4. Source-version change (clean v2 supersedes v1 cleanly)
    wb_v2 = _build_master_workbook(sheets_spec=[
        {"title": "النيل التجريبي", "anchor_row": 460, "rows": [{"specialty_ar": "رعاية عامة", "icu_active": 10, "treatment_days": 248}]},
    ])
    imp2 = check(admin.post(
        "/v2/documents/register", content=wb_v2,
        headers={"Content-Type": XLSX_MIME, "X-Gothi-Institutional-Import": meta},
    ), 201)
    assert imp2["version_no"] == 2
    docs = check(admin.get("/v2/documents?period_key=2026-10"))["items"]
    by_ver = {d["version_no"]: d["version_status"] for d in docs}
    assert by_ver[1] == "superseded" and by_ver[2] == "extracted"


def test_reconciliation_rec_cc_01_decisions_and_no_silent_overwrites(phase_b_app):
    _, admin, db_path, _ = phase_b_app

    f1 = check(admin.post("/v2/facilities", json={
        "facility_code": "SYN-HOSP-NORTH", "name_ar": "مستشفى الشمال التجريبي", "name_en": "Synthetic North",
        "verification_status": "synthetic_fixture",
    }), 201)

    wb_master = _build_master_workbook(sheets_spec=[
        {
            "title": "مستشفى الشمال التجريبي", "anchor_row": 460,
            "rows": [{"specialty_ar": "رعاية عامة", "icu_active": 10, "icu_inactive": 2, "adm_free": 4, "adm_state": 6, "adm_ins": 2, "adm_cash": 0, "adm_total": 12, "alive_total": 10, "deaths_total": 1, "treatment_days": 248}],
        },
    ])
    # Competing CC analysis workbook: treatment_days = 240 (diff = -8) + facility_total subtotal row (must be ignored in REC-CC-01!)
    wb_cc = _build_cc_analysis_workbook([
        ["اكتوبر", 31, "SYN-HOSP-NORTH", "مركزة", "رعاية عامة", 10, 2, 4, 6, 2, 0, 12, 10, 1, 11, 240],
        ["اكتوبر", 31, "SYN-HOSP-NORTH", "مركزة", "إجمالي الوحدة", 10, 2, 4, 6, 2, 0, 12, 10, 1, 11, 999],
    ])

    meta_a = json.dumps({"period_key": "2026-10", "logical_key": "2026-10:master", "data_classification": "synthetic_demonstration"})
    meta_b = json.dumps({"period_key": "2026-10", "logical_key": "2026-10:cc_activity", "data_classification": "synthetic_demonstration"})
    imp_a = check(admin.post("/v2/documents/register", content=wb_master, headers={"Content-Type": XLSX_MIME, "X-Gothi-Institutional-Import": meta_a}), 201)
    imp_b = check(admin.post("/v2/documents/register", content=wb_cc, headers={"Content-Type": XLSX_MIME, "X-Gothi-Institutional-Import": meta_b}), 201)

    recon = check(admin.post("/v2/reconciliation/run", json={
        "period_key": "2026-10",
        "domain_code": "critical_care",
        "source_a_version_id": imp_a["source_version_id"],
        "source_b_version_id": imp_b["source_version_id"],
    }), 201)
    assert recon["rule_id"] == "REC-CC-01"
    assert recon["source_priority_policy"] == "master_authoritative_critical_care"
    assert recon["conflicts_created"] >= 1

    issues = check(admin.get("/v2/reconciliation/issues?period_key=2026-10"))["items"]
    treat_issue = next(
        i for i in issues if i["metric_key"] == "treatment_days_total" and i["care_type"] == "intensive"
    )
    assert treat_issue["value_a"] == 248.0
    assert treat_issue["value_b"] == 240.0
    assert treat_issue["abs_diff"] == -8.0
    assert treat_issue["rel_diff_pct"] == -3.23
    assert treat_issue["status"] == "PROPOSED_BY_POLICY"
    assert treat_issue["policy_recommended_source"] == "source_a"
    assert treat_issue["source_a_ref"]["cell_ref"]
    assert treat_issue["source_b_ref"]["cell_ref"]

    # Confirm reviewer decision -> RESOLVED, append-only history, raw observations untouched!
    decided = check(admin.post(f"/v2/reconciliation/issues/{treat_issue['id']}/decide", json={
        "action": "approve",
        "reason": "Verified against synthetic Master Statistical Workbook per REC-CC-01.",
    }))
    assert decided["status"] == "RESOLVED"
    assert decided["selected_source"] == "source_a"
    assert decided["approved_value"] == 248.0
    assert decided["revision_no"] == 2
    assert len(decided["decisions"]) == 2  # initial proposal + reviewer approval

    # Verify BOTH raw observations remain untouched in DB (zero silent overwrites)
    with sqlite3.connect(db_path) as conn:
        raw_vals = [
            r[0]
            for r in conn.execute(
                "SELECT cached_numeric FROM raw_observations WHERE care_type = 'intensive' AND metric_key = 'treatment_days_total' AND is_subtotal = 0 ORDER BY cached_numeric"
            ).fetchall()
        ]
        assert raw_vals == [240.0, 248.0]

    # Verify out-of-scope policy rejected (Master authority only verified for critical_care)
    bad_policy = admin.post("/v2/reconciliation/run", json={
        "period_key": "2026-10",
        "domain_code": "waiting_lists",
        "source_a_version_id": imp_a["source_version_id"],
        "source_b_version_id": imp_b["source_version_id"],
        "source_priority_policy": "master_authoritative_critical_care",
    })
    assert bad_policy.status_code == 422
    assert bad_policy.json()["error"]["code"] == "policy_out_of_scope"


def test_unsafe_archives_macros_external_links_dtd_and_resource_limits_rejected(phase_b_app):
    app, admin, _, _ = phase_b_app

    # 1. Malformed / non-ZIP file
    r1 = admin.post("/v2/documents/preflight", content=b"not a zip archive", headers={"Content-Type": XLSX_MIME})
    assert r1.status_code == 422
    assert r1.json()["error"]["code"] == "malformed_archive"

    # 2. Workbook with VBA macro part (vbaProject.bin)
    buf_macro = BytesIO()
    with ZipFile(buf_macro, "w", ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", "<Types/>")
        zf.writestr("xl/worksheets/sheet1.xml", "<worksheet/>")
        zf.writestr("xl/vbaProject.bin", b"FAKE_MACRO")
    r2 = admin.post("/v2/documents/preflight", content=buf_macro.getvalue(), headers={"Content-Type": XLSX_MIME})
    assert r2.status_code == 422
    assert r2.json()["error"]["code"] == "unsafe_workbook_content"

    # 3. Workbook with external link relationship
    buf_ext = BytesIO()
    with ZipFile(buf_ext, "w", ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", "<Types/>")
        zf.writestr("xl/worksheets/sheet1.xml", "<worksheet/>")
        zf.writestr("xl/_rels/workbook.xml.rels", '<Relationships><Relationship Target="http://evil.invalid/a.xlsx" TargetMode="External"/></Relationships>')
    r3 = admin.post("/v2/documents/preflight", content=buf_ext.getvalue(), headers={"Content-Type": XLSX_MIME})
    assert r3.status_code == 422
    assert r3.json()["error"]["code"] == "unsafe_workbook_content"

    # 4. XML DTD / XXE attempt
    buf_dtd = BytesIO()
    with ZipFile(buf_dtd, "w", ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", '<!DOCTYPE foo [<!ENTITY xxe "boom">]><Types/>')
        zf.writestr("xl/worksheets/sheet1.xml", "<worksheet/>")
    r4 = admin.post("/v2/documents/preflight", content=buf_dtd.getvalue(), headers={"Content-Type": XLSX_MIME})
    assert r4.status_code == 422
    assert r4.json()["error"]["code"] == "malformed_archive"

    # 5. Configurable resource limit enforcement (sheet limit & size limit)
    app.state.institutional_limits = IntakeLimits(max_sheets=2, max_bytes=1024 * 1024)
    wb_3sheets = _build_master_workbook(
        sheets_spec=[
            {"title": "S1", "rows": []},
            {"title": "S2", "rows": []},
            {"title": "S3", "rows": []},
        ],
        include_hidden_helpers=False,
        include_consolidated=False,
    )
    r5 = admin.post("/v2/documents/preflight", content=wb_3sheets, headers={"Content-Type": XLSX_MIME})
    assert r5.status_code == 422
    assert r5.json()["error"]["code"] == "sheet_limit_exceeded"


def test_large_bounded_multisheet_synthetic_workbook_performance(phase_b_app):
    _, admin, _, _ = phase_b_app
    # Register 12 fictional facilities and ingest a 15-sheet synthetic workbook (12 detail + 1 consolidated + 2 hidden)
    sheets = []
    for i in range(1, 13):
        code = f"SYN-LARGE-{i:02d}"
        name_ar = f"مستشفى التوسع التجريبي {i}"
        check(admin.post("/v2/facilities", json={
            "facility_code": code, "name_ar": name_ar, "name_en": f"Synthetic Scale Hosp {i}",
            "verification_status": "synthetic_fixture",
        }), 201)
        sheets.append({
            "title": name_ar,
            "anchor_row": 458 + (i % 5),  # variable row drift per sheet
            "rows": [
                {"specialty_ar": "رعاية عامة", "icu_active": 10 + i, "treatment_days": 200 + i},
                {"specialty_ar": "رعاية الأطفال", "icu_active": 6, "treatment_days": 120},
                {"specialty_ar": "رعاية القلب", "icu_active": 8, "treatment_days": 180},
            ],
        })

    wb_large = _build_master_workbook(sheets_spec=sheets, include_hidden_helpers=True, include_consolidated=True)
    meta = json.dumps({"period_key": "2026-10", "logical_key": "2026-10:scale_master", "data_classification": "synthetic_demonstration"})
    res = check(admin.post(
        "/v2/documents/register", content=wb_large,
        headers={"Content-Type": XLSX_MIME, "X-Gothi-Institutional-Import": meta},
    ), 201)
    assert res["status"] == "validated"
    assert res["quarantined_count"] == 0
    assert res["observations_extracted"] > 200
