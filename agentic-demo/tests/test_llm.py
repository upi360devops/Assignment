import pytest

from app.config import settings
from app.llm.mock import MockLLMProvider
from app.llm.provider import get_llm_provider
from app.models.schemas import (
    ArchitectureDecision,
    RequirementAnalysis,
    RiskAnalysis,
    TaskPlan,
)


@pytest.mark.parametrize("agent_name", ["requirement", "architecture", "risk", "planner"])
def test_mock_responses_are_deterministic(agent_name: str) -> None:
    provider = MockLLMProvider()
    prompt = "Build a URL shortener with analytics"

    assert provider.generate(agent_name, prompt) == provider.generate(agent_name, prompt)


@pytest.mark.parametrize(
    ("agent_name", "model"),
    [
        ("requirement", RequirementAnalysis),
        ("architecture", ArchitectureDecision),
        ("risk", RiskAnalysis),
        ("planner", TaskPlan),
    ],
)
def test_mock_responses_match_schemas(agent_name: str, model: type) -> None:
    response = MockLLMProvider().generate(agent_name, "Build a URL shortener")

    parsed = model.model_validate(response)

    assert parsed is not None


def test_mock_planner_dependencies_are_logical() -> None:
    response = MockLLMProvider().generate("planner", "Build a URL shortener")
    plan = TaskPlan.model_validate(response)

    assert plan.tasks[0].dependencies == []
    assert plan.tasks[-1].dependencies == ["T6"]
    assert all(task.status == "pending" for task in plan.tasks)


def test_provider_uses_mock_mode(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "llm_mode", "mock")

    assert isinstance(get_llm_provider(), MockLLMProvider)


def test_provider_rejects_unsupported_mode(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "llm_mode", "live")

    with pytest.raises(ValueError, match="Unsupported LLM_MODE: live"):
        get_llm_provider()
