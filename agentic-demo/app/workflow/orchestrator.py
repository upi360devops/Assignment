"""Coordinate analysis, approval, generation, testing, repair, and validation."""

import logging
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import UTC, datetime
from time import perf_counter, sleep
from typing import TypeVar
from uuid import uuid4

from app.agents.architecture import ArchitectureAgent
from app.agents.brownfield import BrownfieldAgent
from app.agents.implementation import ImplementationAgent
from app.agents.planner import PlannerAgent
from app.agents.repair import RepairAgent
from app.agents.requirement import RequirementAgent
from app.agents.risk import RiskAgent
from app.agents.tester import TestAgent
from app.agents.validator import ValidationAgent
from app.config import settings
from app.llm.provider import get_llm_provider
from app.models.schemas import ActivityEntry, WorkflowState
from app.report import write_engineering_report
from app.workflow.store import get_workflow, save_workflow

T = TypeVar("T")
MOCK_VISIBLE_DELAY_SECONDS = 0.45
logger = logging.getLogger(__name__)


def add_activity(state: WorkflowState, message: str) -> None:
    state.activity_log.append(ActivityEntry(message=message))
    save_workflow(state)


def _reasoning_model() -> str | None:
    mode = settings.llm_mode.strip().lower()
    if mode == "ollama":
        return settings.ollama_model
    if mode == "openai":
        return settings.openai_model
    if mode == "gemini":
        return settings.gemini_model
    if mode in {"claude", "anthropic"}:
        return settings.anthropic_model
    return None


def _begin_stage(
    state: WorkflowState,
    key: str,
    message: str,
    *,
    model: str | None = None,
) -> float:
    execution = state.agent_executions[key]
    execution.status = "running"
    execution.model = model
    execution.started_at = datetime.now(UTC)
    execution.completed_at = None
    execution.duration_seconds = None
    execution.message = message
    add_activity(state, f"{execution.name} started")
    return perf_counter()


def _finish_stage(
    state: WorkflowState,
    key: str,
    started: float,
    message: str,
    *,
    status: str = "completed",
) -> None:
    execution = state.agent_executions[key]
    execution.status = status
    execution.completed_at = datetime.now(UTC)
    execution.duration_seconds = round(perf_counter() - started, 3)
    execution.message = message
    add_activity(state, message)


def _run_stage(
    state: WorkflowState,
    key: str,
    running_message: str,
    completed_message: str,
    operation: Callable[[], T],
    *,
    model: str | None = None,
    visible_mock_delay: bool = False,
) -> T:
    started = _begin_stage(state, key, running_message, model=model)
    try:
        result = operation()
        if visible_mock_delay and settings.llm_mode.strip().lower() == "mock":
            sleep(MOCK_VISIBLE_DELAY_SECONDS)
    except Exception as error:
        logger.exception(
            "Workflow stage failed workflow_id=%s stage=%s",
            state.workflow_id,
            key,
        )
        _finish_stage(state, key, started, str(error), status="failed")
        raise
    _finish_stage(state, key, started, completed_message)
    return result


def create_workflow(
    requirement: str,
    scenario: str = "greenfield",
    simulate_test_failure: bool = False,
) -> WorkflowState:
    state = WorkflowState(
        workflow_id=str(uuid4()),
        requirement=requirement,
        scenario=scenario,
        simulate_test_failure=simulate_test_failure,
        status="analyzing",
    )
    live_model = _reasoning_model()
    state.agent_executions["implementation"].model = live_model
    if live_model is not None:
        state.agent_executions["testing"].model = live_model
    add_activity(state, "Workflow started")
    return state


def analyze_workflow(
    workflow_id: str,
    *,
    visible_mock_delay: bool = False,
) -> WorkflowState:
    state = get_workflow(workflow_id)
    if state is None:
        raise ValueError("Workflow not found")

    model = _reasoning_model()
    mode = settings.llm_mode.strip().lower()
    provider_message = {
        "ollama": "Calling local Ollama model...",
        "openai": "Calling OpenAI model...",
        "gemini": "Calling Gemini model...",
        "claude": "Calling Claude model...",
        "anthropic": "Calling Claude model...",
    }.get(mode, "Running deterministic mock response...")

    try:
        provider = get_llm_provider()
        state.requirement_analysis = _run_stage(
            state,
            "requirement",
            provider_message,
            "Requirement analysis completed",
            lambda: RequirementAgent(provider).run(state.requirement, state.scenario),
            model=model,
            visible_mock_delay=visible_mock_delay,
        )

        if state.scenario == "brownfield":
            state.brownfield_analysis = BrownfieldAgent().run()
            add_activity(state, "Brownfield impact analysis completed")

        architecture_started = _begin_stage(state, "architecture", provider_message, model=model)
        risk_started = _begin_stage(state, "risk", provider_message, model=model)
        branches = {}
        with ThreadPoolExecutor(max_workers=2) as executor:
            branches[
                executor.submit(
                    ArchitectureAgent(provider).run,
                    state.requirement_analysis,
                )
            ] = ("architecture", architecture_started)
            branches[executor.submit(RiskAgent(provider).run, state.requirement_analysis)] = (
                "risk",
                risk_started,
            )

            branch_errors = []
            for future in as_completed(branches):
                key, started = branches[future]
                try:
                    result = future.result()
                    if visible_mock_delay and settings.llm_mode.strip().lower() == "mock":
                        sleep(MOCK_VISIBLE_DELAY_SECONDS)
                    if key == "architecture":
                        state.architecture = result
                        message = "Architecture analysis completed"
                    else:
                        state.risk_analysis = result
                        message = "Risk analysis completed"
                    _finish_stage(state, key, started, message)
                except Exception as error:
                    logger.exception(
                        "Parallel analysis branch failed workflow_id=%s stage=%s",
                        state.workflow_id,
                        key,
                    )
                    _finish_stage(state, key, started, str(error), status="failed")
                    branch_errors.append(error)

        if branch_errors:
            raise branch_errors[0]

        state.task_plan = _run_stage(
            state,
            "planner",
            provider_message,
            "Task planning completed",
            lambda: PlannerAgent(provider).run(
                state.requirement_analysis,
                state.architecture,
            ),
            model=model,
            visible_mock_delay=visible_mock_delay,
        )

        state.status = "awaiting_approval"
        approval = state.agent_executions["approval"]
        approval.status = "approval_required"
        approval.started_at = None
        approval.completed_at = None
        approval.duration_seconds = None
        approval.message = "Architecture and task plan are ready for review"
        add_activity(state, "Waiting for human approval")
    except Exception:
        logger.exception("Workflow analysis failed workflow_id=%s", workflow_id)
        state.status = "failed"
        save_workflow(state)

    return state


def start_workflow(
    requirement: str,
    scenario: str = "greenfield",
    simulate_test_failure: bool = False,
) -> WorkflowState:
    state = create_workflow(
        requirement,
        scenario,
        simulate_test_failure,
    )
    return analyze_workflow(state.workflow_id)


def record_approval(workflow_id: str, approved: bool) -> WorkflowState:
    state = get_workflow(workflow_id)
    if state is None:
        raise ValueError("Workflow not found")
    if state.status != "awaiting_approval":
        raise ValueError("Workflow is not awaiting approval")

    execution = state.agent_executions["approval"]
    now = datetime.now(UTC)
    execution.started_at = now
    execution.completed_at = now
    execution.duration_seconds = 0.0
    state.approved = approved
    if approved:
        execution.status = "completed"
        execution.message = "Human approval recorded"
        state.status = "executing"
        add_activity(state, "Plan approved by human")
    else:
        execution.status = "completed"
        execution.message = "Plan rejected by human"
        state.status = "analyzing"
        state.approved = False
        state.completed_at = None
        state.duration_seconds = None
        add_activity(state, "Plan rejected by human")
    return state


def execute_workflow(workflow_id: str) -> WorkflowState:
    state = get_workflow(workflow_id)
    if state is None:
        raise ValueError("Workflow not found")
    if not state.approved:
        raise ValueError("Workflow must be approved before execution")

    try:
        if state.agent_executions["approval"].status != "completed":
            approval = state.agent_executions["approval"]
            now = datetime.now(UTC)
            approval.status = "completed"
            approval.started_at = now
            approval.completed_at = now
            approval.duration_seconds = 0.0
            approval.message = "Human approval recorded"

        implementation_provider = get_llm_provider(settings.ai_implementation_timeout_seconds)
        state.implementation = _run_stage(
            state,
            "implementation",
            "Generating implementation with the AI model; controlled fallback is ready...",
            "Implementation completed",
            lambda: ImplementationAgent(
                provider=implementation_provider,
                mode="ai",
            ).run(
                state.task_plan,
                simulate_test_failure=state.simulate_test_failure,
            ),
            model=_reasoning_model(),
        )
        if state.implementation.method == "ai":
            state.agent_executions[
                "implementation"
            ].message = "AI-generated implementation completed"
        elif state.implementation.fallback_reason:
            state.agent_executions[
                "implementation"
            ].message = "Controlled implementation completed after AI fallback"
            add_activity(state, "AI implementation switched to controlled execution")

        test_provider = implementation_provider
        test_started = _begin_stage(
            state,
            "testing",
            "Running generated project tests with AI review...",
            model=_reasoning_model(),
        )
        state.test_result = TestAgent(
            provider=test_provider,
            mode="ai",
        ).run(state.task_plan)
        if state.test_result.success:
            _finish_stage(state, "testing", test_started, "Test execution completed")
        else:
            _finish_stage(
                state,
                "testing",
                test_started,
                "Initial tests failed",
                status="failed",
            )
            if state.implementation.method == "ai":
                add_activity(
                    state,
                    "AI-generated implementation failed the independent test suite; "
                    "requesting an AI repair",
                )
                repair_feedback = "\n\n".join(state.test_result.failures)
                repair_started = _begin_stage(
                    state,
                    "implementation",
                    "Repairing the AI implementation from independent pytest feedback...",
                    model=_reasoning_model(),
                )
                state.implementation = ImplementationAgent(
                    provider=implementation_provider,
                    mode="ai",
                ).run(state.task_plan, repair_feedback=repair_feedback)
                _finish_stage(
                    state,
                    "implementation",
                    repair_started,
                    "AI implementation repair completed"
                    if state.implementation.method == "ai"
                    else "AI repair fell back to controlled implementation",
                )
                if state.implementation.method == "ai":
                    retry_started = _begin_stage(
                        state,
                        "testing",
                        "Re-running independent tests against the repaired AI implementation...",
                        model=_reasoning_model(),
                    )
                    state.test_result = TestAgent(
                        provider=test_provider,
                        mode="ai",
                    ).run(state.task_plan)
                    _finish_stage(
                        state,
                        "testing",
                        retry_started,
                        "AI repair test execution completed",
                        status="completed" if state.test_result.success else "failed",
                    )

            if not state.test_result.success and state.implementation.method == "ai":
                add_activity(
                    state,
                    "AI repair did not pass the independent test suite; "
                    "switching to controlled execution",
                )
                state.implementation = ImplementationAgent(mode="controlled").run(state.task_plan)
                state.implementation.fallback_reason = (
                    "AI-generated implementation did not pass the independently "
                    "AI-generated test suite"
                )
                state.implementation.notes.insert(
                    0,
                    "AI-generated implementation failed independently generated "
                    "validation tests; controlled templates applied",
                )
                state.agent_executions[
                    "implementation"
                ].message = "Controlled implementation applied after AI test failure"

                fallback_test_started = _begin_stage(
                    state,
                    "testing",
                    "Testing controlled implementation fallback...",
                )
                state.test_result = TestAgent(
                    mode="controlled",
                ).run(state.task_plan)
                _finish_stage(
                    state,
                    "testing",
                    fallback_test_started,
                    "Controlled fallback tests completed",
                    status="completed" if state.test_result.success else "failed",
                )

            if (
                not state.test_result.success
                and state.simulate_test_failure
                and not state.repair_attempted
            ):
                state.repair_attempted = True
                add_activity(state, "Repair agent invoked")
                repair_result = _run_stage(
                    state,
                    "repair",
                    "Applying controlled deterministic repair...",
                    "Repair completed",
                    RepairAgent().run,
                )
                state.implementation.notes.extend(repair_result.notes)

                retry_started = _begin_stage(
                    state, "testing", "Running generated project tests again..."
                )
                state.test_result = TestAgent(
                    provider=test_provider,
                    mode="ai",
                ).run(state.task_plan)
                _finish_stage(
                    state,
                    "testing",
                    retry_started,
                    "Tests re-executed",
                    status="completed" if state.test_result.success else "failed",
                )

        state.validation = _run_stage(
            state,
            "validation",
            "Validating engineering artifacts...",
            "Validation completed",
            lambda: ValidationAgent().run(state),
        )
        state.status = "completed" if state.validation.success else "failed"
        state.completed_at = datetime.now(UTC)
        state.duration_seconds = round((state.completed_at - state.started_at).total_seconds(), 3)
        if state.status == "completed":
            write_engineering_report(state)
    except Exception:
        logger.exception("Workflow execution failed workflow_id=%s", workflow_id)
        state.status = "failed"
        state.completed_at = datetime.now(UTC)
        state.duration_seconds = round((state.completed_at - state.started_at).total_seconds(), 3)

    save_workflow(state)
    return state


__all__ = [
    "analyze_workflow",
    "create_workflow",
    "execute_workflow",
    "get_workflow",
    "record_approval",
    "start_workflow",
]
