from app.agents.architecture import ArchitectureAgent
from app.agents.planner import PlannerAgent
from app.agents.requirement import RequirementAgent
from app.agents.risk import RiskAgent
from app.llm.mock import MockLLMProvider
from app.models.schemas import (
    ArchitectureDecision,
    RequirementAnalysis,
    RiskAnalysis,
    TaskPlan,
)


def test_requirement_agent() -> None:
    result = RequirementAgent(MockLLMProvider()).run("Build a URL shortener with analytics")

    assert isinstance(result, RequirementAnalysis)
    assert "Create a short URL" in result.functional_requirements


def test_architecture_agent() -> None:
    requirement = RequirementAgent(MockLLMProvider()).run("Build a URL shortener")

    result = ArchitectureAgent(MockLLMProvider()).run(requirement)

    assert isinstance(result, ArchitectureDecision)
    assert result.style == "Modular Monolith"
    assert "POST /urls" in result.api_endpoints


def test_risk_agent() -> None:
    requirement = RequirementAgent(MockLLMProvider()).run("Build a URL shortener")

    result = RiskAgent(MockLLMProvider()).run(requirement)

    assert isinstance(result, RiskAnalysis)
    assert result.overall_risk == "MEDIUM"
    assert result.risks


def test_planner_agent() -> None:
    provider = MockLLMProvider()
    requirement = RequirementAgent(provider).run("Build a URL shortener")
    architecture = ArchitectureAgent(provider).run(requirement)

    result = PlannerAgent(provider).run(requirement, architecture)

    assert isinstance(result, TaskPlan)
    assert [task.id for task in result.tasks] == [
        "T1",
        "T2",
        "T3",
        "T4",
        "T5",
        "T6",
        "T7",
    ]


def test_planner_returns_task_dependencies() -> None:
    provider = MockLLMProvider()
    requirement = RequirementAgent(provider).run("Build a URL shortener")
    architecture = ArchitectureAgent(provider).run(requirement)

    plan = PlannerAgent(provider).run(requirement, architecture)
    dependencies = {task.id: task.dependencies for task in plan.tasks}

    assert dependencies["T1"] == []
    assert dependencies["T3"] == ["T1", "T2"]
    assert dependencies["T7"] == ["T6"]
