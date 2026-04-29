# ADR-001: Use Official temporalio[google-adk] Integration

**Status:** Accepted  
**Date:** 2026-04-25  
**Context:** Starting a base project for durable AI agents with Temporal + Google ADK.

## Context

Two approaches exist:
1. Build a custom integration from scratch (call GenAI API manually as Activities, handle serialization, sandbox, etc.)
2. Use the official `temporalio[google-adk]` plugin that ships with the Temporal Python SDK since v1.24.0

## Decision

Use the official integration. Build patterns on top of it, not a replacement.

## Consequences

- We get `TemporalModel`, `activity_tool`, `GoogleAdkPlugin`, `TemporalMcpToolSet` for free
- Sandbox compatibility, Pydantic serialization, and deterministic replacements are handled
- We're coupled to an experimental API that may have breaking changes
- Our project scope is narrower (patterns, not plumbing) — which is good

---

# ADR-002: Child Workflows for Multi-Agent Orchestration

**Status:** Accepted  
**Date:** 2026-04-25  
**Context:** Need to implement Sequential, Parallel, and Loop orchestration patterns.

## Options Considered

| Option | Pros | Cons |
|---|---|---|
| ADK workflow agents in-process | Simple, single workflow | No per-agent visibility, shared failure domain |
| Child Workflows | Full UI visibility, independent retries/timeouts, granular cancel | More complex, state must be serialized between children |
| Nexus | Cross-namespace, polyglot | Overkill for single-cluster orchestration |

## Decision

Use Child Workflows. Each sub-agent runs as a separate workflow execution.

## Consequences

- Orchestrators are thin dispatchers — all agent logic lives in the agentic workflow base
- State is explicitly serialized between children (no shared mutable references)
- Temporal UI shows each agent as a separate entry with full history
- Cancelling a parallel orchestrator cancels all running children

---

# ADR-003: Mixin Pattern for Optional Features

**Status:** Accepted  
**Date:** 2026-04-25  
**Context:** The agentic workflow needs HITL, guardrails, MCP, and A2A — but not always all at once.

## Options Considered

| Option | Pros | Cons |
|---|---|---|
| Single monolithic workflow | Simple, one class | Bloated, hard to test, every agent pays for unused features |
| Configuration flags | Single class, features toggled by config | Still loads all code, complex conditionals in `run()` |
| Mixins | Clean separation, compose what you need | Python MRO complexity, must coordinate handler names |
| Decorator/plugin pattern | Very flexible | Over-engineered for 4 features |

## Decision

Python mixins. Each feature is a mixin class with prefixed handlers and state.

## Consequences

- Base workflow stays minimal and readable
- Each mixin is testable in isolation
- Users compose their workflow class by choosing which mixins to include
- Must be disciplined about naming (prefixed attributes, prefixed handlers)
- Temporal's `@workflow.defn` must see the fully composed class

---

# ADR-004: A2A Protocol for Inter-Agent Communication

**Status:** Accepted  
**Date:** 2026-04-25  
**Context:** Agents may need to receive messages from external systems or other agents.

## Options Considered

| Option | Pros | Cons |
|---|---|---|
| Custom signal/update schema | Simple, total control | Proprietary, not interoperable |
| A2A protocol message format | Standard, interoperable with any A2A client | Extra schema dependency, may not need full A2A |
| gRPC service | Strongly typed | Requires separate server, not integrated with workflow lifecycle |

## Decision

Use A2A message schema on Temporal `@workflow.update` handlers.

## Consequences

- Any A2A-compatible client can communicate with Temporal agents
- Future HTTP adapter can bridge A2A HTTP → Temporal updates
- The mixin owns the A2A surface; agents without it are not addressable via A2A
- Need to handle the case where an A2A message arrives mid-LLM-call

---

# ADR-005: Signals for HITL, Not Updates

**Status:** Accepted  
**Date:** 2026-04-25  
**Context:** Tools with `require_confirmation=True` need human approval before execution.

## Options Considered

| Option | Pros | Cons |
|---|---|---|
| Signals | Fire-and-forget, simple sender code | No return value to sender |
| Updates | Request-response, sender gets confirmation | Sender blocks until tool finishes, unnecessary coupling |
| External queue (SQS, Redis) | Decoupled | Extra infra, loses Temporal's built-in routing |

## Decision

Signals. The approver sends `approve(call_id, approved, modified_args)` and doesn't wait.

## Consequences

- Approval flow is simple: signal → workflow resumes → tool runs
- Approver doesn't need to keep a connection open
- If the approver needs to know the tool result, they can query the workflow state
- Works naturally with Temporal UI, CLI, and any SDK client

---

# ADR-006: Guardrails via ADK Callbacks

**Status:** Accepted  
**Date:** 2026-04-25  
**Context:** Need input/output content validation (blocked terms, safety checks).

## Options Considered

| Option | Pros | Cons |
|---|---|---|
| Separate Activities | Explicit, visible in UI | Extra latency, over-engineered for fast checks |
| ADK callback system | Native, well-integrated, LLM guardrails use TemporalModel automatically | Less visible in Temporal UI |
| Workflow-level pre/post checks | Simple | Doesn't integrate with ADK's agent loop |

## Decision

Use ADK's native callback system (`before_model_callback`, `after_model_callback`, `before_tool_callback`).

## Consequences

- Rule-based guardrails run in workflow code (deterministic, fast)
- LLM-based guardrails naturally route through `TemporalModel` → Activity
- The `GuardrailsMixin` registers callbacks during agent setup
- External I/O guardrails should use `activity_tool` explicitly, not callbacks
