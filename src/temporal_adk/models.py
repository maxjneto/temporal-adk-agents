"""Pure data models for workflow inputs, outputs, and shared state.

All models are plain dataclasses — no Temporal imports, no logic.
GoogleAdkPlugin handles serialization for ADK/Pydantic types;
Temporal's default converter handles these dataclasses natively.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

# ── Agent Configuration ──────────────────────────────────────────────


@dataclass
class InputGuardrailConfig:
    """Configuration for rule-based input guardrails."""

    blocked_terms: list[str] = field(default_factory=list)
    patterns: list[str] = field(default_factory=list)


@dataclass
class OutputGuardrailConfig:
    """Configuration for rule-based output guardrails."""

    blocked_terms: list[str] = field(default_factory=list)
    patterns: list[str] = field(default_factory=list)


@dataclass
class MCPServerConfig:
    """Configuration for an MCP server connection."""

    name: str
    command: str
    args: list[str] = field(default_factory=list)


@dataclass
class AgentConfig:
    """Configuration for a single agent within a workflow."""

    name: str
    model: str = "gemini-2.5-flash"
    instruction: str = ""
    description: str = ""
    tools: list[str] = field(default_factory=list)
    require_confirmation_tools: list[str] = field(default_factory=list)
    input_guardrail_config: InputGuardrailConfig | None = None
    output_guardrail_config: OutputGuardrailConfig | None = None
    mcp_servers: list[MCPServerConfig] = field(default_factory=list)


# ── Workflow Inputs / Outputs ────────────────────────────────────────


@dataclass
class AgentInput:
    """Input for a single agentic workflow execution."""

    message: str
    agent_config: AgentConfig | None = None
    state: dict[str, Any] = field(default_factory=dict)


@dataclass
class AgentOutput:
    """Output from a single agentic workflow execution."""

    response: str
    state: dict[str, Any] = field(default_factory=dict)


@dataclass
class SequentialInput:
    """Input for sequential orchestration."""

    message: str
    agent_configs: list[AgentConfig] = field(default_factory=list)
    state: dict[str, Any] = field(default_factory=dict)
    workflow_type: str = "AgenticWorkflowBase"


@dataclass
class ParallelInput:
    """Input for parallel orchestration."""

    messages: list[str] = field(default_factory=list)
    agent_configs: list[AgentConfig] = field(default_factory=list)
    state: dict[str, Any] = field(default_factory=dict)
    workflow_type: str = "AgenticWorkflowBase"


@dataclass
class LoopInput:
    """Input for loop orchestration."""

    message: str
    agent_config: AgentConfig | None = None
    max_iterations: int = 5
    termination_phrase: str = "DONE"
    state: dict[str, Any] = field(default_factory=dict)
    workflow_type: str = "AgenticWorkflowBase"


@dataclass
class OrchestrationOutput:
    """Output from an orchestration workflow."""

    responses: list[str] = field(default_factory=list)
    final_response: str = ""
    state: dict[str, Any] = field(default_factory=dict)
    iterations: int = 0


# ── HITL Models ──────────────────────────────────────────────────────


@dataclass
class PendingToolCall:
    """A tool call awaiting human approval."""

    call_id: str
    tool_name: str
    arguments: dict[str, Any] = field(default_factory=dict)


@dataclass
class ApprovalSignal:
    """Signal payload for approving/rejecting a tool call (advanced)."""

    call_id: str
    approved: bool = True
    modified_args: dict[str, Any] | None = None
    reason: str = ""
    reviewer_id: str = ""
    metadata: dict[str, str] = field(default_factory=dict)


@dataclass
class SimpleApprovalSignal:
    """Simple boolean signal for approving/rejecting a tool call."""

    call_id: str
    approved: bool = True


# ── Conversational Agent Models ──────────────────────────────────────


@dataclass
class ConversationMessage:
    """A single message in a conversation with its tracking state."""

    tracking_id: str
    message: str
    status: str = "pending"
    response: str = ""


@dataclass
class ConversationInput:
    """Input for starting a conversational agent workflow."""

    agent_config: AgentConfig | None = None
    state: dict[str, Any] = field(default_factory=dict)


@dataclass
class ConversationOutput:
    """Output from a conversational agent workflow."""

    messages: list[ConversationMessage] = field(default_factory=list)
    final_state: dict[str, Any] = field(default_factory=dict)


# ── Expanded Results Models ──────────────────────────────────────────


@dataclass
class LLMCallRecord:
    """Record of a single LLM call during agent execution."""

    step: int
    input_summary: str = ""
    output_summary: str = ""


@dataclass
class ToolCallRecord:
    """Record of a single tool call during agent execution."""

    step: int
    tool_name: str = ""
    arguments: dict[str, Any] = field(default_factory=dict)
    result: str = ""


# ── Logging Models ───────────────────────────────────────────────────


@dataclass
class LogEntry:
    """Structured log entry for agent lifecycle events."""

    event_type: str
    step: int = 0
    details: dict[str, Any] = field(default_factory=dict)


# ── Caching Models ───────────────────────────────────────────────────


@dataclass
class CacheStats:
    """Statistics for the caching mixin."""

    hits: int = 0
    misses: int = 0
    entries: int = 0
