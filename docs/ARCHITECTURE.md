# Architecture Overview

## Vision

A base project that provides **production-ready patterns** on top of the official `temporalio[google-adk]` integration. Not a framework — a starting point with working examples of agentic workflows, orchestration, and conversational agents.

## System Context

```
                  ┌──────────────────┐
                  │   Temporal Cloud │
                  │   or local dev   │
                  │   server         │
                  └────────┬─────────┘
                           │ gRPC
                  ┌────────▼─────────┐
                  │     Worker       │
                  │  (this project)  │
                  └────────┬─────────┘
                           │
          ┌────────────────┼────────────────┐
          │                │                │
  ┌───────▼──────┐ ┌──────▼───────┐ ┌──────▼───────┐
  │  Workflows   │ │  Activities  │ │  External    │
  │ (orchestrat.)│ │  (LLM, tools)│ │  (MCP)       │
  └──────────────┘ └──────────────┘ └──────────────┘
```

## Core Components

### 1. Agentic Workflow (`workflows/base.py`)

The foundational workflow. Wraps a Google ADK `Agent` inside a Temporal `@workflow.defn`, using the official integration primitives:

- **`TemporalModel`** — routes LLM calls as Temporal Activities (retry, timeout, replay-safe)
- **`activity_tool`** — wraps `@activity.defn` functions as ADK tools
- **`TemporalMcpToolSet`** — executes MCP tools as Activities

This is the "unit" that orchestration workflows compose via Child Workflows.

**Composable via Mixins:**
```
AgenticWorkflow (bare minimum: Agent + TemporalModel + run loop)
  ├─ HumanInTheLoopMixin       → @workflow.signal for approve/reject
  ├─ InputGuardrailsMixin      → ADK before_model_callback for input validation
  ├─ OutputGuardrailsMixin     → ADK after_model_callback for output validation
  ├─ MCPMixin                  → TemporalMcpToolSet lifecycle
  ├─ ExpandedResultsMixin      → record all LLM/tool calls
  ├─ DynamicStateMixin         → read/write state in callbacks
  ├─ LoggingMixin              → structured lifecycle logging
  └─ CachingMixin              → cache LLM/tool results
```

**Callback Chaining:** When multiple mixins provide the same callback slot, the base workflow chains them automatically. Before-callbacks short-circuit on the first non-None return; after-callbacks all run in sequence.

### 2. Conversational Agent (`workflows/conversational.py`)

A long-running workflow for multi-turn conversations:

- Receives prompts via `@workflow.update send_message()` → returns a tracking ID
- Responses polled via `@workflow.query get_response(tracking_id)`
- Maintains ADK session context across messages (conversation history)
- Gracefully terminates via `@workflow.signal end_conversation()`
- Composable with the same mixins as AgenticWorkflowBase

### 3. Orchestration Workflows (`workflows/sequential.py`, `parallel.py`, `loop.py`)

Each mirrors a Google ADK workflow agent but uses **Temporal Child Workflows** instead of in-process orchestration:

| Workflow | Pattern | Child WF strategy |
|---|---|---|
| `SequentialOrchestrator` | A → B → C | Start child, await result, pass state to next |
| `ParallelOrchestrator` | A \|\| B \|\| C | Start all children, `asyncio.gather`, merge state |
| `LoopOrchestrator` | A → A → A... | Start child per iteration, check termination |

**Why Child Workflows instead of ADK workflow agents?**
- Each agent visible as a separate workflow in Temporal UI
- Independent retry policies and timeouts per agent
- Granular cancellation (cancel one agent in parallel without killing others)
- Isolated failure domains
- Searchable and queryable individually

### 4. Mixins (`workflows/mixins/`)

Optional capabilities added to the agentic workflow via Python multiple inheritance. Each mixin is self-contained and adds specific Temporal handlers (signals, updates, queries).

| Mixin | Adds | Temporal primitives used |
|---|---|---|
| `HumanInTheLoopMixin` | Tool call approval flow (simple + advanced) | `@workflow.signal` |
| `InputGuardrailsMixin` | Input content validation | ADK `before_model_callback` |
| `OutputGuardrailsMixin` | Output content validation | ADK `after_model_callback` |
| `MCPMixin` | MCP server tool discovery + execution | `TemporalMcpToolSet`, `TemporalMcpToolSetProvider` |
| `ExpandedResultsMixin` | Full LLM/tool call trace | ADK callbacks + `@workflow.query` |
| `DynamicStateMixin` | Context-aware state read/write | `@workflow.signal` + ADK callbacks |
| `LoggingMixin` | Structured lifecycle logging | ADK callbacks + `@workflow.query` |
| `CachingMixin` | LLM/tool result caching | ADK callbacks + `@workflow.query` |

### 5. Tools (`tools/`)

Example `@activity.defn` functions wrapped with `activity_tool` for use by agents. Each tool is a concrete, simple example. This is the extension point — users add their own tools here.

### 6. Models (`models.py`)

Dataclasses for workflow inputs, outputs, agent configuration, and shared state. Pure data — no logic, no Temporal imports.

### 7. Worker (`worker.py`)

Boots the Temporal Worker with `GoogleAdkPlugin`, registers all workflows and activities, configures MCP providers.

## Data Flow

### Single Agent Execution

```
Client
  │ execute_workflow(AgenticWorkflow, AgentInput)
  ▼
AgenticWorkflow (@workflow.defn)
  │
  │  1. Setup Agent(TemporalModel, activity_tools, mcp_tools)
  │  2. Setup guardrails (if GuardrailsMixin)
  │  3. Run ADK InMemoryRunner
  │     │
  │     ├─ LLM call → TemporalModel → Activity (call_llm)
  │     ├─ Tool call → activity_tool → Activity (user function)
  │     ├─ MCP call → TemporalMcpToolSet → Activity (mcp execution)
  │     │
  │     ├─ [HITL] tool requires confirmation?
  │     │   └─ workflow.wait_condition() → signal approve/reject
  │     │
  │     └─ Loop until final response
  │
  │  4. Output guardrails check (if GuardrailsMixin)
  │
  ▼
AgentOutput
```

### Sequential Orchestration

```
Client
  │ execute_workflow(SequentialOrchestrator, SequentialInput)
  ▼
SequentialOrchestrator
  │
  ├─ execute_child_workflow(AgenticWorkflow, config_A, input)
  │   └─ AgentOutput_A
  │
  ├─ execute_child_workflow(AgenticWorkflow, config_B, output_A + state)
  │   └─ AgentOutput_B
  │
  └─ execute_child_workflow(AgenticWorkflow, config_C, output_B + state)
      └─ AgentOutput_C → OrchestrationOutput
```

### Parallel Orchestration

```
Client
  │ execute_workflow(ParallelOrchestrator, ParallelInput)
  ▼
ParallelOrchestrator
  │
  ├─ execute_child_workflow(AgenticWorkflow, config_A, input_A) ─┐
  ├─ execute_child_workflow(AgenticWorkflow, config_B, input_B) ─┤ asyncio.gather
  └─ execute_child_workflow(AgenticWorkflow, config_C, input_C) ─┘
                                                                  │
                                                     merge states ▼
                                                  OrchestrationOutput
```

### Loop Orchestration

```
Client
  │ execute_workflow(LoopOrchestrator, LoopInput)
  ▼
LoopOrchestrator
  │
  for i in range(max_iterations):
  │  ├─ execute_child_workflow(AgenticWorkflow, config, current_input)
  │  │   └─ AgentOutput
  │  │
  │  ├─ termination_phrase in output? → break
  │  └─ state.update(output.state), current_input = output.response
  │
  ▼
OrchestrationOutput
```

## Dependencies

| Dependency | Role |
|---|---|
| `temporalio[google-adk]` | Core: Temporal SDK + official ADK integration |
| `google-adk` | Agent framework (Agent, Runner, tools, guardrails) |
| `google-genai` | Gemini model access |
| `mcp` | MCP client (if using MCPMixin) |

Note: A2A (Agent-to-Agent) protocol support was removed to keep the project scope focused.

## Key Constraints

1. **Workflow code must be deterministic.** All I/O goes through Activities. The ADK integration handles this via `TemporalModel` and `activity_tool`.
2. **Mixins must not conflict.** Each mixin owns a distinct namespace for its signals/updates/queries. Callback chaining resolves slot conflicts automatically.
3. **Don't re-implement what the integration provides.** `GoogleAdkPlugin`, `TemporalModel`, `activity_tool`, `TemporalMcpToolSet` are used as-is.
4. **State is passed explicitly.** Orchestration workflows pass state between children via input/output — no shared mutable state.
