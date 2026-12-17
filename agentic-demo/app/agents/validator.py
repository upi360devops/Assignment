from pathlib import Path

from app.models.schemas import ValidationResult, WorkflowState

DEMO_WARNINGS = [
    "SQLite is used for demonstration",
    "Authentication is not implemented",
    "Distributed caching is not implemented",
    "Analytics are intentionally basic",
]


class ValidationAgent:
    def run(self, state: WorkflowState) -> ValidationResult:
        generated_files = (
            [Path(path) for path in state.implementation.generated_files]
            if state.implementation is not None
            else []
        )

        required_checks = [
            (state.requirement_analysis is not None, "Requirement analysis available"),
            (state.architecture is not None, "Architecture decision available"),
            (state.task_plan is not None, "Task plan available"),
            (state.approved, "Human approval recorded"),
            (
                bool(generated_files)
                and state.implementation is not None
                and state.implementation.success
                and all(path.is_file() for path in generated_files),
                "Implementation artifacts generated",
            ),
            (
                any(path.name == "app.py" and path.is_file() for path in generated_files),
                "Generated app available",
            ),
            (
                state.test_result is not None
                and state.test_result.generated_test_file is not None
                and Path(state.test_result.generated_test_file).is_file(),
                "Generated tests available",
            ),
            (
                state.test_result is not None and state.test_result.success,
                "Generated tests passed",
            ),
        ]

        checks = [label for passed, label in required_checks if passed]
        missing = [label for passed, label in required_checks if not passed]
        warnings = [*DEMO_WARNINGS]
        warnings.extend(f"Missing required check: {label}" for label in missing)
        success = not missing

        return ValidationResult(
            success=success,
            checks=checks,
            warnings=warnings,
            overall_status="PASS" if success else "FAIL",
        )
