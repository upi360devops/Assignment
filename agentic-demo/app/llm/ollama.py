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


class OllamaLLMProvider(LLMProvider):
    def __init__(
        self,
        base_url: str,
        model: str,
        client: httpx.Client | None = None,
        timeout_seconds: float = 300,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.model = model
        # Local models can need extra time for their first response while Ollama
        # loads the model into memory.
        self.client = client or httpx.Client(timeout=timeout_seconds)

    def generate(self, agent_name: str, prompt: str) -> dict[str, Any]:
        output_model = AGENT_MODELS.get(agent_name)
        if output_model is None:
            raise ValueError(f"Unsupported Ollama agent: {agent_name}")

        schema = output_model.model_json_schema()
        grounded_prompt = (
            f"You are the {agent_name} agent.\n\n{prompt}\n\n"
            "Return only a JSON object matching this JSON schema:\n"
            f"{json.dumps(schema)}"
        )

        try:
            response = self.client.post(
                f"{self.base_url}/api/generate",
                json={
                    "model": self.model,
                    "prompt": grounded_prompt,
                    "format": schema,
                    "stream": False,
                    "think": False,
                },
            )
            response.raise_for_status()
        except httpx.ReadTimeout as error:
            raise RuntimeError(
                f"Ollama {agent_name} request exceeded the configured timeout"
            ) from error
        except httpx.RequestError as error:
            raise RuntimeError(
                f"Ollama is unavailable at {self.base_url}. Ensure Ollama is installed and running."
            ) from error
        except httpx.HTTPStatusError as error:
            detail = self._error_detail(error.response)
            raise RuntimeError(
                f"Ollama request failed with status {error.response.status_code}: {detail}"
            ) from error

        try:
            response_body = response.json()
            generated_text = response_body["response"]
            generated = json.loads(generated_text)
        except (KeyError, TypeError, json.JSONDecodeError, ValueError) as error:
            raise RuntimeError("Ollama returned an invalid structured response") from error

        if not isinstance(generated, dict):
            raise RuntimeError("Ollama returned JSON that is not an object")
        return generated

    @staticmethod
    def _error_detail(response: httpx.Response) -> str:
        try:
            return str(response.json().get("error", response.text))
        except ValueError:
            return response.text or "unknown error"
