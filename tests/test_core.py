from datetime import date
import pytest
from backend.gothi.core import CapacityRow, analyze, synthetic_rows, validate

DAY = date(2026, 1, 1)
def row(unit, beds, occupied):
    return CapacityRow(unit=unit, day=DAY, beds=beds, occupied=occupied)

def test_weighted_occupancy():
    result = analyze([row("A", 100, 50), row("B", 10, 10)], expected_units={"A", "B"}, start=DAY, end=DAY)
    assert result["period"]["occupancy_pct"] == 54.55
    assert result["completeness_pct"] == 100

def test_missing_not_zero():
    result = analyze([row("A", 10, 8)], expected_units={"A", "B"}, start=DAY, end=DAY)
    assert result["completeness_pct"] == 50
    assert result["period"]["occupancy_pct"] == 80
    assert result["missing_or_invalid_unit_days"] == [("B", DAY.isoformat())]

def test_zero_denominator():
    result = analyze([row("A", 0, 0)], expected_units={"A"}, start=DAY, end=DAY)
    assert result["period"]["occupancy_pct"] is None

def test_invalid_and_duplicate_quarantine():
    good, issues = validate([row("A", 10, 12), row("B", 10, -1), row("C", 10, 2), row("C", 10, 2), row("D", 10, 1)])
    assert [r.unit for r in good] == ["D"]
    assert {i.code for i in issues} == {"occupied_exceeds_capacity", "negative_value", "duplicate_unit_day"}

def test_out_of_scope_rejected():
    with pytest.raises(ValueError):
        analyze([row("B", 1, 1)], expected_units={"A"}, start=DAY, end=DAY)

def test_synthetic_demo():
    rows, units, start, end = synthetic_rows()
    result = analyze(rows, expected_units=units, start=start, end=end)
    assert result["expected_unit_days"] == 270
    assert result["valid_unit_days"] == 267
    assert len(result["missing_or_invalid_unit_days"]) == 3
    assert result["report_status"] == "draft_requires_human_review"

def test_api(tmp_path, client_factory):
    with client_factory(tmp_path / "core-api.sqlite3") as client:
        assert client.get("/health").json()["mode"] == "synthetic_only"
        response = client.post("/v1/demo/run")
        assert response.status_code == 200
        assert response.json()["valid_unit_days"] == 267
