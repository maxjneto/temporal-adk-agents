"""Human-in-the-Loop Mixin — pause for approval before executing tools.

Adds:
  @workflow.signal  hitl_approve          — approve/reject with full details
  @workflow.signal  hitl_approve_simple   — simple boolean approve/reject
  @workflow.query   hitl_pending          — list calls awaiting approval
  @workflow.query   hitl_history          — audit trail of past decisions

The base workflow detects ``_get_before_tool_callback`` and wires it
into the ADK Agent's ``before_tool_callback`` parameter.
"""

from __future__ import annotations

from typing import Any

from temporalio import workflow

with workflow.unsafe.imports_passed_through():
    from ...models import ApprovalSignal, PendingToolCall, SimpleApprovalSignal


class HumanInTheLoopMixin:
    """Mixin: pauses the agent when a tool requires human confirmation.

    Supports both advanced approvals (with reason, reviewer_id, modified_args)
    and simple boolean approvals.
    """

    _hitl_pending_calls: dict[str, PendingToolCall]
    _hitl_approval_results: dict[str, ApprovalSignal]
    _hitl_history: list[ApprovalSignal]

    def _init_hitl(self) -> None:
        self._hitl_pending_calls = {}
        self._hitl_approval_results = {}
        self._hitl_history = []

    # ── Signal: advanced approval (full ApprovalSignal) ──────────────

    @workflow.signal
    async def hitl_approve(self, signal: ApprovalSignal) -> None:
        self._hitl_approval_results[signal.call_id] = signal

    # ── Signal: simple boolean approval ──────────────────────────────

    @workflow.signal
    async def hitl_approve_simple(self, signal: SimpleApprovalSignal) -> None:
        full_signal = ApprovalSignal(
            call_id=signal.call_id,
            approved=signal.approved,
        )
        self._hitl_approval_results[signal.call_id] = full_signal

    # ── Query: inspect pending calls ─────────────────────────────────

    @workflow.query
    def hitl_pending(self) -> list[PendingToolCall]:
        return list(self._hitl_pending_calls.values())

    # ── Query: audit trail of past decisions ─────────────────────────

    @workflow.query
    def hitl_history(self) -> list[ApprovalSignal]:
        return list(self._hitl_history)

    # ── Hook consumed by AgenticWorkflowBase ─────────────────────────

    def _get_before_tool_callback(self, config: Any) -> Any:
        require_confirmation = (
            set(config.require_confirmation_tools)
            if config.require_confirmation_tools
            else set()
        )
        if not require_confirmation:
            return None

        wf_self = self  # capture for closure

        async def _before_tool(
            tool: Any,
            args: dict[str, Any],
            tool_context: Any,
        ) -> dict[str, Any] | None:
            if tool.name not in require_confirmation:
                return None  # proceed normally

            call_id = str(workflow.uuid4())
            wf_self._hitl_pending_calls[call_id] = PendingToolCall(
                call_id=call_id,
                tool_name=tool.name,
                arguments=dict(args),
            )

            # Pause until approval signal arrives
            await workflow.wait_condition(
                lambda cid=call_id: cid in wf_self._hitl_approval_results
            )

            approval = wf_self._hitl_approval_results.pop(call_id)
            wf_self._hitl_pending_calls.pop(call_id, None)

            # Record in history for audit
            wf_self._hitl_history.append(approval)

            if not approval.approved:
                return {
                    "error": f"Tool call '{tool.name}' was rejected by reviewer."
                }

            # Apply modified args if provided
            if approval.modified_args:
                args.update(approval.modified_args)

            return None  # proceed with (possibly modified) args

        return _before_tool
