"""Integration tests for Human-in-the-Loop mixin.

Tests approval/rejection flows using the Temporal test server.
Requires GOOGLE_API_KEY or equivalent for the LLM call.
"""

import asyncio
import os

import pytest

from temporal_adk.models import (
    AgentConfig,
    AgentInput,
    ApprovalSignal,
    SimpleApprovalSignal,
)

from .conftest import TASK_QUEUE

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(
        not os.environ.get("GOOGLE_API_KEY") and not os.environ.get("GOOGLE_GENAI_API_KEY"),
        reason="GOOGLE_API_KEY not set — skipping LLM integration tests",
    ),
]


@pytest.mark.asyncio
async def test_hitl_approve_flow(client, worker):
    """Tool call is paused, approved, then workflow completes."""
    config = AgentConfig(
        name="hitl_test",
        instruction="You are a helpful assistant. When asked about weather, use the get_weather tool.",
        require_confirmation_tools=["get_weather"],
    )

    handle = await client.start_workflow(
        "FullFeaturedAgent",
        AgentInput(message="What is the weather in Tokyo?", agent_config=config),
        id="test-hitl-approve",
        task_queue=TASK_QUEUE,
    )

    # Wait for pending tool call
    pending = []
    for _ in range(30):
        await asyncio.sleep(2)
        pending = await handle.query("hitl_pending")
        if pending:
            break

    assert len(pending) > 0, "Expected a pending tool call"
    call = pending[0]
    assert call["tool_name"] == "get_weather"

    # Approve
    await handle.signal(
        "hitl_approve_simple",
        SimpleApprovalSignal(call_id=call["call_id"], approved=True),
    )

    result = await handle.result()
    assert result["response"], "Expected non-empty response"

    # Check history
    history = await handle.query("hitl_history")
    assert len(history) == 1
    assert history[0]["approved"] is True


@pytest.mark.asyncio
async def test_hitl_reject_flow(client, worker):
    """Tool call is paused, rejected, then workflow completes with rejection message."""
    config = AgentConfig(
        name="hitl_reject_test",
        instruction="You are a helpful assistant. When asked about weather, use the get_weather tool.",
        require_confirmation_tools=["get_weather"],
    )

    handle = await client.start_workflow(
        "FullFeaturedAgent",
        AgentInput(message="What is the weather in Paris?", agent_config=config),
        id="test-hitl-reject",
        task_queue=TASK_QUEUE,
    )

    pending = []
    for _ in range(30):
        await asyncio.sleep(2)
        pending = await handle.query("hitl_pending")
        if pending:
            break

    assert len(pending) > 0
    call = pending[0]

    # Reject with reason
    await handle.signal(
        "hitl_approve",
        ApprovalSignal(
            call_id=call["call_id"],
            approved=False,
            reason="Tool disabled for testing",
            reviewer_id="test@example.com",
        ),
    )

    result = await handle.result()
    assert result["response"], "Expected non-empty response after rejection"

    history = await handle.query("hitl_history")
    assert len(history) == 1
    assert history[0]["approved"] is False
    assert history[0]["reason"] == "Tool disabled for testing"
