from pathlib import Path

from app.models.schemas import BrownfieldAnalysis

REPOSITORY_ROOT = Path(__file__).resolve().parents[2] / "mock_repository"
KNOWN_FILES = (
    "legacy_url_service.py",
    "README.md",
    "tests/test_legacy.py",
)


class BrownfieldAgent:
    def __init__(self, repository_root: Path | None = None) -> None:
        self.repository_root = repository_root or REPOSITORY_ROOT

    def run(self) -> BrownfieldAnalysis:
        inspected_files = []
        for relative_path in KNOWN_FILES:
            path = self.repository_root / relative_path
            path.read_text(encoding="utf-8")
            inspected_files.append(relative_path)

        return BrownfieldAnalysis(
            inspected_files=inspected_files,
            impacted_files=[
                "legacy_url_service.py",
                "tests/test_legacy.py",
            ],
            required_changes=[
                "add click_count persistence",
                "increment click count during redirect",
                "expose analytics endpoint",
            ],
            potential_api="GET /urls/{short_code}/analytics",
        )
