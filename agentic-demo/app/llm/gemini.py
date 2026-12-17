import json
from typing import Any
from urllib.parse import quote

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


class GeminiLLMProvider(LLMProvider):
    def __init__(
        self,
        api_key: str,
        model: str,
        base_url: str = "https://generativelanguage.googleapis.com/v1beta",
        client: httpx.Client | None = None,
        timeout_seconds: float = 300,
    ) -> None:
        if not api_key.strip():
            raise ValueError("GEMINI_API_KEY is required when LLM_MODE=gemini")
        self.model = model
        self.base_url = base_url.rstrip("/")
        self.client = client or httpx.Client(timeout=timeout_seconds)
        self.headers = {
            "Content-Type": "application/json",
            "X-goog-api-key": api_key,
        }

    def generate(self, agent_name: str, prompt: str) -> dict[str, Any]:
        output_model = AGENT_MODELS.get(agent_name)
        if output_model is None:
            raise ValueError(f"Unsupported Gemini agent: {agent_name}")

        schema = output_model.model_json_schema()
        grounded_prompt = (
            f"You are the {agent_name} agent.\n\n{prompt}\n\n"
            "Return only a JSON object matching the supplied JSON schema."
        )
        model_path = quote(self.model, safe="")
        try:
            response = self.client.post(
                f"{self.base_url}/models/{model_path}:generateContent",
                headers=self.headers,
                json={
                    "contents": [{"parts": [{"text": grounded_prompt}]}],
                    "generationConfig": {
                        "responseMimeType": "application/json",
                        "responseJsonSchema": schema,
                    },
                },
            )
            response.raise_for_status()
        except httpx.ReadTimeout as error:
            raise RuntimeError(
                f"Gemini {agent_name} request exceeded the configured timeout"
            ) from error
        except httpx.RequestError as error:
            raise RuntimeError(
                "Gemini API is unavailable. Check network access and GEMINI_BASE_URL."
            ) from error
        except httpx.HTTPStatusError as error:
            raise RuntimeError(
                f"Gemini request failed with status {error.response.status_code}: "
                f"{self._error_detail(error.response)}"
            ) from error

        try:
            text = response.json()["candidates"][0]["content"]["parts"][0]["text"]
            generated = json.loads(text)
        except (KeyError, IndexError, TypeError, json.JSONDecodeError, ValueError) as error:
            raise RuntimeError("Gemini returned an invalid structured response") from error

        if not isinstance(generated, dict):
            raise RuntimeError("Gemini returned JSON that is not an object")
        return generated

    @staticmethod
    def _error_detail(response: httpx.Response) -> str:
        try:
            error = response.json().get("error", {})
            return str(error.get("message", error) if isinstance(error, dict) else error)
        except ValueError:
            return response.text or "unknown error"
