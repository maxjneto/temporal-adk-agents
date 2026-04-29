"""Unit tests for guardrail utility functions."""

import pytest

from temporal_adk.workflows.mixins._guardrail_utils import (
    blocked_response,
    extract_response_text,
    extract_text,
)


class FakePart:
    def __init__(self, text=None):
        self.text = text


class FakeContent:
    def __init__(self, parts):
        self.parts = parts


class FakeLlmRequest:
    def __init__(self, contents):
        self.contents = contents


class FakeLlmResponse:
    def __init__(self, content):
        self.content = content


class TestExtractText:
    def test_empty_request(self):
        req = FakeLlmRequest(contents=[])
        assert extract_text(req) == ""

    def test_single_part(self):
        req = FakeLlmRequest(
            contents=[FakeContent(parts=[FakePart("hello world")])]
        )
        assert extract_text(req) == "hello world"

    def test_multiple_parts(self):
        req = FakeLlmRequest(
            contents=[
                FakeContent(parts=[FakePart("first"), FakePart("second")]),
                FakeContent(parts=[FakePart("third")]),
            ]
        )
        assert extract_text(req) == "first second third"

    def test_none_text_skipped(self):
        req = FakeLlmRequest(
            contents=[FakeContent(parts=[FakePart(None), FakePart("real")])]
        )
        assert extract_text(req) == "real"

    def test_no_contents_attr(self):
        assert extract_text(object()) == ""


class TestExtractResponseText:
    def test_empty_response(self):
        resp = FakeLlmResponse(content=None)
        assert extract_response_text(resp) == ""

    def test_single_part(self):
        resp = FakeLlmResponse(
            content=FakeContent(parts=[FakePart("output text")])
        )
        assert extract_response_text(resp) == "output text"

    def test_multiple_parts(self):
        resp = FakeLlmResponse(
            content=FakeContent(parts=[FakePart("a"), FakePart("b")])
        )
        assert extract_response_text(resp) == "a b"

    def test_no_content(self):
        resp = FakeLlmResponse(content=None)
        assert extract_response_text(resp) == ""


class TestBlockedResponse:
    def test_returns_llm_response(self):
        resp = blocked_response()
        assert resp is not None
        assert resp.content is not None
        assert resp.content.role == "model"
        parts = resp.content.parts
        assert len(parts) >= 1
        assert "blocked" in parts[0].text.lower() or "cannot" in parts[0].text.lower()
