from pathlib import Path

from app.agents.tester import GENERATED_TEST, TestAgent


class FakeTestProvider:
    def generate(self, agent_name: str, prompt: str) -> dict:
        if agent_name == "test_generation":
            assert "Generated application source" in prompt
            return {
                "files": [
                    {
                        "path": "test_url_shortener.py",
                        "content": "def test_ai_generated():\n    assert True\n",
                    }
                ],
                "notes": ["Generated independent tests"],
            }
        assert agent_name == "testing"
        assert "pytest success: False" in prompt
        return {
            "summary": "The test run failed.",
            "findings": ["One pytest failure was reported."],
            "recommendations": ["Inspect the failure traceback."],
        }


def test_test_agent_runs_generated_project_tests() -> None:
    result = TestAgent().run()

    assert result.success is True
    assert result.total == 1
    assert result.passed == 1
    assert result.failed == 0
    assert result.failures == []


def test_test_agent_captures_failure(monkeypatch) -> None:
    def failed_run(command):
        assert command[-2:] == [GENERATED_TEST, "-q"]
        return 1, "1 failed in 0.10s\nReadable failure details", False

    monkeypatch.setattr(TestAgent, "_execute", staticmethod(failed_run))

    result = TestAgent().run()

    assert result.success is False
    assert result.total == 1
    assert result.passed == 0
    assert result.failed == 1
    assert "Readable failure details" in result.failures[0]


def test_test_agent_reports_bounded_timeout(monkeypatch) -> None:
    monkeypatch.setattr(
        TestAgent,
        "_execute",
        staticmethod(lambda _command: (1, "timed out", True)),
    )

    result = TestAgent().run()

    assert result.success is False
    assert result.failed == 1
    assert result.failures == ["Generated project tests timed out after 60 seconds"]


def test_test_agent_adds_ai_reasoning_without_overriding_pytest(monkeypatch) -> None:
    monkeypatch.setattr(
        TestAgent,
        "_execute",
        staticmethod(lambda _command: (1, "1 failed in 0.10s", False)),
    )

    result = TestAgent(provider=FakeTestProvider()).run()

    assert result.success is False
    assert result.failed == 1
    assert result.method == "ai"
    assert result.analysis is not None
    assert result.analysis.summary == "The test run failed."
    assert result.test_generation_method == "ai"
    assert result.generated_test_file is not None


def test_test_agent_keeps_pytest_result_when_ai_review_fails(monkeypatch) -> None:
    class FailingProvider:
        def generate(self, _agent_name: str, _prompt: str) -> dict:
            raise RuntimeError("review unavailable")

    monkeypatch.setattr(
        TestAgent,
        "_execute",
        staticmethod(lambda _command: (0, "1 passed in 0.10s", False)),
    )

    result = TestAgent(provider=FailingProvider()).run()

    assert result.success is True
    assert result.method == "controlled"
    assert result.fallback_reason == "review unavailable"


def test_test_agent_normalizes_legacy_redirect_argument(monkeypatch) -> None:
    class LegacyRedirectProvider:
        def generate(self, agent_name: str, _prompt: str) -> dict:
            if agent_name == "test_generation":
                return {
                    "files": [
                        {
                            "path": "test_url_shortener.py",
                            "content": (
                                "def test_redirect(client):\n"
                                "    client.get('/abc', allow_redirects=False)\n"
                            ),
                        }
                    ],
                    "notes": [],
                }
            return {
                "summary": "Reviewed pytest output",
                "findings": [],
                "recommendations": [],
            }

    monkeypatch.setattr(
        TestAgent,
        "_execute",
        staticmethod(lambda _command: (0, "1 passed in 0.10s", False)),
    )

    result = TestAgent(provider=LegacyRedirectProvider()).run()
    generated = Path(result.generated_test_file).read_text(encoding="utf-8")

    assert "follow_redirects=False" in generated
    assert "allow_redirects=False" not in generated
    assert "Normalized legacy TestClient" in result.test_generation_notes[-1]
