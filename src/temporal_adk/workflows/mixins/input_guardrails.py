"""Input Guardrails Mixin — rule-based input content validation.

Uses ADK's before_model_callback to validate user input before
it reaches the LLM. Checks blocked terms and regex patterns.
"""

from __future__ import annotations

from typing import Any

from temporalio import workflow

with workflow.unsafe.imports_passed_through():
    from google.adk.models import LlmResponse

    from ...models import InputGuardrailConfig
    from ._guardrail_utils import blocked_response, extract_text, safe_regex_search


class InputGuardrailsMixin:
    """Mixin: validates input content before LLM calls."""

    _input_guardrails_triggered: bool
    _input_guardrails_message: str

    def _init_input_guardrails(self) -> None:
        self._input_guardrails_triggered = False
        self._input_guardrails_message = ""

    # ── Query ────────────────────────────────────────────────────────

    @workflow.query
    def input_guardrails_status(self) -> dict[str, Any]:
        return {
            "triggered": self._input_guardrails_triggered,
            "message": self._input_guardrails_message,
        }

    # ── Hook consumed by AgenticWorkflowBase ─────────────────────────

    def _get_before_model_callback(self, config: Any) -> Any:
        gc: InputGuardrailConfig | None = getattr(
            config, "input_guardrail_config", None
        )
        if not gc:
            return None

        blocked_terms = gc.blocked_terms
        patterns = gc.patterns
        if not blocked_terms and not patterns:
            return None

        wf_self = self

        async def _before_model(
            callback_context: Any, llm_request: Any
        ) -> LlmResponse | None:
            user_text = extract_text(llm_request)

            for term in blocked_terms:
                if term.lower() in user_text.lower():
                    wf_self._input_guardrails_triggered = True
                    wf_self._input_guardrails_message = (
                        f"Blocked input term detected: {term}"
                    )
                    return blocked_response()

            for pattern in patterns:
                if safe_regex_search(pattern, user_text):
                    wf_self._input_guardrails_triggered = True
                    wf_self._input_guardrails_message = (
                        f"Blocked input pattern detected: {pattern}"
                    )
                    return blocked_response()

            return None  # proceed

        return _before_model
