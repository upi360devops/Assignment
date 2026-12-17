import json

import httpx
import pytest
from pydantic import SecretStr

from app.config import settings
from app.llm.claude import ClaudeLLMProvider
from app.llm.provider import get_llm_provider
from app.models.schemas import GeneratedImplementation, RequirementAnalysis

CLAUDE_REQUIREMENT_RESPONSE = {
    "original_requirement": "Build a URL shortener",
    "summary": "Build and analyze short URLs.",
    "functional_requirements": ["Create short URLs"],
    "non_functional_requirements": ["Reliable redirects"],
    "assumptions": ["Prototype scope"],
    "ambiguities": ["Traffic volume is unknown"],
}


def _message_response(payload: dict) -> httpx.Response:
    return httpx.Response(
        200,
        json={
            "id": "msg_test",
            "type": "message",
            "role": "assistant",
            "model": "claude-sonnet-5",
            "content": [{"type": "text", "text": json.dumps(payload)}],
            "stop_reason": "end_turn",
            "stop_sequence": None,
            "usage": {"input_tokens": 10, "output_tokens": 20},
        },
    )


def test_claude_provider_requests_structured_json() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        payload = json.loads(request.content)
        assert str(request.url) == "https://api.anthropic.test/v1/messages"
        assert request.headers["x-api-key"] == "test-key"
        assert request.headers["anthropic-version"] == "2023-06-01"
        assert payload["model"] == "demo-model"
        assert payload["max_tokens"] == 4096
        assert payload["messages"][0]["role"] == "user"
        output_format = payload["output_config"]["format"]
        assert output_format["type"] == "json_schema"
        assert output_format["schema"]["type"] == "object"
        assert output_format["schema"]["additionalProperties"] is False
        return _message_response(CLAUDE_REQUIREMENT_RESPONSE)

    provider = ClaudeLLMProvider(
        api_key="test-key",
        model="demo-model",
        base_url="https://api.anthropic.test/v1/",
        client=httpx.Client(transport=httpx.MockTransport(handler)),
        max_tokens=4096,
    )

    result = provider.generate("requirement", "Analyze this requirement")

    assert RequirementAnalysis.model_validate(result).summary == ("Build and analyze short URLs.")


def test_claude_supports_structured_implementation_files() -> None:
    generated = {
        "files": [
            {"path": "app.py", "content": "from fastapi import FastAPI"},
            {"path": "database.py", "content": "import sqlite3"},
            {"path": "README.md", "content": "# Demo"},
        ],
        "notes": [],
    }

    def handler(request: httpx.Request) -> httpx.Response:
        schema = json.loads(request.content)["output_config"]["format"]["schema"]
        assert schema["additionalProperties"] is False
        files_schema = schema["properties"]["files"]
        assert "minItems" not in files_schema
        assert "maxItems" not in files_schema
        assert schema["$defs"]["GeneratedApplicationFile"]["additionalProperties"] is False
        return _message_response(generated)

    provider = ClaudeLLMProvider(
        "test-key",
        "demo-model",
        client=httpx.Client(transport=httpx.MockTransport(handler)),
    )

    result = provider.generate("implementation", "Generate the project")

    assert len(GeneratedImplementation.model_validate(result).files) == 3


def test_claude_http_error_is_clear_and_does_not_fall_back() -> None:
    provider = ClaudeLLMProvider(
        "bad-key",
        "demo-model",
        client=httpx.Client(
            transport=httpx.MockTransport(
                lambda _request: httpx.Response(401, json={"error": {"message": "Invalid API key"}})
            )
        ),
    )

    with pytest.raises(RuntimeError, match="status 401: Invalid API key"):
        provider.generate("requirement", "Analyze this requirement")


def test_provider_selects_configured_claude(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "llm_mode", "claude")
    monkeypatch.setattr(settings, "anthropic_api_key", SecretStr("test-key"))
    monkeypatch.setattr(settings, "anthropic_base_url", "https://api.test/v1")
    monkeypatch.setattr(settings, "anthropic_model", "custom-model")
    monkeypatch.setattr(settings, "anthropic_max_tokens", 8192)

    provider = get_llm_provider()

    assert isinstance(provider, ClaudeLLMProvider)
    assert provider.base_url == "https://api.test/v1"
    assert provider.model == "custom-model"
    assert provider.max_tokens == 8192


def test_claude_mode_requires_api_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "llm_mode", "claude")
    monkeypatch.setattr(settings, "anthropic_api_key", None)

    with pytest.raises(ValueError, match="ANTHROPIC_API_KEY is required"):
        get_llm_provider()
