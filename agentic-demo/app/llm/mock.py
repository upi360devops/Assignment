from typing import Any

from app.llm.base import LLMProvider


class MockLLMProvider(LLMProvider):
    def generate(self, agent_name: str, prompt: str) -> dict[str, Any]:
        generators = {
            "requirement": self._requirement_response,
            "architecture": self._architecture_response,
            "risk": self._risk_response,
            "planner": self._planner_response,
        }

        generator = generators.get(agent_name)
        if generator is None:
            raise ValueError(f"Unsupported mock agent: {agent_name}")

        return generator(prompt)

    @staticmethod
    def _requirement_response(prompt: str) -> dict[str, Any]:
        requirement = prompt.strip() or "Build a URL shortener with analytics"
        ambiguous = "Scenario: ambiguous" in prompt
        return {
            "original_requirement": requirement,
            "summary": "Build a URL shortener that redirects users and tracks usage.",
            "functional_requirements": [
                "Create a short URL",
                "Redirect a short URL",
                "Track analytics",
            ],
            "non_functional_requirements": [
                "Scalable architecture",
                "Persistent storage",
                "Reasonable reliability",
            ],
            "assumptions": (
                [
                    "prototype target under 200 ms locally",
                    "click-count analytics only",
                    "no authentication",
                    "single-region architecture",
                ]
                if ambiguous
                else [
                    "No authentication for prototype",
                    "SQLite is acceptable for demo",
                    "Single-region demo",
                ]
            ),
            "ambiguities": (
                [
                    "expected latency target unspecified",
                    "traffic volume unspecified",
                    "required analytics unspecified",
                    "retention requirements unspecified",
                ]
                if ambiguous
                else [
                    "Traffic volume not specified",
                    "Analytics depth not specified",
                ]
            ),
        }

    @staticmethod
    def _architecture_response(_prompt: str) -> dict[str, Any]:
        return {
            "style": "Modular Monolith",
            "components": [
                "FastAPI API",
                "URL Service",
                "Analytics",
                "SQLite Repository",
            ],
            "api_endpoints": [
                "POST /urls",
                "GET /{short_code}",
                "GET /urls/{short_code}/analytics",
            ],
            "persistence": "SQLite for demonstration",
            "data_flow": [
                "API validates requests and delegates to the URL Service",
                "URL Service stores URL mappings in the SQLite Repository",
                "Redirects record visits through Analytics",
            ],
            "tradeoffs": [
                "A modular monolith is easy to demo but scales less independently",
                "SQLite is simple locally but unsuitable for high write concurrency",
            ],
        }

    @staticmethod
    def _risk_response(_prompt: str) -> dict[str, Any]:
        return {
            "risks": [
                "Short-code collisions could map users to the wrong URL",
                "Malicious destination URLs could be submitted",
                "SQLite write contention could limit concurrent analytics updates",
                "Unbounded analytics data could increase storage usage",
            ],
            "mitigations": [
                "Enforce unique short codes and retry code generation on collision",
                "Validate URL schemes and reject malformed destinations",
                "Keep analytics writes small and document demo-scale limits",
                "Add a retention policy before production use",
            ],
            "overall_risk": "MEDIUM",
        }

    @staticmethod
    def _planner_response(_prompt: str) -> dict[str, Any]:
        return {
            "tasks": [
                {
                    "id": "T1",
                    "title": "Define API contract",
                    "description": "Define request and response shapes for URL operations.",
                    "dependencies": [],
                },
                {
                    "id": "T2",
                    "title": "Create persistence model",
                    "description": "Create SQLite models for URL mappings and analytics.",
                    "dependencies": ["T1"],
                },
                {
                    "id": "T3",
                    "title": "Implement short URL creation",
                    "description": "Create and persist unique short URLs.",
                    "dependencies": ["T1", "T2"],
                },
                {
                    "id": "T4",
                    "title": "Implement redirect",
                    "description": "Resolve short codes and redirect to destination URLs.",
                    "dependencies": ["T2", "T3"],
                },
                {
                    "id": "T5",
                    "title": "Implement analytics",
                    "description": "Record redirects and expose visit counts.",
                    "dependencies": ["T2", "T4"],
                },
                {
                    "id": "T6",
                    "title": "Add tests",
                    "description": "Test creation, redirect, analytics, and error paths.",
                    "dependencies": ["T3", "T4", "T5"],
                },
                {
                    "id": "T7",
                    "title": "Validate artifacts",
                    "description": "Confirm generated files and test results are complete.",
                    "dependencies": ["T6"],
                },
            ]
        }
