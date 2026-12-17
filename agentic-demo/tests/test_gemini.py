import json

import httpx
import pytest
from pydantic import SecretStr

from app.config import settings
from app.llm.gemini import GeminiLLMProvider
from app.llm.provider import get_llm_provider
from app.models.schemas import GeneratedImplementation, RequirementAnalysis

GEMINI_REQUIREMENT_RESPONSE = {
    "original_requirement": "Build a URL shortener",
    "summary": "Build and analyze short URLs.",
    "functional_requirements": ["Create short URLs"],
    "non_functional_requirements": ["Reliable redirects"],
    "assumptions": ["Prototype scope"],
    "ambiguities": ["Traffic volume is unknown"],
}


def test_gemini_provider_requests_structured_json() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        payload = json.loads(request.content)
        assert str(request.url) == (
            "https://generativelanguage.test/v1beta/models/gemini-flash-latest:generateContent"
        )
        assert request.headers["x-goog-api-key"] == "test-key"
        config = payload["generationConfig"]
        assert config["responseMimeType"] == "application/json"
        assert config["responseJsonSchema"]["type"] == "object"
        return httpx.Response(
            200,
            json={
                "candidates": [
                    {"content": {"parts": [{"text": json.dumps(GEMINI_REQUIREMENT_RESPONSE)}]}}
                ]
            },
        )

    provider = GeminiLLMProvider(
        api_key="test-key",
        model="gemini-flash-latest",
        base_url="https://generativelanguage.test/v1beta/",
        client=httpx.Client(transport=httpx.MockTransport(handler)),
    )

    result = provider.generate("requirement", "Analyze this requirement")

    assert RequirementAnalysis.model_validate(result).summary == ("Build and analyze short URLs.")


def test_gemini_supports_structured_implementation_files() -> None:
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
            json={"candidates": [{"content": {"parts": [{"text": json.dumps(generated)}]}}]},
        )

    provider = GeminiLLMProvider(
        "test-key",
        "gemini-flash-latest",
        client=httpx.Client(transport=httpx.MockTransport(handler)),
    )

    result = provider.generate("implementation", "Generate the project")

    assert len(GeneratedImplementation.model_validate(result).files) == 3


def test_gemini_http_error_is_clear_and_does_not_fall_back() -> None:
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(403, json={"error": {"message": "Invalid API key"}})

    provider = GeminiLLMProvider(
        "bad-key",
        "gemini-flash-latest",
        client=httpx.Client(transport=httpx.MockTransport(handler)),
    )

    with pytest.raises(RuntimeError, match="status 403: Invalid API key"):
        provider.generate("requirement", "Analyze this requirement")


def test_provider_selects_configured_gemini(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "llm_mode", "gemini")
    monkeypatch.setattr(settings, "gemini_api_key", SecretStr("test-key"))
    monkeypatch.setattr(
        settings,
        "gemini_base_url",
        "https://generativelanguage.test/v1beta",
    )
    monkeypatch.setattr(settings, "gemini_model", "custom-model")

    provider = get_llm_provider()

    assert isinstance(provider, GeminiLLMProvider)
    assert provider.base_url == "https://generativelanguage.test/v1beta"
    assert provider.model == "custom-model"


def test_gemini_mode_requires_api_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "llm_mode", "gemini")
    monkeypatch.setattr(settings, "gemini_api_key", None)

    with pytest.raises(ValueError, match="GEMINI_API_KEY is required"):
        get_llm_provider()
