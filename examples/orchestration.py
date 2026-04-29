"""Orchestration example — sequential, parallel, and loop workflows.

Demonstrates the three orchestration patterns using child workflows.

Usage:
    pip install -e .  # install the package first
    python examples/orchestration.py
"""

import asyncio
import os

from dotenv import load_dotenv
from temporalio.client import Client
from temporalio.contrib.google_adk_agents import GoogleAdkPlugin

from temporal_adk.models import (
    AgentConfig,
    LoopInput,
    ParallelInput,
    SequentialInput,
)
from temporal_adk.workflows import (
    LoopOrchestrator,
    ParallelOrchestrator,
    SequentialOrchestrator,
)

load_dotenv()

TASK_QUEUE = os.environ.get("TEMPORAL_TASK_QUEUE", "adk-agent-queue")


async def sequential_example(client: Client) -> None:
    """Run agents in sequence: researcher → writer → editor."""
    print("=" * 60)
    print("SEQUENTIAL ORCHESTRATION: researcher → writer → editor")
    print("=" * 60)

    result = await client.execute_workflow(
        SequentialOrchestrator.run,
        SequentialInput(
            message="Explain how garbage collection works in Python",
            agent_configs=[
                AgentConfig(
                    name="researcher",
                    instruction="Research the topic and provide key facts and technical details.",
                ),
                AgentConfig(
                    name="writer",
                    instruction="Take the research provided and write a clear, well-structured explanation for developers.",
                ),
                AgentConfig(
                    name="editor",
                    instruction="Edit the text for clarity and conciseness. Keep it under 200 words.",
                ),
            ],
        ),
        id="sequential-demo-1",
        task_queue=TASK_QUEUE,
    )

    print(f"\nSteps completed: {result.iterations}")
    print(f"Final response:\n{result.final_response}\n")


async def parallel_example(client: Client) -> None:
    """Run agents in parallel: same question, different perspectives."""
    print("=" * 60)
    print("PARALLEL ORCHESTRATION: 3 perspectives simultaneously")
    print("=" * 60)

    result = await client.execute_workflow(
        ParallelOrchestrator.run,
        ParallelInput(
            messages=[
                "What are the pros and cons of microservices?",
                "What are the pros and cons of microservices?",
                "What are the pros and cons of microservices?",
            ],
            agent_configs=[
                AgentConfig(
                    name="backend_engineer",
                    instruction="Answer from the perspective of a backend engineer focused on system design.",
                ),
                AgentConfig(
                    name="devops_engineer",
                    instruction="Answer from the perspective of a DevOps engineer focused on deployment and operations.",
                ),
                AgentConfig(
                    name="tech_lead",
                    instruction="Answer from the perspective of a tech lead focused on team productivity and maintainability.",
                ),
            ],
        ),
        id="parallel-demo-1",
        task_queue=TASK_QUEUE,
    )

    print(f"\nResponses collected: {result.iterations}")
    for i, response in enumerate(result.responses):
        print(f"\n--- Perspective {i + 1} ---")
        print(response[:300] + "..." if len(response) > 300 else response)
    print()


async def loop_example(client: Client) -> None:
    """Run an agent in a loop until it says DONE."""
    print("=" * 60)
    print("LOOP ORCHESTRATION: iterative refinement")
    print("=" * 60)

    result = await client.execute_workflow(
        LoopOrchestrator.run,
        LoopInput(
            message="Write a haiku about Temporal.io. After writing it, evaluate if it's good. If it is, respond with DONE. If not, try again.",
            agent_config=AgentConfig(
                name="poet",
                instruction="You are a poet who writes and critiques haiku. Be self-critical.",
            ),
            max_iterations=5,
            termination_phrase="DONE",
        ),
        id="loop-demo-1",
        task_queue=TASK_QUEUE,
    )

    print(f"\nIterations: {result.iterations}")
    for i, response in enumerate(result.responses):
        print(f"\n--- Iteration {i + 1} ---")
        print(response[:300] + "..." if len(response) > 300 else response)
    print()


async def main() -> None:
    client = await Client.connect(
        os.environ.get("TEMPORAL_ADDRESS", "localhost:7233"),
        plugins=[GoogleAdkPlugin()],
    )

    await sequential_example(client)
    await parallel_example(client)
    await loop_example(client)


if __name__ == "__main__":
    asyncio.run(main())
