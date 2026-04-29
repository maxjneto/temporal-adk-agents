"""Shared test fixtures."""

from pathlib import Path

import pytest
from dotenv import load_dotenv

# Load .env from project root so integration tests pick up API keys
load_dotenv(Path(__file__).resolve().parent.parent / ".env", override=False)


@pytest.fixture
def agent_config():
    """Basic AgentConfig for tests."""
    from temporal_adk.models import AgentConfig

    return AgentConfig(name="test_agent")


@pytest.fixture
def agent_config_with_guardrails():
    """AgentConfig with both input and output guardrails."""
    from temporal_adk.models import (
        AgentConfig,
        InputGuardrailConfig,
        OutputGuardrailConfig,
    )

    return AgentConfig(
        name="guarded_agent",
        input_guardrail_config=InputGuardrailConfig(
            blocked_terms=["hack", "exploit"],
            patterns=[r"\b\d{3}-\d{2}-\d{4}\b"],
        ),
        output_guardrail_config=OutputGuardrailConfig(
            blocked_terms=["confidential"],
            patterns=[r"\b(password|secret)\b"],
        ),
    )


@pytest.fixture
def agent_config_with_hitl():
    """AgentConfig with HITL confirmation required for get_weather."""
    from temporal_adk.models import AgentConfig

    return AgentConfig(
        name="hitl_agent",
        instruction="You are a helpful assistant. Use the get_weather tool.",
        require_confirmation_tools=["get_weather"],
    )
