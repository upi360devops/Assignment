import pytest

from app.agents.brownfield import KNOWN_FILES, BrownfieldAgent
from app.agents.requirement import RequirementAgent
from app.demo_scenarios import AMBIGUOUS, BROWNFIELD, GREENFIELD
from app.llm.mock import MockLLMProvider
from app.workflow.orchestrator import start_workflow
from app.workflow.store import workflow_store


def setup_function() -> None:
    workflow_store.clear()


def test_predefined_scenarios() -> None:
    assert GREENFIELD.requirement == (
        "Build a scalable URL shortener service with APIs, persistence and analytics."
    )
    assert AMBIGUOUS.requirement == ("Make our URL shortener faster and improve analytics.")
    assert BROWNFIELD.requirement == (
        "Enhance the existing URL shortener to support click analytics."
    )


def test_ambiguous_scenario_produces_explicit_assumptions_and_ambiguities() -> None:
    analysis = RequirementAgent(MockLLMProvider()).run(
        AMBIGUOUS.requirement,
        AMBIGUOUS.name,
    )

    assert analysis.assumptions == [
        "prototype target under 200 ms locally",
        "click-count analytics only",
        "no authentication",
        "single-region architecture",
    ]
    assert analysis.ambiguities == [
        "expected latency target unspecified",
        "traffic volume unspecified",
        "required analytics unspecified",
        "retention requirements unspecified",
    ]


def test_brownfield_agent_inspects_only_known_files() -> None:
    analysis = BrownfieldAgent().run()

    assert analysis.inspected_files == list(KNOWN_FILES)
    assert analysis.impacted_files == [
        "legacy_url_service.py",
        "tests/test_legacy.py",
    ]
    assert analysis.required_changes == [
        "add click_count persistence",
        "increment click count during redirect",
        "expose analytics endpoint",
    ]
    assert analysis.potential_api == "GET /urls/{short_code}/analytics"


def test_brownfield_workflow_contains_impact_analysis() -> None:
    state = start_workflow(BROWNFIELD.requirement, BROWNFIELD.name)

    assert state.brownfield_analysis is not None
    assert "Brownfield impact analysis completed" in [entry.message for entry in state.activity_log]
    assert state.status == "awaiting_approval"


@pytest.mark.parametrize("scenario", [GREENFIELD, AMBIGUOUS])
def test_non_brownfield_workflow_skips_impact_analysis(scenario) -> None:
    state = start_workflow(scenario.requirement, scenario.name)

    assert state.brownfield_analysis is None
    assert state.status == "awaiting_approval"
