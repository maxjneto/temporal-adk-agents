"""Temporal Worker — boots the worker with GoogleAdkPlugin and registers
all workflows and activities.

Run with:
    python -m temporal_adk.worker
"""

from __future__ import annotations

import asyncio
import os

from dotenv import load_dotenv
from temporalio.client import Client
from temporalio.contrib.google_adk_agents import GoogleAdkPlugin
from temporalio.worker import Worker

from .tools.example_tools import ALL_ACTIVITIES
from .workflows import (
    AgenticWorkflowBase,
    ConversationalAgent,
    FullFeaturedAgent,
    LoopOrchestrator,
    ParallelOrchestrator,
    SequentialOrchestrator,
)

load_dotenv()


async def main() -> None:
    temporal_address = os.environ.get("TEMPORAL_ADDRESS", "localhost:7233")
    task_queue = os.environ.get("TEMPORAL_TASK_QUEUE", "adk-agent-queue")

    client = await Client.connect(
        temporal_address,
        plugins=[GoogleAdkPlugin()],
    )

    worker = Worker(
        client,
        task_queue=task_queue,
        workflows=[
            AgenticWorkflowBase,
            ConversationalAgent,
            FullFeaturedAgent,
            SequentialOrchestrator,
            ParallelOrchestrator,
            LoopOrchestrator,
        ],
        activities=ALL_ACTIVITIES,
    )

    print(f"Worker started on task queue: {task_queue}")
    await worker.run()


if __name__ == "__main__":
    asyncio.run(main())
