"""Safe filesystem helpers used for generated runtime artifacts."""

from pathlib import Path
from uuid import uuid4


def atomic_write_text(path: Path, content: str) -> None:
    """Replace a UTF-8 text file without exposing a partially written artifact."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = path.with_name(f".{path.name}.{uuid4().hex}.tmp")
    try:
        temporary_path.write_text(content, encoding="utf-8")
        temporary_path.replace(path)
    finally:
        temporary_path.unlink(missing_ok=True)
