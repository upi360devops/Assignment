import json
from typing import Any

import httpx
from openai import APIConnectionError, APIStatusError, APITimeoutError, OpenAI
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


class OpenAILLMProvider(LLMProvider):
    def __init__(
        self,
        api_key: str,
        model: str,
        base_url: str = "https://api.openai.com/v1",
        client: OpenAI | None = None,
        timeout_seconds: float = 300,
    ) -> None:
        if not api_key.strip():
            raise ValueError("OPENAI_API_KEY is required when LLM_MODE=openai")
        self.model = model
        self.base_url = base_url.rstrip("/")
        self.client = client or OpenAI(
            api_key=api_key,
            base_url=self.base_url,
            timeout=timeout_seconds,
        )

    def generate(self, agent_name: str, prompt: str) -> dict[str, Any]:
        output_model = AGENT_MODELS.get(agent_name)
        if output_model is None:
            raise ValueError(f"Unsupported OpenAI agent: {agent_name}")

        schema = output_model.model_json_schema()
        try:
            response = self.client.responses.create(
                model=self.model,
                instructions=(
                    f"You are the {agent_name} agent. Return only the requested "
                    "structured response."
                ),
                input=prompt,
                text={
                    "format": {
                        "type": "json_schema",
                        "name": f"{agent_name}_response",
                        "strict": False,
                        "schema": schema,
                    }
                },
                reasoning={"effort": "medium"},
            )
        except APITimeoutError as error:
            raise RuntimeError(
                f"OpenAI {agent_name} request exceeded the configured timeout"
            ) from error
        except APIConnectionError as error:
            raise RuntimeError(
                "OpenAI API is unavailable. Check network access and OPENAI_BASE_URL."
            ) from error
        except APIStatusError as error:
            raise RuntimeError(
                f"OpenAI request failed with status {error.status_code}: "
                f"{self._error_detail(error.response)}"
            ) from error

        try:
            generated = json.loads(response.output_text)
        except (TypeError, json.JSONDecodeError, ValueError) as error:
            raise RuntimeError("OpenAI returned an invalid structured response") from error

        if not isinstance(generated, dict):
            raise RuntimeError("OpenAI returned JSON that is not an object")
        return generated

    @staticmethod
    def _error_detail(response: httpx.Response) -> str:
        try:
            error = response.json().get("error", {})
            return str(error.get("message", error) if isinstance(error, dict) else error)
        except ValueError:
            return response.text or "unknown error"
