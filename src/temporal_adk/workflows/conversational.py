"""Conversational Agent Workflow — long-running agent with message updates.

Receives user prompts via @workflow.update, returns a tracking ID
for polling via @workflow.query. The conversation maintains context
across messages using the same ADK session. Terminates when the
user sends an end_conversation signal.

Composable with the same mixins as AgenticWorkflowBase.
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

    from ..models import (
        AgentConfig,
        ConversationInput,
        ConversationMessage,
        ConversationOutput,
    )
    from .base import AgenticWorkflowBase


@workflow.defn
class ConversationalAgent:
    """Long-running conversational agent workflow.

    - ``send_message`` (update): submit a prompt, get a tracking ID back
    - ``get_response`` (query): poll for the result by tracking ID
    - ``end_conversation`` (signal): gracefully terminate the workflow
    """

    # Same mixin init hooks as AgenticWorkflowBase
    _MIXIN_INIT_HOOKS = AgenticWorkflowBase._MIXIN_INIT_HOOKS

    def __init__(self) -> None:
        self._state: dict[str, Any] = {}
        self._agent_name: str = ""
        self._agent_config: AgentConfig | None = None
        self._status: str = "idle"
        self._ended: bool = False

        # Message tracking
        self._pending_messages: list[str] = []  # tracking IDs to process
        self._messages: dict[str, ConversationMessage] = {}

        # ADK runner/session — initialised in run()
        self._runner: Any = None
        self._session_id: str = ""
        self._app_name: str = ""

        for hook in self._MIXIN_INIT_HOOKS:
            init_fn = getattr(self, hook, None)
            if init_fn is not None:
                init_fn()

    # ── Main loop ────────────────────────────────────────────────────

    @workflow.run
    async def run(self, input: ConversationInput) -> ConversationOutput:
        self._status = "running"
        self._state = dict(input.state) if input.state else {}
        config = input.agent_config or AgentConfig(name="conversational_agent")
        self._agent_name = config.name
        self._agent_config = config

        # Collect tools
        tools: list[Any] = self._get_tools()
        mcp_hook = getattr(self, "_get_mcp_tools", None)
        if mcp_hook is not None:
            tools.extend(mcp_hook(config))

        # Collect and chain callbacks (reuse base implementation)
        agent_kwargs: dict[str, Any] = AgenticWorkflowBase._collect_callbacks(self, config)

        # Create ADK Agent + Runner (session reused for context)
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

        self._app_name = f"temporal_adk_{config.name}"
        self._runner = InMemoryRunner(agent=agent, app_name=self._app_name)
        session = await self._runner.session_service.create_session(
            user_id="user",
            app_name=self._app_name,
        )
        self._session_id = session.id

        # Main loop: process messages until ended
        while not self._ended:
            # Wait for a new message or end signal
            await workflow.wait_condition(
                lambda: len(self._pending_messages) > 0 or self._ended
            )

            # Process all pending messages
            while self._pending_messages and not self._ended:
                tracking_id = self._pending_messages.pop(0)
                msg = self._messages.get(tracking_id)
                if msg is None:
                    continue

                msg.status = "processing"
                result = await self._process_message(msg.message)
                msg.response = result
                msg.status = "completed"

        self._status = "completed"
        return ConversationOutput(
            messages=list(self._messages.values()),
            final_state=dict(self._state),
        )

    # ── Update: send a message, get tracking ID ─────────────────────

    @workflow.update
    async def send_message(self, message: str) -> str:
        tracking_id = str(workflow.uuid4())
        self._messages[tracking_id] = ConversationMessage(
            tracking_id=tracking_id,
            message=message,
        )
        self._pending_messages.append(tracking_id)
        return tracking_id

    # ── Signal: end the conversation ─────────────────────────────────

    @workflow.signal
    async def end_conversation(self) -> None:
        self._ended = True

    # ── Query: poll for a response ───────────────────────────────────

    @workflow.query
    def get_response(self, tracking_id: str) -> ConversationMessage:
        msg = self._messages.get(tracking_id)
        if msg is None:
            return ConversationMessage(
                tracking_id=tracking_id,
                message="",
                status="not_found",
            )
        return msg

    # ── Standard queries (same as AgenticWorkflowBase) ───────────────

    @workflow.query
    def get_state(self) -> dict[str, Any]:
        return self._state

    @workflow.query
    def get_agent_name(self) -> str:
        return self._agent_name

    @workflow.query
    def get_agent_config(self) -> AgentConfig:
        return self._agent_config or AgentConfig(name="")

    @workflow.query
    def get_status(self) -> str:
        return self._status

    @workflow.query
    def get_conversation_messages(self) -> list[ConversationMessage]:
        return list(self._messages.values())

    # ── Internal ─────────────────────────────────────────────────────

    async def _process_message(self, message: str) -> str:
        """Run a single message through the ADK runner using the shared session."""
        result = ""
        async with aclosing(
            self._runner.run_async(
                user_id="user",
                session_id=self._session_id,
                new_message=types.Content(
                    role="user",
                    parts=[types.Part.from_text(text=message)],
                ),
            )
        ) as events:
            async for event in events:
                if event.content and event.content.parts:
                    for part in event.content.parts:
                        if part.text:
                            result = part.text
        return result

    def _get_tools(self) -> list[Any]:
        """Override in subclasses to provide activity_tool-wrapped tools."""
        return []
