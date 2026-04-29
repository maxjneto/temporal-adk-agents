"""Dynamic State Management Mixin — read/write session state in callbacks.

Makes agent behavior context-aware by injecting state into the LLM
context and allowing external state updates via signals.
"""

from __future__ import annotations

from typing import Any

from temporalio import workflow


class DynamicStateMixin:
    """Mixin: enables dynamic state read/write during agent execution."""

    _dynamic_state: dict[str, Any]

    def _init_dynamic_state(self) -> None:
        self._dynamic_state = {}

    # ── Signal: update state externally during execution ─────────────

    @workflow.signal
    async def update_dynamic_state(self, patch: dict[str, Any]) -> None:
        self._dynamic_state.update(patch)
        # Also propagate to the main workflow state if available
        state = getattr(self, "_state", None)
        if state is not None:
            state.update(patch)

    # ── Query: inspect dynamic state ─────────────────────────────────

    @workflow.query
    def get_dynamic_state(self) -> dict[str, Any]:
        return dict(self._dynamic_state)

    # ── Hook: inject state context into LLM requests ─────────────────

    def _get_before_model_callback(self, config: Any) -> Any:
        wf_self = self

        async def _before_model(
            callback_context: Any, llm_request: Any
        ) -> None:
            # Sync dynamic state from main workflow state
            state = getattr(wf_self, "_state", None)
            if state is not None:
                wf_self._dynamic_state.update(state)
            return None  # don't modify the request

        return _before_model

    def _get_after_model_callback(self, config: Any) -> Any:
        wf_self = self

        async def _after_model(
            callback_context: Any, llm_response: Any
        ) -> None:
            # After each LLM call, sync state back
            state = getattr(wf_self, "_state", None)
            if state is not None:
                state.update(wf_self._dynamic_state)
            return None

        return _after_model
