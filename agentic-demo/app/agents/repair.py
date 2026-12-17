"""Bounded repair for the controlled click-count failure demonstration."""

from pathlib import Path

from app.agents.implementation import (
    BROKEN_CLICK_INCREMENT,
    CLICK_INCREMENT,
    PROJECT_ROOT,
)
from app.models.schemas import ImplementationResult
from app.utils.files import atomic_write_text


class RepairAgent:
    def __init__(self, app_path: Path | None = None) -> None:
        self.app_path = app_path or PROJECT_ROOT / "generated" / "url_shortener" / "app.py"

    def run(self) -> ImplementationResult:
        if not self.app_path.is_file():
            return ImplementationResult(
                success=False,
                generated_files=[],
                notes=["Controlled repair failed: generated app.py was not found"],
            )

        content = self.app_path.read_text(encoding="utf-8")
        if BROKEN_CLICK_INCREMENT not in content:
            return ImplementationResult(
                success=False,
                generated_files=[str(self.app_path)],
                notes=["Controlled repair failed: expected defect was not found"],
            )

        atomic_write_text(
            self.app_path,
            content.replace(BROKEN_CLICK_INCREMENT, CLICK_INCREMENT, 1),
        )
        return ImplementationResult(
            success=True,
            generated_files=[str(self.app_path)],
            notes=[
                "Identified missing click-count increment in redirect handler",
                "Restored deterministic click-count increment",
            ],
        )
