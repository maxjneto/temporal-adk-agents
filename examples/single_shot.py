"""Single-shot agent example — start a workflow, get a response, done.

Usage:
    pip install -e .  # install the package first
    python examples/single_shot.py
"""

import asyncio
import os

from dotenv import load_dotenv
from temporalio.client import Client
from temporalio.contrib.google_adk_agents import GoogleAdkPlugin

from temporal_adk.models import AgentConfig, AgentInput
from temporal_adk.workflows import AgenticWorkflowBase

load_dotenv()


async def main() -> None:
    client = await Client.connect(
        os.environ.get("TEMPORAL_ADDRESS", "localhost:7233"),
        plugins=[GoogleAdkPlugin()],
    )

    config = AgentConfig(
        name="demo_agent",
        instruction="You are a helpful assistant. Answer concisely.",
    )

    print("Starting single-shot agent workflow...")
    result = await client.execute_workflow(
        AgenticWorkflowBase.run,
        AgentInput(
            message="What are 3 interesting facts about the Python programming language?",
            agent_config=config,
        ),
        id="single-shot-demo-1",
        task_queue=os.environ.get("TEMPORAL_TASK_QUEUE", "adk-agent-queue"),
    )

    print(f"\nAgent response:\n{result.response}")


if __name__ == "__main__":
    asyncio.run(main())
