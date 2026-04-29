"""Unit tests for models.py — dataclass construction and defaults."""

from dataclasses import asdict

from temporal_adk.models import (
    AgentConfig,
    AgentInput,
    AgentOutput,
    ApprovalSignal,
    CacheStats,
    InputGuardrailConfig,
    LLMCallRecord,
    LogEntry,
    OutputGuardrailConfig,
    PendingToolCall,
    SimpleApprovalSignal,
    ToolCallRecord,
)


class TestAgentConfig:
    def test_defaults(self):
        cfg = AgentConfig(name="test")
        assert cfg.name == "test"
        assert cfg.model == "gemini-2.5-flash"
        assert cfg.instruction == ""
        assert cfg.tools == []
        assert cfg.require_confirmation_tools == []
        assert cfg.input_guardrail_config is None
        assert cfg.output_guardrail_config is None
        assert cfg.mcp_servers == []

    def test_with_guardrails(self, agent_config_with_guardrails):
        cfg = agent_config_with_guardrails
        assert cfg.input_guardrail_config is not None
        assert "hack" in cfg.input_guardrail_config.blocked_terms
        assert cfg.output_guardrail_config is not None
        assert "confidential" in cfg.output_guardrail_config.blocked_terms


class TestAgentInput:
    def test_minimal(self):
        inp = AgentInput(message="hello")
        assert inp.message == "hello"
        assert inp.agent_config is None
        assert inp.state == {}

    def test_with_state(self):
        inp = AgentInput(message="hi", state={"key": "value"})
        assert inp.state == {"key": "value"}


class TestAgentOutput:
    def test_fields(self):
        out = AgentOutput(response="done", state={"k": "v"})
        assert out.response == "done"
        assert out.state == {"k": "v"}


class TestApprovalSignal:
    def test_required_fields(self):
        sig = ApprovalSignal(call_id="abc", approved=True)
        assert sig.call_id == "abc"
        assert sig.approved is True
        assert sig.reason == ""
        assert sig.reviewer_id == ""
        assert sig.modified_args is None

    def test_full(self):
        sig = ApprovalSignal(
            call_id="x",
            approved=False,
            reason="not allowed",
            reviewer_id="admin",
            modified_args={"city": "London"},
        )
        assert sig.reason == "not allowed"
        assert sig.modified_args == {"city": "London"}


class TestSimpleApprovalSignal:
    def test_fields(self):
        sig = SimpleApprovalSignal(call_id="123", approved=False)
        assert sig.call_id == "123"
        assert sig.approved is False


class TestPendingToolCall:
    def test_fields(self):
        p = PendingToolCall(call_id="c1", tool_name="get_weather", arguments={"city": "Tokyo"})
        assert p.tool_name == "get_weather"
        assert p.arguments["city"] == "Tokyo"


class TestGuardrailConfigs:
    def test_input_defaults(self):
        gc = InputGuardrailConfig()
        assert gc.blocked_terms == []
        assert gc.patterns == []

    def test_output_defaults(self):
        gc = OutputGuardrailConfig()
        assert gc.blocked_terms == []
        assert gc.patterns == []


class TestObservabilityModels:
    def test_llm_call_record(self):
        r = LLMCallRecord(step=1, output_summary="hello world")
        assert r.step == 1

    def test_tool_call_record(self):
        r = ToolCallRecord(step=2, tool_name="calc", arguments={"expr": "1+1"})
        assert r.tool_name == "calc"

    def test_log_entry(self):
        e = LogEntry(event_type="before_model", step=1, details={"model": "gemini"})
        assert e.event_type == "before_model"
        assert e.details["model"] == "gemini"

    def test_cache_stats(self):
        s = CacheStats(hits=5, misses=3, entries=8)
        assert s.hits == 5
        assert s.entries == 8


class TestSerialization:
    def test_agent_config_to_dict(self):
        cfg = AgentConfig(name="x", model="gpt-4")
        d = asdict(cfg)
        assert d["name"] == "x"
        assert d["model"] == "gpt-4"

    def test_agent_input_to_dict(self):
        inp = AgentInput(message="hi", state={"a": 1})
        d = asdict(inp)
        assert d["message"] == "hi"
        assert d["state"] == {"a": 1}
