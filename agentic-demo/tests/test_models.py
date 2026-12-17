from app.models.schemas import RequirementAnalysis, TaskItem, TaskPlan, WorkflowState


def test_workflow_state_creation() -> None:
    state = WorkflowState(workflow_id="workflow-1", requirement="Build a health API")

    assert state.scenario == "default"
    assert state.status == "created"
    assert state.approved is False
    assert state.requirement_analysis is None
    assert state.activity_log == []
    assert state.agent_executions["requirement"].status == "waiting"
    assert state.agent_executions["validation"].name == "Validation Agent"


def test_nested_model_serialization() -> None:
    analysis = RequirementAnalysis(
        original_requirement="Build a health API",
        summary="Provide a health endpoint",
        functional_requirements=["Return service health"],
        non_functional_requirements=["Respond quickly"],
        assumptions=["The service is public"],
        ambiguities=[],
    )
    state = WorkflowState(
        workflow_id="workflow-2",
        requirement="Build a health API",
        requirement_analysis=analysis,
    )

    serialized = state.model_dump()

    assert serialized["requirement_analysis"]["summary"] == "Provide a health endpoint"
    assert serialized["requirement_analysis"]["functional_requirements"] == [
        "Return service health"
    ]


def test_task_dependency_representation() -> None:
    task = TaskItem(
        id="task-2",
        title="Add tests",
        description="Test the health endpoint",
        dependencies=["task-1"],
    )
    plan = TaskPlan(tasks=[task])

    assert plan.tasks[0].dependencies == ["task-1"]
    assert plan.tasks[0].status == "pending"
