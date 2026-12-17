"""Markdown engineering-report construction and safe HTML preview rendering."""

from pathlib import Path

from markdown_it import MarkdownIt

from app.models.schemas import WorkflowState
from app.utils.files import atomic_write_text

PROJECT_ROOT = Path(__file__).resolve().parents[1]
REPORT_DIR = PROJECT_ROOT / "generated" / "reports"
MARKDOWN_RENDERER = MarkdownIt("commonmark", {"html": False})

KNOWN_LIMITATIONS = [
    "SQLite is used instead of production database infrastructure",
    "no authentication",
    "no distributed caching",
    "no rate limiting",
    "no multi-region deployment",
    "analytics are intentionally basic",
    "mock LLM mode is used for deterministic interview demonstration",
]

PRODUCTION_EVOLUTION = [
    "PostgreSQL",
    "Redis",
    "horizontal API scaling",
    "durable workflow engine",
    "sandboxed code execution",
    "CI/CD",
    "GitHub integration",
    "observability",
    "RBAC",
    "audit trail",
]


def _bullets(items: list[str]) -> str:
    return "\n".join(f"- {item}" for item in items) or "- None"


def render_engineering_report(markdown: str) -> str:
    """Render report Markdown while escaping embedded raw HTML."""
    return MARKDOWN_RENDERER.render(markdown)


def build_engineering_summary(state: WorkflowState) -> str:
    if state.status != "completed":
        raise ValueError("Engineering reports require a completed workflow")
    if not all(
        (
            state.requirement_analysis,
            state.architecture,
            state.risk_analysis,
            state.task_plan,
            state.implementation,
            state.test_result,
            state.validation,
        )
    ):
        raise ValueError("Completed workflow is missing report data")

    analysis = state.requirement_analysis
    architecture = state.architecture
    risk = state.risk_analysis
    plan = state.task_plan
    implementation = state.implementation
    tests = state.test_result
    validation = state.validation

    task_lines = [
        f"- **{task.id} — {task.title}** — dependencies: "
        f"{', '.join(task.dependencies) or 'none'}. {task.description}"
        for task in plan.tasks
    ]
    implementation_status = "SUCCEEDED" if implementation.success else "FAILED"
    test_status = "PASSED" if tests.success else "FAILED"

    return "\n".join(
        [
            "# Engineering Summary",
            "",
            "## Requirement",
            "",
            state.requirement,
            "",
            "## Requirement Analysis",
            "",
            analysis.summary,
            "",
            "### Functional Requirements",
            "",
            _bullets(analysis.functional_requirements),
            "",
            "### Non-Functional Requirements",
            "",
            _bullets(analysis.non_functional_requirements),
            "",
            "## Assumptions",
            "",
            _bullets(analysis.assumptions),
            "",
            "## Ambiguities",
            "",
            _bullets(analysis.ambiguities),
            "",
            "## Architecture",
            "",
            f"**Style:** {architecture.style}",
            "",
            f"**Persistence:** {architecture.persistence}",
            "",
            "### Components",
            "",
            _bullets(architecture.components),
            "",
            "### Tradeoffs",
            "",
            _bullets(architecture.tradeoffs),
            "",
            "## APIs",
            "",
            _bullets(architecture.api_endpoints),
            "",
            "## Task Plan",
            "",
            "\n".join(task_lines),
            "",
            "## Implementation",
            "",
            f"**Status:** {implementation_status}",
            "",
            f"**Method:** {implementation.method}",
            "",
            *(
                [f"**Fallback reason:** {implementation.fallback_reason}", ""]
                if implementation.fallback_reason
                else []
            ),
            "### Generated Files",
            "",
            _bullets(implementation.generated_files),
            "",
            "### Notes",
            "",
            _bullets(implementation.notes),
            "",
            "## Test Results",
            "",
            f"**Status:** {test_status}",
            "",
            f"- Total: {tests.total}",
            f"- Passed: {tests.passed}",
            f"- Failed: {tests.failed}",
            "",
            f"**Test generation:** {tests.test_generation_method}",
            "",
            *(
                [f"**Generated test file:** {tests.generated_test_file}", ""]
                if tests.generated_test_file
                else []
            ),
            *(
                [
                    f"**Test generation fallback:** {tests.test_generation_fallback_reason}",
                    "",
                ]
                if tests.test_generation_fallback_reason
                else []
            ),
            *(
                [
                    "### AI Test Review",
                    "",
                    tests.analysis.summary,
                    "",
                    "#### Findings",
                    "",
                    _bullets(tests.analysis.findings),
                    "",
                    "#### Recommendations",
                    "",
                    _bullets(tests.analysis.recommendations),
                    "",
                ]
                if tests.analysis
                else []
            ),
            "## Validation",
            "",
            f"**Overall Status:** {validation.overall_status}",
            "",
            "### Checks",
            "",
            _bullets(validation.checks),
            "",
            "### Warnings",
            "",
            _bullets(validation.warnings),
            "",
            "## Risks",
            "",
            f"**Overall Risk:** {risk.overall_risk}",
            "",
            "### Identified Risks",
            "",
            _bullets(risk.risks),
            "",
            "### Mitigations",
            "",
            _bullets(risk.mitigations),
            "",
            "## Known Prototype Limitations",
            "",
            _bullets(KNOWN_LIMITATIONS),
            "",
            "## Production Evolution",
            "",
            "Possible future production components:",
            "",
            _bullets(PRODUCTION_EVOLUTION),
            "",
        ]
    )


def report_path(workflow_id: str) -> Path:
    return REPORT_DIR / f"{workflow_id}.md"


def write_engineering_report(state: WorkflowState) -> Path:
    """Atomically persist the final report for a completed workflow."""
    content = build_engineering_summary(state)
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    path = report_path(state.workflow_id)
    atomic_write_text(path, content)
    return path
