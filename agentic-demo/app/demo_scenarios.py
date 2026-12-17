from pydantic import BaseModel


class DemoScenario(BaseModel):
    name: str
    requirement: str


GREENFIELD = DemoScenario(
    name="greenfield",
    requirement=("Build a scalable URL shortener service with APIs, persistence and analytics."),
)

AMBIGUOUS = DemoScenario(
    name="ambiguous",
    requirement="Make our URL shortener faster and improve analytics.",
)

BROWNFIELD = DemoScenario(
    name="brownfield",
    requirement="Enhance the existing URL shortener to support click analytics.",
)

SCENARIOS = {scenario.name: scenario for scenario in (GREENFIELD, AMBIGUOUS, BROWNFIELD)}
