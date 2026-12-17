from pathlib import Path

import pytest

import app.report as report_module
from app.report import KNOWN_LIMITATIONS, PRODUCTION_EVOLUTION
from app.workflow.orchestrator import execute_workflow, start_workflow
from app.workflow.store import workflow_store


def setup_function() -> None:
    workflow_store.clear()


def test_completed_workflow_generates_engineering_report(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(report_module, "REPORT_DIR", tmp_path / "reports")
    state = start_workflow("Build a URL shortener with analytics")
    state.approved = True

    completed = execute_workflow(state.workflow_id)
    path = report_module.report_path(completed.workflow_id)

    assert path.is_file()
    content = path.read_text(encoding="utf-8")
    for heading in [
        "# Engineering Summary",
        "## Requirement",
        "## Requirement Analysis",
        "## Assumptions",
        "## Ambiguities",
        "## Architecture",
        "## APIs",
        "## Task Plan",
        "## Implementation",
        "## Test Results",
        "## Validation",
        "## Risks",
        "## Known Prototype Limitations",
        "## Production Evolution",
    ]:
        assert heading in content
    for item in KNOWN_LIMITATIONS + PRODUCTION_EVOLUTION:
        assert item in content


def test_report_requires_completed_workflow() -> None:
    state = start_workflow("Build a URL shortener with analytics")

    with pytest.raises(ValueError, match="completed workflow"):
        report_module.build_engineering_summary(state)


def test_markdown_preview_formats_content_and_escapes_raw_html() -> None:
    rendered = report_module.render_engineering_report(
        "# Review\n\n- Passed\n\n<script>alert('unsafe')</script>"
    )

    assert "<h1>Review</h1>" in rendered
    assert "<li>Passed</li>" in rendered
    assert "<script>" not in rendered
    assert "&lt;script&gt;" in rendered
