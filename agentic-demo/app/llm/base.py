from abc import ABC, abstractmethod
from typing import Any


class LLMProvider(ABC):
    @abstractmethod
    def generate(self, agent_name: str, prompt: str) -> dict[str, Any]:
        """Return structured output for an agent."""
