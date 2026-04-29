"""Sequential Orchestration — A → B → C via Child Workflows.

Starts each agent as a child workflow, awaits its result, and passes
accumulated state to the next agent in the sequence.
"""

from __future__ import annotations

from typing import Any

from temporalio import workflow

with workflow.unsafe.imports_passed_through():
    from ..models import (
        AgentInput,
        AgentOutput,
        OrchestrationOutput,
        SequentialInput,
    )


@workflow.defn
class SequentialOrchestrator:
    """Run agents in series, threading state between them."""

    def __init__(self) -> None:
        self._state: dict[str, Any] = {}
        self._current_step: int = 0
        self._responses: list[str] = []

    @workflow.run
    async def run(self, input: SequentialInput) -> OrchestrationOutput:
        self._state = dict(input.state) if input.state else {}
        current_message = input.message

        for i, config in enumerate(input.agent_configs):
            self._current_step = i

            agent_input = AgentInput(
                message=current_message,
                agent_config=config,
                state=dict(self._state),
            )

            result: AgentOutput = await workflow.execute_child_workflow(
                input.workflow_type,
                agent_input,
                id=f"{workflow.info().workflow_id}/step-{i}",
                result_type=AgentOutput,
            )

            self._responses.append(result.response)
            self._state.update(result.state)
            # Feed output as input to the next agent
            current_message = result.response

        return OrchestrationOutput(
            responses=list(self._responses),
            final_response=self._responses[-1] if self._responses else "",
            state=self._state,
            iterations=len(self._responses),
        )

    # ── Queries ──────────────────────────────────────────────────────

    @workflow.query
    def current_step(self) -> int:
        return self._current_step

    @workflow.query
    def responses_so_far(self) -> list[str]:
        return list(self._responses)
