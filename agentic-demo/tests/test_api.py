import httpx
import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr

import app.routes as workflow_routes
from app.config import settings
from app.main import app
from app.workflow.store import workflow_store

client = TestClient(app)


def setup_function() -> None:
    workflow_store.clear()


def test_system_information_reports_mock_provider(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "llm_mode", "mock")

    response = client.get("/api/system")

    assert response.status_code == 200
    assert response.json() == {
        "llm_mode": "mock",
        "model": None,
        "provider": "Mock Provider",
        "ollama_available": None,
        "message": "Deterministic Interview Mode",
    }


def test_system_information_checks_configured_ollama(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "llm_mode", "ollama")
    monkeypatch.setattr(settings, "ollama_base_url", "http://ollama.test:11434")
    monkeypatch.setattr(settings, "ollama_model", "qwen2.5-coder:7b-instruct")

    def fake_get(url: str, timeout: int) -> httpx.Response:
        assert url == "http://ollama.test:11434/api/tags"
        assert timeout == 2
        return httpx.Response(
            200,
            request=httpx.Request("GET", url),
            json={"models": [{"name": "qwen2.5-coder:7b-instruct"}]},
        )

    monkeypatch.setattr(workflow_routes.httpx, "get", fake_get)

    response = client.get("/api/system")

    assert response.status_code == 200
    assert response.json()["provider"] == "Ollama Local"
    assert response.json()["ollama_available"] is True
    assert response.json()["message"] == "Connected"


def test_system_information_reports_configured_openai(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "llm_mode", "openai")
    monkeypatch.setattr(settings, "openai_api_key", SecretStr("test-key"))
    monkeypatch.setattr(settings, "openai_model", "gpt-4o-mini")

    response = client.get("/api/system")

    assert response.status_code == 200
    assert response.json() == {
        "llm_mode": "openai",
        "model": "gpt-4o-mini",
        "provider": "OpenAI API",
        "ollama_available": None,
        "message": "API key configured",
    }


def test_system_information_reports_configured_gemini(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "llm_mode", "gemini")
    monkeypatch.setattr(settings, "gemini_api_key", SecretStr("test-key"))
    monkeypatch.setattr(settings, "gemini_model", "gemini-flash-latest")

    response = client.get("/api/system")

    assert response.status_code == 200
    assert response.json() == {
        "llm_mode": "gemini",
        "model": "gemini-flash-latest",
        "provider": "Google Gemini API",
        "ollama_available": None,
        "message": "API key configured",
    }


def test_system_information_reports_configured_claude(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "llm_mode", "claude")
    monkeypatch.setattr(settings, "anthropic_api_key", SecretStr("test-key"))
    monkeypatch.setattr(settings, "anthropic_model", "claude-sonnet-5")

    response = client.get("/api/system")

    assert response.status_code == 200
    assert response.json() == {
        "llm_mode": "claude",
        "model": "claude-sonnet-5",
        "provider": "Anthropic Claude API",
        "ollama_available": None,
        "message": "API key configured",
    }


def create_workflow() -> dict:
    response = client.post(
        "/api/workflows",
        json={
            "requirement": (
                "Build a scalable URL shortener service with APIs, persistence and analytics."
            ),
            "scenario": "greenfield",
        },
    )
    assert response.status_code == 200
    initial = response.json()
    assert initial["status"] == "analyzing"
    assert initial["implementation"] is None
    assert "implementation_mode" not in initial
    return client.get(f"/api/workflows/{initial['workflow_id']}").json()


def test_removed_implementation_mode_is_rejected() -> None:
    response = client.post(
        "/api/workflows",
        json={
            "requirement": "Build a URL shortener",
            "implementation_mode": "controlled",
        },
    )

    assert response.status_code == 422


@pytest.mark.parametrize(
    "payload",
    [
        {"requirement": "ab"},
        {"requirement": "Build a URL shortener", "scenario": "unsupported"},
    ],
)
def test_workflow_request_validation_rejects_invalid_input(payload: dict) -> None:
    response = client.post("/api/workflows", json=payload)

    assert response.status_code == 422


def test_create_and_get_workflow() -> None:
    created = create_workflow()

    assert created["workflow_id"]
    assert created["status"] == "awaiting_approval"
    assert created["requirement_analysis"] is not None
    assert created["architecture"] is not None
    assert created["risk_analysis"] is not None
    assert created["task_plan"]["tasks"]

    response = client.get(f"/api/workflows/{created['workflow_id']}")

    assert response.status_code == 200
    assert response.json() == created


def test_approve_workflow() -> None:
    created = create_workflow()

    response = client.post(f"/api/workflows/{created['workflow_id']}/approve")

    assert response.status_code == 200
    approved = response.json()
    assert approved["status"] == "executing"
    state = client.get(f"/api/workflows/{created['workflow_id']}").json()
    assert state["approved"] is True
    assert state["status"] == "completed"
    assert state["implementation"]["success"] is True
    assert state["test_result"]["success"] is True
    assert state["validation"]["success"] is True
    assert state["validation"]["overall_status"] == "PASS"
    messages = [entry["message"] for entry in state["activity_log"]]
    for message in [
        "Plan approved by human",
        "Implementation completed",
        "Test execution completed",
        "Validation completed",
    ]:
        assert message in messages

    report_response = client.get(f"/api/workflows/{state['workflow_id']}/report")
    assert report_response.status_code == 200
    assert report_response.headers["content-type"].startswith("text/markdown")
    assert "# Engineering Summary" in report_response.text
    assert "## Production Evolution" in report_response.text

    preview_response = client.get(f"/api/workflows/{state['workflow_id']}/report/preview")
    assert preview_response.status_code == 200
    assert preview_response.headers["content-type"].startswith("text/html")
    assert "<h1>Engineering Summary</h1>" in preview_response.text
    assert "<h2>Production Evolution</h2>" in preview_response.text


def test_reject_workflow() -> None:
    created = create_workflow()

    response = client.post(f"/api/workflows/{created['workflow_id']}/reject")

    assert response.status_code == 200
    state = response.json()
    assert state["approved"] is False
    assert state["status"] == "analyzing"
    assert state["activity_log"][-1]["message"] == "Plan rejected by human"

    refreshed = client.get(f"/api/workflows/{created['workflow_id']}").json()
    assert refreshed["status"] == "awaiting_approval"
    assert refreshed["task_plan"] is not None


def test_report_requires_completed_workflow() -> None:
    created = create_workflow()

    response = client.get(f"/api/workflows/{created['workflow_id']}/report")

    assert response.status_code == 409
    assert response.json() == {"detail": "Workflow is not completed"}

    preview_response = client.get(f"/api/workflows/{created['workflow_id']}/report/preview")
    assert preview_response.status_code == 409


def test_approve_workflow_with_simulated_failure_repairs_and_completes() -> None:
    create_response = client.post(
        "/api/workflows",
        json={
            "requirement": "Build a URL shortener with analytics",
            "scenario": "greenfield",
            "simulate_test_failure": True,
        },
    )
    workflow_id = create_response.json()["workflow_id"]

    response = client.post(f"/api/workflows/{workflow_id}/approve")

    assert response.status_code == 200
    state = client.get(f"/api/workflows/{workflow_id}").json()
    assert state["repair_attempted"] is True
    assert state["test_result"]["success"] is True
    assert state["validation"]["success"] is True
    assert state["status"] == "completed"
    for entry in [
        "Initial tests failed",
        "Repair agent invoked",
        "Repair completed",
        "Tests re-executed",
    ]:
        assert entry in [item["message"] for item in state["activity_log"]]


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("get", "/api/workflows/missing"),
        ("get", "/api/workflows/missing/report"),
        ("post", "/api/workflows/missing/approve"),
        ("post", "/api/workflows/missing/reject"),
    ],
)
def test_missing_workflow_returns_404(method: str, path: str) -> None:
    response = client.request(method, path)

    assert response.status_code == 404
    assert response.json() == {"detail": "Workflow not found"}
