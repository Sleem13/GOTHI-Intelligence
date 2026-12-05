"""Deterministic capacity workflow; synthetic demonstration only."""
from collections import Counter
from dataclasses import dataclass
from datetime import date, timedelta
from random import Random
from typing import Iterable
from pydantic import BaseModel, ConfigDict, StrictInt

class CapacityRow(BaseModel):
    model_config = ConfigDict(extra="forbid")
    unit: str
    day: date
    beds: StrictInt
    occupied: StrictInt

@dataclass(frozen=True)
class Issue:
    row: int
    code: str

def validate(rows: Iterable[CapacityRow]):
    rows = list(rows)
    counts = Counter((r.unit, r.day) for r in rows)
    valid, issues = [], []
    for idx, row in enumerate(rows, 1):
        codes = []
        if not row.unit.strip(): codes.append("missing_unit")
        if row.beds < 0 or row.occupied < 0: codes.append("negative_value")
        if row.occupied > row.beds: codes.append("occupied_exceeds_capacity")
        if counts[(row.unit, row.day)] > 1: codes.append("duplicate_unit_day")
        if codes: issues.extend(Issue(idx, c) for c in codes)
        else: valid.append(row)
    return valid, issues

def analyze(rows: list[CapacityRow], *, expected_units: set[str], start: date, end: date):
    if end < start or not expected_units: raise ValueError("Invalid expected scope")
    if any(r.unit not in expected_units or not start <= r.day <= end for r in rows):
        raise ValueError("Rows outside expected scope")
    days = (end - start).days + 1
    expected = len(expected_units) * days
    valid, issues = validate(rows)
    covered = {(r.unit, r.day) for r in valid}
    missing = [(unit, (start + timedelta(days=i)).isoformat()) for unit in sorted(expected_units)
               for i in range(days) if (unit, start + timedelta(days=i)) not in covered]
    total = sum(r.beds for r in valid)
    occupied = sum(r.occupied for r in valid)
    latest = [r for r in valid if r.day == end]
    latest_beds = sum(r.beds for r in latest)
    latest_occupied = sum(r.occupied for r in latest)
    return {"synthetic_only": True, "scope": {"start": start.isoformat(), "end": end.isoformat(), "expected_units": sorted(expected_units)},
            "expected_unit_days": expected, "valid_unit_days": len(covered), "completeness_pct": round(100 * len(covered) / expected, 2),
            "issues": [i.__dict__ for i in issues], "missing_or_invalid_unit_days": missing,
            "period": {"bed_days": total, "occupied_bed_days": occupied, "occupancy_pct": round(100 * occupied / total, 2) if total else None},
            "latest_day": {"beds": latest_beds, "occupied": latest_occupied, "occupancy_pct": round(100 * latest_occupied / latest_beds, 2) if latest_beds else None, "reporting_units": len(latest)},
            "report_status": "draft_requires_human_review"}

def synthetic_rows():
    rng = Random(42)
    start = date(2026, 1, 1)
    units = {"DEMO-A", "DEMO-B", "DEMO-C"}
    rows = []
    for i in range(90):
        for unit, beds in [("DEMO-A", 100), ("DEMO-B", 60), ("DEMO-C", 40)]:
            rows.append(CapacityRow(unit=unit, day=start+timedelta(days=i), beds=beds, occupied=rng.randint(beds//2, beds)))
    # Explicit injected anomalies; never silently impute missing values.
    rows.pop(3)
    rows[10] = rows[10].model_copy(update={"occupied": rows[10].beds + 1})
    rows.append(rows[20])
    return rows, units, start, start + timedelta(days=89)
