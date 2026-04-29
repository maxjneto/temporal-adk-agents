"""Unit tests for caching key helpers."""

import hashlib
import json

from temporal_adk.workflows.mixins.caching import _llm_cache_key, _tool_cache_key


class FakePart:
    def __init__(self, text=None):
        self.text = text


class FakeContent:
    def __init__(self, parts):
        self.parts = parts


class FakeLlmRequest:
    def __init__(self, contents):
        self.contents = contents


class TestLlmCacheKey:
    def test_deterministic(self):
        req = FakeLlmRequest(
            contents=[FakeContent(parts=[FakePart("hello")])]
        )
        key1 = _llm_cache_key(req)
        key2 = _llm_cache_key(req)
        assert key1 == key2

    def test_different_inputs_different_keys(self):
        req1 = FakeLlmRequest(contents=[FakeContent(parts=[FakePart("hello")])])
        req2 = FakeLlmRequest(contents=[FakeContent(parts=[FakePart("world")])])
        assert _llm_cache_key(req1) != _llm_cache_key(req2)

    def test_expected_hash(self):
        req = FakeLlmRequest(contents=[FakeContent(parts=[FakePart("test")])])
        expected = hashlib.sha256("test".encode()).hexdigest()
        assert _llm_cache_key(req) == expected

    def test_empty_request(self):
        req = FakeLlmRequest(contents=[])
        expected = hashlib.sha256("".encode()).hexdigest()
        assert _llm_cache_key(req) == expected

    def test_multiple_parts_concatenated(self):
        req = FakeLlmRequest(
            contents=[FakeContent(parts=[FakePart("a"), FakePart("b")])]
        )
        expected = hashlib.sha256("a b".encode()).hexdigest()
        assert _llm_cache_key(req) == expected


class TestToolCacheKey:
    def test_deterministic(self):
        key1 = _tool_cache_key("get_weather", {"city": "Tokyo"})
        key2 = _tool_cache_key("get_weather", {"city": "Tokyo"})
        assert key1 == key2

    def test_different_args_different_keys(self):
        key1 = _tool_cache_key("get_weather", {"city": "Tokyo"})
        key2 = _tool_cache_key("get_weather", {"city": "London"})
        assert key1 != key2

    def test_different_tools_different_keys(self):
        key1 = _tool_cache_key("get_weather", {"city": "Tokyo"})
        key2 = _tool_cache_key("search_web", {"city": "Tokyo"})
        assert key1 != key2

    def test_expected_hash(self):
        raw = f"get_weather:{json.dumps({'city': 'Tokyo'}, sort_keys=True, default=str)}"
        expected = hashlib.sha256(raw.encode()).hexdigest()
        assert _tool_cache_key("get_weather", {"city": "Tokyo"}) == expected

    def test_arg_order_independent(self):
        key1 = _tool_cache_key("calc", {"a": 1, "b": 2})
        key2 = _tool_cache_key("calc", {"b": 2, "a": 1})
        assert key1 == key2
