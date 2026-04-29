"""Output Guardrails Mixin — rule-based output content validation.

Uses ADK's after_model_callback to validate LLM output before
it is returned. Checks blocked terms and regex patterns.
"""

from __future__ import annotations

from typing import Any

from temporalio import workflow

with workflow.unsafe.imports_passed_through():
    from google.adk.models import LlmResponse

    from ...models import OutputGuardrailConfig
    from ._guardrail_utils import blocked_response, extract_response_text, safe_regex_search


class OutputGuardrailsMixin:
    """Mixin: validates output content after LLM calls."""

    _output_guardrails_triggered: bool
    _output_guardrails_message: str

    def _init_output_guardrails(self) -> None:
        self._output_guardrails_triggered = False
        self._output_guardrails_message = ""

    # ── Query ────────────────────────────────────────────────────────

    @workflow.query
    def output_guardrails_status(self) -> dict[str, Any]:
        return {
            "triggered": self._output_guardrails_triggered,
            "message": self._output_guardrails_message,
        }

    # ── Hook consumed by AgenticWorkflowBase ─────────────────────────

    def _get_after_model_callback(self, config: Any) -> Any:
        gc: OutputGuardrailConfig | None = getattr(
            config, "output_guardrail_config", None
        )
        if not gc:
            return None

        blocked_terms = gc.blocked_terms
        patterns = gc.patterns
        if not blocked_terms and not patterns:
            return None

        wf_self = self

        async def _after_model(
            callback_context: Any, llm_response: Any
        ) -> LlmResponse | None:
            output_text = extract_response_text(llm_response)

            for term in blocked_terms:
                if term.lower() in output_text.lower():
                    wf_self._output_guardrails_triggered = True
                    wf_self._output_guardrails_message = (
                        f"Blocked output term detected: {term}"
                    )
                    return blocked_response()

            for pattern in patterns:
                if safe_regex_search(pattern, output_text):
                    wf_self._output_guardrails_triggered = True
                    wf_self._output_guardrails_message = (
                        f"Blocked output pattern detected: {pattern}"
                    )
                    return blocked_response()

            return None  # keep original

        return _after_model
