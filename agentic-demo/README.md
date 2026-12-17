# Agentic Software Engineering Demo

## Purpose

This is an interview-focused prototype demonstrating an end-to-end agentic software
development lifecycle. Structured agents analyze a requirement, propose architecture
and risks, create a task plan, pause for human approval, generate a URL shortener with
the configured AI provider, execute independently generated tests, perform validation,
and produce an engineering report. Controlled templates remain available as an
automatic fallback when AI generation or validation fails.

The project favors readability, reliable local execution, and a clear interview story
over production-grade infrastructure.

## Architecture

```mermaid
flowchart LR
    R[Requirement] --> RA[Requirement Agent]
    RA --> AA[Architecture Agent]
    RA --> RK[Risk Agent]
    AA --> P[Planner Agent]
    RK --> P
    P --> H[Human Approval]
    H -->|Reject: rerun review| RA
    H --> I[Implementation Agent]
    I --> T[Test Agent]
    T -->|Pass| V[Validation Agent]
    T -->|Fail| RP[Repair Agent]
    RP -->|Retry once| T
    V --> ER[Engineering Report]
```

The FastAPI application is a modular monolith. Workflow state is intentionally held in
memory, while the generated demonstration application uses SQLite.

## AI Reasoning by Default

The sample `.env.example` selects `LLM_MODE=gemini`. Requirement, architecture, risk,
planning, implementation, test generation, and test review use the selected provider.
Implementation always starts in AI mode, controlled templates remain an automatic
fallback, and pytest remains the source of truth for pass/fail status. Set
`LLM_MODE=mock` for a fast, repeatable, network-independent demonstration.

Mock responses are validated through the same Pydantic contracts used by live model
providers. No external service is required in mock mode.

## What to Install

Required on every computer:

- **Python 3.11 or 3.12** and `pip`. Check with `python --version`.
- **Git** only when cloning the repository; it is not required when using a downloaded
  ZIP.
- A modern web browser for the workflow UI.
- Internet access when using OpenAI, Gemini, or Claude.

You do **not** need Node.js, Java, Docker, or a separate database. The generated demo
uses Python and SQLite, and SQLite is included with Python. Ollama is the only provider
that requires separate provider software on the computer.

## First-Time Setup

Run all commands from the repository root—the directory containing `README.md`,
`requirements.txt`, and `run.py`.

### Windows PowerShell

```powershell
cd path\to\agentic-demo
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

If PowerShell blocks virtual-environment activation, allow it for the current terminal
only and activate again:

```powershell
Set-ExecutionPolicy -Scope Process Bypass
.venv\Scripts\Activate.ps1
```

From Windows Command Prompt, activate the environment with:

```bat
.venv\Scripts\activate.bat
```

### macOS or Linux

```bash
cd /path/to/agentic-demo
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
cp .env.example .env
```

## Select an LLM Provider

For normal setup, edit only the local `.env` file. You do not need to edit
`app/config.py`, a provider module, `requirements.txt`, or any agent code. The `.env`
file is ignored by Git and must never be committed.

Only the selected provider needs a key. Leave unused provider keys blank. Provider
accounts, API usage, and billing are managed directly in the corresponding provider
console and are not included with this repository.

Common application settings are also configured in `.env`:

```dotenv
APP_NAME=Agentic Software Engineering Demo
LOG_LEVEL=INFO
ALLOWED_HOSTS=127.0.0.1,localhost,testserver
```

Add the deployed hostname to `ALLOWED_HOSTS` before running behind a real domain or
reverse proxy. Do not use `*` outside an isolated demo environment.

| `LLM_MODE` | API key | Extra software | Network |
| --- | --- | --- | --- |
| `openai` | `OPENAI_API_KEY` | None; the Python SDK is installed by `requirements.txt` | Required |
| `gemini` | `GEMINI_API_KEY` | None; this project calls the REST API through `httpx` | Required |
| `claude` | `ANTHROPIC_API_KEY` | None; this project calls the Messages REST API through `httpx` | Required |
| `ollama` | None | Ollama and a downloaded local model | Local after model download |
| `mock` | None | None | Not required |

Environment variables set in the terminal override values in `.env`. If changing
`.env` appears to have no effect, close the terminal or remove the old shell variable,
then restart the application.

### OpenAI

Create an API key and ensure the project has model access, billing, and available rate
limits. The integration uses the official OpenAI Python SDK and Responses API. See the
[OpenAI API quickstart](https://developers.openai.com/api/docs/quickstart).

Set these values in `.env`:

```dotenv
LLM_MODE=openai
OPENAI_API_KEY=your-openai-api-key
OPENAI_BASE_URL=https://api.openai.com/v1
OPENAI_MODEL=gpt-5.6
AI_IMPLEMENTATION_TIMEOUT_SECONDS=300
```

Use a different `OPENAI_MODEL` only when that model is available to your OpenAI
project. Changing API keys inside the same organization does not reset organization or
project rate limits.

### Google Gemini

Create a key in Google AI Studio as described in the
[Gemini API getting-started guide](https://ai.google.dev/gemini-api/docs/get-started).
No Google Python SDK is needed by this repository.

```dotenv
LLM_MODE=gemini
GEMINI_API_KEY=your-gemini-api-key
GEMINI_BASE_URL=https://generativelanguage.googleapis.com/v1beta
GEMINI_MODEL=gemini-flash-latest
AI_IMPLEMENTATION_TIMEOUT_SECONDS=300
```

### Anthropic Claude

Create a key under **Settings → API keys** in the Claude Console. Anthropic recommends
keeping keys out of source control and rotating suspected leaked keys; see the
[Claude authentication guide](https://platform.claude.com/docs/en/manage-claude/authentication).

```dotenv
LLM_MODE=claude
ANTHROPIC_API_KEY=your-anthropic-api-key
ANTHROPIC_BASE_URL=https://api.anthropic.com/v1
ANTHROPIC_MODEL=claude-sonnet-5
ANTHROPIC_MAX_TOKENS=16384
AI_IMPLEMENTATION_TIMEOUT_SECONDS=300
```

`LLM_MODE=anthropic` is accepted as an alias for `claude`. The integration calls the
Claude Messages API directly and uses JSON-schema structured output.

### Local Ollama

Install Ollama using its [official quickstart](https://docs.ollama.com/quickstart).
Windows and macOS normally start the Ollama service with the application; Linux users
may need to run `ollama serve` in a separate terminal. Download the configured model:

```bash
ollama pull qwen2.5-coder:7b-instruct
ollama list
```

Then configure `.env`:

```dotenv
LLM_MODE=ollama
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_MODEL=qwen2.5-coder:7b-instruct
AI_IMPLEMENTATION_TIMEOUT_SECONDS=900
```

Local code-generation models can require substantial RAM and several gigabytes of disk
space. CPU-only execution works but can be slow; increase the timeout when necessary.

### Mock Mode

Use mock mode for a deterministic demo, automated tests, or setup verification without
an API account:

```dotenv
LLM_MODE=mock
AI_IMPLEMENTATION_TIMEOUT_SECONDS=180
```

Mock mode uses deterministic structured responses. Implementation and test generation
still follow the same workflow contracts and can use controlled fallbacks.

## Run the Application

With the virtual environment active, the recommended command is:

```bash
python run.py
```

Alternatively, from Windows Command Prompt:

```bat
python -m uvicorn app.main:app
```

Use `python run.py --reload` instead of adding `--reload` to the direct Uvicorn command,
so reload watches only the application source directory.

Open [http://127.0.0.1:8000](http://127.0.0.1:8000). To use another port:

```bash
python run.py --port 8001
```

For development reload, use the safe launcher:

```bash
python run.py --reload
```

Do not use unrestricted `uvicorn app.main:app --reload`. The agents write Python files
under `generated/`; broad reload watching can restart Uvicorn during a workflow and
erase the intentionally in-memory workflow state. `run.py --reload` watches only
`app/`.

Verify the server before starting a workflow:

```powershell
# Windows PowerShell
Invoke-RestMethod http://127.0.0.1:8000/health
Invoke-RestMethod http://127.0.0.1:8000/api/system
```

```bash
# macOS or Linux
curl http://127.0.0.1:8000/health
curl http://127.0.0.1:8000/api/system
```

The health response should be `{"status":"ok"}`. The system endpoint shows the
selected provider, model, and whether its API key is configured; it never returns the
secret value.

## Run with Docker

Docker is optional for local development. It provides a reproducible, non-root demo
container, but it is not a substitute for isolating each generated-code execution.

```bash
docker build -t agentic-demo .
docker run --rm -p 8000:8000 --env-file .env agentic-demo
```

Open [http://127.0.0.1:8000](http://127.0.0.1:8000). Never bake `.env` or API keys into
the image; `.dockerignore` excludes local secrets and runtime output from the build
context.

## Run a Workflow

1. Open the web UI and select Greenfield, Brownfield, or Ambiguous.
2. Enter or edit the requirement and choose **Run Analysis**.
3. Review requirement, architecture, risk, and task-plan output.
4. Rejecting the plan records the decision and reruns requirement analysis, architecture,
   risk analysis, and planning. The workflow returns to human approval with refreshed
   review output; this cycle can be repeated until the plan is approved.
5. Approve the plan to start AI implementation and independent AI test generation.
6. Inspect pytest evidence, validation results, generated files, and the formatted
   Engineering Review Document.

The **Workflow Progress & Activity** heading includes the selected scenario name, such
as **Workflow Progress & Activity for Greenfield**.

Generated application files are written to `generated/url_shortener/`; engineering
reports are written to `generated/reports/`. These runtime outputs are ignored by Git.

Every workflow attempts AI implementation. A controlled fallback can still appear when
the provider times out, returns invalid structured output, or generated code fails the
validation tests. The fallback reason is displayed in the Implementation Agent output.

## Troubleshooting

### `ModuleNotFoundError`

Activate the same virtual environment used during installation, then reinstall all
project dependencies:

```bash
python -m pip install -r requirements.txt
python -c "import fastapi, httpx, openai; print('dependencies available')"
```

### API key is reported as not configured

- Confirm `.env` is in the repository root next to `run.py`.
- Confirm `LLM_MODE` matches the provider key you populated.
- Restart the application after changing `.env`.
- Check for an older terminal environment variable overriding `.env`.
- Never paste real keys into `.env.example`, README files, source code, screenshots, or
  logs.

### HTTP 401 or 403

The key is invalid, expired, restricted, or not authorized for the selected provider or
model. Create or rotate the key in the provider console and restart the application.

### HTTP 429 / rate limit

Wait for the provider's reset interval, reduce request frequency, use a project with
available quota, or review billing and usage-tier limits. Creating another key in the
same organization or project normally does not create a new quota bucket.

### Ollama is unavailable or the model is missing

```bash
ollama --version
ollama list
ollama pull qwen2.5-coder:7b-instruct
```

Confirm Ollama is serving `http://localhost:11434`, then restart this application.

### Workflow state was lost after a restart

Start the server with `python run.py` or `python run.py --reload`. Active workflow state
is in memory and cannot be recovered after an actual process restart; start a new
workflow.

### Implementation used controlled fallback

Read the **Automatic fallback** reason in the UI. Typical causes are provider errors,
timeouts, invalid JSON-schema output, unexpected generated filenames, syntax errors,
or generated tests that fail. Correct the provider/model configuration and start a new
workflow; an already completed fallback run is not regenerated automatically.

## Tests

Run repository tests in mock mode so testing never consumes API quota:

```powershell
# Windows PowerShell
$env:LLM_MODE="mock"
python -m pytest -q
Remove-Item Env:LLM_MODE
```

```bash
# macOS or Linux
LLM_MODE=mock python -m pytest -q
```

After completing a workflow, run its generated application test directly with:

```bash
python -m pytest generated/url_shortener/test_url_shortener.py -q
```

Development quality checks are defined in `pyproject.toml` and run automatically in
GitHub Actions on pushes and pull requests:

```bash
python -m pip install -r requirements-dev.txt
python -m ruff format --check .
python -m ruff check .
```

See `CONTRIBUTING.md` for contribution standards and `SECURITY.md` for vulnerability
reporting and production security boundaries. Dependabot monitors Python and GitHub
Actions dependencies.

## Demo Scenarios

- **Greenfield** — designs and implements a scalable URL-shortener prototype from a
  complete requirement.
- **Brownfield** — inspects only the known mock legacy repository and reports impacted
  files before continuing through the normal workflow.
- **Ambiguous** — highlights missing latency, traffic, analytics, and retention details
  while recording explicit prototype assumptions.

The UI also offers a controlled test-failure option that demonstrates one deterministic
repair and retry.

## Demo Walkthrough

A concise 3–5 minute interview flow:

1. **0:00–0:45 — Frame the system.** Explain the workflow diagram, structured agent
   outputs, mock-mode reliability, and the human approval boundary.
2. **0:45–1:45 — Run analysis.** Start the Greenfield scenario and walk through the
   requirement, architecture, risk, and dependency-aware task-plan cards.
3. **1:45–2:30 — Approve execution.** Approve the plan and show deterministic code
   generation, real pytest execution, validation checks, and completed status.
4. **2:30–3:30 — Show controlled recovery.** Start another workflow with simulated
   failure enabled; approve it and point out the failed test, one repair attempt, retry,
   and successful validation in the activity log.
5. **3:30–5:00 — Close with evidence.** Open the Engineering Report, briefly switch to
   Brownfield or Ambiguous analysis, and explain prototype-versus-production tradeoffs.

## Design Decisions

- **Modular monolith:** keeps agent, workflow, API, and UI boundaries visible without
  distributed-system overhead.
- **SQLite for the prototype:** provides real persistence in the generated application
  with no external database setup.
- **Structured Pydantic agent output:** makes contracts explicit and catches malformed
  provider responses before they enter workflow state.
- **Independent AI implementation and test generation:** the Implementation Agent
  generates three allowlisted application files. The Test Agent separately inspects
  the task plan and generated source, authors `test_url_shortener.py` through its own
  Pydantic contract, runs real pytest, and reviews the output. Pytest retains authority
  over pass/fail, and controlled application and test templates remain fallbacks.
- **Controlled human approval:** implementation cannot start until the plan is approved.
- **Validation separate from generation:** final checks independently verify analysis,
  approval, artifacts, tests, and expected files.
- **Maximum one repair attempt:** demonstrates recovery without an unbounded autonomous
  loop.

## Prototype vs Production

| Area | Implemented prototype | Production change |
| --- | --- | --- |
| Workflow state | In-memory dictionary | Durable workflow state and resumable execution |
| Persistence | SQLite in generated demo | Managed PostgreSQL and migrations |
| LLM | Gemini reasoning by default; optional mock, Ollama, OpenAI, or Claude | Governed model gateway, evaluation, and fallback policy |
| Code generation | AI-first provider generation with allowlisted files and controlled fallback | Sandboxed, policy-controlled generation and execution |
| Security | Host validation, security headers, secret-safe configuration; no user authentication | Authentication, RBAC, managed secrets, rate limiting, and isolated execution |
| Scale | Single-process, single-region | Horizontal scaling, caching, and multi-region design |
| Delivery | Local pytest execution | Isolated CI/CD pipelines and artifact promotion |
| Integration | Local mock repository | Git provider integration with reviewed pull requests |
| Operations | Local logs and activity history | Metrics, traces, alerting, audit retention, and SLOs |

## Future Production Evolution

- Durable orchestration for retries, resumability, and long-running workflows
- PostgreSQL for workflow and application persistence
- Redis for caching, coordination, and rate limiting
- Sandboxed code execution with resource and network controls
- Git integration for branches, commits, pull requests, and review feedback
- CI/CD pipelines for isolated tests, security checks, and deployments
- Authentication and RBAC
- Tamper-resistant audit logging
- Observability through structured logs, metrics, traces, and alerting
