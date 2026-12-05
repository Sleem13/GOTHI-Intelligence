"""Deterministic capacity workflow; synthetic demonstration only."""
from collections import Counter
from dataclasses import dataclass
from datetime import date, timedelta
from random import Random
from typing import Iterable, Literal, Protocol, Sequence
from pydantic import BaseModel, ConfigDict, StrictInt

from .contracts import DayMetrics, Metrics, PeriodMetrics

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


def domain_issues(beds: int, occupied: int) -> list[Literal["negative_value", "occupied_exceeds_capacity"]]:
    codes: list[Literal["negative_value", "occupied_exceeds_capacity"]] = []
    if beds < 0 or occupied < 0:
        codes.append("negative_value")
    if occupied > beds:
        codes.append("occupied_exceeds_capacity")
    return codes

def validate(rows: Iterable[CapacityRow]):
    rows = list(rows)
    counts = Counter((r.unit, r.day) for r in rows)
    valid, issues = [], []
    for idx, row in enumerate(rows, 1):
        codes = []
        if not row.unit.strip(): codes.append("missing_unit")
        codes.extend(domain_issues(row.beds, row.occupied))
        if counts[(row.unit, row.day)] > 1: codes.append("duplicate_unit_day")
        if codes: issues.extend(Issue(idx, c) for c in codes)
        else: valid.append(row)
    return valid, issues

class CountedRow(Protocol):
    @property
    def day(self) -> date: ...
    @property
    def beds(self) -> int: ...
    @property
    def occupied(self) -> int: ...


def percentage(numerator: int, denominator: int) -> float | None:
    return round(100 * numerator / denominator, 2) if denominator else None


def compute_metrics(rows: Sequence[CountedRow], *, expected: int, end: date) -> Metrics:
    beds = sum(row.beds for row in rows)
    occupied = sum(row.occupied for row in rows)
    latest = [row for row in rows if row.day == end]
    latest_beds = sum(row.beds for row in latest)
    latest_occupied = sum(row.occupied for row in latest)
    return Metrics(
        expected_unit_days=expected,
        valid_unit_days=len(rows),
        completeness_pct=round(100 * len(rows) / expected, 2),
        period=PeriodMetrics(
            bed_days=beds if rows else None,
            occupied_bed_days=occupied if rows else None,
            occupancy_pct=percentage(occupied, beds),
        ),
        latest_day=DayMetrics(
            beds=latest_beds if latest else None,
            occupied=latest_occupied if latest else None,
            occupancy_pct=percentage(latest_occupied, latest_beds),
            reporting_units=len(latest),
        ),
    )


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
    metrics = compute_metrics(valid, expected=expected, end=end).model_dump()
    # Preserve the original response shape and empty totals for seed callers.
    for field in ("bed_days", "occupied_bed_days"):
        metrics["period"][field] = metrics["period"][field] or 0
    for field in ("beds", "occupied"):
        metrics["latest_day"][field] = metrics["latest_day"][field] or 0
    return {"synthetic_only": True, "scope": {"start": start.isoformat(), "end": end.isoformat(), "expected_units": sorted(expected_units)},
            **metrics,
            "issues": [i.__dict__ for i in issues], "missing_or_invalid_unit_days": missing,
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
