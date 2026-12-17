from pathlib import Path

from app.agents.implementation import ImplementationAgent

AI_FILES = {
    "app.py": "from fastapi import FastAPI\napp = FastAPI()\n",
    "database.py": "import sqlite3\n",
    "README.md": "# AI generated project\n",
}


class FakeProvider:
    def __init__(self, response=None, error: Exception | None = None) -> None:
        self.response = response
        self.error = error

    def generate(self, agent_name: str, prompt: str) -> dict:
        assert agent_name == "implementation"
        assert "POST /urls" in prompt
        if self.error:
            raise self.error
        return self.response


def test_implementation_agent_generates_expected_files(tmp_path: Path) -> None:
    output_dir = tmp_path / "url_shortener"

    result = ImplementationAgent(output_dir).run()

    expected_names = {
        "app.py",
        "database.py",
        "test_url_shortener.py",
        "README.md",
    }
    assert result.success is True
    assert {Path(path).name for path in result.generated_files} == expected_names
    assert {path.name for path in output_dir.iterdir()} == expected_names


def test_implementation_agent_output_is_deterministic(tmp_path: Path) -> None:
    output_dir = tmp_path / "url_shortener"
    agent = ImplementationAgent(output_dir)

    agent.run()
    first_contents = {path.name: path.read_text(encoding="utf-8") for path in output_dir.iterdir()}
    first_mtimes = {path.name: path.stat().st_mtime_ns for path in output_dir.iterdir()}
    agent.run()
    second_contents = {path.name: path.read_text(encoding="utf-8") for path in output_dir.iterdir()}

    assert second_contents == first_contents
    assert {path.name: path.stat().st_mtime_ns for path in output_dir.iterdir()} == (first_mtimes)


def test_implementation_agent_writes_structured_ai_files(tmp_path: Path) -> None:
    response = {
        "files": [{"path": path, "content": content} for path, content in AI_FILES.items()],
        "notes": ["Generated for the task plan"],
    }
    result = ImplementationAgent(
        tmp_path / "ai_project",
        provider=FakeProvider(response),
        mode="ai",
    ).run()

    assert result.success is True
    assert result.method == "ai"
    assert result.fallback_reason is None
    assert (tmp_path / "ai_project" / "app.py").read_text(encoding="utf-8") == (AI_FILES["app.py"])


def test_implementation_agent_falls_back_when_ai_fails(tmp_path: Path) -> None:
    result = ImplementationAgent(
        tmp_path / "fallback_project",
        provider=FakeProvider(error=RuntimeError("model timed out")),
        mode="ai",
    ).run()

    assert result.success is True
    assert result.method == "controlled"
    assert result.fallback_reason == "model timed out"
    assert "switched to controlled templates" in result.notes[0]
    assert (tmp_path / "fallback_project" / "test_url_shortener.py").is_file()


def test_implementation_agent_ignores_extra_ai_test_file(tmp_path: Path) -> None:
    response = {
        "files": [{"path": path, "content": content} for path, content in AI_FILES.items()]
        + [
            {
                "path": "test_url_shortener.py",
                "content": "def test_generated():\n    assert True\n",
            }
        ],
        "notes": [],
    }

    output_dir = tmp_path / "ai_project"
    result = ImplementationAgent(
        output_dir,
        provider=FakeProvider(response),
        mode="ai",
    ).run()

    assert result.method == "ai"
    assert result.fallback_reason is None
    assert not (output_dir / "test_url_shortener.py").exists()
    assert "test_url_shortener.py" in result.notes[1]


def test_implementation_agent_rejects_unexpected_ai_paths(tmp_path: Path) -> None:
    response = {
        "files": [{"path": "../outside.py", "content": "unsafe"}],
        "notes": [],
    }
    result = ImplementationAgent(
        tmp_path / "restricted_project",
        provider=FakeProvider(response),
        mode="ai",
    ).run()

    assert result.method == "controlled"
    assert result.fallback_reason is not None
    assert not (tmp_path / "outside.py").exists()
