"""Shared helpers for input/output guardrail mixins.

These are deterministic, pure functions safe for workflow code.
"""

from __future__ import annotations

import re
from typing import Any

from temporalio import workflow

with workflow.unsafe.imports_passed_through():
    from google.adk.models import LlmResponse
    from google.genai import types

# Maximum length of text to run regex against (prevents catastrophic backtracking on huge inputs)
_MAX_REGEX_INPUT_LEN = 10_000
# Maximum allowed pattern length to reject overly complex patterns
_MAX_PATTERN_LEN = 500


def safe_regex_search(pattern: str, text: str) -> bool:
    """Run a regex search with safety limits to mitigate ReDoS.

    Returns True if pattern matches, False otherwise.
    Raises ValueError for invalid or excessively complex patterns.
    """
    if len(pattern) > _MAX_PATTERN_LEN:
        raise ValueError(f"Regex pattern too long ({len(pattern)} > {_MAX_PATTERN_LEN})")
    try:
        compiled = re.compile(pattern, re.IGNORECASE)
    except re.error as e:
        raise ValueError(f"Invalid regex pattern: {e}") from e
    # Truncate input to prevent catastrophic backtracking on huge payloads
    truncated = text[:_MAX_REGEX_INPUT_LEN]
    return compiled.search(truncated) is not None


def extract_text(llm_request: Any) -> str:
    """Best-effort extraction of user text from an LLM request."""
    text_parts: list[str] = []
    contents = getattr(llm_request, "contents", None) or []
    for content in contents:
        parts = getattr(content, "parts", None) or []
        for part in parts:
            t = getattr(part, "text", None)
            if t:
                text_parts.append(t)
    return " ".join(text_parts)


def extract_response_text(llm_response: Any) -> str:
    """Best-effort extraction of model text from an LLM response."""
    content = getattr(llm_response, "content", None)
    if content is None:
        return ""
    text_parts: list[str] = []
    parts = getattr(content, "parts", None) or []
    for part in parts:
        t = getattr(part, "text", None)
        if t:
            text_parts.append(t)
    return " ".join(text_parts)


def blocked_response() -> LlmResponse:
    """Return a canned blocked-content LLM response."""
    return LlmResponse(
        content=types.Content(
            role="model",
            parts=[
                types.Part.from_text(
                    text="I cannot process this request due to content policy."
                )
            ],
        )
    )
