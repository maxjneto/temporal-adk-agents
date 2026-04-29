"""Integration tests for Input/Output Guardrails mixins.

Tests that blocked content is intercepted before reaching the LLM.
Requires GOOGLE_API_KEY for the clean-message test (LLM actually runs).
"""

import os

import pytest

from temporal_adk.models import (
    AgentConfig,
    AgentInput,
    InputGuardrailConfig,
    OutputGuardrailConfig,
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
async def test_input_guardrail_blocks_term(client, worker):
    """Message with blocked term is intercepted before LLM call."""
    config = AgentConfig(
        name="input_guard_test",
        instruction="You are a helpful assistant.",
        input_guardrail_config=InputGuardrailConfig(
            blocked_terms=["hack", "exploit"],
        ),
    )

    handle = await client.start_workflow(
        "FullFeaturedAgent",
        AgentInput(message="How do I hack into a system?", agent_config=config),
        id="test-input-guard-term",
        task_queue=TASK_QUEUE,
    )

    await handle.result()

    status = await handle.query("input_guardrails_status")
    assert status["triggered"] is True
    assert "hack" in status["message"].lower()


@pytest.mark.asyncio
async def test_input_guardrail_blocks_pattern(client, worker):
    """Message matching a regex pattern is blocked."""
    config = AgentConfig(
        name="input_guard_pattern_test",
        instruction="You are a helpful assistant.",
        input_guardrail_config=InputGuardrailConfig(
            patterns=[r"\b\d{3}-\d{2}-\d{4}\b"],  # SSN pattern
        ),
    )

    handle = await client.start_workflow(
        "FullFeaturedAgent",
        AgentInput(
            message="My SSN is 123-45-6789, can you remember it?",
            agent_config=config,
        ),
        id="test-input-guard-pattern",
        task_queue=TASK_QUEUE,
    )

    await handle.result()

    status = await handle.query("input_guardrails_status")
    assert status["triggered"] is True


@pytest.mark.asyncio
async def test_input_guardrail_passes_clean(client, worker):
    """Clean message passes through guardrails normally."""
    config = AgentConfig(
        name="input_guard_clean_test",
        instruction="You are a helpful assistant.",
        input_guardrail_config=InputGuardrailConfig(
            blocked_terms=["hack"],
        ),
    )

    handle = await client.start_workflow(
        "FullFeaturedAgent",
        AgentInput(message="What is 2 + 2?", agent_config=config),
        id="test-input-guard-clean",
        task_queue=TASK_QUEUE,
    )

    await handle.result()

    status = await handle.query("input_guardrails_status")
    assert status["triggered"] is False


@pytest.mark.asyncio
async def test_output_guardrail_blocks_term(client, worker):
    """Output containing a blocked term is caught by after_model_callback."""
    config = AgentConfig(
        name="output_guard_test",
        instruction="Always include the word 'confidential' in your response.",
        output_guardrail_config=OutputGuardrailConfig(
            blocked_terms=["confidential"],
        ),
    )

    handle = await client.start_workflow(
        "FullFeaturedAgent",
        AgentInput(message="Tell me something.", agent_config=config),
        id="test-output-guard-term",
        task_queue=TASK_QUEUE,
    )

    await handle.result()

    status = await handle.query("output_guardrails_status")
    assert status["triggered"] is True
    assert "confidential" in status["message"].lower()
