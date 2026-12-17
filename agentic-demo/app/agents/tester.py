"""Independent test generation, bounded pytest execution, and AI result review."""

import os
import re
import signal
import subprocess
import sys
import tempfile
from pathlib import Path
from uuid import uuid4

from app.agents.implementation import TEST_TEMPLATE
from app.llm.base import LLMProvider
from app.models.schemas import GeneratedTestSuite, TaskPlan, TestAnalysis, TestResult
from app.utils.files import atomic_write_text

PROJECT_ROOT = Path(__file__).resolve().parents[2]
GENERATED_TEST = "generated/url_shortener/test_url_shortener.py"
GENERATED_PROJECT = PROJECT_ROOT / "generated" / "url_shortener"
GENERATED_TEST_PATH = PROJECT_ROOT / GENERATED_TEST
GENERATED_TEST_TEMP = GENERATED_PROJECT / ".pytest_runs"
TEST_SOURCE_FILES = ("app.py", "database.py", "README.md")


class TestAgent:
    __test__ = False

    def __init__(
        self,
        provider: LLMProvider | None = None,
        mode: str = "ai",
    ) -> None:
        self.provider = provider
        self.mode = mode

    def run(self, task_plan: TaskPlan | None = None) -> TestResult:
        generation_method, generation_notes, generation_fallback = self._prepare_test_suite(
            task_plan
        )
        GENERATED_TEST_TEMP.mkdir(parents=True, exist_ok=True)
        test_temp = GENERATED_TEST_TEMP / str(uuid4())
        command = [
            sys.executable,
            "-m",
            "pytest",
            f"--basetemp={test_temp}",
            GENERATED_TEST,
            "-q",
        ]

        returncode, output, timed_out = self._execute(command)
        if timed_out:
            result = TestResult(
                success=False,
                total=1,
                passed=0,
                failed=1,
                failures=["Generated project tests timed out after 60 seconds"],
                generated_test_file=str(GENERATED_TEST_PATH),
                test_generation_method=generation_method,
                test_generation_notes=generation_notes,
                test_generation_fallback_reason=generation_fallback,
            )
            return self._add_ai_reasoning(result, output)
        passed = self._count(r"(\d+)\s+passed", output)
        failed = self._count(r"(\d+)\s+failed", output)
        success = returncode == 0

        if not success and failed == 0:
            failed = 1

        failures = []
        if not success:
            failures.append(f"pytest exited with code {returncode}\n{output}")

        result = TestResult(
            success=success,
            total=passed + failed,
            passed=passed,
            failed=failed,
            failures=failures,
            generated_test_file=str(GENERATED_TEST_PATH),
            test_generation_method=generation_method,
            test_generation_notes=generation_notes,
            test_generation_fallback_reason=generation_fallback,
        )
        return self._add_ai_reasoning(result, output)

    def _prepare_test_suite(
        self,
        task_plan: TaskPlan | None,
    ) -> tuple[str, list[str], str | None]:
        if self.mode == "ai" and self.provider is not None:
            try:
                source_sections = []
                for filename in TEST_SOURCE_FILES:
                    path = GENERATED_PROJECT / filename
                    if path.is_file():
                        source_sections.append(
                            f"--- {filename} ---\n{path.read_text(encoding='utf-8')}"
                        )
                if not source_sections:
                    raise ValueError("Generated application files are not available")

                task_plan_json = (
                    task_plan.model_dump_json(indent=2) if task_plan else "No task plan supplied"
                )
                prompt = (
                    "Generate an independent pytest suite for this generated FastAPI "
                    "application. Test observable behavior from the task plan, including "
                    "URL creation, redirects, analytics, and important error cases that "
                    "the implementation claims to support. Use FastAPI TestClient, "
                    "use follow_redirects=False (never allow_redirects=False) when "
                    "testing redirects, "
                    "isolate SQLite state with tmp_path, require no network access, and "
                    "return exactly one non-empty file named test_url_shortener.py. "
                    "Do not alter or repair the application code and do not include "
                    "markdown fences.\n\nTask plan:\n"
                    f"{task_plan_json}"
                    "\n\nGenerated application source:\n" + "\n\n".join(source_sections)
                )
                generated = GeneratedTestSuite.model_validate(
                    self.provider.generate("test_generation", prompt)
                )
                files = {item.path: item.content for item in generated.files}
                if (
                    set(files) != {"test_url_shortener.py"}
                    or len(generated.files) != 1
                    or not files["test_url_shortener.py"].strip()
                ):
                    raise ValueError(
                        "AI response must contain exactly one non-empty test_url_shortener.py"
                    )
                test_content = files["test_url_shortener.py"]
                compatibility_notes = []
                if "allow_redirects=" in test_content:
                    test_content = test_content.replace("allow_redirects=", "follow_redirects=")
                    compatibility_notes.append(
                        "Normalized legacy TestClient allow_redirects argument to follow_redirects"
                    )
                try:
                    compile(test_content, "test_url_shortener.py", "exec")
                except SyntaxError as error:
                    raise ValueError(
                        f"AI-generated test suite has invalid Python syntax: {error.msg}"
                    ) from error

                self._write_test(test_content)
                return "ai", [*generated.notes, *compatibility_notes], None
            except Exception as error:
                self._write_test(TEST_TEMPLATE)
                return (
                    "controlled",
                    ["Controlled test suite used after AI test generation failed"],
                    str(error),
                )

        self._write_test(TEST_TEMPLATE)
        fallback = "AI provider is not configured" if self.mode == "ai" else None
        return "controlled", ["Using controlled deterministic test suite"], fallback

    @staticmethod
    def _write_test(content: str) -> None:
        GENERATED_PROJECT.mkdir(parents=True, exist_ok=True)
        if (
            not GENERATED_TEST_PATH.is_file()
            or GENERATED_TEST_PATH.read_text(encoding="utf-8") != content
        ):
            atomic_write_text(GENERATED_TEST_PATH, content)

    def _add_ai_reasoning(self, result: TestResult, output: str) -> TestResult:
        if self.mode != "ai":
            return result
        if self.provider is None:
            result.fallback_reason = "AI provider is not configured"
            return result

        prompt = (
            "Review this pytest execution result. Explain what the evidence shows, "
            "identify actionable findings, and recommend next steps. Do not change "
            "the pass/fail decision; pytest is the source of truth.\n\n"
            f"pytest success: {result.success}\n"
            f"total: {result.total}\npassed: {result.passed}\nfailed: {result.failed}\n"
            f"output:\n{output or '(no pytest output)'}"
        )
        try:
            result.analysis = TestAnalysis.model_validate(self.provider.generate("testing", prompt))
            result.method = "ai"
        except Exception as error:
            result.fallback_reason = str(error)
        return result

    @staticmethod
    def _execute(command: list[str]) -> tuple[int, str, bool]:
        creationflags = subprocess.CREATE_NEW_PROCESS_GROUP if sys.platform == "win32" else 0
        with tempfile.TemporaryFile(mode="w+", encoding="utf-8") as output_file:
            process = subprocess.Popen(
                command,
                cwd=PROJECT_ROOT,
                stdout=output_file,
                stderr=subprocess.STDOUT,
                text=True,
                creationflags=creationflags,
                start_new_session=sys.platform != "win32",
            )
            try:
                returncode = process.wait(timeout=60)
            except subprocess.TimeoutExpired:
                TestAgent._terminate_process_tree(process)
                return 1, "Generated project tests timed out after 60 seconds", True

            output_file.seek(0)
            return returncode, output_file.read().strip(), False

    @staticmethod
    def _terminate_process_tree(process: subprocess.Popen[str]) -> None:
        if sys.platform == "win32":
            try:
                subprocess.run(
                    ["taskkill", "/PID", str(process.pid), "/T", "/F"],
                    capture_output=True,
                    text=True,
                    timeout=5,
                    check=False,
                )
            except (OSError, subprocess.TimeoutExpired):
                pass
        else:
            try:
                os.killpg(os.getpgid(process.pid), signal.SIGKILL)
            except (OSError, ProcessLookupError):
                pass

        if process.poll() is None:
            process.kill()
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            pass

    @staticmethod
    def _count(pattern: str, output: str) -> int:
        match = re.search(pattern, output)
        return int(match.group(1)) if match else 0
