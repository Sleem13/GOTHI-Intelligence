"""Public Copilot schemas and internal plan contracts."""

from datetime import date
from typing import Annotated, Literal
from uuid import UUID

from pydantic import Field, model_validator

from .alerts import Detection
from .contracts import Contract, QualityIssue, RowEvidence, Source, Unit, UnitDayGap
from .kpis import BlockingCode, Definition
from .reporting import Group, State, Version


Language = Literal["ar", "en"]
Intent = Literal["runs", "kpis", "capacity", "compare", "trend", "quality", "evidence",
                 "alerts", "diagnose", "reports", "report_status", "draft"]
ToolName = Literal["runs", "kpis", "capacity", "compare", "trend", "quality", "evidence",
                   "alerts", "reports", "report_status", "draft"]
AgentName = Literal["analytics", "data_quality", "diagnostic", "reporting", "evidence_verification"]
RunState = Literal["QUEUED", "RUNNING", "SUCCEEDED", "ABSTAINED", "REFUSED", "FAILED", "CANCELLED",
                   "AWAITING_CONFIRMATION"]
ProviderMode = Literal["deterministic", "local", "external"]
VERSION = "1.0.0"


class Selection(Contract):
    run_id: UUID | None = None
    facilities: Annotated[tuple[Unit, ...], Field(max_length=3)] = ()
    start: date | None = None
    end: date | None = None
    report_id: UUID | None = None
    report_version: Annotated[int, Field(strict=True, ge=1, le=1_000_000)] | None = None

    @model_validator(mode="after")
    def complete_scope(self):
        if len(set(self.facilities)) != len(self.facilities):
            raise ValueError("Facility selections must be distinct.")
        if (self.start is None) != (self.end is None):
            raise ValueError("Enter both dates.")
        if self.start and self.end and not 0 <= (self.end - self.start).days < 90:
            raise ValueError("Use an ordered period of at most 90 calendar days.")
        if (self.report_id is None) != (self.report_version is None):
            raise ValueError("Specify both the report and its version.")
        if self.report_id is not None and self.run_id is not None:
            raise ValueError("Select one dataset or released report.")
        return self


class Question(Contract):
    question: Annotated[str, Field(min_length=1, max_length=480, pattern=r"\S")]
    language: Language = "ar"
    selection: Selection = Selection()


class Confirmation(Contract):
    confirmed: Annotated[bool, Field(strict=True)]

    @model_validator(mode="after")
    def explicitly_confirmed(self):
        if not self.confirmed:
            raise ValueError("An explicit confirmation is required.")
        return self


class Grant(Contract):
    facilities: Annotated[tuple[Unit, ...], Field(max_length=3)]

    @model_validator(mode="after")
    def unique_units(self):
        if len(set(self.facilities)) != len(self.facilities):
            raise ValueError("Facility selections must be distinct.")
        return self


class Plan(Contract):
    intent: Intent
    agent: AgentName
    tools: Annotated[tuple[ToolName, ...], Field(min_length=1, max_length=3)]


class Reference(Contract):
    run_id: UUID
    source: Source
    start: date
    end: date
    facilities: tuple[Unit, ...]
    report_id: UUID | None = None
    report_version: int | None = None
    report_status: State | None = None
    snapshot_sha256: str | None = None


class AgentAlert(Detection):
    id: UUID
    created_at: str
    status: Literal["OPEN", "ACKNOWLEDGED"]


class Fact(Contract):
    tool: ToolName
    references: tuple[Reference, ...] = ()
    definitions: tuple[Definition, ...] = ()
    groups: tuple[Group, ...] = ()
    rows: tuple[RowEvidence, ...] = ()
    issues: tuple[QualityIssue, ...] = ()
    gaps: tuple[UnitDayGap, ...] = ()
    alerts: tuple[AgentAlert, ...] = ()
    blocking_rules: tuple[BlockingCode, ...] = ()
    truncated: bool = False
    draft: Version | None = None


class ToolSummary(Contract):
    name: ToolName
    version: str = VERSION
    access: Literal["read", "write"]
    outcome: Literal["success", "refused", "failed"]
    duration_ms: float


class Answer(Contract):
    message: str
    facts: tuple[Fact, ...] = ()


class Execution(Contract):
    id: UUID
    actor_id: UUID
    correlation_id: UUID
    created_at: str
    state: RunState
    language: Language
    intent: Intent | None = None
    agent: AgentName | None = None
    agent_version: str = VERSION
    verifier_version: str = VERSION
    provider: ProviderMode = "deterministic"
    model: str | None = None
    provider_error: Literal["provider_unavailable", "provider_invalid"] | None = None
    evidence: Literal["pending", "verified", "rejected", "not_applicable"] = "pending"
    tools: tuple[ToolSummary, ...] = ()
    error: str | None = None
    duration_ms: float | None = None
    answer: Answer | None = None


class Catalog(Contract):
    facilities: tuple[Unit, ...]
    runs: tuple[Reference, ...]
    reports: tuple[Reference, ...]
    provider: ProviderMode
    model: str | None = None
