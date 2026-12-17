"""HTTP routes for workflow control, status, and report presentation."""

from typing import Any, Literal

import httpx
from fastapi import APIRouter, BackgroundTasks, HTTPException
from fastapi.responses import HTMLResponse, PlainTextResponse
from pydantic import BaseModel, ConfigDict, Field

from app.config import settings
from app.models.schemas import WorkflowState
from app.report import render_engineering_report, report_path
from app.workflow.orchestrator import (
    analyze_workflow,
    create_workflow,
    execute_workflow,
    record_approval,
)
from app.workflow.store import get_workflow

router = APIRouter(prefix="/api/workflows", tags=["workflows"])
system_router = APIRouter(tags=["system"])


class WorkflowCreateRequest(BaseModel):
    requirement: str = Field(min_length=3, max_length=20_000)
    scenario: Literal["greenfield", "brownfield", "ambiguous"] = "greenfield"
    simulate_test_failure: bool = False

    model_config = ConfigDict(extra="forbid")


def _require_workflow(workflow_id: str) -> WorkflowState:
    state = get_workflow(workflow_id)
    if state is None:
        raise HTTPException(status_code=404, detail="Workflow not found")
    return state


@system_router.get("/api/system")
def system_information() -> dict[str, Any]:
    mode = settings.llm_mode.strip().lower()
    if mode == "mock":
        return {
            "llm_mode": "mock",
            "model": None,
            "provider": "Mock Provider",
            "ollama_available": None,
            "message": "Deterministic Interview Mode",
        }

    if mode == "openai":
        configured = bool(
            settings.openai_api_key and settings.openai_api_key.get_secret_value().strip()
        )
        return {
            "llm_mode": "openai",
            "model": settings.openai_model,
            "provider": "OpenAI API",
            "ollama_available": None,
            "message": ("API key configured" if configured else "OPENAI_API_KEY is not configured"),
        }

    if mode == "gemini":
        configured = bool(
            settings.gemini_api_key and settings.gemini_api_key.get_secret_value().strip()
        )
        return {
            "llm_mode": "gemini",
            "model": settings.gemini_model,
            "provider": "Google Gemini API",
            "ollama_available": None,
            "message": ("API key configured" if configured else "GEMINI_API_KEY is not configured"),
        }

    if mode in {"claude", "anthropic"}:
        configured = bool(
            settings.anthropic_api_key and settings.anthropic_api_key.get_secret_value().strip()
        )
        return {
            "llm_mode": "claude",
            "model": settings.anthropic_model,
            "provider": "Anthropic Claude API",
            "ollama_available": None,
            "message": (
                "API key configured" if configured else "ANTHROPIC_API_KEY is not configured"
            ),
        }

    if mode != "ollama":
        return {
            "llm_mode": mode,
            "model": None,
            "provider": "Unsupported Provider",
            "ollama_available": False,
            "message": f"Unsupported LLM_MODE: {settings.llm_mode}",
        }

    available = False
    message = "Ollama is not reachable. Start Ollama and verify the configured model."
    try:
        response = httpx.get(f"{settings.ollama_base_url.rstrip('/')}/api/tags", timeout=2)
        response.raise_for_status()
        models = {item.get("name") for item in response.json().get("models", [])}
        available = settings.ollama_model in models
        message = (
            "Connected"
            if available
            else "Ollama is reachable, but the configured model is not installed."
        )
    except (httpx.HTTPError, ValueError, TypeError):
        pass

    return {
        "llm_mode": "ollama",
        "model": settings.ollama_model,
        "provider": "Ollama Local",
        "ollama_available": available,
        "message": message,
    }


@router.post("", response_model=WorkflowState)
def create_workflow_route(
    request: WorkflowCreateRequest,
    background_tasks: BackgroundTasks,
) -> WorkflowState:
    state = create_workflow(
        request.requirement,
        request.scenario,
        request.simulate_test_failure,
    )
    background_tasks.add_task(
        analyze_workflow,
        state.workflow_id,
        visible_mock_delay=True,
    )
    return state


@router.get("/{workflow_id}", response_model=WorkflowState)
def read_workflow(workflow_id: str) -> WorkflowState:
    return _require_workflow(workflow_id)


@router.get("/{workflow_id}/report", response_class=PlainTextResponse)
def read_workflow_report(workflow_id: str) -> PlainTextResponse:
    state = _require_workflow(workflow_id)
    if state.status != "completed":
        raise HTTPException(status_code=409, detail="Workflow is not completed")

    path = report_path(workflow_id)
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Engineering report not found")
    return PlainTextResponse(path.read_text(encoding="utf-8"), media_type="text/markdown")


@router.get("/{workflow_id}/report/preview", response_class=HTMLResponse)
def preview_workflow_report(
    workflow_id: str,
    embedded: bool = False,
) -> HTMLResponse:
    state = _require_workflow(workflow_id)
    if state.status != "completed":
        raise HTTPException(status_code=409, detail="Workflow is not completed")

    path = report_path(workflow_id)
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Engineering report not found")

    rendered = render_engineering_report(path.read_text(encoding="utf-8"))
    if embedded:
        return HTMLResponse(rendered)

    document = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Engineering Review Document</title>
    <link rel="stylesheet" href="/static/style.css">
</head>
<body class="preview-page">
    <main class="container card markdown-preview standalone-preview">{rendered}</main>
</body>
</html>"""
    return HTMLResponse(document)


@router.post("/{workflow_id}/approve", response_model=WorkflowState)
def approve_workflow(
    workflow_id: str,
    background_tasks: BackgroundTasks,
) -> WorkflowState:
    _require_workflow(workflow_id)
    try:
        state = record_approval(workflow_id, True)
    except ValueError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error
    background_tasks.add_task(execute_workflow, workflow_id)
    return state


@router.post("/{workflow_id}/reject", response_model=WorkflowState)
def reject_workflow(workflow_id: str, background_tasks: BackgroundTasks) -> WorkflowState:
    _require_workflow(workflow_id)
    try:
        state = record_approval(workflow_id, False)
    except ValueError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error
    background_tasks.add_task(analyze_workflow, workflow_id, visible_mock_delay=True)
    return state
