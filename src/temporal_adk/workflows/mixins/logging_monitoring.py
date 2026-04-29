"""Logging and Monitoring Mixin — structured lifecycle logging.

Adds detailed logging at specific lifecycle points (pre/post LLM calls,
pre/post tool calls) for observability and debugging.
"""

from __future__ import annotations

from typing import Any

from temporalio import workflow

with workflow.unsafe.imports_passed_through():
    from ...models import LogEntry


class LoggingMixin:
    """Mixin: adds structured lifecycle logging for all LLM and tool calls."""

    _log_entries: list[LogEntry]
    _log_step_counter: int

    def _init_logging(self) -> None:
        self._log_entries = []
        self._log_step_counter = 0

    # ── Query ────────────────────────────────────────────────────────

    @workflow.query
    def get_logs(self) -> list[LogEntry]:
        return list(self._log_entries)

    # ── Hooks ────────────────────────────────────────────────────────

    def _get_before_model_callback(self, config: Any) -> Any:
        wf_self = self

        async def _before_model(
            callback_context: Any, llm_request: Any
        ) -> None:
            wf_self._log_step_counter += 1
            wf_self._log_entries.append(
                LogEntry(
                    event_type="before_model",
                    step=wf_self._log_step_counter,
                    details={"model": getattr(config, "model", "unknown")},
                )
            )
            return None

        return _before_model

    def _get_after_model_callback(self, config: Any) -> Any:
        wf_self = self

        async def _after_model(
            callback_context: Any, llm_response: Any
        ) -> None:
            wf_self._log_step_counter += 1
            # Extract a summary of the response
            output_text = ""
            content = getattr(llm_response, "content", None)
            if content:
                parts = getattr(content, "parts", None) or []
                for part in parts:
                    t = getattr(part, "text", None)
                    if t:
                        output_text = t[:200]
                        break

            wf_self._log_entries.append(
                LogEntry(
                    event_type="after_model",
                    step=wf_self._log_step_counter,
                    details={"response_preview": output_text},
                )
            )
            return None

        return _after_model

    def _get_before_tool_callback(self, config: Any) -> Any:
        wf_self = self

        async def _before_tool(
            tool: Any,
            args: dict[str, Any],
            tool_context: Any,
        ) -> dict[str, Any] | None:
            wf_self._log_step_counter += 1
            wf_self._log_entries.append(
                LogEntry(
                    event_type="before_tool",
                    step=wf_self._log_step_counter,
                    details={
                        "tool_name": tool.name,
                        "arguments": dict(args),
                    },
                )
            )
            return None  # don't block

        return _before_tool
