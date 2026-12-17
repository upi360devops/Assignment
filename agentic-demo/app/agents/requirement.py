from app.llm.base import LLMProvider
from app.llm.provider import get_llm_provider
from app.models.schemas import RequirementAnalysis


class RequirementAgent:
    def __init__(self, provider: LLMProvider | None = None) -> None:
        self.provider = provider or get_llm_provider()

    def run(
        self,
        requirement: str,
        scenario: str = "greenfield",
    ) -> RequirementAnalysis:
        prompt = (
            "Analyze the following software requirement. Return functional and "
            "non-functional requirements, assumptions, and ambiguities.\n\n"
            f"Scenario: {scenario}\n\n"
            f"Requirement:\n{requirement}"
        )
        response = self.provider.generate("requirement", prompt)
        return RequirementAnalysis.model_validate(response)
