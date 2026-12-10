"""Public Copilot schemas and internal plan contracts."""

from datetime import date
from typing import Annotated, Any, Literal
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


# ---------------------------------------------------------------------------
# Phase 1A Agent-First Runtime Contracts (/v2/agent/*)
# ---------------------------------------------------------------------------

AgentTaskState = Literal[
    "QUEUED",
    "PLANNING",
    "RUNNING",
    "PAUSED",
    "AWAITING_CONFIRMATION",
    "SUCCEEDED",
    "PARTIAL_SUCCEEDED",
    "ABSTAINED",
    "REFUSED",
    "FAILED",
    "CANCELLED",
]
AgentExecutionTier = Literal["deterministic", "mock_provider", "local_llm", "external_llm"]
AgentMode = Literal["synthetic", "official"]
AgentEvidenceStatus = Literal["pending", "verified", "rejected", "not_applicable"]
AgentStepStatus = Literal["PENDING", "RUNNING", "SUCCEEDED", "FAILED", "REFUSED", "SKIPPED"]


class TaskScopeHints(Contract):
    facility_id: Annotated[str, Field(max_length=64)] | None = None
    facility_code: Annotated[str, Field(max_length=64)] | None = None
    reporting_group_id: Annotated[str, Field(max_length=64)] | None = None
    period_key: Annotated[str, Field(pattern=r"^20\d{2}-(0[1-9]|1[0-2])$")] | None = None
    reference_period_key: Annotated[str, Field(pattern=r"^20\d{2}-(0[1-9]|1[0-2])$")] | None = None
    care_type: Literal["all", "intensive", "intermediate"] = "all"
    specialty_code: Annotated[str, Field(max_length=64)] | None = None
    run_id: UUID | None = None
    threshold_pct: Annotated[str, Field(max_length=16)] = "25"
    operator: Literal[">=", ">", "<=", "<"] = ">="
    round_baseline_before_pct_change: bool | None = None


class AgentTaskRequest(Contract):
    task: Annotated[str, Field(min_length=2, max_length=2000, pattern=r"\S")]
    language: Language = "ar"
    mode: AgentMode = "synthetic"
    scope_hints: TaskScopeHints = TaskScopeHints()
    max_steps: Annotated[int, Field(strict=True, ge=1, le=12)] = 10
    max_replans: Annotated[int, Field(strict=True, ge=0, le=3)] = 2


class TaskStep(Contract):
    step_id: str
    tool_name: str
    title_ar: str
    title_en: str
    arguments: dict[str, Any] = Field(default_factory=dict)
    depends_on: tuple[str, ...] = ()
    requires_confirmation: bool = False
    status: AgentStepStatus = "PENDING"
    attempts: int = 0
    error_code: str | None = None
    output_digest: str | None = None


class TaskPlan(Contract):
    plan_version: int = 1
    goal_ar: str
    goal_en: str
    subtasks: tuple[str, ...] = ()
    steps: tuple[TaskStep, ...] = ()
    generated_by_tier: AgentExecutionTier = "deterministic"
    provider_name: str = "deterministic"
    model: str | None = None


class ToolTraceEntry(Contract):
    seq: int
    step_id: str
    tool_name: str
    tool_version: str
    access_mode: Literal["read", "write_requires_confirmation"]
    status: Literal["SUCCEEDED", "FAILED", "REFUSED", "RETRIED"]
    arguments_redacted: dict[str, Any] = Field(default_factory=dict)
    output_digest: str | None = None
    duration_ms: float
    error_code: str | None = None
    recorded_at: str


class AgentCheckpoint(Contract):
    checkpoint_seq: int
    plan_version: int
    state: AgentTaskState
    completed_steps: tuple[str, ...] = ()
    working_memory: dict[str, Any] = Field(default_factory=dict)
    created_at: str


class AgentFinding(Contract):
    category_code: Literal[
        "important_urgent_observation",
        "chronic_observation",
        "important_non_urgent_observation",
        "positive_finding",
    ]
    category_label_ar: str
    category_label_en: str
    title_ar: str
    title_en: str
    narrative_ar: str
    narrative_en: str
    kpi_code: str | None = None
    facility_code: str | None = None
    provenance: dict[str, Any] = Field(default_factory=dict)


class VerifiedClaim(Contract):
    claim_id: str
    metric_id: str
    facility_id: str | None = None
    facility_code: str = "NETWORK"
    care_type: Literal["all", "intensive", "intermediate"] = "all"
    period_key: str
    value: str
    unit: Literal["percent", "days", "beds", "cases", "patients_per_bed", "bed_days", "count"]
    baseline_period_key: str | None = None
    baseline_value: str | None = None
    direction: Literal["increase", "decrease", "unchanged", "none"] = "none"
    snapshot_id: str | None = None
    source_evidence_ids: tuple[str, ...] = ()
    policy_version: str = "v1.0-provisional"


class VerificationReport(Contract):
    status: Literal["verified", "rejected", "not_applicable"]
    verifier_version: str = "2.1.0"
    numeric_checked_count: int = 0
    claims_checked_count: int = 0
    ungrounded_numbers: tuple[str, ...] = ()
    semantic_mismatches: tuple[str, ...] = ()
    causal_violations: tuple[str, ...] = ()
    fabricated_evidence_ids: tuple[str, ...] = ()
    deprecated_terms: tuple[str, ...] = ()
    missing_disclaimers: tuple[str, ...] = ()
    missing_provenance_findings: tuple[str, ...] = ()
    notes: tuple[str, ...] = ()


class AgentTaskResult(Contract):
    narrative_ar: str
    narrative_en: str
    findings: tuple[AgentFinding, ...] = ()
    verified_claims: tuple[VerifiedClaim, ...] = ()
    limitations_ar: tuple[str, ...] = ()
    limitations_en: tuple[str, ...] = ()
    policy_notices_ar: tuple[str, ...] = ()
    policy_notices_en: tuple[str, ...] = ()
    verified_metrics: dict[str, Any] = Field(default_factory=dict)
    pending_confirmation: dict[str, Any] | None = None
    confirmed_artifact: dict[str, Any] | None = None
    data_classification: str = "synthetic_demonstration"


class AgentTaskExecution(Contract):
    id: UUID
    actor_id: UUID
    correlation_id: UUID
    created_at: str
    updated_at: str
    language: Language
    mode: AgentMode = "synthetic"
    state: AgentTaskState
    execution_tier: AgentExecutionTier = "deterministic"
    provider_name: str = "deterministic"
    model: str | None = None
    provider_fallback: bool = False
    provider_error: str | None = None
    plan_version: int = 0
    replan_count: int = 0
    active_plan: TaskPlan | None = None
    plan_history: tuple[TaskPlan, ...] = ()
    evidence: AgentEvidenceStatus = "pending"
    verification: VerificationReport | None = None
    result: AgentTaskResult | None = None
    scope_facility_ids: tuple[str, ...] = ()
    error_code: str | None = None
    trace_count: int = 0
    checkpoint_count: int = 0

