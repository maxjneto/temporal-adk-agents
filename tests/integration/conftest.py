"""Shared fixtures for integration tests using Docker Temporal server."""

import os

import pytest_asyncio

from temporalio.client import Client
from temporalio.contrib.google_adk_agents import GoogleAdkPlugin
from temporalio.worker import Worker

from temporal_adk.tools.example_tools import ALL_ACTIVITIES
from temporal_adk.workflows import (
    AgenticWorkflowBase,
    ConversationalAgent,
    FullFeaturedAgent,
    LoopOrchestrator,
    ParallelOrchestrator,
    SequentialOrchestrator,
)

TASK_QUEUE = os.environ.get("TEMPORAL_TASK_QUEUE", "adk-agent-queue") + "-test"


@pytest_asyncio.fixture
async def client() -> Client:
    """Connect to the Docker Temporal server with GoogleAdkPlugin."""
    address = os.environ.get("TEMPORAL_ADDRESS", "localhost:7233")
    return await Client.connect(address, plugins=[GoogleAdkPlugin()])


@pytest_asyncio.fixture
async def worker(client: Client):
    """Start a worker with all workflows registered against the Docker server."""
    async with Worker(
        client,
        task_queue=TASK_QUEUE,
        workflows=[
            AgenticWorkflowBase,
            ConversationalAgent,
            FullFeaturedAgent,
            SequentialOrchestrator,
            ParallelOrchestrator,
            LoopOrchestrator,
        ],
        activities=ALL_ACTIVITIES,
    ) as w:
        yield w
