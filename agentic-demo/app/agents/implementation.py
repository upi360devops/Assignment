"""AI-first implementation generation with a constrained deterministic fallback."""

from pathlib import Path
from textwrap import dedent

from app.llm.base import LLMProvider
from app.models.schemas import GeneratedImplementation, ImplementationResult, TaskPlan
from app.utils.files import atomic_write_text

PROJECT_ROOT = Path(__file__).resolve().parents[2]
CLICK_INCREMENT = "    increment_click_count(short_code)"
BROKEN_CLICK_INCREMENT = "    # Controlled demo defect: click count is not incremented"
ALLOWED_AI_IMPLEMENTATION_FILES = {
    "app.py",
    "database.py",
    "README.md",
}


APP_TEMPLATE = dedent(
    """
    import hashlib
    from contextlib import asynccontextmanager

    from fastapi import FastAPI, HTTPException
    from fastapi.responses import RedirectResponse
    from pydantic import BaseModel

    from database import create_url, get_url, increment_click_count, init_db


    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        init_db()
        yield


    app = FastAPI(title="URL Shortener", lifespan=lifespan)


    class URLRequest(BaseModel):
        url: str


    def make_short_code(url: str) -> str:
        return hashlib.sha256(url.encode("utf-8")).hexdigest()[:6]


    @app.post("/urls")
    def shorten_url(request: URLRequest) -> dict[str, str]:
        short_code = make_short_code(request.url)
        create_url(request.url, short_code)
        return {
            "short_code": short_code,
            "short_url": f"http://localhost:9000/{short_code}",
        }


    @app.get("/urls/{short_code}/analytics")
    def analytics(short_code: str) -> dict[str, str | int]:
        record = get_url(short_code)
        if record is None:
            raise HTTPException(status_code=404, detail="Short URL not found")
        return {
            "short_code": record["short_code"],
            "original_url": record["original_url"],
            "clicks": record["click_count"],
        }


    @app.get("/{short_code}")
    def redirect(short_code: str) -> RedirectResponse:
        record = get_url(short_code)
        if record is None:
            raise HTTPException(status_code=404, detail="Short URL not found")
        increment_click_count(short_code)
        return RedirectResponse(record["original_url"])
    """
).lstrip()


DATABASE_TEMPLATE = dedent(
    '''
    import sqlite3
    from pathlib import Path
    from typing import Any


    DATABASE_PATH = Path(__file__).with_name("urls.db")


    def connect() -> sqlite3.Connection:
        connection = sqlite3.connect(DATABASE_PATH)
        connection.row_factory = sqlite3.Row
        return connection


    def init_db() -> None:
        with connect() as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS urls (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    original_url TEXT NOT NULL,
                    short_code TEXT NOT NULL UNIQUE,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    click_count INTEGER NOT NULL DEFAULT 0
                )
                """
            )


    def create_url(original_url: str, short_code: str) -> None:
        with connect() as connection:
            connection.execute(
                "INSERT OR IGNORE INTO urls (original_url, short_code) VALUES (?, ?)",
                (original_url, short_code),
            )


    def get_url(short_code: str) -> dict[str, Any] | None:
        with connect() as connection:
            row = connection.execute(
                "SELECT * FROM urls WHERE short_code = ?",
                (short_code,),
            ).fetchone()
        return dict(row) if row else None


    def increment_click_count(short_code: str) -> None:
        with connect() as connection:
            connection.execute(
                "UPDATE urls SET click_count = click_count + 1 WHERE short_code = ?",
                (short_code,),
            )
    '''
).lstrip()


TEST_TEMPLATE = dedent(
    """
    import importlib.util
    import sys
    from pathlib import Path

    from fastapi.testclient import TestClient


    PROJECT_DIR = Path(__file__).resolve().parent
    sys.path.insert(0, str(PROJECT_DIR))

    import database


    spec = importlib.util.spec_from_file_location(
        "generated_url_shortener_app",
        PROJECT_DIR / "app.py",
    )
    generated_app = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(generated_app)


    def test_url_shortener_flow(tmp_path: Path) -> None:
        database.DATABASE_PATH = tmp_path / "test_urls.db"

        with TestClient(generated_app.app) as client:
            create_response = client.post(
                "/urls",
                json={"url": "https://example.com"},
            )
            assert create_response.status_code == 200
            short_code = create_response.json()["short_code"]
            assert create_response.json()["short_url"] == (
                f"http://localhost:9000/{short_code}"
            )

            redirect_response = client.get(f"/{short_code}", follow_redirects=False)
            assert redirect_response.status_code == 307
            assert redirect_response.headers["location"] == "https://example.com"

            analytics_response = client.get(f"/urls/{short_code}/analytics")
            assert analytics_response.status_code == 200
            assert analytics_response.json() == {
                "short_code": short_code,
                "original_url": "https://example.com",
                "clicks": 1,
            }
    """
).lstrip()


README_TEMPLATE = dedent(
    """
    # Generated URL Shortener

    A deterministic FastAPI and SQLite URL-shortener demo.

    ## Run

    ```bash
    uvicorn app:app --reload --port 9000
    ```

    ## Test

    ```bash
    pytest -q
    ```
    """
).lstrip()


class ImplementationAgent:
    def __init__(
        self,
        output_dir: Path | None = None,
        provider: LLMProvider | None = None,
        mode: str = "ai",
    ) -> None:
        self.output_dir = output_dir or PROJECT_ROOT / "generated" / "url_shortener"
        self.provider = provider
        self.mode = mode

    def run(
        self,
        task_plan: TaskPlan | None = None,
        simulate_test_failure: bool = False,
        repair_feedback: str | None = None,
    ) -> ImplementationResult:
        if self.mode == "ai" and self.provider is not None and not simulate_test_failure:
            try:
                return self._run_ai(task_plan, repair_feedback)
            except Exception as error:
                return self._run_controlled(
                    simulate_test_failure=False,
                    fallback_reason=str(error),
                )

        fallback_reason = None
        if self.mode == "ai" and self.provider is None:
            fallback_reason = "AI provider is not configured"
        elif self.mode == "ai" and simulate_test_failure:
            fallback_reason = "Repair demonstration uses the controlled defect fixture"
        return self._run_controlled(simulate_test_failure, fallback_reason)

    def _run_ai(
        self,
        task_plan: TaskPlan | None,
        repair_feedback: str | None = None,
    ) -> ImplementationResult:
        prompt = (
            "Generate a small runnable FastAPI URL-shortener project. "
            "Use sqlite3 directly and implement POST /urls, GET /{short_code}, and "
            "GET /urls/{short_code}/analytics. Use deterministic short codes. "
            "Return exactly three application files named app.py, database.py, and "
            "README.md. Do not generate tests; the independent Test Agent owns the "
            "test suite. Do not include markdown fences in file content.\n\nTask plan:\n"
            f"{task_plan.model_dump_json(indent=2) if task_plan else 'No task plan supplied'}"
        )
        if repair_feedback:
            prompt += (
                "\n\nThis is a repair attempt. Fix the implementation based on the "
                "independent pytest failures below. Preserve the requested behavior and "
                "return all three complete application files.\n\n"
                f"Pytest feedback:\n{repair_feedback}"
            )
        response = self.provider.generate("implementation", prompt)
        if not isinstance(response, dict) or not isinstance(response.get("files"), list):
            raise ValueError("AI response did not contain an implementation file list")

        returned_files = response["files"]
        allowed_files = [
            item
            for item in returned_files
            if isinstance(item, dict) and item.get("path") in ALLOWED_AI_IMPLEMENTATION_FILES
        ]
        ignored_paths = [
            str(item.get("path", "<missing path>"))
            for item in returned_files
            if not (isinstance(item, dict) and item.get("path") in ALLOWED_AI_IMPLEMENTATION_FILES)
        ]
        generated = GeneratedImplementation.model_validate({**response, "files": allowed_files})
        files = {item.path: item.content for item in generated.files}
        if set(files) != ALLOWED_AI_IMPLEMENTATION_FILES or len(generated.files) != len(files):
            raise ValueError("AI response must contain exactly the three allowed application files")
        if any(not content.strip() for content in files.values()):
            raise ValueError("AI response contained an empty implementation file")

        generated_files = self._write_files(files)
        contract_notes = (
            [
                "Ignored additional AI files outside the Implementation Agent allowlist: "
                + ", ".join(ignored_paths)
            ]
            if ignored_paths
            else []
        )
        return ImplementationResult(
            success=True,
            generated_files=generated_files,
            notes=[
                "Generated by the configured AI model",
                *contract_notes,
                *generated.notes,
            ],
            method="ai",
        )

    def _run_controlled(
        self,
        simulate_test_failure: bool,
        fallback_reason: str | None = None,
    ) -> ImplementationResult:
        self.output_dir.mkdir(parents=True, exist_ok=True)
        app_template = APP_TEMPLATE
        notes = ["Generated deterministic URL shortener template"]
        if fallback_reason:
            notes.insert(0, "AI generation unavailable; switched to controlled templates")
        if simulate_test_failure:
            app_template = app_template.replace(
                CLICK_INCREMENT,
                BROKEN_CLICK_INCREMENT,
            )
            notes.append("Injected controlled click-count defect for repair demo")

        templates = {
            "app.py": app_template,
            "database.py": DATABASE_TEMPLATE,
            "test_url_shortener.py": TEST_TEMPLATE,
            "README.md": README_TEMPLATE,
        }

        return ImplementationResult(
            success=True,
            generated_files=self._write_files(templates),
            notes=notes,
            method="controlled",
            fallback_reason=fallback_reason,
        )

    def _write_files(self, files: dict[str, str]) -> list[str]:
        self.output_dir.mkdir(parents=True, exist_ok=True)
        generated_files = []
        for filename, content in files.items():
            path = self.output_dir / filename
            if not path.is_file() or path.read_text(encoding="utf-8") != content:
                atomic_write_text(path, content)
            generated_files.append(str(path))
        return generated_files
