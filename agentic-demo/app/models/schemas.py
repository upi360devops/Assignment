from datetime import UTC, datetime
from typing import Literal

from pydantic import BaseModel, Field


class RequirementAnalysis(BaseModel):
    original_requirement: str
    summary: str
    functional_requirements: list[str]
    non_functional_requirements: list[str]
    assumptions: list[str]
    ambiguities: list[str]


class ArchitectureDecision(BaseModel):
    style: str
    components: list[str]
    api_endpoints: list[str]
    persistence: str
    data_flow: list[str]
    tradeoffs: list[str]


class RiskAnalysis(BaseModel):
    risks: list[str]
    mitigations: list[str]
    overall_risk: str


class TaskItem(BaseModel):
    id: str
    title: str
    description: str
    dependencies: list[str]
    status: str = "pending"


class TaskPlan(BaseModel):
    tasks: list[TaskItem]


class GeneratedFile(BaseModel):
    path: str
    content: str


class GeneratedApplicationFile(GeneratedFile):
    path: Literal["app.py", "database.py", "README.md"]


class GeneratedImplementation(BaseModel):
    files: list[GeneratedApplicationFile] = Field(min_length=3, max_length=3)
    notes: list[str] = Field(default_factory=list)


class GeneratedTestSuite(BaseModel):
    files: list[GeneratedFile]
    notes: list[str] = Field(default_factory=list)


class ImplementationResult(BaseModel):
    success: bool
    generated_files: list[str]
    notes: list[str]
    method: str = "controlled"
    fallback_reason: str | None = None


class TestAnalysis(BaseModel):
    summary: str
    findings: list[str]
    recommendations: list[str]


class TestResult(BaseModel):
    success: bool
    total: int
    passed: int
    failed: int
    failures: list[str]
    analysis: TestAnalysis | None = None
    method: str = "controlled"
    fallback_reason: str | None = None
    generated_test_file: str | None = None
    test_generation_method: str = "controlled"
    test_generation_notes: list[str] = Field(default_factory=list)
    test_generation_fallback_reason: str | None = None


class ValidationResult(BaseModel):
    success: bool
    checks: list[str]
    warnings: list[str]
    overall_status: str


class BrownfieldAnalysis(BaseModel):
    inspected_files: list[str]
    impacted_files: list[str]
    required_changes: list[str]
    potential_api: str


class AgentExecution(BaseModel):
    name: str
    status: str = "waiting"
    model: str | None = None
    started_at: datetime | None = None
    completed_at: datetime | None = None
    duration_seconds: float | None = None
    message: str | None = None


class ActivityEntry(BaseModel):
    timestamp: datetime = Field(default_factory=lambda: datetime.now(UTC))
    message: str


def default_agent_executions() -> dict[str, AgentExecution]:
    names = {
        "requirement": "Requirement Agent",
        "architecture": "Architecture Agent",
        "risk": "Risk Agent",
        "planner": "Planner Agent",
        "approval": "Human Approval",
        "implementation": "Implementation Agent",
        "testing": "Test Agent",
        "repair": "Repair Agent",
        "validation": "Validation Agent",
    }
    return {key: AgentExecution(name=name) for key, name in names.items()}


class WorkflowState(BaseModel):
    workflow_id: str
    requirement: str
    scenario: str = "default"
    simulate_test_failure: bool = False
    status: str = "created"
    requirement_analysis: RequirementAnalysis | None = None
    brownfield_analysis: BrownfieldAnalysis | None = None
    architecture: ArchitectureDecision | None = None
    risk_analysis: RiskAnalysis | None = None
    task_plan: TaskPlan | None = None
    approved: bool = False
    implementation: ImplementationResult | None = None
    test_result: TestResult | None = None
    validation: ValidationResult | None = None
    repair_attempted: bool = False
    started_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    completed_at: datetime | None = None
    duration_seconds: float | None = None
    agent_executions: dict[str, AgentExecution] = Field(default_factory=default_agent_executions)
    activity_log: list[ActivityEntry] = Field(default_factory=list)
