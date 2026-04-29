"""Full-Featured Agent — composes all mixins for production use.

This workflow includes HITL, guardrails, logging, caching, and expanded
results. It serves as the batteries-included agent that supports all
optional features out of the box.
"""

from __future__ import annotations

from typing import Any

from temporalio import workflow

with workflow.unsafe.imports_passed_through():
    from ..models import AgentInput, AgentOutput
    from ..tools.example_tools import (
        calculate_tool,
        search_web_tool,
        weather_tool,
    )
    from .base import AgenticWorkflowBase
    from .mixins import (
        CachingMixin,
        ExpandedResultsMixin,
        HumanInTheLoopMixin,
        InputGuardrailsMixin,
        LoggingMixin,
        OutputGuardrailsMixin,
    )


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
    """Agent with all mixins enabled — batteries-included workflow.

    Supports:
      - Human-in-the-loop approval for configured tools
      - Input content guardrails (blocked terms + regex patterns)
      - Output content guardrails (blocked terms + regex patterns)
      - Structured lifecycle logging
      - Full execution trace (LLM + tool calls)
      - Result caching for LLM and tool calls
    """

    @workflow.run
    async def run(self, input: AgentInput) -> AgentOutput:
        return await super().run(input)

    def _get_tools(self) -> list[Any]:
        return [weather_tool, search_web_tool, calculate_tool]
