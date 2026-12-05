"""Versioned contracts for the local synthetic workflow."""

from datetime import date, datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StrictStr, model_validator


SCHEMA_VERSION = "1.0"
DEMO_UNITS = ("DEMO-A", "DEMO-B", "DEMO-C")
Unit = Literal["DEMO-A", "DEMO-B", "DEMO-C"]
SourceKind = Literal["demo", "csv", "xlsx"]
FileKind = Literal["csv", "xlsx"]
RunState = Literal["validated", "analyzed"]
Column = Literal["unit", "day", "beds", "occupied"]
IssueCode = Literal[
    "missing_value", "unknown_unit", "invalid_date", "date_out_of_scope", "invalid_integer",
    "negative_value", "value_too_large", "occupied_exceeds_capacity", "duplicate_unit_day",
]
HeaderName = Annotated[StrictStr, Field(pattern=r"^[A-Za-z_][A-Za-z0-9_ -]{0,63}$")]


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Scope(Contract):
    start: Annotated[date, Field(strict=True)]
    end: Annotated[date, Field(strict=True)]
    expected_units: Annotated[tuple[Unit, ...], Field(min_length=1, max_length=3)]

    @model_validator(mode="after")
    def check_scope(self):
        if not 0 <= (self.end - self.start).days < 90:
            raise ValueError("Scope must include 1 to 90 calendar days.")
        if len(set(self.expected_units)) != len(self.expected_units):
            raise ValueError("Expected demo units must be unique.")
        return self


class ColumnMapping(Contract):
    unit: HeaderName
    day: HeaderName
    beds: HeaderName
    occupied: HeaderName

    @model_validator(mode="after")
    def check_unique(self):
        if len(set(self.model_dump().values())) != 4:
            raise ValueError("Mapping requires four distinct headers.")
        return self


class ImportMetadata(Contract):
    synthetic_only: Annotated[bool, Field(strict=True)]
    scope: Scope
    mapping: ColumnMapping

    @model_validator(mode="after")
    def require_synthetic_data(self):
        if not self.synthetic_only:
            raise ValueError("Synthetic-only attestation is required.")
        return self


class RowEvidence(Contract):
    line: int
    unit: Unit
    day: date
    beds: int
    occupied: int


class QualityIssue(Contract):
    line: int
    code: IssueCode
    field: Column | None = None


class UnitDayGap(Contract):
    unit: Unit
    day: date
    status: Literal["missing", "invalid"]


class QualitySummary(Contract):
    input_rows: int
    valid_rows: int
    quarantined_rows: int
    issue_count: int


class PeriodMetrics(Contract):
    bed_days: int | None
    occupied_bed_days: int | None
    occupancy_pct: float | None


class DayMetrics(Contract):
    beds: int | None
    occupied: int | None
    occupancy_pct: float | None
    reporting_units: int


class Metrics(Contract):
    expected_unit_days: int
    valid_unit_days: int
    completeness_pct: float
    period: PeriodMetrics
    latest_day: DayMetrics


Position = Annotated[int, Field(ge=1, le=4)]


class SourceColumns(Contract):
    unit: Position
    day: Position
    beds: Position
    occupied: Position


class Source(Contract):
    kind: SourceKind
    sha256: str | None = None
    generator_version: Literal["seed-v1"] | None = None
    columns: SourceColumns | None = None


class Preview(Contract):
    schema_version: Literal["1.0"] = SCHEMA_VERSION
    synthetic_only: Literal[True] = True
    scope: Scope
    source: Source
    quality: QualitySummary
    issues: tuple[QualityIssue, ...]


class AuditEvent(Contract):
    status: RunState
    at: datetime


class RunSummary(Contract):
    schema_version: Literal["1.0"] = SCHEMA_VERSION
    synthetic_only: Literal[True] = True
    id: UUID
    created_at: datetime
    status: Literal["analyzed"] = "analyzed"
    source: Source
    scope: Scope
    quality: QualitySummary


class RunDetail(RunSummary):
    metrics: Metrics
    report_status: Literal["draft_requires_human_review"] = "draft_requires_human_review"
    audit: tuple[AuditEvent, ...]


class Page[T](Contract):
    items: tuple[T, ...]
    total: int
    limit: int
    offset: int


class ErrorDetails(Contract):
    code: str
    message: str


class ErrorBody(Contract):
    error: ErrorDetails
