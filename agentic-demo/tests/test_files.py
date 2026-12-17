from pathlib import Path

from app.utils.files import atomic_write_text


def test_atomic_write_text_creates_and_replaces_content(tmp_path: Path) -> None:
    target = tmp_path / "nested" / "artifact.txt"

    atomic_write_text(target, "first")
    atomic_write_text(target, "second")

    assert target.read_text(encoding="utf-8") == "second"
    assert list(target.parent.glob("*.tmp")) == []
