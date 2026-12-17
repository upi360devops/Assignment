from app.llm.base import LLMProvider
from app.llm.provider import get_llm_provider
from app.models.schemas import ArchitectureDecision, RequirementAnalysis, TaskPlan


class PlannerAgent:
    def __init__(self, provider: LLMProvider | None = None) -> None:
        self.provider = provider or get_llm_provider()

    def run(
        self,
        requirement_analysis: RequirementAnalysis,
        architecture: ArchitectureDecision,
    ) -> TaskPlan:
        prompt = (
            "Create an ordered implementation plan with explicit task dependencies.\n\n"
            f"Requirement analysis:\n{requirement_analysis.model_dump_json(indent=2)}\n\n"
            f"Architecture:\n{architecture.model_dump_json(indent=2)}"
        )
        response = self.provider.generate("planner", prompt)
        return TaskPlan.model_validate(response)
