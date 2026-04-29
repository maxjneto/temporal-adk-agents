"""Starter / Client — demonstrates how to start a workflow execution.

Run with:
    python -m temporal_adk.starter
"""

from __future__ import annotations

import asyncio
import os

from dotenv import load_dotenv
from temporalio.client import Client
from temporalio.contrib.google_adk_agents import GoogleAdkPlugin

from .models import AgentConfig, AgentInput
from .workflows import AgenticWorkflowBase

load_dotenv()


async def main() -> None:
    temporal_address = os.environ.get("TEMPORAL_ADDRESS", "localhost:7233")
    task_queue = os.environ.get("TEMPORAL_TASK_QUEUE", "adk-agent-queue")

    client = await Client.connect(
        temporal_address,
        plugins=[GoogleAdkPlugin()],
    )

    config = AgentConfig(
        name="demo_agent",
        instruction="You are a helpful assistant. Use the available tools to answer questions.",
    )

    result = await client.execute_workflow(
        AgenticWorkflowBase.run,
        AgentInput(
            message="What is the weather in San Francisco?",
            agent_config=config,
        ),
        id="demo-agent-1",
        task_queue=task_queue,
    )

    print(f"Agent response: {result.response}")


if __name__ == "__main__":
    asyncio.run(main())
