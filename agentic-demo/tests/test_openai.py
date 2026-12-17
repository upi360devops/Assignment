import json

import httpx
import pytest
from openai import OpenAI
from pydantic import SecretStr

from app.config import settings
from app.llm.openai import OpenAILLMProvider
from app.llm.provider import get_llm_provider
from app.models.schemas import GeneratedImplementation, RequirementAnalysis

OPENAI_REQUIREMENT_RESPONSE = {
    "original_requirement": "Build a URL shortener",
    "summary": "Build and analyze short URLs.",
    "functional_requirements": ["Create short URLs"],
    "non_functional_requirements": ["Reliable redirects"],
    "assumptions": ["Prototype scope"],
    "ambiguities": ["Traffic volume is unknown"],
}


def test_openai_provider_requests_structured_json() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        payload = json.loads(request.content)
        assert str(request.url) == "https://api.openai.test/v1/responses"
        assert request.headers["authorization"] == "Bearer test-key"
        assert payload["model"] == "demo-model"
        assert payload["input"] == "Analyze this requirement"
        assert payload["text"]["format"]["type"] == "json_schema"
        assert payload["text"]["format"]["schema"]["type"] == "object"
        assert payload["reasoning"]["effort"] == "medium"
        return httpx.Response(
            200,
            json={
                "id": "resp_test",
                "object": "response",
                "created_at": 0,
                "status": "completed",
                "model": "demo-model",
                "output": [
                    {
                        "id": "msg_test",
                        "type": "message",
                        "role": "assistant",
                        "status": "completed",
                        "content": [
                            {
                                "type": "output_text",
                                "text": json.dumps(OPENAI_REQUIREMENT_RESPONSE),
                                "annotations": [],
                            }
                        ],
                    }
                ],
            },
        )

    client = OpenAI(
        api_key="test-key",
        base_url="https://api.openai.test/v1",
        http_client=httpx.Client(transport=httpx.MockTransport(handler)),
    )
    provider = OpenAILLMProvider(
        api_key="test-key",
        model="demo-model",
        base_url="https://api.openai.test/v1/",
        client=client,
    )

    result = provider.generate("requirement", "Analyze this requirement")

    assert RequirementAnalysis.model_validate(result).summary == ("Build and analyze short URLs.")


def test_openai_supports_structured_implementation_files() -> None:
    generated = {
        "files": [
            {"path": "app.py", "content": "from fastapi import FastAPI"},
            {"path": "database.py", "content": "import sqlite3"},
            {"path": "README.md", "content": "# Demo"},
        ],
        "notes": [],
    }

    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "id": "resp_test",
                "object": "response",
                "created_at": 0,
                "status": "completed",
                "model": "demo-model",
                "output": [
                    {
                        "id": "msg_test",
                        "type": "message",
                        "role": "assistant",
                        "status": "completed",
                        "content": [
                            {
                                "type": "output_text",
                                "text": json.dumps(generated),
                                "annotations": [],
                            }
                        ],
                    }
                ],
            },
        )

    client = OpenAI(
        api_key="test-key",
        http_client=httpx.Client(transport=httpx.MockTransport(handler)),
    )
    provider = OpenAILLMProvider(
        "test-key",
        "demo-model",
        client=client,
    )

    result = provider.generate("implementation", "Generate the project")

    assert len(GeneratedImplementation.model_validate(result).files) == 3


def test_openai_http_error_is_clear_and_does_not_fall_back() -> None:
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(401, json={"error": {"message": "Invalid API key"}})

    client = OpenAI(
        api_key="bad-key",
        http_client=httpx.Client(transport=httpx.MockTransport(handler)),
    )
    provider = OpenAILLMProvider(
        "bad-key",
        "demo-model",
        client=client,
    )

    with pytest.raises(RuntimeError, match="status 401: Invalid API key"):
        provider.generate("requirement", "Analyze this requirement")


def test_provider_selects_configured_openai(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "llm_mode", "openai")
    monkeypatch.setattr(settings, "openai_api_key", SecretStr("test-key"))
    monkeypatch.setattr(settings, "openai_base_url", "https://api.openai.test/v1")
    monkeypatch.setattr(settings, "openai_model", "custom-model")

    provider = get_llm_provider()

    assert isinstance(provider, OpenAILLMProvider)
    assert provider.base_url == "https://api.openai.test/v1"
    assert provider.model == "custom-model"


def test_openai_mode_requires_api_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "llm_mode", "openai")
    monkeypatch.setattr(settings, "openai_api_key", None)

    with pytest.raises(ValueError, match="OPENAI_API_KEY is required"):
        get_llm_provider()
