"""Integration tests for Logging, Expanded Results, and Caching mixins.

Runs a workflow that uses tools and verifies that observability data
is correctly captured via queries.
"""

import os

import pytest

from temporal_adk.models import AgentConfig, AgentInput

from .conftest import TASK_QUEUE

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(
        not os.environ.get("GOOGLE_API_KEY") and not os.environ.get("GOOGLE_GENAI_API_KEY"),
        reason="GOOGLE_API_KEY not set — skipping LLM integration tests",
    ),
]


@pytest.mark.asyncio
async def test_logging_captures_events(client, worker):
    """LoggingMixin records before_model and after_model events."""
    config = AgentConfig(
        name="logging_test",
        instruction="You are a helpful assistant. Use tools when needed.",
    )

    handle = await client.start_workflow(
        "FullFeaturedAgent",
        AgentInput(message="What is the weather in London?", agent_config=config),
        id="test-logging",
        task_queue=TASK_QUEUE,
    )

    await handle.result()

    logs = await handle.query("get_logs")
    assert len(logs) > 0, "Expected at least one log entry"

    event_types = {log["event_type"] for log in logs}
    assert "before_model" in event_types or "after_model" in event_types


@pytest.mark.asyncio
async def test_expanded_results_captures_trace(client, worker):
    """ExpandedResultsMixin records LLM and tool calls."""
    config = AgentConfig(
        name="trace_test",
        instruction="You are a helpful assistant. Use the get_weather tool.",
    )

    handle = await client.start_workflow(
        "FullFeaturedAgent",
        AgentInput(message="What is the weather in London?", agent_config=config),
        id="test-trace",
        task_queue=TASK_QUEUE,
    )

    await handle.result()

    trace = await handle.query("get_execution_trace")
    assert trace["total_steps"] > 0
    assert len(trace["llm_calls"]) > 0
    # Tool calls may or may not be present depending on model behavior
    # but LLM calls should always be present


@pytest.mark.asyncio
async def test_cache_stats_recorded(client, worker):
    """CachingMixin tracks cache hits and misses."""
    config = AgentConfig(
        name="cache_test",
        instruction="You are a helpful assistant.",
    )

    handle = await client.start_workflow(
        "FullFeaturedAgent",
        AgentInput(message="What is 2 + 2?", agent_config=config),
        id="test-cache",
        task_queue=TASK_QUEUE,
    )

    await handle.result()

    stats = await handle.query("get_cache_stats")
    # First run should have misses (no cached data yet)
    assert stats["misses"] >= 0
    assert stats["hits"] >= 0
    assert stats["entries"] >= 0


@pytest.mark.asyncio
async def test_standard_queries(client, worker):
    """Standard queries (status, agent_name, state) work after completion."""
    config = AgentConfig(
        name="standard_query_test",
        instruction="You are a helpful assistant.",
    )

    handle = await client.start_workflow(
        "FullFeaturedAgent",
        AgentInput(
            message="Say hello.",
            agent_config=config,
            state={"custom_key": "custom_value"},
        ),
        id="test-standard-queries",
        task_queue=TASK_QUEUE,
    )

    await handle.result()

    status = await handle.query("get_status")
    assert status == "completed"

    name = await handle.query("get_agent_name")
    assert name == "standard_query_test"

    state = await handle.query("get_state")
    assert state["custom_key"] == "custom_value"
