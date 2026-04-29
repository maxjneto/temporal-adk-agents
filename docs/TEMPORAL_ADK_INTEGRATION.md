# Temporal Plugin for Google ADK — Integration Reference

> Source: https://adk.dev/integrations/temporal/
>
> This document contextualizes the official integration that this project builds upon. All code and patterns described here come from the `temporalio[google-adk]` package.

## What It Is

An official plugin that ships with the Temporal Python SDK (since v1.24.0) making Google ADK agents durable, retryable, and production-ready. LLM calls and tool executions run as Temporal Activities with automatic recovery — if anything fails, the agent picks up exactly where it left off.

**Status:** Experimental (may have breaking changes).

**Installation:**

```bash
pip install "temporalio[google-adk]"
```

**Prerequisites:** Python 3.10+, Gemini API key (or any ADK-supported model), running Temporal server.

---

## Core Primitives

The integration provides four key primitives. Everything in our project builds on top of these.

### 1. `TemporalModel`

Replaces the default model provider in an ADK `Agent`. Routes all LLM calls through Temporal Activities — making them retryable, timeout-aware, and visible in the Temporal UI.

```python
from temporalio.contrib.google_adk_agents import TemporalModel
from temporalio.workflow import ActivityConfig

agent = Agent(
    name="my_agent",
    model=TemporalModel(
        "gemini-2.5-pro",
        activity_config=ActivityConfig(summary="My Agent LLM Call"),
    ),
    tools=[...],
)
```

**What it handles:**
- LLM call retries (rate limits, transient failures)
- Timeout enforcement
- Replay-safe execution (on workflow replay, cached results are used instead of re-calling the LLM)
- Reduced token spend on recovery (no duplicate LLM calls)

**Outside a workflow:** Falls back to direct LLM calls automatically — so the same agent definition works with `adk web` for local dev.

### 2. `activity_tool`

Wraps a Temporal `@activity.defn` function as an ADK tool. The tool gets all Activity benefits: retry, timeout, heartbeating, visibility in UI.

```python
from temporalio import activity
from temporalio.contrib.google_adk_agents.workflow import activity_tool
from temporalio.common import RetryPolicy

@activity.defn
async def get_weather(city: str) -> str:
    """Get current weather for a city."""
    return f"72°F and sunny in {city}"

weather_tool = activity_tool(
    get_weather,
    start_to_close_timeout=timedelta(seconds=30),
    retry_policy=RetryPolicy(maximum_attempts=3),
)
```

**What it handles:**
- Automatic retry with configurable policy
- Timeout enforcement (start-to-close, schedule-to-close)
- Heartbeating for long-running tools
- Memoization (replayed tool calls return cached results)

**Outside a workflow:** Calls the function directly — same fallback behavior as `TemporalModel`.

### 3. `GoogleAdkPlugin`

A Temporal Client/Worker plugin that configures the runtime for ADK compatibility. Applied once at client/worker creation.

```python
from temporalio.client import Client
from temporalio.contrib.google_adk_agents import GoogleAdkPlugin

client = await Client.connect(
    "localhost:7233",
    plugins=[GoogleAdkPlugin()]
)
```

**What it handles:**
- Pydantic serialization for ADK's data types
- Sandbox passthrough for ADK and Gemini modules
- Replacement of non-deterministic operations in workflow code:
  - `time.time()` → `workflow.now()`
  - `uuid.uuid4()` → `workflow.uuid4()`
- MCP toolset provider registration (when configured)

### 4. `TemporalMcpToolSet` / `TemporalMcpToolSetProvider`

Executes MCP tools as Temporal Activities with full event propagation.

```python
from google.adk.tools.mcp_tool import McpToolset
from google.adk.tools.mcp_tool.mcp_session_manager import StdioConnectionParams
from mcp import StdioServerParameters
from temporalio.contrib.google_adk_agents import (
    TemporalMcpToolSet,
    TemporalMcpToolSetProvider,
    GoogleAdkPlugin,
)

# Shared factory — used by both worker and agent
def toolset_factory(_):
    return McpToolset(
        connection_params=StdioConnectionParams(
            server_params=StdioServerParameters(
                command="npx",
                args=["-y", "@modelcontextprotocol/server-filesystem", "/path/to/dir"],
            ),
        ),
    )

# Worker side: register the provider
toolset_provider = TemporalMcpToolSetProvider("my-tools", toolset_factory)
client = await Client.connect(
    "localhost:7233",
    plugins=[GoogleAdkPlugin(toolset_providers=[toolset_provider])]
)

# Workflow side: reference by name
agent = Agent(
    name="tool_agent",
    model=TemporalModel("gemini-2.5-pro"),
    tools=[TemporalMcpToolSet("my-tools", not_in_workflow_toolset=toolset_factory)],
)
```

**Key concepts:**
- `TemporalMcpToolSetProvider` lives on the worker — it knows how to create MCP connections
- `TemporalMcpToolSet` lives in the workflow — it references the provider by name
- `not_in_workflow_toolset` enables local dev fallback (`adk web`)
- The factory is shared so both sides create compatible toolsets

---

## Three-File Pattern

The integration follows a consistent three-file structure:

### File 1: Agent + Workflow Definition

```python
from contextlib import aclosing
from google.adk.agents import Agent
from google.adk.runners import InMemoryRunner
from google.genai import types
from temporalio import activity, workflow
from temporalio.contrib.google_adk_agents import TemporalModel
from temporalio.contrib.google_adk_agents.workflow import activity_tool

@activity.defn
async def get_weather(city: str) -> str:
    return f"72°F and sunny in {city}"

weather_tool = activity_tool(
    get_weather,
    start_to_close_timeout=timedelta(seconds=30),
    retry_policy=RetryPolicy(maximum_attempts=3),
)

agent = Agent(
    name="weather_agent",
    model=TemporalModel("gemini-2.5-pro", activity_config=ActivityConfig(summary="Weather Agent")),
    tools=[weather_tool],
)

@workflow.defn
class WeatherAgentWorkflow:
    @workflow.run
    async def run(self, user_message: str) -> str:
        runner = InMemoryRunner(agent=agent, app_name="weather_app")
        session = await runner.session_service.create_session(
            user_id="user", app_name="weather_app"
        )
        result = ""
        async with aclosing(runner.run_async(
            user_id="user",
            session_id=session.id,
            new_message=types.Content(
                role="user", parts=[types.Part.from_text(text=user_message)]
            ),
        )) as events:
            async for event in events:
                if event.content and event.content.parts:
                    for part in event.content.parts:
                        if part.text:
                            result = part.text
        return result
```

### File 2: Worker

```python
import asyncio
from temporalio.client import Client
from temporalio.worker import Worker
from temporalio.contrib.google_adk_agents import GoogleAdkPlugin

async def main():
    client = await Client.connect(
        "localhost:7233",
        plugins=[GoogleAdkPlugin()]
    )
    worker = Worker(
        client,
        task_queue="my-agent-task-queue",
        workflows=[WeatherAgentWorkflow],
        activities=[get_weather],
    )
    await worker.run()

asyncio.run(main())
```

### File 3: Client / Starter

```python
import asyncio
from temporalio.client import Client
from temporalio.contrib.google_adk_agents import GoogleAdkPlugin

async def start():
    client = await Client.connect(
        "localhost:7233",
        plugins=[GoogleAdkPlugin()]
    )
    result = await client.execute_workflow(
        WeatherAgentWorkflow.run,
        "What's the weather in San Francisco?",
        id="weather-agent-1",
        task_queue="my-agent-task-queue",
    )
    print(result)

asyncio.run(start())
```

---

## Additional Capabilities

| Capability | Detail |
|---|---|
| Durable tool execution | `activity_tool` wraps tool functions as Activities — long-running tools, automatic retries, heartbeating |
| MCP tool support | `TemporalMcpToolSet` executes MCP tools as Activities with full event propagation |
| Human-in-the-loop | Agent Workflow can wait for Signals and Updates; clients send those to resume the agent |
| Deterministic runtime | `GoogleAdkPlugin` replaces non-deterministic calls with Temporal-safe equivalents |
| Debuggability | Every LLM call and tool execution visible as an Activity in Temporal UI |
| Observability | OpenTelemetry with cross-process spans resilient to crashes |
| Safe versioning | Deploy new agent versions using Temporal Worker Versioning without disrupting in-flight executions |
| Multi-agent orchestration | Compose agents within a Workflow, or scale using Child Workflows or Nexus |

## Local Development

The Temporal wrappers automatically detect when they're running outside a Workflow and fall back to direct execution:

| Primitive | Outside workflow behavior |
|---|---|
| `TemporalModel` | Calls LLM directly (no Activity) |
| `activity_tool` | Calls function directly (no Activity) |
| `TemporalMcpToolSet` | Requires `not_in_workflow_toolset` parameter to know how to instantiate locally |

This means the same agent code works with `adk web` for rapid iteration and with Temporal for production — no code changes needed.

---

## How This Project Uses the Integration

Our project does **not** wrap or re-implement any of these primitives. Instead, we use them directly and add:

1. **A composable workflow base** with mixins (HITL, guardrails, MCP, A2A)
2. **Orchestration workflows** (Sequential, Parallel, Loop) using Child Workflows
3. **Example tools** as `@activity.defn` + `activity_tool`
4. **Patterns** for common agent architectures

See [ARCHITECTURE.md](./ARCHITECTURE.md) for how these pieces fit together.
