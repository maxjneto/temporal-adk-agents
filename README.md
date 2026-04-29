# Temporal ADK Agents

Production-ready patterns for building durable AI agent workflows with **Temporal.io** and the **Google ADK** (Agent Development Kit). Not a framework — a starter kit with working examples of agentic workflows, orchestration, conversational agents, and composable mixins.

## Overview

The project wraps Google ADK agents inside Temporal workflows using the official `temporalio[google-adk]` integration. Every LLM call and tool execution runs as a Temporal Activity — replay-safe, retryable, and observable. Agents compose optional features (guardrails, HITL, caching, logging) via Python mixins.

## Architecture

```
┌─────────────────────────────────────────────────────────────────────┐
│                         Temporal Server                             │
│                    (Cloud or local Docker)                          │
└──────────────────────────────┬──────────────────────────────────────┘
                               │ gRPC
┌──────────────────────────────▼──────────────────────────────────────┐
│                            Worker                                   │
│                                                                     │
│  ┌───────────────────────────────────────────────────────────────┐  │
│  │                     Workflow Layer                            │  │
│  │                                                               │  │
│  │  ┌─────────────────┐  ┌──────────────────────────────────┐    │  │
│  │  │ AgenticWorkflow │  │       Orchestrators               │   │  │
│  │  │     Base        │  │  Sequential │ Parallel │ Loop     │   │  │
│  │  └────────┬────────┘  └──────────────────────────────────┘    │  │
│  │           │                                                   │  │
│  │           │ inherits                                          │  │
│  │           ▼                                                   │  │
│  │  ┌─────────────────┐  ┌───────────────────────────────────┐   │  │
│  │  │ Conversational  │  │      Mixin Composition            │   │  │
│  │  │     Agent       │  │                                   │   │  │
│  │  └─────────────────┘  │  HumanInTheLoop  │  Caching       │   │  │
│  │                       │  InputGuardrails │  Logging      │    │  │
│  │                       │  OutputGuardrails│  ExpandedRes. │    │  │
│  │                       │  MCP            │  DynamicState  │    │  │
│  │                       └──────────────────────────────────┘    │  │
│  └───────────────────────────────────────────────────────────────┘  │
│                                                                     │
│  ┌───────────────────────────────────────────────────────────────┐  │
│  │                    Activity Layer                             │  │
│  │  ┌──────────────┐  ┌───────────────┐  ┌──────────────────┐    │  │
│  │  │  LLM Calls   │  │  Tool Calls   │  │  MCP Tool Calls  │    │  │
│  │  │ (ADK Plugin) │  │(activity_tool)│  │(TemporalMcpTool) │    │  │
│  │  └──────────────┘  └───────────────┘  └──────────────────┘    │  │
│  └───────────────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────────────┘
```

### How workflows work

Every agent runs inside a **Temporal Workflow** — a durable, replay-safe execution context. The base unit is `AgenticWorkflowBase`, which:

1. Creates a Google ADK `Agent` with a `TemporalModel` (LLM calls become Activities)
2. Collects callbacks from all composed mixins via the MRO
3. Runs the agent through `InMemoryRunner` and returns the final response

**Orchestrators** (`Sequential`, `Parallel`, `Loop`) don't run agents directly — they spawn **Child Workflows**, passing state between them:

```
Sequential:  Agent A ──result──▶ Agent B ──result──▶ Agent C
Parallel:    Agent A ─┐
             Agent B ─┼──▶ merge results
             Agent C ─┘
Loop:        Agent A ──▶ Agent A ──▶ … ──▶ (termination phrase detected)
```

### How mixins compose

Mixins are Python classes that plug into the workflow via **callback slots**:

```python
@workflow.defn
class MyAgent(
    HumanInTheLoopMixin,      # before_tool_callback → pause for approval
    InputGuardrailsMixin,     # before_model_callback → block bad input
    OutputGuardrailsMixin,    # after_model_callback → block bad output
    LoggingMixin,             # before_model + after_model + before_tool → log
    AgenticWorkflowBase,      # ← must be last (provides the run loop)
):
    pass
```

When multiple mixins use the same slot, they are **chained automatically**:
- **Before-callbacks** (before_model, before_tool): first non-`None` return short-circuits (e.g., guardrail blocks before HITL runs)
- **After-callbacks** (after_model): all run in MRO order (logging + caching both observe the response)

Each mixin declares an `_init_<name>()` hook for state setup and exposes `@workflow.query` endpoints for observability.

## Key Features

- **Single-shot agents** — `AgenticWorkflowBase` wraps an ADK Agent with durable execution, tools, and callbacks
- **Conversational agents** — `ConversationalAgent` supports multi-turn conversations via Temporal updates/queries with session history
- **Orchestration** — Sequential (A→B→C), Parallel (A‖B‖C), and Loop (A→A→A…) patterns via Child Workflows
- **Composable mixins** — add capabilities by mixing in only what you need:

| Mixin | What it does |
|---|---|
| `HumanInTheLoopMixin` | Pause for approval before tool execution (simple + advanced) |
| `InputGuardrailsMixin` | Block input content via terms/regex |
| `OutputGuardrailsMixin` | Block output content via terms/regex |
| `MCPMixin` | Discover and execute MCP server tools |
| `ExpandedResultsMixin` | Record full trace of all LLM/tool calls |
| `DynamicStateMixin` | Read/write state in callbacks, update externally via signals |
| `LoggingMixin` | Structured lifecycle logging |
| `CachingMixin` | Cache LLM/tool results to avoid redundant calls |

- **Callback chaining** — multiple mixins can share the same callback slot (before/after model/tool)
- **Standard queries** — every workflow exposes `get_status`, `get_agent_name`, `get_agent_config`, `get_state`
- **Docker-ready** — includes `docker-compose.yml` for the full Temporal stack

## Project Structure

```
├── src/temporal_adk/
│   ├── models.py                    # Pure dataclasses (no Temporal imports)
│   ├── worker.py                    # Temporal Worker entry point
│   ├── starter.py                   # Simple demo starter
│   ├── workflows/
│   │   ├── base.py                  # AgenticWorkflowBase + callback chaining
│   │   ├── conversational.py        # ConversationalAgent (long-running)
│   │   ├── full_featured.py         # FullFeaturedAgent (all mixins enabled)
│   │   ├── sequential.py            # SequentialOrchestrator
│   │   ├── parallel.py              # ParallelOrchestrator
│   │   ├── loop.py                  # LoopOrchestrator
│   │   └── mixins/
│   │       ├── _guardrail_utils.py  # Shared helpers (text extraction, ReDoS-safe regex)
│   │       ├── hitl.py              # Human-in-the-Loop approval signals
│   │       ├── input_guardrails.py  # Input content validation (before_model)
│   │       ├── output_guardrails.py # Output content validation (after_model)
│   │       ├── mcp.py              # MCP server tool discovery
│   │       ├── expanded_results.py  # Full execution trace recording
│   │       ├── dynamic_state.py     # Dynamic state management via signals
│   │       ├── logging_monitoring.py# Structured lifecycle logging
│   │       └── caching.py           # LLM/tool result caching
│   └── tools/
│       └── example_tools.py         # Example activity-backed tools
├── tests/
│   ├── conftest.py                  # Shared fixtures (configs, guardrails, HITL)
│   ├── unit/                        # Fast tests — no external services
│   │   ├── test_models.py           # Dataclass construction and defaults
│   │   ├── test_caching.py          # Cache key generation helpers
│   │   ├── test_callback_chaining.py# Short-circuit and run-all chaining
│   │   └── test_guardrail_utils.py  # Text extraction and blocked response
│   └── integration/                 # Requires Docker Temporal + API key
│       ├── conftest.py              # Client + Worker fixtures
│       ├── test_guardrails.py       # Input/output guardrail blocking
│       ├── test_hitl.py             # Approve/reject tool call flows
│       └── test_observability.py    # Logging, tracing, caching, queries
├── examples/
│   ├── single_shot.py               # Single agent execution
│   ├── conversational.py            # Multi-turn conversation
│   └── orchestration.py             # Sequential, parallel, loop demos
├── docs/
│   ├── ARCHITECTURE.md              # System architecture
│   ├── DESIGN.md                    # Design decisions
│   └── adr/decisions.md             # Architecture Decision Records
├── .github/workflows/ci.yml         # GitHub Actions (lint + test)
├── docker-compose.yml               # Temporal + PostgreSQL + UI
├── Dockerfile                       # Worker container image
├── Makefile                         # Common commands
├── CONTRIBUTING.md                  # Contribution guidelines
├── LICENSE                          # MIT License
└── pyproject.toml                   # Project config + tooling
```

## FullFeaturedAgent

`FullFeaturedAgent` is a batteries-included workflow that composes **all available mixins**. It's useful as a production starting point or for integration testing:

```python
@workflow.defn
class FullFeaturedAgent(
    HumanInTheLoopMixin,
    InputGuardrailsMixin,
    OutputGuardrailsMixin,
    LoggingMixin,
    ExpandedResultsMixin,
    CachingMixin,
    AgenticWorkflowBase,
):
    def _get_tools(self):
        return [weather_tool, search_web_tool, calculate_tool]
```

It supports all features simultaneously:
- **HITL** — pause before configured tools, approve/reject via signals
- **Guardrails** — block inputs with banned terms/regex, block outputs the same way
- **Logging** — structured `LogEntry` records for every lifecycle event
- **Tracing** — full `LLMCallRecord` + `ToolCallRecord` for every step
- **Caching** — skip redundant LLM/tool calls on identical inputs

All state is observable via `@workflow.query`: `get_logs`, `get_execution_trace`, `get_cache_stats`, `hitl_pending`, `hitl_history`, `input_guardrails_status`, `output_guardrails_status`.

## Testing

```bash
# Unit tests — fast, no external dependencies
make test

# Integration tests — requires Docker Temporal server + GOOGLE_API_KEY
make docker-up
make test-integration

# All tests
make test-all
```

**Unit tests** validate pure logic in isolation:
- Model dataclass construction and defaults
- Cache key determinism and collision resistance
- Callback chaining (short-circuit semantics, run-all semantics)
- Guardrail text extraction and regex safety

**Integration tests** run real workflows against a Temporal server with a live LLM:
- Input guardrails block messages with banned terms/patterns
- Output guardrails intercept LLM responses containing blocked content
- HITL flows pause execution, accept approval/rejection signals, record audit history
- Observability queries return logs, traces, and cache stats after execution

## Quick Example

```python
from temporal_adk import AgenticWorkflowBase, AgentConfig, AgentInput

# Compose a custom agent with mixins
@workflow.defn
class MyAgent(HumanInTheLoopMixin, InputGuardrailsMixin, LoggingMixin, AgenticWorkflowBase):
    def _get_tools(self):
        return [weather_tool, search_web_tool]

# Start it
result = await client.execute_workflow(
    MyAgent.run,
    AgentInput(
        message="What's the weather in Tokyo?",
        agent_config=AgentConfig(
            name="my_agent",
            require_confirmation_tools=["get_weather"],
        ),
    ),
    id="my-agent-1",
    task_queue="adk-agent-queue",
)
```

## Getting Started

### 1. Get a Gemini API Key

1. Go to [Google AI Studio](https://aistudio.google.com/apikey)
2. Sign in with your Google account
3. Click **"Create API Key"**
4. Select or create a Google Cloud project when prompted
5. Copy the generated API key

### 2. Configure the project

```bash
# Clone the repo
git clone https://github.com/maxjneto/temporal-adk-agents.git
cd temporal-adk-agents

# Create your .env file
cp .env.example .env
```

Open `.env` and paste your Gemini API key:

```
GOOGLE_API_KEY=your-actual-api-key-here
```

### 3. Install and run

```bash
# Install in development mode
pip install -e ".[dev]"

# Start Temporal (requires Docker)
make docker-up

# In a separate terminal, start the worker
make run-worker

# Run an example
python examples/single_shot.py
```

See the [Quick Start Guide](QUICKSTART.md) for more detailed instructions.

## Tech Stack

| Component | Technology |
|---|---|
| Workflow orchestration | [Temporal](https://temporal.io) |
| AI agent framework | [Google ADK](https://google.github.io/adk-docs/) |
| LLM | [Gemini](https://ai.google.dev/) (via `google-genai`) |
| Container runtime | Docker / Docker Compose |

## Documentation

- [Architecture Overview](docs/ARCHITECTURE.md) — system design and component descriptions
- [Design Decisions](docs/DESIGN.md) — rationale for key technical choices
- [ADR Log](docs/adr/decisions.md) — architecture decision records

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) for development setup, guidelines, and how to submit changes.

## Author

[@maxjneto](https://github.com/maxjneto)

## License

MIT — see [LICENSE](LICENSE) for details.
