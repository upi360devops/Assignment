import pytest

import app.workflow.orchestrator as orchestrator_module
from app.agents.implementation import TEST_TEMPLATE
from app.agents.requirement import RequirementAgent
from app.config import settings
from app.models.schemas import TestResult as WorkflowTestResult
from app.workflow.orchestrator import (
    analyze_workflow,
    create_workflow,
    execute_workflow,
    get_workflow,
    start_workflow,
)
from app.workflow.store import workflow_store


def setup_function() -> None:
    workflow_store.clear()


def test_workflow_starts_and_reaches_approval_gate() -> None:
    state = start_workflow("Build a URL shortener with analytics")

    assert state.workflow_id
    assert state.scenario == "greenfield"
    assert state.requirement_analysis is not None
    assert state.architecture is not None
    assert state.risk_analysis is not None
    assert state.task_plan is not None
    assert state.task_plan.tasks
    assert state.approved is False
    assert state.status == "awaiting_approval"
    messages = [entry.message for entry in state.activity_log]
    for message in [
        "Workflow started",
        "Requirement analysis completed",
        "Architecture analysis completed",
        "Risk analysis completed",
        "Task planning completed",
        "Waiting for human approval",
    ]:
        assert message in messages
    assert state.agent_executions["requirement"].status == "completed"
    assert state.agent_executions["architecture"].status == "completed"
    assert state.agent_executions["risk"].status == "completed"
    assert state.agent_executions["planner"].status == "completed"
    assert state.agent_executions["approval"].status == "approval_required"


def test_started_workflow_is_saved() -> None:
    state = start_workflow(
        "Build a URL shortener with analytics",
        scenario="brownfield",
    )

    saved_state = get_workflow(state.workflow_id)

    assert saved_state is state
    assert saved_state.scenario == "brownfield"


def test_requirement_execution_transitions_to_completed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "llm_mode", "mock")
    state = create_workflow("Build a URL shortener")
    assert state.agent_executions["requirement"].status == "waiting"
    original_run = RequirementAgent.run

    def observed_run(agent, requirement, scenario="greenfield"):
        assert state.agent_executions["requirement"].status == "running"
        assert state.agent_executions["requirement"].started_at is not None
        return original_run(agent, requirement, scenario)

    monkeypatch.setattr(RequirementAgent, "run", observed_run)

    result = analyze_workflow(state.workflow_id)

    execution = result.agent_executions["requirement"]
    assert execution.status == "completed"
    assert execution.completed_at is not None
    assert execution.duration_seconds is not None
    assert execution.message == "Requirement analysis completed"


def test_requirement_failure_is_visible(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "llm_mode", "mock")
    state = create_workflow("Build a URL shortener")

    def fail_requirement(*_args, **_kwargs):
        raise RuntimeError("Readable provider failure")

    monkeypatch.setattr(RequirementAgent, "run", fail_requirement)

    result = analyze_workflow(state.workflow_id)

    assert result.status == "failed"
    assert result.agent_executions["requirement"].status == "failed"
    assert result.agent_executions["requirement"].message == "Readable provider failure"
    assert result.implementation is None


def test_execute_workflow_requires_approval() -> None:
    state = start_workflow("Build a URL shortener with analytics")

    with pytest.raises(ValueError, match="must be approved"):
        execute_workflow(state.workflow_id)


def test_approved_workflow_executes_through_validation() -> None:
    state = start_workflow("Build a URL shortener with analytics")
    state.approved = True

    result = execute_workflow(state.workflow_id)

    assert result.implementation is not None
    assert result.implementation.success is True
    assert result.implementation.method == "controlled"
    assert result.test_result is not None
    assert result.test_result.success is True
    assert result.validation is not None
    assert result.validation.success is True
    assert result.validation.overall_status == "PASS"
    assert result.status == "completed"
    assert result.repair_attempted is False
    messages = [entry.message for entry in result.activity_log]
    for message in ["Implementation completed", "Test execution completed", "Validation completed"]:
        assert message in messages
    assert result.agent_executions["implementation"].status == "completed"
    assert result.agent_executions["testing"].status == "completed"
    assert result.agent_executions["validation"].status == "completed"


def test_simulated_failure_is_repaired_once_and_completes() -> None:
    state = start_workflow(
        "Build a URL shortener with analytics",
        simulate_test_failure=True,
    )
    state.approved = True

    result = execute_workflow(state.workflow_id)

    assert result.repair_attempted is True
    assert result.test_result is not None
    assert result.test_result.success is True
    assert result.validation is not None
    assert result.validation.success is True
    assert result.status == "completed"
    messages = [entry.message for entry in result.activity_log]
    for message in [
        "Implementation completed",
        "Initial tests failed",
        "Repair agent invoked",
        "Repair completed",
        "Tests re-executed",
        "Validation completed",
    ]:
        assert message in messages
    assert result.agent_executions["repair"].status == "completed"


def test_execute_missing_workflow_fails() -> None:
    with pytest.raises(ValueError, match="Workflow not found"):
        execute_workflow("missing")


def test_non_simulated_failure_does_not_invoke_specialized_repair(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    state = start_workflow("Build a URL shortener with analytics")
    state.approved = True

    monkeypatch.setattr(
        orchestrator_module.TestAgent,
        "run",
        lambda _agent, _task_plan=None: WorkflowTestResult(
            success=False,
            total=1,
            passed=0,
            failed=1,
            failures=["test infrastructure failure"],
        ),
    )

    result = execute_workflow(state.workflow_id)

    assert result.repair_attempted is False
    assert "Repair agent invoked" not in [entry.message for entry in result.activity_log]


def test_failed_ai_code_switches_to_controlled_implementation(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    state = start_workflow("Build a URL shortener with analytics")
    state.approved = True

    class FailingCodeProvider:
        def __init__(self) -> None:
            self.test_generation_calls = 0

        def generate(self, agent_name: str, _prompt: str) -> dict:
            if agent_name == "implementation":
                return {
                    "files": [
                        {
                            "path": "app.py",
                            "content": "from fastapi import FastAPI\napp = FastAPI()\n",
                        },
                        {"path": "database.py", "content": "import sqlite3\n"},
                        {"path": "README.md", "content": "# AI attempt\n"},
                    ],
                    "notes": [],
                }
            if agent_name == "test_generation":
                self.test_generation_calls += 1
                content = (
                    "def test_bad():\n    assert False\n"
                    if self.test_generation_calls == 1
                    else TEST_TEMPLATE
                )
                return {
                    "files": [
                        {
                            "path": "test_url_shortener.py",
                            "content": content,
                        }
                    ],
                    "notes": ["Generated tests independently"],
                }
            assert agent_name == "testing"
            return {
                "summary": "Reviewed pytest output",
                "findings": [],
                "recommendations": [],
            }

    monkeypatch.setattr(settings, "llm_mode", "ollama")
    monkeypatch.setattr(
        orchestrator_module,
        "get_llm_provider",
        lambda _timeout=None: FailingCodeProvider(),
    )

    result = execute_workflow(state.workflow_id)

    assert result.status == "completed"
    assert result.implementation is not None
    assert result.implementation.method == "controlled"
    assert result.implementation.fallback_reason == (
        "AI-generated implementation did not pass the independently AI-generated test suite"
    )
    assert result.test_result is not None
    assert result.test_result.success is True
    assert (
        "AI-generated implementation failed the independently generated test suite; "
        "switching to controlled execution" in [entry.message for entry in result.activity_log]
    )
