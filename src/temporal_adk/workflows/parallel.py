"""Parallel Orchestration — A || B || C via Child Workflows.

Starts all agents concurrently as child workflows using
asyncio.gather, then merges their output states.
"""

from __future__ import annotations

import asyncio
from typing import Any

from temporalio import workflow

with workflow.unsafe.imports_passed_through():
    from ..models import (
        AgentInput,
        AgentOutput,
        OrchestrationOutput,
        ParallelInput,
    )


@workflow.defn
class ParallelOrchestrator:
    """Run agents concurrently, collect and merge results."""

    def __init__(self) -> None:
        self._state: dict[str, Any] = {}
        self._responses: list[str] = []

    @workflow.run
    async def run(self, input: ParallelInput) -> OrchestrationOutput:
        self._state = dict(input.state) if input.state else {}

        # Build one child per (config, message) pair
        pairs = list(zip(input.agent_configs, input.messages, strict=False))

        tasks = []
        for i, (config, message) in enumerate(pairs):
            agent_input = AgentInput(
                message=message,
                agent_config=config,
                state=dict(self._state),
            )
            tasks.append(
                workflow.execute_child_workflow(
                    input.workflow_type,
                    agent_input,
                    id=f"{workflow.info().workflow_id}/parallel-{i}",
                    result_type=AgentOutput,
                )
            )

        results: list[AgentOutput] = await asyncio.gather(*tasks)

        # Merge: last-write-wins for state, collect all responses
        for result in results:
            self._responses.append(result.response)
            self._state.update(result.state)

        return OrchestrationOutput(
            responses=list(self._responses),
            final_response=self._responses[-1] if self._responses else "",
            state=self._state,
            iterations=len(self._responses),
        )

    # ── Queries ──────────────────────────────────────────────────────

    @workflow.query
    def responses_so_far(self) -> list[str]:
        return list(self._responses)
