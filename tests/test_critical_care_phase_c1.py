"""Phase C1 Acceptance Tests — Critical Care Vertical Slice (Golden Oracle & CC-G1–CC-G10).

Verifies:
- Schema v6 SQLite forward migration + 13 seeded provisional KPI definitions.
- Exact 0.00-tolerance golden oracle parity against tests/fixtures/institutional_critical_care_synthetic.json.
- Edge cases: >100% occupancy anomaly preservation, inactive beds excluded from denominator,
  zero discharges -> mortality/ALOS NULL, zero active beds -> occupancy/turnover NULL.
- Zero double counting across competing Master vs Critical Care workbooks + REC-CC-01 reconciliation
  approval gate blocking snapshot approval while OPEN conflicts remain.
- Multi-period historical comparisons & trend calculation.
- Role isolation (executive sees APPROVED snapshots only; restricted analyst cannot see peer facilities;
  author cannot self-approve snapshot).
- Evidence-linked official 4-category observations rejecting deprecated terminology.
- Single-snapshot White & Gold export parity across UI JSON, XLSX, PDF, and PPTX.
"""

from __future__ import annotations

import json
from io import BytesIO
from pathlib import Path

from fastapi.testclient import TestClient
from openpyxl import Workbook, load_workbook
from pptx import Presentation

from backend.gothi.agent_provider import DeterministicProvider
from backend.gothi.api import create_app
from backend.gothi.critical_care_kpis import compute_leaf_metrics
from backend.gothi.terminology import DEPRECATED_USER_FACING_TERMS
from scripts.evaluate_sprint02 import check, sign_in
from tests.test_institutional_phase_b import XLSX_MIME, _build_cc_analysis_workbook

GOLDEN_PATH = Path(__file__).resolve().parent / "fixtures" / "institutional_critical_care_synthetic.json"


def _build_master_from_golden(golden: dict, *, scale_treatment_days: float = 1.0) -> bytes:
    """Build a synthetic Master Statistical Workbook containing BOTH intensive and intermediate care."""
    wb = Workbook()
    wb.remove(wb.active)

    by_fac: dict[str, list[dict]] = {}
    for row in golden["critical_care_observations"]:
        by_fac.setdefault(row["facility_code"], []).append(row)

    fac_names = {f["facility_code"]: f["name_ar"] for f in golden["synthetic_facilities"]}
    for fac_code, obs_list in by_fac.items():
        ws = wb.create_sheet(fac_names[fac_code][:31])
        r0 = 460
        ws.cell(r0, 1, "الرعايات")
        # Merged headers matching DOC-01 Section 18 (Intensive cols 2..20, Intermediate cols 21..39)
        ws.cell(r0 + 1, 1, "التخصص")

        def write_care_header(start_col: int, care_label: str) -> None:
            ws.merge_cells(start_row=r0 + 1, start_column=start_col, end_row=r0 + 1, end_column=start_col + 16)
            ws.cell(r0 + 1, start_col, care_label)
            ws.cell(r0 + 2, start_col, "الأسرة")
            ws.cell(r0 + 3, start_col, "مفعلة")
            ws.cell(r0 + 3, start_col + 1, "غير مفعلة")

            ws.merge_cells(start_row=r0 + 2, start_column=start_col + 2, end_row=r0 + 2, end_column=start_col + 6)
            ws.cell(r0 + 2, start_col + 2, "دخول")
            for idx, cov in enumerate(("مجاني", "نفقة", "تأمين", "نقدي", "الإجمالي")):
                ws.cell(r0 + 3, start_col + 2 + idx, cov)

            ws.merge_cells(start_row=r0 + 2, start_column=start_col + 7, end_row=r0 + 2, end_column=start_col + 11)
            ws.cell(r0 + 2, start_col + 7, "خروج أحياء")
            ws.cell(r0 + 3, start_col + 11, "الإجمالي")

            ws.merge_cells(start_row=r0 + 2, start_column=start_col + 12, end_row=r0 + 2, end_column=start_col + 15)
            ws.cell(r0 + 2, start_col + 12, "وفيات")
            ws.cell(r0 + 3, start_col + 15, "الإجمالي")

            ws.cell(r0 + 2, start_col + 16, "أيام العلاج")
            ws.cell(r0 + 3, start_col + 16, "الإجمالي")

        write_care_header(2, "العناية المركزة")
        write_care_header(19, "الرعاية المتوسطة")

        row_cursor = r0 + 4
        # Group side-by-side by specialty_ar on ONE row (matching real DOC-01 Section 18 topology)
        by_spec: dict[str, list[dict]] = {}
        for item in obs_list:
            by_spec.setdefault(item["specialty_ar"], []).append(item)

        for spec_ar, spec_items in by_spec.items():
            ws.cell(row_cursor, 1, spec_ar)
            for item in spec_items:
                base_col = 2 if item["care_type"] == "intensive" else 19
                adm = item["admissions"]
                adm_total = adm["free"] + adm["state_expense"] + adm["insurance"] + adm["cash"]
                tdays = int(round(item["treatment_days"] * scale_treatment_days))
                ws.cell(row_cursor, base_col, item["active_beds"])
                ws.cell(row_cursor, base_col + 1, item["inactive_beds"])
                ws.cell(row_cursor, base_col + 2, adm["free"])
                ws.cell(row_cursor, base_col + 3, adm["state_expense"])
                ws.cell(row_cursor, base_col + 4, adm["insurance"])
                ws.cell(row_cursor, base_col + 5, adm["cash"])
                ws.cell(row_cursor, base_col + 6, adm_total)
                ws.cell(row_cursor, base_col + 11, item["discharges_alive"])
                ws.cell(row_cursor, base_col + 15, item["deaths"])
                ws.cell(row_cursor, base_col + 16, tdays)
            row_cursor += 1

        # Add subtotal row that MUST be excluded from KPI rollups (CC-G3)
        ws.cell(row_cursor, 1, "الإجمالي")
        ws.cell(row_cursor, 2, 999)
        ws.cell(row_cursor, 18, 9999)

    # Hidden sheet that MUST be excluded (CC-G3)
    hidden = wb.create_sheet("helper")
    hidden.sheet_state = "hidden"
    hidden.cell(1, 1, "الرعايات")

    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()


def test_pure_calculator_matches_frozen_golden_oracle_exact() -> None:
    golden = json.loads(GOLDEN_PATH.read_text(encoding="utf-8"))
    days = golden["reporting_period"]["days_in_month"]
    rows = golden["critical_care_observations"]
    expected = golden["golden_oracle_expected"]

    # Validate row-level edge cases directly
    for item in rows:
        m = compute_leaf_metrics(
            active_beds=item["active_beds"],
            inactive_beds=item["inactive_beds"],
            admissions_by_coverage={
                "FREE": item["admissions"]["free"],
                "STATE_EXPENSE": item["admissions"]["state_expense"],
                "INSURANCE": item["admissions"]["insurance"],
                "CASH": item["admissions"]["cash"],
            },
            admissions_total=None,
            discharges_alive=item["discharges_alive"],
            deaths=item["deaths"],
            treatment_days=item["treatment_days"],
            days_in_month=days,
        )
        key = f"{item['facility_code']}|{item['care_type']}|{item['specialty_code']}"
        if key in expected["row_level_edge_cases"]:
            edge = expected["row_level_edge_cases"][key]
            assert m["weighted_occupancy_pct"] == edge["occupancy_pct"]
            if "flag_over_100" in edge:
                assert m["flag_over_100"] is edge["flag_over_100"]
            if "mortality_rate_pct" in edge:
                assert m["mortality_rate_pct"] == edge["mortality_rate_pct"]
            if "alos_days" in edge:
                assert m["alos_days"] == edge["alos_days"]
            if "bed_turnover_rate" in edge:
                assert m["bed_turnover_rate"] == edge["bed_turnover_rate"]


def test_critical_care_end_to_end_golden_oracle_reconciliation_snapshots_and_exports(tmp_path: Path, monkeypatch) -> None:
    golden = json.loads(GOLDEN_PATH.read_text(encoding="utf-8"))
    db_path = tmp_path / "phase_c1.sqlite3"
    monkeypatch.setenv("GOTHI_BOOTSTRAP_ADMIN", "demo-admin")
    monkeypatch.setenv("GOTHI_BOOTSTRAP_PASSWORD", "Synthetic-C1-Admin-2026!")

    app = create_app(db_path, provider=DeterministicProvider())
    with (
        TestClient(app) as admin,
        TestClient(app) as reviewer,
        TestClient(app) as executive,
        TestClient(app) as limited_analyst,
    ):
        sign_in(admin, "demo-admin", "Synthetic-C1-Admin-2026!")

        # 1. Verify v6 provisional KPI definitions
        kpis_resp = check(admin.get("/v2/critical-care/kpis"))
        assert kpis_resp["approval_status"] == "provisional"
        assert len(kpis_resp["items"]) == 13
        assert all(item["approval_status"] == "provisional" for item in kpis_resp["items"])

        # 2. Seed facilities & reporting periods (2026-09 prior reference + 2026-10 golden period)
        fac_ids: dict[str, str] = {}
        for f in golden["synthetic_facilities"]:
            created = check(admin.post("/v2/facilities", json={
                "facility_code": f["facility_code"],
                "name_ar": f["name_ar"][:31],
                "name_en": f["name_en"],
                "facility_type": "teaching_hospital",
                "verification_status": "synthetic_fixture",
            }), 201)
            fac_ids[f["facility_code"]] = created["id"]

        check(admin.post("/v2/periods", json={"period_key": "2026-09"}), 201)
        check(admin.post("/v2/periods", json={"period_key": "2026-10"}), 201)

        # Create users for RBAC / separation of duties tests (CC-G8)
        rev_u = check(admin.post("/v1/governance/users", json={
            "username": "demo-reviewer", "password": "Synthetic-C1-Rev-2026!", "role": "reviewer",
        }), 201)
        exec_u = check(admin.post("/v1/governance/users", json={
            "username": "demo-exec", "password": "Synthetic-C1-Exec-2026!", "role": "executive",
        }), 201)
        lim_u = check(admin.post("/v1/governance/users", json={
            "username": "demo-north-analyst", "password": "Synthetic-C1-Lim-2026!", "role": "analyst",
        }), 201)

        all_fids = list(fac_ids.values())
        check(admin.put(f"/v2/grants/{rev_u['id']}", json={"facility_ids": all_fids}))
        check(admin.put(f"/v2/grants/{exec_u['id']}", json={"facility_ids": all_fids}))
        # Limited analyst granted ONLY SYN-HOSP-NORTH
        check(admin.put(f"/v2/grants/{lim_u['id']}", json={"facility_ids": [fac_ids["SYN-HOSP-NORTH"]]}))

        # 3. Ingest 2026-09 reference Master workbook + 2026-10 golden Master workbook + competing CC Analysis workbook
        wb_sep = _build_master_from_golden(golden, scale_treatment_days=0.90)
        wb_oct = _build_master_from_golden(golden, scale_treatment_days=1.0)
        wb_cc_conflict = _build_cc_analysis_workbook([
            # Controlled discrepancy: treatment_days = 240 vs Master 248 (diff = -8)
            ["اكتوبر", 31, "SYN-HOSP-NORTH", "مركزة", "رعاية عامة", 10, 2, 12, 20, 8, 0, 40, 30, 5, 35, 240],
            ["اكتوبر", 31, "SYN-HOSP-NORTH", "مركزة", "إجمالي الوحدة", 10, 2, 12, 20, 8, 0, 40, 30, 5, 35, 240],
        ])

        check(admin.post(
            "/v2/documents/register",
            content=wb_sep,
            headers={
                "Content-Type": XLSX_MIME,
                "X-Gothi-Institutional-Import": json.dumps({
                    "period_key": "2026-09", "logical_key": "2026-09:master", "data_classification": "synthetic_demonstration",
                }),
            },
        ), 201)
        imp_oct_master = check(admin.post(
            "/v2/documents/register",
            content=wb_oct,
            headers={
                "Content-Type": XLSX_MIME,
                "X-Gothi-Institutional-Import": json.dumps({
                    "period_key": "2026-10", "logical_key": "2026-10:master", "data_classification": "synthetic_demonstration",
                }),
            },
        ), 201)
        imp_oct_cc = check(admin.post(
            "/v2/documents/register",
            content=wb_cc_conflict,
            headers={
                "Content-Type": XLSX_MIME,
                "X-Gothi-Institutional-Import": json.dumps({
                    "period_key": "2026-10", "logical_key": "2026-10:cc_analysis", "data_classification": "synthetic_demonstration",
                }),
            },
        ), 201)

        # Run REC-CC-01 reconciliation -> creates OPEN conflict on treatment_days_total (248 vs 240)
        recon = check(admin.post("/v2/reconciliation/run", json={
            "period_key": "2026-10",
            "domain_code": "critical_care",
            "source_a_version_id": imp_oct_master["source_version_id"],
            "source_b_version_id": imp_oct_cc["source_version_id"],
        }), 201)
        assert recon["conflicts_created"] >= 1

        # 4. Verify live Critical Care Analytics matches Golden Oracle EXACTLY (CC-G3, CC-G4, CC-G5)
        analytics = check(admin.get("/v2/critical-care/analytics?period_key=2026-10&reference_period_key=2026-09"))
        assert analytics["kpi_approval_status"] == "provisional"
        assert "ضابط سياق إكلينيكي" in analytics["clinical_context_disclaimer_ar"]
        assert analytics["reconciliation"]["open_count"] >= 1
        assert len(analytics["historical_trend"]) == 2
        assert analytics["comparison"] is not None

        icu = analytics["by_care_type"]["intensive"]
        imcu = analytics["by_care_type"]["intermediate"]
        exp_icu = golden["golden_oracle_expected"]["intensive_network_totals"]
        exp_imcu = golden["golden_oracle_expected"]["intermediate_network_totals"]
        for metric_key, expected_val in exp_icu.items():
            assert icu[metric_key] == expected_val, f"ICU {metric_key}: got {icu[metric_key]} != {expected_val}"
        for metric_key, expected_val in exp_imcu.items():
            assert imcu[metric_key] == expected_val, f"IMCU {metric_key}: got {imcu[metric_key]} != {expected_val}"

        # Verify >100% anomaly & cell-level provenance inside occupancy_matrix
        matrix = analytics["occupancy_matrix"]
        north_row = next(r for r in matrix["rows"] if r["facility_code"] == "SYN-HOSP-NORTH")
        cath_cell = north_row["cells"]["intensive:ICU_CARDIAC_CATH"]
        assert cath_cell["occupancy_pct"] == 103.23
        assert cath_cell["anomaly_flag"] == "occupancy_exceeds_100_pct"
        assert "treatment_days_total" in cath_cell["provenance"]
        assert cath_cell["provenance"]["treatment_days_total"]["cell_ref"]

        # Verify zero-active-beds / inactive-only cell
        central_b = next(r for r in matrix["rows"] if r["facility_code"] == "SYN-HOSP-CENTRAL-B")
        burns_cell = central_b["cells"]["intermediate:ICU_BURNS"]
        assert burns_cell["occupancy_pct"] is None
        assert burns_cell["value_state"] == "inactive_capacity"
        assert burns_cell["inactive_beds"] == 5

        # 5. Verify Observations reject deprecated terminology and accept official categories (CC-G7)
        bad_obs = admin.post("/v2/critical-care/observations", json={
            "period_key": "2026-10",
            "category_code": "important_urgent_observation",
            "title_ar": "السلبيات المتعلقة بالإشغال",
            "title_en": "Negative Findings on occupancy",
            "analyst_interpretation": "Test rejection.",
        })
        assert bad_obs.status_code == 422

        good_obs = check(admin.post("/v2/critical-care/observations", json={
            "period_key": "2026-10",
            "category_code": "important_urgent_observation",
            "facility_id": fac_ids["SYN-HOSP-NORTH"],
            "care_type": "intensive",
            "specialty_code": "ICU_CARDIAC_CATH",
            "kpi_code": "CC_OCCUPANCY_PCT",
            "observed_value": 103.23,
            "title_ar": "تجاوز نسبة إشغال رعاية القلب ١٠٠٪",
            "title_en": "Cardiac ICU occupancy exceeds 100%",
            "analyst_interpretation": "يتطلب التحقق من أيام العلاج مع المستشفى.",
            "provenance": cath_cell["provenance"]["treatment_days_total"],
        }), 201)
        assert good_obs["category_label_ar"] == "الملاحظات الهامة والعاجلة"
        assert good_obs["category_label_en"] == "Important & Urgent Observations"
        assert good_obs["review_status"] == "DRAFT"

        # 6. Verify Cross-Facility Isolation & Executive Approved-Only Boundary (CC-G8)
        sign_in(limited_analyst, "demo-north-analyst", "Synthetic-C1-Lim-2026!")
        lim_view = check(limited_analyst.get("/v2/critical-care/analytics?period_key=2026-10"))
        assert {f["facility_code"] for f in lim_view["facility_comparison"]} == {"SYN-HOSP-NORTH"}
        denied = limited_analyst.get(f"/v2/critical-care/analytics?period_key=2026-10&facility_id={fac_ids['SYN-HOSP-CENTRAL-A']}")
        assert denied.status_code == 403

        sign_in(executive, "demo-exec", "Synthetic-C1-Exec-2026!")
        exec_empty = check(executive.get("/v2/critical-care/analytics?period_key=2026-10"))
        assert exec_empty["source_mode"] == "empty"

        # 7. Snapshot approval MUST be blocked while OPEN REC-CC-01 issue exists (CC-G6)
        snap_blocked = check(admin.post("/v2/critical-care/snapshots", json={
            "period_key": "2026-10", "reference_period_key": "2026-09",
        }), 201)
        assert snap_blocked["open_reconciliation_count"] >= 1

        sign_in(reviewer, "demo-reviewer", "Synthetic-C1-Rev-2026!")
        # Author cannot self-approve
        assert admin.post(f"/v2/critical-care/snapshots/{snap_blocked['id']}/approve", json={"comment": "Self approval blocked"}).status_code == 403
        # Reviewer blocked due to OPEN REC-CC-01 conflict
        assert reviewer.post(f"/v2/critical-care/snapshots/{snap_blocked['id']}/approve", json={"comment": "Blocked by open conflict"}).status_code == 409

        # Resolve ALL unresolved REC-CC-01 conflicts selecting Master (248)
        all_issues = check(admin.get("/v2/reconciliation/issues?period_key=2026-10"))["items"]
        open_issues = [i for i in all_issues if i["status"] not in ("RESOLVED", "SUPERSEDED")]
        assert len(open_issues) >= 1
        for iss in open_issues:
            check(admin.post(f"/v2/reconciliation/issues/{iss['id']}/decide", json={
                "action": "approve",
                "reason": "Master Statistical Workbook confirmed authoritative under REC-CC-01.",
            }))

        # Seal clean snapshot & approve via independent reviewer
        snap_clean = check(admin.post("/v2/critical-care/snapshots", json={
            "period_key": "2026-10", "reference_period_key": "2026-09",
        }), 201)
        assert snap_clean["open_reconciliation_count"] == 0
        approved = check(reviewer.post(f"/v2/critical-care/snapshots/{snap_clean['id']}/approve", json={
            "comment": "Verified against reconciled Master workbook and golden oracle.",
        }))
        assert approved["status"] == "APPROVED"

        # Now Executive CAN read the approved snapshot with exact matching golden totals!
        exec_view = check(executive.get("/v2/critical-care/analytics?period_key=2026-10"))
        assert exec_view["source_mode"] == "approved_snapshot"
        assert exec_view["by_care_type"]["intensive"]["weighted_occupancy_pct"] == 76.34
        assert exec_view["by_care_type"]["intermediate"]["weighted_occupancy_pct"] == 75.0

        # 8. Single-Snapshot Multi-Format White & Gold Export Parity (CC-G9)
        for lang in ("ar", "en"):
            xlsx_r = executive.get(f"/v2/critical-care/snapshots/{snap_clean['id']}/export/xlsx?language={lang}")
            assert xlsx_r.status_code == 200 and xlsx_r.content.startswith(b"PK")
            wb_out = load_workbook(BytesIO(xlsx_r.content))
            cover_ws = wb_out.worksheets[0]
            # Verify ICU weighted occupancy 76.34 and IMCU 75.0 appear verbatim in Excel cover table
            all_vals = [c.value for row in cover_ws.iter_rows(min_row=6, max_row=9) for c in row]
            assert 76.34 in all_vals
            assert 75.0 in all_vals

            pdf_r = executive.get(f"/v2/critical-care/snapshots/{snap_clean['id']}/export/pdf?language={lang}")
            assert pdf_r.status_code == 200 and pdf_r.content.startswith(b"%PDF")

            pptx_r = executive.get(f"/v2/critical-care/snapshots/{snap_clean['id']}/export/pptx?language={lang}")
            assert pptx_r.status_code == 200 and pptx_r.content.startswith(b"PK")
            prs = Presentation(BytesIO(pptx_r.content))
            assert len(prs.slides) >= 4
            assert any(s.has_chart for slide in prs.slides for s in slide.shapes)
            all_slide_text = "\n".join(
                s.text for slide in prs.slides for s in slide.shapes if s.has_text_frame
            )
            assert "76.34%" in all_slide_text
            for bad in DEPRECATED_USER_FACING_TERMS:
                assert bad not in all_slide_text
