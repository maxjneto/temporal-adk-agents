"""Expanded Results Mixin — record all LLM and tool calls.

Hooks into after_model_callback and before_tool_callback to capture
every call made during agent execution, storing the full trace
instead of only the final result.
"""

from __future__ import annotations

from typing import Any

from temporalio import workflow

with workflow.unsafe.imports_passed_through():
    from ...models import LLMCallRecord, ToolCallRecord


class ExpandedResultsMixin:
    """Mixin: stores the full execution trace of all LLM and tool calls."""

    _expanded_llm_calls: list[LLMCallRecord]
    _expanded_tool_calls: list[ToolCallRecord]
    _expanded_step_counter: int

    def _init_expanded_results(self) -> None:
        self._expanded_llm_calls = []
        self._expanded_tool_calls = []
        self._expanded_step_counter = 0

    # ── Queries ──────────────────────────────────────────────────────

    @workflow.query
    def get_execution_trace(self) -> dict[str, Any]:
        return {
            "llm_calls": list(self._expanded_llm_calls),
            "tool_calls": list(self._expanded_tool_calls),
            "total_steps": self._expanded_step_counter,
        }

    # ── Hooks ────────────────────────────────────────────────────────

    def _get_after_model_callback(self, config: Any) -> Any:
        wf_self = self

        async def _after_model(
            callback_context: Any, llm_response: Any
        ) -> None:
            wf_self._expanded_step_counter += 1
            output_text = ""
            content = getattr(llm_response, "content", None)
            if content:
                parts = getattr(content, "parts", None) or []
                for part in parts:
                    t = getattr(part, "text", None)
                    if t:
                        output_text = t

            wf_self._expanded_llm_calls.append(
                LLMCallRecord(
                    step=wf_self._expanded_step_counter,
                    output_summary=output_text[:500] if output_text else "",
                )
            )
            return None  # don't modify the response

        return _after_model

    def _get_before_tool_callback(self, config: Any) -> Any:
        wf_self = self

        async def _before_tool(
            tool: Any,
            args: dict[str, Any],
            tool_context: Any,
        ) -> dict[str, Any] | None:
            wf_self._expanded_step_counter += 1
            wf_self._expanded_tool_calls.append(
                ToolCallRecord(
                    step=wf_self._expanded_step_counter,
                    tool_name=tool.name,
                    arguments=dict(args),
                )
            )
            return None  # don't block, just record

        return _before_tool
