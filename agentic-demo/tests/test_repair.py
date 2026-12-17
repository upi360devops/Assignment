from pathlib import Path

from app.agents.implementation import (
    BROKEN_CLICK_INCREMENT,
    CLICK_INCREMENT,
    ImplementationAgent,
)
from app.agents.repair import RepairAgent


def test_repair_agent_fixes_controlled_click_count_defect(tmp_path: Path) -> None:
    output_dir = tmp_path / "url_shortener"
    ImplementationAgent(output_dir).run(simulate_test_failure=True)
    app_path = output_dir / "app.py"
    assert BROKEN_CLICK_INCREMENT in app_path.read_text(encoding="utf-8")

    result = RepairAgent(app_path).run()

    repaired_content = app_path.read_text(encoding="utf-8")
    assert result.success is True
    assert "Identified missing click-count increment" in result.notes[0]
    assert BROKEN_CLICK_INCREMENT not in repaired_content
    assert CLICK_INCREMENT in repaired_content
