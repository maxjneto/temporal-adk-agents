"""Loop Orchestration — A → A → A… via Child Workflows.

Runs the same agent repeatedly as child workflows until a
termination phrase is detected in the output or the maximum
number of iterations is reached.
"""

from __future__ import annotations

from typing import Any

from temporalio import workflow

with workflow.unsafe.imports_passed_through():
    from ..models import (
        AgentConfig,
        AgentInput,
        AgentOutput,
        LoopInput,
        OrchestrationOutput,
    )


@workflow.defn
class LoopOrchestrator:
    """Run an agent repeatedly until a termination condition is met."""

    def __init__(self) -> None:
        self._state: dict[str, Any] = {}
        self._current_iteration: int = 0
        self._responses: list[str] = []

    @workflow.run
    async def run(self, input: LoopInput) -> OrchestrationOutput:
        self._state = dict(input.state) if input.state else {}
        config = input.agent_config or AgentConfig(name="loop_agent")
        current_message = input.message

        for i in range(input.max_iterations):
            self._current_iteration = i

            agent_input = AgentInput(
                message=current_message,
                agent_config=config,
                state=dict(self._state),
            )

            result: AgentOutput = await workflow.execute_child_workflow(
                input.workflow_type,
                agent_input,
                id=f"{workflow.info().workflow_id}/iter-{i}",
                result_type=AgentOutput,
            )

            self._responses.append(result.response)
            self._state.update(result.state)

            # Check termination
            if input.termination_phrase in result.response:
                break

            # Feed output as next input
            current_message = result.response

        return OrchestrationOutput(
            responses=list(self._responses),
            final_response=self._responses[-1] if self._responses else "",
            state=self._state,
            iterations=len(self._responses),
        )

    # ── Queries ──────────────────────────────────────────────────────

    @workflow.query
    def current_iteration(self) -> int:
        return self._current_iteration

    @workflow.query
    def responses_so_far(self) -> list[str]:
        return list(self._responses)
