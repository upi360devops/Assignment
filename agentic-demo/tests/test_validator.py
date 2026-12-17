from pathlib import Path

from app.agents.validator import DEMO_WARNINGS, ValidationAgent
from app.models.schemas import (
    ArchitectureDecision,
    ImplementationResult,
    RequirementAnalysis,
    TaskPlan,
    WorkflowState,
)
from app.models.schemas import (
    TestResult as WorkflowTestResult,
)


def complete_state(tmp_path: Path) -> WorkflowState:
    app_file = tmp_path / "app.py"
    test_file = tmp_path / "test_url_shortener.py"
    app_file.write_text("app = object()", encoding="utf-8")
    test_file.write_text("def test_demo(): pass", encoding="utf-8")

    return WorkflowState(
        workflow_id="workflow-1",
        requirement="Build a URL shortener",
        requirement_analysis=RequirementAnalysis(
            original_requirement="Build a URL shortener",
            summary="URL shortener",
            functional_requirements=[],
            non_functional_requirements=[],
            assumptions=[],
            ambiguities=[],
        ),
        architecture=ArchitectureDecision(
            style="Modular Monolith",
            components=[],
            api_endpoints=[],
            persistence="SQLite",
            data_flow=[],
            tradeoffs=[],
        ),
        task_plan=TaskPlan(tasks=[]),
        approved=True,
        implementation=ImplementationResult(
            success=True,
            generated_files=[str(app_file), str(test_file)],
            notes=[],
        ),
        test_result=WorkflowTestResult(
            success=True,
            total=1,
            passed=1,
            failed=0,
            failures=[],
            generated_test_file=str(test_file),
        ),
    )


def test_validation_passes_when_all_required_checks_succeed(tmp_path: Path) -> None:
    result = ValidationAgent().run(complete_state(tmp_path))

    assert result.success is True
    assert result.overall_status == "PASS"
    assert len(result.checks) == 8
    assert "Generated app available" in result.checks
    assert "Generated tests passed" in result.checks
    assert result.warnings == DEMO_WARNINGS


def test_validation_reports_missing_requirements() -> None:
    state = WorkflowState(workflow_id="workflow-2", requirement="Incomplete workflow")

    result = ValidationAgent().run(state)

    assert result.success is False
    assert result.overall_status == "FAIL"
    assert result.checks == []
    assert "Missing required check: Human approval recorded" in result.warnings
    assert "Missing required check: Generated tests passed" in result.warnings
