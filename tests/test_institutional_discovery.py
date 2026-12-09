"""Acceptance tests for Phase A institutional discovery tooling and synthetic Critical Care golden oracle."""

from __future__ import annotations

import json
from pathlib import Path

from scripts.discover_institutional_sources import (
    discover_directory,
    discover_file,
    is_sensitive_header,
    normalize_arabic_label,
)
from scripts.generate_synthetic_institutional_fixtures import (
    generate_all,
    load_synthetic_fixture,
)


def _compute_critical_care_oracle(observations: list[dict], days_in_month: int) -> dict:
    """Independent deterministic Critical Care KPI calculator for synthetic oracle verification."""
    active_beds = sum(o["active_beds"] for o in observations)
    inactive_beds = sum(o["inactive_beds"] for o in observations)
    available_bed_days = active_beds * days_in_month
    total_admissions = sum(
        o["admissions"]["free"]
        + o["admissions"]["state_expense"]
        + o["admissions"]["insurance"]
        + o["admissions"]["cash"]
        for o in observations
    )
    discharges_alive = sum(o["discharges_alive"] for o in observations)
    deaths = sum(o["deaths"] for o in observations)
    total_discharges = discharges_alive + deaths
    treatment_days = sum(o["treatment_days"] for o in observations)

    occupancy_pct = round(treatment_days / available_bed_days * 100, 2) if available_bed_days > 0 else None
    mortality_rate_pct = round(deaths / total_discharges * 100, 2) if total_discharges > 0 else None
    alos_days = round(treatment_days / total_discharges, 2) if total_discharges > 0 else None
    bed_turnover_rate = round(total_discharges / active_beds, 2) if active_beds > 0 else None

    return {
        "active_beds": active_beds,
        "inactive_beds": inactive_beds,
        "available_bed_days": available_bed_days,
        "total_admissions": total_admissions,
        "discharges_alive": discharges_alive,
        "deaths": deaths,
        "total_discharges": total_discharges,
        "treatment_days": treatment_days,
        "weighted_occupancy_pct": occupancy_pct,
        "mortality_rate_pct": mortality_rate_pct,
        "alos_days": alos_days,
        "bed_turnover_rate": bed_turnover_rate,
    }


def test_arabic_normalization_handles_alef_teh_alef_maksura_tatweel_and_whitespace():
    assert normalize_arabic_label("  أحمد ماهر  ") == normalize_arabic_label("احمد ماهر")
    assert normalize_arabic_label("إحصائية  أكتوبر") == normalize_arabic_label("احصائيه اكتوبر")
    assert normalize_arabic_label("المستشفى  التعليمى") == normalize_arabic_label("المستشفي التعليمي")
    assert normalize_arabic_label("الاجمــــالى") == normalize_arabic_label("الاجمالي")


def test_sensitive_header_detection_flags_serials_procurement_and_pii():
    assert is_sensitive_header("رقم الجهاز") is True
    assert is_sensitive_header("الرقم التسلسلي") is True
    assert is_sensitive_header("سعر الشراء") is True
    assert is_sensitive_header("القيمة") is True
    assert is_sensitive_header("اسم الجهاز") is False
    assert is_sensitive_header("القسم") is False


def test_template_recognition_and_risk_detection_on_synthetic_institutional_pack(tmp_path: Path):
    paths = generate_all(tmp_path)

    # 1. Master Statistical Workbook
    master = discover_file(paths["master_statistical_workbook"])
    assert master["sanitized_mode"] is True
    assert master["template_recognition"]["family"] == "master_statistical_workbook"
    assert master["template_recognition"]["confidence"] >= 0.8
    assert master["hidden_sheet_count"] == 3
    assert "hidden_worksheets_present" in master["risk_flags"]
    assert "row_offset_drift_across_worksheets" in master["risk_flags"]
    assert "double_counting_risk_consolidated_and_detail_coexist" in master["risk_flags"]

    # 2. Critical Care Analytical Workbook
    cc = discover_file(paths["critical_care_analysis"])
    assert cc["template_recognition"]["family"] == "critical_care_analysis"
    assert cc["template_recognition"]["confidence"] >= 0.8
    assert "double_counting_risk_consolidated_and_detail_coexist" in cc["risk_flags"]

    # 3. Waiting List Workbook
    wl = discover_file(paths["waiting_list_statistics"])
    assert wl["template_recognition"]["family"] == "waiting_list_statistics"
    assert wl["template_recognition"]["confidence"] >= 0.8

    # 4. Equipment Fault Register
    eq = discover_file(paths["equipment_fault_register"])
    assert eq["template_recognition"]["family"] == "equipment_fault_register"
    assert eq["template_recognition"]["confidence"] >= 0.8
    assert "sheet_name_edge_whitespace" in eq["risk_flags"]
    assert "inverted_boolean_stoppage_header_detected" in eq["risk_flags"]
    assert "restricted_asset_or_pii_columns_detected" in eq["risk_flags"]
    assert "multi_sheet_schema_drift" in eq["risk_flags"]

    # Verify sanitized output never leaks synthetic serial numbers or filenames in directory catalog
    catalog = discover_directory(tmp_path)
    serialized = json.dumps(catalog, ensure_ascii=False)
    assert catalog["file_count"] == 4
    assert "SYN-EQ-0001" not in serialized
    assert "SYN-EQ-0002" not in serialized
    assert "synthetic_equipment_faults_2026_10.xlsx" not in serialized


def test_critical_care_synthetic_golden_oracle_arithmetic_and_edge_cases():
    fx = load_synthetic_fixture()
    days = fx["reporting_period"]["days_in_month"]
    obs = fx["critical_care_observations"]

    intensive = [o for o in obs if o["care_type"] == "intensive"]
    intermediate = [o for o in obs if o["care_type"] == "intermediate"]

    assert _compute_critical_care_oracle(intensive, days) == fx["golden_oracle_expected"]["intensive_network_totals"]
    assert _compute_critical_care_oracle(intermediate, days) == fx["golden_oracle_expected"]["intermediate_network_totals"]

    # Edge cases: >100% occupancy flagged, zero discharges yields null mortality/ALOS, zero active beds yields null occupancy/turnover
    by_key = {f"{o['facility_code']}|{o['care_type']}|{o['specialty_code']}": o for o in obs}

    over = _compute_critical_care_oracle([by_key["SYN-HOSP-NORTH|intensive|ICU_CARDIAC_CATH"]], days)
    assert over["weighted_occupancy_pct"] == 103.23
    assert over["weighted_occupancy_pct"] > 100.0

    zero_dis = _compute_critical_care_oracle([by_key["SYN-HOSP-CENTRAL-A|intensive|ICU_TRANSPLANT_LIVER"]], days)
    assert zero_dis["weighted_occupancy_pct"] == 0.0
    assert zero_dis["mortality_rate_pct"] is None
    assert zero_dis["alos_days"] is None
    assert zero_dis["bed_turnover_rate"] == 0.0

    inactive_only = _compute_critical_care_oracle([by_key["SYN-HOSP-CENTRAL-B|intermediate|IMCU_BURNS"]], days)
    assert inactive_only["weighted_occupancy_pct"] is None
    assert inactive_only["mortality_rate_pct"] is None
    assert inactive_only["alos_days"] is None
    assert inactive_only["bed_turnover_rate"] is None

    # Reconciliation diff verification
    disc = fx["controlled_reconciliation_discrepancies"][0]
    assert disc["activity_file_value"] - disc["master_file_value"] == disc["expected_abs_diff"]
    assert disc["expected_authoritative_source"] == "master_statistical_workbook"
    assert disc["expected_approved_value"] == disc["master_file_value"]
