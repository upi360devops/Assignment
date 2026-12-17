import argparse
from collections.abc import Sequence
from pathlib import Path

import uvicorn

APP_DIR = Path(__file__).resolve().parent / "app"


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Run the agentic demo safely")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", default=8000, type=int)
    parser.add_argument(
        "--reload",
        action="store_true",
        help="Reload only when source files under app/ change",
    )
    args = parser.parse_args(argv)

    options: dict[str, object] = {
        "host": args.host,
        "port": args.port,
        "reload": args.reload,
    }
    if args.reload:
        # AI agents write Python files under generated/. Watching the repository
        # root would restart Uvicorn mid-workflow and erase its in-memory state.
        options["reload_dirs"] = [str(APP_DIR)]

    uvicorn.run("app.main:app", **options)


if __name__ == "__main__":
    main()
