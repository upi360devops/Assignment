# Contributing

## Development setup

Use Python 3.11 or 3.12. Create a virtual environment and install the development
dependencies:

```bash
python -m venv .venv
python -m pip install -r requirements-dev.txt
```

Copy `.env.example` to `.env` and use `LLM_MODE=mock` for development unless a test
specifically exercises a mocked provider transport. Never use live API keys in tests.

## Standards

- Keep provider integrations behind `LLMProvider` and return structured dictionaries
  validated by the existing Pydantic contracts.
- Add comments for non-obvious constraints, safety decisions, and recovery behavior;
  do not restate straightforward code.
- Keep generated paths allowlisted and never execute user-controlled paths.
- Add or update tests for behavior changes.
- Preserve the human approval boundary and pytest authority over pass/fail decisions.

Run all checks before opening a pull request:

```bash
python -m ruff format .
python -m ruff check .
python -m pytest -q
```

## Pull requests

Keep pull requests focused. Explain the outcome, validation evidence, operational risk,
and rollback approach. Do not commit `.env`, API keys, databases, generated projects,
reports, caches, or virtual environments.
