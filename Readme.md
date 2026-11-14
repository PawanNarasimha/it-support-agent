# IT Support Agent — Google ADK

An evolving, production-oriented IT support assistant built with **Google Agent Development Kit (ADK)**, **Groq-hosted GPT-OSS**, **FastAPI**, and **PostgreSQL**. The project explores agent orchestration, tool use, MCP, session persistence, structured responses, guardrails, evaluation, observability, and container deployment.

> **Project status (14 November 2026):** CLI and FastAPI are working; the API and PostgreSQL run locally with Docker Compose; PostgreSQL-backed ADK sessions survive restarts. **Not yet deployed to the cloud or production-hardened.**
>
> **Scope note:** This README documents the project and commands discussed and tested so far. Review configuration and filenames against your local checkout before copying example snippets: the repository itself was not attached for a file-by-file audit.

## Quick reference: what to run

Run commands from the repository root, `multi_tool_agent/`, using **PowerShell**.

| Goal | Command | Notes |
|---|---|---|
| Check Docker services | `docker compose ps` | `db` should be healthy; `api` should be running |
| Start local containers | `docker compose up -d` | Reuses the existing images and database volume |
| Build after code/dependency changes | `docker compose up -d --build` | Rebuilds the FastAPI image |
| Open containerized API | <http://127.0.0.1:8001/docs> | Host port `8001` → container port `8000` |
| View API logs | `docker compose logs api --tail 50` | Add `-f` to follow live logs |
| Restart API without restarting DB | `docker compose restart api` | PostgreSQL data remains in its volume |
| Run the Windows CLI | `python cli.py` | Requires PostgreSQL reachable on host port `5433` |
| Run API directly in Windows | `python -m uvicorn api:app --reload` | Defaults to host port `8000`; avoid port conflicts |
| Run custom ticket evaluation | `python -m evals.run_ticket_eval` | Calls real models; consumes tokens |
| Run native ADK evaluation | `python -m evals.run_adk_eval` | Calls agent and configured judge models |
| View database tables | `docker compose exec db psql -U itsupport -d itsupport -c "\dt"` | Adjust user/database if your `.env` differs |

**Do not run `docker compose down -v` casually:** `-v` removes Compose-managed volumes, including your PostgreSQL data volume.

## 1. Architecture

```text
                        +--------------------------+
                        |  CLI (cli.py)             |
                        |  or FastAPI (api.py)      |
                        +------------+-------------+
                                     |
                                     v
                        +--------------------------+
                        | chat_service.py           |
                        | Run agent, stream events  |
                        | Capture tools + response  |
                        +------------+-------------+
                                     |
                                     v
                        +--------------------------+
                        | support_agent.py          |
                        | ADK Runner + chosen       |
                        | workflow + session svc    |
                        +-----+---------------+----+
                              |               |
                    +---------v----+    +-----v----------------+
                    | workflows/   |    | DatabaseSessionService|
                    | agents/tools |    +-----+----------------+
                    +---------+----+          |
                              |               v
                      Groq / MCP /        PostgreSQL
                      ticket / KB         (Docker volume)

Cross-cutting: schemas.py, guardrails.py, logging, traces, evals/
```

**Responsibility of each major file**

| File or directory | Purpose |
|---|---|
| `cli.py` | Starts a terminal conversation and prints the final answer |
| `api.py` | FastAPI `/chat` endpoint and request/response models |
| `chat_service.py` | Creates user message, calls `runner.run_async()`, processes streamed events, returns answer and structured ticket data |
| `support_agent.py` | Ticket and knowledge-base tools, workflow selection, Runner, logger, session initialization |
| `schemas.py` | Pydantic `TicketResult` and `ChatResponse` contracts |
| `guardrails.py` | Before-tool checks (e.g., ticket-ID format) |
| `workflows/coordinator.py` | Parent `IT_support` delegates ticket work to `TicketSpecialist` |
| `workflows/sequential.py` | Intake → resolution |
| `workflows/parallel.py` | Ticket and knowledge investigators → synthesizer |
| `workflows/generator_reviewer.py` | Generate draft → reviewer examines it |
| `workflows/mcp_knowledge.py` | ADK agent connected to MCP toolset |
| `mcp_servers/knowledge_server.py` | Separate MCP server exposing knowledge articles |
| `mcp_probe.py` | Standalone MCP discovery and tool-call diagnostic |
| `knowledge_base/` | Local sample Markdown knowledge articles (`KB-001`, etc.) |
| `evals/ticket_cases.json` | Golden dataset for ticket evaluations |
| `evals/run_ticket_eval.py` | Custom deterministic evaluation |
| `evals/agent.py`, `evals/run_adk_eval.py` | Native ADK evaluation entry point and configuration |
| `Dockerfile`, `compose.yaml`, `.dockerignore` | Local container build and orchestration |
| `.env` | Local configuration and credentials — **never commit** |

### A request's execution flow

1. CLI or FastAPI receives the request with `user_id` and `session_id`.
2. `chat_service.py` builds a `google.genai.types.Content` message and invokes `Runner.run_async(...)`.
3. The Runner loads the ADK session from PostgreSQL and executes the configured workflow.
4. Agents call models and tools. ADK streams events; `chat_service.py` inspects tool calls/results, usage and final response.
5. For ticket lookups, `get_ticket_status` produces a Pydantic-validated dictionary. The service captures the tool result separately from the LLM's prose.
6. FastAPI returns `ChatResponse(answer=..., ticket=..., error=...)`. The CLI keeps its simple string-answer interface.
7. ADK persists conversation events and session-state changes through `DatabaseSessionService`.

## 2. Prerequisites and environment

- Windows + PowerShell and a Python Conda environment (the project has been run in an environment named `agents`).
- Python, `google-adk`, LiteLLM, FastAPI, Uvicorn, `asyncpg`, Pydantic and other dependencies from the repository's **working** `requirements.txt`.
- Docker Desktop running with Linux containers; use `docker info` to check the engine.
- Groq API key for the configured GPT-OSS agent. A Google API key is also required when running the configured **Gemini judge** evaluations.

Previously used dependency versions include **Google ADK 2.11.0**, **LiteLLM 1.106.4**, and an MCP Python SDK 2.x setup. Use your checked-in, tested dependency list rather than replacing it blindly. The working Dockerfile used `python:3.11-slim`; align local and container Python versions when formalizing the build.

### Local `.env` example

```dotenv
# Choose ONE workflow; default to coordinator for normal work.
SUPPORT_WORKFLOW=coordinator

# Model provider / evaluations (replace; do not commit keys)
GROQ_API_KEY=YOUR_GROQ_API_KEY
GOOGLE_API_KEY=YOUR_GOOGLE_API_KEY

# PostgreSQL container initialization
POSTGRES_USER=itsupport
POSTGRES_PASSWORD=YOUR_LOCAL_DATABASE_PASSWORD
POSTGRES_DB=itsupport

# Used when running Python directly on Windows (outside Docker)
DATABASE_URL=postgresql+asyncpg://itsupport:YOUR_LOCAL_DATABASE_PASSWORD@127.0.0.1:5433/itsupport
```

**Important:** In `compose.yaml`, the `api` service overrides `DATABASE_URL` with a URL pointing to `db:5432`, because containers use Docker's internal network. The host/Windows process uses `127.0.0.1:5433`. Passwords with URL-special characters need appropriate URL encoding or safer URL-construction/secret handling.

PowerShell environment variables can override `.env`. If changing a workflow in `.env` appears ineffective:

```powershell
Remove-Item Env:SUPPORT_WORKFLOW -ErrorAction SilentlyContinue
```

## 3. Running locally

### Option A — FastAPI and PostgreSQL both in Docker (recommended local integration test)

The project uses two Compose services:

```text
Windows browser → 127.0.0.1:8001 → api container:8000
api container → db:5432 → PostgreSQL container
Windows pgAdmin / CLI → 127.0.0.1:5433 → PostgreSQL container:5432
```

The **rightmost** port in a Compose mapping is the port inside the container; the preceding port is the port exposed on your computer. Neither is a container ID.

```powershell
docker compose config --quiet       # Validate compose.yaml
docker compose up -d --build        # Build API and start API + DB
docker compose ps                  # See statuses
```

Open <http://127.0.0.1:8001/docs> and test `POST /chat`. Example request:

```json
{
  "message": "What is the status of INC-1001?",
  "user_id": "YOUR_USER_ID",
  "session_id": "terminal_01"
}
```

Example response shape (prose may vary):

```json
{
  "answer": "Ticket INC-1001 is Resolved.",
  "ticket": {
    "ticket_id": "INC-1001",
    "status": "Resolved",
    "resolution": "Reset user password via Active Directory."
  },
  "error": null
}
```

For a **new** `(user_id, session_id)`, ensure your API path initializes the session (using `setup_session`) before calling the Runner. A session that already exists in PostgreSQL can be reused. The original API examples were primarily exercised with an existing session.

### Option B — Run CLI directly in Windows

```powershell
docker compose up -d db       # Make sure PostgreSQL is available
python cli.py
```

The direct Python process uses the `.env` `DATABASE_URL` with **127.0.0.1:5433**, not `db:5432`.

To run FastAPI directly rather than the `api` container:

```powershell
python -m uvicorn api:app --reload
```

By default this uses <http://127.0.0.1:8000/docs>. Stop a conflicting local Uvicorn process or choose another host port if necessary.

### Choosing an agent workflow

Set `SUPPORT_WORKFLOW` in `.env` to the desired workflow and restart the process or container:

| Value | Pattern |
|---|---|
| `coordinator` | Parent delegates to ticket specialist |
| `sequential` | Intake followed by resolver |
| `parallel` | Parallel investigations followed by synthesis |
| `generator_reviewer` | Draft generation followed by review |
| `mcp` | Knowledge retrieval via an MCP tool server |
| `structured` | Optional earlier formatter-only experiment, if still retained in the registry |

For quick switching in PowerShell (direct Python):

```powershell
$env:SUPPORT_WORKFLOW = "coordinator"
python cli.py
```

The older ADK `SequentialAgent` and `ParallelAgent` workflow classes used in the experiments have been flagged as deprecated in the installed ADK version. They demonstrate the patterns; review modern graph workflows before expanding them for production.

## 4. Persistent sessions: PostgreSQL + ADK

The application now uses something equivalent to:

```python
from google.adk.sessions import DatabaseSessionService

session_service = DatabaseSessionService(db_url=os.environ["DATABASE_URL"])
```

`setup_session()` **checks for an existing session** and creates one only when missing. This matters because sessions survive Python/container restarts.

ADK manages these PostgreSQL tables (observed in pgAdmin):

| Table | What it stores |
|---|---|
| `sessions` | Conversation identity, timestamps and session-scoped state |
| `events` | Message, model and tool execution history / state-change events |
| `app_states` | Application-scoped state |
| `user_states` | User-scoped state |
| `adk_internal_metadata` | ADK internal schema metadata |

ADK's database session implementation defines its schema using SQLAlchemy and initializes its tables as database operations begin. You do **not** manually create its internal tables. Application/business tables, if introduced later, should be managed separately.

### State vs history

Your ticket tool writes:

```python
tool_context.state["last_ticket_id"] = ticket_id
```

ADK tracks and persists this change, which can appear in `sessions.state` as:

```json
{"last_ticket_id": "INC-1001"}
```

This is **explicit session state**, not an automatic snapshot of all Python variables. The `events` table holds the broader conversation/event history. Normal keys are session-scoped; `user:` and `app:` prefixes support broader state scopes.

The ticket specialist's instruction can expose the saved state to the model:

```python
"Previously checked ticket: {last_ticket_id?}. "
"When the user says 'that ticket', use this ID if available. "
"Call get_ticket_status to retrieve its current status."
```

The optional `?` prevents a missing-state-key failure. The behavior depends on both the **stored value** and the **agent instruction**; saved state does not guarantee the model will infer every reference correctly.

### Persistence verification already performed

1. Ask about `INC-1001` from CLI.
2. Exit the Python process completely.
3. Relaunch with the same `app_name`, `user_id`, `session_id` and database.
4. Ask about “that ticket.” After adding the state-aware specialist instruction, the agent retrieved `INC-1001` again.
5. Inspect `sessions.state` in pgAdmin: it contained `{"last_ticket_id":"INC-1001"}`.

This confirms **session persistence**, not a complete long-term memory system across unrelated sessions. The PostgreSQL **named volume** preserves data when the container is restarted/recreated; avoid removing it.

## 5. Tools, schemas, guardrails and errors

Ticket records in the sample mock database:

| ID | Expected status | Example resolution |
|---|---|---|
| `INC-1001` | `Resolved` | Reset password via Active Directory |
| `INC-1002` | `In Progress` | Awaiting hardware replacement |
| `INC-9999` | `Not Found` | No matching record |

`TicketResult` validates that `ticket_id`, `status` and `resolution` match the schema. The allowed statuses include `Resolved`, `In Progress`, `Not Found`. Pydantic validation occurs **inside the real `get_ticket_status` tool**, before it returns a dictionary.

`ChatResponse` represents a FastAPI result with an `answer`, optional `ticket`, and optional `error`. The service reads the actual ADK `get_function_responses()` tool payload instead of asking the model to recreate the database fields.

| Situation | Expected behavior |
|---|---|
| Valid ticket | Validated ticket data; HTTP 200 |
| Ticket not in database | Structured `Not Found`; conversational `/chat` may return HTTP 200 |
| Invalid ticket-ID format | `before_tool_callback` can block; API maps `INVALID_TICKET_ID` to HTTP 400 |
| Existing record with invalid stored status | Tool returns `INVALID_TICKET_DATA`; API maps to a controlled HTTP 500 |
| Database/service failure | Treat as a service error; do not disguise as `Not Found` |

The ticket-ID regex guardrail belongs on **`TicketSpecialist`**, because that is the agent that actually calls `get_ticket_status`; attaching it only to the Coordinator parent does not automatically protect the child's tools.

**Limitation:** A syntactically valid tool argument isn't necessarily the ID the user typed. For example, an LLM could change `INC-003` into `INC-1003`; regex alone wouldn't detect that mismatch. Input grounding is a future improvement.

## 6. MCP experiment

The project includes a separate Python **MCP server** that exposes `get_knowledge_article(article_id)` against Markdown knowledge articles, and a `mcp` workflow that connects through ADK `McpToolset` using **stdio**.

Key ideas:

- `list_tools()` / `tools/list` discovers tool names, descriptions and input schemas.
- `call_tool()` / `tools/call` executes a selected tool and returns its output.
- ADK's `McpToolset` handles discovery and invocation for the agent.
- Stdio means a local subprocess exchanging protocol messages over standard streams; no HTTP port is needed.
- `mcp_probe.py` tests MCP independently of ADK and the LLM.

```powershell
python mcp_probe.py
```

Advanced MCP features (remote transport, authorization, resources/prompts and full lifecycle operations) were intentionally deferred.

## 7. Evaluation: what was built and how to run it

**Evaluations run the real agent and can consume paid provider tokens.** They measure the behavior; they do not change or improve the agent automatically.

### Custom evaluator

```powershell
python -m evals.run_ticket_eval
```

Reads `evals/ticket_cases.json`, creates a fresh session per case, and checks: (1) the correct ticket tool/argument was used; and (2) the returned structured status matches expectations. Tests include `INC-1001`, `INC-1002` and a missing ticket (`INC-9999`).

### ADK-native evaluator

```powershell
$env:SUPPORT_WORKFLOW = "coordinator"
python -m evals.run_adk_eval
```

The native experiment currently focuses on `INC-1002`; it defines an `EvalCase` within an `EvalSet` and uses an `EvalConfig` to score:

| Metric | What it checks |
|---|---|
| `tool_trajectory_avg_score` | Expected `transfer_to_agent` → `get_ticket_status` calls and arguments |
| `response_match_score` | ROUGE-1 word overlap with a reference answer |
| `final_response_match_v2` | An LLM judge's semantic comparison |
| `rubric_based_final_response_quality_v1` | Judge-based rubric checks (verified status, no unsupported claims) |
| Informational metrics | Tool calls, model calls, token usage, invocation duration |

The model serving the **agent** is Groq GPT-OSS; the configured **judge** used Gemini. Judge costs/usage may not be included in the agent-call token count.

For shorter PowerShell output:

```powershell
python -m evals.run_adk_eval 2>&1 | Select-String "Summary:"
```

If that prints nothing, show the actual error rather than assuming failure or success:

```powershell
python -m evals.run_adk_eval 2>&1 | Select-Object -Last 35
```

**Results observed on 10 November 2026, for one native case:** trajectory `1.0`, semantic match `1.0`, rubric quality `1.0`, ROUGE match approximately `0.783` — all passed. This proves the evaluation pipeline works; it is **not** enough to claim production-level accuracy.

## 8. Logs and traces

- `chat_service.py` logs request metrics, model tokens, tool calls/results and completed agent responses.
- ADK Web can display a trace broken into spans for agent operations, model calls, delegation and tools.
- A previously inspected invocation had total latency **13.90s**; the first model call occupied roughly **10.31s**, whereas `get_ticket_status` took about **3ms**. Spans are nested; don't sum parent and child times.

For local ADK Web, choose a free port (for example `8002`, since the containerized API uses `8001`):

```powershell
adk web . --port 8002
```

In the Web UI, select an importable agent (the evaluation `evals/agent.py` exposes `root_agent`), run a request and inspect its **Trace** tab. A trace explains *where* time was spent; evaluation answers *whether* expected behavior occurred.

## 9. Docker commands explained

Docker **images** package application code, runtime and dependencies. Docker **containers** are running instances of images. **Compose** describes and runs the local set of related containers. Docker Desktop uses your Windows machine's resources; it is **not** cloud hosting.

| Command | Meaning |
|---|---|
| `docker info` | Check whether Docker Engine is available |
| `docker compose config --quiet` | Validate Compose structure and interpolation |
| `docker compose up -d` | Create/start services in the background |
| `docker compose up -d --build` | Rebuild the app image, then start services |
| `docker compose ps` | Show running services, ports and health |
| `docker compose logs api --tail 50` | Inspect recent API output |
| `docker compose logs db --tail 50` | Inspect PostgreSQL startup/errors |
| `docker compose restart api` | Restart only the API container |
| `docker compose down` | Stop/remove containers and network; **retain** named volume |
| `docker compose down -v` | Also remove named volumes — **deletes local DB data** |

### Common problems already encountered

- **`dockerDesktopLinuxEngine` pipe missing:** Docker Desktop/Engine wasn't running. Start it and check `docker info`.
- **Host port `5432` unavailable:** Another PostgreSQL project occupied/reserved it. Our host binding is `127.0.0.1:5433:5432`.
- **Host port `8000` already allocated:** Another application occupied it. Our API mapping is `127.0.0.1:8001:8000`.
- **Compose says `volumes.api additional properties ... not allowed`:** The `api` service was wrongly indented under top-level `volumes:`. Both `db` and `api` must be under `services:`.
- **CLI fails to connect to DB:** Direct Windows Python needs `127.0.0.1:5433`. Docker API needs `db:5432`.
- **Wrong model/workflow selected:** Check `SUPPORT_WORKFLOW` and whether a PowerShell environment override is active.
- **Circular import `guardrails` ↔ `support_agent`:** Don't import `logger` from `support_agent` into `guardrails.py`; retrieve it independently with `logging.getLogger("it_support")`.
- **`ModuleNotFoundError` for `evals` or `support_agent`:** Run module commands from repository root: `python -m evals.run_ticket_eval`.
- **`ValidationError` for status `bad`:** Pydantic correctly rejected corrupt mock data. Restore the normal status when testing other functionality.
- **Warning about ADK context caching:** An optimization warning, not the cause of the observed ticket test failures.

## 10. Git, secrets and data safety

Commit source code and reproducible configuration. **Do not commit** local DB files, `.env`, API keys or PostgreSQL runtime data.

Suggested `.gitignore` additions:

```gitignore
.env
*.db
*.db-shm
*.db-wal
__pycache__/
*.pyc
.venv/
.adk/
```

The database exists in Docker's **named volume**, separate from the Git repository. If an old SQLite `support_sessions.db` is already tracked:

```powershell
git rm --cached support_sessions.db
git status
git add .
git commit -m "Add PostgreSQL-backed sessions and containerized API"
```

Before committing, review `git status` and `git diff --cached` for accidentally staged credentials. Consider a sanitized `.env.example` with variable names but no real values.

## 11. Deployment plan — **not yet implemented**

**Local now:** Docker Compose runs FastAPI and PostgreSQL on your laptop.

**Proposed Google Cloud deployment:** CI/CD builds a versioned container image → Artifact Registry stores it → **Cloud Run** runs FastAPI → **Cloud SQL for PostgreSQL** stores sessions → Secret Manager and service identities manage credentials/access.

The same FastAPI application can run locally and in Cloud Run; the database URL and runtime configuration change by environment. `compose.yaml` is for local orchestration and is **not deployed to Cloud Run**.

Before exposing `/chat` publicly, address:

- Authentication/authorization; user IDs supplied in request bodies are not trustworthy identities by themselves.
- Database connection and secret management, least-privilege access, and cloud networking.
- Session creation/lifecycle for new API users, input grounding and error handling.
- Health/readiness checks, retries/timeouts, provider rate limits and observability.
- CI/CD, automated tests, dependency lock/reproducible builds, database backup/recovery, and cost controls.
- Non-root image user and image/security scanning.

**Next milestone:** Prepare the application for secure Cloud Run + Cloud SQL deployment. No cloud infrastructure has been provisioned through this README.

---

## A few concepts to remember

- **Session vs state vs long-term memory:** A session is a conversation; state contains explicitly saved key-value data for that session; long-term memory across conversations is a separate capability.
- **Tool result vs LLM answer:** The tool returns verified application data; the model generates prose. Preserve tool data directly in APIs rather than trying to parse the prose back into facts.
- **Guardrails vs evaluation:** Guardrails enforce checks during execution; evaluation measures behavior after/around execution.
- **Logs vs metrics vs traces:** Logs say what happened; metrics summarize quantities; traces connect nested operations within a request.
- **Docker vs Cloud Run:** Docker builds and locally runs container images; Cloud Run is a managed place to run deployed containers.
- **Framework tables vs business tables:** ADK manages its internal session schema; future business entities should have separately designed application tables.

*Treat this file as a living operational reference: update it whenever a command, environment variable, port, workflow or deployment behavior changes.*
