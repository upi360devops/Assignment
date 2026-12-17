import json
from typing import Any

import httpx
from pydantic import BaseModel

from app.llm.base import LLMProvider
from app.models.schemas import (
    ArchitectureDecision,
    GeneratedImplementation,
    GeneratedTestSuite,
    RequirementAnalysis,
    RiskAnalysis,
    TaskPlan,
    TestAnalysis,
)

AGENT_MODELS: dict[str, type[BaseModel]] = {
    "requirement": RequirementAnalysis,
    "architecture": ArchitectureDecision,
    "risk": RiskAnalysis,
    "planner": TaskPlan,
    "implementation": GeneratedImplementation,
    "test_generation": GeneratedTestSuite,
    "testing": TestAnalysis,
}

UNSUPPORTED_SCHEMA_CONSTRAINTS = {
    "exclusiveMaximum",
    "exclusiveMinimum",
    "maxItems",
    "maxLength",
    "maximum",
    "minItems",
    "minLength",
    "minimum",
    "multipleOf",
    "pattern",
}


def _anthropic_schema(value: Any) -> Any:
    """Return a Claude-compatible copy; Pydantic validates the full result later."""
    if isinstance(value, list):
        return [_anthropic_schema(item) for item in value]
    if not isinstance(value, dict):
        return value

    normalized = {
        key: _anthropic_schema(item)
        for key, item in value.items()
        if key not in UNSUPPORTED_SCHEMA_CONSTRAINTS
    }
    if normalized.get("type") == "object":
        normalized["additionalProperties"] = False
    return normalized


class ClaudeLLMProvider(LLMProvider):
    def __init__(
        self,
        api_key: str,
        model: str,
        base_url: str = "https://api.anthropic.com/v1",
        client: httpx.Client | None = None,
        timeout_seconds: float = 300,
        max_tokens: int = 16384,
    ) -> None:
        if not api_key.strip():
            raise ValueError("ANTHROPIC_API_KEY is required when LLM_MODE=claude")
        self.model = model
        self.base_url = base_url.rstrip("/")
        self.client = client or httpx.Client(timeout=timeout_seconds)
        self.max_tokens = max_tokens
        self.headers = {
            "anthropic-version": "2023-06-01",
            "content-type": "application/json",
            "x-api-key": api_key,
        }

    def generate(self, agent_name: str, prompt: str) -> dict[str, Any]:
        output_model = AGENT_MODELS.get(agent_name)
        if output_model is None:
            raise ValueError(f"Unsupported Claude agent: {agent_name}")

        grounded_prompt = (
            f"You are the {agent_name} agent. Return only the requested "
            f"structured response.\n\n{prompt}"
        )
        try:
            response = self.client.post(
                f"{self.base_url}/messages",
                headers=self.headers,
                json={
                    "model": self.model,
                    "max_tokens": self.max_tokens,
                    "messages": [{"role": "user", "content": grounded_prompt}],
                    "output_config": {
                        "format": {
                            "type": "json_schema",
                            "schema": _anthropic_schema(output_model.model_json_schema()),
                        }
                    },
                },
            )
            response.raise_for_status()
        except httpx.ReadTimeout as error:
            raise RuntimeError(
                f"Claude {agent_name} request exceeded the configured timeout"
            ) from error
        except httpx.RequestError as error:
            raise RuntimeError(
                "Claude API is unavailable. Check network access and ANTHROPIC_BASE_URL."
            ) from error
        except httpx.HTTPStatusError as error:
            raise RuntimeError(
                f"Claude request failed with status {error.response.status_code}: "
                f"{self._error_detail(error.response)}"
            ) from error

        try:
            content = response.json()["content"]
            text = next(
                block["text"]
                for block in content
                if block.get("type") == "text" and "text" in block
            )
            generated = json.loads(text)
        except (KeyError, StopIteration, TypeError, json.JSONDecodeError, ValueError) as error:
            raise RuntimeError("Claude returned an invalid structured response") from error

        if not isinstance(generated, dict):
            raise RuntimeError("Claude returned JSON that is not an object")
        return generated

    @staticmethod
    def _error_detail(response: httpx.Response) -> str:
        try:
            error = response.json().get("error", {})
            return str(error.get("message", error) if isinstance(error, dict) else error)
        except ValueError:
            return response.text or "unknown error"
