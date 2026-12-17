import json

import httpx
import pytest

from app.config import settings
from app.llm.ollama import OllamaLLMProvider
from app.llm.provider import get_llm_provider
from app.models.schemas import GeneratedImplementation, RequirementAnalysis

OLLAMA_REQUIREMENT_RESPONSE = {
    "original_requirement": "Build a URL shortener",
    "summary": "Build and analyze short URLs.",
    "functional_requirements": ["Create short URLs"],
    "non_functional_requirements": ["Reliable redirects"],
    "assumptions": ["Prototype scope"],
    "ambiguities": ["Traffic volume is unknown"],
}


def test_ollama_provider_uses_structured_non_streaming_request() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        payload = json.loads(request.content)
        assert str(request.url) == "http://localhost:11434/api/generate"
        assert payload["model"] == "demo-model"
        assert payload["stream"] is False
        assert payload["think"] is False
        assert payload["format"]["type"] == "object"
        assert "requirement agent" in payload["prompt"]
        return httpx.Response(
            200,
            json={"response": json.dumps(OLLAMA_REQUIREMENT_RESPONSE)},
        )

    client = httpx.Client(transport=httpx.MockTransport(handler))
    provider = OllamaLLMProvider(
        base_url="http://localhost:11434/",
        model="demo-model",
        client=client,
    )

    result = provider.generate("requirement", "Analyze this requirement")

    assert RequirementAnalysis.model_validate(result).summary == ("Build and analyze short URLs.")


def test_ollama_unavailable_has_clear_error() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("Connection refused", request=request)

    client = httpx.Client(transport=httpx.MockTransport(handler))
    provider = OllamaLLMProvider("http://localhost:11434", "demo-model", client)

    with pytest.raises(RuntimeError, match="Ollama is unavailable.*installed and running"):
        provider.generate("requirement", "Analyze this requirement")


def test_ollama_supports_structured_implementation_files() -> None:
    generated = {
        "files": [
            {"path": "app.py", "content": "from fastapi import FastAPI"},
            {"path": "database.py", "content": "import sqlite3"},
            {"path": "README.md", "content": "# Demo"},
        ],
        "notes": [],
    }

    def handler(request: httpx.Request) -> httpx.Response:
        payload = json.loads(request.content)
        assert "implementation agent" in payload["prompt"]
        assert payload["format"]["properties"]["files"]["type"] == "array"
        return httpx.Response(200, json={"response": json.dumps(generated)})

    provider = OllamaLLMProvider(
        "http://localhost:11434",
        "demo-model",
        httpx.Client(transport=httpx.MockTransport(handler)),
    )

    result = provider.generate("implementation", "Generate the project")

    assert len(GeneratedImplementation.model_validate(result).files) == 3


def test_ollama_timeout_has_clear_error() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("slow model", request=request)

    provider = OllamaLLMProvider(
        "http://localhost:11434",
        "demo-model",
        httpx.Client(transport=httpx.MockTransport(handler)),
    )

    with pytest.raises(RuntimeError, match="implementation request exceeded"):
        provider.generate("implementation", "Generate the project")


def test_ollama_http_error_does_not_fall_back() -> None:
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(404, json={"error": "model not found"})

    client = httpx.Client(transport=httpx.MockTransport(handler))
    provider = OllamaLLMProvider("http://localhost:11434", "missing-model", client)

    with pytest.raises(RuntimeError, match="status 404: model not found"):
        provider.generate("requirement", "Analyze this requirement")


def test_provider_selects_configured_ollama(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "llm_mode", "ollama")
    monkeypatch.setattr(settings, "ollama_base_url", "http://ollama.test:11434")
    monkeypatch.setattr(settings, "ollama_model", "custom-model")

    provider = get_llm_provider()

    assert isinstance(provider, OllamaLLMProvider)
    assert provider.base_url == "http://ollama.test:11434"
    assert provider.model == "custom-model"
