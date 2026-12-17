from app.llm.base import LLMProvider
from app.llm.provider import get_llm_provider
from app.models.schemas import RequirementAnalysis, RiskAnalysis


class RiskAgent:
    def __init__(self, provider: LLMProvider | None = None) -> None:
        self.provider = provider or get_llm_provider()

    def run(self, requirement_analysis: RequirementAnalysis) -> RiskAnalysis:
        prompt = (
            "Identify realistic engineering risks for this analyzed requirement. "
            "Include mitigations and an overall risk level.\n\n"
            f"Requirement analysis:\n{requirement_analysis.model_dump_json(indent=2)}"
        )
        response = self.provider.generate("risk", prompt)
        return RiskAnalysis.model_validate(response)
