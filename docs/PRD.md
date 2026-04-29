# Product Requirements: temporal-adk-base

## Overview

A base project providing production-ready patterns for building durable AI agents using Temporal.io and Google ADK. Built on top of the official `temporalio[google-adk]` integration.

**This is not a framework.** It's a cloneable starting point with working code, opinionated patterns, and concrete examples.

## Target User

Developers who want to build AI agents that are:
- Durable (survive crashes, retries, long-running executions)
- Observable (every LLM call and tool execution visible in Temporal UI)
- Composable (multiple agents orchestrated together)
- Production-ready (HITL, guardrails, MCP support out of the box)

## Functional Requirements

### FR-1: Agentic Workflow Base

A Temporal workflow that runs a Google ADK `Agent` with durable execution.

| Capability | Implementation | Required |
|---|---|---|
| LLM calls as Activities | `TemporalModel` | Yes |
| Tool execution as Activities | `activity_tool` | Yes |
| Configurable retry/timeout per tool | `RetryPolicy`, `ActivityConfig` | Yes |
| Agent state queryable at runtime | `@workflow.query` | Yes |

### FR-2: Human-in-the-Loop (Mixin)

Pause workflow execution when a tool requires human approval.

| Capability | Implementation | Required |
|---|---|---|
| Flag tools as requiring confirmation | ADK `FunctionTool(require_confirmation=True)` or equivalent | Yes |
| Pause and wait for approval signal | `@workflow.signal` + `workflow.wait_condition()` | Yes |
| Approve with modified arguments | Signal payload includes optional `modified_args` | Yes |
| Reject tool call | Signal with `approved=False`, tool returns rejection message to LLM | Yes |
| Query pending approvals | `@workflow.query` returns list of pending call IDs | Yes |

### FR-3: Guardrails (Mixin)

Content validation on input and output.

| Capability | Implementation | Required |
|---|---|---|
| Rule-based input guardrails | `before_model_callback` with blocked terms / regex | Yes |
| Rule-based output guardrails | `after_model_callback` with blocked terms / regex | Yes |
| LLM-based guardrails | Separate `Agent` as guardrail, runs via `TemporalModel` | Nice to have |
| Custom guardrail functions | User provides callback functions | Yes |
| Block or modify content | Callback returns modified content or raises | Yes |

### FR-4: MCP Support (Mixin)

Discover and execute tools from MCP servers.

| Capability | Implementation | Required |
|---|---|---|
| Stdio MCP servers | `TemporalMcpToolSet` + `TemporalMcpToolSetProvider` | Yes |
| SSE/Streamable HTTP MCP | Same, with appropriate connection params | Nice to have |
| MCP tools visible to the LLM | Tool declarations from MCP injected into Agent | Yes |
| Fallback for local dev (`adk web`) | `not_in_workflow_toolset` parameter | Yes |

### FR-5: A2A Communication (Mixin)

Receive and respond to A2A protocol messages.

| Capability | Implementation | Required |
|---|---|---|
| Receive A2A messages | `@workflow.update` with A2A message schema | Yes |
| Return A2A responses | Update handler returns A2A response | Yes |
| Expose agent card | `@workflow.query` returns A2A AgentCard | Nice to have |
| Agent processes message mid-execution | Message queued, processed when agent loop picks it up | Yes |

### FR-6: Sequential Orchestration

Run agents in series, passing state between them.

| Capability | Implementation | Required |
|---|---|---|
| Execute agents in order | `workflow.execute_child_workflow()` in sequence | Yes |
| Pass state between agents | Output state merged and passed as input to next | Yes |
| Each agent visible in Temporal UI | Separate child workflow per agent | Yes |
| Configurable per-agent timeout | `ChildWorkflowConfig` per step | Yes |

### FR-7: Parallel Orchestration

Run agents concurrently, collect all results.

| Capability | Implementation | Required |
|---|---|---|
| Execute agents concurrently | `asyncio.gather` over child workflows | Yes |
| Each agent runs independently | Separate state copy per child | Yes |
| Merge results | Configurable merge strategy (last-write-wins default) | Yes |
| Cancel all on failure (optional) | Cancellation scope | Nice to have |

### FR-8: Loop Orchestration

Run an agent repeatedly until a condition is met.

| Capability | Implementation | Required |
|---|---|---|
| Max iterations limit | Counter in orchestrator | Yes |
| Termination phrase detection | String match on agent output | Yes |
| Custom termination callback | User-provided function | Nice to have |
| State carried across iterations | Output state → input state per iteration | Yes |
| Current iteration queryable | `@workflow.query` | Yes |

### FR-9: Example Tools

A `tools/` directory with simple, working `@activity.defn` examples.

| Tool | Purpose |
|---|---|
| TBD | To be discussed in a separate session |

### FR-10: Worker Setup

One-command worker startup with all workflows and activities registered.

| Capability | Implementation | Required |
|---|---|---|
| `GoogleAdkPlugin` configured | Automatic in worker.py | Yes |
| All workflows registered | Import from `workflows/` | Yes |
| All activities registered | Import from `tools/` | Yes |
| MCP providers registered | Via plugin config | If MCPMixin used |
| Environment-based config | `.env` for API keys, Temporal address | Yes |

## Non-Functional Requirements

| Requirement | Detail |
|---|---|
| Python version | ≥ 3.10 (matches Temporal SDK requirement) |
| No custom serialization | Use `GoogleAdkPlugin`'s built-in Pydantic + dataclass support |
| No framework abstractions | Use official integration primitives directly |
| Testable | Each mixin testable independently; workflows testable with Temporal's test server |
| Documented | Architecture, design decisions, ADRs, and inline docstrings |

## Out of Scope

- Custom Temporal server deployment
- Web UI / API layer on top of Temporal
- Production deployment configurations (Docker, K8s)
- LLM provider abstraction (use ADK's native model support)
- Session persistence beyond Temporal's workflow state
