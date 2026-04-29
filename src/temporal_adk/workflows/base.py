"""Agentic Workflow Base — the foundational unit for all agent workflows.

Wraps a Google ADK Agent inside a Temporal @workflow.defn using the
official integration primitives (TemporalModel, activity_tool).

Composable via mixins:
  AgenticWorkflowBase
    ├─ HumanInTheLoopMixin       → @workflow.signal for approve/reject
    ├─ InputGuardrailsMixin      → ADK before_model_callback for input validation
    ├─ OutputGuardrailsMixin     → ADK after_model_callback for output validation
    ├─ MCPMixin                  → TemporalMcpToolSet lifecycle
    ├─ ExpandedResultsMixin      → record all LLM/tool calls
    ├─ DynamicStateMixin         → read/write state in callbacks
    ├─ LoggingMixin              → structured lifecycle logging
    └─ CachingMixin              → cache LLM/tool results

Callback chaining: when multiple mixins provide the same callback slot,
the base workflow chains them. Before-callbacks short-circuit on the
first non-None return. After-callbacks all run in sequence.
"""

from __future__ import annotations

from contextlib import aclosing
from typing import Any

from temporalio import workflow
from temporalio.contrib.google_adk_agents import TemporalModel
from temporalio.workflow import ActivityConfig

with workflow.unsafe.imports_passed_through():
    from google.adk.agents import Agent
    from google.adk.runners import InMemoryRunner
    from google.genai import types

    from ..models import AgentConfig, AgentInput, AgentOutput


# ── Callback slot names and their ADK Agent kwarg keys ───────────────

_CALLBACK_SLOTS = (
    ("_get_before_tool_callback", "before_tool_callback"),
    ("_get_before_model_callback", "before_model_callback"),
    ("_get_after_model_callback", "after_model_callback"),
)

# Slots where the first non-None return short-circuits (before-style).
# After-style slots run all callbacks regardless.
_SHORT_CIRCUIT_SLOTS = {"before_tool_callback", "before_model_callback"}


@workflow.defn
class AgenticWorkflowBase:
    """Base agentic workflow — runs one ADK Agent with durable execution.

    Override ``_get_tools()`` to supply activity_tool-wrapped tools.
    Compose with mixins for HITL, guardrails, MCP, logging, caching, etc.
    """

    # All known mixin init hooks — called in __init__ if present.
    _MIXIN_INIT_HOOKS = (
        "_init_hitl",
        "_init_input_guardrails",
        "_init_output_guardrails",
        "_init_mcp",
        "_init_expanded_results",
        "_init_dynamic_state",
        "_init_logging",
        "_init_caching",
    )

    def __init__(self) -> None:
        self._state: dict[str, Any] = {}
        self._current_response: str = ""
        self._agent_name: str = ""
        self._agent_config: AgentConfig | None = None
        self._status: str = "idle"

        # Initialise any mixins that declare _init_<name>() hooks
        for hook in self._MIXIN_INIT_HOOKS:
            init_fn = getattr(self, hook, None)
            if init_fn is not None:
                init_fn()

    # ── Main execution loop ──────────────────────────────────────────

    @workflow.run
    async def run(self, input: AgentInput) -> AgentOutput:
        self._status = "running"
        self._state = dict(input.state) if input.state else {}
        config = input.agent_config or AgentConfig(name="agent")
        self._agent_name = config.name
        self._agent_config = config

        # Collect tools (base + MCP mixin)
        tools: list[Any] = self._get_tools()
        mcp_hook = getattr(self, "_get_mcp_tools", None)
        if mcp_hook is not None:
            tools.extend(mcp_hook(config))

        # Collect and chain ADK callbacks from mixins
        agent_kwargs: dict[str, Any] = self._collect_callbacks(config)

        # Create the ADK Agent
        agent = Agent(
            name=config.name,
            model=TemporalModel(
                config.model,
                activity_config=ActivityConfig(
                    summary=f"{config.name} LLM Call",
                ),
            ),
            instruction=config.instruction or "",
            tools=tools,
            **agent_kwargs,
        )

        # Run the agent via InMemoryRunner
        app_name = f"temporal_adk_{config.name}"
        runner = InMemoryRunner(agent=agent, app_name=app_name)
        session = await runner.session_service.create_session(
            user_id="user",
            app_name=app_name,
        )

        result = ""
        async with aclosing(
            runner.run_async(
                user_id="user",
                session_id=session.id,
                new_message=types.Content(
                    role="user",
                    parts=[types.Part.from_text(text=input.message)],
                ),
            )
        ) as events:
            async for event in events:
                if event.content and event.content.parts:
                    for part in event.content.parts:
                        if part.text:
                            result = part.text

        self._current_response = result
        self._status = "completed"
        return AgentOutput(response=result, state=self._state)

    # ── Callback chaining ────────────────────────────────────────────

    def _collect_callbacks(self, config: Any) -> dict[str, Any]:
        """Collect callbacks from all mixins and chain them per slot.

        For before-style slots (before_tool, before_model): the first
        callback that returns non-None wins (short-circuit).
        For after-style slots (after_model): all callbacks run in order.
        """
        agent_kwargs: dict[str, Any] = {}

        for attr, key in _CALLBACK_SLOTS:
            callbacks: list[Any] = []
            # Walk the MRO to find all classes providing this callback factory
            for cls in type(self).__mro__:
                factory = cls.__dict__.get(attr)
                if factory is not None:
                    cb = factory(self, config)
                    if cb is not None:
                        callbacks.append(cb)

            if not callbacks:
                continue

            if len(callbacks) == 1:
                agent_kwargs[key] = callbacks[0]
            elif key in _SHORT_CIRCUIT_SLOTS:
                agent_kwargs[key] = _chain_short_circuit(callbacks)
            else:
                agent_kwargs[key] = _chain_run_all(callbacks)

        return agent_kwargs

    # ── Extension points ─────────────────────────────────────────────

    def _get_tools(self) -> list[Any]:
        """Override in subclasses to provide activity_tool-wrapped tools."""
        return []

    # ── Standard Queries ─────────────────────────────────────────────

    @workflow.query
    def get_state(self) -> dict[str, Any]:
        return self._state

    @workflow.query
    def get_current_response(self) -> str:
        return self._current_response

    @workflow.query
    def get_agent_name(self) -> str:
        return self._agent_name

    @workflow.query
    def get_agent_config(self) -> AgentConfig:
        return self._agent_config or AgentConfig(name="")

    @workflow.query
    def get_status(self) -> str:
        return self._status


# ── Callback chaining helpers (module-level) ─────────────────────────


def _chain_short_circuit(callbacks: list[Any]) -> Any:
    """Chain before-style callbacks: first non-None return wins."""

    async def _chained(*args: Any, **kwargs: Any) -> Any:
        for cb in callbacks:
            result = await cb(*args, **kwargs)
            if result is not None:
                return result
        return None

    return _chained


def _chain_run_all(callbacks: list[Any]) -> Any:
    """Chain after-style callbacks: all run, last non-None return wins."""

    async def _chained(*args: Any, **kwargs: Any) -> Any:
        last_result = None
        for cb in callbacks:
            result = await cb(*args, **kwargs)
            if result is not None:
                last_result = result
        return last_result

    return _chained
