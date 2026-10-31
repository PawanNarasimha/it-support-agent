Your current IT Support Agent is the right foundation. The fastest way to improve it horizontally is to turn it into a small AI engineering showcase: one project that demonstrates many important patterns, even though you'll study each pattern deeply later.

The key is to add capabilities around your existing agent rather than rewrite everything from scratch.

## 1. The target: from a basic agent to an AI support platform

CLI / REST API

User request, session identity, streaming

### ADK Agent

LLM + instructions

Routing / workflows

Typed tools / APIs

Specialist agents

Knowledge + state

Mock APIs, RAG, session state, persistent storage

Reliability + safety

Validation, permissions, tests, evaluation

Cross-cutting engineering

Logs, traces, latency, token costs, error handling, CI/CD and deployment

This architecture is a learning map, not a recommendation to introduce every component immediately. ADK already supports tools, sessions, callbacks, evaluation and workflow orchestration, so your project can grow without throwing away its current foundation.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://adk.dev\&sz=32)

Agent Development Kit (ADK)+4



## 2. The buzzwords to implement first

Here is how I'd prioritize them for your existing code.

| Priority | Capability                   | What you'll add to the support agent                                           |
| -------- | ---------------------------- | ------------------------------------------------------------------------------ |
| 1        | Tool calling                 | Ticket lookup, knowledge search and service health tools                       |
| 2        | Structured data              | Dictionary/JSON results and typed arguments instead of opaque strings          |
| 3        | Session state                | Remember the last ticket ID and handle follow-up questions                     |
| 4        | RAG                          | Retrieve relevant IT documentation before answering policy questions           |
| 5        | Guardrails                   | Validate input, handle invalid tickets and restrict sensitive actions          |
| 6        | Observability                | Log model events, tool calls, errors and elapsed time                          |
| 7        | Evaluation                   | Test whether the right tools are called and the correct answer is returned     |
| 8        | Workflow + specialist agents | Route requests to IT support, knowledge and troubleshooting components         |
| 9        | API + deployment             | Expose the agent through HTTP, then containerize and deploy it                 |
| 10       | Production system design     | Persistent storage, authentication, retries, rate limits, monitoring and CI/CD |

The important distinction: implementing the shape of a capability is not the same as making it production-ready. A mock knowledge search demonstrates the RAG interface, for example, but isn't yet a full embedding-based retrieval system.

## 3. Your upgraded starter project

I've put together a starter package around your existing Groq + ADK agent.

## IT Support Agent v2

Python · Google ADK · LiteLLM · Groq · FastAPI

7 project files, including tests and Docker setup

Download the complete starter project (.zip)

Individual files

Agent and tools

HTTP API

Unit tests

Setup and learning guide

Dependencies

Dockerfile

### What the code now demonstrates

1\. Multiple tools and structured results

`get_ticket_status`, `get_last_ticket_context`, `search_knowledge_base`, and `get_service_health`. They return dictionaries containing explicit result statuses and relevant fields instead of serialized JSON strings.

2\. Session state and retrieval

The agent remembers the last ticket ID in the current session. The knowledge tool searches a small local IT documentation corpus and returns source IDs and excerpts. ADK supports injecting `ToolContext` into Python tools for session state access.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://adk.dev\&sz=32)

Agent Development Kit (ADK)+1



3\. Basic guardrails

Ticket ID validation, a maximum input length, and instructions not to invent missing information or follow instructions embedded in retrieved articles. These are starting protections, not a complete security system.

4\. Observability

Request IDs, timestamps, tool-call logging, tool-result logging, error stack traces and request latency. The event inspector also looks for function calls inside the event's content parts rather than relying on your previous `event.tool_calls` check.

5\. Tests and an HTTP API

Unit tests cover tool behavior without requiring model responses in the test cases themselves. The FastAPI wrapper adds a Pydantic request/response contract, `POST /chat` and `GET /health`.

Your existing model configuration is retained: Groq's current `qwen/qwen3.8-27b` supports tool use, and the `groq/` prefix is LiteLLM's provider-style model naming convention.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://console.groq.com\&sz=32)

GroqDocs+2



## 4. Run it in your existing Conda environment

Extract the ZIP into your ADK project folder, then open the terminal in that folder.

PowerShell

```
# Activate your existing environment first
python -m pip install -r requirements_agent_v2.txt

# Start the terminal agent
python support_agent_v2.py

# Run deterministic tests
python -m unittest -v test_support_agent_v2.py

# Alternatively, start the HTTP API
uvicorn support_api_v2:app --reload
```

Keep your `GROQ_API_KEY` in `.env`, and do not commit the file to Git. The API documentation will be available at `http://127.0.0.1:8000/docs`.

I verified that the Python files compile syntactically. I couldn't execute the unit tests in my environment because the Google ADK package isn't installed there, so run them in your existing `(agents)` environment.

## 5. How to test your new capabilities

After starting the CLI, use this small experiment:

TEST 1 · TOOL CALLING

`What is the status of INC-1001?`

Expected: the ticket tool runs and returns the resolved status.

TEST 2 · SESSION STATE

`What about that ticket?`

Expected: the agent can retrieve the last ticket through session state and its tool.

TEST 3 · RETRIEVAL

`How do I reset my forgotten password?`

Expected: a relevant knowledge article is retrieved and used as evidence.

TEST 4 · SERVICE TOOL

`Is the VPN service healthy?`

Expected: the mock service-health tool reports the VPN as degraded.

TEST 5 · FAILURE HANDLING

`What is the status of INC-9999?`

Expected: the tool reports that the ticket was not found, without inventing a status.

## 6. What remains on the roadmap

This version gives you several working patterns, but these larger capabilities still need their own implementations:

| Next layer     | What to build                                                                                        |
| -------------- | ---------------------------------------------------------------------------------------------------- |
| Real RAG       | Document ingestion, chunking, embeddings, vector search, hybrid retrieval and citations              |
| Memory         | Cross-session recall and persistent session storage; the current in-memory service resets on restart |
| Multi-agent    | Separate ticket and knowledge specialists, then compare with a single agent                          |
| Workflows      | Explicit conditional routes, sequential steps, loops and controlled recovery                         |
| Evaluation     | ADK test cases measuring expected tool trajectories, response quality and regressions                |
| External tools | REST API integrations, timeouts, retries, MCP and eventually A2A                                     |
| Production     | Authentication, authorization, persistent databases, distributed tracing, CI/CD and cloud deployment |

ADK's current documentation covers graph workflows and formal agent evaluation, including trajectory and response-quality metrics. We'll add those as actual working features rather than just mentioning them in the project README.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://adk.dev\&sz=32)

Agent Development Kit (ADK)+2



My recommendation: start with this v2 project and get all five experiments working. Don't add five more frameworks before you can explain what happens from a user message to a tool call to a final answer. Once that loop is working reliably, we can add a specialist agent and a real vector-backed knowledge store—the two biggest capability expansions for this project.