"""Validate synthetic unit-days, retain safe evidence, and calculate KPIs."""

import re
from collections import Counter
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from hashlib import sha256
from typing import cast

from .contracts import (
    DEMO_UNITS, Column, FileKind, ImportMetadata, IssueCode, Metrics, Preview, QualityIssue,
    QualitySummary, RowEvidence, Scope, Source, Unit, UnitDayGap,
)
from .core import compute_metrics, domain_issues, synthetic_rows
from .intake import SourceRows, mapped_rows


MAX_COUNT = 1_000_000


@dataclass(frozen=True)
class Validation:
    rows: tuple[RowEvidence, ...]
    issues: tuple[QualityIssue, ...]
    gaps: tuple[UnitDayGap, ...]
    quality: QualitySummary


@dataclass(frozen=True)
class Workflow:
    source: Source
    scope: Scope
    validation: Validation

    def preview(self) -> Preview:
        return Preview(scope=self.scope, source=self.source, quality=self.validation.quality, issues=self.validation.issues[:20])

    def analyze(self) -> Metrics:
        return compute_metrics(
            self.validation.rows,
            expected=len(self.scope.expected_units) * ((self.scope.end - self.scope.start).days + 1),
            end=self.scope.end,
        )


def read_day(value: object) -> date | None:
    if isinstance(value, datetime):
        return value.date() if value.time() == time.min and value.tzinfo is None else None
    if isinstance(value, date):
        return value
    if isinstance(value, str) and re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
        try:
            return date.fromisoformat(value)
        except ValueError:
            return None
    return None


def issue_for_day(value: object, day: date | None, scope: Scope) -> IssueCode | None:
    if value is None or value == "":
        return "missing_value"
    if day is None:
        return "invalid_date"
    if not scope.start <= day <= scope.end:
        return "date_out_of_scope"
    return None


def read_count(value: object) -> tuple[int | None, IssueCode | None]:
    if value is None or value == "":
        return None, "missing_value"
    if isinstance(value, str) and re.fullmatch(r"-?[0-9]+", value):
        if len(value.lstrip("-0")) > 7:
            return None, "negative_value" if value.startswith("-") else "value_too_large"
        digits = value.lstrip("-0") or "0"
        value = -int(digits) if value.startswith("-") else int(digits)
    if type(value) is not int:
        return None, "invalid_integer"
    if abs(value) > MAX_COUNT:
        return None, "negative_value" if value < 0 else "value_too_large"
    return value, None


def validate_rows(rows: SourceRows, scope: Scope) -> Validation:
    identities: dict[int, tuple[Unit, date]] = {}
    candidates: list[RowEvidence] = []
    issues: list[QualityIssue] = []
    input_rows = 0
    for line, (unit, raw_day, raw_beds, raw_occupied) in rows:
        input_rows += 1
        day = read_day(raw_day)
        beds, beds_issue = read_count(raw_beds)
        occupied, occupied_issue = read_count(raw_occupied)
        unit_valid = isinstance(unit, str) and unit in scope.expected_units
        unit_issue: IssueCode | None = None
        if unit is None or unit == "":
            unit_issue = "missing_value"
        elif not unit_valid:
            unit_issue = "unknown_unit"

        checks: tuple[tuple[Column, IssueCode | None], ...] = (
            ("unit", unit_issue), ("day", issue_for_day(raw_day, day, scope)),
            ("beds", beds_issue), ("occupied", occupied_issue),
        )
        issues.extend(QualityIssue(line=line, code=code, field=field) for field, code in checks if code)
        if unit_valid and day is not None and scope.start <= day <= scope.end:
            identity = (cast(Unit, unit), day)
            identities[line] = identity
            if beds is not None and occupied is not None:
                candidates.append(RowEvidence(line=line, unit=identity[0], day=day, beds=beds, occupied=occupied))
        if beds is not None and occupied is not None:
            issues.extend(QualityIssue(line=line, code=code) for code in domain_issues(beds, occupied))
        elif beds is not None and beds < 0:
            issues.append(QualityIssue(line=line, code="negative_value", field="beds"))
        elif occupied is not None and occupied < 0:
            issues.append(QualityIssue(line=line, code="negative_value", field="occupied"))

    counts = Counter(identities.values())
    issues.extend(QualityIssue(line=line, code="duplicate_unit_day") for line, key in identities.items() if counts[key] > 1)
    quarantined = {issue.line for issue in issues}
    valid = tuple(row for row in candidates if row.line not in quarantined)
    covered = {(row.unit, row.day) for row in valid}
    gaps = []
    for offset in range((scope.end - scope.start).days + 1):
        day = scope.start + timedelta(days=offset)
        for expected_unit in sorted(scope.expected_units):
            key = (expected_unit, day)
            if key not in covered:
                gaps.append(UnitDayGap(unit=expected_unit, day=day, status="invalid" if key in counts else "missing"))

    return Validation(
        rows=valid, issues=tuple(sorted(issues, key=lambda issue: (issue.line, issue.code, issue.field or ""))),
        gaps=tuple(gaps), quality=QualitySummary(input_rows=input_rows, valid_rows=len(valid),
                                                quarantined_rows=len(quarantined), issue_count=len(issues)),
    )


def import_workflow(content: bytes, kind: FileKind, metadata: ImportMetadata) -> Workflow:
    with mapped_rows(content, kind, metadata.mapping) as (columns, rows):
        validation = validate_rows(rows, metadata.scope)
    source = Source(kind=kind, sha256=sha256(content).hexdigest(), columns=columns)
    return Workflow(source, metadata.scope, validation)


def demo_workflow() -> Workflow:
    rows, _, start, end = synthetic_rows()
    scope = Scope(start=start, end=end, expected_units=DEMO_UNITS)
    source_rows = ((line, (row.unit, row.day, row.beds, row.occupied)) for line, row in enumerate(rows, 1))
    return Workflow(Source(kind="demo", generator_version="seed-v1"), scope, validate_rows(source_rows, scope))
