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
    verifier_version: str = "2.2.0"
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


AnalyticalClassification = Literal[
    "clinical_performance",
    "routine_fluctuation",
    "activity_change",
    "capacity_constraint",
    "equipment_interruption",
    "chronic_recurring",
    "data_quality_anomaly",
    "potential_achievement",
    "unsupported_blocked",
]

OperationalInputCategory = Literal[
    "human_resources",
    "infrastructure",
    "equipment",
    "medications",
    "medical_supplies",
    "financing",
    "data_governance",
    "unknown",
]

FindingReviewStatus = Literal["DRAFT", "REVIEWED", "CORRECTED", "APPROVED", "ABSTAINED"]

CorrectionType = Literal[
    "one_time_data_correction",
    "facility_specific_knowledge",
    "methodological_improvement",
    "reporting_language_preference",
    "candidate_policy_change",
]


class StructuredAnalyticalFinding(Contract):
    """Canonical Section 7 analytical finding contract with full evidence & policy provenance."""

    finding_id: str
    facility_id: str | None = None
    facility_code: str = "NETWORK"
    facility_name_ar: str = ""
    facility_name_en: str = ""
    reporting_period: str
    medical_service: str = "CRITICAL_CARE"
    medical_service_ar: str = "الرعايات المركزة والمتوسطة"
    care_type: Literal["all", "intensive", "intermediate"] = "all"
    specialty_code: str | None = None
    metric_id: str
    verified_value: str | None = None
    unit: Literal["percent", "days", "beds", "cases", "patients_per_bed", "bed_days", "count"] = "percent"
    comparison_baseline_period: str | None = None
    comparison_baseline_value: str | None = None
    change_direction: Literal["increase", "decrease", "unchanged", "none"] = "none"
    change_magnitude_pct: str | None = None
    finding_category: Literal[
        "important_urgent_observation",
        "chronic_observation",
        "important_non_urgent_observation",
        "positive_finding",
    ]
    analytical_classification: AnalyticalClassification
    analytical_significance: Literal["critical", "high", "moderate", "informational", "blocked"] = "informational"
    clinical_context: str = ""
    clinical_context_en: str = ""
    operational_context: str = ""
    operational_context_en: str = ""
    documented_cause_ar: str | None = None
    documented_cause_en: str | None = None
    documented_event_ids: tuple[str, ...] = ()
    institutional_priority: str = "P1"
    relevant_operational_input: OperationalInputCategory = "unknown"
    source_evidence_ids: tuple[str, ...] = ()
    cell_evidence: tuple[dict[str, Any], ...] = ()
    policy_version: str = "v1.0-provisional"
    analyst_review_status: FindingReviewStatus = "DRAFT"
    suggested_action_ar: str = ""
    suggested_action_en: str = ""
    uncertainty_or_abstention_reason: str | None = None
    narrative_ar: str = ""
    narrative_en: str = ""
    version_no: int = 1


class DiscrepancyAssessment(Contract):
    """Structured Section 6 discrepancy assessment produced by REC-CC-01 diagnostics."""

    issue_id: str
    discrepancy_type: str
    facility_id: str | None = None
    facility_code: str = "UNKNOWN"
    facility_name_ar: str = ""
    period_key: str
    care_type: str | None = None
    specialty_code: str | None = None
    metric_key: str
    competing_values: dict[str, Any] = Field(default_factory=dict)
    calculated_difference: float | None = None
    relative_diff_pct: float | None = None
    source_document_ids: tuple[str, ...] = ()
    worksheets: tuple[str, ...] = ()
    cell_references: tuple[dict[str, Any], ...] = ()
    metric_definition: dict[str, Any] = Field(default_factory=dict)
    applicable_policy: str = "master_authoritative_critical_care"
    proposed_resolution: str = "manual_only"
    proposed_value: float | None = None
    supporting_evidence: tuple[dict[str, Any], ...] = ()
    historical_corrections: tuple[dict[str, Any], ...] = ()
    documented_explanations: tuple[dict[str, Any], ...] = ()
    historical_decisions: tuple[dict[str, Any], ...] = ()
    required_analyst_action_ar: str = ""
    required_analyst_action_en: str = ""
    status: Literal[
        "OPEN",
        "PROPOSED_BY_POLICY",
        "PENDING_CLARIFICATION",
        "ESCALATED",
        "RESOLVED",
        "ABSTAINED_PENDING_CLARIFICATION",
        "SUPERSEDED",
    ] = "OPEN"


class OperationalContextEventCreate(Contract):
    facility_id: str
    period_key: Annotated[str, Field(pattern=r"^\d{4}-\d{2}$")]
    service_code: str = "CRITICAL_CARE"
    specialty_code: str | None = None
    event_type: Literal[
        "equipment_fault",
        "equipment_repair",
        "bed_activation",
        "bed_renovation",
        "service_shutdown",
        "service_transfer",
        "staffing_change",
        "facility_response",
        "other",
    ]
    input_category: OperationalInputCategory = "unknown"
    priority_code: Annotated[str, Field(pattern=r"^P(1[01]|[1-9])$")] = "P1"
    summary_ar: Annotated[str, Field(min_length=3, max_length=600)]
    summary_en: Annotated[str, Field(min_length=3, max_length=600)]
    documented_source_ref: Annotated[str, Field(min_length=2, max_length=200)]
    effective_from: str = "2026-10-01"
    effective_to: str | None = None
    verification_status: Literal[
        "documented_verified", "facility_reported", "pending_verification"
    ] = "documented_verified"


class ServiceApplicabilityUpsert(Contract):
    facility_id: str
    service_code: str = "CRITICAL_CARE"
    specialty_code: str = ""
    applicable_flag: bool
    effective_from: str = "2026-01-01"
    effective_to: str | None = None
    rationale: Annotated[str, Field(min_length=3, max_length=400)]


class AnalystCorrectionRequest(Contract):
    correction_type: CorrectionType
    corrected_category: Literal[
        "important_urgent_observation",
        "chronic_observation",
        "important_non_urgent_observation",
        "positive_finding",
    ] | None = None
    corrected_classification: AnalyticalClassification | None = None
    corrected_narrative_ar: Annotated[str, Field(min_length=5, max_length=1200)] | None = None
    corrected_narrative_en: Annotated[str, Field(min_length=5, max_length=1200)] | None = None
    corrected_priority: Annotated[str, Field(pattern=r"^P(1[01]|[1-9])$")] | None = None
    corrected_input_category: OperationalInputCategory | None = None
    corrected_suggested_action_ar: Annotated[str, Field(min_length=3, max_length=600)] | None = None
    correction_reason: Annotated[str, Field(min_length=5, max_length=800)]
    supporting_evidence: tuple[str, ...] = ()
    policy_reference: str | None = None
    applicable_facility_or_service: str | None = None


class AnalystCorrectionRecord(Contract):
    id: str
    finding_id: str
    task_id: str
    facility_id: str | None = None
    service_code: str
    correction_type: CorrectionType
    original_finding: dict[str, Any]
    corrected_finding: dict[str, Any]
    correction_reason: str
    supporting_evidence: tuple[str, ...] = ()
    policy_reference: str | None = None
    reviewer_id: str
    reviewer_username: str | None = None
    finding_version_no: int
    promotes_to_global_policy: Literal[False] = False
    created_at: str


class UnifiedAnalyticalOutputContract(Contract):
    """Single verified analytical source contract for all Phase 1C multi-format deliverables."""

    contract_version: str = "1.0.0"
    task_id: str
    snapshot_id: str | None = None
    snapshot_sha256: str | None = None
    snapshot_status: Literal["DRAFT", "SUBMITTED", "APPROVED", "SUPERSEDED", "UNSEALED"] = "UNSEALED"
    period_key: str | None = None
    reference_period_key: str | None = None
    data_classification: str = "synthetic_demonstration"
    policy_versions: tuple[str, ...] = ()
    kpi_summary: dict[str, Any] = Field(default_factory=dict)
    facility_comparison: tuple[dict[str, Any], ...] = ()
    specialty_comparison: tuple[dict[str, Any], ...] = ()
    non_applicable_facilities: tuple[dict[str, Any], ...] = ()
    verified_claims: tuple[VerifiedClaim, ...] = ()
    structured_findings: tuple[StructuredAnalyticalFinding, ...] = ()
    official_arabic_sections: dict[str, tuple[dict[str, Any], ...]] = Field(default_factory=dict)
    internal_discrepancy_register: tuple[DiscrepancyAssessment, ...] = ()
    analyst_corrections: tuple[AnalystCorrectionRecord, ...] = ()
    arabic_report_preview: str = ""
    verification_report: VerificationReport | None = None
    target_formats: tuple[str, ...] = (
        "excel_workbook",
        "official_arabic_word",
        "corresponding_pdf",
        "powerpoint_presentation",
        "analytical_charts",
        "executive_summary",
        "internal_discrepancy_register",
    )


class AgentTaskResult(Contract):
    narrative_ar: str
    narrative_en: str
    findings: tuple[AgentFinding, ...] = ()
    verified_claims: tuple[VerifiedClaim, ...] = ()
    structured_findings: tuple[StructuredAnalyticalFinding, ...] = ()
    discrepancy_register: tuple[DiscrepancyAssessment, ...] = ()
    arabic_report_preview: str = ""
    output_contract: UnifiedAnalyticalOutputContract | None = None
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

