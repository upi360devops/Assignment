from app.llm.base import LLMProvider
from app.llm.provider import get_llm_provider
from app.models.schemas import ArchitectureDecision, RequirementAnalysis


class ArchitectureAgent:
    def __init__(self, provider: LLMProvider | None = None) -> None:
        self.provider = provider or get_llm_provider()

    def run(self, requirement_analysis: RequirementAnalysis) -> ArchitectureDecision:
        prompt = (
            "Design a simple architecture for this analyzed requirement. Include "
            "components, API endpoints, persistence, data flow, and tradeoffs.\n\n"
            f"Requirement analysis:\n{requirement_analysis.model_dump_json(indent=2)}"
        )
        response = self.provider.generate("architecture", prompt)
        return ArchitectureDecision.model_validate(response)
